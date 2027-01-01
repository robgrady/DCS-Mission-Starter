"""Assign human seats and veteran AI inside the player's own flight."""
from copy import copy
from math import radians
from dcs.unit import Skill


def ready_group_edit(group, home, recipe):
    from .recipe import RecipeError

    if len(group.units) != recipe.slots:
        raise RecipeError("This aircraft cannot allocate all requested parking slots for separate_client_groups.")
    for unit in group.units:
        unit.reset_loadout()
        unit.gun = unit.chaff = unit.flare = 0
    face_stands(group, home, recipe)


def face_stands(group, home, recipe):
    """Apply surveyed stand directions without changing weapons or crew roles."""
    from .dressing import _measured_slot_heading
    from .resolver import load_json

    standings = {slot.crossroad_idx: slot for slot in home.parking_slots}
    measured = load_json("parking_headings").get(recipe.map, {}).get(home.name)
    for unit in group.units:
        stand = standings.get(unit.parking)
        heading = _measured_slot_heading(measured, stand) if stand else None
        if heading is not None:
            unit.heading = heading
            unit.psi = -radians(heading)


def assign_seats(group, recipe):
    humans = recipe.slots - recipe.veteran_wingmen
    for index, unit in enumerate(group.units):
        if index < humans:
            if recipe.player_slot == "player" or (recipe.player_slot is None and humans == 1):
                unit.set_player()
            else:
                unit.set_client()
        else:
            # Preserve authored two-ship wingmen when no custom AI was requested.
            unit.skill = Skill.High if recipe.veteran_wingmen else Skill.Excellent


def flight_summary(recipe):
    humans = recipe.slots - recipe.veteran_wingmen
    human_label = "1 player aircraft" if humans == 1 and recipe.player_slot != "client" else f"{humans} multiplayer client aircraft"
    ai_label = "wingman" if recipe.veteran_wingmen == 1 else "wingmen"
    if recipe.separate_client_groups:
        summary = f"{human_label}, each in its own group."
        if recipe.veteran_wingmen:
            summary += f" The lead group also has {recipe.veteran_wingmen} veteran AI {ai_label}."
        return summary
    return (f"{recipe.slots}-ship: {human_label} + {recipe.veteran_wingmen} veteran AI "
            f"{ai_label} (High skill), in the same flight. Use the wingman radio menu to command them.")


def separate_clients(mission, country, lead_group):
    """Split prepared clients after shared route and radio settings are final.

    Keeping the original unit objects preserves their allocated parking stands
    and equipment. Move veteran AI into the original lead group. Land-based
    ramp starts have distinct positions even when the rest of the route agrees.
    """
    lead, *other_units = lead_group.units
    offshoots = [unit for unit in other_units if unit.skill == Skill.Client]
    if not offshoots:
        return

    lead_group.units = [lead, *(unit for unit in other_units if unit.skill != Skill.Client)]
    western = getattr(country, "use_western_callsigns", True)
    if western:
        from .callsign import pool

        air_index = lead.callsign_dict[1]
        base = pool()[air_index - 1]
    for index, unit in enumerate(offshoots, 2):
        group = copy(lead_group)
        group.id = mission.next_group_id()
        group.units = [unit]
        group.points = [copy(point) for point in lead_group.points]
        group.tasks = list(lead_group.tasks)
        group.points[0].position = copy(unit.position)
        if western:
            unit.callsign_dict = {1: air_index, 2: index, 3: 1, "name": f"{base}{index}1"}
            group.name = f"{base} {index}"
        else:
            group.name = str(unit.callsign)
        unit.name = f"{group.name} Pilot #1"
        country.add_aircraft_group(group)
