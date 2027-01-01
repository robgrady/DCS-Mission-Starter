"""Verify workspace coordinates, clocks and overlays against DCS archive data."""
from copy import deepcopy
from zipfile import ZipFile

from dcs import lua
from fastapi.testclient import TestClient
import pytest

from missiongen import Recipe, generate
from missiongen.miz_edit import InvalidMission
from missiongen.workspace import mission_workspace
from server.app import app


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def preview(client, **recipe):
    response = client.post("/api/workspace-preview", json={"recipe": recipe})
    assert response.status_code == 200, response.text[:500]
    return response.json()


def test_preview_matches_separate_native_export(tmp_path, client):
    recipe = dict(map="nevada", aircraft="F_5E_3", era="coldwar", home_airbase="Nellis",
                  seed=127, bb_targets=True, bb_route=True, bb_historical_airspace=True)
    w = preview(client, **recipe)
    out = tmp_path / "independent.miz"
    generate(Recipe.from_dict(recipe), str(out))
    with ZipFile(out) as z:
        m = lua.loads(z.read("mission").decode())["mission"]
    assert w["projection"]
    assert w["map"] == "nevada" and w["theatre"] == m["theatre"]
    assert any(a["name"] == "Nellis" for a in w["airfields"])
    assert w["start_time"] == m["start_time"]
    groups = [g for c in m["coalition"]["blue"]["country"].values()
              for g in c.get("plane", {}).get("group", {}).values()]
    flight = w["flights"][0]
    assert flight["player"]
    g = next(g for g in groups if g["groupId"] == flight["id"])
    assert flight["name"] == g["name"] and flight["role"] == g["task"]
    assert flight["frequency"] == g["frequency"]
    assert {t["id"] for t in w["timeline"]} == {f["id"] for f in w["flights"]}
    assert len(flight["points"]) == len(g["route"]["points"]) > 2
    for p in flight["points"]:
        saved = g["route"]["points"][p["index"]]
        assert (p["x"], p["y"]) == pytest.approx((saved["x"], saved["y"]))
        assert (p["altitude"], p["speed"]) == pytest.approx((saved["alt"], saved["speed"]))
        if saved["ETA"]:
            assert p["clock"] == m["start_time"] + saved["ETA"]
    assert flight["points"][-1]["action"] == "Landing"
    assert any(t["radius"] for t in w["threats"])
    assert all(t["side"] == "red" for t in w["threats"])
    zones = m["triggers"]["zones"].values()
    assert {(z["name"], z["x"], z["y"]) for z in w["objectives"]} == {
        (z["name"], z["x"], z["y"]) for z in zones if z["name"].startswith("TGT")}
    assert w["objectives"] and w["drawings"]
    # Upload readback and the Builder project the same route without a rebuild.
    upload = client.post("/api/mission-layers", content=out.read_bytes(),
                         headers={"content-type": "application/octet-stream",
                                  "x-mission-layers": '{"workspace":true}'})
    assert upload.status_code == 200
    assert upload.json()["flights"] == w["flights"]
    assert upload.json()["history"] == w["history"]
    assert w["history"] and all(h["source"] for h in w["history"])
    assert not any(h["name"] == "R-4808N" for h in w["history"])


def test_historical_corridors_and_carrier(client):
    berlin = preview(client, map="germany", era="coldwar", aircraft="F_5E_3",
                     bb_historical_airspace=True, mission_date="1980-10-24")
    assert berlin["date"] == "1980-10-24"
    assert any("Hamburg" in d["name"] and d["layer"] == "Common"
               for d in berlin["drawings"])
    naval = preview(client, map="caucasus", aircraft="FA_18C_hornet", era="modern",
                    bb_carrier=True, home_airbase="CARRIER")
    assert any("Stennis" in s["name"] and s["side"] == "blue" for s in naval["ships"])


def test_uploaded_table_sorting_late_flights_midnight_and_drawing_offsets():
    flight = dict(groupId=21, name="Lead", units={1: dict(type="F-4E", skill="Player", x=2, y=3)},
                  route=dict(points={3: dict(x=4, y=5, ETA=0), 2: dict(x=8, y=9, ETA=110),
                                     1: dict(x=2, y=3, ETA=0)}))
    late = dict(flight, groupId=22, lateActivation=True,
                units={1: dict(type="Mi-8MT", skill="Good", x=8, y=3)})
    vehicle = dict(groupId=31, name="SA-6 Gainful battery",
                   units={1: dict(type="Kub 1S91 str", x=2, y=9)})
    line = dict(primitiveType="Line", mapX=100, mapY=500,
                points={2: dict(x=-60, y=50), 1: dict(x=1, y=-3)})
    m = dict(theatre="Caucasus", start_time=86390,
             coalition=dict(red=dict(country={1: dict(plane=dict(group={1: flight}),
                                                      helicopter=dict(group={1: late}))}),
                            blue=dict(country={1: dict(vehicle=dict(group={1: vehicle}))})),
             drawings=dict(layers={1: dict(name="Common", objects={4: line})}))
    original = deepcopy(m)
    w = mission_workspace(m)
    assert m == original
    assert [p["clock"] for p in w["flights"][0]["points"]] == [86390, 86500, None]
    assert w["timeline"][0]["end"] is None and w["timeline"][1]["start"] is None
    assert all(p["clock"] is None for p in w["flights"][1]["points"])
    assert w["threats"][0]["side"] == "blue"
    assert w["threats"][0]["radius"] is None  # a lone radar isn't a battery
    assert w["drawings"][0]["points"] == [dict(x=101, y=497), dict(x=40, y=550)]


