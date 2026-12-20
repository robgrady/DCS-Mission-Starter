"""DCS Sortie Starter — API server.

Run:  uvicorn server.app:app --reload
Then open http://127.0.0.1:8000
"""
import logging
import shutil
import tempfile
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict
from starlette.background import BackgroundTask

from missiongen import __version__, campaign_maps
from missiongen.recipe import RecipeError
from missiongen.exercise_edits import ExerciseEditError, MAX_ARCHIVE_BYTES, WeatherChoice, edit_weather
from missiongen import tracks as _tracks_mod
from missiongen import courses as _courses_mod

log = logging.getLogger("missionstarter")


router = APIRouter()

def _published_tracks() -> dict:
    """Track summaries, each flagged with whether its pack is published here."""
    from .packref import installed_pack
    out = {}
    for tid, t in (_tracks_mod.summaries() or {}).items():
        t = dict(t)
        t["published"] = installed_pack(tid) is not None
        # ...and when it IS published the pack card renders it, so the track
        # card stands down rather than duplicating it.
        t["superseded_by_pack"] = t["published"]
        out[tid] = t
    return out


def _public_pack_url(pack: str, path: str, revision: str | None) -> str:
    link = f"/api/pack/{quote(pack, safe='')}/{quote(path)}"
    return f"{link}?revision={revision}" if revision else link


def _pack_events(man: dict) -> list[dict]:
    from missiongen.recipe import Recipe, RecipeError
    from missiongen.share import encode_recipe

    revision = man.get("revision")
    recipes = {entry.get("id"): entry["builder_recipe"]
               for entry in man.get("syllabus", []) if "builder_recipe" in entry}
    adjustable = {entry["id"] for entry in man.get("syllabus", [])
                  if entry.get("exercise_settings") == ["weather"]}
    events = []
    for event in man.get("events", []):
        row = dict(event)
        row["mission_url"] = _public_pack_url(man["id"], row["miz"], revision)
        if row.get("brief_pdf"):
            row["brief_url"] = _public_pack_url(man["id"], row["brief_pdf"], revision)
        if revision and row.get("id") in adjustable:
            pid = quote(man["id"], safe="")
            sortie = quote(row["id"], safe="")
            row["exercise_settings"] = ["weather"]
            row["exercise_settings_url"] = f"/api/pack/{pid}/sorties/{sortie}/exercise-settings?revision={revision}"
        if row.get("id") in recipes:
            try:
                recipe = Recipe.from_dict(recipes[row["id"]])
            except RecipeError:
                # Historical imports may predate optional edit-seed validation.
                log.warning("Skipped unavailable Builder seed in %s/%s", man["id"], row["id"])
            else:
                row["builder_url"] = f"/?r={encode_recipe(recipe)}"
        events.append(row)
    return events


