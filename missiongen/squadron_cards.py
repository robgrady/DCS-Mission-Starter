"""One manifest and local clock for mission text, print, cockpit and workspace."""
from .timing import hhmmss, mmss
from .acnames import designation


def complete(plan, r, player, groups):
    native = [player.player_group, *groups]
    specs = [dict(start=r.start, home_airbase=r.home_airbase, aircraft=r.aircraft), *r.squadron['flights']]
    freqs = {}
    for row, group, spec in zip(plan['flights'], native, specs):
        aircraft = group.units[0]
        base = spec['home_airbase']
        base = player.home.name if base in ('home', None) else base
        frequency = round(group.frequency, 3)
        if frequency in freqs:
            plan['warnings'].append(f"{row['name']} and {freqs[frequency]} share {frequency:.3f} MHz. Confirm a shared net is intended.")
        freqs[frequency] = row['name']
        if group is not native[0] and row['clients']:
            from .saydo import type_bands
            bands = type_bands(aircraft.unit_type)
            if bands and not any(lo <= frequency <= hi for lo, hi in bands):
                plan['warnings'].append(f"{row['name']}: check {frequency:.3f} MHz against this aircraft's radio bands.")
        spoken = getattr(aircraft, 'callsign_dict', None) or {}
        ident = str(spoken.get('name') or getattr(aircraft, 'callsign', '') or '')
        row.update(aircraft=aircraft.type, designation=designation(spec['aircraft'], aircraft.type), base=base, start_type=spec['start'],
                   frequency=frequency, radio_call=ident,
                   parking=[u.parking for u in group.units if getattr(u, 'parking', None) is not None],
                   livery=getattr(aircraft, 'livery_id', None))
    return plan


def clock(t):
    return '—' if t is None else hhmmss(t) + ('+1' if t >= 86400 else '')


def roster(plan):
    for f in plan['flights']:
        home = 'AIR' if f['start_type'] == 'air' else f['base']
        role = f['role'].upper() if f['role'] != 'open' else 'LEAD'
        radio = f" / {f['radio_call']}" if f.get('radio_call') else ''
        seats = f"{f['clients']}C + {f['slots']-f['clients']}AI"
        label = f"{f['name']}  ·  {role}  ·  {f['slots']} × {f['designation']}  ·  {seats}"
        detail = f"{home}  ·  {f['frequency']:.3f} MHz{radio}"
        gate = f"WP{f['target_index']}" if f['target'] is not None else 'STATION' if f['on_station'] else 'GATE'
        marks = [('START', f['start']), ('AIRBORNE', f['takeoff']),
                 (gate, f['target'] if f['target'] is not None else f['on_station']),
                 ('RECOVER' if f['recovery'] is not None else 'LAST FIX', f['end'])]
        yield label, detail, [(key, clock(t)) for key, t in marks]


def heading(plan):
    tot = clock(plan['tot']) if plan['tot'] is not None else 'FREE'
    return f"LOCAL  {clock(plan['start'])} – {clock(plan['session_end'])}    TOT  {tot}"


def lines(plan, detailed=False):
    yield heading(plan)
    yield 'C = Client aircraft. Pilots follow the planned starts and fly the times. +1 = next day.'
    for flight, (label, detail, marks) in zip(plan['flights'], roster(plan)):
        yield ''
        yield label
        yield detail
        yield '   '.join(f'{key} {value}' for key, value in marks)
        if detailed:
            yield '    FIX                       LOCAL       LEG   CUM FROM T/O'
            for p in flight['points'][1:]:
                yield f"    {p['name']:<24}  {clock(p['clock']):<10}  {mmss(p['leg_s']):>6}  {mmss(p['cum_s']):>6}"
    if plan['warnings']:
        yield ''
        yield 'CHECK BEFORE FLIGHT'
        yield from plan['warnings']


def draw_schedule(page, plan, ink, navy, dim, line, *, print_size=False):
    """One roster page for up to six flights using the native publication frame."""
    image, d, fonts = page
    w, h = image.size
    pad, y, step = (60, 220, 261) if print_size else (32, 155, 171)
    def put(x, top, text, font, color, right=None):
        right = right or w-pad
        face = fonts[font]
        # Long module or aerodrome names must stay inside the page frame.
        if face.getlength(text) > right-x:
            face = face.font_variant(size=max(12, int(face.size*(right-x)/face.getlength(text))))
        d.text((x,top), text, font=face, fill=color)
    put(pad, y, heading(plan), 'mono_b', navy)
    y += 65 if print_size else 46
    for label, detail, marks in roster(plan):
        d.line((pad,y,w-pad,y), fill=line, width=2)
        put(pad,y+9,label,'h2',navy)
        put(pad,y+int(step*.29),detail,'mono',ink)
        for i,(key,value) in enumerate(marks):
            x = pad + i*(w-2*pad)//4
            put(x,y+int(step*.54),key,'small',dim)
            put(x,y+int(step*.71),value,'mono_b',ink)
        y += step
    put(pad,h-139,'C = Client aircraft    /    +1 = next day    /    All times planned, local', 'small', dim)
    put(pad,h-106,'Pilots fly the schedule. Check spacing, terrain and fuel before departure.', 'small', dim)
    return image
