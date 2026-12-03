from io import BytesIO
import json
from zipfile import ZipFile

from dcs import lua
from fastapi.testclient import TestClient
import pytest

from missiongen import packs
from missiongen.exercise_edits import edit_weather
from server.app import app


def archive(entries):
    data = BytesIO()
    with ZipFile(data, "w") as output:
        for name, content in entries.items():
            output.writestr(name, content)
    return data.getvalue()


def sample_miz(atmosphere_type=0):
    mission = {
        "weather": {
            "atmosphere_type": atmosphere_type,
            "clouds": {"base": 2500, "preset": "Preset1", "density": 0},
            "qnh": 759,
            "wind": {"atGround": {"speed": 3, "dir": 25}},
        },
        "start_time": 18000,
        "date": {"Year": 1980, "Month": 8, "Day": 20},
        "coalition": {"blue": {"plane": {"group": {1: {"name": "Dodge 1-1"}, 2: {"name": "Springfield 1-1"}}}}},
        "trigrules": {1: {"comment": 'Preserve the ["weather"] = { example}'}, 2: {"comment": "Both crews complete"}},
        "drawings": {"labels": ["HOME APRON"]},
    }
    return archive({
        "mission": lua.dumps(mission, "mission", indent=1),
        "warehouses": b"unchanged",
        "l10n/DEFAULT/dictionary": b"Published brief",
        "KNEEBOARD/IMAGES/01_starter.png": b"embedded kneeboard bytes",
    })


def pack_bytes(miz, exercise=True, version="1.0.0"):
    event = {"n": 2, "id": "joint_familiarization", "label": "Joint familiarization",
             "files": {"mission": "missions/02-joint-familiarization.miz"}}
    if exercise is not False:
        event["exercise_settings"] = ["weather"] if exercise is True else exercise
    manifest = {"format": 2, "id": "exercise_pack", "label": "Exercise pack",
                "version": version, "syllabus": [event]}
    return archive({"pack.json": json.dumps(manifest), event["files"]["mission"]: miz})


@pytest.fixture
def catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(packs, "DATA_DIR", tmp_path / "packs")
    return TestClient(app)


def current_sortie(catalog):
    [sortie] = catalog.get("/api/options").json()["templates"]["pack_exercise_pack"]["pack"]["events"]
    return sortie


@pytest.mark.parametrize("weather,preset", [("clear", None), ("scattered", "Preset1"), ("overcast", "Preset22")])
def test_edit_replaces_only_clouds_and_keeps_archive_resources(weather, preset):
    miz = sample_miz()
    result = edit_weather(miz, weather)
    assert result == edit_weather(miz, weather)
    with ZipFile(BytesIO(miz)) as original, ZipFile(BytesIO(result)) as variant:
        assert variant.testzip() is None
        assert variant.namelist() == original.namelist()
        for path in original.namelist():
            if path != "mission":
                assert variant.read(path) == original.read(path)
        expected = lua.loads(original.read("mission").decode())["mission"]
        actual = lua.loads(variant.read("mission").decode())["mission"]
        expected["weather"].pop("clouds")
        clouds = actual["weather"].pop("clouds")
        assert clouds.get("preset") == preset
        assert actual == expected


def test_download_is_pinned_and_never_replaces_the_original(catalog):
    miz = sample_miz()
    packs.install(pack_bytes(miz), "exercise.sspack")
    sortie = current_sortie(catalog)
    assert sortie["exercise_settings"] == ["weather"]
    endpoint = sortie["exercise_settings_url"]
    variant = catalog.post(endpoint, json={"weather": "overcast"})
    assert variant.status_code == 200
    assert variant.headers["Content-Disposition"].endswith('-overcast.miz"')
    assert variant.content == edit_weather(miz, "overcast")
    assert catalog.post(endpoint, json={"weather": "original"}).content == miz
    assert catalog.get(sortie["mission_url"]).content == miz

    assert catalog.post(endpoint, json={"weather": "storm"}).status_code == 422
    assert catalog.post(endpoint, json={"weather": "clear", "start_time": 0}).status_code == 422
    assert catalog.post(endpoint.partition("?")[0], json={"weather": "clear"}).status_code == 422
    assert catalog.post(endpoint.replace("joint_familiarization", "unknown"),
                        json={"weather": "clear"}).status_code == 404

    packs.install(pack_bytes(miz, version="1.1.0"), "exercise.sspack")
    assert catalog.post(endpoint, json={"weather": "overcast"}).status_code == 409


def test_unopted_sortie_does_not_offer_edits(catalog):
    packs.install(pack_bytes(sample_miz(), exercise=False), "exercise.sspack")
    sortie = current_sortie(catalog)
    assert "exercise_settings" not in sortie
    assert "exercise_settings_url" not in sortie
    [_, revision] = sortie["mission_url"].split("?", 1)
    assert catalog.post("/api/pack/exercise_pack/sorties/joint_familiarization/exercise-settings?" + revision,
                        json={"weather": "clear"}).status_code == 404


@pytest.mark.parametrize("content,cause", [
    (pack_bytes(sample_miz(), exercise=["clock"]), "exercise_settings"),
    (pack_bytes(sample_miz(atmosphere_type=1)), "static weather"),
    (pack_bytes(b"broken archive"), "readable DCS archive"),
])
def test_invalid_opt_in_does_not_publish(content, cause, catalog):
    packs.install(pack_bytes(sample_miz(), exercise=False), "exercise.sspack")
    before = current_sortie(catalog)
    with pytest.raises(packs.PackError, match=cause):
        packs.install(content, "exercise.sspack")
    assert current_sortie(catalog) == before
