from __future__ import annotations

import csv
import json
import time
import urllib.request
from pathlib import Path

from brviz.catalog import COUNTRIES, NAME_TO_ISO, country_codes, indicators
from brviz.imf import IMF_METRICS, fetch_imf, fetch_imf_metric
from brviz.institutions import fetch_days, fetch_efw, fetch_tfp

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.worldbank.org/v2"
UA = "brviz/0.1 (https://github.com/nilo)"
_WORLD_COUNTRIES: set[str] | None = None


def _get(url: str) -> object:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


def world_country_isos() -> set[str]:
    """Return World Bank ISO3 codes for countries/economies, excluding aggregates."""
    global _WORLD_COUNTRIES
    if _WORLD_COUNTRIES is None:
        payload = _get(f"{API}/country?format=json&per_page=400")
        entries = payload[1] if isinstance(payload, list) and len(payload) > 1 else []
        _WORLD_COUNTRIES = {
            row["id"]
            for row in entries
            if len(row.get("id", "")) == 3
            and row["id"].isalpha()
            and (row.get("region") or {}).get("id") != "NA"
        }
    return _WORLD_COUNTRIES


def _iso(row: dict) -> str:
    iso = (row.get("countryiso3code") or "").strip()
    if iso:
        return iso
    name = (row.get("country") or {}).get("value") or ""
    return NAME_TO_ISO.get(name, "")


def fetch_indicator(
    code: str, start: int, end: int, *, all_countries: bool = False
) -> tuple[str | None, list[dict]]:
    countries = "all" if all_countries else country_codes()
    url = (
        f"{API}/country/{countries}/indicator/{code}"
        f"?date={start}:{end}&format=json&per_page=20000"
    )
    payload = _get(url)
    if not isinstance(payload, list) or len(payload) < 2:
        return None, []
    meta, rows = payload[0], payload[1] or []
    lastupdated = meta.get("lastupdated") if isinstance(meta, dict) else None
    out = []
    for row in rows:
        if row.get("value") is None:
            continue
        iso = (row.get("countryiso3code") or "").strip() if all_countries else _iso(row)
        if all_countries and iso not in world_country_isos():
            continue
        if not iso:
            continue
        out.append(
            {
                "iso": iso,
                "country": row["country"]["value"],
                "year": int(row["date"]),
                "value": row["value"],
            }
        )
    return lastupdated, out


def _rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def fetch(*, start: int, end: int, extra: bool, out: Path) -> dict:
    catalog = indicators(extra=extra)
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    sources = {}
    for key, (code, label) in catalog.items():
        lastupdated, data = fetch_indicator(code, start, end)
        sources[key] = {"code": code, "lastupdated": lastupdated, "n": len(data)}
        for d in data:
            rows.append({"metric": key, "code": code, "label": label, **d})
        time.sleep(0.15)

    days_meta, days_rows = fetch_days()
    sources["start_days"] = days_meta
    rows.extend(days_rows)

    efw_meta, efw_rows = fetch_efw(start=start, end=end)
    sources["efw"] = efw_meta
    rows.extend(efw_rows)

    tfp_meta, tfp_rows = fetch_tfp(start=start, end=end)
    sources["tfp"] = tfp_meta
    rows.extend(tfp_rows)

    for key, (imf_meta, imf_rows) in fetch_imf(start=start, end=end).items():
        sources[key] = imf_meta
        rows.extend(imf_rows)

    fieldnames = ["metric", "code", "label", "iso", "country", "year", "value"]
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    meta = {
        "source": "World Bank Indicators API v2",
        "start": start,
        "end": end,
        "countries": sorted(COUNTRIES),
        "indicators": sources,
        "n_rows": len(rows),
        "path": _rel(out),
    }
    meta_path = out.with_suffix(".meta.json")
    meta_path.write_text(json.dumps(meta, indent=2) + "\n")
    preview_cache = ROOT / "src" / ".observablehq" / "cache" / "data" / "wdi.csv"
    preview_cache.unlink(missing_ok=True)
    return meta


FIELDNAMES = ["metric", "code", "label", "iso", "country", "year", "value"]
SPECIAL = {
    "start_days": lambda **_: fetch_days(),
    "efw": lambda start, end: fetch_efw(start=start, end=end),
    "tfp": lambda start, end: fetch_tfp(start=start, end=end),
    **{
        key: (lambda start, end, key=key: fetch_imf_metric(key, start=start, end=end))
        for key in IMF_METRICS
    },
}


def splice(*, keys: list[str], start: int, end: int, out: Path) -> dict:
    catalog = indicators(extra=True)
    existing = list(csv.DictReader(out.open()))
    if "imf" in keys:
        extra = [k for k in IMF_METRICS if k not in keys]
        keys = [k for k in keys if k != "imf"] + extra
    drop = set(keys)
    rows = [r for r in existing if r["metric"] not in drop]
    sources = {}
    for key in keys:
        if key in SPECIAL:
            meta, data = SPECIAL[key](start=start, end=end)
            rows.extend(data)
            sources[key] = meta
            continue
        if key not in catalog:
            raise KeyError(key)
        code, label = catalog[key]
        lastupdated, data = fetch_indicator(code, start, end)
        sources[key] = {"code": code, "lastupdated": lastupdated, "n": len(data)}
        for d in data:
            rows.append({"metric": key, "code": code, "label": label, **d})
        time.sleep(0.15)

    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDNAMES)
        w.writeheader()
        w.writerows(rows)

    meta_path = out.with_suffix(".meta.json")
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    meta.setdefault("indicators", {}).update(sources)
    meta["countries"] = sorted(COUNTRIES)
    meta["n_rows"] = len(rows)
    meta["path"] = _rel(out)
    meta_path.write_text(json.dumps(meta, indent=2) + "\n")
    preview_cache = ROOT / "src" / ".observablehq" / "cache" / "data" / "wdi.csv"
    preview_cache.unlink(missing_ok=True)
    return {
        "path": _rel(out),
        "n_rows": len(rows),
        "indicators": sources,
    }
