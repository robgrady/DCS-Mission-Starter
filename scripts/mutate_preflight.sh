#!/usr/bin/env bash
# Confirm that the release checks catch regressions. Mutate a scratch copy
# so an interrupted run cannot damage source or overwrite pending edits.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 - <<'PY'
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

runner = 'scripts/test.py'
preflight = 'scripts/preflight.sh'
deps = 'requirements.txt'
mutations = [
    (runner, "else 'loadfile'", "else 'load'"),
    (runner, ", '--dist', distribution", ""),
    (runner, "if count > 1 and has_xdist:", "if count > 1:"),
    (runner, "if count > 1 and has_xdist:", "if False:"),
    (runner, "importlib.util.find_spec('xdist') is not None", "True"),
    (preflight, "scripts/test.py --full", "scripts/test.py --quick"),
    (preflight, "PYTEST_ADDOPTS='' ", ""),
    (preflight, 'bad "test suite FAILED', 'note "test suite FAILED'),
    (deps, " -n auto --dist loadfile", " -n auto"),
    (deps, " -n auto --dist loadfile", " --dist loadfile"),
    (deps, "# TEST-ONLY, optional:", "pytest-xdist==3.8.0\n# TEST-ONLY, optional:"),
]

with tempfile.TemporaryDirectory(prefix="sortie-guards-") as scratch:
    root = Path(scratch)
    (root / "scripts").mkdir()
    for name in (runner, preflight, deps, "fly.toml"):
        shutil.copyfile(name, root / name)
    shutil.copytree("tests", root / "tests", ignore=shutil.ignore_patterns("__pycache__"))

    def check(expected):
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "tests/test_preflight_parallel.py",
             "tests/test_test_runner.py"], cwd=root, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True,
            env=dict(os.environ, PYTHONPATH=scratch, PYTHONDONTWRITEBYTECODE="1",
                     PYTEST_ADDOPTS=""))
        if proc.returncode != expected:
            print(proc.stdout)
            raise SystemExit(f"Expected pytest exit {expected}, got {proc.returncode}")

    check(0)
    for name, old, new in mutations:
        path = root / name
        original = path.read_text()
        if original.count(old) != 1:
            raise SystemExit(f"Update mutation for {name} at {old!r}")
        path.write_text(original.replace(old, new))
        check(1)
        path.write_text(original)
        print(f"Caught change to {name} at {old!r}")
    print(f"All {len(mutations)} regressions caught")
PY
