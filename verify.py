"""Regenerate the offline index, verify the topology, camera boundary and saved state."""

import json
import math
from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from levels.stream import BASE, View, build, landing, tiles, touches

D = json.loads((BASE / 'world.json').read_text('utf8'))
P, Z, O = D['ports'], D['zones'], D['objects']
I = {o['id']: o for o in O}
assert len(I) == len(O)


def progress(excluded=()):
    # Optimistic reachability: area challenges attempted, ability actions succeed
    reached = {'A0'}
    changed = True
    while changed:
        changed = False
        owned = {'DUMMY'} | {Z[z]['reward'] for z in reached}
        for p in P:
            if p['a'] not in reached or p['b'] in reached or p['b'] in excluded:
                continue
            if set(p['needs']) - (reached | owned):
                continue
            if any(
                req in p['action'] and req not in owned
                for req in ('CHAIN', 'TAIL', 'GAUNTLET', 'SHADOW', 'SHOCK')
            ):
                continue
            changed = True
            reached.add(p['b'])
    return reached


assert set(Z) == progress()
assert len({p['id'] for p in P}) == len(P)
for p in P:
    assert p['a'] in Z and p['b'] in Z and len(p['at']) == 2
assert I['A3.CHAIN']['unlock'] == 'CHAIN'
assert len({o['unlock'] for o in O if o['kind'] == 'boss'}) == 6
for skip in ['A1', 'A2', 'A3', 'T0', 'E0', 'R0', 'F0']:
    assert 'F1' not in progress([skip])
for excluded in [['S0'], ['G0']]:
    assert 'F1' in progress(excluded) and 'B3' not in progress(excluded)
assert 'E0' not in progress(['S0', 'G0'])
assert 'F1' in progress(['B1', 'B2', 'B3', 'S0'])
assert 'F1' in progress(['B1', 'B2', 'B3', 'G0'])
assert len(D['opening']['enemies']) == 17
assert Counter(e['kind'] for e in D['opening']['enemies']) == {'melee': 12, 'ranged': 5}
sol = {'deck', 'solid', 'partition', 'door', 'lock', 'hatch'}


def support(x, y):
    return [
        a
        for a in O
        if a['kind'] in sol | {'oneway'} and a['box'][0] <= x < a['box'][2] and a['box'][3] == y
    ]


def safe(pt):
    x, y = pt
    assert support(x, y), ('no landing', pt)
    body = (x - 24, y, x + 24, y + 145)
    assert not [e['id'] for e in O if e['kind'] in sol | {'hazard'} and touches(e['box'], body)], (
        'overlap',
        pt,
    )


for v in D['opening']['respawn'].values():
    safe(v)
for v in Z.values():
    if v['kind'] == 'BONUS':
        assert v['waypoint'] != v['revive']
        for k in ('waypoint', 'revive'):
            safe(v[k])
for o in O:
    x, y, r, t = o['box']
    assert 0 <= x < r <= 23200 and 0 <= y < t <= 12760
    if o['kind'] in ['melee', 'ranged', 'boss']:
        assert support((x + r) / 2, y), (o, 'unsupported')
    if o['kind'] == 'anchor':
        a, b = o['cast']
        u, v = o['pin']
        assert abs(b + 80 - v) <= 22 and 0 < abs(u - a) - 43 <= 560
        assert support(a, b) and support(u - (35 if u > a else -35), b)
        ray = (min(a, u), v - 1, max(a, u), v + 1)
        assert not [m['id'] for m in O if m['kind'] in sol and touches(m['box'], ray)], (
            'blocked hook',
            o['id'],
        )
print(
    'PASS graph',
    len(Z),
    'areas',
    len(P),
    'portals. Both routes, gates, 17 enemies, respawns, hook distances.',
)
# Verify the checked-in pack without changing the working tree.
with TemporaryDirectory() as folder:
    tmp = Path(folder)
    (tmp / 'world.json').write_bytes((BASE / 'world.json').read_bytes())
    build(tmp)
    for filename in ('index.json', 'rules.json', 'payload.bin'):
        assert (tmp / filename).read_bytes() == (BASE / filename).read_bytes(), (
            filename + ' is stale. Run python levels/stream.py'
        )
