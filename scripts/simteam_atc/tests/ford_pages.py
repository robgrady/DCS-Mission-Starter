"""Compare the Nellis package to the released MIZ without executing mission Lua."""
from pathlib import Path
from zipfile import ZipFile

package = Path(__file__).resolve().parents[3] / 'missions' / 'nttr-red-flag-83-1'
mission = package / 'NTTR-Red-Flag-83-1-Lancer-Ford-1.8.0.miz'
assets = {}
for folder, aircraft, count in [('.', 'F-4E-45MC', 7), ('Ford', 'F-14BU', 9)]:
    pages = sorted((package / 'kneeboards' / folder).glob('*.png'))
    if [p.name.split('_')[0] for p in pages] != [f'{i:02d}' for i in range(1, count + 1)]:
        raise SystemExit(f'Check {aircraft} page count and sequence')
    for page in pages:
        assets[f'KNEEBOARD/{aircraft}/IMAGES/{page.name}'] = page

with ZipFile(mission) as archive:
    actual = [n for n in archive.namelist() if n.startswith('KNEEBOARD/') and not n.endswith('/')]
    if sorted(actual) != sorted(assets):
        raise SystemExit('Missing, unexpected or duplicate kneeboard entries')
    for path, page in assets.items():
        if archive.read(path) != page.read_bytes():
            raise SystemExit(f'Export differs from {page.name}')
print('Matched all 16 aircraft-specific pages to the Nellis mission')
