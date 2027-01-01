"""Native Squadron Operations flights. Place before ramp dressing, route after lead.

Flight dictionaries here have passed the recipe validator. Keep DCS groups in
roster order, even when a later flight has claimed an exact stand. Distances
and altitudes are metres, recipe speeds are m/s, PyDCS helper speeds are km/h.
"""
from math import radians

from dcs import task
from dcs.unit import Skill

from . import aar, callsign, dressing, loadouts, presets, routing, support_air
from .formation import cruise_for
from .phases.player import START_TYPES
from .placement import slot_key
from .precision import point
from .recipe import RecipeError
from .resolver import load_json


_TASKS = {
    "escort": task.Escort, "cover": task.CAP, "strike": task.GroundAttack,
    "sead": task.SEAD, "training": task.Nothing,
    "tanker": task.Refueling, "awacs": task.AWACS,
}
_SUPPORT = {"tanker": "Tanker", "awacs": "AWACS"}


def available_stands(airport, aircraft, recipe):
    """Use the same compatible stands for the catalog, placement and export."""
    plan = recipe.visual_airfield
    blocked = set()
    if plan and plan["field"] == airport.id:
        blocked.update(plan["reserve"])
        blocked.update(item[0] for item in plan["items"])
    return sorted((s for s in airport.free_parking_slots(aircraft)
                   if slot_key(s) not in blocked),
                  key=lambda s: (s.helicopter, s.width or 0, str(s.slot_name)))


def _base(ctx, player, name):
    if not name or name == "home":
        return player.home
    for field in ctx.own_fields:
        if field.name == name:
            return field
    raise RecipeError(f"Select a friendly airfield for Squadron Operations, {name!r} is unavailable.")


def _stands(field, aircraft, recipe, flight, claims):
    free = available_stands(field, aircraft, recipe)
    exact = flight["parking"]
    if exact:
        by_id = {s.crossroad_idx: s for s in free}
        for number in exact:
            if number not in by_id:
                raise RecipeError(f"{flight['callsign']}: stand {number} at {field.name} is "
                                  f"occupied, reserved or too small for {aircraft.id}.")
        return [by_id[number] for number in exact]
    slots = [s for s in free if (field.id, s.crossroad_idx) not in claims]
    if len(slots) < flight["slots"]:
        raise RecipeError(f"{flight['callsign']}: {field.name} has only {len(slots)} "
                          f"available stands for {flight['slots']} × {aircraft.id}.")
    return slots[:flight["slots"]]


def _air_origin(builder, ctx, field, flight, index):
    if flight["start_position"] is not None:
        return point(flight["start_position"], ctx.mission.terrain,
                     f"squadron.flights[{index}].start_position", builder.recipe.map)
    # Space the auto starts behind friendly lines. Keep support on a separate
    # parallel track, clear of the stock Texaco/Overlord orbit entry points.
    distance = {"tanker": 45000, "awacs": 77000}.get(flight["role"], 11000)
    return dressing._offset(field.position, distance + 6000 * index, ctx.away_bearing)


def _country(ctx, recipe, flight):
    # Match stock support. An allied lead nation need not operate the selected
    # tanker or airborne radar type in the DCS Mission Editor.
    if flight["role"] in _SUPPORT:
        return ctx.country("USA" if recipe.coalition == "blue" else "Russia", recipe.coalition)
    return ctx.own_country


def _tanker_key(aircraft):
    return next(k for k, row in aar.TANKERS.items() if row["type"] is aircraft)


