# cp-visualizer

See the test case instead of imagining it. `cp-visualizer` turns raw competitive-programming inputs
into clean SVG (or HTML) figures, and records a line-by-line execution trace of a Python solution
that you can step through in the browser.

| Command | Input | Picture |
|---|---|---|
| `graph` | `n m` + `u v [w]` lines (0/1-based auto-detected) | nodes, weighted edges, arrows, self-loops, parallel and antiparallel edges as curves; auto layout (tidy tree, layered DAG, force-directed, circle) |
| `tree` | edge list or `--parents` array | tidy rooted tree (iterative, works on 10⁵-deep paths) |
| `grid` | `#..S` rows or numeric rows, optional `h w` header | coloured cells, heat map for numbers, coordinates, path overlay |
| `array` | values, optional length header | cells with indices, named pointers (`l=0,r=5`), highlighted cells, range brackets |
| `table` | matrix / DP table (`inf` allowed) | heat-map table, highlighted cells, reconstructed path |
| `intervals` | `l r [label]` lines | minimum-lane timeline (greedy interval partitioning) with a nice axis |
| `trace` | a Python solution + stdin | text trace or an interactive HTML stepper |

Pure standard library, Python ≥ 3.9. Output is plain SVG, so it can go into notes, editorials or
slides.

## Usage

```bash
python -m cp_visualizer graph sample.txt --path "1 4 6" -o g.svg
python -m cp_visualizer graph dag.txt --directed --layout layered -o dag.html
python -m cp_visualizer tree parents.txt --parents --highlight 3,7
python -m cp_visualizer grid maze.txt --path "0,0 1,0 1,1 2,1" -o maze.svg
python -m cp_visualizer array a.txt --pointers l=2,r=7 --range 2:7 --highlight 4
python -m cp_visualizer table dp.txt --path "0,0 1,1 2,1 3,2" --title "LCS table"
python -m cp_visualizer intervals jobs.txt -o jobs.svg

# trace a solution (text), or produce a step-through page
python -m cp_visualizer trace sol.py --stdin in1.txt
python -m cp_visualizer trace sol.py --stdin in1.txt -o trace.html --watch i,j,best
```

The trace page shows the source with per-line hit counts, the current and previous line, a variable
table with changed values highlighted, the program output up to that step, a slider, ←/→ keys, and a
"next change of ‹variable›" jump. Recording is capped by `--max-steps` (default 20 000), so infinite
loops end with a truncated trace, and the program's own exceptions are reported, not raised.

## Library

```python
from cp_visualizer import parse_graph, render_graph, Tracer, variable_history
g = parse_graph(open("in.txt").read())
render_graph(g, highlight_edges=[(1, 2)]).save("g.svg")

steps, output, error = Tracer().run_file("sol.py", stdin_text="5\n")
print(variable_history(steps, "best"))
```

## Tests

```bash
python -m unittest discover -s tests -t .
```

All generated SVG is checked for well-formedness with `xml.dom.minidom`.

## License

MIT
