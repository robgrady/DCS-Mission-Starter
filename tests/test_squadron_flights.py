"""Read aircraft, tasks, parking and channels back from actual PyDCS archives."""
import math
from zipfile import ZipFile

import dcs.lua
import pytest

from missiongen import Recipe
from missiongen.artifacts import _normalize_zip_times
from missiongen.builder import StarterBuilder
from missiongen.recipe import RecipeError


def _build(tmp_path, flights, **options):
    data = dict(map="caucasus", era="modern", aircraft="F_16C_50", callsign="Dodge",
                start="warm", home_airbase="Kutaisi", seed=727, bb_kneeboard=False,
                bb_tanker=False, bb_awacs=False, bb_ambient=False, bb_dressing=False,
                bb_sams=False, bb_range=False, bb_branding=False, bb_targets=False,
                waypoints=[dict(id="join", name="JOIN", position={"lat": 42.2, "lon": 42.3},
                                altitude=4100, speed=205)], route_recovery="home",
                squadron={"flights": flights})
    builder = StarterBuilder(Recipe.from_dict({**data, **options}))
    path = tmp_path / "squadron.miz"
    builder.build().save(str(path))
    _normalize_zip_times(str(path))
    with ZipFile(path) as z:
        mission = dcs.lua.loads(z.read("mission").decode())["mission"]
    groups = {g["name"]: g for c in mission["coalition"]["blue"]["country"].values()
              for g in c.get("plane", {}).get("group", {}).values()}
    return builder, groups


def _tasks(group, waypoint=1):
    return list(group["route"]["points"][waypoint]["task"]["params"]["tasks"].values())


def test_ordered_stands_mixed_crew_and_native_escort(tmp_path):
    flights = [
        dict(callsign="Colt", aircraft="F_16C_50", slots=2, clients=1, frequency=265.125),
        dict(callsign="Ford", aircraft="F_16C_50", slots=2, clients=2, role="training",
             loadout="clean", start="cold", parking=[35, 8], route="local"),
    ]
    _, groups = _build(tmp_path, flights)
    lead, escort, trainer = (groups[name] for name in ("Dodge 1", "Colt 1", "Ford 1"))
    assert [u["parking"] for u in trainer["units"].values()] == [35, 8]
    assert len({u["parking"] for g in (lead, escort, trainer) for u in g["units"].values()}) == 5
    assert all(not u["payload"]["pylons"] for u in trainer["units"].values())
    assert trainer["route"]["points"][1]["type"] == "TakeOffParking"
    assert escort["route"]["points"][1]["type"] == "TakeOffParkingHot"
    assert escort["task"] == "Escort"
    assert _tasks(escort)[0]["params"]["groupId"] == lead["groupId"]
    assert [u["skill"] for u in escort["units"].values()] == ["Client", "High"]
    assert [u["callsign"]["name"] for u in escort["units"].values()] == ["Colt11", "Colt12"]
    assert escort["units"][1]["callsign"][1] == 4
    assert escort["units"][1]["payload"]["pylons"]
    assert escort["units"][1]["Radio"][1]["channels"][1] == escort["frequency"] == 265.125
    saved = (tmp_path / "squadron.miz").read_bytes()
    _build(tmp_path, flights)
    assert (tmp_path / "squadron.miz").read_bytes() == saved


def test_ai_support_orbits_presets_and_beacon_match_archive_clock(tmp_path):
    flights = [
        dict(callsign="Colt", aircraft="E_3A", role="awacs", frequency=253.25, delay=90),
        dict(callsign="Ford", aircraft="KC_135", role="tanker", frequency=264.25,
             start_altitude=6150, start_speed=210, delay=125),
        dict(callsign="Chevy", aircraft="A6E", role="tanker", frequency=265),
        dict(callsign="Uzi", aircraft="F_14B_U", role="cover", start="air", frequency=266.25),
    ]
    builder, groups = _build(tmp_path, flights)
    for name, main, action, delay in [("Colt 1", "AWACS", "AWACS", 90),
                                       ("Ford 1", "Refueling", "Tanker", 125)]:
        g = groups[name]
        assert g["task"] == main and _tasks(g)[0]["id"] == action
        assert g["units"][1]["skill"] == "High" and g["start_time"] == delay
        track = g["route"]["points"]
        assert [p["name"] for p in track.values()] == ["", "TRACK IN", "TRACK OUT"]
        assert track[2]["ETA"] == delay + round(2000 / track[2]["speed"])
        assert track[2]["ETA_locked"] and not track[2]["speed_locked"]
        orbit = _tasks(g, 2)[0]
        assert orbit["id"] == "Orbit" and orbit["params"]["pattern"] == "Race-Track"
        assert orbit["params"]["speed"] == track[1]["speed"]
        assert orbit["params"]["altitude"] == track[1]["alt"]
        actions = {t["params"]["action"]["id"]: t["params"]["action"]["params"]
                   for t in _tasks(g) if t["id"] == "WrappedAction"}
        assert actions["SetFrequency"]["frequency"] == g["frequency"] * 1_000_000
        if action == "Tanker":
            beacon = actions["ActivateBeacon"]
            assert beacon["unitId"] == g["units"][1]["unitId"]
            card = next(row for row in builder.context.comms.entries if row[0] == "Tanker")
            assert card[3] == str(beacon["channel"]) + beacon["modeChannel"]
    assert groups["Chevy 1"]["units"][1]["payload"]["pylons"][3]["CLSID"]
    assert groups["Uzi 1"]["task"] == "CAP"
    for radio in groups["Uzi 1"]["units"][1]["Radio"].values():
        assert [radio["channels"][n] for n in (1, 3, 4)] == [266.25, 253.25, 264.25]


