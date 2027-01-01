"""Read-only workspace layers from the actual DCS mission table.

The Builder reads the just-generated archive. Uploads supply the already parsed
table from the isolated layer worker. Never load mission scripts or infer a
route from a recipe. Coordinates are DCS metres (north x, east y).
"""
from datetime import date
from functools import lru_cache
from math import hypot, isfinite

from dcs.vehicles import AirDefence

from .historical_coverage import temporal_status
from .kits import SAM_KITS
from .miz_edit import Document, InvalidMission, archive
from .packfmt import _THEATRE_MAP
from .resolver import load_json, resolve, resolve_terrain

_MAPS = {**_THEATRE_MAP, "Iraq": "iraq", "Sinai": "sinai"}
_AIR_DEFENCE = {cls.id for cls in vars(AirDefence).values() if hasattr(cls, "id")}


def _rows(table):
    # Mission Editor tables aren't necessarily serialized in route order.
    return (table[i] for i in sorted(k for k in table if type(k) is int))


def _label(value, fallback=""):
    # A preview should never include entire multi-page briefing text fields.
    if not isinstance(value, str) or not value.strip():
        return fallback
    # Native multiline drawing labels use a backslash followed by a newline.
    return " ".join(value[:320].replace("\\\n", " ").split())[:160]


def _number(value):
    if value is None:
        return None
    if type(value) not in (int, float) or abs(value) > 1e9:
        raise InvalidMission("Invalid map coordinates or waypoint data.")
    return value


def _location(unit):
    return {"x": _number(unit["x"]), "y": _number(unit["y"])}


def _clock(start, eta):
    # Leave next-day times monotonic for sorting. Format modulo 24h on screen.
    return start + eta if start is not None and eta is not None else None


def _estimate_arrival(previous, destination, speed):
    """Planar metres / nominal incoming m/s. No taxi, climb, turns, holds or wind.

    Keep fractional seconds between legs. An unusable leg breaks the chain
    until a later saved ETA supplies a fresh anchor.
    """
    if speed is None or speed <= 0:
        return None
    anchor = previous["eta"]
    if anchor is None:
        anchor = previous["estimated_eta"]
    if anchor is None:
        return None
    distance = hypot(destination["x"] - previous["x"], destination["y"] - previous["y"])
    arrival = anchor + distance / speed
    return arrival if isfinite(arrival) else None


def _flight(group, units, side, start):
    lead = units[0]
    late = bool(group.get("lateActivation") or group.get("uncontrolled"))
    delay = None if late else _number(group.get("start_time", 0))
    points = []
    for i, p in enumerate(_rows(group.get("route", {}).get("points", {})), 1):
        if p.get("x") is None or p.get("y") is None:
            continue
        action = _label(p.get("action"), _label(p.get("type")))
        default = "Recovery" if p.get("type") == "Land" else "Start" if i == 1 else f"WP {i-1}"
        eta = _number(p.get("ETA"))
        # DCS serializes zero even when a point has no scheduled arrival.
        # An activation trigger cannot be translated into a mission clock.
        if late:
            eta = None
        elif not eta:
            eta = delay if i == 1 else None
        position, speed = _location(p), _number(p.get("speed"))
        estimate = None
        if not late and eta is None and points and points[-1]["index"] == i - 1:
            estimate = _estimate_arrival(points[-1], position, speed)
        points.append(dict(position, index=i, name=_label(p.get("name"), default),
                           altitude=_number(p.get("alt")), speed=speed,
                           estimated_eta=estimate, estimated_clock=_clock(start, estimate),
                           altitude_type=_label(p.get("alt_type")), action=action,
                           eta=eta, clock=_clock(start, eta), locked=bool(p.get("ETA_locked"))))
    aircraft = _label(lead.get("type"), "Aircraft")
    row = dict(id=_number(group["groupId"]), name=_label(group.get("name"), aircraft),
               side=side, role=_label(group.get("task"), "Other"),
               player=any(u.get("skill") in ("Player", "Client") for u in units))
    flight = dict(row, **_location(lead), type=aircraft, count=len(units),
                  frequency=_number(group.get("frequency")), points=points)
    timing = dict(row, start=_clock(start, delay),
                  end=points[-1]["clock"] if len(points) > 1 else None)
    return flight, timing


@lru_cache(maxsize=1)
def _batteries():
    # Same planning radii as the Builder's F10 overlay. Match actual equipment,
    # never trust a user-supplied group name or confuse detection with range.
    return {tuple(sorted(resolve(ref).id for ref, *_ in kit["units"])): kit
            for kit in SAM_KITS.values()}


