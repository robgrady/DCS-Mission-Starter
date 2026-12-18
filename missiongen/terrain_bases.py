"""Optional, version-pinned terrain foundations. No upload or script execution."""
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED

from dcs import lua
from .recipe import RecipeError

AUTHOR = 'Dark_S3ntry'
TRAINING = 's3ntry-falklands-v2-training'
# A complete environment owns these switches. Shared with the browser so a
# training flight cannot add a second tanker pair or change the ATIS weather.
TRAINING_SETTINGS = dict(
    map='falklands', era='modern', mission_kind='training', start='air',
    home_airbase='Mount Pleasant', coalition='blue', weather='scattered',
    time_of_day='day', mission_date='2026-10-11', start_time='14:50',
    bb_dressing=False, bb_sams=False, bb_tanker=False, bb_awacs=False,
    bb_ambient=False, bb_branding=False, bb_carrier=False, bb_pattern=False,
    bb_farps=False, bb_targets=False, bb_range=False, bb_route=False,
    bb_historical_airspace=False, bb_navpoints=False, bb_bfm=False,
    threat_intensity=1, timing_anchor='takeoff', timing_coach=False,
    timing_package=False, coach_gates=False, check_ride=False,
    template=None, formation=None, cq_ride=None, separate_client_groups=False,
)

@dataclass(frozen=True)
class Base:
    theatre: str
    file: str
    digest: str
    edition: str = 'v2'

    @property
    def key(self):
        return f's3ntry-{self.theatre.lower()}-{self.edition}'

BASES = {
    'afghanistan': Base('Afghanistan', 'S3ntry_Afghanistan_Airspace_v2.miz',
        'ce738abaec6d25c844d04014eab63b42d4363daa86d9320dbebdb14d6e50b51c'),
    'nevada': Base('Nevada', 'S3ntry_NTTR_Airspace_v2.miz',
        '59ad6a3594ff335e0602c277e78a660bcccc2966fa5a5f8008954bbce27cffa8'),
    'persiangulf': Base('PersianGulf', 'S3ntry_PersianGulf_Airspace_v2.miz',
        '6017e09a75bcc65b3e19b79d99988f6e5255f7332b3db98c33d59c53a9ea844d'),
    'sinai': Base('SinaiMap', 'S3ntry_Sinai_Airspace_v2.3.miz',
        '6b3e66253cc0d16c6284f8077ca1b532daa03ae10f4cbb43c47537436bc20ade', 'v2.3'),
    'falklands': Base('Falklands', 'S3ntry_Falklands_v2.miz',
        'bb2e5b448724588a255de9332079c7f466602faa4935524e0a8f35d25e3c57ae'),
}


def _read(base):
    folder = os.environ.get('SORTIE_TERRAIN_DIR')
    # Hosted deployments explicitly opt in. Each Fly volume has its own
    # private copy and each generation checks the same pinned file as discovery.
    hosted = bool(os.environ.get('FLY_APP_NAME'))
    if folder and (not hosted or os.environ.get('SORTIE_HOSTED_TEMPLATES') == '1'):
        path = Path(folder) / base.file
        try:
            if not path.is_symlink() and path.is_file() and path.stat().st_size <= 6_000_000:
                raw = path.read_bytes()
                if sha256(raw).hexdigest() == base.digest:
                    return raw
        except OSError:
            pass
    raise RecipeError(f'The {AUTHOR} template is missing or changed. '
                      f'Restore {base.file} or choose Standard map.')


def catalog():
    available = {}
    for key, base in BASES.items():
        try:
            _read(base)
        except RecipeError:
            continue
        entry = dict(id=base.key, edition=base.edition, author=AUTHOR)
        if key == 'falklands':
            entry.update(training=TRAINING, settings=TRAINING_SETTINGS)
        available[key] = entry
    return available


def validate(r):
    base = BASES.get(r.map)
    allowed = {base.key, base.key + '-chart', base.key + '-nav'} if base else set()
    if r.map == 'falklands':
        allowed.add(TRAINING)
    if r.terrain_base not in allowed:
        raise RecipeError('terrain_base must match the selected map and installed edition.')
    if r.terrain_base == TRAINING:
        for field, expected in TRAINING_SETTINGS.items():
            if getattr(r, field) != expected:
                raise RecipeError(f'Falklands training requires {field}={expected}. '
                                  'Choose the reference map to customize the environment.')
        if r.corridors or set(r.comms or {}) - {'flight_common', 'tactical'}:
            raise RecipeError('Falklands training has fixed services. Use only Flight and Tactical overrides.')
    _read(base)