def _pack_templates() -> dict:
    """Installed packs rendered as Library entries, same shape the frontend
    already understands for template cards."""
    from missiongen import packs as _packs
    out = {}
    for man in _packs.list_packs():
        pid = man["id"]
        track = _tracks_mod.get(pid) or {}
        revision = man.get("revision")
        docs = man.get("docs") or {}
        # A pack and a track sharing an id are the SAME syllabus — one authored
        # as a spec, the other as the artifact built from it. Rendering both
        # gives the pilot two cards for one thing, and the difference between
        # them is an implementation detail he should never have to learn.
        # The pack wins: it is the published artifact.
        out[f"pack_{pid}"] = {
            "label": man.get("label") or pid,
            "eras": man.get("eras") or ["modern"],
            "maps": man.get("maps"),
            "needs_carrier": False, "needs_acls": False,
            "recipe": {}, "kind": "full", "tasked": True, "quick": False,
            "default_map": (man.get("maps") or [None])[0],
            "historical_context": man.get("historical_context") or {},
            "historical_authored": (man.get("role") == "historic" or bool(man.get("operation"))
                                    or track.get("historical_library") is True),
            "pack": {"id": pid, "image": man.get("image"),
                     "guide_pdf": docs.get("guide"),
                     "readme_pdf": docs.get("readme"),
                     **{f"{key}_url": _public_pack_url(pid, docs[key], revision)
                        for key in ("guide", "readme") if docs.get(key)},
                     "events": _pack_events(man),
                     **({"map_overlays": True} if campaign_maps.supported(man) else {}),
                     "revision": revision,
                     "download_url": _public_pack_url(pid, "all.zip", revision),
                     "sequence": man.get("sequence") is True or (man.get("sequence") is None and bool(track)),
                     **{key: man[key] for key in ("operation", "unit", "base", "scenario_date", "verification")
                        if man.get(key)},
                     # WHAT A PILOT MUST OWN, surfaced BEFORE the download.
                     # This is the field the whole format-2 exercise was for:
                     # without it somebody downloads eleven Sinai missions and
                     # finds out afterwards that he does not have Sinai.
                     "requires": man.get("requires") or {},
                     "version": man.get("version"),
                     "source": man.get("source"),
                     "size_mb": man.get("size_mb")},
            "library": {"role": man.get("role", "training"),
                        "threat": man.get("threat", 3),
                        "requires": track.get("requires"),
                        "players": man.get("players", "SP"),
                        "new": True, "featured": bool(man.get("featured")),
                        "module": man.get("module"), "kind": "full",
                        "premise": man.get("premise", "")},
        }
    return out


TRACK_DOCS = Path(__file__).parent.parent / "docs"


@router.get("/api/track/{track}/guide.pdf")
def api_track_guide(track: str, era: str = None, aircraft: str = None,
                    tanker: str = None):
    """The printed syllabus. With no query it serves the committed default;
    with a selection it is GENERATED for that combination, because a guide
    showing an F-16C sight picture to somebody flying the syllabus in a
    Phantom is the say/do gap this product exists to avoid."""
    from missiongen import tracks as _tracks
    t = _tracks.get(track)
    if not t or not t.get("guide"):
        raise HTTPException(status_code=404, detail="Not Found")
    if not (t.get("lane")):
        # A track with no refuelling lane has no era/aircraft/tanker wizard
        # behind it, so there is nothing to resolve and nothing to cache. It
        # gets its own builder. Routing it through the AAR path would have
        # 404'd on a committed default that does not exist and 400'd on a
        # tanker it never had — a track advertising a guide it cannot produce
        # is the say/do gap with a filename on it.
        from missiongen import wk_guide as _wkg
        tmpdir = tempfile.mkdtemp()
        pdf = _wkg.build(track, t, __version__, out_dir=tmpdir,
                         map_key=(t.get("default_map") or ""))
        return FileResponse(str(pdf), media_type="application/pdf",
                            filename=f"{t['guide']}.pdf",
                            background=BackgroundTask(shutil.rmtree, tmpdir,
                                                      ignore_errors=True))
    if not (era or aircraft or tanker):
        # Resolve inside docs/ and refuse anything that escapes it — the track
        # id comes off the URL and a data typo must not become a traversal.
        f = (TRACK_DOCS / f"{t['guide']}.pdf").resolve()
        if TRACK_DOCS.resolve() not in f.parents or not f.is_file():
            raise HTTPException(status_code=404, detail="Not Found")
        return FileResponse(str(f), filename=f"{t['guide']}.pdf",
                            media_type="application/pdf")
    try:
        era, aircraft, tanker = _tracks.resolve_choice(track, era, aircraft,
                                                       tanker)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    tmpdir = tempfile.mkdtemp()
    from missiongen import aar_guide as _guide
    pdf = _guide.build(track, t, __version__, out_dir=tmpdir,
                       aircraft=aircraft, tanker=tanker, era=era)
    return FileResponse(str(pdf), media_type="application/pdf",
                        filename=f"{t['guide']}-{aircraft.lower()}.pdf",
                        background=BackgroundTask(shutil.rmtree, tmpdir,
                                                  ignore_errors=True))


@router.get("/api/courses")
def api_courses():
    return _courses_mod.summaries()


