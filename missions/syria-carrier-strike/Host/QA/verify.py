"""Offline verification for the three pinned v0.6.1 missions. Requires Python 3.9+ and LuaJIT."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

here = Path(__file__).resolve().parent
root = here.parent.parent
pins = {'Syria-Carrier-Strike-0.6.1-Duo.miz': '63e4c269e188415ca7deaa5e4c253242fc01a88bcc458cefdab780d224d2a48e',
 'Syria-Carrier-Strike-0.6.1-Solo.miz': 'f9b4e2ce1c52e9e00ed88518f9ba09242fbc323fb146a49be60daacf397e5132',
 'Syria-Carrier-Strike-0.6.1.miz': '1afe8c7cedae7e4c0b0683a015399acbb45d079963918e6fe40e26a8dda8de1b',
 'autoqa.lua': 'c98e01f5c4e74eb8b82afd4d150a5547eab5a34b11f79ade0e7a682264727430',
 'dcs_stub.lua': 'fc65a9fbaace8fabbd01fa924e5d5f2ab00e8c295106ef8fc2e7e9ba13b352c6',
 'extra.lua': '55b1cdb899fa31066c08275f8e2b77f19a126fdfe62349797552646097c8b699',
 'new-ids.txt': '0801129813c4cc4900d605fa7708c40e9e68b6b1ce41bfafc30d2e59c7c7f32d',
 'pace_check.lua': '7b3447d167035bc5928bf3f01d0b9791f77405634515e3dc5ae725096f0f4060',
 'run.lua': '52dce8b7f6f723e01c7e1fc36e43cf9e328dd2c9335f28da419a9721cbc31e8e'}


def pinned(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != pins[path.name]:
        raise SystemExit(f'{path.name} differs from the published build')
    return data


def verify(work):
    for i, suffix in enumerate(('-Solo', '-Duo', ''), start=1):
        mission = root / f'Syria-Carrier-Strike-0.6.1{suffix}.miz'
        with zipfile.ZipFile(io.BytesIO(pinned(mission))) as z:
            if z.testzip() is not None:
                raise SystemExit('Bad mission ZIP')
            (work / f'seats{i}.lua').write_bytes(z.read('mission'))
            for member, name in [('Uzi.lua', 'runlogic.lua'), ('mapResource', 'resources.lua')]:
                data = z.read('l10n/DEFAULT/' + member)
                path = work / name
                if path.exists() and path.read_bytes() != data:
                    raise SystemExit(f'Mismatched {member}')
                path.write_bytes(data)
            for member in z.namelist():
                if member.endswith('.ogg'):
                    path = root / 'Host' / 'Audio' / 'ogg' / Path(member).name
                    if z.read(member) != path.read_bytes():
                        raise SystemExit(f'Mismatched recording {member}')
            if i == 3:
                (work / 'runmission.lua').write_bytes(z.read('mission'))
                files = sorted(n for n in z.namelist() if n.endswith('.ogg'))
                (work / 'audio.txt').write_text('\n'.join(files) + '\n')
    for name in ('run.lua', 'dcs_stub.lua', 'new-ids.txt', 'extra.lua'):
        (work / name).write_bytes(pinned(here / name))
    (work / 'autoqa.lua').write_bytes(pinned(here / 'autoqa.lua') + b'\n' + pinned(here / 'pace_check.lua'))
    for name, count in [('run.lua', 39), ('autoqa.lua', 53), ('extra.lua', 20)]:
        result = subprocess.run(['luajit', name], cwd=work, timeout=90, check=True,
                                stdout=subprocess.PIPE, env=dict(PATH=os.environ['PATH'], LUA_PATH='./?.lua'))
        lines = result.stdout.splitlines()
        if name == 'extra.lua':
            lines = lines[-count:]
        if sum(line.startswith(b'PASS') for line in lines) != count:
            raise SystemExit(f'Unexpected result in {name}')
        print(f'{name} passed {count} checks')
        if name == 'autoqa.lua':
            for log in ('traces.json', 'tracks.json'):
                data = json.loads((work / log).read_bytes())
                if len(data) != 19 or data != json.loads((here / log).read_bytes()):
                    raise SystemExit(f'Unexpected replay difference in {log}')
            print('All 19 simulated event logs and tracks matched.')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder))
