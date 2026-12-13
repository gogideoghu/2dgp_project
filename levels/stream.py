"""Fixed-world visibility streaming reference. Python 3.10+, no dependencies.
world.json is compiler input only. Runtime loads index.json, never the full pack.
Coordinates are absolute LBRT boxes with upper and right excluded.
"""

import json
from collections import defaultdict
from math import ceil, floor
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / 'assets' / 'v4'
CELL = 512


def tiles(b):
    x, y, r, t = b
    assert x < r and y < t
    for i in range(floor(x / CELL), ceil(r / CELL)):
        for j in range(floor(y / CELL), ceil(t / CELL)):
            yield i, j


def touches(a, b):
    return a[2] > b[0] and a[0] < b[2] and a[3] > b[1] and a[1] < b[3]


def build(root=BASE):
    data = json.loads((root / 'world.json').read_text('utf8'))
    ix = {}
    with (root / 'payload.bin').open('wb') as f:
        for record in data['objects']:
            uid = record['id']
            assert uid not in ix
            body = json.dumps(record, separators=(',', ':'), ensure_ascii=False).encode()
            ix[uid] = [record['box'], record['kind'], f.tell(), len(body)]
            f.write(body)
    slim = {k: data[k] for k in ('schema_version', 'world_px', 'viewport')}
    opening = data['opening']
    rules = {
        'zones': data['zones'],
        'ports': data['ports'],
        'respawn': opening['respawn'],
        'bands': {e['id']: e['band'] for e in opening['enemies']},
        'pins': {o['id']: [o['cast'], o['pin']] for o in data['objects'] if o['kind'] == 'anchor'},
    }
    (root / 'rules.json').write_text(json.dumps(rules, ensure_ascii=False), 'utf8')
    # Transparent atlas padding is excluded. Enemies occupy more pixels than their hitboxes.
    extents = {'melee': (53, 150), 'ranged': (62, 150), 'boss': (66, 158)}
    draw_bounds = {}
    for uid, ((l, b, r, t), kind, *_) in ix.items():
        if kind in extents:
            half, height = extents[kind]
            x = (l + r) // 2
            draw_bounds[uid] = [x - half, b, x + half, b + height]
    slim.update(
        draw_bounds=draw_bounds, index=ix, mask=data['opening']['mask'], spawn=data['opening']['spawn']
    )
    (root / 'index.json').write_text(json.dumps(slim, separators=(',', ':')), 'utf8')


class View:
    def __init__(self, root=BASE):
        d = json.loads((root / 'index.json').read_text('utf8'))
        self.bounds = d['world_px']
        self.ix = d['index']
        self.draw_bounds = d['draw_bounds']
        self.start = d['spawn']
        self.mask = d['mask']
        self.data = (root / 'payload.bin').open('rb', buffering=0)
        self.active = {}
        self.states = {}
        self.gone = set()
        self.retracted = set()
        self.cells = defaultdict(set)
        self.entry = False
        self.reads = 0
        self.bytes_read = 0
        self.last = []
        for uid, (b, *_) in self.ix.items():
            for key in tiles(self.draw_bounds.get(uid, b)):
                self.cells[key].add(uid)

    def close(self):
        self.data.close()

    def __del__(self):
        if hasattr(self, 'data'):
            self.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.data.close()

    def render_box(self, uid):
        return self.draw_bounds.get(uid, self.ix[uid][0])

    def query(self, box):
        ids = set()
        for key in tiles(box):
            ids.update(self.cells.get(key, ()))
        return {u for u in ids - self.gone - self.retracted if touches(self.render_box(u), box)}

    def collision(self, swept):
        """Metadata only. The game must provide the actual swept hurtbox."""
        return {
            u: tuple(self.ix[u][0])
            for u in self.query(swept)
            if self.ix[u][1] in {'deck', 'oneway', 'solid', 'door', 'lock', 'hatch', 'partition'}
        }

    def move(self, uid, b):
        assert uid in self.active and self.ix[uid][1] in ('boss', 'melee', 'ranged')
        old = self.ix[uid][0]
        dx, dy = b[0] - old[0], b[1] - old[1]
        l, y, r, t = self.draw_bounds[uid]
        moved = [l + dx, y + dy, r + dx, t + dy]
        before = set(tiles(self.draw_bounds[uid]))
        after = set(tiles(moved))
        for key in before - after:
            self.cells[key].discard(uid)
        self.draw_bounds[uid] = moved
        self.ix[uid][0] = list(b)
        for key in after - before:
            self.cells[key].add(uid)
        self.active[uid]['box'] = list(b)

    def retire(self, uid):
        # Session state only. The save system must snapshot per zone and restore on rollback.
        self.gone.add(uid)
        self.active.pop(uid, None)
        self.states.pop(uid, None)

    def update(self, view, *, occluded=()):
        """occluded contains only ids proven entirely hidden, e.g. by a closed door.
        Supply once after deriving the camera for each rendered frame.
        Mutate only object['state'] for hp/timers. Use move for dynamic bounds.
        """
        visible = self.query(view).difference(occluded)
        if not self.entry:
            visible = {u for u in visible if not self.inside_mask(u)}
        removed = self.active.keys() - visible
        added = visible - self.active.keys()
        for u in removed:
            snap = self.active.pop(u)['state']
            if snap:
                self.states[u] = snap.copy()
        self.last = []
        for u in sorted(added):
            b, _kind, offset, n = self.ix[u]
            self.data.seek(offset)
            raw = self.data.read(n)
            if len(raw) != n:
                raise OSError('short read ' + u)
            record = json.loads(raw)
            if record['id'] != u:
                raise ValueError('index mismatch')
            record['box'] = list(b)
            record['state'] = self.states.pop(u, {})
            self.active[u] = record
            self.reads += 1
            self.bytes_read += n
            self.last.append(u)
        return added, removed

    def inside_mask(self, u):
        b = self.ix[u][0]
        x, y, r, t = self.mask
        return u == 'A3.CHAIN' or (b[0] >= x and b[2] <= r and b[1] >= y and b[3] <= t)


def landing(old_foot, new_foot, left, right, planes, skip=None):
    """Landing on one-way surfaces after X clipping. Return (plane id, height) or None."""
    if new_foot > old_foot:
        return None
    return max(
        (
            (uid, t)
            for uid, (l, b, r, t) in planes.items()
            if uid != skip and old_foot >= t >= new_foot and right > l and left < r
        ),
        key=lambda x: x[1],
        default=None,
    )


if __name__ == '__main__':
    build()
    with View() as v:
        x, y = v.start
        v.update((x - 640, y - 230, x + 640, y + 490))
        print('spawn active', len(v.active), 'of', len(v.ix), sorted(v.active))
