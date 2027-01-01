"""Check the Squadron Operations clock against serialized DCS groups."""
import json
from math import hypot
from zipfile import ZipFile

import dcs.lua
import pytest

from missiongen import Recipe
from missiongen.builder import StarterBuilder
from missiongen.recipe import RecipeError
from missiongen.timing import hhmmss


def _recipe(*, flights=None, **squadron):
    points = [
        dict(id="join", name="JOIN", position={"lat": 42.2, "lon": 42.3},
             altitude=4100, speed=205, purpose="rendezvous"),
        dict(id="drum", name="DRUM", position={"x": -240000, "y": 660000},
             altitude=3200, speed=180, purpose="target"),
    ]
    if flights is None:
        flights = [dict(callsign="Colt", aircraft="F_16C_50", role="cover", slots=2,
                        clients=0, start="air", frequency=252, route="lead", route_recovery="home")]
    return dict(map="caucasus", era="modern", aircraft="F_16C_50", callsign="Dodge",
                home_airbase="Kutaisi", slots=2, veteran_wingmen=1, player_slot="client",
                start="air", start_position={"lat": 42.1, "lon": 42.1}, start_altitude=5000,
                start_time="23:36:11", waypoints=points, route_recovery="home", seed=321,
                bb_sams=False, bb_dressing=False, bb_ambient=False, bb_tanker=False,
                bb_awacs=False, bb_targets=False, bb_range=False, bb_branding=False,
                bb_navpoints=False, bb_kneeboard=False, squadron=dict(flights=flights, **squadron))


def _build_and_read(tmp_path, data):
    builder = StarterBuilder(Recipe.from_dict(data))
    path = tmp_path / "squadron.miz"
    builder.build().save(str(path))
    with ZipFile(path) as z:
        native = dcs.lua.loads(z.read("mission").decode())["mission"]
    stats = builder.context.stats
    plan = stats["squadron"]
    json.dumps(plan, allow_nan=False)
    assert native["start_time"] == plan["start"] == 23 * 3600 + 36 * 60 + 11
    groups = {g["groupId"]: g for c in native["coalition"]["blue"]["country"].values()
              for g in c.get("plane", {}).get("group", {}).values()}
    for flight in plan["flights"]:
        group = groups[flight["id"]]
        assert group["name"] == flight["name"]
        assert group["start_time"] == flight["delay"] == flight["start"] - plan["start"]
        assert sum(u["skill"] == "Client" for u in group["units"].values()) == flight["clients"]
        assert len(group["units"]) == flight["slots"]
        points = list(group["route"]["points"].values())
        assert len(points) == len(flight["points"])
        assert points[0]["ETA"] == group["start_time"]
        elapsed = 0
        for index, (wp, row) in enumerate(zip(points, flight["points"])):
            assert row["index"] == index
            assert wp["ETA"] == row["elapsed"] == row["clock"] - native["start_time"]
            elapsed += row["leg_s"]
            assert row["cum_s"] == elapsed
            if index:
                assert flight["takeoff"] + elapsed == row["clock"]
                locked = not flight["clients"] and wp["type"] != "Land"
                assert wp["ETA_locked"] is locked
                if locked:
                    assert not wp["speed_locked"]
        if flight["recovery"]:
            before, last = points[-2:]
            distance = hypot(last["x"] - before["x"], last["y"] - before["y"])
            assert last["type"] == "Land" and last["speed"] == 0
            assert last["ETA"] - before["ETA"] == round(distance / before["speed"])
            assert flight["recovery"] == native["start_time"] + last["ETA"]
    assert not [w for w in builder.warnings if w.startswith("SAY/DO:")]
    return stats


def test_midnight_tot_cloned_ai_and_independent_client(tmp_path):
    data = _recipe(tot="00:15:12", lead_delay=90)
    flights = data["squadron"]["flights"]
    flights[0]["offset"] = -120
    flights.append(dict(callsign="Ford", aircraft="F_16C_50", role="training",
                        home_airbase="Kobuleti", slots=1, clients=1, frequency=253, start="warm",
                        route="custom", waypoints=[data["waypoints"][0]], route_recovery="home",
                        offset=75, target=1, delay=180))
    stats = _build_and_read(tmp_path, data)
    plan = stats["squadron"]
    lead, ai, client = plan["flights"]
    assert plan["tot"] == 86400 + 15 * 60 + 12 == lead["target"]
    assert lead["target_index"] == ai["target_index"] == 2
    assert ai["target"] == plan["tot"] - 120
    assert client["target"] == plan["tot"] + 75
    assert client["takeoff"] == client["start"] + 180
    assert client["delay"] >= 180 and lead["delay"] >= 90
    for leg, point in zip(stats["route_legs"], lead["points"][1:]):
        assert leg["eta_s"] == point["elapsed"]
        assert leg["eta"] == hhmmss(point["clock"])


