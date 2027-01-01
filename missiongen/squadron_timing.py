"""Coordinate the native routes of a squadron on one local mission clock.

All internal elapsed times and DCS ETAs are seconds from mission start. Clock
values in the result count from local midnight on the mission date, without
wrapping at midnight. Flight cumulative times start at nominal wheels-up.
These are planning estimates. A client can join late, AI may be retasked,
and the planning clock cannot predict traffic, fuel burn or time on station.
"""
from itertools import combinations

from .recipe import RecipeError
from .timing import GROUND_S, TOL_S, hhmmss, mmss, parse_hhmm

_SUPPORT = {"awacs", "tanker"}


def _gate(points, spec, inherited):
    """Use native waypoint numbers with the spawn at zero. Never time a landing as a gate."""
    if spec["role"] in _SUPPORT or spec["route"] == "local":
        return None
    nav = [i for i, p in enumerate(points) if i and p.type != "Land"
           and not str(p.type).startswith("TakeOff")]
    requested = spec["target"]
    if requested is None and spec["route"] == "lead":
        requested = inherited
    if requested is not None:
        if requested not in nav:
            raise RecipeError(f"{spec['callsign']}: target WP{requested} is not an in-flight "
                              "waypoint. Choose a point after the start and before landing.")
        return requested
    named = {p["name"] for p in spec["waypoints"] or [] if p.get("purpose") == "target"}
    for i in nav:
        if points[i].name in named:
            return i
    for i in nav:
        if (points[i].name or "").upper() in ("TARGET", "TGT", "OBJECTIVE"):
            return i
    return nav[0] if nav else None


def _legs(points, timed_rows):
    """Keep the lead's wind/climb/hold solution. Other legs use distance and native TAS."""
    timed = {row["to"]: row["cum_s"] for row in timed_rows}
    cum = [0]
    for prev, point in zip(points, points[1:]):
        if point.name in timed:
            cum.append(timed[point.name])
            continue
        # PyDCS writes zero speed at touchdown. Estimate the leg using the
        # preceding airspeed without changing the native landing instruction.
        speed = point.speed or prev.speed
        if not speed or speed <= 0:
            raise RecipeError(f"No planned airspeed for the leg to {point.name or point.type}.")
        distance = prev.position.distance_to_point(point.position)
        cum.append(cum[-1] + round(distance / speed))
    return cum


def _plan(group, spec, start, tot, inherited=None, timed_rows=()):
    name = spec["callsign"]
    points = group.points
    if not points:
        raise RecipeError(f"{name} has no start point.")
    gate = _gate(points, spec, inherited)
    cum = _legs(points, timed_rows)
    ground = GROUND_S[spec["start"]]
    delay = spec["delay"]
    if tot is not None and spec["role"] not in _SUPPORT and spec["route"] != "local":
        if gate is None:
            raise RecipeError(f"{name} needs an in-flight waypoint for a common TOT. "
                              "Add a route or clear the common TOT.")
        wanted = tot + spec["offset"]
        earliest = start + delay + ground + cum[gate]
        if wanted < earliest:
            raise RecipeError(f"{name} cannot reach WP{gate} at {hhmmss(wanted)}. Earliest "
                              f"arrival is {hhmmss(earliest)}. Move TOT or its offset later by "
                              f"{mmss(earliest - wanted)}, or reduce the start delay.")
        delay += wanted - earliest
    takeoff = start + delay + ground
    route = []
    for i, point in enumerate(points):
        clock = takeoff + cum[i] if i else start + delay
        label = "START" if not i else "RECOVERY" if point.type == "Land" else f"WP{i}"
        route.append(dict(index=i, name=point.name or label, clock=clock, elapsed=clock - start,
                          leg_s=cum[i] - cum[i - 1] if i else 0, cum_s=cum[i]))
    # An orbit has no release time. TRACK OUT is the far end of the first
    # pass, never the end of service or a recovery promise.
    orbit = spec["role"] in _SUPPORT
    end = route[-1]["clock"] if len(points) > 1 and not orbit else None
    return dict(id=group.id, name=str(group.name), callsign=name, role=spec["role"],
                slots=spec["slots"], clients=spec["clients"], delay=delay, start=start + delay,
                takeoff=takeoff, offset=spec["offset"], target_index=gate,
                target=route[gate]["clock"] if gate is not None else None,
                on_station=route[1]["clock"] if orbit else None,
                duration_s=cum[-1] if end is not None else None, endurance=spec["endurance"],
                end=end, recovery=end if points[-1].type == "Land" else None, points=route)


