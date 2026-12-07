---
toc:
  label: Nesta página
---

# PIB e indicadores socioeconômicos

Cada ponto representa um país. Para cada indicador, o gráfico usa o ano com mais países que têm observações simultâneas de PIB per capita e do indicador. O eixo do PIB está em escala logarítmica; `r` é a correlação de Pearson entre o logaritmo do PIB per capita PPP e o indicador. A linha tracejada e a faixa cinza mostram a tendência linear e o intervalo de confiança de 95% nessa escala.

Correlação descreve associação, não causa. Os anos e o número de países variam entre indicadores; passe o cursor sobre os pontos para ver país e valores. Patentes estão em contagens absolutas, portanto também refletem o tamanho da população e do sistema de pesquisa.

```js
import { NAMES } from "./components/data.js";
import { correlationPlot } from "./components/plots.js";

const wdi = await FileAttachment("./data/correlacoes.csv").csv({ typed: true });
const gdpMetric = "gdp_pc_ppp";
const gdpRows = wdi.filter((d) => d.metric === gdpMetric && d.value > 0);
const gdpByKey = new Map(gdpRows.map((d) => [`${d.iso}:${d.year}`, d.value]));

const SPECS = [
  { metric: "investment", group: "Produção e estrutura", title: "Investimento", note: "% do PIB" },
  { metric: "trade", group: "Produção e estrutura", title: "Comércio exterior", note: "% do PIB" },
  {
    metric: "manufacturing",
    group: "Produção e estrutura",
    title: "Indústria de transformação",
    note: "% do PIB",
  },
  { metric: "inflation", group: "Produção e estrutura", title: "Inflação", note: "% ao ano" },
  {
    metric: "tot",
    group: "Produção e estrutura",
    title: "Termos de troca",
    note: "índice (2015 = 100)",
  },
  {
    metric: "gini",
    group: "Condições de vida",
    title: "Desigualdade de renda",
    note: "índice de Gini",
  },
  {
    metric: "poverty_365",
    group: "Condições de vida",
    title: "Pobreza abaixo de US$ 4,20/dia",
    note: "% da população",
  },
  {
    metric: "poverty_830",
    group: "Condições de vida",
    title: "Pobreza abaixo de US$ 8,30/dia",
    note: "% da população",
  },
  {
    metric: "undernourish",
    group: "Condições de vida",
    title: "Subalimentação",
    note: "% da população",
  },
  {
    metric: "life_expectancy",
    group: "Condições de vida",
    title: "Expectativa de vida ao nascer",
    note: "anos",
  },
  {
    metric: "edu_pupil_sec",
    group: "Educação e conhecimento",
    title: "Gasto por aluno do ensino secundário",
    note: "% do PIB per capita",
  },
  {
    metric: "rnd",
    group: "Educação e conhecimento",
    title: "Pesquisa e desenvolvimento",
    note: "% do PIB",
  },
  {
    metric: "researchers",
    group: "Educação e conhecimento",
    title: "Pesquisadores em P&D",
    note: "por milhão de habitantes",
  },
  {
    metric: "patents_res",
    group: "Educação e conhecimento",
    title: "Patentes de residentes",
    note: "número de pedidos",
  },
  {
    metric: "reg_quality",
    group: "Instituições e segurança",
    title: "Qualidade regulatória",
    note: "estimativa WGI",
  },
  {
    metric: "rule_of_law",
    group: "Instituições e segurança",
    title: "Estado de Direito",
    note: "estimativa WGI",
  },
  {
    metric: "pol_stability",
    group: "Instituições e segurança",
    title: "Estabilidade política",
    note: "estimativa WGI",
  },
  {
    metric: "homicides",
    group: "Instituições e segurança",
    title: "Homicídios intencionais",
    note: "por 100 mil habitantes",
  },
  {
    metric: "efw",
    group: "Instituições e segurança",
    title: "Liberdade econômica",
    note: "índice Fraser",
  },
  {
    metric: "tfp",
    group: "Instituições e segurança",
    title: "Produtividade total dos fatores",
    note: "índice",
  },
];

const indicators = new Map();
for (const row of wdi) {
  if (row.metric === gdpMetric || !Number.isFinite(row.value)) continue;
  if (!indicators.has(row.metric)) indicators.set(row.metric, []);
  indicators.get(row.metric).push(row);
}

function correlation(rows) {
  const xs = rows.map((d) => Math.log(d.gdp));
  const ys = rows.map((d) => d.value);
  const mx = d3.mean(xs);
  const my = d3.mean(ys);
  const numerator = d3.sum(xs, (x, i) => (x - mx) * (ys[i] - my));
  const dx = Math.sqrt(d3.sum(xs, (x) => (x - mx) ** 2));
  const dy = Math.sqrt(d3.sum(ys, (y) => (y - my) ** 2));
  return dx && dy ? numerator / (dx * dy) : undefined;
}

function pairedRows(metric) {
  const byYear = new Map();
  for (const row of indicators.get(metric) ?? []) {
    const gdp = gdpByKey.get(`${row.iso}:${row.year}`);
    if (gdp == null) continue;
    if (!byYear.has(row.year)) byYear.set(row.year, []);
    byYear.get(row.year).push({
      iso: row.iso,
      name: NAMES[row.iso] ?? row.country ?? row.iso,
      year: row.year,
      gdp,
      value: row.value,
    });
  }
  return (
    [...byYear.entries()]
      .map(([year, rows]) => ({ year: +year, rows }))
      .sort((a, b) => b.rows.length - a.rows.length || b.year - a.year)[0]?.rows ?? []
  );
}

const charts = SPECS.map((spec) => {
  const rows = pairedRows(spec.metric);
  return { ...spec, rows, year: rows[0]?.year, r: correlation(rows) };
}).filter((d) => d.rows.length >= 5);

const fmtR = (x) =>
  x == null ? "—" : x.toLocaleString("pt-BR", { maximumFractionDigits: 2, signDisplay: "always" });
const fmtGDP = (x) => `US$ ${(x / 1000).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} mil`;
const fmtValue = (x) => x.toLocaleString("pt-BR", { maximumFractionDigits: 2 });
const fmtTickGDP = (v) => (v === 5000 || (v >= 10000 && v % 10000 === 0) ? `${v / 1000} mil` : "");

function sectionCharts(group) {
  return charts
    .filter((d) => d.group === group)
    .map(
      (chart) =>
        html`<section class="correlation-section">
          <h3>${chart.title}</h3>
          <p class="correlation-meta">
            ${chart.year} · ${chart.rows.length} países · r = ${fmtR(chart.r)}
          </p>
          ${resize((width) =>
            correlationPlot(chart.rows, {
              width,
              xLabel: "PIB per capita PPP (US$ int. de 2021, escala log)",
              xTickFormat: fmtTickGDP,
              yLabel: chart.note,
              title: (d) =>
                `${d.name} · ${d.year}\nPIB per capita: ${fmtGDP(d.gdp)}\n${chart.title}: ${fmtValue(d.value)}`,
            }),
          )}
        </section>`,
    );
}
```

## Produção e estrutura

${sectionCharts("Produção e estrutura")}

## Condições de vida

${sectionCharts("Condições de vida")}

## Educação e conhecimento

${sectionCharts("Educação e conhecimento")}

## Instituições e segurança

${sectionCharts("Instituições e segurança")}
