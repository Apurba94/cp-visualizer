import contextlib
import io
import json
import os
import re
import shutil
import tempfile
import unittest
import xml.dom.minidom

from cp_visualizer.cli import main
from cp_visualizer.draw import (assign_lanes, render_array, render_graph, render_grid, render_intervals,
                                render_table, render_tree)
from cp_visualizer.page import gallery, trace_page
from cp_visualizer.parse import parse_graph
from cp_visualizer.svg import Canvas, heat, lerp_color, text_color
from cp_visualizer.tracer import Tracer, call_tree, line_counts, text_trace, variable_history


def well_formed(svg):
    xml.dom.minidom.parseString(svg.encode("utf-8"))
    return True


def run_cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = main(list(argv))
    return rc, out.getvalue(), err.getvalue()


class TestSvg(unittest.TestCase):
    def test_canvas_escaping_and_markers(self):
        c = Canvas(100, 50)
        c.text(10, 10, "a<b & c")
        m1, m2 = c.arrow("#000"), c.arrow("#000")
        self.assertEqual(m1, m2)
        c.line(0, 0, 10, 10, stroke="#000", marker_end=m1, stroke_width=2)
        svg = c.to_svg()
        self.assertIn("a&lt;b &amp; c", svg)
        self.assertIn('stroke-width="2"', svg)
        self.assertEqual(svg.count("<marker"), 1)
        self.assertTrue(well_formed(svg))

    def test_colors(self):
        self.assertEqual(lerp_color("#000000", "#ffffff", 0.5), "#808080")
        self.assertEqual(heat(0, 0, 10), "#ffffff")
        self.assertEqual(text_color("#000000"), "#ffffff")
        self.assertEqual(text_color("#ffffff"), "#000000")


class TestRenderers(unittest.TestCase):
    def test_graph_variants(self):
        g = parse_graph("4 5\n1 2 3\n2 3 1\n3 1 4\n3 4 2\n4 4 9\n")
        svg = render_graph(g, highlight_nodes=[1], highlight_edges=[(1, 2)]).to_svg()
        self.assertEqual(svg.count("<circle"), 4)
        self.assertIn(">9<", svg)                          # self-loop weight
        self.assertTrue(well_formed(svg))
        d = parse_graph("3 3\n1 2\n2 1\n2 3\n", directed=True)
        svg = render_graph(d).to_svg()
        self.assertIn("marker-end", svg)
        self.assertGreaterEqual(svg.count("<path"), 3)      # curved antiparallel arcs
        t = parse_graph("5\n1 2\n1 3\n3 4\n3 5\n")
        for mode in ("auto", "circle", "force", "tree", "layered"):
            self.assertTrue(well_formed(render_graph(t, layout=mode).to_svg()))
        with self.assertRaises(ValueError):
            render_graph(t, layout="spiral")

    def test_tree_grid_array_table(self):
        svg = render_tree([[1, 2], [], []], 0, base=1, highlight={2}).to_svg()
        self.assertEqual(svg.count("<circle"), 3)
        grid = [list("S.#"), list("..E")]
        svg = render_grid(grid, path=[(0, 0), (1, 0), (1, 1), (1, 2)]).to_svg()
        self.assertEqual(svg.count("<rect"), 7)              # background + 6 cells
        self.assertIn("<polyline", svg)
        svg = render_array([5, 3, 8, 1], {1: "#ff0"}, {"l": 0, "r": 3, "m": 0}, ranges=[(1, 2, "#f00")]).to_svg()
        self.assertIn(">l,m<", svg)
        self.assertTrue(well_formed(svg))
        table = [[0, 1, 2], [1, float("inf"), 3], ["", "x", 5]]
        svg = render_table(table, highlight=[(0, 0)], path=[(0, 0), (1, 1), (2, 2)], title="dp").to_svg()
        self.assertIn("∞", svg)
        self.assertIn(">dp<", svg)
        self.assertTrue(well_formed(svg))

    def test_lanes_and_intervals(self):
        ivs = [(1, 4), (2, 6), (5, 8), (7, 9), (4, 4)]
        lanes = assign_lanes(ivs)
        for i in range(len(ivs)):
            for j in range(i + 1, len(ivs)):
                if lanes[i] == lanes[j]:
                    a, b = sorted([ivs[i], ivs[j]])
                    self.assertLess(a[1], b[0])            # same lane never overlaps (closed intervals)
        self.assertEqual(max(lanes) + 1, 3)                  # depth of the overlap at x = 4
        svg = render_intervals([(0, 10, "A"), (5, 15, "B")], title="jobs").to_svg()
        self.assertTrue(well_formed(svg))
        self.assertIn(">A<", svg)

    def test_gallery(self):
        page = gallery("figs", [("one", Canvas(10, 10).to_svg())])
        self.assertIn("<figcaption>one</figcaption>", page)


