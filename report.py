"""report.py - writes the analysis results to JSON, TXT and HTML files."""
import html
import json
import math
from datetime import datetime

CSS = """
body{font-family:Segoe UI,Arial,sans-serif;background:#f4f5f9;color:#222;margin:0;padding:24px}
h1{margin-top:0} h2{margin-bottom:6px}
.sub{color:#666;margin-bottom:20px}
section{background:#fff;border-radius:12px;padding:20px;margin-bottom:24px;box-shadow:0 2px 8px #0001}
.cards{display:flex;gap:12px;flex-wrap:wrap;margin:14px 0}
.card{background:#eef0ff;border-radius:10px;padding:12px 18px;min-width:90px;text-align:center}
.card b{display:block;font-size:24px}
.bar-row{display:flex;align-items:center;gap:10px;margin:5px 0}
.bar-name{width:180px;font-family:monospace;font-size:13px}
.bar-track{flex:1;background:#eee;border-radius:6px;height:16px}
.bar{height:16px;border-radius:6px}
.bar-val{width:30px;font-weight:bold}
table{border-collapse:collapse;width:100%;margin:10px 0}
th,td{border-bottom:1px solid #ddd;padding:6px 10px;text-align:left;font-size:14px}
th{background:#f0f0f0}
.warn{background:#fff6e5;border-left:4px solid #f39c12;padding:6px 10px;margin:5px 0;border-radius:4px}
.bad{color:#c0392b;font-weight:bold}
.good{color:#27ae60;font-weight:bold}
.callgraph{width:100%;max-width:460px;display:block;margin:auto}
code{background:#eee;padding:2px 5px;border-radius:4px}
"""


def complexity_color(value):
    if value <= 5:
        return "#2ecc71"
    if value <= 10:
        return "#f1c40f"
    return "#e74c3c"


def health_label(score):
    if score >= 80:
        return "good"
    return "bad" if score < 60 else ""