rng = Random(73)
with View() as v:
    assert len(v.active) == 0 and v.reads == 0
    assert list(tiles((0, 0, 512, 512))) == [(0, 0)]
    assert not touches([2, 2, 3, 3], [3, 2, 4, 3])
    assert landing(10, 12, 0, 8, {'a': [0, 0, 8, 11]}) is None
    assert landing(12, -5, 0, 3, {'a': [0, 4, 4, 6], 'b': [0, 1, 5, 2]}, 'a') == ('b', 2)
    x, y = v.start
    spawn = (x - 640, y - 230, x + 640, y + 490)
    v.update(spawn)
    print('Spawn visible records', len(v.active), '/', len(v.ix))
    v.update(spawn)
    assert not v.last
    l, b, r, t = v.mask
    view = (l + 20, b - 70, l + 1300, b + 650)
    v.update(view)
    assert 'A3.CHAIN' not in v.active
    v.entry = True
    v.update(view)
    assert 'A3.CHAIN' in v.active
    v.update(view, occluded={'A3.CHAIN'})
    assert 'A3.CHAIN' not in v.active
    before = v.reads
    assert v.collision((x - 20, y - 1, x + 20, y + 145))
    assert before == v.reads
    n = 0
    peak = 0
    seen = set()
    mean = 0
    # Include the entire world in strips, 1,000 teleports and backtracking.
    poses = [
        (min(i, 21920), min(j, 12040)) for i, j in product(range(0, 23200, 500), range(0, 12760, 320))
    ]
    poses += [(rng.randint(0, 21920), rng.randint(0, 12040)) for _ in range(1000)]
    poses += [(i, 4810) for i in range(1500, 21500, 9)]
    for x, y in poses:
        box = (x, y, x + 1280, y + 720)
        want = {u for u, e in I.items() if touches(v.draw_bounds.get(u, e['box']), box)}
        previous = set(v.active)
        plus, minus = v.update(box)
        assert want == set(v.active) and set(v.last) == want - previous == plus
        assert len(v.last) == len(set(v.last)) and minus == previous - want
        n += 1
        mean += len(want)
        peak = max(peak, len(want))
        seen.update(want)
    assert seen == set(I)
    uid = 'A0.N01'
    l, b, r, t = v.ix[uid][0]
    eye = (l - 90, b - 100, l + 1190, b + 620)
    v.update(eye)
    v.active[uid]['state']['hp'] = 11
    v.move(uid, [l + 35, b, r + 35, t])
    v.update((0, 0, 1280, 720))
    assert uid not in v.active
    v.update(eye)
    assert v.active[uid]['state']['hp'] == 11 and v.active[uid]['box'][0] == l + 35
    v.retire(uid)
    v.update(eye)
    assert uid not in v.active
    print('PASS', n, f'camera samples. Mean active {mean / n:.2f}, peak {peak}, objects {len(I)}.')
    print(
        'PASS no duplicate or offscreen reads, full scan equivalence, boss mask, movement and state restore, one-way filtering.'
    )
print('Scope: data and streaming only. No SDL rendering, real input, combat, or frame time benchmark.')

# Kinematic checks, not a replacement for playing the actual game. No enemies, animation, or input latency.
# At a 120 Hz step the base parabola and dash boost reproduce player.py's free-air terms.
roof = I['A.W12']['box'][1]
floor_y = I['A.W13']['box'][3]


def window(haz, boost, old=False):
    res = []
    for start in range(haz[0][0] - 340, haz[0][0] - 24):
        x, y, vy, a = start, floor_y, math.sqrt(2 * 1800 * 180), boost
        ok = True
        for frame in range(110):
            dt = 1 / 120
            x += 300 * dt + a * (1 - math.exp(-2.5 * dt)) / 2.5
            a *= math.exp(-2.5 * dt)
            y += vy * dt - 0.5 * 1800 * dt * dt
            vy -= 1800 * dt
            limit = (8968 if old else roof) - 145
            if y > limit:
                y = limit
                vy = 0
            if any(touches((x - 24, y, x + 24, y + 145), h) for h in haz):
                ok = False
                break
            if y <= floor_y:
                break
        if ok and x - 24 >= haz[-1][2]:
            res.append(start)
    return res


single = [I['A.H03']['damage_box']]
pair = [I[n]['damage_box'] for n in ('A.H04', 'A.H05')]
windows = [window(single, 0), window(pair, 600)]
for name, vals in zip(('single jump', 'dash jump'), windows):
    assert len(vals) >= 30
    print('PASS A2', name, 'takeoff x', min(vals), 'through', max(vals), 'samples', len(vals))
print(
    'A2 overhead px',
    roof - floor_y,
    'before 246. Old paired window samples',
    len(window(pair, 600, True)),
)
