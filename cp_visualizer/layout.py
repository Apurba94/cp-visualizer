"""Graph layouts: circle, force-directed (Fruchterman-Reingold), tidy rooted trees, layered DAGs."""
import math
import random
from collections import deque


def circle_layout(n, width, height, margin=30):
    cx, cy = width / 2, height / 2
    r = max(10, min(width, height) / 2 - margin)
    if n == 1:
        return [(cx, cy)]
    return [(cx + r * math.cos(2 * math.pi * i / n - math.pi / 2), cy + r * math.sin(2 * math.pi * i / n - math.pi / 2))
            for i in range(n)]


def force_layout(n, edges, width, height, iterations=300, seed=1, margin=30):
    """Fruchterman-Reingold with a cooling schedule; deterministic for a given seed."""
    if n == 0:
        return []
    rng = random.Random(seed)
    pos = [[rng.uniform(margin, width - margin), rng.uniform(margin, height - margin)] for _ in range(n)]
    area = (width - 2 * margin) * (height - 2 * margin)
    k = math.sqrt(area / n)
    temp = width / 10
    pairs = [(u, v) for u, v, _ in edges if u != v]
    for it in range(iterations):
        disp = [[0.0, 0.0] for _ in range(n)]
        for i in range(n):
            xi, yi = pos[i]
            for j in range(i + 1, n):
                dx, dy = xi - pos[j][0], yi - pos[j][1]
                d = math.hypot(dx, dy) or 0.01
                f = k * k / d
                disp[i][0] += dx / d * f
                disp[i][1] += dy / d * f
                disp[j][0] -= dx / d * f
                disp[j][1] -= dy / d * f
        for u, v in pairs:
            dx, dy = pos[u][0] - pos[v][0], pos[u][1] - pos[v][1]
            d = math.hypot(dx, dy) or 0.01
            f = d * d / k
            disp[u][0] -= dx / d * f
            disp[u][1] -= dy / d * f
            disp[v][0] += dx / d * f
            disp[v][1] += dy / d * f
        for i in range(n):
            dx, dy = disp[i]
            d = math.hypot(dx, dy) or 0.01
            step = min(d, temp)
            pos[i][0] = min(width - margin, max(margin, pos[i][0] + dx / d * step))
            pos[i][1] = min(height - margin, max(margin, pos[i][1] + dy / d * step))
        temp = max(0.5, temp * 0.97)
    return [tuple(p) for p in pos]


def bfs_tree(n, edges, root=0):
    """Children lists of the BFS tree of an undirected graph (edges as (u, v, w))."""
    adj = [[] for _ in range(n)]
    for u, v, _ in edges:
        adj[u].append(v)
        adj[v].append(u)
    children = [[] for _ in range(n)]
    seen = [False] * n
    seen[root] = True
    q = deque([root])
    while q:
        u = q.popleft()
        for v in sorted(adj[u]):
            if not seen[v]:
                seen[v] = True
                children[u].append(v)
                q.append(v)
    return children


def is_tree(n, edges):
    if len(edges) != n - 1:
        return False
    children = bfs_tree(n, edges, 0) if n else []
    return sum(len(c) for c in children) == n - 1


def tree_coordinates(children, root=0):
    """Tidy layout in abstract units: leaves get consecutive x, parents sit centred over their children.
    Returns {node: (x, depth)}. Iterative, so deep trees (paths) do not hit the recursion limit."""
    xs, depth = {}, {root: 0}
    order, stack = [], [root]
    while stack:
        u = stack.pop()
        order.append(u)
        for c in reversed(children[u]):
            depth[c] = depth[u] + 1
            stack.append(c)
    next_leaf = 0
    # post-order: process children before parents, keeping left-to-right order of leaves
    post, stack = [], [(root, False)]
    while stack:
        u, done = stack.pop()
        if done:
            post.append(u)
            continue
        stack.append((u, True))
        for c in reversed(children[u]):
            stack.append((c, False))
    for u in post:
        if not children[u]:
            xs[u] = float(next_leaf)
            next_leaf += 1
        else:
            xs[u] = (xs[children[u][0]] + xs[children[u][-1]]) / 2
    return {u: (xs[u], depth[u]) for u in xs}


