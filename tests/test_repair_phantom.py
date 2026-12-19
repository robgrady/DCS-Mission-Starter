"""Native Proud Phantom fixes. Set PHANTOM_PACK to audit a repaired .sspack."""
import io
import json
import os
from pathlib import Path
import zipfile

import pytest
from dcs import lua
from dcs.planes import F_4E_45MC

from missiongen import packfmt
from scripts.repair_phantom import BOMB, MAVERICK, NOTES, PRACTICE, _groups, repair_mission


@pytest.mark.parametrize("station,store", [(7, BOMB), (7, PRACTICE), (3, MAVERICK)])
def test_corrected_loads_are_native_phantom_stations(station, store):
    pylon = getattr(F_4E_45MC, f"Pylon{station}")
    assert (station, store) in [(x[0], x[1]["clsid"]) for x in vars(pylon).values()
                                if isinstance(x, tuple) and len(x) == 2]


def test_red_flag_repairs_both_aircraft_without_losing_resources():
    flight = {"units": {i: {"skill": skill, "payload": {"pylons": {}}}
                        for i, skill in enumerate(("Player", "High"), 1)},
              "route": {"points": {1: {"task": {"params": {"tasks": {1: {"key": "CAP"}}}}}}}}
    m = {"descriptionText": "intro", "coalition": {"blue": {"country": {
        1: {"plane": {"group": {1: flight}}}}}}}
    source = io.BytesIO()
    with zipfile.ZipFile(source, "w") as z:
        z.writestr("mission", lua.dumps(m, "mission"))
        z.writestr("l10n/DEFAULT/dictionary", lua.dumps({"intro": "Existing context"}, "dictionary"))
        z.writestr("KNEEBOARD/IMAGES/chart.png", b"keep")
    with zipfile.ZipFile(io.BytesIO(repair_mission(source.getvalue(), 1))) as z:
        m = lua.loads(z.read("mission").decode())["mission"]
        assert z.read("KNEEBOARD/IMAGES/chart.png") == b"keep"
        assert b"Existing context" in z.read("l10n/DEFAULT/dictionary")
        group = next(_groups(m, "blue", "plane"))
        assert group["task"] == "Ground Attack"
        assert not group["route"]["points"][1]["task"]["params"]["tasks"]
        assert [u["payload"]["pylons"][7]["CLSID"] for u in group["units"].values()] == [BOMB, BOMB]


@pytest.mark.skipif(not os.getenv("PHANTOM_PACK"), reason="Requires authored campaign release")
def test_published_phantom_native_exercises():
    files = packfmt.read_archive(Path(os.environ["PHANTOM_PACK"]).read_bytes())
    manifest = json.loads(files["pack.json"])
    packfmt.verify(manifest, files)
    for num in NOTES:
        names = manifest["syllabus"][num - 1]["files"]
        with zipfile.ZipFile(io.BytesIO(files[names["mission"]])) as z:
            m = lua.loads(z.read("mission").decode())["mission"]
            dictionary = lua.loads(z.read("l10n/DEFAULT/dictionary").decode())["dictionary"]
        assert NOTES[num][1] in dictionary[m["descriptionText"]]
        flight = next(g for g in _groups(m, "blue", "plane") if g["units"][1]["skill"] == "Player")
        pts = {p["name"]: p for p in flight["route"]["points"].values()}
        if num in (1, 8, 12, 13, 18):
            station, store = (3, MAVERICK) if num == 13 else (7, PRACTICE if num == 8 else BOMB)
            for unit in flight["units"].values():
                assert unit["payload"]["pylons"][station]["CLSID"] == store
        if num in (1, 18):
            assert any((g["x"], g["y"]) == (pts["TARGET"]["x"], pts["TARGET"]["y"])
                       for g in _groups(m, "red", "static"))
        if num in (8, 12, 13):
            targets = [g for g in _groups(m, "red", "vehicle") if g["name"].startswith("Range ")]
            assert len(targets) == (3 if num == 8 else 2)
            if num == 12:
                for j,g in enumerate(targets, 1):
                    assert str(g["units"][1]["unitId"]) in m["trig"]["conditions"][j]
                    assert f"DictKey_PP12_{j}" in m["trig"]["actions"][j]
        if num in (2, 14, 18):
            groups = [g for g in _groups(m, "red" if num == 2 else "blue", "plane")
                      if g.get("lateActivation")]
            assert len(groups) == (2 if num == 2 else 1)
            for j,g in enumerate(groups, 1):
                assert g["units"][1]["type"] == ("F-5E-3" if num == 2 else "MiG-21Bis")
                assert f"a_activate_group({g['groupId']})" in m["trig"]["actions"][j]
                assert str(flight["units"][1]["unitId"]) in m["trig"]["conditions"][j]
            ai = groups[0]["route"]["points"][1]["task"]["params"]["tasks"][1]
            if num == 14:
                assert ai["params"]["action"]["params"] == {"name": 0, "value": 4}
            if num == 18:
                assert ai["id"] == "Escort" and ai["params"]["groupId"] == flight["groupId"]
