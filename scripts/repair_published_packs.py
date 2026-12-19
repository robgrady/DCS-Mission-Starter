"""Apply the 2.8.0 audit repairs to the pinned public releases, never to unrelated uploads.

python -m scripts.repair_published_packs SOURCE_DIR OUTPUT_DIR
SOURCE_DIR contains the downloaded all.zip for each pack named <id>.zip.
Preserve exercise IDs, order, original calendar metadata, filenames and other assets.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

from missiongen import packfmt
from scripts.repair_briefings import repair_briefing
from scripts import repair_training

# Input fingerprints cover every published file, including the manifest.
RELEASES = {
    "pp_campaign": ("93532b6e7e6e94aba1b046266ad6e7f24ce76b082f9ffd09850f2784161cba72", "1.0.2"),
    "aar_probe": ("7a502e9a303ca6d0ed4160beef09e7ca9cd8b6b7f842c3b62fb71f1855044b72", "1.0.14"),
    "wk_checkout": ("d52fbddc341398a75fa6df8b5b7cc33b1d0d20846499b9ef35477ca00741fe71", "1.0.14"),
    "aar_boom": ("b61e68fa0873feaa660bc87d18fd21ea563d23a156ac5150fe48750793e8ea62", "1.0.14"),
    "wk_proud_phantom": ("1b55f3d26472cfd6fddf4f0ba8dea9e687a0014f8f60b33fa7df4f15ca4a7b02", "3.0.15"),
    "timing_f4e": ("2cfc6c9a09124466eac61466c459fcdedb92930cd1f380b9b2fa8e190fd78f20", "1.0.16"),
}


def fingerprint(files):
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def repair(source, output, key):
    expected, version = RELEASES[key]
    files = packfmt.read_archive(source.read_bytes())
    if fingerprint(files) != expected:
        raise ValueError(f"Unexpected source revision for {key}. Review changes first.")
    original = json.loads(files["pack.json"])
    packfmt.verify(original, files)
    if key == "pp_campaign":
        from scripts.repair_phantom import repair as repair_campaign
        repair_campaign(files)
    elif key in repair_training.RIDES:
        repair_training.repair(files)
    manifest = json.loads(files["pack.json"])
    if manifest["id"] != key or manifest["syllabus"] != original["syllabus"]:
        raise ValueError("Unexpected syllabus changes")
    for event in manifest["syllabus"]:
        name = event["files"]["mission"]
        files[name] = repair_briefing(files[name])
        with zipfile.ZipFile(io.BytesIO(files[name])) as archive:
            if archive.testzip() or 'mission' not in archive.namelist():
                raise ValueError(f"Invalid mission {name}")
    manifest["version"] = version
    manifest["x_repair_280"] = dict(source_version=original["version"], source_sha256=expected)
    manifest["files"] = packfmt.file_list(files)
    manifest["digest"] = packfmt.digest_of(manifest["files"])
    packfmt.verify(manifest, files)
    files["pack.json"] = packfmt.dumps(manifest).encode()
    output.mkdir(parents=True, exist_ok=True)
    path = output / (key + ".sspack")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, blob in sorted(files.items()):
            archive.writestr(name, blob)
    return {"source": expected, "digest": fingerprint(files), "version": version,
            "archive": hashlib.sha256(path.read_bytes()).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    results = {k: repair(args.source / (k + ".zip"), args.output, k) for k in RELEASES}
    (args.output / "revisions.json").write_text(json.dumps(results, indent=2))