def scale_coordinates(coords, width, height, margin=30):
    if not coords:
        return {}
    xs = [x for x, _ in coords.values()]
    ys = [y for _, y in coords.values()]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)

    def sx(x):
        return width / 2 if x1 == x0 else margin + (x - x0) / (x1 - x0) * (width - 2 * margin)

    def sy(y):
        return height / 2 if y1 == y0 else margin + (y - y0) / (y1 - y0) * (height - 2 * margin)
    return {u: (sx(x), sy(y)) for u, (x, y) in coords.items()}


def tree_layout(children, root, width, height, margin=30):
    coords = tree_coordinates(children, root)
    return scale_coordinates(coords, width, height, margin)


def forest_layout(n, edges, width, height, margin=30, directed=False):
    """Tree layout for every component of a forest, side by side."""
    if directed:
        children = [[] for _ in range(n)]
        indeg = [0] * n
        for u, v, _ in edges:
            children[u].append(v)
            indeg[v] += 1
        roots = [u for u in range(n) if indeg[u] == 0] or [0]
    else:
        children = None
        roots = []
    coords, offset, seen = {}, 0.0, set()
    order = roots if directed else range(n)
    for r in order:
        if r in seen:
            continue
        ch = children if directed else bfs_tree(n, edges, r)
        c = tree_coordinates(ch, r)
        seen |= set(c)
        lo = min(x for x, _ in c.values())
        width_c = max(x for x, _ in c.values()) - lo
        for u, (x, d) in c.items():
            coords[u] = (x - lo + offset, d)
        offset += width_c + 1.5
    for u in range(n):                 # vertices unreachable from a root (cycles in a 'tree' input)
        if u not in coords:
            coords[u] = (offset, 0)
            offset += 1
    pos = scale_coordinates(coords, width, height, margin)
    return [pos[u] for u in range(n)]


def layered_layout(n, edges, width, height, margin=30):
    """Longest-path layering for DAGs (BFS distance for cyclic graphs) with one barycentre sweep."""
    out = [[] for _ in range(n)]
    indeg = [0] * n
    for u, v, _ in edges:
        out[u].append(v)
        indeg[v] += 1
    layer = [0] * n
    q = deque(u for u in range(n) if indeg[u] == 0)
    deg = indeg[:]
    processed = 0
    while q:
        u = q.popleft()
        processed += 1
        for v in out[u]:
            layer[v] = max(layer[v], layer[u] + 1)
            deg[v] -= 1
            if deg[v] == 0:
                q.append(v)
    if processed < n:                  # cycle: fall back to BFS distances from vertex 0
        layer = [-1] * n
        for s in range(n):
            if layer[s] != -1:
                continue
            layer[s] = 0
            q = deque([s])
            while q:
                u = q.popleft()
                for v in out[u]:
                    if layer[v] == -1:
                        layer[v] = layer[u] + 1
                        q.append(v)
    layers = {}
    for u in range(n):
        layers.setdefault(layer[u], []).append(u)
    order = {}
    preds = [[] for _ in range(n)]
    for u, v, _ in edges:
        preds[v].append(u)
    for L in sorted(layers):
        nodes = layers[L]
        if L > 0:
            nodes.sort(key=lambda v: (sum(order.get(p, 0) for p in preds[v]) / len(preds[v])) if preds[v] else 0)
        for i, v in enumerate(nodes):
            order[v] = i
    coords = {u: (order[u] - (len(layers[layer[u]]) - 1) / 2, layer[u]) for u in range(n)}
    pos = scale_coordinates(coords, width, height, margin)
    return [pos[u] for u in range(n)]
