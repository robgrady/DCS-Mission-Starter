"""Refresh only the two audited training rides in an existing public pack.

The release tool supplies pack-relative bytes, then versions and normalizes
the manifest. No local files from the pack are executed or extracted.
"""
import json
from pathlib import Path
import tempfile
import zipfile

from scripts.build_pack import build


RIDES = {"aar_probe": "aar_boat", "wk_checkout": "wk_1_stepstart"}


def repair(files):
    """Replace one ride, its briefing and the two syllabus guides in place."""
    old = json.loads(files["pack.json"])
    track = old["id"]
    ride = RIDES[track]

    def paths(manifest):
        rows = [e for e in manifest["syllabus"] if e["id"] == ride]
        if len(rows) != 1:
            raise ValueError(f"Expected one {ride} in {track}")
        return [rows[0]["files"][k] for k in ("mission", "brief")] + [
            manifest["docs"][k] for k in ("guide", "readme")]

    with tempfile.TemporaryDirectory() as temp:
        with zipfile.ZipFile(build(track, Path(temp))) as fresh:
            new = json.loads(fresh.read("pack.json"))
            if old["requires"] != new["requires"]:
                raise ValueError(f"Check training pack requirements for {track}")
            targets = paths(old)
            if any(p not in files for p in targets):
                raise ValueError(f"Missing original files for {track}")
            files.update({target: fresh.read(source)
                          for target, source in zip(targets, paths(new))})