@lru_cache(maxsize=5)
def _parse(base, raw):
    # Cache only verified, read-only source data. Never reuse a mutable world.
    with ZipFile(BytesIO(raw)) as archive:
        mission = lua.loads(archive.read('mission').decode())['mission']
    if mission['theatre'] != base.theatre:
        raise RecipeError('The template theatre does not match the terrain.')
    return mission


def _common(mission):
    return next(layer for layer in mission['drawings']['layers'].values()
                if layer['name'] == 'Common')


def _ordered(table):
    return [table[i] for i in sorted(table)]


def _numbered(items):
    return dict(enumerate(items, 1))


def _references(source, mission, r, stats):
    if not r.terrain_base.endswith('-nav'):
        own = _common(mission)
        additions = _ordered(_common(source)['objects'])
        # Keep the native dated warning and its geometry together.
        if 'groom_box' in stats.get('historical_airspace', ()):
            additions = [o for o in additions if '-R-4808N-' not in o['name']]
        if r.map == 'falklands':
            # Do not promise template-only tankers, radar or fuel in chart mode.
            additions = [o for o in additions if not any(
                tag in o['name'] for tag in ('-AAR-', '-REFUEL-', '-RRH-'))]
        existing = _ordered(own['objects'])
        reserved = {o.get('name') for o in existing}
        if any(o['name'] in reserved for o in additions):
            raise RecipeError('A map drawing name already exists. Choose Standard map.')
        own['objects'] = _numbered(additions + existing)
        stats['base_drawings'] = len(additions)
    if not r.terrain_base.endswith('-chart'):
        blue = mission['coalition']['blue']
        existing = _ordered(blue.get('nav_points', {}))
        new = _ordered(source['coalition']['blue']['nav_points'])
        for field in ('id', 'callsign'):
            if {p[field] for p in existing} & {p[field] for p in new}:
                raise RecipeError('Conflicting Blue navigation identifiers. Choose Airspace only.')
        blue['nav_points'] = _numbered(existing + new)
        stats['base_nav_points'] = len(new)


def briefing(r):
    base = BASES[r.map]
    if r.terrain_base == TRAINING:
        return [f'Falklands Peacetime Training {base.edition} by {AUTHOR}',
                '11 Oct 2026 at 14:50 local. Mount Pleasant ATIS and Second Creek Range use embedded Lua.',
                'F10 > Map Drawings controls aerodrome and airspace labels.',
                'ATIS 128.550 AM | Tower 250.800 / 133.350 | TACAN 59X',
                'Texaco 268.950 AM 98X | Arco 296.400 AM 79X | Both FL250',
                'Second Creek instructor 271.800 AM | Range Control 286.550 AM']
    label = ('Blue navigation points' if r.terrain_base.endswith('-nav') else
             'F10 airspace' if r.terrain_base.endswith('-chart') else
             'F10 airspace and Blue navigation points')
    lines = [f'{label} by {AUTHOR} ({base.edition}).',
              'Modern references for simulation only. Historical boundaries and assigned routes take priority.']
    if r.map in ('afghanistan', 'persiangulf', 'sinai') and not r.terrain_base.endswith('-nav'):
        lines.append('Airspace sources include openAIP (openaip.net), CC BY-NC 4.0.')
    return lines


def apply_base(r, path, stats):
    """Overlay after PyDCS save to preserve the editor's native drawing schema."""
    base = BASES[r.map]
    raw = _read(base)
    source = _parse(base, raw)
    path = Path(path)
    with ZipFile(path) as generated:
        mission = lua.loads(generated.read('mission').decode())['mission']
        if mission['theatre'] != source['theatre']:
            raise RecipeError('Generated mission does not match the selected terrain base.')
        members = {name: generated.read(name) for name in generated.namelist() if name != 'mission'}
    if r.terrain_base == TRAINING:
        from .falklands_training import add_flight
        mission, members = add_flight(source, raw, mission, members, r)
        stats.update(base_drawings=len(_common(source)['objects']),
                     base_nav_points=len(source['coalition']['blue']['nav_points']))
    else:
        _references(source, mission, r, stats)
    members['mission'] = lua.dumps(mission, 'mission', indent=1).encode()
    members.setdefault('theatre', base.theatre.encode())
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        dest = Path(tmp.name)
    try:
        with ZipFile(dest, 'w', ZIP_DEFLATED) as out:
            for name, data in members.items():
                out.writestr(name, data)
        os.replace(dest, path)
    finally:
        dest.unlink(missing_ok=True)