def test_air_spawn_custom_sead_and_independent_strike(tmp_path):
    position = {"x": -240000, "y": 660000}
    flights = [
        dict(callsign="Colt", aircraft="F_16C_50", role="sead", slots=2, clients=0,
             start="air", start_position=position, start_altitude=4750, start_speed=211.5,
             route="custom", route_recovery="Batumi", waypoints=[
                 dict(id="gate", name="GATE", position={"x": -230000, "y": 690000},
                      altitude=3500, speed=199.5)]),
        dict(callsign="Chevy", aircraft="F_16C_50", role="strike", clients=0,
             home_airbase="Senaki-Kolkhi", route_recovery=None),
    ]
    builder, groups = _build(tmp_path, flights)
    sead, strike = groups["Colt 1"], groups["Chevy 1"]
    a, b = sead["units"].values()
    assert (a["x"], a["y"], a["alt"], a["speed"]) == (-240000, 660000, 4750, 211.5)
    assert math.hypot(a["x"] - b["x"], a["y"] - b["y"]) == pytest.approx(150)
    assert sead["task"] == "SEAD" and _tasks(sead)[0]["key"] == "SEAD"
    _, gate, end = sead["route"]["points"].values()
    assert (gate["name"], gate["alt"], gate["speed"]) == ("GATE", 3500, 199.5)
    assert end["type"] == "Land"
    assert end["airdromeId"] == next(f.id for f in builder.context.own_fields if f.name == "Batumi")
    assert strike["task"] == "Ground Attack" and len(strike["route"]["points"]) == 2
    assert strike["route"]["points"][1]["airdromeId"] != groups["Dodge 1"]["route"]["points"][1]["airdromeId"]
    assert any("bombing actions" in warning for warning in builder.warnings)


def test_exact_livery_reaches_every_aircraft(tmp_path):
    ident = "421st_TFS_SEA_68-336"
    _, groups = _build(tmp_path, [dict(callsign="Colt", aircraft="F_4E_45MC",
                                       livery=ident, slots=2, start="air")],
                       aircraft="F_4E_45MC", era="coldwar")
    assert [u["livery_id"] for u in groups["Colt 1"]["units"].values()] == [ident, ident]


@pytest.mark.parametrize("override", [
    {"home_airbase": "Not a field"}, {"route_recovery": "Not a field"},
    {"parking": [99999]}, {"parking": [8]},
])
def test_refuse_missing_field_or_claimed_stand_without_fallback(tmp_path, override):
    with pytest.raises(RecipeError, match="airfield|stand"):
        _build(tmp_path, [dict(callsign="Colt", aircraft="F_16C_50", parking=[8]),
                          dict(callsign="Ford", aircraft="F_16C_50", **override)])


def test_stock_ai_keeps_briefed_agencies_and_distinct_spoken_ids(tmp_path):
    flights = [
        dict(callsign="Enfield", aircraft="F_16C_50", role="cover"),
        dict(callsign="Ford", aircraft="KC_135", role="tanker", frequency=266),
        dict(callsign="Uzi", aircraft="E_3A", role="awacs", frequency=267),
    ]
    builder, groups = _build(tmp_path, flights, bb_tanker=True, bb_awacs=True, bb_ambient=True)
    for name, agency in [("Texaco", "Tanker"), ("Overlord", "AWACS")]:
        group = groups[name]
        assert group["units"][1]["callsign"]["name"] == name + "11"
        card = next(row for row in builder.context.comms.entries if row[0] == agency)
        assert float(card[2]) == group["frequency"]
    fighters = [g for name, g in groups.items()
                if name.startswith("Ambient friendly") or name in ("Enfield 1", "Dodge 1")]
    assert len(fighters) > 2
    identities = [g["units"][1]["callsign"] for g in fighters]
    assert len({(c[1], c[2]) for c in identities}) == len(identities)