def build_call_svg(functions):
    """Draws the function call map: circles for functions, arrows for calls."""
    names = list(dict.fromkeys(fn["name"] for fn in functions))
    if len(names) < 2:
        return ""
    size = 460
    cx = cy = size / 2
    radius = size / 2 - 70
    pos = {}
    for i, name in enumerate(names):
        angle = 2 * math.pi * i / len(names) - math.pi / 2
        pos[name] = (cx + radius * math.cos(angle), cy + radius * math.sin(angle))

    parts = [f'<svg viewBox="0 0 {size} {size}" class="callgraph">',
             '<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="6" '
             'refY="3" orient="auto"><path d="M0,0 L6,3 L0,6 z" fill="#888"/>'
             '</marker></defs>']
    for fn in functions:
        for target in fn["calls"]:
            if target not in pos or fn["name"] not in pos:
                continue
            x1, y1 = pos[fn["name"]]
            x2, y2 = pos[target]
            dist = math.hypot(x2 - x1, y2 - y1)
            if dist == 0:
                continue
            ex = x2 - (x2 - x1) / dist * 20
            ey = y2 - (y2 - y1) / dist * 20
            parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" '
                         f'stroke="#888" stroke-width="1.5" marker-end="url(#arrow)"/>')
    for name, (x, y) in pos.items():
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="16" fill="#4f46e5"/>')
        parts.append(f'<text x="{x:.1f}" y="{y + 31:.1f}" text-anchor="middle" '
                     f'font-size="11" fill="#222">{html.escape(name)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def file_section(r):
    esc = html.escape
    if "error" in r:
        return (f'<section><h2>{esc(r["file"])}</h2>'
                f'<p class="bad">⚠ {esc(r["error"])}</p></section>')

    lines = r["lines"]
    funcs = r["functions"]
    max_c = max([fn["complexity"] for fn in funcs] + [1])

    cards = (f'<div class="card"><b>{lines["code"]}</b>code lines</div>'
             f'<div class="card"><b>{len(funcs)}</b>functions</div>'
             f'<div class="card"><b>{len(r["classes"])}</b>classes</div>'
             f'<div class="card"><b>{lines["comments"]}</b>comments</div>'
             f'<div class="card"><b class="{health_label(r["health_score"])}">'
             f'{r["health_score"]}/100</b>health</div>')

    bars = ""
    for fn in sorted(funcs, key=lambda x: -x["complexity"]):
        width = int(fn["complexity"] / max_c * 100)
        bars += (f'<div class="bar-row"><span class="bar-name">{esc(fn["name"])}()</span>'
                 f'<div class="bar-track"><div class="bar" style="width:{width}%;'
                 f'background:{complexity_color(fn["complexity"])}"></div></div>'
                 f'<span class="bar-val">{fn["complexity"]}</span></div>')

    rows = ""
    for fn in funcs:
        doc = "✔" if fn["has_docstring"] else "✘"
        rows += (f'<tr><td><code>{esc(fn["name"])}</code></td><td>{fn["line"]}</td>'
                 f'<td>{fn["length"]}</td><td>{fn["args"]}</td>'
                 f'<td>{fn["complexity"]}</td><td>{fn["depth"]}</td><td>{doc}</td></tr>')

    call_map = ""
    for fn in funcs:
        if fn["calls"]:
            call_map += (f'<li><code>{esc(fn["name"])}</code> → '
                         + ", ".join(f"<code>{esc(c)}</code>" for c in fn["calls"])
                         + "</li>")
    call_map = f"<ul>{call_map}</ul>" if call_map else "<p>No function calls between functions.</p>"

    warns = "".join(f'<div class="warn">⚠ {esc(w)}</div>' for w in r["warnings"])
    if not warns:
        warns = '<p class="good">✔ No warnings. Clean code!</p>'

    return f"""
<section>
  <h2>📄 {esc(r["file"])}</h2>
  <div class="cards">{cards}</div>
  <h3>Complexity per function</h3>{bars}
  <h3>Function details</h3>
  <table><tr><th>Name</th><th>Line</th><th>Length</th><th>Args</th>
  <th>Complexity</th><th>Nesting</th><th>Docstring</th></tr>{rows}</table>
  <h3>Call map</h3>{call_map}{build_call_svg(funcs)}
  <h3>Warnings</h3>{warns}
</section>"""


def save_json(results, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=4)


def save_text(results, path):
    with open(path, "w", encoding="utf-8") as f:
        f.write("CODE X-RAY SUMMARY\n")
        f.write(f"Generated: {datetime.now():%Y-%m-%d %H:%M:%S}\n")
        f.write("=" * 50 + "\n\n")
        for r in results:
            f.write(f"File: {r['file']}\n")
            if "error" in r:
                f.write(f"  ERROR: {r['error']}\n\n")
                continue
            f.write(f"  Lines of code: {r['lines']['code']}   "
                    f"Functions: {len(r['functions'])}   Classes: {len(r['classes'])}\n")
            f.write(f"  Health score: {r['health_score']}/100\n")
            for w in r["warnings"]:
                f.write(f"  ! {w}\n")
            f.write("\n")


def save_html(results, path):
    esc = html.escape
    good = [r for r in results if "error" not in r]
    ranking = ""
    for r in sorted(good, key=lambda x: x["health_score"]):
        ranking += (f'<tr><td>{esc(r["file"])}</td>'
                    f'<td class="{health_label(r["health_score"])}">{r["health_score"]}/100</td>'
                    f'<td>{len(r["functions"])}</td><td>{len(r["warnings"])}</td></tr>')

    page = (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>Code X-Ray Report</title>'
            f'<style>{CSS}</style></head><body>'
            f'<h1>🔬 Code X-Ray Report</h1>'
            f'<div class="sub">Generated {datetime.now():%d %b %Y, %H:%M} · '
            f'{len(results)} file(s) analyzed</div>')
    if len(good) > 1:
        page += ('<section><h2>🏆 Messiest to cleanest</h2><table><tr><th>File</th>'
                 f'<th>Health</th><th>Functions</th><th>Warnings</th></tr>{ranking}</table></section>')
    page += "".join(file_section(r) for r in results)
    page += "</body></html>"

    with open(path, "w", encoding="utf-8") as f:
        f.write(page)