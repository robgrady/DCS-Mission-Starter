"""Pack publication and Builder copies share a stable, public selection."""
import io
import json
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from missiongen import packs
from missiongen.packfmt import PackError
from missiongen.share import decode_recipe
from server.app import app


def pack_bytes(mission, recipe=None):
    event = {"id": "arrival", "n": 1, "label": "Arrival",
             "files": {"mission": "missions/arrival.miz", "brief": "brief.pdf"}}
    if recipe is not None:
        event["builder_recipe"] = recipe
    manifest = {"format": 2, "id": "test_group_collection", "label": "Test collection",
                "version": "1.0.0", "syllabus": [event]}
    data = io.BytesIO()
    with ZipFile(data, "w") as archive:
        archive.writestr("pack.json", json.dumps(manifest))
        archive.writestr("missions/arrival.miz", mission)
        archive.writestr("brief.pdf", b"%PDF-1.4")
    return data.getvalue()


@pytest.fixture
def public_catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(packs, "DATA_DIR", tmp_path / "packs")
    return TestClient(app)


def test_edit_seed_and_original_download_share_the_public_selection(public_catalog):
    seed = {"map": "sinai", "era": "coldwar", "aircraft": "F_4E_45MC",
            "mission_date": "1980-07-10", "home_airbase": "Cairo West",
            "slots": 2, "player_slot": "client", "player_arm": False}
    packs.install(pack_bytes(b"original mission", seed), "collection.sspack")
    collection = public_catalog.get("/api/options").json()["templates"]["pack_test_group_collection"]["pack"]
    event, = collection["events"]
    assert event["id"] == "arrival"
    assert collection["revision"] in event["mission_url"]
    assert collection["revision"] in event["brief_url"]
    assert public_catalog.get(event["mission_url"]).content == b"original mission"
    assert public_catalog.get(event["brief_url"]).status_code == 200
    assert public_catalog.get(collection["download_url"]).status_code == 200

    recipe_code = parse_qs(urlsplit(event["builder_url"]).query)["r"][0]
    recipe = decode_recipe(recipe_code)
    assert all(getattr(recipe, name) == value for name, value in seed.items())


def test_replacement_keeps_latest_links_and_rejects_retired_pins(public_catalog):
    packs.install(pack_bytes(b"original mission"), "collection.sspack")
    before = public_catalog.get("/api/options").json()["templates"]["pack_test_group_collection"]["pack"]
    assert "builder_url" not in before["events"][0]
    packs.install(pack_bytes(b"new mission"), "collection.sspack")
    assert public_catalog.get(before["events"][0]["mission_url"]).status_code == 409
    assert public_catalog.get(before["download_url"]).status_code == 409

    legacy = "/api/pack/test_group_collection/missions/arrival.miz"
    assert public_catalog.get(legacy).content == b"new mission"
    packs.delete("test_group_collection")
    assert public_catalog.get(before["events"][0]["mission_url"]).status_code == 404


def test_invalid_editor_seed_does_not_publish_over_existing_pack(public_catalog):
    packs.install(pack_bytes(b"existing mission"), "collection.sspack")
    with pytest.raises(PackError, match="invalid Builder recipe"):
        packs.install(pack_bytes(b"replacement", {"weather": "banana"}), "collection.sspack")
    assert public_catalog.get("/api/pack/test_group_collection/missions/arrival.miz").content == b"existing mission"


def test_campaign_maps_are_opt_in_and_revision_bound(public_catalog, monkeypatch):
    from missiongen import campaign_maps as maps, packfmt
    import hashlib

    root = packs.DATA_DIR / "pp_campaign"
    root.mkdir(parents=True)
    files = {f"{n}.miz": f"exercise {n}".encode() for n in range(18)}
    files["guide.pdf"] = b"guide"
    for key, data in files.items():
        (root / key).write_bytes(data)
    listed = packfmt.file_list(files)
    digest = packfmt.digest_of(listed)
    manifest = json.dumps(dict(id="pp_campaign", syllabus=[{}]*18,
                               files=listed, digest=digest)).encode()
    (root / "pack.json").write_bytes(manifest)
    pin = "?revision=" + hashlib.sha256(manifest).hexdigest()
    url = "/api/pack/pp_campaign/"
    client = public_catalog
    assert client.get(url+"0.miz"+pin).content == files["0.miz"]
    assert client.get(url+"0.miz"+pin+"&overlay=chart").status_code == 422
    monkeypatch.setattr(maps, "PROUD_PHANTOM", digest)
    monkeypatch.setattr(maps.bases, "_read", lambda base: b"verified")
    monkeypatch.setattr(maps, "_render", lambda blob, mode: blob + mode.encode())
    assert client.get(url+"0.miz?overlay=chart").status_code == 422
    assert client.get(url+"0.miz?revision=old&overlay=chart").status_code == 409
    assert client.get(url+"0.miz"+pin+"&overlay=training").status_code == 422
    assert client.get(url+"guide.pdf"+pin+"&overlay=nav").status_code == 422
    assert client.get(url+"0.miz"+pin+"&overlay=nav").content == b"exercise 0nav"
    result = client.get(url+"all.zip"+pin+"&overlay=both")
    with ZipFile(io.BytesIO(result.content)) as z:
        updated = json.loads(z.read("pp_campaign/pack.json"))
        contents = {key: z.read("pp_campaign/"+key) for key in files}
        packfmt.verify(updated, contents)
        assert contents["guide.pdf"] == b"guide"
        assert contents["0.miz"] == b"exercise 0both"
    assert client.get(url+"0.miz"+pin).content == files["0.miz"]
    (root / "0.miz").write_bytes(b"changed")
    assert client.get(url+"0.miz"+pin+"&overlay=nav").status_code == 422
