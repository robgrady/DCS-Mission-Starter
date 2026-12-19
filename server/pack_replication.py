"""Pull verified public packs from the designated publisher. Never copy user stores."""
import asyncio
from contextlib import asynccontextmanager
from functools import lru_cache
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
import urllib.request
import zipfile

from fastapi import APIRouter, HTTPException, Response
from missiongen import packfmt, packs
from missiongen.pack_revisions import commit_stage

router = APIRouter()
log = logging.getLogger("missionstarter")
_state = {"status": "waiting", "last_success": None}
_INTERVAL = 90


def role():
    owner = os.getenv("PACKS_OWNER_MACHINE")
    current = os.getenv("FLY_MACHINE_ID")
    replica = os.getenv("PACKS_REPLICA_MACHINE")
    if owner and replica and owner != replica:
        if current == owner:
            return "owner"
        if current == replica:
            return "replica"
    return "disabled"


def status():
    current = role()
    return {"role": current, **(_state if current == "replica" else {})}


@lru_cache(maxsize=4096)
def _hash(path, inode, size, modified, changed):
    # Immutable revisions. Re-read if a file was replaced or edited in place.
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(131072), b""):
            h.update(chunk)
    return h.hexdigest()


def fingerprint(base):
    hashes = {}
    for f in base.rglob("*"):
        if f.is_symlink():
            raise ValueError("Unexpected pack link")
        if f.is_file():
            st = f.stat()
            hashes[f.relative_to(base).as_posix()] = _hash(
                f, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    return {"revision": hashes["pack.json"],
            "digest": hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()}


def _token(pid):
    return hashlib.sha256(pid.encode()).hexdigest()


def inventory():
    root = packs.DATA_DIR
    records = {}
    for card in packs.list_packs():
        pid = card["id"]
        if packfmt.slug(pid) != pid:
            raise ValueError("Invalid pack ID")
        records[pid] = fingerprint(packs.resolve_pack(root, pid))
    # Only an explicit deletion can unpublish a replica. Never infer deletion
    # from a missing, empty or partially readable owner catalog.
    removed = [_token(p.stem) for p in (root / ".catalog").glob("*.json")
               if json.loads(p.read_text()) == {"revision": None}]
    return {"packs": records, "removed": sorted(removed)}


@router.get("/api/pack-catalog", include_in_schema=False)
def catalog(response: Response):
    if role() != "owner":
        raise HTTPException(404)
    response.headers["Cache-Control"] = "no-store"
    return inventory()


def _get(path, headers=None):
    base = os.environ["PUBLIC_BASE_URL"].rstrip("/")
    if not base.startswith("https://"):
        raise ValueError("Replication requires HTTPS")
    request = urllib.request.Request(base + path, headers=headers or {})
    return urllib.request.urlopen(request, timeout=45)


def _snapshot():
    with _get("/api/pack-catalog") as response:
        return json.loads(response.read(2**20))


def _download(pid, record, stage):
    # Use disk-backed staging so a large ZIP does not consume the web worker's RAM.
    with tempfile.TemporaryFile() as tmp:
        with _get(f"/api/pack/{pid}/all.zip?revision={record['revision']}") as src:
            while chunk := src.read(131072):
                if tmp.tell() + len(chunk) > packs.MAX_UPLOAD_BYTES * 2:
                    raise ValueError("Oversized pack")
                tmp.write(chunk)
        with zipfile.ZipFile(tmp) as archive:
            members = packfmt.safe_members(archive)
            if len(members) != len(archive.infolist()):
                raise ValueError("Unsafe pack members")
            if sum(m.file_size for m, _ in members) + 16*1024**2 > shutil.disk_usage(stage).free:
                raise OSError("Insufficient space for pack revision")
            for member, name in members:
                rel = name.removeprefix(pid + "/")
                if rel == name or not rel or Path(rel).is_absolute() or ".." in Path(rel).parts:
                    raise ValueError("Unexpected pack path")
                dest = stage / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as src, dest.open("xb") as target:
                    shutil.copyfileobj(src, target)
                    target.flush()
                    os.fsync(target.fileno())


def reconcile(snapshot=_snapshot, download=_download):
    source = snapshot()
    local = inventory()["packs"]
    root = packs.DATA_DIR
    root.mkdir(parents=True, exist_ok=True)
    for pid, record in source["packs"].items():
        if pid != packfmt.slug(pid) or not re.fullmatch("[a-f0-9]{64}", record["revision"]):
            raise ValueError("Invalid catalog entry")
        if local.get(pid) == record:
            continue
        with tempfile.TemporaryDirectory(dir=root, prefix=".replica-") as tmp:
            stage = Path(tmp)
            download(pid, record, stage)
            if fingerprint(stage) != record or json.loads((stage/"pack.json").read_bytes())["id"] != pid:
                raise ValueError("Pack revision did not match publisher")
            if snapshot()["packs"].get(pid) != record:
                raise ValueError("Pack changed during replication")
            with packs._lock:
                commit_stage(root, pid, stage)
        log.info("Replicated pack %s", pid)
    for pid in local.keys() - source["packs"].keys():
        if _token(pid) in source["removed"] and _token(pid) in snapshot()["removed"]:
            packs.delete(pid)
    if inventory()["packs"] != snapshot()["packs"]:
        raise ValueError("Catalog differs after replication")


async def _worker():
    while True:
        _state["status"] = "checking"
        try:
            await asyncio.to_thread(reconcile)
            _state.update(status="synced", last_success=int(time.time()))
        except Exception:
            _state["status"] = "retrying"
            log.exception("Pack replication failed, retaining last good revisions")
        await asyncio.sleep(30 if _state["status"] == "retrying" else _INTERVAL)


@asynccontextmanager
async def lifespan():
    task = asyncio.create_task(_worker()) if role() == "replica" else None
    try:
        yield
    finally:
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


def wake_replica():
    """A successful admin write wakes a stopped Fly replica for startup reconciliation."""
    try:
        with _get("/api/health", {"Fly-Force-Instance-Id": os.environ["PACKS_REPLICA_MACHINE"]}):
            pass
    except Exception:
        log.warning("Replica wake failed. It will reconcile on next start.", exc_info=True)
