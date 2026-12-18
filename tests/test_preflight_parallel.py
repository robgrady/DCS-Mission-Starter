"""Exercise the real shell and test runner with an isolated, recording pytest."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not shutil.which("bash"), reason="preflight requires bash")
@pytest.mark.parametrize("status", [0, 1])
def test_preflight_runs_all_tests_and_propagates_failures(tmp_path, status):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    for name in ("preflight.sh", "test.py"):
        shutil.copy(ROOT / "scripts" / name, scripts)
    (scripts / "artifacts.py").write_text("def stale(version): return []")
    (tmp_path / "missiongen").mkdir()
    (tmp_path / "missiongen/__init__.py").write_text('__version__ = "9.9.9"')
    (tmp_path / "CHANGELOG.md").write_text("## [9.9.9] Test")
    (tmp_path / "tests").mkdir()
    shutil.copy(ROOT / "fly.toml", tmp_path)
    (tmp_path / "xdist.py").touch()
    (tmp_path / "pytest.py").write_text("""
import json, os, sys
from pathlib import Path
if __name__ == "__main__":
    Path("invocation.json").write_text(json.dumps([sys.argv[1:], os.getenv("PYTEST_ADDOPTS")]))
    print("recorded suite result")
    sys.exit(int(os.environ["TEST_EXIT"]))
""")
    env = dict(os.environ, PYTHONPATH=str(tmp_path), PYTEST_ADDOPTS="-k never",
               TEST_WORKERS="2", TEST_EXIT=str(status), TEST_REPORT="" if status else "report file.xml",
               PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"])
    result = subprocess.run(["bash", "scripts/preflight.sh"], cwd=tmp_path, env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == status, result.stdout + result.stderr
    args, opts = json.loads((tmp_path / "invocation.json").read_text())
    assert not opts
    expected = ["tests", "-q", "-n", "2", "--dist", "loadfile"]
    if not status:
        expected.append("--junitxml=report file.xml")
    assert args == expected
    log = tmp_path / "outputs/releases/9.9.9/pytest-failed.log"
    assert log.exists() == bool(status)
    if status:
        assert "recorded suite result" in log.read_text()


def test_the_module_scoped_mission_fixtures_this_protects_still_exist():
    """If these ever go away, the loadfile requirement is worth re-deciding.

    The guard above asserts a performance property, which rots quietly. This
    one fails loudly if its whole premise has moved on — a module-scoped
    fixture that builds a mission is the thing --dist loadfile exists for.
    """
    found = []
    for p in sorted((ROOT / "tests").glob("test_*.py")):
        text = p.read_text()
        for m in re.finditer(
                r'@pytest\.fixture\(scope="module"\)\s*\ndef (\w+)\(', text):
            name = m.group(1)
            body = text[m.end(): m.end() + 900]
            if "build(" in body or "build_mission" in body or ".miz" in body:
                found.append(f"{p.name}::{name}")
    assert len(found) >= 3, (
        "expected several module-scoped fixtures that build a mission — they "
        f"are why --dist loadfile is required. Found: {found}")


def test_requirements_documents_xdist_as_optional_and_test_only():
    """The zip's own dependency file is where someone looks to reproduce a run."""
    req = (ROOT / "requirements.txt").read_text()
    i = req.find("pytest-xdist")
    assert i != -1, "requirements.txt never mentions pytest-xdist"
    # The COMMAND, specifically — not the prose around it. A first cut of this
    # guard searched the whole block for the string "--dist loadfile" and passed
    # happily when the command line lost the flag but the sentence explaining
    # why it matters kept it. A reader copies the command, not the sentence.
    cmd = [l for l in req.splitlines() if "python3 -m pytest" in l]
    assert len(cmd) == 1, (
        f"expected exactly one copyable pytest command in requirements.txt, "
        f"found {len(cmd)}: {cmd}")
    assert "--dist loadfile" in cmd[0], (
        "the command requirements.txt tells the reader to run omits "
        f"--dist loadfile, the one flag that makes xdist faster here: {cmd[0]}")
    assert re.search(r"-n\s+auto", cmd[0]), (
        f"the documented command never actually parallelises: {cmd[0]}")
    assert "module-scoped" in req[i: i + 1200], (
        "requirements.txt gives the flag without the reason, so the next person "
        "to tune the command has nothing to weigh")
    # Pinned lines are the installed runtime deps. A pin here would put xdist
    # into the container, which is not what any of this is for.
    assert not re.search(r"^pytest-xdist[=<>]", req, re.M), (
        "pytest-xdist is pinned as a runtime dependency; it is test-only and "
        "must stay out of the deployed image")
