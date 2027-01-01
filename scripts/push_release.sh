#!/bin/bash
# Publish the validated branch and version tag together. Fly deployment is separate.
set -euo pipefail
cd "$(dirname "$0")/.."
repo=https://github.com/robgrady/DCS-Mission-Starter.git
branch=$(git symbolic-ref --short HEAD)
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' missiongen/__init__.py)
tag="v$version"
tested=$(git rev-parse --verify "$tag^{commit}")
if [[ -n "$(git status --porcelain)" || $(git rev-parse HEAD) != "$tested" ]]; then
  echo "Release requires a clean checkout at the validated $tag commit." >&2
  exit 1
fi

# Never merge the older application line into a release worktree.
git pull --ff-only --no-tags "$repo" "refs/heads/$branch"
if [[ $(git rev-parse HEAD) != "$tested" ]]; then
  echo "The remote advanced. Review and validate the updated checkout before publishing." >&2
  exit 1
fi

# Check a fresh, isolated copy. The tab always opens GitHub Pages, so the
# application never ships a second archive or runs downloaded build code.
python3 - <<'PY'
from pathlib import Path
import subprocess
import tempfile
import urllib.request

with tempfile.TemporaryDirectory() as tmp:
    subprocess.run(["git", "clone", "-q", "--depth=1", "--branch=main",
                    "https://github.com/robgrady/footnotes-of-history.git", tmp], check=True)
    revision = subprocess.check_output(["git", "-C", tmp, "rev-parse", "HEAD"], text=True).strip()
    print("Footnotes of History", revision)
    for name in ("index.html", "finds.json", "ideas.json"):
        url = "https://robgrady.github.io/footnotes-of-history/" + name + "?rev=" + revision
        with urllib.request.urlopen(url, timeout=30) as response:
            if response.read() != (Path(tmp) / name).read_bytes():
                raise SystemExit(f"GitHub Pages has not published {name} from {revision} yet.")
PY

git push --atomic "$repo" "refs/heads/$branch:refs/heads/$branch" "refs/tags/$tag:refs/tags/$tag"
git ls-remote "$repo" "refs/heads/$branch" "refs/tags/$tag" "refs/tags/$tag^{}"