def _equip(builder, ctx, flight, group, aircraft, country):
    recipe = builder.recipe
    # Host payload files must never override a clean choice or add stores
    # absent from the requested fit.
    livery = flight["livery"] or dressing.player_livery(
        aircraft.id, recipe.era, country.name, recipe.dress_livery_style)
    for i, unit in enumerate(group.units):
        if i < flight["clients"]:
            unit.set_client()
        else:
            unit.skill = Skill.High
        unit.pylons = {}
        if livery:
            unit.livery_id = livery
    role = flight["role"]
    if role == "tanker":
        key = _tanker_key(aircraft)
        if aar.TANKERS[key].get("store") and not support_air._fit_refuelling_store(group, aircraft, key):
            raise RecipeError(f"{group.name}: unable to fit the required refuelling pod.")
    elif role != "awacs" and flight["loadout"] != "clean":
        kind = "a2a" if role in ("cover", "escort") else role
        fit = loadouts.player_loadout(aircraft.id, kind, recipe.era, flight["loadout"],
                                      year=ctx.mission.start_time.year)
        if not loadouts.apply_fit(group, fit, aircraft.id, builder.warnings):
            builder.warnings.append(f"{group.name}: no {kind} loadout for {aircraft.id}, starts clean.")
    group.set_frequency(flight["frequency"])


def place_flights(builder, ctx, player):
    """Reserve exact stands before automatic flights, then let PyDCS claim them."""
    recipe = builder.recipe
    if not recipe.squadron:
        return []
    if player.player_group is None:
        raise RecipeError("Squadron Operations requires a lead flight.")
    flights = recipe.squadron["flights"]
    fields = [_base(ctx, player, f["home_airbase"]) for f in flights]
    claims = {(field.id, n) for field, f in zip(fields, flights) for n in f["parking"]}
    groups = []
    for index, (field, flight) in enumerate(zip(fields, flights)):
        country = _country(ctx, recipe, flight)
        aircraft = builder._resolve_aircraft(flight["aircraft"])
        name = f"{flight['callsign']} 1"
        if name == player.player_group.name:
            raise RecipeError(f"{name} is already assigned to the lead flight.")
        if flight["slots"] > aircraft.group_size_max:
            raise RecipeError(f"{name}: {aircraft.id} supports at most {aircraft.group_size_max} aircraft.")
        params = dict(group_size=flight["slots"], maintask=_TASKS[flight["role"]])
        if flight["start"] == "air":
            pos = _air_origin(builder, ctx, field, flight, index)
            group = ctx.mission.flight_group_inflight(
                country, name, aircraft, pos, flight["start_altitude"],
                speed=flight["start_speed"] * 3.6, **params)
            group.points[0].alt_type = "BARO"
            for unit in group.units:
                unit.alt_type = "BARO"
        else:
            stands = _stands(field, aircraft, recipe, flight, claims)
            group = ctx.mission.flight_group_from_airport(
                country, name, aircraft, field, start_type=START_TYPES[flight["start"]],
                parking_slots=stands.copy(), **params)
            measured = load_json("parking_headings").get(recipe.map, {}).get(field.name)
            for unit, stand in zip(group.units, stands):
                heading = dressing._measured_slot_heading(measured, stand)
                if heading is not None:
                    unit.heading, unit.psi = heading, -radians(heading)
        _equip(builder, ctx, flight, group, aircraft, country)
        groups.append(group)
    return groups


def _waypoint(group, pos, name, altitude, speed, alt_type="BARO"):
    wp = group.add_waypoint(pos, altitude=altitude, speed=speed * 3.6, name=name)
    wp.alt_type = alt_type
    wp.speed_locked, wp.ETA_locked = True, False
    return wp


