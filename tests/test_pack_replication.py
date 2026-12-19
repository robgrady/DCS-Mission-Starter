import io
import zipfile

import pytest

from missiongen import packs
from server import pack_replication as replica
from server.catalog_owner import replay_target


@pytest.fixture
def pair(tmp_path, monkeypatch):
    primary, secondary = tmp_path / 'primary', tmp_path / 'mirror'
    monkeypatch.setattr(packs, "DATA_DIR", primary)
    packs.install(b'original', 'demo.miz')
    return primary, secondary


def capture(primary, secondary, monkeypatch):
    monkeypatch.setattr(packs, "DATA_DIR", primary)
    info = replica.inventory()
    payload = {pid: packs.all_zip(pid).read_bytes() for pid in info["packs"]}
    monkeypatch.setattr(packs, "DATA_DIR", secondary)
    monkeypatch.setattr(replica, "_get", lambda url: io.BytesIO(payload[url.split('/')[3]]))
    return info


def test_create_edit_replace_delete_and_noop(pair, monkeypatch):
    primary, secondary = pair
    private = secondary.parent / "users.db"
    private.write_bytes(b"unrelated")
    for action in ("new", "edit", "replace", "delete"):
        monkeypatch.setattr(packs, "DATA_DIR", primary)
        if action == "edit":
            packs.update_manifest("demo", {"label": "Changed"})
        if action == "replace":
            packs.install(b"updated", "demo.miz")
        if action == "delete":
            packs.delete("demo")
        info = capture(*pair, monkeypatch)
        replica.reconcile(lambda: info)
        assert replica.inventory() == info
        if action == "new":
            original = packs.get_file("demo", "demo.miz")
        if action == "replace":
            assert packs.get_file("demo", "demo.miz").read_bytes() == b"updated"
        replica.reconcile(lambda: info, lambda *_: pytest.fail("duplicate download"))
    assert packs.list_packs() == []
    assert original.read_bytes() == b"original"
    assert private.read_bytes() == b"unrelated"


def test_partial_inventory_corruption_and_concurrent_edit_keep_good_copy(pair, monkeypatch):
    info = capture(*pair, monkeypatch)
    replica.reconcile(lambda: info)
    old = packs.get_file("demo", "demo.miz")
    with pytest.raises(ValueError):
        replica.reconcile(lambda: {"packs": {}, "removed": []})
    monkeypatch.setattr(packs, "DATA_DIR", pair[0])
    packs.install(b"updated", "demo.miz")
    newer = capture(*pair, monkeypatch)
    snapshots = iter([newer, info])
    with pytest.raises(ValueError, match="changed"):
        replica.reconcile(lambda: next(snapshots))
    with pytest.raises(ValueError, match="match publisher"):
        replica.reconcile(lambda: newer, lambda pid, record, stage:
                          (stage / "pack.json").write_bytes(b"{}"))
    assert packs.get_file("demo", "demo.miz") == old
    assert not list(pair[1].glob(".replica-*"))
    replica.reconcile(lambda: newer)
    packs.get_file("demo", "demo.miz").write_bytes(b"damaged")
    replica.reconcile(lambda: newer)
    assert packs.get_file("demo", "demo.miz").read_bytes() == b"updated"


@pytest.mark.parametrize("path", ["../escape", "demo/../escape", "demo//escape", "other/file"])
def test_bad_member_never_published(pair, monkeypatch, path):
    info = capture(*pair, monkeypatch)
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as z:
        z.writestr(path, "unsafe")
    monkeypatch.setattr(replica, "_get", lambda url: io.BytesIO(data.getvalue()))
    with pytest.raises(ValueError):
        replica.reconcile(lambda: info)
    assert not (pair[1]/"escape").exists()
    assert not packs.list_packs()


def test_only_explicit_mirror_pulls_and_owner_serves(pair, monkeypatch):
    from fastapi.testclient import TestClient
    from server.app import app
    monkeypatch.setenv("PACKS_OWNER_MACHINE", "one")
    monkeypatch.setenv("PACKS_REPLICA_MACHINE", "two")
    monkeypatch.setenv("FLY_MACHINE_ID", "one")
    with TestClient(app) as client:
        assert client.get("/api/pack-catalog").json() == replica.inventory()
        assert replica.role() == "owner"
    monkeypatch.setenv("FLY_MACHINE_ID", "two")
    assert replica.role() == "replica"
    assert replay_target("/api/pack-catalog", "one", "two") == "one"
    monkeypatch.delenv("PACKS_REPLICA_MACHINE")
    assert replica.role() == "disabled"


def test_admin_wakes_replica_after_publication_only(pair, monkeypatch):
    from fastapi.testclient import TestClient
    from server.app import app
    monkeypatch.setenv('ADMIN_PASSWORD', 'test-password')
    monkeypatch.setenv('PACKS_OWNER_MACHINE', 'one')
    monkeypatch.setenv('PACKS_REPLICA_MACHINE', 'two')
    monkeypatch.setenv('FLY_MACHINE_ID', 'one')
    wakes = []
    monkeypatch.setattr(replica, 'wake_replica', lambda: wakes.append(True))
    with TestClient(app) as client:
        client.post('/admin/packs/demo/delete')
        assert not wakes
        client.post('/admin/login', data={'password': 'test-password'})
        client.post('/admin/packs', files={'file': ('bad.zip', b'invalid')})
        assert not wakes
        client.post('/admin/packs', files={'file': ('good.miz', b'flight')})
        client.post('/admin/packs/demo/delete')
        assert len(wakes) == 2


def test_startup_pulls_and_stops_cleanly(pair, monkeypatch):
    from fastapi.testclient import TestClient
    from server.app import app
    from threading import Event
    done = Event()
    monkeypatch.setenv('PACKS_OWNER_MACHINE', 'one')
    monkeypatch.setenv('PACKS_REPLICA_MACHINE', 'two')
    monkeypatch.setenv('FLY_MACHINE_ID', 'two')
    monkeypatch.setattr(replica, 'reconcile', done.set)
    monkeypatch.setattr(replica, '_state', {})
    with TestClient(app):
        assert done.wait(5)
