"""Parsers for the input formats competitive programming problems use."""
import re


class ParseError(Exception):
    pass


def _lines(text):
    return [l for l in (x.strip() for x in text.splitlines()) if l]


def _nums(line):
    try:
        return [int(x) for x in line.split()]
    except ValueError:
        try:
            return [float(x) for x in line.split()]
        except ValueError:
            return None


class Graph:
    def __init__(self, n, edges, base=1, directed=False):
        self.n, self.edges, self.base, self.directed = n, edges, base, directed

    @property
    def weighted(self):
        return any(w is not None for _, _, w in self.edges)

    def adjacency(self):
        adj = [[] for _ in range(self.n)]
        for u, v, w in self.edges:
            adj[u].append((v, w))
            if not self.directed:
                adj[v].append((u, w))
        return adj


def parse_graph(text, directed=False, base=None):
    """Edge list: first line 'n m' (or 'n' for a tree), then 'u v [w]' per line. Vertices become 0-based;
    the original base (0 or 1) is detected automatically unless given."""
    lines = _lines(text)
    if not lines:
        raise ParseError("empty graph input")
    head = _nums(lines[0])
    if not head:
        raise ParseError("first line must contain n [m]")
    n = int(head[0])
    m = int(head[1]) if len(head) > 1 else None
    raw = []
    for line in lines[1:]:
        nums = _nums(line)
        if not nums or len(nums) < 2:
            continue
        raw.append((int(nums[0]), int(nums[1]), nums[2] if len(nums) > 2 else None))
        if m is not None and len(raw) == m:
            break
    if base is None:
        verts = [x for u, v, _ in raw for x in (u, v)]
        base = 0 if 0 in verts else 1
    edges = []
    for u, v, w in raw:
        u, v = u - base, v - base
        if not (0 <= u < n and 0 <= v < n):
            raise ParseError("vertex out of range in edge %d %d" % (u + base, v + base))
        edges.append((u, v, w))
    return Graph(n, edges, base, directed)


def parse_parents(text, base=None):
    """Parent array: 'n' then either n-1 parents of vertices 2..n, or n parents with a root marked 0/-1."""
    lines = _lines(text)
    n = int(lines[0].split()[0])
    vals = [int(x) for l in lines[1:] for x in l.split()]
    if len(vals) == n - 1:
        if base is None:
            base = 0 if 0 in vals else 1
        edges = [(p - base, v + 1, None) for v, p in enumerate(vals)]
        return Graph(n, edges, base, True)
    if len(vals) == n:
        if base is None:
            base = 0 if -1 in vals else 1
        root_mark = -1 if base == 0 else 0
        if root_mark not in vals:
            raise ParseError("parent array has no root (expected %d)" % root_mark)
        edges = [(p - base, i, None) for i, p in enumerate(vals) if p != root_mark]
        return Graph(n, edges, base, True)
    raise ParseError("expected %d or %d parents, got %d" % (n - 1, n, len(vals)))


def parse_grid(text):
    """Rows of characters ('#..#') or of space-separated tokens; an optional 'h w' header is skipped."""
    lines = [l.rstrip() for l in text.splitlines() if l.strip()]
    if len(lines) > 1 and re.fullmatch(r"\d+\s+\d+", lines[0].strip()) and int(lines[0].split()[0]) == len(lines) - 1:
        lines = lines[1:]
    rows = []
    for l in lines:
        toks = l.split()
        rows.append(toks if len(toks) > 1 else list(l.strip()))
    width = max((len(r) for r in rows), default=0)
    return [r + ["."] * (width - len(r)) for r in rows]


def parse_array(text):
    toks = text.split()
    if len(toks) > 1 and toks[0].isdigit() and int(toks[0]) == len(toks) - 1:
        toks = toks[1:]
    out = []
    for t in toks:
        try:
            out.append(int(t))
        except ValueError:
            try:
                out.append(float(t))
            except ValueError:
                out.append(t)
    return out


def parse_matrix(text):
    lines = _lines(text)
    head = _nums(lines[0]) if lines else None
    if head and len(head) == 2 and len(lines) - 1 == head[0] and all(len(l.split()) == head[1] for l in lines[1:]):
        lines = lines[1:]
    rows = []
    for l in lines:
        row = []
        for t in l.split():
            try:
                row.append(int(t))
            except ValueError:
                try:
                    row.append(float(t))
                except ValueError:
                    row.append(t)
        rows.append(row)
    return rows


def parse_intervals(text):
    lines = _lines(text)
    if lines and len(lines[0].split()) == 1 and lines[0].isdigit():
        lines = lines[1:]
    out = []
    for l in lines:
        parts = l.split()
        if len(parts) < 2:
            raise ParseError("interval line needs two numbers: %r" % l)
        a, b = float(parts[0]), float(parts[1])
        label = " ".join(parts[2:]) or None
        out.append((min(a, b), max(a, b), label))
    return out
