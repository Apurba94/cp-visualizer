"""Execution tracer for Python solutions: records every executed line of the target file with a snapshot
of the local variables, which variables changed, the call depth, and the program output so far."""
import builtins
import inspect
import io
import reprlib
import sys
from collections import Counter


class TraceLimit(Exception):
    pass


class Step:
    __slots__ = ("index", "event", "line", "func", "depth", "locals", "changed", "output_len", "value")

    def __init__(self, index, event, line, func, depth, local_vars, changed, output_len, value=None):
        self.index, self.event, self.line, self.func, self.depth = index, event, line, func, depth
        self.locals, self.changed, self.output_len, self.value = local_vars, changed, output_len, value

    def as_dict(self):
        return {"i": self.index, "event": self.event, "line": self.line, "func": self.func, "depth": self.depth,
                "locals": self.locals, "changed": sorted(self.changed), "out": self.output_len, "value": self.value}


def _make_repr(max_len):
    r = reprlib.Repr()
    r.maxstring = max_len
    r.maxother = max_len
    r.maxlist = r.maxtuple = r.maxset = r.maxdict = r.maxdeque = 20
    r.maxlevel = 3
    return r


def _interesting(name, value):
    if name.startswith("__"):
        return False
    return not (inspect.ismodule(value) or inspect.isfunction(value) or inspect.isclass(value) or
                inspect.isbuiltin(value) or inspect.ismethod(value))


class _Output(io.StringIO):
    pass


class Tracer:
    def __init__(self, max_steps=20000, watch=None, max_repr=60):
        self.max_steps, self.watch = max_steps, set(watch or [])
        self.repr = _make_repr(max_repr)
        self.steps = []
        self.filename = None
        self.truncated = False
        self._last = {}
        self._out = None
        self._base_depth = 0

    def _snapshot(self, frame):
        snap = {}
        for k, v in list(frame.f_locals.items()):
            if self.watch and k not in self.watch:
                continue
            if _interesting(k, v):
                try:
                    snap[k] = self.repr.repr(v)
                except Exception:          # objects with broken __repr__
                    snap[k] = "<%s>" % type(v).__name__
        return snap

    def _depth(self, frame):
        d = 0
        f = frame
        while f is not None:
            if f.f_code.co_filename == self.filename:
                d += 1
            f = f.f_back
        return d - 1 - self._base_depth

    def _record(self, frame, event, value=None):
        if len(self.steps) >= self.max_steps:
            self.truncated = True
            raise TraceLimit()
        snap = self._snapshot(frame)
        prev = self._last.get(id(frame), {})
        changed = {k for k, v in snap.items() if prev.get(k) != v}
        self._last[id(frame)] = snap
        self.steps.append(Step(len(self.steps), event, frame.f_lineno, frame.f_code.co_name, self._depth(frame),
                               snap, changed, len(self._out.getvalue()) if self._out else 0, value))

    def _trace(self, frame, event, arg):
        if frame.f_code.co_filename != self.filename:
            return None
        if event == "line":
            self._record(frame, "line")
        elif event == "call":
            self._last.pop(id(frame), None)
            self._record(frame, "call")
        elif event == "return":
            self._record(frame, "return", self.repr.repr(arg))
            self._last.pop(id(frame), None)
        elif event == "exception":
            self._record(frame, "exception", "%s: %s" % (arg[0].__name__, arg[1]))
        return self._trace

    def run_source(self, source, filename="<solution>", stdin_text=""):
        """Execute source as __main__ with the given stdin; returns (steps, output, error_or_None)."""
        self.filename = filename
        code = compile(source, filename, "exec")
        glb = {"__name__": "__main__", "__file__": filename, "__builtins__": builtins}
        old_in, old_out = sys.stdin, sys.stdout
        self._out = _Output()
        sys.stdin, sys.stdout = io.StringIO(stdin_text), self._out
        error = None
        old_trace = sys.gettrace()
        sys.settrace(self._trace)
        try:
            exec(code, glb)
        except TraceLimit:
            error = "trace truncated after %d steps" % self.max_steps
        except SystemExit:
            pass
        except Exception as exc:          # the traced program's own error is a result, not a crash
            error = "%s: %s" % (type(exc).__name__, exc)
        finally:
            sys.settrace(old_trace)
            sys.stdin, sys.stdout = old_in, old_out
        return self.steps, self._out.getvalue(), error

    def run_file(self, path, stdin_text=""):
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        return self.run_source(src, path, stdin_text)

    def run_function(self, fn, *args, **kwargs):
        """Trace a function call; returns (steps, return_value)."""
        self.filename = fn.__code__.co_filename
        self._out = None
        # frames of the same file already on the stack (e.g. the caller) do not count as depth
        self._base_depth = 0
        self._base_depth = self._depth(sys._getframe()) + 1
        old_trace = sys.gettrace()
        sys.settrace(self._trace)
        try:
            result = fn(*args, **kwargs)
        except TraceLimit:
            result = None
        finally:
            sys.settrace(old_trace)
        return self.steps, result


def line_counts(steps):
    return Counter(s.line for s in steps if s.event == "line")


def variable_history(steps, name, func=None):
    """[(step index, value)] each time `name` gets a new value."""
    out, last = [], object()
    for s in steps:
        if func and s.func != func:
            continue
        if name in s.locals and s.locals[name] != last:
            last = s.locals[name]
            out.append((s.index, last))
    return out


def call_tree(steps):
    """Nested calls as (depth, function name, return value) in call order."""
    out, open_calls = [], []
    for s in steps:
        if s.event == "call":
            open_calls.append(len(out))
            out.append([s.depth, s.func, None])
        elif s.event == "return" and open_calls:
            out[open_calls.pop()][2] = s.value
    return [tuple(x) for x in out]


def text_trace(steps, source_lines, limit=200):
    lines = []
    for s in steps[:limit]:
        code = source_lines[s.line - 1].strip() if 0 < s.line <= len(source_lines) else ""
        ch = ", ".join("%s=%s" % (k, s.locals[k]) for k in sorted(s.changed) if k in s.locals)
        tag = {"call": "->", "return": "<-", "exception": "!!"}.get(s.event, "  ")
        extra = " = %s" % s.value if s.event in ("return", "exception") else ""
        lines.append("%5d %s %s%4d  %-40s %s%s" % (s.index, tag, "  " * s.depth, s.line, code[:40], ch, extra))
    if len(steps) > limit:
        lines.append("... %d more steps" % (len(steps) - limit))
    return "\n".join(lines)