def _threat(group, units, side):
    systems = [u for u in units if u["type"] in _AIR_DEFENCE]
    if not systems:
        return None
    kit = _batteries().get(tuple(sorted(u["type"] for u in units)))
    centre = systems[0]
    if kit:
        anchor = resolve(kit["units"][0][0]).id
        centre = next(u for u in units if u["type"] == anchor)
    return dict(_location(centre), id=_number(group["groupId"]), side=side,
                name=_label(group.get("name"), centre["type"]),
                type=kit["label"] if kit else _label(centre["type"]),
                radius=kit["wez_m"] if kit else None)


def _drawings(m):
    for layer in m.get("drawings", {}).get("layers", {}).values():
        for o in _rows(layer.get("objects", {})):
            if not o.get("visible", True):
                continue
            primitive = o.get("primitiveType")
            x, y = _number(o.get("mapX")), _number(o.get("mapY"))
            if x is None or y is None:
                continue
            points, radius = [], None
            if primitive == "TextBox":
                kind = "text"
            elif primitive == "Polygon" and o.get("polygonMode") == "circle":
                kind, radius = "circle", _number(o.get("radius"))
            elif primitive in ("Line", "Polygon") and o.get("points"):
                kind = "line" if primitive == "Line" else "polygon"
                # F10 stores each vertex as an offset from the drawing origin.
                points = [dict(x=x + _number(p["x"]), y=y + _number(p["y"]))
                          for p in _rows(o["points"])]
            else:
                continue
            yield dict(name=_label(o.get("text"), _label(o.get("name"))), kind=kind,
                       x=x, y=y, radius=radius, points=points, layer=_label(layer.get("name")))


def _mission_date(m):
    try:
        parts = [m["date"][key] for key in ("Year", "Month", "Day")]
        if all(type(p) is int for p in parts):
            return date(*parts)
    except (ValueError, TypeError, KeyError, OverflowError):
        pass
    return None


def _geometry(entry, terrain, overlays):
    """Use the same fix projection, square-ended lanes and geodesics as F10."""
    from . import airspace, chartstyle, corridors, historical_symbols

    if entry["dataset"] == "network":
        key = entry["map"]
        fixes = corridors.corridor(entry["data_key"], key)["points"]
        # A single fix establishes no path or width.
        return "line", [corridors._pt(f, terrain, key) for f in fixes], None
    overlay = overlays[entry["data_key"]]
    feature = overlay["features"][entry["feature_index"]]
    kind = feature["kind"]

    def project(ll):
        return airspace._ll(*ll, terrain)

    if kind == "corridor":
        corners = chartstyle.corridor_polygon(
            project(feature["from"]), project(feature["to"]),
            feature["width_sm"] * airspace.SM / 2, airspace._zone_radius_m(overlay))
        return "polygon", corners, None
    if kind == "zone":
        return "circle", [project(feature["center"])], feature["radius_sm"] * airspace.SM
    if kind == "geodesic_circle":
        points = historical_symbols.circle_points(project(feature["center"]), feature["radius_nm"] * 1852)
        return "polygon", points, None
    if kind == "box":
        return "polygon", [project(p) for p in feature["corners"]], None
    if kind in ("line", "route_reference"):
        return "line", [project(p) for p in feature["points"]], None
    return "line", [], None


def _history(key, terrain, day, era):
    """Optional chart references, independent of what was saved in drawings.

    Never promote training axes, unknown sources or a future document to a
    period reference. Attestation dates do not establish operational validity.
    """
    if not day or not era:
        return
    overlays = load_json("historical_airspace").get(key, {})
    for e in load_json("historical_coverage")["elements"].values():
        if (e["map"] != key or era not in e["eras"] or e["dataset"] not in ("overlay", "network")
                or e["evidence"] not in ("documented_structure", "reported_track")):
            continue
        source = next(iter(e.get("sources", [])), None) or e.get("source_text")
        ref = e["reference_date"]
        validity = temporal_status(e, day)
        if (not source or validity == "outside_recorded_validity"
                or (ref and ref > day.isoformat()) or (not ref and e["dataset"] == "overlay")):
            continue
        kind, points, radius = _geometry(e, terrain, overlays)
        if kind == "line" and len(points) < 2:
            continue
        confidence = "Reconstructed"
        if e["evidence"] == "reported_track":
            confidence = "Reported"
        elif e["geometry_accuracy"] in ("sourced_center_and_radius", "sourced_1995_polygon"):
            confidence = "Documented"
        yield dict(id=e["id"], name=e["name"], kind=kind, layer="Historical reference",
                   x=sum(p.x for p in points)/len(points), y=sum(p.y for p in points)/len(points),
                   points=[] if kind == "circle" else [dict(x=p.x, y=p.y) for p in points],
                   radius=radius, date=ref, era=era, validity=validity, source=source,
                   confidence=confidence, geometry_accuracy=e["geometry_accuracy"])


