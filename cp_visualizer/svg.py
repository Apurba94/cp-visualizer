"""A tiny SVG builder plus colour helpers."""
import html

PALETTE = ["#4e79a7", "#f28e2b", "#e15759", "#76b7b2", "#59a14f", "#edc948", "#b07aa1", "#ff9da7", "#9c755f",
           "#bab0ac"]
HIGHLIGHT = "#e15759"
NODE_FILL = "#eaf1fb"
NODE_STROKE = "#4e79a7"
EDGE = "#7f7f7f"


def _attrs(kw):
    parts = []
    for k, v in kw.items():
        if v is None:
            continue
        name = k.rstrip("_").replace("_", "-")
        parts.append('%s="%s"' % (name, html.escape(str(v), quote=True)))
    return " ".join(parts)


class Canvas:
    def __init__(self, width, height, background="white", font="sans-serif"):
        self.width, self.height = int(width), int(height)
        self.items, self.defs = [], []
        self._markers = {}
        self.background, self.font = background, font

    def add(self, tag, content=None, **kw):
        a = _attrs(kw)
        if content is None:
            self.items.append("<%s %s/>" % (tag, a))
        else:
            self.items.append("<%s %s>%s</%s>" % (tag, a, html.escape(str(content)), tag))
        return self

    def rect(self, x, y, w, h, **kw):
        return self.add("rect", x="%.1f" % x, y="%.1f" % y, width="%.1f" % w, height="%.1f" % h, **kw)

    def circle(self, cx, cy, r, **kw):
        return self.add("circle", cx="%.1f" % cx, cy="%.1f" % cy, r="%.1f" % r, **kw)

    def line(self, x1, y1, x2, y2, **kw):
        return self.add("line", x1="%.1f" % x1, y1="%.1f" % y1, x2="%.1f" % x2, y2="%.1f" % y2, **kw)

    def text(self, x, y, s, size=12, anchor="middle", **kw):
        kw.setdefault("dominant_baseline", "central")
        return self.add("text", s, x="%.1f" % x, y="%.1f" % y, font_size=size, text_anchor=anchor, **kw)

    def path(self, d, **kw):
        return self.add("path", d=d, **kw)

    def polyline(self, points, **kw):
        kw.setdefault("fill", "none")
        return self.add("polyline", points=" ".join("%.1f,%.1f" % p for p in points), **kw)

    def arrow(self, color=EDGE):
        """Return the id of an arrow-head marker in this colour (created on first use)."""
        if color not in self._markers:
            mid = "arrow%d" % len(self._markers)
            self._markers[color] = mid
            self.defs.append('<marker id="%s" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                             'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="%s"/></marker>'
                             % (mid, html.escape(color)))
        return "url(#%s)" % self._markers[color]

    def to_svg(self):
        head = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
                'font-family="%s">' % (self.width, self.height, self.width, self.height, html.escape(self.font)))
        body = []
        if self.defs:
            body.append("<defs>%s</defs>" % "".join(self.defs))
        if self.background:
            body.append('<rect width="100%%" height="100%%" fill="%s"/>' % html.escape(self.background))
        return "\n".join([head] + body + self.items + ["</svg>"])

    def save(self, path):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.to_svg())
        return path


def _hex(c):
    c = c.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def lerp_color(a, b, t):
    t = max(0.0, min(1.0, t))
    ra, rb = _hex(a), _hex(b)
    return "#%02x%02x%02x" % tuple(int(round(x + (y - x) * t)) for x, y in zip(ra, rb))


def heat(value, lo, hi, cold="#ffffff", hot="#2b6cb0"):
    if hi <= lo:
        return lerp_color(cold, hot, 0.5)
    return lerp_color(cold, hot, (value - lo) / (hi - lo))


def text_color(fill):
    r, g, b = _hex(fill)
    return "#000000" if 0.299 * r + 0.587 * g + 0.114 * b > 140 else "#ffffff"
