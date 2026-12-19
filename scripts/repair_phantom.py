"""Offline repair of the authored Proud Phantom 1.0.1 campaign, before repacking.

Pass pack-relative bytes to repair(). Keep the original pilot routes, comms,
historical notes and mission resources. No dependency on an installed DCS.
"""
from copy import deepcopy
import io
import json
import math
import zipfile

from dcs import action, condition, lua, task, triggers
from dcs.translation import String
from dcs.mapping import Vector2

NOTES = {
    1: ("Red Flag", "Each Phantom carries six Mk-82s on the centerline rack.",
        "Use the TARGET waypoint for the revetted aimpoint. Check hits in the debrief."),
    2: ("The Bandits Are Blue", "Two separate F-5E aggressors fly guns-only training setups.",
        "Approach BELTED PEAK for the first contact. Disengage before continuing to COYOTE PK for the second. "
        "Each gate activates its own aircraft once. Earlier opponents remain active."),
    8: ("Range Day", "Each Phantom carries six BDU-33 practice bombs.",
        "Stationary trucks mark BOMB CIRCLE A, BOMB CIRCLE B and the strafe waypoint. "
        "Judge practice impacts visually. The inert releases have no automatic score."),
    12: ("Tactical Turkey Shoot", "Each Phantom carries six live Mk-82s.",
         "A stationary truck marks each bomb circle. Score one point per truck destroyed, two possible. "
         "The messages count team results regardless of weapon. Record your own score from those calls."),
    13: ("The Demonstration", "Lead and wingman each carry one AGM-65A on a single launcher.",
         "A truck marks each MAVERICK RUN waypoint. Lead has just one shot. Use the flight radio menu "
         "to assign the second pass to your wingman. AI response requires verification in DCS."),
    14: ("Study Your Enemy", "A friendly Egyptian MiG-21bis joins the exercise at BLOCK ENTRY.",
         "Follow the four comparison stations. The MiG flies an offset route above the planned profile "
         "with weapons held. Record observations manually. No engagement is scheduled."),
    18: ("The Reason We Came", "Each Phantom carries six Mk-82s. Two Egyptian MiG-21bis provide friendly top cover.",
         "Fly through LOW LEVEL ENTRY to activate the escort. The MiGs support the target and egress legs. "
         "Check fuel before the return. This branch is fictional."),
}
BOMB = "{HB_F4E_MK-82_6x}"
PRACTICE = "{HB_F4E_BDU-33_6x}"
MAVERICK = "{HB_F4E_AGM-65A_LAU117}"


def _groups(m, side, kind):
    for country in m["coalition"][side]["country"].values():
        yield from country.get(kind, {}).get("group", {}).values()


def _ids(m, key):
    return max([0] + [u[key] for side in m["coalition"]
                      for kind in ("plane", "vehicle", "static", "ship", "helicopter")
                      for g in _groups(m, side, kind)
                      for u in ([g] if key == "groupId" else g["units"].values())])


def _append(table, item):
    table[max(table, default=0) + 1] = item


def _egypt(m):
    # The source has Egypt in the unassigned country list.
    ids = m["coalitions"]
    neutral = list(ids["neutrals"].values())
    neutral.remove(29)
    ids["neutrals"] = dict(enumerate(neutral, 1))
    _append(ids["blue"], 29)
    country = {"name": "Egypt", "id": 29, "plane": {"group": {}}}
    _append(m["coalition"]["blue"]["country"], country)
    return country["plane"]["group"]


def _air_route(group, points, name, altitude, tasks):
    template = group["route"]["points"][1]
    route = {}
    for n, p in enumerate(points, 1):
        point = deepcopy(template)
        point.update(x=p["x"], y=p["y"], alt=altitude or p["alt"] + 600,
                     speed=p["speed"], name=name + " " + str(n), ETA=0, ETA_locked=n == 1)
        point["task"]["params"]["tasks"] = dict(enumerate(tasks, 1)) if n == 1 else {}
        route[n] = point
    group["route"]["points"] = route
    a, b = route[1], route[2]
    heading = math.atan2(b["y"] - a["y"], b["x"] - a["x"])
    group.update(name=name, x=a["x"], y=a["y"], lateActivation=True)
    for n, u in group["units"].items():
        u.update(name=f"{name} {n}", x=a["x"] - 100 * (n-1) * math.sin(heading),
                 y=a["y"] + 100 * (n-1) * math.cos(heading), alt=a["alt"],
                 speed=a["speed"], heading=heading, psi=-heading)