def _warnings(flights, groups, session_end):
    lead = flights[0]
    for i, flight in enumerate(flights):
        name = flight["callsign"]
        finish = flight["end"] or flight["on_station"] or flight["takeoff"]
        if finish > session_end:
            yield (f"{name}: planned route exceeds the session by {mmss(finish - session_end)} "
                   f"(session ends {hhmmss(session_end)}).")
        endurance = flight["endurance"]
        if endurance and finish - flight["takeoff"] > endurance * 60:
            yield (f"{name}: planned airborne time {mmss(finish - flight['takeoff'])} exceeds "
                   f"the entered endurance of {endurance} min.")
        if flight["on_station"] is not None:
            if lead["target"] is not None and flight["on_station"] > lead["target"]:
                yield f"{name}: support reaches its orbit after the lead's target time."
            if endurance and finish <= flight["takeoff"] + endurance * 60 < session_end:
                yield (f"{name}: entered endurance ends before session close. "
                       "Check support coverage and allow fuel to recover.")
        elif flight["recovery"] is None:
            yield f"{name}: no recovery waypoint. Allow time and fuel to return."
        if i and flight["role"] == "escort" and flight["takeoff"] > lead["takeoff"] + TOL_S:
            yield f"{name}: escort departs after {lead['callsign']}. Check the rendezvous plan."
    for a, b in combinations(range(len(flights)), 2):
        first, second = flights[a], flights[b]
        pa, pb = groups[a].points[0], groups[b].points[0]
        if (pa.airdrome_id is not None and pa.airdrome_id == pb.airdrome_id
                and abs(first["takeoff"] - second["takeoff"]) <= TOL_S):
            yield (f"{first['callsign']} and {second['callsign']}: departures at the same "
                   f"airfield within {TOL_S} s. Coordinate runway use.")
        for key in ("target", "recovery"):
            if first[key] is None or second[key] is None or abs(first[key] - second[key]) > TOL_S:
                continue
            p = groups[a].points[first["target_index"] if key == "target" else -1]
            q = groups[b].points[second["target_index"] if key == "target" else -1]
            if p.position.distance_to_point(q.position) < 1852 and abs(p.alt - q.alt) < 305:
                yield (f"{first['callsign']} and {second['callsign']}: check {key} spacing. "
                       f"Planned passes within {TOL_S} s, 1 NM and 1,000 ft.")


def _write_group(group, flight):
    group.start_time = flight["delay"]
    for i, (point, row) in enumerate(zip(group.points, flight["points"])):
        point.ETA = row["elapsed"]
        if i:
            # Keep client routes advisory. Never lock both speed and time
            # between locked waypoints. Landing remains subject to ATC.
            point.ETA_locked = flight["clients"] == 0 and point.type != "Land"
            if point.ETA_locked:
                point.speed_locked = False


def _write_lead_cards(builder, stats, lead):
    """Keep existing navigation cards and say/do checks on the exported clock."""
    by_name = {row["name"]: row for row in lead["points"][1:]}
    if stats.get("route_mode") == "authored":
        for leg in stats["route_legs"]:
            row = by_name[leg["to"]]
            leg.update(eta_s=row["elapsed"], eta=hhmmss(row["clock"]),
                       leg_s=row["leg_s"], cum_s=row["cum_s"], min=round(row["leg_s"] / 60, 1))
    for card in (getattr(builder, "_timing", None), stats.get("timing")):
        if card:
            card["takeoff_s"] = lead["delay"] + card["ground_s"]
            card["takeoff_clock"] = hhmmss(lead["takeoff"])
            anchor = by_name.get(card["anchor_wp"])
            card["anchor_s"] = anchor["elapsed"] if anchor else card["takeoff_s"]
            card["anchor_clock"] = hhmmss(anchor["clock"]) if anchor else card["takeoff_clock"]
            for leg in card["rows"]:
                row = by_name[leg["to"]]
                leg.update(eta_s=row["elapsed"], eta=hhmmss(row["clock"]))


def coordinate(builder, ctx, player, groups):
    """Solve every flight before committing native start times and waypoint ETAs."""
    r = builder.recipe
    sq = r.squadron
    when = ctx.mission.start_time
    start = when.hour * 3600 + when.minute * 60 + when.second
    session_end = start + sq["session_minutes"] * 60
    tot = parse_hhmm(sq["tot"])
    if tot is not None and tot < start:
        tot += 86400
        if tot > session_end:
            raise RecipeError("Common TOT precedes mission start. Choose a later time or "
                              "extend the session to include a target after midnight.")
    if player.player_group is None or len(groups) != len(sq["flights"]):
        raise RecipeError("Squadron timing requires a native group for every planned flight.")
    lead = dict(callsign=builder._callsign_used,
                role=r.mission_kind, clients=r.slots - r.veteran_wingmen, slots=r.slots,
                start=r.start, route="primary", waypoints=r.waypoints, delay=sq["lead_delay"],
                offset=0, target=sq["lead_target"], endurance=sq["lead_endurance"])
    flights = [_plan(player.player_group, lead, start, tot,
                     timed_rows=ctx.stats.get("timing", {}).get("rows", []))]
    for group, spec in zip(groups, sq["flights"]):
        flights.append(_plan(group, spec, start, tot, flights[0]["target_index"]))
    native = [player.player_group, *groups]
    warnings = list(_warnings(flights, native, session_end))
    for group, flight in zip(native, flights):
        _write_group(group, flight)
    ctx.stats["start_clock"] = hhmmss(start)[:5]
    _write_lead_cards(builder, ctx.stats, flights[0])
    return dict(start=start, session_minutes=sq["session_minutes"], session_end=session_end,
                tot=tot, warnings=warnings, flights=flights)
