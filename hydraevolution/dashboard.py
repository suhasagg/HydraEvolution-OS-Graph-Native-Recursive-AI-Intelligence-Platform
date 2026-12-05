"""Static dashboard; every imported string is escaped."""
from html import escape
from pathlib import Path


def render(report):
    rows = []
    for g in report["groups"]:
        rows.append("<tr>"+"".join("<td>"+escape(str(v))+"</td>" for v in (
            g["kind"],g["name"],g["attempts"],g["successes"],f'{g["rate"]:.1%}',
            f'{g["mean_tokens"]:.1f}'))+"</tr>")
    return """<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
    <title>HydraEvolution evidence studio</title><style>
    body{background:#0b1323;color:#e2e8f0;font:16px system-ui;margin:3vw} h1{color:#5eead4}
    table{border-collapse:collapse;width:100%}td,th{padding:12px;border-bottom:1px solid #334155;text-align:left}
    .metric{font-size:24px;color:#99f6e4}section{overflow:auto}</style>
    <h1>HydraEvolution • Evidence Studio</h1><p>Imported observations, not causal or autonomous improvement claims.</p>
    """+f'<p class="metric">{report["traces"]} traces • {report["nodes"]} nodes • {report["edges"]} edges • {report["pending"]} pending</p>'+"""
    <section><table><thead><tr><th>Group</th><th>Name</th><th>Attempts</th><th>Successes</th><th>Rate</th><th>Mean tokens</th></tr></thead><tbody>
    """+"".join(rows)+"</tbody></table></section></html>"


def save(report, path):
    Path(path).write_text(render(report),encoding="utf-8")
