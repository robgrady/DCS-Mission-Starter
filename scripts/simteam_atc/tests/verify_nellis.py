"""Test the pinned Nellis 1.8.0 release with Python 3 and LuaJIT, without DCS."""
from hashlib import sha256
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile


TESTS = Path(__file__).resolve().parent
PACKAGE = TESTS.parents[2] / "missions" / "nttr-red-flag-83-1"
MIZ = PACKAGE / "NTTR-Red-Flag-83-1-Lancer-Ford-1.8.0.miz"
DIGEST = "403c310ec7b079259cf356fc55a2436a657bb3d5d4edd57348964f2aa5ab45ee"


def duration(data):
    """Read the final PCM granule in a single logical Ogg Vorbis stream."""
    if data[28:35] != b"\x01vorbis" or struct.unpack_from("<BI", data, 39) != (1, 44100):
        raise ValueError("Expected mono 44.1 kHz Vorbis")
    offset = 0
    while offset < len(data):
        if data[offset:offset + 4] != b"OggS":
            raise ValueError("Broken Ogg framing")
        sizes = offset + 27
        end = sizes + data[offset + 26]
        next_page = end + sum(data[sizes:end])
        if data[offset + 5] & 4:
            samples, = struct.unpack_from("<q", data, offset + 6)
            if next_page == len(data) and samples > 0:
                return samples / 44100
            break
        offset = next_page
    raise ValueError("Missing end of Ogg stream or unexpected chained stream")


def run(out):
    # The tests execute Lua from this exact trusted archive. Reject unknown files.
    if sha256(MIZ.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit("Unexpected Nellis 1.8.0 archive. Refusing to execute its Lua.")
    mission = out / "mission"
    controller = out / "LancerGround.lua"
    route = out / "LancerRoute.lua"
    timings = out / "durations.lua"
    with ZipFile(MIZ) as archive:
        names = archive.namelist()
        if archive.testzip() or len(names) != len(set(names)):
            raise SystemExit("Archive has corrupt or duplicate members")
        mission.write_bytes(archive.read("mission"))
        controller.write_bytes(archive.read("l10n/DEFAULT/LancerGround.lua"))
        lengths = {n: duration(archive.read(n)) for n in names if n.endswith(".ogg")}
        if len(lengths) != 51 or sum("Bravo" in n for n in lengths) != 8:
            raise SystemExit("Expected 51 recordings including eight Bravo files")
        entries = re.findall(r"duration=([\d.]+),file='([^']+.ogg)'", controller.read_text())
        if len(entries) != 36:
            raise SystemExit(f"Expected 36 timed exchanges, found {len(entries)}")
        for seconds, filename in entries:
            if not -1e-9 <= float(seconds) - lengths[filename] <= 0.01001:
                raise SystemExit(f"Unexpected transmission duration for {filename}")
        timings.write_text("return {\n" + "".join(
            f'  ["{path}"]={seconds:.10f},\n' for path, seconds in sorted(lengths.items())
        ) + "}\n")
    suites = [
        ("trigger_test.lua", mission, route),
        ("ford_test.lua", mission),
        ("departure_test.lua", controller, "--bundle"),
        ("recovery_test.lua", controller),
        ("air_test.lua", controller, mission),
        ("ford_atc_test.lua", controller, mission),
        ("radio_test.lua", mission, route),
        ("ford_atc_test.lua", controller, mission, timings),
    ]
    for suite in suites:
        print(f"Running {suite[0]}" + (" with ATIS scenarios" if timings in suite else ""), flush=True)
        subprocess.run(["luajit", *suite], check=True, cwd=TESTS, timeout=65)
    subprocess.run([sys.executable, "ford_pages.py"], check=True, cwd=TESTS)
    files = {f"l10n/DEFAULT/{p.name}": p for p in (PACKAGE / "audio").glob("*.ogg")}
    with ZipFile(MIZ) as archive:
        if files.keys() != lengths.keys() or any(
            path.read_bytes() != archive.read(name) for name, path in files.items()
        ):
            raise SystemExit("Published OGGs differ from mission audio")
    print("Matched all 51 recordings to the Nellis mission")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as workspace:
        run(Path(workspace))
