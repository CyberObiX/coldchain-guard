"""Web UI for ColdChain Guard (standard library only).

Run:
    python app.py            # serves on http://127.0.0.1:8018
    python app.py --port 8080

Everything runs locally; nothing you enter is sent anywhere. All
shipments, routes, sensors and temperature readings are fictional
DEMO data — this tool has no live sensors, and a verdict here
cannot certify a real vaccine or medicine as safe.
"""

from __future__ import annotations

import argparse
import html
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from checker import (
    DEMO_SHIPMENTS,
    check_shipment,
    fleet_advice,
    fleet_report,
    format_duration,
    format_time,
    get_shipment,
)

PAGE_HTML = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>ColdChain Guard — cold-chain temperature monitor (DEMO)</title>
<style>
body {{ font-family: sans-serif; max-width: 900px; margin: 2em auto; padding: 0 1em; }}
li {{ margin-bottom: 0.5em; }}
.demo {{ background: #fff3cd; border: 1px solid #e6c200; padding: 0.75em; }}
.alert {{ background: #fdecea; border: 1px solid #d93025; padding: 0.75em; margin-top: 1em; }}
.verdict {{ font-weight: bold; }}
.safe {{ color: #1a7f37; }}
.atrisk {{ color: #9a6700; }}
.spoiled {{ color: #b3261e; }}
.inrange {{ color: #1a7f37; }}
.warning {{ color: #9a6700; }}
.outofrange {{ color: #b3261e; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 1em; }}
th, td {{ border: 1px solid #ccc; padding: 0.4em 0.6em; text-align: left; }}
tr.out td {{ background: #fdecea; }}
</style></head>
<body>
<h1>ColdChain Guard</h1>
<p>Vaccines and medicines spoil in transit when a fridge fails and
nobody notices. This tool checks a fleet of cold boxes and fridges
against their safe temperature range, works out how long each
shipment spent out of range, and gives a spoilage verdict — SAFE,
AT RISK or SPOILED — with an alert log of every breach. Everything
runs on this computer — nothing you enter leaves it.</p>
<p class="demo"><b>DEMO DATA WARNING:</b> every shipment, route,
sensor and temperature reading here is fictional and made up, for
demonstration only. There are no live sensors behind this tool. It
<b>cannot</b> certify a real vaccine or medicine as safe — a real
spoilage decision needs a calibrated logger, the product's own
stability data and, for vaccines, the vaccine vial monitor.</p>
<p><a href="/">All shipments</a> &nbsp;|&nbsp; <a href="/?view=alerts">Alert log</a></p>
{content}
</body></html>
"""

FLEET_HTML = """<h2>DEMO fleet — {total} shipments</h2>
<p>SAFE: {safe} &nbsp;|&nbsp; AT RISK: {atrisk} &nbsp;|&nbsp; SPOILED: {spoiled}</p>
<table>
<tr><th>Shipment (DEMO)</th><th>Product</th><th>Route</th>
<th>Safe range</th><th>Latest</th><th>Status</th>
<th>Time out of range</th><th>Verdict</th></tr>
{rows}
</table>
<h2>What to do</h2>
<ul>{advice}</ul>
"""

FLEET_ROW_HTML = """<tr><td><a href="/?shipment={sid}">{name}</a></td>
<td>{product}</td><td>{route}</td><td>{range}</td>
<td>{latest}</td><td class="{status_css}">{status}</td>
<td>{timeout}</td><td class="verdict {verdict_css}">{verdict}</td></tr>
"""

DETAIL_HTML = """<h2>{name} — {sid}</h2>
<p>{product} &nbsp;|&nbsp; {origin} → {destination} &nbsp;|&nbsp;
Sensor: {sensor} &nbsp;|&nbsp; Safe range: {range}</p>
<p>Status: <span class="{status_css}"><b>{status}</b></span> &nbsp;|&nbsp;
Latest: {latest}°C &nbsp;|&nbsp; Highest: {max}°C &nbsp;|&nbsp;
Lowest: {min}°C &nbsp;|&nbsp; Time out of range: {timeout} &nbsp;|&nbsp;
Verdict: <span class="verdict {verdict_css}"><b>{verdict}</b></span></p>
<p>{reason}</p>
{breach_box}
<h3>Temperature log (DEMO — every 15 minutes)</h3>
<table>
<tr><th>Time</th><th>Temperature</th><th>Within safe range?</th></tr>
{log_rows}
</table>
<p><a href="/">← Back to all shipments</a></p>
"""

BREACH_HTML = """<div class="alert"><b>Breaches:</b><ul>{items}</ul></div>"""

LOG_ROW_HTML = """<tr{cls}><td>{time}</td><td>{temp}°C</td>
<td>{within}</td></tr>
"""

ALERTS_HTML = """<h2>Alert log (DEMO)</h2>
<p>{count} alert(s) — every breach in the DEMO fleet, earliest first.</p>
<ul>{items}</ul>
<p><a href="/">← Back to all shipments</a></p>
"""

VERDICT_CSS = {"SAFE": "safe", "AT RISK": "atrisk", "SPOILED": "spoiled"}
STATUS_CSS = {
    "IN RANGE": "inrange",
    "WARNING": "warning",
    "OUT OF RANGE": "outofrange",
}


def _render_fleet() -> str:
    report = fleet_report()
    rows = "".join(
        FLEET_ROW_HTML.format(
            sid=html.escape(r.shipment.shipment_id),
            name=html.escape(r.shipment.name),
            product=html.escape(r.shipment.product),
            route=html.escape(
                f"{r.shipment.origin} → {r.shipment.destination}"),
            range=html.escape(r.shipment.safe_range),
            latest=f"{r.current_temp_c:g}°C",
            status=html.escape(r.status),
            status_css=STATUS_CSS[r.status],
            timeout=html.escape(format_duration(r.time_out_minutes)),
            verdict=html.escape(r.verdict),
            verdict_css=VERDICT_CSS[r.verdict],
        )
        for r in report.results
    )
    advice = "".join(
        f"<li>{html.escape(a)}</li>" for a in fleet_advice(report)
    )
    return FLEET_HTML.format(
        total=report.total,
        safe=report.safe_count,
        atrisk=report.at_risk_count,
        spoiled=report.spoiled_count,
        rows=rows,
        advice=advice,
    )


def _render_detail(query: str) -> str:
    try:
        shipment = get_shipment(query)
    except ValueError as exc:
        return (
            "<p><b>Error:</b> "
            f"{html.escape(str(exc))}</p>"
            '<p><a href="/">← Back to all shipments</a></p>'
        )
    result = check_shipment(shipment)
    s = shipment
    breach_box = ""
    if result.breaches:
        items = "".join(
            f"<li>{html.escape(a.message)}</li>"
            for a in result.alerts
        )
        breach_box = BREACH_HTML.format(items=items)
    log_rows = "".join(
        LOG_ROW_HTML.format(
            cls=' class="out"' if (
                r.temp_c < s.min_c or r.temp_c > s.max_c
            ) else "",
            time=html.escape(format_time(r.timestamp)),
            temp=f"{r.temp_c:g}",
            within=(
                "OUT OF RANGE" if (
                    r.temp_c < s.min_c or r.temp_c > s.max_c
                ) else "In range"
            ),
        )
        for r in s.readings
    )
    return DETAIL_HTML.format(
        name=html.escape(s.name),
        sid=html.escape(s.shipment_id),
        product=html.escape(s.product),
        origin=html.escape(s.origin),
        destination=html.escape(s.destination),
        sensor=html.escape(s.sensor_id),
        range=html.escape(s.safe_range),
        status=html.escape(result.status),
        status_css=STATUS_CSS[result.status],
        latest=f"{result.current_temp_c:g}",
        max=f"{result.max_temp_c:g}",
        min=f"{result.min_temp_c:g}",
        timeout=html.escape(format_duration(result.time_out_minutes)),
        verdict=html.escape(result.verdict),
        verdict_css=VERDICT_CSS[result.verdict],
        reason=html.escape(result.reason),
        breach_box=breach_box,
        log_rows=log_rows,
    )


def _render_alerts() -> str:
    report = fleet_report()
    items = "".join(
        f"<li>{html.escape(a.message)}</li>" for a in report.alerts
    ) or "<li>No alerts — no shipment went out of range.</li>"
    return ALERTS_HTML.format(count=len(report.alerts), items=items)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet
        pass

    def _send(self, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802 - http.server naming
        query = urllib.parse.parse_qs(
            urllib.parse.urlsplit(self.path).query)
        shipment = query.get("shipment", [None])[0]
        view = query.get("view", [None])[0]
        if shipment:
            content = _render_detail(shipment)
        elif view == "alerts":
            content = _render_alerts()
        else:
            content = _render_fleet()
        self._send(PAGE_HTML.format(content=content))


def main() -> None:
    parser = argparse.ArgumentParser(description="ColdChain Guard web UI")
    parser.add_argument("--port", type=int, default=8018)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Serving on http://{args.host}:{args.port} — press Ctrl+C to stop")
    server.serve_forever()


if __name__ == "__main__":
    main()
