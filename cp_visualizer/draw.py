"""Renderers: graphs, trees, grids, arrays, DP tables and interval sets -> SVG Canvas."""
import math

from . import layout as L
from .svg import EDGE, HIGHLIGHT, NODE_FILL, NODE_STROKE, PALETTE, Canvas, heat, text_color

NODE_R = 14


def _fmt(v):
    if isinstance(v, float):
        if math.isinf(v):
            return "∞" if v > 0 else "-∞"
        return ("%.3f" % v).rstrip("0").rstrip(".")
    return str(v)


def graph_positions(graph, mode, width, height):
    n, edges = graph.n, graph.edges
    if mode == "auto":
        if not graph.directed and L.is_tree(n, edges):
            mode = "tree"
        elif graph.directed and len(edges) == n - 1 and all(sum(1 for _, v, _ in edges if v == x) <= 1
                                                           for x in range(n)):
            mode = "tree"
        elif graph.directed:
            mode = "layered"
        else:
            mode = "force" if n <= 150 else "circle"
    if mode == "tree":
        return L.forest_layout(n, edges, width, height, directed=graph.directed)
    if mode == "layered":
        return L.layered_layout(n, edges, width, height)
    if mode == "circle":
        return L.circle_layout(n, width, height)
    if mode == "force":
        return L.force_layout(n, edges, width, height)
    raise ValueError("unknown layout %r" % mode)


