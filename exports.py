"""Offline report. Render charts locally, escape labels and cell values."""
import html
import math
import pandas as pd

def esc(value):
    return html.escape(str(value))


def svg(table,kind):
    if kind not in ("bar","line") or table.shape[1]<2:
        return ""
    points = [(str(a),float(b)) for a,b in table.iloc[:50,:2].itertuples(index=False,name=None)
              if pd.notna(b) and math.isfinite(float(b))]
    if len(points)<2:
        return ""
    vals=[x[1] for x in points]
    lo,hi=min(0,min(vals)),max(0,max(vals))
    def y(v):
        return 210-178*(v-lo)/(hi-lo or 1)
    dx=740/len(points)
    parts=['<svg viewBox="0 0 850 275" role="img" aria-label="分组结果">']
    for tick in {lo,hi,0}:
        parts.append(f'<path stroke="#d8e6e5" d="M85 {y(tick)}h740"/><text x="78" y="{y(tick)+4}" text-anchor="end">{tick:,.2f}</text>')
    coords=[]
    for i,(label,v) in enumerate(points):
        x=85+dx*(i+.5)
        coords.append(f"{x},{y(v)}")
        title=f"<title>{esc(label)} · {v:,.2f}</title>"
        if kind=="bar":
            parts.append(f'<rect x="{x-dx*.31}" y="{min(y(v),y(0))}" width="{dx*.62}" height="{abs(y(v)-y(0))}" fill="#0c897d">{title}</rect>')
        else:
            parts.append(f'<circle cx="{x}" cy="{y(v)}" r="4" fill="#0c897d">{title}</circle>')
        if i%math.ceil(len(points)/7)==0:
            parts.append(f'<text x="{x}" y="238" text-anchor="middle">{esc(label[:13])}</text>')
    if kind=="line":
        parts.append('<polyline fill="none" stroke="#0c897d" stroke-width="2" points="'+" ".join(coords)+'"/>')
    return "".join(parts)+"</svg><small>图表最多展示前 50 行。悬停查看数值。</small>"


def html_report(r):
    body = ['''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
    <title>DataPilot 分析报告</title><style>
    body{margin:4% auto;max-width:950px;padding:1em;color:#193949;font:16px/1.7 system-ui}
    h1{border-bottom:3px solid #008477;padding-bottom:12px}b,small{color:#00766a}
    article{background:#eff9f6;border-radius:12px;padding:22px;white-space:pre-wrap}
    table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:7px;text-align:left;border-bottom:1px solid #ddd}
    th{background:#edf5f6}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f5f7fa;padding:14px}
    svg{width:100%;font-size:12px}section{overflow:auto}h2{break-after:avoid}tr,svg{break-inside:avoid}
    </style><body><b>DataPilot　/　分析报告</b>''',
    '<h1>'+esc(r['question'])+'</h1><p>'+esc(r['scope'])+'</p>']
    if r.get("summary"):
        body.append("<article><b>模型解读 · 请对照下方数据核验</b><br>"+esc(r["summary"])+"</article>")
    if r.get("error"):
        body.append("<p>存在未完成的步骤。"+esc(r["error"])+"</p>")
    for i,(t,o) in enumerate(zip(r["steps"],r["outputs"]),1):
        body.append(f"<h2>{i}　{esc(t['title'])}</h2><p>{esc(o['text'])}</p>")
        if o["table"] is not None:
            body.append(svg(o["table"],t["chart"]))
            body.append("<section>"+o["table"].to_html(index=False,escape=True,border=0)+"</section>")
        if t["sql"]:
            body.append("<pre>"+esc(t["sql"])+"</pre>")
    return "".join(body)+"</body></html>"
