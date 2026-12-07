"""All-country data used by the cross-country correlation page."""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path

from brviz.catalog import indicators
from brviz.institutions import fetch_days, fetch_efw, fetch_tfp
from brviz.wdi import ROOT, fetch_indicator, world_country_isos

DEFAULT_OUT = ROOT / "data" / "correlacoes.csv"
METRICS = (
    "gdp_pc_ppp",
    "investment",
    "trade",
    "manufacturing",
    "inflation",
    "tot",
    "gini",
    "poverty_365",
    "poverty_830",
    "undernourish",
    "life_expectancy",
    "edu_pupil_sec",
    "rnd",
    "researchers",
    "patents_res",
    "reg_quality",
    "rule_of_law",
    "pol_stability",
    "homicides",
)
FIELDS = ["metric", "code", "label", "iso", "country", "year", "value"]


def fetch(*, start: int = 1990, end: int = 2024, out: Path = DEFAULT_OUT) -> dict:
    catalog = indicators(extra=False)
    rows = []
    sources = {}
    country_isos = world_country_isos()

    for metric in METRICS:
        code, label = catalog[metric]
        lastupdated, data = fetch_indicator(code, start, end, all_countries=True)
        sources[metric] = {"code": code, "lastupdated": lastupdated, "n": len(data)}
        rows.extend({"metric": metric, "code": code, "label": label, **row} for row in data)
        time.sleep(0.15)

    for metric, (fetcher, kwargs) in {
        "start_days": (
            fetch_days,
            {"all_countries": True, "country_isos": country_isos},
        ),
        "efw": (
            fetch_efw,
            {"start": start, "end": end, "all_countries": True, "country_isos": country_isos},
        ),
        "tfp": (
            fetch_tfp,
            {"start": start, "end": end, "all_countries": True, "country_isos": country_isos},
        ),
    }.items():
        meta, data = fetcher(**kwargs)
        sources[metric] = meta
        rows.extend(data)

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda d: (d["metric"], d["iso"], d["year"])))

    countries = sorted({row["iso"] for row in rows})
    meta = {
        "source": "World Bank WDI, Fraser EFW via QoG, PWT via OWID, and Doing Business via OWID",
        "start": start,
        "end": end,
        "countries": countries,
        "indicators": sources,
        "n_rows": len(rows),
        "path": str(out.resolve().relative_to(ROOT)),
    }
    out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    (ROOT / "src" / ".observablehq" / "cache" / "data" / "correlacoes.csv").unlink(
        missing_ok=True
    )
    return meta
