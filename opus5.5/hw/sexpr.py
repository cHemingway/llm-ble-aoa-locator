"""Minimal S-expression reader/writer for KiCad files (keeps quoted vs bare atoms)."""
import re

_TOK = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+')


class Q(str):
    """A quoted string atom."""


def parse(text):
    stack = [[]]
    for t in _TOK.findall(text):
        if t == "(":
            stack.append([])
        elif t == ")":
            x = stack.pop()
            stack[-1].append(x)
        elif t.startswith('"'):
            stack[-1].append(Q(t[1:-1].replace('\\"', '"').replace("\\\\", "\\")))
        else:
            stack[-1].append(t)
    return stack[0]


def _atom(a):
    if isinstance(a, Q):
        return '"' + a.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(a, float):
        s = f"{a:.4f}".rstrip("0").rstrip(".")
        return "0" if s in ("-0", "") else s
    return str(a)


def dump(node, indent=0):
    if not isinstance(node, list):
        return _atom(node)
    if all(not isinstance(c, list) for c in node) and len(node) < 12:
        return "(" + " ".join(_atom(c) for c in node) + ")"
    pad = "\t" * (indent + 1)
    head = []
    rest = []
    for c in node:
        (rest if isinstance(c, list) or rest else head).append(c)
    s = "(" + " ".join(_atom(c) for c in head)
    for c in rest:
        s += "\n" + pad + dump(c, indent + 1)
    return s + "\n" + "\t" * indent + ")"


def find(node, key, depth=None):
    out = []
    if isinstance(node, list):
        if node and node[0] == key:
            out.append(node)
        if depth is None or depth > 0:
            for c in node:
                out += find(c, key, None if depth is None else depth - 1)
    return out


def get(node, key):
    for c in node:
        if isinstance(c, list) and c and c[0] == key:
            return c
    return None
