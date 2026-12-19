"""Repair the in-game briefing in a trusted, previously published exercise.

Keep native mission bytes, dictionary identifiers and authored text intact.
No re-generation or re-serialization of the Lua dictionary is needed.
"""
from io import BytesIO
import re
from zipfile import ZipFile

_DICTIONARY = "l10n/DEFAULT/dictionary"
_LEGACY = (
    "This is a STARTER, not a scripted mission: the theater is dressed, air",
    "defenses are up, and tanker/AWACS are on station - but there are NO",
    "objectives, tasking or waypoints (no A/A, A/G, SEAD packages). Take off",
    "and free-fly, or open it in the Mission Editor and build your mission on top.",
    "",
    "",
)
_AIR = re.compile(
    r">> YOUR FLIGHT: ([^\r\n]+?) at ([^\r\n]+?), air start\. "
    r"It's parked and ready — click Fly, or find it in the Mission Editor\."
)


def repair_briefing(miz_bytes: bytes) -> bytes:
    """Remove the known false disclaimer, leaving unrelated briefs untouched."""
    with ZipFile(BytesIO(miz_bytes)) as src:
        if _DICTIONARY not in src.namelist():
            return miz_bytes
        raw = src.read(_DICTIONARY)
        if b"This is a STARTER," not in raw:
            return miz_bytes
        text = raw.decode("utf-8")
        for newline in ("\n", "\r\n"):
            text = text.replace(("\\" + newline).join(_LEGACY), "")
        if "This is a STARTER," in text:
            raise ValueError("Unrecognized starter paragraph. Review before publishing.")
        text, count = _AIR.subn(r">> YOUR FLIGHT: \1, airborne. Home field is \2.", text)
        if count:
            text = re.sub(r"(Altimeter \(QNH\): [^\r\n]*?) - set it before you taxi\.", r"\1", text)
        output = BytesIO()
        with ZipFile(output, "w") as dst:
            dst.comment = src.comment
            for info in src.infolist():
                dst.writestr(info, text.encode("utf-8") if info.filename == _DICTIONARY else src.read(info))
        return output.getvalue()