def test_workspace_rejects_bad_recipe_and_unsupported_terrain(client):
    response = client.post("/api/workspace-preview", json={"recipe": {"map": "nowhere"}})
    assert response.status_code == 400
    with pytest.raises(InvalidMission):
        mission_workspace({"theatre": "Unknown"})


def test_history_uses_attested_reference_dates_and_original_geometry():
    def chart(theatre, year, month, day):
        return mission_workspace(dict(theatre=theatre, date=dict(Year=year, Month=month, Day=day)))

    assert chart("Falklands", 1982, 4, 29)["history"] == []
    falklands = chart("Falklands", 1982, 4, 30)["history"][0]
    assert falklands["confidence"] == "Documented" and falklands["source"].startswith("https:")
    assert falklands["kind"] == "polygon" and len(falklands["points"]) == 96
    assert falklands["date"] == "1982-04-30"
    assert falklands["validity"] == "operational_validity_unknown"
    assert chart("Normandy", 1944, 6, 5)["history"] == []
    assert chart("Normandy", 1944, 6, 6)["history"][0]["confidence"] == "Reconstructed"
    assert chart("Afghanistan", 2011, 5, 1)["history"] == []  # illustrative training shapes
    bad = chart("GermanyCW", 1981, 2, 29)
    assert bad["date"] is None and bad["history"] == [] and bad["warnings"]
    assert not chart("GermanyCW", 2011, 3, 1)["history"]
    berlin = chart("GermanyCW", 1981, 3, 1)["history"]
    assert any(h["kind"] == "circle" and h["radius"] == pytest.approx(20 * 1609.34) for h in berlin)
    assert any(h["kind"] == "polygon" and len(h["points"]) == 4 for h in berlin)


def test_estimates_chain_at_incoming_speed_until_gap_or_new_saved_time():
    points = {
        1: dict(x=0, y=0, ETA=0, speed=0),
        2: dict(x=300, y=400, speed=200),            # 500 m in 2.5 s
        3: dict(x=300, y=600, ETA=0, speed=100),     # 200 m in 2 s
        4: dict(x=400, y=600, ETA=120, speed=100),   # explicit reset
        5: dict(x=700, y=600, speed=150),
        6: dict(x=800, y=600, speed=0),              # missing time and no speed
        7: dict(x=900, y=600, speed=100),            # no prior arrival
        8: dict(x=900, y=900, ETA=155),
        9: dict(x=900, y=1000, speed=100),
        10: dict(x=900, y=1100),                    # cannot borrow prior speed
        11: dict(x=900, y=1200, ETA=200),
        12: dict(x=1000, speed=50),                 # no east coordinate
        13: dict(x=900, y=1300, speed=100),
    }
    group = dict(groupId=1, start_time=20, units={1: dict(type="F-4E", skill="Player", x=0, y=0)},
                 route=dict(points=points))
    groups = {1: group, 2: dict(group, groupId=2, lateActivation=True),
              3: dict(group, groupId=3, uncontrolled=True)}
    m = dict(theatre="Caucasus", start_time=86380,
             coalition=dict(blue=dict(country={1: dict(plane=dict(group=groups))})))
    before = deepcopy(m)
    w = mission_workspace(m)
    assert m == before
    active, late, parked = w["flights"]
    route = active["points"]
    assert [p["estimated_eta"] for p in route] == [
        None, 22.5, 24.5, None, 122, None, None, None, 156, None, None, None]
    assert route[1]["estimated_clock"] == 86402.5
    assert route[1]["clock"] is None and route[1]["eta"] is None
    assert route[3]["clock"] == 86500 and route[3]["estimated_clock"] is None
    assert all(p["estimated_eta"] is None and p["estimated_clock"] is None
               for f in (late, parked) for p in f["points"])
    assert any("incoming waypoint speed" in note for note in w["warnings"])
    del m["start_time"]
    p = mission_workspace(m)["flights"][0]["points"][1]
    assert p["estimated_eta"] == 22.5 and p["estimated_clock"] is None
