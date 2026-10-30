"""Command-line interface for cp-visualizer."""
import argparse
import os
import sys

from . import draw, page, parse
from .layout import bfs_tree
from .tracer import Tracer, text_trace


def _read(path):
    if path == "-":
        return sys.stdin.read()
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _ints(spec):
    return [int(x) for x in spec.replace(",", " ").split()] if spec else []


def _cells(spec):
    """'0,0 0,1 1,1' -> [(0, 0), (0, 1), (1, 1)]"""
    out = []
    for tok in (spec or "").split():
        r, c = tok.split(",")
        out.append((int(r), int(c)))
    return out


def _emit(canvas, args, caption):
    svg = canvas.to_svg()
    if not args.output:
        sys.stdout.write(svg + "\n")
        return 0
    if args.output.lower().endswith((".html", ".htm")):
        text = page.gallery(args.title or caption, [(caption, svg)])
    else:
        text = svg
    with open(args.output, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("wrote %s" % args.output, file=sys.stderr)
    return 0


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("input", help="input file ('-' for stdin)")
    common.add_argument("-o", "--output", help=".svg or .html file (default: SVG to stdout)")
    common.add_argument("--title")
    ap = argparse.ArgumentParser(prog="cp-visualizer", description="Draw CP inputs and trace Python solutions.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("graph", parents=[common], help="edge list: 'n m' then 'u v [w]' lines")
    g.add_argument("-d", "--directed", action="store_true")
    g.add_argument("--layout", default="auto", choices=["auto", "force", "circle", "tree", "layered"])
    g.add_argument("--highlight", help="vertices to highlight, e.g. '1,4,5'")
    g.add_argument("--path", help="vertex sequence whose edges are highlighted, e.g. '1 3 5'")
    g.add_argument("--size", default="640x480")
    t = sub.add_parser("tree", parents=[common], help="tree as edge list or --parents array")
    t.add_argument("--parents", action="store_true", help="input is 'n' + parent array")
    t.add_argument("--root", type=int, help="root vertex (default: first vertex)")
    t.add_argument("--highlight")
    gr = sub.add_parser("grid", parents=[common], help="character or number grid")
    gr.add_argument("--path", help="cells 'r,c r,c ...' (0-based)")
    gr.add_argument("--cell", type=int, default=26)
    ar = sub.add_parser("array", parents=[common], help="array with pointers and highlighted cells")
    ar.add_argument("--pointers", help="name=index pairs, e.g. 'l=0,r=5'")
    ar.add_argument("--highlight", help="indices to highlight")
    ar.add_argument("--range", action="append", default=[], help="inclusive bracket l:r (repeatable)")
    tb = sub.add_parser("table", parents=[common], help="DP table / matrix heat map")
    tb.add_argument("--highlight", help="cells 'i,j i,j'")
    tb.add_argument("--path", help="cells 'i,j i,j' drawn as a path")
    tb.add_argument("--no-heat", action="store_true")
    iv = sub.add_parser("intervals", parents=[common], help="'l r [label]' per line")
    tr = sub.add_parser("trace", help="trace a Python solution line by line")
    tr.add_argument("script")
    tr.add_argument("-i", "--stdin", help="file given to the program as standard input")
    tr.add_argument("-o", "--output", help="interactive HTML page (default: text trace to stdout)")
    tr.add_argument("--max-steps", type=int, default=20000)
    tr.add_argument("--watch", help="only record these variables, e.g. 'i,j,best'")
    tr.add_argument("--limit", type=int, default=300, help="steps shown in the text trace")
    args = ap.parse_args(argv)

    try:
        if args.cmd == "trace":
            stdin_text = _read(args.stdin) if args.stdin else ""
            source = _read(args.script)
            tracer = Tracer(args.max_steps, args.watch.split(",") if args.watch else None)
            steps, out, err = tracer.run_source(source, os.path.abspath(args.script), stdin_text)
            if args.output:
                with open(args.output, "w", encoding="utf-8") as fh:
                    fh.write(page.trace_page(source, steps, out, err, "Trace of " + os.path.basename(args.script)))
                print("wrote %s (%d steps)" % (args.output, len(steps)), file=sys.stderr)
            else:
                print(text_trace(steps, source.splitlines(), args.limit))
                print("--- output ---\n" + out, end="" if out.endswith("\n") else "\n")
            if err:
                print("program error: " + err, file=sys.stderr)
            return 1 if err and not err.startswith("trace truncated") else 0

        text = _read(args.input)
        if args.cmd == "graph":
            graph = parse.parse_graph(text, args.directed)
            w, h = (int(x) for x in args.size.lower().split("x"))
            hp = _ints(args.path)
            canvas = draw.render_graph(graph, args.layout, w, h, highlight_nodes=_ints(args.highlight) + hp,
                                       highlight_edges=list(zip(hp, hp[1:])), title=args.title)
            return _emit(canvas, args, "graph with %d vertices, %d edges" % (graph.n, len(graph.edges)))
        if args.cmd == "tree":
            graph = parse.parse_parents(text) if args.parents else parse.parse_graph(text)
            root = (args.root - graph.base) if args.root is not None else 0
            if args.parents or graph.directed:
                children = [[] for _ in range(graph.n)]
                for u, v, _ in graph.edges:
                    children[u].append(v)
                if args.root is None:
                    has_parent = {v for _, v, _ in graph.edges}
                    root = next((u for u in range(graph.n) if u not in has_parent), 0)
            else:
                children = bfs_tree(graph.n, graph.edges, root)
            canvas = draw.render_tree(children, root, graph.base, highlight=set(_ints(args.highlight)))
            return _emit(canvas, args, "tree rooted at %d" % (root + graph.base))
        if args.cmd == "grid":
            grid = parse.parse_grid(text)
            canvas = draw.render_grid(grid, args.cell, _cells(args.path), title=args.title)
            return _emit(canvas, args, "%dx%d grid" % (len(grid), len(grid[0]) if grid else 0))
        if args.cmd == "array":
            values = parse.parse_array(text)
            pointers = {}
            for pair in (args.pointers or "").split(","):
                if "=" in pair:
                    k, v = pair.split("=")
                    pointers[k.strip()] = int(v)
            ranges = []
            for k, spec in enumerate(args.range):
                l, r = spec.split(":")
                ranges.append((int(l), int(r), draw.PALETTE[k % len(draw.PALETTE)]))
            hl = {i: "#fde2a7" for i in _ints(args.highlight)}
            canvas = draw.render_array(values, hl, pointers, title=args.title, ranges=ranges)
            return _emit(canvas, args, "array of %d values" % len(values))
        if args.cmd == "table":
            table = parse.parse_matrix(text)
            canvas = draw.render_table(table, highlight=_cells(args.highlight), heatmap=not args.no_heat,
                                       title=args.title, path=_cells(args.path))
            return _emit(canvas, args, "%dx%d table" % (len(table), max(map(len, table)) if table else 0))
        if args.cmd == "intervals":
            ivs = parse.parse_intervals(text)
            canvas = draw.render_intervals(ivs, title=args.title)
            return _emit(canvas, args, "%d intervals in %d lanes" % (len(ivs), max(draw.assign_lanes(ivs)) + 1
                                                                     if ivs else 0))
    except (parse.ParseError, ValueError, OSError, SyntaxError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    return 0
