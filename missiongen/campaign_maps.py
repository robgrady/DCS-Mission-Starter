"""Optional reference layers for reviewed, published campaign downloads."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory, NamedTemporaryFile
from threading import Lock
from typing import Literal
from zipfile import ZipFile, ZIP_DEFLATED

from dcs import lua
from . import packfmt, terrain_bases as bases
from .recipe import Recipe, RecipeError

Overlay = Literal["chart", "nav", "both"]
# Only parse missions whose bytes were reviewed against both templates.
PROUD_PHANTOM = "sha256:c596c35d471737c3642c1895957d88af502d3c93b1e8cbf576625645b3c3c2e3"
PROUD_PHANTOM_CREDITED = "sha256:641ef6a238e0f1ecfe52e036c7d328001bde1b56ec60efea79ada7880e70d54a"
PROUD_PHANTOM_NEVADA = "sha256:18d2ee8075560d58deb56afb13a30266985a4a54f0d8a64a15b710f2a73ace68"
PROUD_PHANTOM_SINAI = "sha256:04ef4775440b8c0e2a633bc5832ce64f7ec90b8efb3c9d327df7cd54fa78478f"
PROUD_PHANTOM_ALIGNED = "sha256:719c8522de0018349569ed6ab2727ef18998e11f25c1e3c9d060464f322e75f7"
_cache = TemporaryDirectory(prefix="campaign-maps-")
_lock = Lock()


def supported(man):
    return (man.get("id") == "pp_campaign" and man.get("digest") in (PROUD_PHANTOM, PROUD_PHANTOM_CREDITED, PROUD_PHANTOM_NEVADA, PROUD_PHANTOM_SINAI, PROUD_PHANTOM_ALIGNED)
            and not man.get("signature") and len(man.get("syllabus", [])) == 18)


def _render(blob, mode):
    with ZipFile(BytesIO(blob)) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    mission = lua.loads(files["mission"].decode())["mission"]
    key = next(k for k in ("nevada", "sinai") if bases.BASES[k].theatre == mission["theatre"])
    base = bases.BASES[key]
    suffix = {"chart": "-chart", "nav": "-nav", "both": ""}[mode]
    recipe = Recipe(map=key, era="coldwar", terrain_base=base.key + suffix)
    source = bases._parse(base, bases._read(base))
    bases._references(source, mission, recipe, {})
    name = "l10n/DEFAULT/dictionary"
    dictionary = lua.loads(files[name].decode())["dictionary"]
    field = mission["descriptionText"]
    dictionary[field] += "\n\n" + "\n".join(bases.briefing(recipe))
    files[name] = lua.dumps(dictionary, "dictionary", indent=1).encode()
    files["mission"] = lua.dumps(mission, "mission", indent=1).encode()
    out = BytesIO()
    with ZipFile(out, "w", ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return out.getvalue()


def download(manifest: Path, name: str, mode: Overlay):
    """Bound the cache to reviewed editions, three modes and 18 missions."""
    man = json.loads(manifest.read_bytes())
    if not supported(man) or packfmt.digest_of(man["files"]) != man["digest"]:
        raise RecipeError("Map overlays are unavailable for this campaign edition.")
    hashes = {entry["path"]: entry["sha256"] for entry in man["files"]}
    missions = {path for path in hashes if path.endswith(".miz")}
    whole = name == "all.zip"
    if not whole and name not in missions:
        raise RecipeError("Select a campaign mission or the complete collection.")
    for key in ("nevada", "sinai"):
        bases._read(bases.BASES[key])

    def copy(path):
        data = (manifest.parent / path).read_bytes()
        if sha256(data).hexdigest() != hashes[path]:
            raise RecipeError("Campaign files changed. Reopen the Library.")
        if path not in missions:
            return data
        saved = Path(_cache.name) / (hashes[path] + mode)
        with _lock:
            if not saved.exists():
                result = _render(data, mode)
                with NamedTemporaryFile(dir=_cache.name, delete=False) as tmp:
                    tmp.write(result)
                Path(tmp.name).replace(saved)
        return saved.read_bytes()

    if not whole:
        return copy(name)
    # The 18-sortie archive exceeds 50 MB. Keep the ZIP off the worker heap.
    with TemporaryDirectory(dir=_cache.name) as staging:
        path = Path(staging) / "collection.zip"
        _write_collection(path, man, mode, copy)
        saved = Path(_cache.name) / (sha256(manifest.read_bytes()).hexdigest() + mode + ".zip")
        path.replace(saved)
        return saved


def _write_collection(out, man, mode, copy):
    with ZipFile(out, "w", ZIP_DEFLATED) as archive:
        for entry in man["files"]:
            path = entry["path"]
            data = copy(path)
            archive.writestr("pp_campaign/" + path, data)
            entry.update(bytes=len(data), sha256=sha256(data).hexdigest())
        man["digest"] = packfmt.digest_of(man["files"])
        man["x_map_overlay"] = mode
        archive.writestr("pp_campaign/pack.json", json.dumps(man, ensure_ascii=False))