def mission_workspace(m, warnings=(), era=None):
    """Project a parsed, unmodified mission onto a common planner timeline."""
    from .chart_context import projection, runway_references

    key = _MAPS.get(m.get("theatre"))
    if not key:
        raise InvalidMission("No workspace data for this terrain.")
    cfg = load_json("maps")[key]
    terrain = resolve_terrain(cfg["terrain_class"])()
    fields = [dict(id=a.id, name=a.name, x=a.position.x, y=a.position.y,
                   references=runway_references(key, a.id))
              for a in terrain.airports.values()]
    day = _mission_date(m)
    stamp = day.isoformat() if day else None
    if day and not era:
        # Native uploads do not store the Builder era. Prefer the general era
        # when its window overlaps the optional GWOT preset.
        era = next((k for k, v in load_json("eras").items() if k in cfg["presets"]
                    and v["window"][0] <= day.year <= v["window"][1]), None)
    start = _number(m.get("start_time"))
    flights, timeline, ships, threats = [], [], [], []
    own = None
    for side in ("blue", "red", "neutrals"):
        for country in m.get("coalition", {}).get(side, {}).get("country", {}).values():
            for category in ("plane", "helicopter", "ship", "vehicle"):
                for group in _rows(country.get(category, {}).get("group", {})):
                    units = list(_rows(group.get("units", {})))
                    if not units or group.get("dead"):
                        continue
                    if category in ("plane", "helicopter"):
                        flight, timing = _flight(group, units, side, start)
                        flights.append(flight)
                        timeline.append(timing)
                        if flight["player"] and (not own or any(u.get("skill") == "Player" for u in units)):
                            own = side
                    elif category == "ship":
                        for unit in units:
                            ships.append(dict(_location(unit), id=_number(unit["unitId"]), side=side,
                                              name=_label(unit.get("name"), _label(group.get("name"))),
                                              type=_label(unit["type"])))
                    elif threat := _threat(group, units, side):
                        threats.append(threat)
    enemy = "blue" if own == "red" else "red"
    threats = [t for t in threats if t["side"] == enemy]
    flights.sort(key=lambda f: not f["player"])
    timeline.sort(key=lambda t: (t["start"] is None, t["start"], not t["player"]))
    objectives = []
    for zone in _rows(m.get("triggers", {}).get("zones", {})):
        name = _label(zone.get("name"))
        if name.upper().startswith(("TGT", "TARGET", "RANGE", "OBJECTIVE", "OBJ ")):
            objectives.append(dict(_location(zone), name=name, radius=_number(zone.get("radius"))))
    notes = list(warnings)
    history = list(_history(key, terrain, day, era))
    if not day:
        notes.append("Missing or invalid mission date. Historical references are hidden.")
    elif history:
        notes.append("Historical references are separate from saved drawings. Source dates alone cannot confirm operational validity.")
    if any(t["radius"] for t in threats):
        notes.append("Air defense rings show estimated range for recognized batteries only.")
    if any(p["estimated_eta"] is not None for f in flights for p in f["points"]):
        notes.append("Estimated arrivals use straight legs at the incoming waypoint speed. "
                     "They exclude taxi, climb, turns, holds and wind.")
    if any(p["clock"] is None and p["estimated_clock"] is None for f in flights for p in f["points"]):
        notes.append("Some waypoints have no scheduled arrival in the mission file.")
    return dict(map=key, theatre=m["theatre"], date=stamp, start_time=start, history=history,
                projection=projection(terrain), airfields=fields, flights=flights,
                ships=ships, threats=threats, objectives=objectives,
                drawings=list(_drawings(m)), timeline=timeline, warnings=notes)


def archive_workspace(raw, warnings=(), era=None):
    """Builder path. Uploaded missions use the isolated layer worker instead."""
    with archive(raw) as z:
        doc = Document(z.read("mission").decode())
        return mission_workspace(doc.mission, warnings, era)