def _exercise(m, num, flight, dictionary):
    points = {p["name"]: p for p in flight["route"]["points"].values()}
    gid, uid = _ids(m, "groupId"), _ids(m, "unitId")
    rules = triggers.Rules()
    if m["trigrules"] or m["trig"]["actions"]:
        raise ValueError("Unexpected scripted exercise. Review before changing triggers.")

    def cue(name, check, actions):
        rule = triggers.TriggerOnce(comment=name)
        rule.add_condition(check)
        for a in actions:
            rule.add_action(a)
        rules.triggers.append(rule)

    def activate(group, gate, radius):
        zones = m["triggers"]["zones"]
        zid = max((z["zoneId"] for z in zones.values()), default=0) + 1
        p = points[gate]
        label = "Join " + group["name"]
        zone = triggers.TriggerZoneCircular(zid, Vector2(p["x"], p["y"]), radius, True, label)
        _append(zones, zone.dict())
        cue(label, condition.UnitInZone(flight["units"][1]["unitId"], zid),
            [action.ActivateGroup(group["groupId"])])

    red = m["coalition"]["red"]["country"].values()
    if num in (8, 12, 13):
        vehicles = next(c["vehicle"]["group"] for c in red if c["name"] == "Libya")
        src = next(iter(vehicles.values()))
        names = ["BOMB CIRCLE A", "BOMB CIRCLE B"]
        if num == 8:
            names.append("STRAFE RUN-IN")
        if num == 13:
            names = ["MAVERICK RUN 1", "MAVERICK RUN 2"]
        for j, name in enumerate(names, 1):
            p = points[name]
            xy = dict(x=p["x"], y=p["y"])
            target = deepcopy(src)
            target.update(name="Range " + name, groupId=gid+j, **xy)
            wp = target["route"]["points"][1]
            wp.update(**xy, speed=0, task={"id": "ComboTask", "params": {"tasks": {}}})
            target["route"] = {"points": {1: wp}, "spans": {}}
            target["units"] = {1: dict(type="Ural-375", name="Marker " + name, skill="Average",
                                        unitId=uid+j, heading=0, playerCanDrive=False, **xy)}
            _append(vehicles, target)
            if num == 12:
                key = f"DictKey_PP12_{j}"
                dictionary[key] = name + " destroyed. Team score +1."
                cue(name, condition.UnitDead(uid+j), [action.MessageToAll(String(key), 15)])
    else:
        groups = next(c["plane"]["group"] for c in red if "plane" in c)
        group = groups[1]
        if num == 2:
            u = group["units"][1]
            u.update(type="F-5E-3", payload=dict(fuel=1800, gun=100, pylons={}, flare=0, chaff=0))
            groups[2] = deepcopy(group)
            groups[2]["groupId"] = gid+1
            groups[2]["units"][1].update(unitId=uid+1, onboard_num="012", callsign=202)
            engage = group["route"]["points"][1]["task"]["params"]["tasks"][1]
            for n, gate in enumerate(["BELTED PEAK", "COYOTE PK"], 1):
                p = points[gate]
                _air_route(groups[n], [p, dict(p, x=p["x"]-20000)], f"Aggressor {n}",
                           p["alt"]+400, [engage])
                activate(groups[n], gate, 18000)
        else:
            del next(c for c in red if c.get("plane", {}).get("group") is groups)["plane"]
            _append(_egypt(m), group)
            if num == 14:
                group.update(task="Nothing")
                group["units"][1].update(type="MiG-21Bis", callsign=201,
                                         payload=dict(fuel=2200, gun=0, pylons={}, flare=0, chaff=0))
                stations = [dict(p, y=p["y"]+900) for key,p in points.items()
                            if key.startswith("STATION") or key in ("BLOCK ENTRY", "BLOCK EXIT")]
                _air_route(group, stations, "EAF comparison", None,
                           [task.OptROE(task.OptROE.Values.WeaponHold).dict()])
                activate(group, "BLOCK ENTRY", 2500)
            else:
                group.update(task="Escort")
                for n,u in group["units"].items():
                    u["callsign"] = 200+n
                escort = task.EscortTaskAction(flight["groupId"], lastwpt=8,
                                                position={"x": -1500, "y": 3500, "z": 1500})
                _air_route(group, [points[k] for k in ("LOW LEVEL ENTRY", "TARGET", "EGRESS", "ARCP INBOUND")],
                           "EAF top cover", 5000, [escort.dict()])
                activate(group, "LOW LEVEL ENTRY", 15000)
    if rules.triggers:
        m.update(trig=rules.trig(), trigrules=rules.trigrules())


