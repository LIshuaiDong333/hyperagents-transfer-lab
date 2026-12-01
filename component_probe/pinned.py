"""Load reviewed pure functions from exact revisions without importing agent runtimes."""
import ast
import hashlib
from urllib.request import urlopen


def extract(source_file, url, digest, names, namespace):
    if source_file:
        raw = source_file.read_bytes()
    else:
        with urlopen(url, timeout=30) as response:
            raw = response.read()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Upstream source does not match pinned byte digest for {url}")
    nodes = [n for n in ast.parse(raw).body if isinstance(n, ast.FunctionDef) and n.name in names]
    if {n.name for n in nodes} != set(names):
        raise ValueError("Upstream source is missing a requested function")
    scope = dict(namespace)
    exec(compile(ast.Module(nodes, type_ignores=[]), url, "exec"), scope)
    return {name: scope[name] for name in names}
