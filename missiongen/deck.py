"""Carrier deck configuration (BB-9 extension): real-world deck layouts with
aircraft and equipment statics LINKED to the ship so they ride the deck.

DCS mechanism: static group with linkOffset=true and the unit carrying
linkUnit=<ship unit id> + offsets{x, y, angle}. pydcs doesn't serialize
linkUnit/offsets, so DeckStatic extends Static.dict() with them.
"""
import math
from dataclasses import dataclass, replace
from dcs import mapping
from dcs.unit import Static
from dcs.point import StaticPoint

from .resolver import load_json, resolve


class LinkedStaticPoint(StaticPoint):
    """Static group route point carrying linkUnit — this is where the ME puts it
    (mist.lua: group_data.route.points[1].linkUnit) and what DCS reads for deck
    statics. Without it, linked statics silently fail to ride the ship."""
    def __init__(self, position, link_unit_id):
        super().__init__(position)
        self.link_unit_id = link_unit_id

    def dict(self):
        d = super().dict()
        d["linkUnit"] = self.link_unit_id
        return d


class DeckStatic(Static):
    """A static linked to a ship unit (rides the deck)."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.link_unit_id = None
        self.link_dx = 0.0     # forward (+) meters
        self.link_dy = 0.0     # starboard (+) meters
        self.link_angle = 0.0  # radians relative to ship heading

    def dict(self):
        d = super().dict()
        if self.link_unit_id is not None:
            d["linkUnit"] = self.link_unit_id
            d["offsets"] = {"x": self.link_dx, "y": self.link_dy,
                            "angle": round(self.link_angle, 13)}
        return d


def _load_hull(hull_key: str) -> dict:
    data = load_json("carrier_decks")
    hull = dict(data["hulls"][hull_key])
    parent_key = hull.get("inherit_spots")
    if parent_key:
        parent = data["hulls"][parent_key]
        hull.setdefault("spots", parent["spots"])
        hull.setdefault("equipment", parent["equipment"])
        hull.setdefault("deck_aircraft", parent["deck_aircraft"])
    return hull


def available_eras(hull):
    """Cold War allows cross-era training without changing the dated roster."""
    return list(dict.fromkeys([*hull["eras"], "coldwar"]))


def hulls_for_options() -> dict:
    """Hull metadata for /api/options (wizard hull picker)."""
    data = load_json("carrier_decks")
    wings = load_json("carrier_wings")
    out = {}
    for key in data["hulls"]:
        h = _load_hull(key)
        out[key] = {"label": h["label"], "eras": available_eras(h),
                    "historical_eras": h["eras"], "module": h["module"],
                    "training_aircraft": h.get("training_aircraft", {}),
                    "wings": wings.get(key, {}),
                    "deck_aircraft": h["deck_aircraft"]}
    out["_layouts"] = {k: v["label"] for k, v in data["layouts"].items()}
    return out


def _place_linked(m, country, name, unit_type, ship_unit, brc_deg, dx, dy, hdg_rel_deg):
    """Create one deck-linked static at ship-relative (dx fwd, dy stbd)."""
    brc = math.radians(brc_deg)
    # world position: rotate ship-relative offsets by BRC (x north, y east in DCS)
    wx = ship_unit.position.x + dx * math.cos(brc) - dy * math.sin(brc)
    wy = ship_unit.position.y + dx * math.sin(brc) + dy * math.cos(brc)

    from dcs import unitgroup
    sg = unitgroup.StaticGroup(m.next_group_id(), name)
    s = DeckStatic(m.next_unit_id(), name + " unit", unit_type, m.terrain)
    s.position = mapping.Point(wx, wy, m.terrain)
    s.heading = (brc_deg + hdg_rel_deg) % 360
    s.link_unit_id = ship_unit.id
    s.link_dx = dx
    s.link_dy = dy
    s.link_angle = math.radians(hdg_rel_deg)
    sg.add_unit(s)
    # linkUnit must ALSO be on the route point — that's the field DCS actually
    # reads for deck statics (verified against mist.lua's mission parser)
    sg.add_point(LinkedStaticPoint(s.position, ship_unit.id))
    sg.link_offset = True
    country.add_static_group(sg)
    return sg


def _place_linked_raw(m, country, name, type_str, ship_unit, brc_deg,
                      dx, dy, hdg_rel_deg, category=None, livery=None):
    """Deck-linked static from a raw DCS type string (SC gear, personnel, liveried jets)."""
    import math as _math
    brc = _math.radians(brc_deg)
    wx = ship_unit.position.x + dx * _math.cos(brc) - dy * _math.sin(brc)
    wy = ship_unit.position.y + dx * _math.sin(brc) + dy * _math.cos(brc)
    from dcs import unitgroup
    from dcs.point import StaticPoint
    sg = unitgroup.StaticGroup(m.next_group_id(), name)
    s = DeckStatic(m.next_unit_id(), name + " unit", type_str, m.terrain)
    if category:
        s.category = category
    if livery:
        s.livery_id = livery
    s.position = mapping.Point(wx, wy, m.terrain)
    s.heading = (brc_deg + hdg_rel_deg) % 360
    s.link_unit_id = ship_unit.id
    s.link_dx = dx
    s.link_dy = dy
    s.link_angle = _math.radians(hdg_rel_deg)
    sg.add_unit(s)
    sg.add_point(LinkedStaticPoint(s.position, ship_unit.id))
    sg.link_offset = True
    country.add_static_group(sg)
    return sg


# minimum clear distance between parked aircraft centers, by size class (meters)
# Keep Intruders in Tomcat-spaced positions. The deck roster puts the
# optional A6E first so it also gets a spot on single-row layouts.
LARGE_TYPES = ("F-14", "E-2", "S-3", "A6E")
MIN_SEP = {"small-small": 9.0, "mixed": 11.0, "large-large": 13.0}


def _is_large(type_id: str) -> bool:
    return any(type_id.startswith(t) for t in LARGE_TYPES)


def _sep_ok(placed_pts, x, y, type_id):
    """Hard no-overlap rule: reject any spot too close to an already-placed aircraft."""
    for (px, py, ptype) in placed_pts:
        both_large = _is_large(type_id) and _is_large(ptype)
        either_large = _is_large(type_id) or _is_large(ptype)
        min_d = MIN_SEP["large-large"] if both_large else (
            MIN_SEP["mixed"] if either_large else MIN_SEP["small-small"])
        if ((x - px) ** 2 + (y - py) ** 2) ** 0.5 < min_d:
            return False
    return True


@dataclass(frozen=True)
class Spot:
    kind: object  # PyDCS class for zone decks, native type ID for measured decks
    x: float
    y: float
    heading: float
    equipment: bool = False
    category: str | None = None
    livery: str | None = None

    @property
    def type_id(self):
        return self.kind if isinstance(self.kind, str) else self.kind.id


def _formation(hull_key, layout_key, aircraft_keys, want_equipment, warnings):
    """Supercarrier hulls: editor-MEASURED formation templates (Redkite data).

    RULES enforced here:
    1. Each deck AREA (cat1/cat2/fantail) has two spacing VARIANTS — Tomcat-spaced
       ('large') and Hornet-spaced ('small'). They are alternates for the same
       physical space; exactly ONE is used, chosen by the type assigned to the area.
    2. Large types never go into small-spaced slots (Tomcat spacing fits anything;
       Hornet spacing only fits small jets).
    3. A minimum-separation validator rejects ANY placement that would overlap an
       already-placed aircraft, regardless of data errors.
    """
    fm = load_json("deck_formations")
    formation = fm["formations"].get(layout_key) or fm["formations"]["underway"]
    hull = _load_hull(hull_key)
    spots = []
    placed_pts = []   # (x, y, type_id) of every aircraft on deck

    valid = [r for r in hull["deck_aircraft"] if r.split(".")[-1] in aircraft_keys]
    jets = [r for r in valid if not r.startswith("helicopters.")
            and not r.split(".")[-1].startswith("E_2")]

    def put(type_id, spot, category="Planes", livery=None):
        if category in ("Planes", "Helicopters"):
            if not _sep_ok(placed_pts, spot["x"], spot["y"], type_id):
                warnings.append(f"deck separation rule: dropped a {type_id} at "
                                f"({spot['x']:.0f},{spot['y']:.0f}) - too close to another aircraft")
                return
            placed_pts.append((spot["x"], spot["y"], type_id))
        spots.append(Spot(type_id, spot["x"], spot["y"], spot["hdg"],
                          category=category, livery=livery))

    # areas: ONE variant each, chosen by the type assigned to that area
    for ai, area_name in enumerate(formation["areas"]):
        if not jets:
            break
        ref = jets[ai % len(jets)]           # homogeneous type per area
        actype = resolve(ref)
        variants = fm["areas"][area_name]
        variant = "large" if _is_large(actype.id) else "small"
        slots_ = variants.get(variant) or variants["large"]
        for spot in slots_:
            livery = spot.get("livery") if actype.id == spot.get("template_type") else None
            put(actype.id, spot, livery=livery)

    # island park (single measured mixed set) — substitute types slot-by-slot,
    # honoring each slot's original size class so spacing stays valid
    if formation.get("island") and jets:
        small_jets = [r for r in jets if not _is_large(resolve(r).id)]
        for k, spot in enumerate(fm["island_park"]):
            tmpl_large = _is_large(spot.get("template_type", ""))
            pool = jets if tmpl_large else (small_jets or jets)
            actype = resolve(pool[k % len(pool)])
            if _is_large(actype.id) and not tmpl_large:
                continue    # rule 2: never a large jet in a small slot
            livery = spot.get("livery") if actype.id == spot.get("template_type") else None
            put(actype.id, spot, livery=livery)

    # typed specials (E-2 by the island, SH-60) — only if selected
    if formation.get("special"):
        sel = set(aircraft_keys)
        for sp in fm["special"]:
            want = (sp["type"] == "E-2C" and "E_2C" in sel) or \
                   (sp["type"] == "SH-60B" and "SH_60B" in sel)
            if want:
                cat = "Helicopters" if sp["type"] == "SH-60B" else "Planes"
                put(sp["type"], sp, category=cat, livery=sp.get("livery"))

    if want_equipment:
        for eq in fm["equipment"]:
            spots.append(Spot(eq["type"], eq["x"], eq["y"], eq["hdg"], True,
                              eq.get("category"), eq.get("livery")))
    return spots


def plan_deck(hull_key, layout_key, aircraft_keys, want_equipment, warnings, wing=None):
    """Compute ship-relative positions once for both the preview and mission."""
    if hull_key in load_json("deck_formations")["applies_to_hulls"]:
        spots = _formation(hull_key, layout_key, aircraft_keys, want_equipment, warnings)
        if wing:
            # Do not carry unrelated template squadron markings into dated decks.
            skins = load_json("carrier_wings")[hull_key][wing]["liveries"]
            return [s if s.equipment else replace(s, livery=skins.get(s.type_id))
                    for s in spots]
        return spots
    data = load_json("carrier_decks")
    hull = _load_hull(hull_key)
    layout = data["layouts"].get(layout_key) or data["layouts"]["recovery"]
    spots = []

    # user-selected aircraft, kept to this hull's deckable list
    valid = [r for r in hull["deck_aircraft"]
             if r.split(".")[-1] in aircraft_keys] or []
    if aircraft_keys and not valid:
        warnings.append(f"none of the selected deck aircraft are deckable on "
                        f"{hull['label']} - deck left empty")

    # squadron spotting: ONE type per zone (whole rows of the same airframe at a
    # uniform heading, like a real handler's spot), helos to the corral, E-2s to
    # their pref spots. Zones fill in doctrine order — nothing is shuffled.
    helos = [r for r in valid if r.startswith("helicopters.")]
    e2s = [r for r in valid if r.split(".")[-1].startswith("E_2")]
    jets = [r for r in valid if r not in helos and r not in e2s]

    zi = 0   # cycles jet types across zones, keeping each row homogeneous
    for zone in layout["fill_zones"]:
        zone_spots = hull["spots"].get(zone, [])
        if not zone_spots:
            continue
        # pick this zone's type once
        pref = zone_spots[0].get("pref")
        if pref == "helo":
            zone_ref = helos[0] if helos else None      # corral stays open otherwise
        elif pref == "e2":
            zone_ref = e2s[0] if e2s else (jets[zi % len(jets)] if jets else None)
        elif jets:
            zone_ref = jets[zi % len(jets)]
            zi += 1
        else:
            zone_ref = valid[0] if valid else None
        if zone_ref is None:
            continue
        actype = resolve(zone_ref)
        for spot in zone_spots:
            spots.append(Spot(actype, spot["x"], spot["y"], spot["hdg"]))

    if want_equipment:
        for eq in hull["equipment"]:
            spots.append(Spot(resolve(eq["ref"]), eq["x"], eq["y"], eq["hdg"], True))
    return spots


def configure_deck(m, country, csg_group, brc_deg, hull_key, layout_key,
                   aircraft_keys, want_equipment, rng, warnings, wing=None):
    spots = plan_deck(hull_key, layout_key, aircraft_keys, want_equipment, warnings, wing)
    gear = 0
    for index, spot in enumerate(spots, 1):
        if spot.equipment:
            gear += 1
            name = f"DECKEQ {hull_key} {gear}"
        else:
            name = f"DECK {hull_key} {index} {spot.type_id}"
        args = (m, country, name, spot.kind, csg_group.units[0], brc_deg,
                spot.x, spot.y, spot.heading)
        if isinstance(spot.kind, str):
            _place_linked_raw(*args, category=spot.category, livery=spot.livery)
        else:
            _place_linked(*args)
    return len(spots)
