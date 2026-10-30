"""HTML pages: a gallery of SVG figures and an interactive step-through view of an execution trace."""
import html
import json

from .tracer import line_counts

STYLE = ("body{font-family:system-ui,sans-serif;margin:24px;color:#222}h1{font-size:20px}"
         "figure{display:inline-block;margin:10px;vertical-align:top}figcaption{font-size:13px;color:#555}")


def gallery(title, figures):
    """figures: [(caption, svg_string)]"""
    items = "".join("<figure>%s<figcaption>%s</figcaption></figure>" % (svg, html.escape(cap)) for cap, svg in figures)
    return ("<!doctype html><html><head><meta charset='utf-8'><title>%s</title><style>%s</style></head>"
            "<body><h1>%s</h1>%s</body></html>" % (html.escape(title), STYLE, html.escape(title), items))


TRACE_CSS = """
body{font-family:system-ui,sans-serif;margin:0;color:#222}
header{padding:10px 16px;background:#f3f5f8;border-bottom:1px solid #ddd;display:flex;gap:10px;align-items:center}
main{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);gap:0;height:calc(100vh - 54px)}
#code{overflow:auto;font:13px/1.5 ui-monospace,Consolas,monospace;border-right:1px solid #ddd}
.ln{display:flex;white-space:pre}.ln .no{width:44px;text-align:right;color:#999;padding-right:8px;user-select:none}
.ln .hits{width:46px;color:#b07aa1;font-size:11px;text-align:right;padding-right:6px}
.ln.cur{background:#fff3c4}.ln.prev{background:#f4f9ff}
#side{overflow:auto;padding:10px 14px}
table{border-collapse:collapse;width:100%;font:12px ui-monospace,Consolas,monospace}
td{border-bottom:1px solid #eee;padding:3px 6px;vertical-align:top;word-break:break-all}
tr.chg td{background:#e8f6e8;font-weight:bold}
pre{background:#f7f7f7;padding:8px;white-space:pre-wrap;font-size:12px;max-height:200px;overflow:auto}
input[type=range]{flex:1}
.ev{font-size:12px;color:#555}
"""

TRACE_JS = """
const S = DATA.steps, SRC = DATA.source, OUT = DATA.output;
let cur = 0;
const code = document.getElementById('code');
SRC.forEach((t, i) => {
  const d = document.createElement('div'); d.className = 'ln'; d.id = 'l' + (i + 1);
  d.innerHTML = '<span class="hits">' + (DATA.hits[i + 1] ? DATA.hits[i + 1] + 'x' : '') + '</span>' +
                '<span class="no">' + (i + 1) + '</span><span></span>';
  d.lastChild.textContent = t; code.appendChild(d);
});
const slider = document.getElementById('slider');
slider.max = Math.max(0, S.length - 1);
function show(i) {
  cur = Math.max(0, Math.min(S.length - 1, i)); slider.value = cur;
  document.querySelectorAll('.ln.cur,.ln.prev').forEach(e => e.classList.remove('cur', 'prev'));
  const s = S[cur]; if (!s) return;
  if (cur > 0) { const p = document.getElementById('l' + S[cur - 1].line); if (p) p.classList.add('prev'); }
  const el = document.getElementById('l' + s.line);
  if (el) { el.classList.add('cur'); el.scrollIntoView({block: 'nearest'}); }
  document.getElementById('pos').textContent = (cur + 1) + ' / ' + S.length;
  document.getElementById('ev').textContent = s.event + ' in ' + s.func + '() at line ' + s.line +
      ', depth ' + s.depth + (s.value !== null ? '  value = ' + s.value : '');
  const tb = document.getElementById('vars'); tb.innerHTML = '';
  Object.keys(s.locals).sort().forEach(k => {
    const tr = document.createElement('tr'); if (s.changed.includes(k)) tr.className = 'chg';
    const a = document.createElement('td'); a.textContent = k;
    const b = document.createElement('td'); b.textContent = s.locals[k];
    tr.appendChild(a); tr.appendChild(b); tb.appendChild(tr);
  });
  document.getElementById('out').textContent = OUT.slice(0, s.out);
}
function nextChange(dir, name) {
  for (let i = cur + dir; i >= 0 && i < S.length; i += dir) if (S[i].changed.includes(name)) return show(i);
}
document.getElementById('prev').onclick = () => show(cur - 1);
document.getElementById('next').onclick = () => show(cur + 1);
document.getElementById('first').onclick = () => show(0);
document.getElementById('last').onclick = () => show(S.length - 1);
slider.oninput = () => show(+slider.value);
document.addEventListener('keydown', e => {
  if (e.key === 'ArrowRight') show(cur + 1);
  if (e.key === 'ArrowLeft') show(cur - 1);
});
document.getElementById('watch').onchange = e => { if (e.target.value) nextChange(1, e.target.value); };
show(0);
"""


def trace_page(source, steps, output, error=None, title="Execution trace"):
    hits = line_counts(steps)
    names = sorted({k for s in steps for k in s.locals})
    data = {"steps": [s.as_dict() for s in steps], "source": source.splitlines(), "output": output,
            "hits": {str(k): v for k, v in hits.items()}}
    payload = json.dumps(data).replace("</", "<\\/")
    options = "".join("<option>%s</option>" % html.escape(n) for n in names)
    err = "<p style='color:#c00'>%s</p>" % html.escape(error) if error else ""
    return ("<!doctype html><html><head><meta charset='utf-8'><title>%s</title><style>%s</style></head><body>"
            "<header><b>%s</b><button id='first'>&#x23EE;</button><button id='prev'>&#x25C0;</button>"
            "<input type='range' id='slider' min='0' value='0'><button id='next'>&#x25B6;</button>"
            "<button id='last'>&#x23ED;</button><span id='pos'></span>"
            "<select id='watch'><option value=''>next change of...</option>%s</select></header>"
            "<main><div id='code'></div><div id='side'><div class='ev' id='ev'></div>%s"
            "<h3>Variables</h3><table id='vars'></table><h3>Output</h3><pre id='out'></pre></div></main>"
            "<script>const DATA = %s;%s</script></body></html>"
            % (html.escape(title), TRACE_CSS, html.escape(title), options, err, payload, TRACE_JS))
