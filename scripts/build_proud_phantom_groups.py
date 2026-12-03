#!/usr/bin/env python3
"""Build and verify the original Proud Phantom group collection."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from html import escape
from io import BytesIO
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import wrap
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from missiongen import Recipe, __version__, authentic, callsign, packfmt, presets
from missiongen.artifacts import _normalize_zip_times
from missiongen.brand import COLORS, font
from missiongen.commplan import default_mhz
from missiongen.kneeboard import inject_kneeboard
from missiongen.resolver import load_json

from dcs import action, condition, lua, task, triggers
from dcs.cloud_presets import Clouds
from dcs.drawing.drawing import Rgba
from dcs.mission import Mission, StartType
from dcs.planes import F_4E_45MC
from dcs.terrain.sinai.sinai import Sinai
from PIL import Image, ImageDraw
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib.colors import HexColor
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parents[1]
PACK_ID = "proud_phantom_groups"
VERSION = "1.1.0"
# Keep the published .miz and embedded kneeboards byte-identical to the DKS-tested files.
MISSION_VERSION = "1.0.0"
EXERCISE_SETTINGS = ("weather",)
TITLE = "Proud Phantom 1980 · Group Series"
HOME = "Cairo West"
RADIO = default_mhz("flight_common")
PARKING = ("04", "05")
CREW = ("Dodge", "Springfield")
HISTORY = "Twelve F-4Es from Moody deployed to Cairo West for joint U.S.–Egyptian training in 1980."
ADAPTATION = (
    "Original, unarmed DCS exercise. The airfield scenery, aircraft fit, parking, "
    "weather, callsigns and route are simulator choices."
)
HISTORICAL_SOURCES = (
    ("U.S. Air Force chronology, 1980 entry, p. 123",
     "https://www.dafhistory.af.mil/Portals/16/documents/Studies/AFD-090611-104.pdf#page=129"),
    ("Air Mobility Command history, Cairo West deployment",
     "https://www.amc.af.mil/Portals/12/documents/AFD-230814-001.pdf#page=34"),
    ("GAO report ID-82-15, Proud Phantom",
     "https://www.gao.gov/assets/id-82-15.pdf#page=43"),
)


@dataclass(frozen=True)
class Checkpoint:
    name: str
    bearing: int
    distance_km: int
    altitude_m: int


@dataclass(frozen=True)
class Sortie:
    number: int
    id: str
    title: str
    date: str
    clock: str
    start: str
    weather: str
    setting: str
    premise: str
    focus: str
    checkpoints: tuple[Checkpoint, ...]
    briefing_task: str
    debrief_prompt: str

    @property
    def stem(self):
        return f"{self.number:02d}-{self.id.replace('_', '-')}"

    @property
    def start_label(self):
        return "Cold parking" if self.start == "cold" else "Warm parking"


SORTIES = (
    Sortie(1, "arrival", "Arrival and orientation", "1980-07-10", "08:30", "cold", "clear",
           "Documented deployment opening",
           "Settle the flight at Cairo West and complete a short local orientation.",
           "Before departure, agree who will call each checkpoint. At debrief, compare the names each crew saw on its map.",
           (Checkpoint("WELCOME", 285, 14, 1000), Checkpoint("FIELD VIEW", 330, 19, 1300)),
           "Open the DCS F10 map together. Dodge calls WELCOME and Springfield calls FIELD VIEW. Both crews fly both checkpoints.",
           "Compare the labels each crew saw. What would you rename or point out to someone joining next time?"),
    Sortie(2, "joint_familiarization", "Joint familiarization", "1980-08-20", "13:20", "warm", "scattered",
           "Representative mid-deployment day",
           "Two crews fly a shared local plan and trade the briefing lead for the return.",
           "Have the second crew introduce the return leg after SHARED VIEW. Compare each crew’s readback before returning.",
           (Checkpoint("MEET", 318, 17, 1500), Checkpoint("SHARED VIEW", 274, 28, 1700),
            Checkpoint("HANDOVER", 245, 16, 1200)),
           "Dodge briefs the outbound legs. After SHARED VIEW, Springfield briefs HANDOVER and the return. Dodge reads that plan back.",
           "What did the readback clarify? Agree on one line to add to the next group briefing."),
    Sortie(3, "closing_flight", "Closing flight", "1980-10-03", "17:00", "warm", "clear",
           "Documented deployment closing",
           "Close the series with a late-day group circuit and a short crew debrief.",
           "Before start, pick one thing you want the other crew to watch. After recovery, exchange an observation and one briefing change.",
           (Checkpoint("DEPARTURE", 307, 13, 1400), Checkpoint("LAST LOOK", 288, 29, 1600),
            Checkpoint("HOMEBOUND", 242, 16, 1200)),
           "Each crew chooses one coordination detail for the other to observe. Agree how each crew will report its progress.",
           "Share one observation per crew and agree on one change for your next group flight."),
)


def route(scenario, airport):
    return [
        airport.position.point_from_heading(item.bearing, item.distance_km * 1000)
        for item in scenario.checkpoints
    ]


def builder_recipe(scenario, airport, points):
    waypoints = []
    for i, (item, point) in enumerate(zip(scenario.checkpoints, points), 1):
        location = point.latlng()
        waypoints.append({
            "id": f"checkpoint-{i}", "name": item.name,
            "position": {"lat": round(location.lat, 8), "lon": round(location.lng, 8)},
            "altitude": item.altitude_m, "speed": 135, "purpose": "transit",
        })
    editable = {
        "map": "sinai", "era": "coldwar", "lineup": "proud_phantom",
        "aircraft": "F_4E_45MC", "home_airbase": airport.name,
        "slots": 2, "player_slot": "client", "separate_client_groups": True, "player_arm": False,
        "start": scenario.start, "start_time": scenario.clock, "mission_date": scenario.date,
        "weather": scenario.weather, "time_of_day": "day", "mission_kind": "training",
        "bb_dressing": False, "bb_sams": False, "bb_tanker": False, "bb_awacs": False,
        "bb_ambient": False, "bb_navpoints": False, "bb_alignment": False, "bb_branding": False,
        "callsign": CREW[0], "comms": {"flight_common": RADIO}, "seed": 198000 + scenario.number,
        "waypoints": waypoints, "route_recovery": "home", "bb_route": False,
    }
    Recipe.from_dict(editable)
    return editable


def route_labels(scenario):
    return [HOME, *[item.name for item in scenario.checkpoints], HOME]


def title_and_route(scenario):
    return " → ".join(route_labels(scenario))


def join_text():
    return "Two pilot aircraft. Choose a pilot seat in Dodge 1-1 or Springfield 1-1. A human WSO is optional in each; JESTER fills an open rear seat."


def completion_text(scenario):
    return (
        f"Each aircraft must cross {len(scenario.checkpoints)} named checkpoints in order. After landing, "
        "come to a stop at the marked home apron. A shared message confirms when both aircraft have recorded "
        "their stops. Debrief together; landing technique is self-reviewed."
    )


def add_rule(mission, label, conditions, actions):
    trigger = triggers.TriggerOnce(comment=label)
    for item in conditions:
        trigger.add_condition(item)
    for item in actions:
        trigger.add_action(item)
    mission.triggerrules.triggers.append(trigger)


def message(mission, text, group=None, seconds=17):
    if group is None:
        return action.MessageToAll(mission.string(text), seconds, False)
    return action.MessageToGroup(group.id, mission.string(text), seconds, False)


def flight_rules(mission, group, checkpoint_zones, apron_zone, flight_index):
    unit = group.units[0]
    current = None
    for i, zone in enumerate(checkpoint_zones, 1):
        recorded = flight_index * 10 + i
        required = [condition.UnitAlive(unit.id), condition.UnitInZone(unit.id, zone.id),
                    condition.UnitAltitudeHigherAGL(unit.id, 100)]
        if current is not None:
            required.append(condition.FlagIsTrue(current))
        next_step = (checkpoint_zones[i].name if i < len(checkpoint_zones) else "Cairo West and park")
        add_rule(mission, f"{group.name} passes {zone.name}", required, [
            action.SetFlag(recorded),
            message(mission, f"{zone.name} recorded. Continue to {next_step}.", group),
        ])
        current = recorded
    returned = flight_index * 10 + 9
    add_rule(mission, f"{group.name} stopped at home", [
        condition.FlagIsTrue(current), condition.UnitAlive(unit.id),
        condition.UnitInZone(unit.id, apron_zone.id), condition.UnitSpeedLower(unit.id, 2),
        condition.UnitAltitudeLowerAGL(unit.id, 12),
    ], [
        action.SetFlag(returned),
        message(mission, "Home stop recorded. Leave the runway clear and wait for the other crew.", group),
    ])
    return returned


def annotate_zone(mission, point, label, radius):
    zone = mission.triggers.add_triggerzone(point, radius=radius, hidden=True, name=label)
    layer = mission.drawings.get_layer_by_name("Common")
    outline = Rgba(160, 222, 252, 255)
    layer.add_circle(point, radius, color=outline, fill=Rgba(31, 78, 137, 60), line_thickness=2)
    layer.add_text_box(point.point_from_heading(0, radius), label,
                       color=outline, fill=Rgba(0, 32, 91, 200), font_size=16)
    return zone


def build_mission(scenario, destination):
    mission = Mission(Sinai())
    mission.start_time = datetime.fromisoformat(f"{scenario.date}T{scenario.clock}:00+00:00")
    mission.usedModules = {}
    home = mission.terrain.airports[HOME]
    home.set_blue()
    if scenario.weather == "scattered":
        preset = Clouds.LightScattered1.value
        mission.weather.clouds_preset = preset
        mission.weather.clouds_base = max(preset.min_base, min(2500, preset.max_base))
    points = route(scenario, home)
    zones = [
        annotate_zone(mission, point, item.name, 2300)
        for point, item in zip(points, scenario.checkpoints)
    ]
    parking = {slot.slot_name: slot for slot in home.parking_slots}
    headings = load_json("parking_headings")["sinai"][HOME]["slots"]
    apron = annotate_zone(mission, parking["04"].position, "HOME APRON", 170)
    country = mission.country("USA")
    completed_flags = []
    for index, (name, stand) in enumerate(zip(CREW, PARKING), 1):
        spot = parking[stand]
        group = mission.flight_group_from_airport(
            country, f"{name} 1-1", F_4E_45MC, home, maintask=task.Nothing,
            start_type=StartType.Cold if scenario.start == "cold" else StartType.Warm,
            group_size=1, parking_slots=[spot],
        )
        unit = group.units[0]
        unit.name = f"{name} 1-1"
        unit.set_client()
        unit.reset_loadout()
        unit.gun = 0
        unit.chaff = 0
        unit.flare = 0
        unit.heading = headings[stand]
        unit.psi = -math.radians(unit.heading)
        group.manualHeading = True
        group.set_frequency(RADIO)
        callsign.apply(group, name)
        presets.apply(group, [(1, "Flight", RADIO)], default_mhz("guard"))
        for point, item in zip(points, scenario.checkpoints):
            waypoint = group.add_waypoint(point, item.altitude_m, speed=135 * 3.6, name=item.name)
            waypoint.alt_type = "BARO"
            waypoint.ETA_locked = False
        group.land_at(home).name = HOME
        completed_flags.append(flight_rules(mission, group, zones, apron, index))
    add_rule(mission, "Both crews complete", [condition.FlagIsTrue(f) for f in completed_flags], [
        message(mission, "Both crews recorded all checkpoints and stopped at Cairo West. Group sortie complete. Debrief together.", seconds=25),
    ])
    mission.set_sortie_text(f"Proud Phantom {scenario.number} · {scenario.title}")
    mission.set_description_text("\n\n".join([
        scenario.premise, f"{scenario.start_label} · {HOME} · Flight {RADIO:.3f} MHz AM.",
        join_text(), title_and_route(scenario), completion_text(scenario),
        scenario.focus, HISTORY, ADAPTATION, "Play or replay this sortie independently.",
    ]))
    mission.save(str(destination))
    card = kneeboard(scenario)
    inject_kneeboard(destination, [card])
    _normalize_zip_times(str(destination))
    card_bytes = BytesIO()
    card.save(card_bytes, format="PNG", optimize=True)
    return builder_recipe(scenario, home, points), card_bytes.getvalue()


def kneeboard(scenario):
    width, height = 1024, 1366
    page = Image.new("RGB", (width, height), COLORS.paper)
    draw = ImageDraw.Draw(page)
    authentic.pil_band(draw, width, "SORTIESTARTER / PROUD PHANTOM", f"{MISSION_VERSION} / NIGHT {scenario.number}",
                       font("mono", 16), band_h=47, pad=36)
    draw.text((44, 76), scenario.title.upper(), font=font("banner", 58), fill=COLORS.navy)
    draw.text((47, 148), f"{scenario.date}  ·  {scenario.clock} LOCAL  ·  {scenario.start_label.upper()}",
              font=font("mono", 21), fill=COLORS.slate)
    y = 220
    body = font("sans", 28)
    for subject, details in [
        ("Meet your crew", [f"DODGE 1-1 / SPRINGFIELD 1-1 · {RADIO:.3f} MHz AM"]),
        ("FLY IN ORDER", ["   →   ".join(route_labels(scenario)[:3]),
                          "   →   ".join(route_labels(scenario)[2:])]),
        ("COMPLETE TOGETHER", [completion_text(scenario)]),
        ("DEBRIEF", [scenario.focus]),
    ]:
        y = authentic.pil_section(draw, 48, y, width, subject, font("display", 35), pad=48)
        for detail in details:
            for line in wrap(detail, 64):
                if draw.textlength(line, font=body) > width - 96:
                    raise ValueError("Kneeboard line exceeds the printable width")
                draw.text((48, y), line, font=body, fill=COLORS.ink)
                y += 39
        y += 32
    if y >= height - 120:
        raise ValueError("Kneeboard text exceeds the printable area")
    draw.line((48, height - 91, width - 48, height - 91), fill=COLORS.rule, width=2)
    draw.text((48, height - 69), "ORIGINAL DCS EXERCISE  /  FOR SIMULATION USE ONLY",
              font=font("mono", 17), fill=COLORS.slate)
    return page


def route_strip(scenario):
    labels = route_labels(scenario)
    width = 470
    colors = authentic.hexes()
    drawing = Drawing(width, 46)
    step = width / len(labels)
    font_name = authentic.register_fonts()["mono_bold"]
    line = HexColor(colors["navy"])
    drawing.add(Line(8, 26, width - 8, 26, strokeColor=line, strokeWidth=1))
    for index, label in enumerate(labels):
        x = index * step
        fill = line if label == HOME else HexColor(colors["paper"])
        ink = HexColor(colors["paper"]) if label == HOME else line
        drawing.add(Rect(x, 15, step - 8, 22, fillColor=fill, strokeColor=line,
                         rx=4, ry=4, strokeWidth=1))
        drawing.add(String(x + (step - 8) / 2, 24, label.upper(), fontName=font_name,
                           fontSize=7.6, fillColor=ink, textAnchor="middle"))
    return drawing


def write_pdf(path, title, subtitle, sections):
    doc = authentic.make_doc(str(path), "SortieStarter / Proud Phantom", "Group Series", f"CONTENT {VERSION}")
    doc.invariant = 1
    style = authentic.styles()
    story = [Paragraph(escape(title), style["title"]), Paragraph(escape(subtitle), style["sub"])]
    for heading, paragraphs in sections:
        story.append(Paragraph(escape(heading), style["h1"]))
        story.append(authentic.section_rule())
        for item in paragraphs:
            story.append(Paragraph(escape(item), style["p"]) if isinstance(item, str) else item)
    for caption, url in HISTORICAL_SOURCES:
        story.append(Paragraph(f'<link href="{escape(url)}">{escape(caption)}</link>', style["small"]))
    doc.build(story)


def write_brief(scenario, path):
    write_pdf(
        path, f"Night {scenario.number} · {scenario.title}",
        f"{scenario.date} · {scenario.clock} local · {scenario.start_label} · {HOME}",
        [
            ("Crew and requirements", ["Heatblur F-4E Phantom II and DCS Sinai. Host or join a DCS multiplayer session.",
                                       join_text(), f"Flight common on channel 1: {RADIO:.3f} MHz AM."]),
            ("Brief together", [scenario.premise, scenario.briefing_task]),
            ("Fly the exercise", [route_strip(scenario), title_and_route(scenario),
                                  "Each jet receives a cue when it records its next checkpoint. If a cue is missing, "
                                  "check the sequence on the F10 map and revisit the missed checkpoint."]),
            ("Finish and debrief", [
                "After landing, find HOME APRON on the DCS F10 map and stop inside the marked area. "
                "Each jet gets a stop cue. A shared message marks completion after both stops.",
                scenario.debrief_prompt,
            ]),
            ("Historical setting", [scenario.setting + ".", HISTORY, ADAPTATION]),
        ],
    )


def series_guide(path):
    docs = Paragraph(
        '<link href="https://www.digitalkneeboardsimulator.com/manual/designs">DKS Designs manual</link>'
        ' · <link href="https://www.digitalkneeboardsimulator.com/manual/changelog">DKS package import notes</link>',
        authentic.styles()["small"],
    )
    write_pdf(path, TITLE, "Three independent multiplayer flights · F-4E · Sinai", [
        ("Choose an evening", [
            f"{n.number}. {n.title} ({n.date}) — {n.premise}" for n in SORTIES
        ]),
        ("Download and host", [
            "Choose any night and download its .miz and briefing PDF. Use Edit mission settings in the Library to download a weather variant with the same exercise.",
            "Place that .miz in the host’s DCS profile Missions folder. Choose Multiplayer → New Server and open the file. All players need Heatblur F-4E and Sinai.",
            join_text(),
        ]),
        ("Plan both flights in DKS", [
            "Use the same .miz you’ll host. In your wing’s DKS design, choose Mission → Import MIZ and select Dodge or Springfield. A design imports one selected flight.",
            "From that design’s menu, use Organize → Convert to Package. Choose Add Flight → From Miz and select the other flight from the same file. Check the map, route and radios before assigning pilots and WSOs.",
            docs,
        ]),
        ("Finish or replay", [
            "Follow the cues in order and stop each jet inside HOME APRON on the DCS F10 map. After the shared completion message, use the debrief prompts in the brief. Restart the mission to reset the exercise.",
        ]),
        ("The record and the simulation", [HISTORY, ADAPTATION]),
    ])


def write_zip(members):
    raw = BytesIO()
    with ZipFile(raw, "w", ZIP_DEFLATED) as archive:
        for filename, content in sorted(members.items()):
            item = ZipInfo(filename, date_time=(1980, 1, 1, 0, 0, 0))
            item.compress_type = ZIP_DEFLATED
            archive.writestr(item, content)
    return raw.getvalue()


def assemble(directory):
    files = {}
    syllabus = []
    for scenario in SORTIES:
        mission_path = directory / "part.miz"
        mission_path.unlink(missing_ok=True)
        recipe, card = build_mission(scenario, mission_path)
        mission = f"missions/{scenario.stem}.miz"
        brief = f"briefs/{scenario.stem}.pdf"
        kneeboard_path = f"kneeboards/{scenario.stem}.png"
        pdf = directory / "part.pdf"
        write_brief(scenario, pdf)
        files.update({mission: mission_path.read_bytes(), brief: pdf.read_bytes(),
                      kneeboard_path: card})
        syllabus.append({
            "n": scenario.number, "id": scenario.id, "label": scenario.title,
            "premise": scenario.premise, "scenario_date": scenario.date,
            "context_label": scenario.setting, "builder_recipe": recipe,
            "exercise_settings": list(EXERCISE_SETTINGS),
            "files": {"mission": mission, "brief": brief, "kneeboard": kneeboard_path},
        })
    guide = directory / "guide.pdf"
    series_guide(guide)
    files["guide/proud-phantom-group-guide.pdf"] = guide.read_bytes()
    manifest = packfmt.normalize({
        "format": packfmt.FORMAT,
        "id": PACK_ID, "label": TITLE, "version": VERSION, "author": "SimTeam / SortieStarter",
        "requires": {"terrains": ["sinai"], "terrain_names": ["Sinai"], "modules": ["F-4E"]},
        "built_with": {"app": __version__, "generated": True, "spec": "scripts/build_proud_phantom_groups.py"},
        "library": {
            "role": "historic", "threat": 1, "players": "MP", "sequence": True, "featured": True,
            "maps": ["sinai"], "eras": ["coldwar"], "operation": "Proud Phantom",
            "unit": "347th Tactical Fighter Wing", "base": HOME,
            "premise": "Fly three independent, unarmed F-4E group missions at Cairo West in 1980. "
                       "Two pilots fly separate jets, with a human WSO or JESTER in each rear seat.",
            "verification": {"dcs": "pending", "dks": "import_verified"},
        },
        "historical_context": {"coldwar": {"sinai": {
            "classification": "historically_inspired_adaptation", "label": "Historically inspired adaptation",
            "notes": [HISTORY, ADAPTATION, "July 10 and October 3 anchor the deployment. The middle date is representative."],
            "sources": [url for _, url in HISTORICAL_SOURCES],
        }}},
        "syllabus": syllabus, "docs": {"guide": "guide/proud-phantom-group-guide.pdf"},
    }, PACK_ID, files)
    return write_zip({"pack.json": packfmt.dumps(manifest).encode("utf-8"), **files})


def require(predicate, detail):
    if not predicate:
        raise ValueError(detail)


def verify_progress(scenario, native, groups):
    rules = list(native["trigrules"].values())
    zones = {item["name"]: item["zoneId"] for item in native["triggers"]["zones"].values()}
    count = len(scenario.checkpoints)
    require(len(rules) == 2 * (count + 1) + 1, f"{scenario.id}: native progress rules")
    for index, group in enumerate(groups, 1):
        start = (index - 1) * (count + 1)
        uid = group["units"][1]["unitId"]
        for i, checkpoint in enumerate(scenario.checkpoints, 1):
            rule = rules[start + i - 1]
            conditions = {item["predicate"]: item for item in rule["rules"].values()}
            observed = conditions["c_unit_in_zone"]
            require(observed["unit"] == uid and observed["zone"] == zones[checkpoint.name],
                    f"{scenario.id}: progress checks wrong aircraft or checkpoint")
            previous = conditions.get("c_flag_is_true")
            expected = index * 10 + i - 1 if i > 1 else None
            require((previous or {}).get("flag") == expected, f"{scenario.id}: missing ordered checkpoint")
            require(rule["actions"][1]["flag"] == index * 10 + i, f"{scenario.id}: wrong progress flag")
            cue = rule["actions"][2]
            require(cue["predicate"] == "a_out_text_delay_g" and cue["group"] == group["groupId"],
                    f"{scenario.id}: checkpoint cue group")
        stop = {item["predicate"]: item for item in rules[start + count]["rules"].values()}
        require(stop["c_flag_is_true"]["flag"] == index * 10 + count, f"{scenario.id}: premature stop")
        require(stop["c_unit_in_zone"]["zone"] == zones["HOME APRON"], f"{scenario.id}: wrong apron")
        require(stop["c_unit_speed_lower"]["speedU"] == 2 and
                stop["c_unit_altitude_lower_AGL"]["altitude"] == 12, f"{scenario.id}: stop thresholds")
        actions = rules[start + count]["actions"]
        require(actions[1]["flag"] == index * 10 + 9, f"{scenario.id}: wrong stop flag")
        require(actions[2]["predicate"] == "a_out_text_delay_g" and actions[2]["group"] == group["groupId"],
                f"{scenario.id}: home stop cue group")
    ready = list(rules[-1]["rules"].values())
    require([(item["predicate"], item["flag"]) for item in ready] ==
            [("c_flag_is_true", 19), ("c_flag_is_true", 29)], f"{scenario.id}: wing finish dependencies")
    finish = rules[-1]["actions"][1]
    require(finish["predicate"] == "a_out_text_delay" and finish["seconds"] == 25,
            f"{scenario.id}: shared finish cue")


def verify(archive, path, directory):
    from missiongen import packs

    with patch.object(packs, "DATA_DIR", directory / "packs"):
        manifest = packs.install(archive, path.name)
        require(manifest["id"] == PACK_ID and manifest["version"] == VERSION, "Wrong pack identity")
        require(len(manifest["syllabus"]) == len(SORTIES), "Installer dropped a sortie")
        for scenario, entry in zip(SORTIES, manifest["syllabus"]):
            require(entry.get("exercise_settings") == list(EXERCISE_SETTINGS),
                    f"{scenario.id}: published exercise settings")
            recipe = entry["builder_recipe"]
            Recipe.from_dict(recipe)
            route_names = [item.name for item in scenario.checkpoints]
            require([point["name"] for point in recipe["waypoints"]] == route_names, f"{scenario.id}: Builder route")
            mission_path = packs.get_file(PACK_ID, entry["files"]["mission"])
            require(mission_path is not None, f"{scenario.id}: missing installed file")
            with ZipFile(mission_path) as native:
                require(native.testzip() is None, f"{scenario.id}: CRC")
                snapshot = lua.loads(native.read("mission").decode("utf-8"))["mission"]
                require(snapshot["theatre"] == "SinaiMap", f"{scenario.id}: native terrain")
                require(packfmt.mission_facts(mission_path.read_bytes())["date"] == scenario.date, f"{scenario.id}: native date")
                hour, minute = map(int, scenario.clock.split(":"))
                require(snapshot["start_time"] == hour * 3600 + minute * 60, f"{scenario.id}: local clock")
                require(not any(path.endswith(".lua") for path in native.namelist()), f"{scenario.id}: added Lua")
                require(native.read("KNEEBOARD/IMAGES/01_starter.png") ==
                        packs.get_file(PACK_ID, entry["files"]["kneeboard"]).read_bytes(), f"{scenario.id}: kneeboard bytes")
                groups = [
                    group for up in snapshot["coalition"]["blue"]["country"].values()
                    for group in up.get("plane", {}).get("group", {}).values()
                ]
                require(len(groups) == 2, f"{scenario.id}: expected two groups")
                slots = set()
                for group, name in zip(groups, CREW):
                    units = list(group["units"].values())
                    require(len(units) == 1, f"{scenario.id}: group aircraft count")
                    unit = units[0]
                    require(group["name"] == f"{name} 1-1", f"{scenario.id}: group name")
                    require(unit["skill"] == "Client" and unit["type"] == F_4E_45MC.id,
                            f"{scenario.id}: skill and exact aircraft ID")
                    slots.add(unit["parking"])
                    require(not unit["payload"]["pylons"] and unit["payload"]["gun"] == 0,
                            f"{scenario.id}: armed sortie")
                    require(group["frequency"] == RADIO, f"{scenario.id}: group frequency")
                    require(all(radio["channels"][1] == RADIO for radio in unit["Radio"].values()),
                            f"{scenario.id}: preset frequency")
                    points = list(group["route"]["points"].values())
                    require(points[0]["airdromeId"] == 18 and points[-1]["airdromeId"] == 18,
                            f"{scenario.id}: Cairo West departure and recovery")
                    expected_start = "TakeOffParking" if scenario.start == "cold" else "TakeOffParkingHot"
                    require(points[0]["type"] == expected_start and points[-1]["type"] == "Land",
                            f"{scenario.id}: start or recovery action")
                    require([item["name"] for item in points[1:-1]] == route_names,
                            f"{scenario.id}: waypoint names")
                    for native_point, recipe_point in zip(points[1:-1], recipe["waypoints"]):
                        require(native_point["alt"] == recipe_point["altitude"] and
                                abs(native_point["speed"] - recipe_point["speed"]) < 0.01,
                                f"{scenario.id}: Builder altitude or speed mismatch")
                require(len(slots) == 2, f"{scenario.id}: duplicate parking")
                verify_progress(scenario, snapshot, groups)
            require(packs.get_file(PACK_ID, entry["files"]["brief"]).read_bytes().startswith(b"%PDF"),
                    f"{scenario.id}: missing brief")
            print(f"{scenario.stem}: native mission, briefing, kneeboard and Builder seed verified")
    return manifest["digest"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "content/releases" / f"{PACK_ID}-{VERSION}.sspack")
    parser.add_argument("--check-only", action="store_true", help="Verify an already built archive")
    args = parser.parse_args()
    with TemporaryDirectory() as scratch:
        directory = Path(scratch)
        data = args.out.read_bytes() if args.check_only else assemble(directory)
        digest = verify(data, args.out, directory)
    if not args.check_only:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_bytes(data)
    print(f"Pack digest: {digest}; archive sha256: {sha256(data).hexdigest()}")


if __name__ == "__main__":
    main()
