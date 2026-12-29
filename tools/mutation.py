"""Mutation testing of the DES engine.

The tool introduces single faults (mutants) into the code and checks whether the
unit tests detect them. The original files are not modified: every process works
on its own copy in a temporary directory.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT_S = 20

COMPARE = {
    ast.Lt: ast.LtE,
    ast.LtE: ast.Lt,
    ast.Gt: ast.GtE,
    ast.GtE: ast.Gt,
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
    ast.Is: ast.IsNot,
    ast.IsNot: ast.Is,
    ast.In: ast.NotIn,
    ast.NotIn: ast.In,
}
ARITHMETIC = {
    ast.Add: ast.Sub,
    ast.Sub: ast.Add,
    ast.Mult: ast.Div,
    ast.Div: ast.Mult,
    ast.Mod: ast.Mult,
}


def mutations(tree: ast.AST):
    """Yields a description and a function applying the change for every possible mutant."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and type(node.ops[0]) in COMPARE:
            new = COMPARE[type(node.ops[0])]
            yield node, "comparison", lambda n=node, o=new: n.ops.__setitem__(0, o())
        elif isinstance(node, (ast.BinOp, ast.AugAssign)) and type(node.op) in ARITHMETIC:
            # The | operator in type annotations is not on the list, so it is skipped.
            new = ARITHMETIC[type(node.op)]
            yield node, "arithmetic", lambda n=node, o=new: setattr(n, "op", o())
        elif isinstance(node, ast.BoolOp):
            new = ast.Or if isinstance(node.op, ast.And) else ast.And
            yield node, "logic", lambda n=node, o=new: setattr(n, "op", o())
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            yield node, "logic", lambda n=node: setattr(n, "op", ast.UAdd())
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            yield node, "constant", lambda n=node: setattr(n, "value", not n.value)
        elif isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            yield node, "constant", lambda n=node: setattr(n, "value", n.value + 1)
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            yield node, "call removal", lambda n=node: setattr(n, "value", ast.Constant(0))


def build_mutants() -> list[dict]:
    mutants = []
    for path in sorted((ROOT / "src/des").glob("*.py")):
        source = path.read_text(encoding="utf-8")
        for index in range(sum(1 for _ in mutations(ast.parse(source)))):
            tree = ast.parse(source)
            node, kind, apply = list(mutations(tree))[index]
            before = ast.get_source_segment(source, node)
            apply()
            mutants.append(
                {
                    "file": path.name,
                    "line": node.lineno,
                    "kind": kind,
                    "before": before,
                    "after": ast.unparse(node),
                    "code": ast.unparse(tree),
                }
            )
    return mutants


def run_tests(source_dir: Path) -> bool:
    """Returns ``True`` when the tests pass, i.e. the mutant survived."""
    command = [sys.executable, "-B", "-m", "pytest", "-x", "-q", "tests/unit/des"]
    command += ["-p", "no:cacheprovider", "-p", "no:pytest_cov", "-p", "no:pytest-bdd"]
    command += ["-o", f"pythonpath={source_dir.as_posix()}"]
    environment = os.environ | {"PYTHONPATH": str(source_dir)}
    try:
        result = subprocess.run(
            command, cwd=ROOT, env=environment, capture_output=True, timeout=TIMEOUT_S
        )
    except subprocess.TimeoutExpired:
        return False
    if result.returncode not in (0, 1, 2):
        raise RuntimeError(result.stdout.decode(errors="replace"))
    return result.returncode == 0


def check(mutant: dict) -> dict:
    with tempfile.TemporaryDirectory(prefix="mutant-") as folder:
        package = Path(folder) / "des"
        shutil.copytree(ROOT / "src/des", package, ignore=shutil.ignore_patterns("__pycache__"))
        if mutant["file"]:
            (package / mutant["file"]).write_text(mutant["code"], encoding="utf-8")
        return mutant | {"survived": run_tests(Path(folder))}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "reports/mutation.json")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    args = parser.parse_args()

    if not check({"file": ""})["survived"]:
        print("The tests fail on the unmodified code, so the result would be meaningless.")
        return 1
    with ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(check, build_mutants()))
    for result in results:
        del result["code"]
    survivors = [r for r in results if r["survived"]]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")

    killed = len(results) - len(survivors)
    print(f"Mutants: {len(results)}, killed: {killed} ({killed / len(results):.1%})")
    print("Kinds:", dict(Counter(r["kind"] for r in results)))
    for r in survivors:
        print(f"  survived {r['file']}:{r['line']}: {r['before']}  =>  {r['after']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
