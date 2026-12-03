"""Bounded edits of authored .miz archives. Never rebuild or execute a mission."""

from copy import copy
from io import BytesIO
import re
from typing import Literal
from zipfile import BadZipFile, ZipFile

from dcs.cloud_presets import Clouds
from dcs import lua


WeatherChoice = Literal["original", "clear", "scattered", "overcast"]
MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
_MAX_EXPANDED_BYTES = 64 * 1024 * 1024
_MAX_MISSION_BYTES = 8 * 1024 * 1024
_CLOUD_PRESETS = {
    "scattered": (Clouds.LightScattered1.value, 2500),
    "overcast": (Clouds.Overcast2.value, 1800),
}
_MISSION_TABLE = re.compile(rb"\A(?:\xef\xbb\xbf)?\s*mission\s*=\s*\{")
# Consume strings and comments whole so their braces or field-like text cannot
# be mistaken for the structure of the native data table.
_TABLE_SYNTAX = re.compile(
    rb'(?P<comment>--\[(?P<comment_level>=*)\[.*?\](?P=comment_level)\]|--[^\r\n]*)'
    rb'|(?P<long_string>\[(?P<string_level>=*)\[.*?\](?P=string_level)\])'
    rb'|(?P<member>\[\s*"(?P<name>[a-z_]+)"\s*\]\s*=\s*\{)'
    rb'|(?P<string>"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')'
    rb'|(?P<brace>[{}])',
    re.DOTALL,
)


class ExerciseEditError(ValueError):
    """The original archive cannot safely be edited with this setting."""


def _member_span(data: bytes, start: int, end: int, name: bytes) -> tuple[int, int]:
    """Find the exact source span of a direct child table."""
    depth = 0
    child_start = None
    result = None
    for token in _TABLE_SYNTAX.finditer(data, start, end):
        if token.lastgroup == "member":
            if depth == 1 and token.group("name") == name:
                if result is not None:
                    raise ExerciseEditError("The mission has an ambiguous weather table.")
                child_start = token.end() - 1
            depth += 1
        elif token.group("brace") == b"{":
            depth += 1
        elif token.group("brace") == b"}":
            depth -= 1
            if depth == 1 and child_start is not None:
                result = child_start, token.end()
                child_start = None
            if depth == 0:
                break
    if result is None or depth != 0:
        raise ExerciseEditError("The mission does not have a supported weather table.")
    return result


def _cloud_span(data: bytes) -> tuple[int, int]:
    mission = _MISSION_TABLE.match(data)
    if not mission:
        raise ExerciseEditError("The mission is not a supported DCS data table.")
    start, end = _member_span(data, mission.end() - 1, len(data), b"weather")
    clouds = _member_span(data, start, end, b"clouds")
    try:
        weather = lua.loads("weather=" + data[start:end].decode("utf-8"))["weather"]
    except (UnicodeError, SyntaxError, ValueError, KeyError, RecursionError) as error:
        raise ExerciseEditError("The mission does not have a supported weather table.") from error
    if weather.get("atmosphere_type") != 0:
        raise ExerciseEditError("Cloud cover can only be edited for static weather.")
    return clouds


def _mission_member(archive: ZipFile) -> bytes:
    entries = archive.infolist()
    if sum(entry.file_size for entry in entries) > _MAX_EXPANDED_BYTES:
        raise ExerciseEditError("This mission exceeds the size limit for editing.")
    missions = [entry for entry in entries if entry.filename == "mission"]
    if len(missions) != 1 or missions[0].file_size > _MAX_MISSION_BYTES:
        raise ExerciseEditError("The archive needs one supported DCS mission table.")
    return archive.read(missions[0])


def _cloud_data(weather: WeatherChoice) -> bytes:
    values = {"base": 300, "density": 0, "thickness": 200, "iprecptns": 0}
    if weather in _CLOUD_PRESETS:
        preset, base = _CLOUD_PRESETS[weather]
        values.update(preset=preset.name, base=max(preset.min_base, min(base, preset.max_base)))
    return lua.dumps(values).encode("utf-8")


def validate_weather_source(miz: bytes) -> None:
    """Reject mismatched author opt-ins before they appear in the Library."""
    _change_clouds(miz, None)


def edit_weather(miz: bytes, weather: WeatherChoice) -> bytes:
    """Return deterministic variant bytes while keeping all non-cloud data."""
    if weather == "original":
        return miz
    return _change_clouds(miz, _cloud_data(weather))


def _change_clouds(miz: bytes, replacement: bytes | None) -> bytes:
    if len(miz) > MAX_ARCHIVE_BYTES:
        raise ExerciseEditError("This mission exceeds the size limit for editing.")
    try:
        with ZipFile(BytesIO(miz)) as source:
            mission = _mission_member(source)
            start, end = _cloud_span(mission)
            if replacement is None:
                return miz
            changed = mission[:start] + replacement + mission[end:]
            if changed == mission:
                return miz
            buffer = BytesIO()
            with ZipFile(buffer, "w") as output:
                output.comment = source.comment
                for info in source.infolist():
                    data = changed if info.filename == "mission" else source.read(info)
                    output.writestr(copy(info), data)
            return buffer.getvalue()
    except (BadZipFile, OSError, RuntimeError, NotImplementedError) as error:
        raise ExerciseEditError("The mission is not a readable DCS archive.") from error
