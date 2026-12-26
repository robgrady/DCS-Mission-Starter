"""Read and exercise only the pinned Syria Carrier Strike 0.2.1 archive."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile


SUITE = Path(__file__).resolve().parent
PACKAGE = SUITE.parents[1]
ARCHIVE = PACKAGE / "Syria-Carrier-Strike-0.2.1.miz"
EXPECTED = "55c23acdc2a14fb7ce2b57e226b5c5fe066a050ba3c2e7a6fec536a34dca7b3a"
LOC = "l10n/DEFAULT/"
CUE = re.compile(
    r'\["(\w+)"\]=\{\["asset"\]="(S\w+\.ogg)",'
    r'\["caption"\]="(?:\\.|[^"\\])*",\["duration"\]=([0-9.]+)'
)


def duration(raw):
    """Read the last PCM granule of a single mono Ogg Vorbis stream."""
    assert raw[28:35] == b"\x01vorbis" and struct.unpack_from("<BI", raw, 39) == (1, 44100)
    pos = 0
    while pos < len(raw):
        assert raw[pos:pos + 4] == b"OggS"
        sizes = pos + 27
        end = sizes + raw[pos + 26]
        next_page = end + sum(raw[sizes:end])
        if raw[pos + 5] & 4:
            samples, = struct.unpack_from("<q", raw, pos + 6)
            assert next_page == len(raw) and samples > 0
            return (samples * 1000 + 44099) // 44100 / 1000
        pos = next_page
    raise ValueError("Missing end of Ogg stream")


def audio(z, script):
    assets = sorted(n for n in z.namelist() if n.endswith(".ogg"))
    assert len(assets) == 35 and all(n.startswith(LOC) for n in assets)
    times = {Path(n).name: duration(z.read(n)) for n in assets}
    first = script.decode("utf-8").splitlines()[0]
    cues = CUE.findall(first)
    assert len(cues) == len({key for key, _, _ in cues}) == 37
    assert {name for _, name, _ in cues} == times.keys()
    for key, name, seconds in cues:
        assert times[name] == float(seconds), f"Wrong length for cue {key}"
    assert {key for key, name, _ in cues if name == "S213.ogg"} == {"213", "216", "411"}
    silent = re.findall(r'\["(\w+)"\]=\{\["asset"\]=nil', first)
    assert sorted(silent) == ["212A", "212B", "402", "408", "413B"]
    print("CHECK 35 mono 44.1 kHz Vorbis streams, 37 cue durations and five text-only cues")
    return assets


def crew_files(z):
    cards = sorted(n for n in z.namelist() if n.startswith("KNEEBOARD/") and n.endswith(".png"))
    assert len(cards) == 8
    for i, path in enumerate(cards, 1):
        assert path.startswith(f"KNEEBOARD/F-14BU/IMAGES/{i:02d}_")
        image = z.read(path)
        assert image.startswith(b"\x89PNG\r\n\x1a\n")
        assert struct.unpack_from(">II", image, 16) == (1224, 1584)
    for n, assigned in enumerate(((25, 26, 27, 28), (17, 20, 24, 5), (9, 10, 12, 14)), 1):
        name = f"UZI{100 + n}"
        cartridge = json.loads(z.read(f"DTC/{name}.dtc"))
        data = cartridge["data"]
        assert cartridge["name"] == data["name"] == data["cartridge_name"] == name
        assert cartridge["type"] == data["type"] == "F-14BU"
        assert len(data["NAV"][1]["waypoints"]) == 13
        assert data["TIS"]["own_callsign"].strip() == f"UZI1{n}"
        assert {v.strip() for v in data["TIS"]["send_to_callsigns"]} == (
            {"UZI11", "UZI12", "UZI13"} - {f"UZI1{n}"}
        )
        targets = [st["targets"][0]["name"] for st in data["JDAM"]["stations"]]
        assert targets == [f"S{i:02d}" for i in assigned]
    print("CHECK Eight F-14BU cards and three cartridges with 13 points and four assignments each")


def compare_files(z, assets):
    host = PACKAGE / "Host"
    crew = PACKAGE / "Crew"
    pages = [n for n in z.namelist() if n.startswith("KNEEBOARD/") and n.endswith(".png")]
    copies = [n for n in z.namelist() if n.startswith(LOC) and n.endswith(".png")]
    cartridges = [n for n in z.namelist() if n.endswith(".dtc")]
    assert len(copies) == 5 and len(cartridges) == 3
    for directory, suffix, members in (
        (crew / "Pages", "png", pages),
        (crew / "DTC", "dtc", cartridges),
        (host / "Audio" / "ogg", "ogg", assets),
    ):
        assert {p.name for p in directory.glob(f"*.{suffix}")} == {Path(n).name for n in members}
        for n in members:
            assert (directory / Path(n).name).read_bytes() == z.read(n), n
    for n in copies:
        assert (crew / "Pages" / Path(n).name).read_bytes() == z.read(n), n
    assert (host / "Uzi.lua").read_bytes() == z.read(LOC + "Uzi.lua")
    print("CHECK Matching standalone controller, 35 OGGs, three DTCs, eight cards and five briefing images")


def verify(path):
    if not __debug__:
        raise SystemExit("Run Python with assertions enabled.")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != EXPECTED:
        raise SystemExit("Wrong archive hash. Refusing to run embedded Lua.")
    print(path.name, "SHA-256", EXPECTED)
    with TemporaryDirectory() as tmp:
        out = Path(tmp)
        with ZipFile(BytesIO(raw)) as z:
            assert z.testzip() is None
            assert len(z.namelist()) == len(set(z.namelist()))
            script = z.read(LOC + "Uzi.lua")
            assert b"SCS 0.2.1 ready" in script
            print("Controller SHA-256", sha256(script).hexdigest())
            assets = audio(z, script)
            crew_files(z)
            compare_files(z, assets)
            (out / "runmission.lua").write_bytes(z.read("mission"))
            (out / "runlogic.lua").write_bytes(script)
            (out / "resources.lua").write_bytes(z.read(LOC + "mapResource"))
            (out / "audio.txt").write_bytes("\n".join(assets).encode("ascii"))
        for f in ("archive.lua", "dcs_stub.lua", "run.lua"):
            shutil.copyfile(SUITE / f, out / f)
        env = dict(os.environ, LUA_PATH="./?.lua")
        env.pop("LUA_INIT", None)
        for case in ("archive.lua", "run.lua"):
            print("Running", case, flush=True)
            subprocess.run(["luajit", case], cwd=out, env=env, check=True, timeout=90)


if __name__ == "__main__":
    verify(ARCHIVE)
