import math
import unittest

from cp_visualizer.layout import (bfs_tree, circle_layout, forest_layout, force_layout, is_tree, layered_layout,
                                  tree_coordinates)
from cp_visualizer.parse import (ParseError, parse_array, parse_graph, parse_grid, parse_intervals, parse_matrix,
                                 parse_parents)


class TestParsing(unittest.TestCase):
    def test_graph_one_and_zero_based(self):
        g = parse_graph("4 3\n1 2\n2 3 7\n3 4\n")
        self.assertEqual((g.n, g.base), (4, 1))
        self.assertEqual(g.edges, [(0, 1, None), (1, 2, 7), (2, 3, None)])
        self.assertTrue(g.weighted)
        g = parse_graph("3 2\n0 1\n1 2\n")
        self.assertEqual(g.base, 0)
        self.assertEqual(g.adjacency()[1], [(0, None), (2, None)])
        g = parse_graph("3\n1 2\n1 3\n")
        self.assertEqual(len(g.edges), 2)
        with self.assertRaises(ParseError):
            parse_graph("2 1\n1 5\n")
        with self.assertRaises(ParseError):
            parse_graph("")

    def test_graph_stops_after_m_edges(self):
        g = parse_graph("3 1\n1 2\n5\n1 3\n")
        self.assertEqual(len(g.edges), 1)

    def test_parents(self):
        g = parse_parents("5\n1 1 2 2\n")
        self.assertEqual(g.edges, [(0, 1, None), (0, 2, None), (1, 3, None), (1, 4, None)])
        g = parse_parents("3\n-1 0 0\n")
        self.assertEqual((g.base, g.edges), (0, [(0, 1, None), (0, 2, None)]))
        g = parse_parents("3\n0 1 1\n")
        self.assertEqual((g.base, g.edges), (1, [(0, 1, None), (0, 2, None)]))
        with self.assertRaises(ParseError):
            parse_parents("3\n1\n")

    def test_grid_array_matrix_intervals(self):
        self.assertEqual(parse_grid("2 3\n#.S\n..E\n"), [["#", ".", "S"], [".", ".", "E"]])
        self.assertEqual(parse_grid("1 2 3\n4 5 6\n"), [["1", "2", "3"], ["4", "5", "6"]])
        self.assertEqual(parse_grid("ab\nc\n"), [["a", "b"], ["c", "."]])
        self.assertEqual(parse_array("3\n5 1 4\n"), [5, 1, 4])
        self.assertEqual(parse_array("2 7 1.5 x"), [2, 7, 1.5, "x"])
        self.assertEqual(parse_matrix("2 3\n1 2 3\n4 5 inf\n"), [[1, 2, 3], [4, 5, float("inf")]])
        self.assertEqual(parse_intervals("2\n1 5\n7 3 job\n"), [(1, 5, None), (3, 7, "job")])
        with self.assertRaises(ParseError):
            parse_intervals("1 2\n3\n")


class TestLayouts(unittest.TestCase):
    def test_circle_and_force_in_bounds(self):
        pos = circle_layout(6, 400, 300)
        self.assertEqual(len(pos), 6)
        edges = [(i, (i + 1) % 8, None) for i in range(8)]
        pos = force_layout(8, edges, 400, 300, iterations=100)
        for x, y in pos:
            self.assertTrue(30 <= x <= 370 and 30 <= y <= 270)
            self.assertFalse(math.isnan(x) or math.isnan(y))
        self.assertEqual(pos, force_layout(8, edges, 400, 300, iterations=100))   # deterministic
        dmin = min(math.dist(pos[i], pos[j]) for i in range(8) for j in range(i + 1, 8))
        self.assertGreater(dmin, 10)

    def test_tree_coordinates(self):
        children = [[1, 2], [3, 4], [5], [], [], []]
        c = tree_coordinates(children, 0)
        self.assertEqual(c[3], (0.0, 2))
        self.assertEqual(c[4], (1.0, 2))
        self.assertEqual(c[5], (2.0, 2))
        self.assertEqual(c[1], (0.5, 1))
        self.assertEqual(c[0][1], 0)
        self.assertAlmostEqual(c[0][0], (c[1][0] + c[2][0]) / 2)

    def test_deep_path_no_recursion_error(self):
        n = 5000
        children = [[i + 1] for i in range(n - 1)] + [[]]
        c = tree_coordinates(children, 0)
        self.assertEqual(c[n - 1][1], n - 1)

    def test_is_tree_bfs_and_forest(self):
        edges = [(0, 1, None), (0, 2, None), (2, 3, None)]
        self.assertTrue(is_tree(4, edges))
        self.assertFalse(is_tree(4, edges[:2] + [(1, 2, None)]))
        ch = bfs_tree(4, edges, 2)
        self.assertEqual(sorted(ch[2]), [0, 3])
        self.assertEqual(ch[0], [1])
        pos = forest_layout(5, [(0, 1, None), (2, 3, None)], 400, 300)
        self.assertEqual(len(pos), 5)
        self.assertLess(pos[1][0], pos[2][0])           # components side by side

    def test_layered_dag(self):
        edges = [(0, 1, None), (0, 2, None), (1, 3, None), (2, 3, None), (3, 4, None)]
        pos = layered_layout(5, edges, 400, 400)
        ys = [y for _, y in pos]
        self.assertLess(ys[0], ys[1])
        self.assertEqual(ys[1], ys[2])
        self.assertLess(ys[3], ys[4])
        cyc = layered_layout(3, [(0, 1, None), (1, 2, None), (2, 0, None)], 300, 300)
        self.assertEqual(len(cyc), 3)


if __name__ == "__main__":
    unittest.main()
