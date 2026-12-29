"""Read native DCS literal tables. Insert only new keyed fields, leaving authored Lua untouched."""
from io import BytesIO
import math
import re
import stat
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from dcs import lua

MIB = 1024 ** 2
LIMIT = 32 * MIB


class InvalidMission(ValueError):
    pass


def archive(raw):
    if len(raw) > LIMIT:
        raise InvalidMission("Choose a mission up to 32 MiB.")
    z = ZipFile(BytesIO(raw))
    files = z.infolist()
    if len(files) > 2048 or sum(f.file_size for f in files) > 96 * MIB:
        raise InvalidMission("Archive exceeds 2,048 files or 96 MiB unpacked.")
    seen = set()
    for f in files:
        name = f.filename.replace('\\', '/')
        if (name.casefold() in seen or name.startswith('/') or ':' in name
                or '..' in name.split('/') or f.orig_filename != f.filename
                or stat.S_ISLNK(f.external_attr >> 16) or f.flag_bits & 1
                or f.compress_type not in (ZIP_STORED, ZIP_DEFLATED)):
            raise InvalidMission("Unsupported or unsafe archive entry. Re-save in the Mission Editor.")
        seen.add(name.casefold())
    if 'mission' not in z.namelist() or z.getinfo('mission').file_size > 8 * MIB:
        raise InvalidMission("Expected a .miz with a mission table up to 8 MiB.")
    return z


def copy_archive(z, mission):
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED, compresslevel=2) as dest:
        dest.comment = z.comment
        for f in z.infolist():
            dest.writestr(f.filename, mission if f.filename == 'mission' else z.read(f))
    return output.getvalue()


# Only the literal subset written by DCS. No interpreter, globals or expression evaluation.
_SKIP = re.compile(r'(?:\s+|--[^\r\n]*)*')
_TOKEN = re.compile(r'''"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|[A-Za-z_]\w*|[-+]?(?:\d+\.?\d*|\.\d+)(?:[Ee][-+]?\d+)?|[][{}=,;]''', re.S)


class Table(dict):
    def __init__(self, offset):
        super().__init__()
        self.offset = offset
        self.added = {}

    def insert(self, key, value):
        if key in self:
            raise InvalidMission("Existing mission data would be overwritten.")
        self.added[key] = self[key] = value


class Document:
    def __init__(self, text):
        self.text = text
        self.pos = int(text.startswith('\ufeff'))
        self.tables = []
        self.count = 0
        self.take('mission')
        self.take('=')
        self.mission = self.table(0)
        if self.peek() == ';':
            self.take(';')
        if self.peek():
            raise InvalidMission("Expected a single mission table.")

    def peek(self):
        self.pos = _SKIP.match(self.text, self.pos).end()
        return self.text[self.pos:self.pos+1]

    def take(self, expected=None):
        self.peek()
        match = _TOKEN.match(self.text, self.pos)
        if not match or (expected and expected != match[0]):
            raise InvalidMission("Unsupported mission syntax. Re-save in the Mission Editor.")
        self.pos = match.end()
        return match[0]

    def scalar(self):
        token = self.take()
        if token[0] in ('"', "'"):
            # Keep escapes opaque. Only ordinary labels are read for matching.
            return token[1:-1]
        if token in ('true', 'false', 'nil'):
            return {'true': True, 'false': False, 'nil': None}[token]
        value = int(token) if token.lstrip('+-').isdigit() else float(token)
        if not math.isfinite(value):
            raise InvalidMission("Invalid number in the mission.")
        return value

    def table(self, depth):
        if depth > 64:
            raise InvalidMission("Mission tables are too deeply nested.")
        self.take('{')
        t = Table(self.pos)
        self.tables.append(t)
        while self.peek() != '}':
            self.count += 1
            if self.count > 250000:
                raise InvalidMission("Mission exceeds 250,000 fields.")
            if self.peek() == '[':
                self.take('[')
                key = self.scalar()
                self.take(']')
            else:
                key = self.take()
                if not key.isidentifier():
                    raise InvalidMission("Expected keyed DCS table entries.")
            self.take('=')
            if key in t or type(key) not in (str, int):
                raise InvalidMission("Duplicate or unsupported mission key.")
            t[key] = self.table(depth+1) if self.peek() == '{' else self.scalar()
            if self.peek() != '}':
                if self.take() not in (',', ';'):
                    raise InvalidMission("Expected a table separator.")
        self.take('}')
        return t

    def render(self):
        chunks = []
        start = 0
        for t in self.tables:
            if t.added:
                chunks.extend([self.text[start:t.offset], '\n', lua.dumps(t.added)[1:-1], ',\n'])
                start = t.offset
        chunks.append(self.text[start:])
        return ''.join(chunks).encode()