SOLUTION = """import sys
def gcd(a, b):
    while b:
        a, b = b, a % b
    return a
n = int(input())
best = 0
for i in range(1, n + 1):
    best = max(best, gcd(i, n))
print(best)
"""


class TestTracer(unittest.TestCase):
    def test_trace_source(self):
        tr = Tracer()
        steps, out, err = tr.run_source(SOLUTION, "<sol>", "4\n")
        self.assertIsNone(err)
        self.assertEqual(out, "4\n")
        hist = variable_history(steps, "i", func="<module>")
        self.assertEqual([v for _, v in hist], ["1", "2", "3", "4"])
        self.assertEqual([v for _, v in variable_history(steps, "best")], ["0", "1", "2", "4"])
        counts = line_counts(steps)
        self.assertEqual(counts[9], 4)                        # best = max(...) executed 4 times
        calls = call_tree(steps)
        self.assertEqual(len([c for c in calls if c[1] == "gcd"]), 4)
        self.assertEqual(calls[-1][2], "4")                  # gcd(4, 4) returns 4
        self.assertTrue(all(s.depth == 1 for s in steps if s.func == "gcd"))
        self.assertNotIn("sys", steps[-1].locals)             # modules are filtered out
        txt = text_trace(steps, SOLUTION.splitlines(), limit=5)
        self.assertIn("more steps", txt)

    def test_limits_errors_and_watch(self):
        steps, _, err = Tracer(max_steps=50).run_source("i = 0\nwhile True:\n    i += 1\n", "<loop>")
        self.assertEqual(len(steps), 50)
        self.assertIn("truncated", err)
        _, _, err = Tracer().run_source("x = 1\ny = x / 0\n", "<err>")
        self.assertIn("ZeroDivisionError", err)
        steps, _, _ = Tracer(watch=["b"]).run_source("a = 1\nb = 2\nc = 3\n", "<w>")
        self.assertTrue(all(set(s.locals) <= {"b"} for s in steps))

    def test_trace_function(self):
        def fact(n):
            return 1 if n == 0 else n * fact(n - 1)
        steps, result = Tracer().run_function(fact, 3)
        self.assertEqual(result, 6)
        self.assertEqual(max(s.depth for s in steps), 3)

    def test_trace_page_embeds_json(self):
        steps, out, err = Tracer().run_source(SOLUTION, "<sol>", "3\n")
        page = trace_page(SOLUTION, steps, out, err)
        m = re.search(r"const DATA = (\{.*?\});", page, re.S)
        data = json.loads(m.group(1))
        self.assertEqual(len(data["steps"]), len(steps))
        self.assertEqual(data["output"], "3\n")
        self.assertIn("<select id='watch'>", page)


class TestCli(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _file(self, name, text):
        p = os.path.join(self.dir, name)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
        return p

    def test_figure_commands(self):
        g = self._file("g.txt", "4 4\n1 2\n2 3\n3 4\n4 1\n")
        out = os.path.join(self.dir, "g.svg")
        rc, _, _ = run_cli("graph", g, "-o", out, "--path", "1 2 3")
        self.assertEqual(rc, 0)
        with open(out, encoding="utf-8") as fh:
            self.assertTrue(well_formed(fh.read()))
        rc, svg, _ = run_cli("tree", self._file("p.txt", "4\n1 1 2\n"), "--parents")
        self.assertEqual((rc, svg.count("<circle")), (0, 4))
        rc, svg, _ = run_cli("grid", self._file("m.txt", "S.\n#E\n"), "--path", "0,0 0,1 1,1")
        self.assertIn("<polyline", svg)
        rc, svg, _ = run_cli("array", self._file("a.txt", "3\n1 2 3\n"), "--pointers", "i=0,j=2", "--range", "0:1")
        self.assertIn(">i<", svg)
        html_out = os.path.join(self.dir, "t.html")
        rc, _, _ = run_cli("table", self._file("t.txt", "1 2\n3 4\n"), "-o", html_out)
        with open(html_out, encoding="utf-8") as fh:
            self.assertIn("<figure>", fh.read())
        rc, svg, _ = run_cli("intervals", self._file("i.txt", "1 3\n2 4\n"))
        self.assertEqual(rc, 0)

    def test_trace_command(self):
        script = self._file("s.py", SOLUTION)
        inp = self._file("in.txt", "6\n")
        rc, out, _ = run_cli("trace", script, "--stdin", inp)
        self.assertEqual(rc, 0)
        self.assertIn("--- output ---\n6", out)
        page_path = os.path.join(self.dir, "trace.html")
        rc, _, err = run_cli("trace", script, "--stdin", inp, "-o", page_path)
        self.assertIn("steps", err)
        self.assertTrue(os.path.getsize(page_path) > 1000)

    def test_errors(self):
        rc, _, err = run_cli("graph", self._file("bad.txt", "2 1\n1 9\n"))
        self.assertEqual(rc, 1)
        self.assertIn("out of range", err)
        rc, _, err = run_cli("trace", self._file("boom.py", "raise ValueError('x')\n"))
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