def repair_mission(blob, num):
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        data = {n: archive.read(n) for n in archive.namelist()}
    m = lua.loads(data["mission"].decode())["mission"]
    path = "l10n/DEFAULT/dictionary"
    dictionary = lua.loads(data[path].decode())["dictionary"]
    flight = next(g for g in _groups(m, "blue", "plane") if g["units"][1]["skill"] == "Player")
    if num != 2:
        # A legacy automatic CAP task would send the AI wingman off the exercise.
        tasks = flight["route"]["points"][1]["task"]["params"]["tasks"]
        if tasks.get(1, {}).get("key") == "CAP":
            tasks.pop(1)
    if num == 14:
        flight["task"] = "Nothing"
        tasks[1] = task.OptROE(task.OptROE.Values.WeaponHold).dict()
    if num in (1, 8, 12, 13, 18):
        flight["task"] = "Ground Attack"
        for unit in flight["units"].values():
            pylons = unit["payload"]["pylons"]
            if num == 13:
                for station in (2, 4):
                    pylons.pop(station, None)
                pylons[3] = {"CLSID": MAVERICK}
            else:
                pylons[7] = {"CLSID": PRACTICE if num == 8 else BOMB}
    if num != 1:
        _exercise(m, num, flight, dictionary)
    title, load, note = NOTES[num]
    key = m["descriptionText"]
    dictionary[key] = f"{title.upper()} | FLIGHT NOTES\n{load}\n{note}\n\n" + dictionary[key]
    data["mission"] = lua.dumps(m, "mission", indent=1).encode()
    data[path] = lua.dumps(dictionary, "dictionary", indent=1).encode()
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, content in data.items():
            archive.writestr(zipfile.ZipInfo(name), content, compress_type=zipfile.ZIP_DEFLATED)
    return output.getvalue()


def _brief(blob, num):
    from missiongen import authentic
    from reportlab.platypus import Paragraph
    from pypdf import PdfReader, PdfWriter
    title, load, note = NOTES[num]
    stream = io.BytesIO()
    doc = authentic.make_doc(stream, "PROUD PHANTOM", f"RIDE {num:02d}", "SORTIE STARTER")
    style = authentic.styles()
    doc.invariant = True
    doc.build([Paragraph(title, style["title"]), Paragraph("Flight notes", style["h1"]),
               authentic.section_rule(), Paragraph(load, style["p"]), Paragraph(note, style["p"])])
    pdf = PdfWriter()
    pdf.append(PdfReader(stream))
    pdf.append(PdfReader(io.BytesIO(blob)))
    out = io.BytesIO()
    pdf.write(out)
    return out.getvalue()


def repair(files):
    """Patch a verified source pack in memory. The caller owns repacking and versioning."""
    manifest = json.loads(files["pack.json"])
    if (manifest["id"], manifest["version"]) != ("pp_campaign", "1.0.1"):
        raise ValueError("Expected Proud Phantom campaign 1.0.1")
    patched = {}
    for num in NOTES:
        entry = manifest["syllabus"][num-1]
        if not entry["id"].startswith(f"ppc_{num:02d}_"):
            raise ValueError("Unexpected campaign sequence")
        miz, brief = (entry["files"][k] for k in ("mission", "brief"))
        patched[miz] = repair_mission(files[miz], num)
        patched[brief] = _brief(files[brief], num)
    files.update(patched)