def _navigation(builder, ctx, player, group, flight, index):
    mode = flight["route"]
    if mode == "lead":
        # Copy only navigation. Mission-specific actions, triggers and ship
        # links still belong to the lead, and each flight has its own RTB.
        for wp in player.player_group.points[1:]:
            if wp.type == "Land" or str(wp.type).startswith("TakeOff"):
                continue
            _waypoint(group, wp.position, wp.name, wp.alt, wp.speed, wp.alt_type)
        if len(group.points) == 1:
            raise RecipeError(f"{group.name}: the lead has no waypoints to copy. "
                              "Add lead waypoints or choose a local or custom route.")
    elif mode == "custom":
        for j, wp in enumerate(flight["waypoints"]):
            pos = point(wp["position"], ctx.mission.terrain,
                        f"squadron.flights[{index}].waypoints[{j}].position", builder.recipe.map)
            _waypoint(group, pos, wp["name"], wp["altitude"], wp["speed"])
    else:
        origin = group.points[0].position
        if flight["role"] in _SUPPORT:
            heading = (ctx.away_bearing + 90) % 360
            start = dressing._offset(origin, 2000, heading)
            end = dressing._offset(start, 48000 if flight["role"] == "tanker" else 64000, heading)
            for pos, name in ((start, "TRACK IN"), (end, "TRACK OUT")):
                _waypoint(group, pos, name, flight["start_altitude"], flight["start_speed"])
        else:
            altitude_ft, kt = cruise_for(group.units[0].unit_type)
            altitude, speed = altitude_ft * .3048, kt * 1.852 / 3.6
            if flight["start"] == "air":
                altitude, speed = flight["start_altitude"], flight["start_speed"]
            heading = (ctx.away_bearing + 25 * index) % 360
            for turn, name in ((0, "OUTBOUND"), (75, "RETURN")):
                pos = dressing._offset(origin, 18000, heading + turn)
                _waypoint(group, pos, name, altitude, speed)

    if flight["role"] in _SUPPORT:
        if len(group.points) < 3:
            raise RecipeError(f"{group.name}: a support track requires two waypoints.")
        wp = group.points[-2]
        wp.tasks.append(task.OrbitAction(wp.alt, wp.speed * 3.6, task.OrbitAction.OrbitPattern.RaceTrack))
    if flight["route_recovery"] is not None:
        recovery = flight["route_recovery"]
        if recovery == "home":
            recovery = flight["home_airbase"]
        routing.add_recovery(group, home_airport=_base(ctx, player, recovery))
        group.points[-1].name = "RECOVERY"
    if flight["start"] == "air":
        # PyDCS's default north/south 10 m line overlaps some airframes. Space
        # wingmen abeam relative to this flight's actual first route segment.
        origin = group.points[0].position
        heading = origin.heading_between_point(group.points[1].position)
        for i, unit in enumerate(group.units):
            unit.heading, unit.psi = heading, -radians(heading)
            if i:
                unit.position = dressing._offset(origin, i * 150, heading + 90)


def _radio_identity(builder, ctx, group, flight, index):
    """Return the name DCS speaks. Support and numeric nations have different tables."""
    country = _country(ctx, builder.recipe, flight)
    if not country.use_western_callsigns:
        # Keep the roster name and use a separate block of side numbers,
        # skipping a block if the lead already uses it.
        countries = ctx.mission.coalition[builder.recipe.coalition].countries.values()
        taken = {u.callsign for c in countries for g in c.plane_group + c.helicopter_group for u in g.units}
        base = next(n for n in range(801, 999, 10) if not taken.intersection(range(n, n + 4)))
        callsign.apply(group, str(base))
        spoken = str(base)
    else:
        category = {"tanker": "Tankers", "awacs": "AWACS"}.get(flight["role"])
        table = country.callsign.get(category)
        if not table:
            callsign.apply(group, flight["callsign"])
            return group.name
        # Flight 1 on the first name is the built-in support agency. Keep
        # explicit support independent even when both are requested.
        name = table[0]
        number = index + 2
        unit = group.units[0]
        unit.callsign = None
        unit.callsign_dict = {1: 1, 2: number, 3: 1, "name": f"{name}{number}1"}
        spoken = f"{name} {number}"
    builder.warnings.append(f"{group.name}: DCS radio callsign is {spoken}.")
    return spoken