@router.get("/api/course/{course}")
def api_course(course: str):
    try:
        c = _courses_mod.resolve(course)
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))
    if not c:
        raise HTTPException(status_code=404, detail="Not Found")
    return c


@router.get("/api/course/{course}/reading/{doc}")
def api_course_reading(course: str, doc: str):
    """A chapter, rendered for the site's own page furniture. The markdown
    ships alongside for anyone who wants to paste it into a squadron wiki."""
    c = _courses_mod.get(course)
    if not c:
        raise HTTPException(status_code=404, detail="Not Found")
    docs = {u.get("doc") for s in c.get("schools") or [] for p in s.get("phases") or []
            for u in p.get("units") or [] if u.get("kind") == "reading"}
    md = _courses_mod.reading_text(doc) if doc in docs else None
    if md is None:
        raise HTTPException(status_code=404, detail="Not Found")
    from server.admin import _md_to_html
    title = next((ln[2:].strip() for ln in md.splitlines() if ln.startswith("# ")), doc)
    return {"course": course, "doc": doc, "title": title,
            "html": _md_to_html(md), "md": md}


@router.get("/api/course/{course}/kit.zip")
def api_course_kit(course: str):
    """The squadron kit: program PDF, gradesheet CSV, readings. No
    missions — see course_kit.py for why."""
    if not _courses_mod.get(course):
        raise HTTPException(status_code=404, detail="Not Found")
    from missiongen import course_kit as _kit
    tmpdir = tempfile.mkdtemp()
    z = _kit.build_kit(course, __version__, Path(tmpdir))
    return FileResponse(str(z), media_type="application/zip",
                        filename=f"{course}_kit.zip",
                        background=BackgroundTask(shutil.rmtree, tmpdir,
                                                  ignore_errors=True))


def _track_pack_or_none(track: str):
    """The published pack for this track, or None.

    THE IN-REQUEST BUILD IS GONE. It used to live here: eleven missions, eleven
    brief PDFs and a printed guide, assembled while the browser waited. Half a
    minute of saturated CPU on a developer machine and minutes on a shared
    vCPU; on Fly it came back 502 with the machine restarting under the
    download, which is how Rob found it.

    Caching it in the image made the symptom go away for four of the sixty
    possible combinations and left the other fifty-six armed. Deleting the
    build is the only version of this fix that is actually finished.

    A syllabus is now either PUBLISHED — produced by scripts/build_pack.py,
    uploaded through /admin — or it is flown one ride at a time, which is a
    single mission per request and has never been a problem. Nothing in
    between, and nothing that can take the machine down.
    """
    from .packref import pack_zip
    return pack_zip(track)


@router.get("/api/track/{track}/all.zip")
def api_track_zip(track: str, era: str = None, aircraft: str = None,
                  tanker: str = None):
    """The whole syllabus, IF it has been published as a pack.

    The query parameters are accepted and ignored, so that every share link and
    bookmark from before the pack model still resolves. What they used to do —
    pick a combination and build it — is exactly the thing that had to stop.
    """
    from missiongen import tracks as _tracks
    t = _tracks.get(track)
    if not t:
        raise HTTPException(status_code=404, detail="Not Found")
    path = _track_pack_or_none(track)
    if path is None:
        # 409, not 404: the syllabus EXISTS, it simply has not been published
        # here. The message is written for the person who clicked, because a
        # bare status code sends them looking for a bug that is not there.
        raise HTTPException(
            status_code=409,
            detail=("This syllabus has not been published as a pack on this "
                    "server yet. Every ride can still be generated on its own "
                    "from the Library card."))
    from missiongen import analytics
    analytics.record("track", "library", type("R", (), {
        "template": f"{track}_ALL", "map": None,
        "era": (t.get("eras") or [None])[0],
        "aircraft": t.get("aircraft"), "slots": 1, "threat_tier": None})())
    return FileResponse(str(path), media_type="application/zip",
                        filename=f"{track}_complete.zip")


class ExerciseSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    weather: WeatherChoice


