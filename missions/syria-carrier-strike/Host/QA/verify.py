"""Run against the exact release only. Python 3.9+ and LuaJIT. No DCS or network needed."""
import hashlib, json, os, subprocess, tempfile, zipfile
from pathlib import Path
root = Path(__file__).resolve().parent
manifest = {'Syria-Carrier-Strike-0.4.0.miz': 'ced7d24abb6eada68c1a5b4c748fd906352b7507d0df1782e598355861f6693f', 'autoqa.lua': '8e36dbc80355da39860013e103dffbf3be1b288a7adc3e5c35dde99abd3b5830', 'dcs_stub.lua': '66bd481cd6d9c8d996d35cb55b053bb0a5484356461925a6a74512a312b8d9d8', 'run.lua': '674abfd43d046a39c3e59e438141e396839c25b8550879c66b0b9c3df0ddf748'}
mission = root.parent.parent / 'Syria-Carrier-Strike-0.4.0.miz'
def pinned(filename):
    data = filename.read_bytes()
    if hashlib.sha256(data).hexdigest() != manifest[filename.name]:
        raise SystemExit(f'{filename.name} differs from the reviewed build. Stopped.')
    return data
def verify():
    import io
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder)
        with zipfile.ZipFile(io.BytesIO(pinned(mission))) as z:
            if z.testzip() is not None:
                raise SystemExit("Bad archive")
            for name, out in (('mission','runmission.lua'),('l10n/DEFAULT/Uzi.lua','runlogic.lua'),('l10n/DEFAULT/mapResource','resources.lua')):
                (base / out).write_bytes(z.read(name))
            assets = sorted(n for n in z.namelist() if n.endswith('.ogg'))
            (base / 'audio.txt').write_bytes(('\n'.join(assets)+'\n').encode('utf-8'))
        for name in ('run.lua','autoqa.lua','dcs_stub.lua'):
            (base / name).write_bytes(pinned(root / name))
        count = 0
        for name in ('run.lua','autoqa.lua'):
            t = subprocess.run(['luajit',name],cwd=base,timeout=90,check=True,
                stdout=subprocess.PIPE,env=dict(PATH=os.environ['PATH'],LUA_PATH='./?.lua'))
            count += sum(x.startswith(b'PASS ') for x in t.stdout.splitlines())
        if count != 66:
            raise SystemExit(f'Only {count} checks completed')
        for name in ('traces.json','tracks.json'):
            data = json.loads((base/name).read_bytes())
            if len(data)!=10 or data!=json.loads((root/name).read_bytes()):
                raise SystemExit(f'Unexpected replay difference in {name}')
        print(f'{count} checks passed. All ten event logs and flight tracks matched the archived runs.')
if __name__=='__main__':
    verify()