def _support(builder, ctx, player, groups, group, flight, spoken):
    """Use the same beacon and radio actions as PyDCS's support helpers."""
    start = group.points[0]
    start.tasks.append(task.SetFrequencyCommand(flight["frequency"]))
    aircraft = group.units[0].unit_type
    tacan = "-"
    if flight["role"] == "tanker":
        if aircraft.tacan:
            tacan = ctx.comms.next_tacan()
            start.tasks.append(task.ActivateBeaconCommand(
                int(tacan[:-1]), tacan[-1], unit_id=group.units[0].id))
        key = _tanker_key(aircraft)
        if not any(aar.compatible(key, g.units[0].type) for g in [player.player_group, *groups]):
            builder.warnings.append(f"{group.name}: no compatible squadron receiver listed for {aircraft.id}.")
    agency = _SUPPORT[flight["role"]]
    if any(entry[0] == agency for entry in ctx.comms.entries):
        agency = group.name  # preserve the stock or earlier agency's preset
    ctx.stats['support'].append(f"{spoken} ({aircraft.id})")
    ctx.comms.add(agency, spoken, f"{flight['frequency']:.3f}", tacan, aircraft.id)


def _separate_ai_radios(ctx, side, roster):
    """Keep the selected spoken names when built-in AI reused a radio ID.

    PyDCS cycles the *printed* names but leaves the spoken name index at 1.
    Preserve roster choices and the first support calls. Only renumber AI
    sharing a flight and spoken name, leaving group and unit names intact.
    """
    used = {g.units[0].callsign_as_str() for g in roster}
    countries = ctx.mission.coalition[side].countries.values()
    for country in countries:
        if not country.use_western_callsigns:
            continue
        for group in country.plane_group + country.helicopter_group:
            if group in roster or not group.units:
                continue
            unit = group.units[0]
            if not unit.callsign_is_western or unit.is_human():
                continue
            stock = {"Texaco": "Tankers", "Overlord": "AWACS"}.get(group.name)
            category = unit.unit_type.category
            table = country.callsign.get(stock or ("Air" if category == "Interceptor" else category))
            if not table:
                continue
            current = table[unit.callsign_dict[1] - 1]
            number = unit.callsign_dict[2]
            printed = unit.callsign_as_str()
            if stock or f"{current}{number}1" in used or printed in used:
                # Keep the agency's briefed name, including when the aircraft
                # (e.g. an A-6 carrying the buddy store) is usually a fighter.
                name = group.name if stock else current
                while f"{name}{number}1" in used:
                    number += 1
                for i, member in enumerate(group.units, 1):
                    member.callsign_dict = {1: table.index(name) + 1, 2: number,
                                            3: i, "name": f"{name}{number}{i}"}
                current = name
            used.add(f"{current}{number}1")


def route_flights(builder, ctx, player, groups):
    """Attach routes, role tasks and the actual squadron radio plan before timing."""
    if not groups:
        return
    flights = builder.recipe.squadron["flights"]
    lead = player.player_group
    for index, (flight, group) in enumerate(zip(flights, groups)):
        _navigation(builder, ctx, player, group, flight, index)
        spoken = _radio_identity(builder, ctx, group, flight, index)
        if flight["role"] == "escort":
            # Replace the placeholder PyDCS makes for Escort, preserving EPLRS.
            group.points[0].tasks[0] = task.EscortTaskAction(lead.id, lastwpt=len(lead.points))
        if flight["role"] in _SUPPORT:
            _support(builder, ctx, player, groups, group, flight, spoken)
        else:
            ctx.comms.add(group.name, spoken, f"{flight['frequency']:.3f}", "-", flight["role"])
            if flight["role"] == "strike" and not flight["clients"]:
                builder.warnings.append(f"{group.name}: AI ground attack route only. "
                                        "Assign bombing actions in the Mission Editor.")
    _separate_ai_radios(ctx, builder.recipe.coalition, [lead, *groups])
    rows, guard = presets.plan_from_comms(ctx.comms)
    for group, flight in zip(groups, flights):
        if flight["clients"]:
            own_rows = [(ch, agency, flight["frequency"] if agency == "Flight" else mhz)
                        for ch, agency, mhz in rows]
            presets.apply(group, own_rows, guard)