@router.post("/api/pack/{pack}/sorties/{sortie}/exercise-settings")
def api_exercise_settings(pack: str, sortie: str, settings: ExerciseSettings,
                          revision: str = Query(pattern=r"^[a-f0-9]{64}$")):
    from missiongen import packs

    try:
        path = packs.get_exercise_file(pack, sortie, revision=revision)
    except packs.PackRevisionMismatch as error:
        raise HTTPException(status_code=409, detail="This mission revision is no longer available. Open the Library to see the latest published version.") from error
    if path is None:
        raise HTTPException(status_code=404, detail="Exercise settings are unavailable for this sortie.")
    if path.stat().st_size > MAX_ARCHIVE_BYTES:
        raise HTTPException(status_code=422, detail="This mission exceeds the size limit for editing.")
    try:
        data = edit_weather(path.read_bytes(), settings.weather)
    except ExerciseEditError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    filename = f"{packs._slug(pack)}-{packs._slug(sortie)}-{settings.weather}.miz"
    return Response(data, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/api/pack/{pack}/{fname:path}")
def api_pack_file(pack: str, fname: str, inline: bool = False, revision: str | None = None,
                  overlay: campaign_maps.Overlay | None = None):
    """Serve a file from an installed pack. all.zip bundles the whole pack."""
    from missiongen import packs as _packs
    try:
        if overlay:
            if pack != "pp_campaign" or not revision:
                raise HTTPException(422, "Open the current Proud Phantom campaign in the Library.")
            manifest = _packs.get_file(pack, "pack.json", revision=revision)
            if not manifest:
                raise HTTPException(404, "Campaign unavailable.")
            try:
                data = campaign_maps.download(manifest, fname, overlay)
            except RecipeError as error:
                raise HTTPException(422, str(error)) from error
            stem = "pp_campaign_complete" if fname == "all.zip" else Path(fname).stem
            filename = f"{stem}_s3ntry_{overlay}{Path(fname).suffix}"
            if fname == "all.zip":
                return FileResponse(data, filename=filename, media_type="application/zip")
            return Response(data, media_type="application/zip",
                            headers={"Content-Disposition": f'attachment; filename="{filename}"'})
        if fname == "all.zip":
            return _pack_all_zip(pack, revision=revision)
        f = _packs.get_file(pack, fname, revision=revision)
    except _packs.PackRevisionMismatch as error:
        raise HTTPException(status_code=409, detail="This mission revision is no longer available. Open the Library to see the latest published version.") from error
    if f is None:
        raise HTTPException(status_code=404, detail="Not Found")
    suffix = f.suffix.lower()
    if suffix == ".miz":
        from missiongen import analytics
        analytics.record("pack", "library", type("R", (), {
            "template": f"{pack}/{f.stem}", "map": None, "era": None,
            "aircraft": None, "slots": 1, "threat_tier": None})())
    media = {".miz": "application/zip", ".zip": "application/zip", ".pdf": "application/pdf",
             ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
             ".md": "text/markdown", ".json": "application/json"}.get(
                 suffix, "application/octet-stream")
    if inline and suffix == ".pdf":
        with f.open("rb") as brief:
            if brief.read(5) != b"%PDF-":
                raise HTTPException(status_code=415, detail="This file cannot be previewed as a PDF.")
        return FileResponse(str(f), filename=f.name, media_type=media,
                            content_disposition_type="inline",
                            headers={"X-Content-Type-Options": "nosniff"})
    return FileResponse(str(f), filename=f.name, media_type=media)


def _pack_all_zip(pack: str, *, revision: str | None = None):
    """The whole pack as one download. ONE implementation, in `packs`.

    It used to be zipped here and zipped again in `packref` for the track
    route, which is the twin-function shape this codebase has paid for twice.
    """
    from missiongen import packs as _packs
    p = _packs.all_zip(pack, revision=revision)
    if p is None:
        raise HTTPException(status_code=404, detail="Not Found")
    return FileResponse(str(p), media_type="application/zip",
                        filename=f"{_packs._slug(pack)}_complete.zip")