def test_automatic_lead_card_and_local_flight_keep_their_own_delays(tmp_path):
    data = _recipe(session_minutes=15, lead_delay=123, lead_endurance=10)
    data.update(waypoints=None, route_recovery=None, start="cold", start_position=None,
                start_altitude=None, bb_targets=True, bb_route=True)
    data["squadron"]["flights"][0].update(start="warm", delay=423, route="local")
    stats = _build_and_read(tmp_path, data)
    card = stats["timing"]
    plan = stats["squadron"]
    lead, local = plan["flights"]
    assert plan["tot"] is None and local["target"] is None
    assert local["delay"] == 423 and lead["delay"] == 123
    assert lead["takeoff"] == local["takeoff"] == plan["start"] + 123 + 480
    assert card["takeoff_s"] == card["anchor_s"] == 123 + 480
    assert card["takeoff_clock"] == hhmmss(lead["takeoff"])
    assert lead["target"] == plan["start"] + card["rows"][-1]["eta_s"]
    for leg, point in zip(card["rows"], lead["points"][1:]):
        assert leg["eta_s"] == point["elapsed"] and leg["cum_s"] == point["cum_s"]
    assert any("endurance" in w for w in plan["warnings"])
    assert any("session" in w for w in plan["warnings"])
    assert any("departures" in w for w in plan["warnings"])


def test_gate_override_and_same_time_spacing_advisory(tmp_path):
    data = _recipe(tot="00:10", lead_target=1)
    plan = _build_and_read(tmp_path, data)["squadron"]
    lead, ai = plan["flights"]
    assert lead["target_index"] == ai["target_index"] == 1
    assert lead["target"] == ai["target"] == 87000
    assert any("target spacing" in w for w in plan["warnings"])


@pytest.mark.parametrize("patch, message", [
    ({"tot": "23:36:12"}, "Earliest"),
    ({"tot": "23:10"}, "precedes"),
    ({"tot": "00:00", "lead_delay": 1600}, "Earliest"),
    ({"lead_target": 3}, "waypoint"),
])
def test_unreachable_gate_or_landing_as_target_is_rejected(patch, message):
    with pytest.raises(RecipeError, match=message):
        StarterBuilder(Recipe.from_dict(_recipe(**patch))).build()


def test_orbit_has_an_arrival_and_no_fictional_end_of_service(tmp_path):
    data = _recipe(tot="00:10", flights=[dict(callsign="Ford", role="awacs",
                                             aircraft="E_3A", delay=2400, endurance=45)])
    plan = _build_and_read(tmp_path, data)["squadron"]
    lead, support = plan["flights"]
    assert support["start"] == plan["start"] + 2400
    assert support["on_station"] == support["points"][1]["clock"] > lead["target"]
    assert support["target"] is support["end"] is support["recovery"] is None
    assert any("reaches its orbit" in w for w in plan["warnings"])
    assert any("support coverage" in w for w in plan["warnings"])


def test_early_offset_respects_secondary_minimum_delay():
    data = _recipe(tot="00:05")
    data["squadron"]["flights"][0].update(delay=1500, offset=-300)
    with pytest.raises(RecipeError, match="Colt.*Earliest"):
        StarterBuilder(Recipe.from_dict(data)).build()


@pytest.mark.parametrize(('delay', 'elapsed'), [(0, '8 min'), (1103, '26:23')])
def test_takeoff_elapsed_in_markdown_and_native_brief_includes_lead_delay(tmp_path, delay, elapsed):
    from missiongen import generate

    data = _recipe(lead_delay=delay)
    data.update(waypoints=None, route_recovery=None, start='cold', start_position=None,
                start_altitude=None, bb_targets=True, bb_route=True, bb_briefing=True)
    path = tmp_path / 'delay.miz'
    generate(Recipe.from_dict(data), str(path), brief_dir=str(tmp_path))
    with ZipFile(path) as archive:
        native = dcs.lua.loads(archive.read('mission').decode())['mission']
        dictionary = dcs.lua.loads(archive.read('l10n/DEFAULT/dictionary').decode())['dictionary']
    wheels_up = hhmmss(native['start_time'] + delay + 480)
    expected = f'Wheels up {wheels_up} ({elapsed} after the mission clock starts'
    assert expected in dictionary[native['descriptionText']]
    assert expected in (tmp_path / 'Mission_Brief.md').read_text()