def render_graph(graph, layout="auto", width=640, height=480, highlight_nodes=(), highlight_edges=(),
                 node_colors=None, labels=None, title=None):
    """highlight_edges: pairs (u, v) in the graph's own numbering; node_colors: {vertex: colour}."""
    c = Canvas(width, height)
    pos = graph_positions(graph, layout, width, height - (20 if title else 0))
    if title:
        pos = [(x, y + 20) for x, y in pos]
        c.text(width / 2, 14, title, size=14, font_weight="bold")
    b = graph.base
    hl_edges = {(u - b, v - b) for u, v in highlight_edges}
    if not graph.directed:
        hl_edges |= {(v, u) for u, v in hl_edges}
    hl_nodes = {u - b for u in highlight_nodes}
    pair_count = {}
    for u, v, w in graph.edges:
        key = (min(u, v), max(u, v))
        k = pair_count.get(key, 0)
        pair_count[key] = k + 1
        color = HIGHLIGHT if (u, v) in hl_edges else EDGE
        width_px = 3 if (u, v) in hl_edges else 1.5
        x1, y1 = pos[u]
        x2, y2 = pos[v]
        if u == v:
            c.path("M%.1f,%.1f c-18,-34 18,-34 0,0" % (x1, y1 - NODE_R + 2), fill="none", stroke=color,
                   stroke_width=width_px)
            if w is not None:
                c.text(x1, y1 - NODE_R - 26, _fmt(w), size=11)
            continue
        dx, dy = x2 - x1, y2 - y1
        d = math.hypot(dx, dy) or 1
        ux, uy = dx / d, dy / d
        sx, sy = x1 + ux * NODE_R, y1 + uy * NODE_R
        ex, ey = x2 - ux * (NODE_R + (2 if graph.directed else 0)), y2 - uy * (NODE_R + (2 if graph.directed else 0))
        bend = 0 if k == 0 else 18 * ((k + 1) // 2) * (1 if k % 2 else -1)
        if graph.directed and any(a == v and bb == u for a, bb, _ in graph.edges):
            bend = bend or 14                                   # antiparallel pair: curve both arcs
        mx, my = (sx + ex) / 2 - uy * bend, (sy + ey) / 2 + ux * bend
        marker = c.arrow(color) if graph.directed else None
        if bend:
            c.path("M%.1f,%.1f Q%.1f,%.1f %.1f,%.1f" % (sx, sy, mx, my, ex, ey), fill="none", stroke=color,
                   stroke_width=width_px, marker_end=marker)
        else:
            c.line(sx, sy, ex, ey, stroke=color, stroke_width=width_px, marker_end=marker)
        if w is not None:
            lx, ly = (sx + ex) / 2 - uy * (bend / 2 + 8), (sy + ey) / 2 + ux * (bend / 2 + 8)
            c.rect(lx - 12, ly - 8, 24, 16, fill="white", opacity=0.85)
            c.text(lx, ly, _fmt(w), size=11, fill="#333")
    for u in range(graph.n):
        x, y = pos[u]
        fill = (node_colors or {}).get(u + b, HIGHLIGHT if u in hl_nodes else NODE_FILL)
        c.circle(x, y, NODE_R, fill=fill, stroke=NODE_STROKE, stroke_width=1.5)
        label = (labels or {}).get(u + b, str(u + b))
        c.text(x, y, label, size=12 if len(label) < 3 else 9, fill=text_color(fill))
    return c


def render_tree(children, root=0, base=0, width=640, height=420, labels=None, highlight=()):
    edges = [(u, v) for u in range(len(children)) for v in children[u]]
    c = Canvas(width, height)
    pos_map = L.tree_layout(children, root, width, height)
    for u, v in edges:
        c.line(pos_map[u][0], pos_map[u][1], pos_map[v][0], pos_map[v][1], stroke=EDGE, stroke_width=1.5)
    for u, (x, y) in pos_map.items():
        fill = HIGHLIGHT if (u + base) in highlight else NODE_FILL
        c.circle(x, y, NODE_R, fill=fill, stroke=NODE_STROKE, stroke_width=1.5)
        c.text(x, y, (labels or {}).get(u + base, str(u + base)), fill=text_color(fill))
    return c


GRID_COLORS = {"#": "#333333", ".": "#ffffff", "S": "#59a14f", "E": "#e15759", "T": "#e15759", "G": "#e15759",
               "*": "#edc948", "X": "#9c755f", "@": "#4e79a7", "o": "#76b7b2"}


def render_grid(grid, cell=26, path=(), marks=None, show_text=None, coords=True, title=None):
    """grid: list of rows (lists of single characters or tokens). Numbers are heat-coloured."""
    h, w = len(grid), max((len(r) for r in grid), default=0)
    off_x, off_y = (22 if coords else 4), (22 if coords else 4) + (20 if title else 0)
    c = Canvas(off_x + w * cell + 6, off_y + h * cell + 6)
    if title:
        c.text(c.width / 2, 12, title, size=14, font_weight="bold")
    nums = [float(t) for r in grid for t in r if _is_num(t)]
    lo, hi = (min(nums), max(nums)) if nums else (0, 1)
    for i, row in enumerate(grid):
        for j, t in enumerate(row):
            if (i, j) in (marks or {}):
                fill = marks[(i, j)]
            elif _is_num(t):
                fill = heat(float(t), lo, hi)
            else:
                fill = GRID_COLORS.get(t, PALETTE[ord(t[0]) % len(PALETTE)] if t else "#ffffff")
            c.rect(off_x + j * cell, off_y + i * cell, cell, cell, fill=fill, stroke="#bbbbbb", stroke_width=0.5)
            show = show_text if show_text is not None else (len(t) > 0 and t not in "#.")
            if show:
                c.text(off_x + j * cell + cell / 2, off_y + i * cell + cell / 2, t, size=max(8, cell // 2 - 1),
                       fill=text_color(fill))
    if coords:
        for j in range(w):
            c.text(off_x + j * cell + cell / 2, off_y - 9, str(j), size=9, fill="#666")
        for i in range(h):
            c.text(off_x - 10, off_y + i * cell + cell / 2, str(i), size=9, fill="#666")
    if path:
        pts = [(off_x + cc * cell + cell / 2, off_y + r * cell + cell / 2) for r, cc in path]
        c.polyline(pts, stroke=HIGHLIGHT, stroke_width=3, stroke_linejoin="round", opacity=0.85)
        c.circle(pts[0][0], pts[0][1], 4, fill=HIGHLIGHT)
    return c


def _is_num(t):
    try:
        float(t)
        return True
    except (TypeError, ValueError):
        return False


def render_array(values, highlights=None, pointers=None, cell=44, title=None, ranges=()):
    """pointers: {name: index} drawn as labelled arrows above the cells; ranges: [(l, r, colour)] brackets
    below the indices (inclusive), e.g. a sliding window or a segment-tree node."""
    n = len(values)
    top = 50 if pointers else 16
    top += 20 if title else 0
    bottom = 30 + 14 * len(ranges)
    c = Canvas(max(120, 20 + n * cell), top + cell + bottom)
    if title:
        c.text(c.width / 2, 12, title, size=14, font_weight="bold")
    hl = highlights or {}
    for i, v in enumerate(values):
        fill = hl.get(i, "#ffffff")
        c.rect(10 + i * cell, top, cell, cell, fill=fill, stroke="#555", stroke_width=1)
        s = _fmt(v)
        c.text(10 + i * cell + cell / 2, top + cell / 2, s, size=14 if len(s) <= 4 else 10, fill=text_color(fill))
        c.text(10 + i * cell + cell / 2, top + cell + 11, str(i), size=10, fill="#777")
    by_index = {}
    for name, idx in (pointers or {}).items():
        by_index.setdefault(idx, []).append(name)
    for idx, names in by_index.items():
        x = 10 + idx * cell + cell / 2 if 0 <= idx < n else (10 + n * cell + 10 if idx >= n else 4)
        c.line(x, top - 22, x, top - 3, stroke=HIGHLIGHT, stroke_width=2, marker_end=c.arrow(HIGHLIGHT))
        c.text(x, top - 32, ",".join(names), size=12, fill=HIGHLIGHT)
    for k, (l, r, color) in enumerate(ranges):
        y = top + cell + 22 + 14 * k
        x1, x2 = 10 + l * cell + 3, 10 + (r + 1) * cell - 3
        c.path("M%.1f,%.1f v6 H%.1f v-6" % (x1, y - 6, x2), fill="none", stroke=color, stroke_width=2)
    return c


def render_table(table, row_labels=None, col_labels=None, highlight=(), cell_w=46, cell_h=28, heatmap=True,
                 title=None, path=()):
    """DP tables: numbers heat-coloured, infinities/blank greyed, highlighted cells outlined; `path` is a
    list of (i, j) cells (e.g. the reconstructed optimal path) drawn on top."""
    rows = len(table)
    cols = max((len(r) for r in table), default=0)
    lw = 40 if row_labels is not None else 26
    th = (26 if col_labels is not None else 20) + (20 if title else 0)
    c = Canvas(lw + cols * cell_w + 8, th + rows * cell_h + 8)
    if title:
        c.text(c.width / 2, 12, title, size=14, font_weight="bold")
    finite = [float(v) for r in table for v in r if _is_num(v) and not math.isinf(float(v))]
    lo, hi = (min(finite), max(finite)) if finite else (0, 1)
    marked = set(highlight) | set(path)
    for i, row in enumerate(table):
        for j in range(cols):
            v = row[j] if j < len(row) else ""
            x, y = lw + j * cell_w, th + i * cell_h
            if _is_num(v) and not math.isinf(float(v)):
                fill = heat(float(v), lo, hi) if heatmap else "#ffffff"
            elif v in ("", None):
                fill = "#f4f4f4"
            else:
                fill = "#dddddd"
            c.rect(x, y, cell_w, cell_h, fill=fill, stroke="#aaaaaa", stroke_width=0.6)
            c.text(x + cell_w / 2, y + cell_h / 2, _fmt(v) if v is not None else "", size=11, fill=text_color(fill))
            if (i, j) in marked:
                c.rect(x + 1.5, y + 1.5, cell_w - 3, cell_h - 3, fill="none", stroke=HIGHLIGHT, stroke_width=2.5)
    labels_c = col_labels if col_labels is not None else list(range(cols))
    for j, lab in enumerate(labels_c[:cols]):
        c.text(lw + j * cell_w + cell_w / 2, th - 9, str(lab), size=10, fill="#555")
    labels_r = row_labels if row_labels is not None else list(range(rows))
    for i, lab in enumerate(labels_r[:rows]):
        c.text(lw - 6, th + i * cell_h + cell_h / 2, str(lab), size=10, fill="#555", anchor="end")
    if len(path) > 1:
        pts = [(lw + j * cell_w + cell_w / 2, th + i * cell_h + cell_h / 2) for i, j in path]
        c.polyline(pts, stroke=HIGHLIGHT, stroke_width=2, opacity=0.6)
    return c


def assign_lanes(intervals):
    """Greedy interval partitioning (minimum number of lanes for closed intervals)."""
    import heapq
    order = sorted(range(len(intervals)), key=lambda i: (intervals[i][0], intervals[i][1]))
    lanes = [0] * len(intervals)
    heap, free, count = [], [], 0          # heap of (end, lane)
    for i in order:
        a, b = intervals[i][0], intervals[i][1]
        while heap and heap[0][0] < a:
            heapq.heappush(free, heapq.heappop(heap)[1])
        if free:
            lane = heapq.heappop(free)
        else:
            lane, count = count, count + 1
        lanes[i] = lane
        heapq.heappush(heap, (b, lane))
    return lanes


def render_intervals(intervals, width=640, lane_h=24, title=None, highlight=()):
    """intervals: (start, end[, label]) tuples. Overlapping intervals go to different lanes."""
    lanes = assign_lanes(intervals)
    nl = max(lanes) + 1 if lanes else 1
    top = 20 + (20 if title else 0)
    c = Canvas(width, top + nl * lane_h + 40)
    if title:
        c.text(width / 2, 12, title, size=14, font_weight="bold")
    if not intervals:
        return c
    lo = min(iv[0] for iv in intervals)
    hi = max(iv[1] for iv in intervals)
    span = (hi - lo) or 1

    def px(x):
        return 30 + (x - lo) / span * (width - 60)
    axis_y = top + nl * lane_h + 10
    c.line(px(lo), axis_y, px(hi), axis_y, stroke="#555")
    ticks = _nice_ticks(lo, hi)
    for t in ticks:
        c.line(px(t), axis_y, px(t), axis_y + 5, stroke="#555")
        c.text(px(t), axis_y + 15, _fmt(t), size=10, fill="#555")
    for i, iv in enumerate(intervals):
        a, b = iv[0], iv[1]
        label = iv[2] if len(iv) > 2 and iv[2] else "[%s, %s]" % (_fmt(a), _fmt(b))
        y = top + lanes[i] * lane_h
        color = HIGHLIGHT if i in highlight else PALETTE[i % len(PALETTE)]
        w = max(3, px(b) - px(a))
        c.rect(px(a), y + 3, w, lane_h - 6, fill=color, rx=4, opacity=0.85)
        if w > 7 * len(label):
            c.text(px(a) + w / 2, y + lane_h / 2, label, size=10, fill=text_color(color))
    return c


def _nice_ticks(lo, hi, target=8):
    span = hi - lo
    if span <= 0:
        return [lo]
    raw = span / target
    mag = 10 ** math.floor(math.log10(raw))
    step = min((m * mag for m in (1, 2, 5, 10) if m * mag >= raw), default=mag)
    start = math.ceil(lo / step) * step
    out, t = [], start
    while t <= hi + 1e-9:
        out.append(round(t, 10))
        t += step
    return out
