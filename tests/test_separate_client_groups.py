from zipfile import ZipFile

import pytest

from dcs import lua
from missiongen import Recipe, generate
from missiongen.recipe import RecipeError
from missiongen.share import decode_recipe, encode_recipe


def group_recipe(**settings):
    return Recipe.from_dict({
        "map": "sinai", "era": "coldwar", "lineup": "proud_phantom",
        "home_airbase": "Cairo West", "aircraft": "F_4E_45MC",
        "slots": 3, "veteran_wingmen": 1, "player_slot": "client",
        "separate_client_groups": True, "player_arm": False, "callsign": "Dodge",
        "mission_date": "1980-07-10", "start_time": "08:30",
        "waypoints": [{"id": "checkpoint", "name": "CHECKPOINT",
                       "position": {"x": 12000, "y": -48000}, "altitude": 1200, "speed": 135}],
        "route_recovery": "home", "bb_dressing": False, "bb_awacs": False,
        "bb_tanker": False, "bb_ambient": False, "bb_sams": False, "bb_kneeboard": False,
        **settings,
    })


def native_groups(path):
    with ZipFile(path) as bundle:
        mission = lua.loads(bundle.read("mission").decode("utf-8"))["mission"]
    return [group for country in mission["coalition"]["blue"]["country"].values()
            for group in country.get("plane", {}).get("group", {}).values()
            if any(unit["skill"] == "Client" for unit in group["units"].values())]


@pytest.mark.parametrize("start, native_type", [("cold", "TakeOffParking"), ("warm", "TakeOffParkingHot")])
def test_generated_clients_each_have_a_group_and_reserved_parking(tmp_path, start, native_type):
    path = tmp_path / "groups.miz"
    recipe = group_recipe(start=start)
    report = generate(recipe, str(path))["readiness"]["flight"]
    lead, second = native_groups(path)
    assert [u["skill"] for u in lead["units"].values()] == ["Client", "High"]
    assert [u["skill"] for u in second["units"].values()] == ["Client"]
    assert (lead["name"], second["name"]) == ("Dodge 1", "Dodge 2")
    assert len({lead["groupId"], second["groupId"]}) == 2
    assert len({u["unitId"] for group in (lead, second) for u in group["units"].values()}) == 3
    assert len({u["parking"] for group in (lead, second) for u in group["units"].values()}) == 3
    for index, group in enumerate((lead, second), 1):
        first = group["units"][1]
        start_point = group["route"]["points"][1]
        assert first["callsign"]["name"] == f"Dodge{index}1"
        assert first["Radio"][1]["channels"][1] == lead["frequency"] == second["frequency"]
        assert start_point["airdromeId"] == 18
        assert start_point["type"] == native_type
        assert (start_point["x"], start_point["y"]) == (first["x"], first["y"])
        assert first["type"] == "F-4E-45MC"
        assert first["payload"]["pylons"] == {}
        assert first["payload"]["gun"] == 0
    assert list(lead["route"]["points"].values())[1:] == list(second["route"]["points"].values())[1:]
    assert (report["human_aircraft"], report["ai_aircraft"]) == (2, 1)
    assert "separate groups" in report["text"]


def test_legacy_recipe_and_share_links_keep_their_group_behavior(tmp_path):
    legacy = tmp_path / "legacy.miz"
    unchanged = decode_recipe(encode_recipe(group_recipe(separate_client_groups=False)))
    assert not unchanged.separate_client_groups
    generate(unchanged, str(legacy))
    lead, = native_groups(legacy)
    assert [unit["skill"] for unit in lead["units"].values()] == ["Client", "Client", "High"]
    assert decode_recipe(encode_recipe(group_recipe())).separate_client_groups


def test_one_client_with_veterans_stays_with_the_original_lead(tmp_path):
    path = tmp_path / "one-client.miz"
    generate(group_recipe(veteran_wingmen=2), str(path))
    lead, = native_groups(path)
    assert [unit["skill"] for unit in lead["units"].values()] == ["Client", "High", "High"]


@pytest.mark.parametrize("settings", [
    {"player_slot": "player"},
    {"start": "runway"},
    {"home_airbase": "CARRIER"},
    {"player_arm": True},
    {"formation": "route"},
    {"template": "qf_bfm"},
])
def test_separate_groups_refuse_incompatible_field_settings(settings):
    with pytest.raises(RecipeError, match="separate_client_groups"):
        group_recipe(**settings)
