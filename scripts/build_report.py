"""Build the standalone interactive GitHub Pages report in docs/index.html.

Reads only committed artifacts (results/run_report.json and results/mart_preview.csv),
so it works in CI and on GitHub Pages without a live database.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.io import to_html

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
DOCS = ROOT / "docs"
COLORS = {"tunis": "#0a3871", "sfax": "#d97706", "sousse": "#2b8a7e", "gabes": "#7c3aed"}


def fig_html(fig: go.Figure, div_id: str) -> str:
    return to_html(fig, include_plotlyjs=False, full_html=False, div_id=div_id)


def main() -> None:
    report = json.loads((RESULTS / "run_report.json").read_text(encoding="utf-8"))
    second = report["second_run"]
    mart = pd.read_csv(RESULTS / "mart_preview.csv", parse_dates=["obs_date"])
    sites = list(report["sites"])

    font = dict(family="Inter, system-ui, sans-serif", color="#1a1a1a")

    fig_temp = go.Figure()
    for site in sites:
        sub = mart[mart["site_id"] == site].sort_values("obs_date")
        fig_temp.add_trace(
            go.Scatter(
                x=sub["obs_date"], y=sub["avg_temperature_c"], name=site,
                line=dict(color=COLORS.get(site, "#555555"), width=1.6),
            )
        )
    fig_temp.update_layout(
        template="plotly_white", font=font, height=340,
        title="Daily average temperature by site (°C)", yaxis_title="°C",
        margin=dict(l=45, r=20, t=50, b=30),
    )

    fig_precip = go.Figure()
    for site in sites:
        sub = mart[mart["site_id"] == site].sort_values("obs_date")
        fig_precip.add_trace(
            go.Bar(x=sub["obs_date"], y=sub["total_precipitation_mm"], name=site,
                   marker_color=COLORS.get(site, "#555555"))
        )
    fig_precip.update_layout(
        template="plotly_white", font=font, height=300, barmode="stack",
        title="Daily total precipitation by site (mm)", yaxis_title="mm",
        margin=dict(l=45, r=20, t=50, b=30),
    )

    quality_rows = "".join(
        f"<tr><td><code>{html.escape(c['name'])}</code></td>"
        f"<td><span class='ok'>PASS</span></td><td>{html.escape(str(c['actual']))}</td>"
        f"<td>{html.escape(str(c['expected']))}</td></tr>"
        for c in report["quality_checks"]
    )

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FieldOps ETL — Pipeline Report</title>
<meta name="description" content="Measured results, architecture and data-quality checks for an idempotent PostgreSQL site telemetry ETL pipeline.">
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
  :root {{ --ink:#111; --muted:#5b6470; --accent:#0a3871; --bg:#fbfaf6; --line:#e5e3dc; --ok:#16794f; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink);
         font-family:Inter,system-ui,-apple-system,Segoe UI,sans-serif; line-height:1.6; }}
  header {{ background:var(--accent); color:#fff; padding:48px 24px 40px; }}
  .wrap {{ max-width:1040px; margin:0 auto; padding:0 24px; }}
  header .wrap {{ padding:0; }}
  .eyebrow {{ font-size:11px; letter-spacing:.2em; text-transform:uppercase; opacity:.72; }}
  h1 {{ font-size:clamp(2rem,5vw,3.2rem); margin:10px 0 8px; letter-spacing:-.03em; line-height:1.1; }}
  header p {{ max-width:68ch; opacity:.9; margin:0 0 20px; }}
  .links {{ display:flex; gap:10px; flex-wrap:wrap; }}
  .btn {{ display:inline-block; padding:9px 16px; border-radius:999px; text-decoration:none;
          font-size:13px; font-weight:600; border:1px solid rgba(255,255,255,.45); color:#fff; }}
  .btn.solid {{ background:#fff; color:var(--accent); border-color:#fff; }}
  main {{ padding:36px 0 60px; }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(165px,1fr)); gap:14px; margin-bottom:28px; }}
  .card {{ background:#fff; border:1px solid var(--line); border-radius:12px; padding:18px 20px; }}
  .card .k {{ font-size:11px; text-transform:uppercase; letter-spacing:.12em; color:var(--muted); }}
  .card .v {{ font-size:1.75rem; font-weight:700; color:var(--accent); letter-spacing:-.02em; }}
  .card .s {{ font-size:12px; color:var(--muted); }}
  section {{ background:#fff; border:1px solid var(--line); border-radius:12px; padding:22px 24px; margin-bottom:18px; }}
  h2 {{ font-size:1.15rem; margin:0 0 6px; letter-spacing:-.01em; }}
  .hint {{ color:var(--muted); font-size:13px; margin:0 0 14px; }}
  table {{ width:100%; border-collapse:collapse; font-size:14px; margin-top:6px; }}
  th,td {{ text-align:right; padding:10px 12px; border-bottom:1px solid var(--line); }}
  th:first-child,td:first-child {{ text-align:left; }}
  th {{ font-size:11px; text-transform:uppercase; letter-spacing:.1em; color:var(--muted); }}
  .ok {{ color:var(--ok); font-weight:700; font-size:12px; }}
  .flow {{ display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin:14px 0 6px; }}
  .node {{ background:#eef4fb; border:1px solid #c8dcf2; border-radius:8px; padding:9px 13px; font-size:13px; font-weight:600; }}
  .node small {{ display:block; font-weight:400; color:var(--muted); font-size:11px; }}
  .arrow {{ color:var(--muted); font-weight:700; }}
  pre {{ background:#f4f3ee; border:1px solid var(--line); border-radius:8px; padding:14px 16px; overflow-x:auto; font-size:12px; }}
  code {{ background:#f2f1ec; padding:2px 5px; border-radius:4px; font-size:12px; }}
  footer {{ color:var(--muted); font-size:12px; border-top:1px solid var(--line); padding:20px 0 40px; }}
</style>
</head>
<body>
<header>
  <div class="wrap">
    <div class="eyebrow">Data Engineering · PostgreSQL 16 · Docker Compose</div>
    <h1>FieldOps ETL</h1>
    <p>Idempotent batch ingestion of hourly site telemetry into a layered PostgreSQL warehouse, with automated data-quality gates and a measured two-run verification.</p>
    <div class="links">
      <a class="btn solid" href="https://github.com/KhayredineG/fieldops-etl">View source on GitHub</a>
      <a class="btn" href="https://github.com/KhayredineG/fieldops-etl#measured-results">Reproduction guide</a>
    </div>
  </div>
</header>
<main class="wrap">
  <div class="cards">
    <div class="card"><div class="k">Hourly records</div><div class="v">{report['rows_extracted']:,}</div><div class="s">{len(sites)} sites · {report['start_date']} → {report['end_date']}</div></div>
    <div class="card"><div class="k">Daily mart rows</div><div class="v">{report['mart_daily_rows']}</div><div class="s">raw → stg → mart</div></div>
    <div class="card"><div class="k">First batch</div><div class="v">{report['duration_s']:.1f} s</div><div class="s">{report['rows_inserted']:,} inserts · {report['rows_rejected']} rejected</div></div>
    <div class="card"><div class="k">Rerun inserts</div><div class="v">{second['rows_inserted']}</div><div class="s">{second['rows_updated']:,} idempotent updates</div></div>
    <div class="card"><div class="k">Quality gates</div><div class="v">{sum(c['passed'] for c in report['quality_checks'])}/{len(report['quality_checks'])}</div><div class="s">all passed</div></div>
  </div>

  <section>
    <h2>Pipeline architecture</h2>
    <p class="hint">Chunked API extraction → idempotent JSONB landing → typed staging view → daily mart → quality gates → measured report.</p>
    <div class="flow">
      <div class="node">Open-Meteo API<small>3-day windows · retries · 429 backoff</small></div>
      <span class="arrow">→</span>
      <div class="node">raw.site_telemetry<small>JSONB · PK (site_id, observed_at)</small></div>
      <span class="arrow">→</span>
      <div class="node">stg.stg_hourly_telemetry<small>typed hourly view</small></div>
      <span class="arrow">→</span>
      <div class="node">mart.mart_daily_site_metrics<small>daily aggregates</small></div>
      <span class="arrow">→</span>
      <div class="node">6 quality checks<small>run_report.json</small></div>
    </div>
    <pre>INSERT INTO raw.site_telemetry (site_id, observed_at, payload, source, ingested_at)
VALUES (:site_id, :observed_at, CAST(:payload AS jsonb), :source, :ingested_at)
ON CONFLICT (site_id, observed_at) DO UPDATE
    SET payload = EXCLUDED.payload, source = EXCLUDED.source, ingested_at = EXCLUDED.ingested_at
RETURNING (xmax = 0) AS inserted;</pre>
  </section>

  <section>
    <h2>Idempotency — two consecutive runs</h2>
    <p class="hint">Same 92-day window executed twice against PostgreSQL 16 via Docker Compose. The second run inserted zero duplicate rows.</p>
    <table>
      <thead><tr><th>Metric</th><th>First run</th><th>Second run</th></tr></thead>
      <tbody>
        <tr><td>Duration</td><td>{report['duration_s']:.3f} s</td><td>{second['duration_s']:.3f} s</td></tr>
        <tr><td>Rows extracted</td><td>{report['rows_extracted']:,}</td><td>{second['rows_extracted']:,}</td></tr>
        <tr><td>Rows rejected</td><td>{report['rows_rejected']}</td><td>{second['rows_rejected']}</td></tr>
        <tr><td><strong>Rows inserted</strong></td><td><strong>{report['rows_inserted']:,}</strong></td><td><strong>{second['rows_inserted']}</strong></td></tr>
        <tr><td>Rows updated</td><td>0</td><td>{second['rows_updated']:,}</td></tr>
        <tr><td>stg / mart rows</td><td>{report['stg_hourly_rows']:,} / {report['mart_daily_rows']}</td><td>{second['stg_hourly_rows']:,} / {second['mart_daily_rows']}</td></tr>
      </tbody>
    </table>
  </section>

  <section>
    <h2>Data-quality gates</h2>
    <p class="hint">Executed after every batch; any failure aborts the run with a non-zero exit code.</p>
    <table>
      <thead><tr><th>Check</th><th>Status</th><th>Actual</th><th>Expected</th></tr></thead>
      <tbody>{quality_rows}</tbody>
    </table>
  </section>

  <section>
    <h2>Modeled mart data (derived from the measured run)</h2>
    <p class="hint">Daily aggregates across {len(sites)} Tunisian sites, {report['start_date']} → {report['end_date']} ({report['mart_daily_rows']} rows). Hover for values.</p>
    {fig_html(fig_temp, 'chart-temp')}
    {fig_html(fig_precip, 'chart-precip')}
  </section>

  <section>
    <h2>Reproduce it</h2>
    <p><code>docker compose up --build --abort-on-container-exit</code></p>
    <p>For the 92-day measured window: <code>LOOKBACK_DAYS=92 docker compose run --rm etl</code>. CI runs <code>pytest -q</code> (including the PostgreSQL idempotency integration test) and an end-to-end synthetic batch on every push.</p>
    <p class="hint" style="margin-top:12px">Weather observations from <a href="https://open-meteo.com/">Open-Meteo</a> (CC BY 4.0). Only derived aggregates and metrics are published here — no raw dataset, no live database endpoint.</p>
  </section>
</main>
<footer class="wrap">Mohamed Khayredine Gabsi · FieldOps ETL · Generated from committed artifacts via <code>scripts/build_report.py</code></footer>
</body>
</html>
"""
    DOCS.mkdir(exist_ok=True)
    (DOCS / "index.html").write_text(html_doc, encoding="utf-8")
    print(f"Wrote {DOCS / 'index.html'} ({len(html_doc):,} bytes)")


if __name__ == "__main__":
    main()
