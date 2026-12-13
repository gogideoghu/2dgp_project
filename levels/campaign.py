"""Campaign in one continuous dry dock. Only respawn and waypoints change position."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import pico2d as p

import ui_art as ui
from characters import CHARACTERS
from controls import clear_input
from inventory import Inventory
from levels import Level, minimap, signals
from levels.dock import (
    ACTORS,
    CYAN,
    ELECTRODES,
    INK,
    INTERACT,
    OWNER,
    PLATES,
    RULES,
    ZONES,
    Dock,
)
from levels.encounters import Encounters
from levels.stream import touches

SAVE = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'VESSEL' / 'campaign-v4.json'
BOSS = {'A3': 'CHAIN', 'T0': 'TAIL', 'G0': 'GAUNTLET', 'S0': 'SHADOW', 'E0': 'SHOCK', 'F1': 'CORE'}
BONUS = {z for z, info in ZONES.items() if info['kind'] == 'BONUS'}
GOALS = {
    'H0': 'H0.CHAIN_STOP',
    'W0': 'W0.BELL',
    'W1': 'W1.TAG',
    'D0': 'D0.anchor138',
    'G1': 'P14.LOCK',
    'S1': 'S1.HANDLE',
    'R0': 'R0.RELAY_N',
    'F0': 'F0.FINAL_K',
    'B1': 'B1.LEDGER',
    'B2': 'B2.LOG',
    'B3': 'B3.SAFE',
}
# Standing positions on fixed geometry. Bonus revive pads are separate from travel pads.
PADS = {
    'H0': (11890, 6380),
    'W0': (5655, 4930),
    'W1': (5800, 3770),
    'T0': (3480, 4930),
    'D0': (14000, 4930),
    'G0': (16530, 2755),
    'G1': (12820, 1450),
    'S1': (12325, 3480),
    'E0': (10295, 1450),
    'R0': (5075, 7250),
    'F0': (14100, 11020),
    'F1': (14580, 11020),
}
PADS.update({z: ZONES[z]['revive'] for z in BONUS})
PADS.update({z: RULES['respawn']['after_' + z] for z in ('A0', 'A1', 'A2', 'A3')})


def read_save(path, roster, allowed):
    actors = set.union(*roster.values())
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf8'))
        if data['schema_version'] != 4 or data['checkpoint'] not in PADS:
            return {}
        for key in ('flags', 'dead', 'seen', 'complete', 'heroes'):
            values = data[key]
            if (
                not isinstance(values, list)
                or not all(isinstance(x, str) for x in values)
                or len(values) != len(set(values))
            ):
                return {}
        if set(data['dead']) - actors or (set(data['seen']) | set(data['complete'])) - ZONES.keys():
            return {}
        if not set(data['flags']) <= allowed or data['checkpoint'] not in data['flags']:
            return {}
        if any(
            (zone in data['flags']) != (zone + '.' + boss in data['dead']) for zone, boss in BOSS.items()
        ):
            return {}
        if any(zone in data['flags'] and zone not in data['complete'] for zone in ('A0', 'A1', 'A2')):
            return {}
        if not set(data['complete']) <= set(data['seen']):
            return {}
        for zone in data['complete']:
            if zone not in data['flags'] or not roster[zone] <= set(data['dead']):
                return {}
        expected = {'dummy'} | {
            name.lower()
            for zone, name in BOSS.items()
            if name != 'CORE' and zone + '.' + name in data['dead']
        }
        if set(data['heroes']) != expected:
            return {}
        return data
    except (ValueError, KeyError, TypeError, OSError):
        return {}


class CampaignLevel(Level):
    def __init__(self, play_sound=None, save_path=None):
        self.path = Path(save_path) if save_path else SAVE
        self.flags = set()
        super().__init__(Dock(self.flags), play_sound)
        self.world.hero = self.player
        self.world.play_sound = play_sound
        self.encounters = Encounters(self.world, self.combat)
        self.combat.enemies = []
        self.roster = {
            z: {uid for uid in info['entities'] if self.world.view.ix[uid][1] in ACTORS}
            for z, info in ZONES.items()
        }
        self.opening = set.union(*(self.roster[z] for z in ('A0', 'A1', 'A2')))
        allowed = (
            set(ZONES)
            | self.world.gates.keys()
            | PLATES.keys()
            | ELECTRODES.keys()
            | INTERACT
            | RULES['pins'].keys()
        )
        data = read_save(self.path, self.roster, allowed | {'S1.SCAN_91', 'S1.SCAN_88.5'})
        self.flags.update(data.get('flags', []))
        self.saved_flags = self.flags.copy()
        self.dead = set(data.get('dead', []))
        self.saved_dead = self.dead.copy()
        self.world.view.gone.update(self.dead)
        self.seen = set(data.get('seen', ['A0']))
        self.safe = set(data.get('complete', []))
        self.world.safe = self.safe
        self.checkpoint = data.get('checkpoint')
        if self.checkpoint == 'A2':
            self.flags.discard('A.HATCH01')
        if self.checkpoint == 'A3':
            self.flags.discard('A.HATCH02')
        self.zone = self.checkpoint or 'A0'
        self.previous = self.zone
        self.world.view.entry = 'A3' in self.flags or self.zone == 'A3'
        self.map_open = False
        self.cursor = 0
        self.pending = False
        self.error = ''
        self.update_inventory()
        self.place(PADS[self.checkpoint] if self.checkpoint else self.world.view.start)
        self.complete = 'F1' in self.safe
        self.retry_position = None

    def place(self, position):
        self.world.skip = self.world.hook = None
        self.player.x, self.player.y = position
        self.player.is_grounded = True
        self.player.vx = self.player.vy = 0
        clear_input(self.player)
        self.world.track(self.player, True)
        self.world.refresh(self.player)
        self.encounters.sync()

    def close(self):
        for actor in self.encounters.live.values():
            if hasattr(actor, 'enemies'):
                actor.enemies.clear()
        self.world.art.images.clear()
        self.world.view.close()
        self.world.hero = None
        self.combat.enemies.clear()
        self.encounters.live.clear()
        self.encounters.fringe.clear()

    def update_inventory(self):
        owned = {'dummy'} | {name.lower() for z, name in BOSS.items() if z + '.' + name in self.dead}
        self.inventory = Inventory(tuple(c for c in CHARACTERS if c.name in owned))

    def save(self):
        if not self.checkpoint:
            self.pending = False
            return
        data = {
            'schema_version': 4,
            'checkpoint': self.checkpoint,
            'dead': sorted(self.saved_dead),
            'flags': sorted(self.saved_flags),
            'seen': sorted(self.seen),
            'complete': sorted(self.safe),
            'heroes': [c.name for c in self.inventory.characters],
            'rewards': [ZONES[z]['reward'] for z in sorted(self.safe) if ZONES[z]['reward']],
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile('w', dir=self.path.parent, encoding='utf8', delete=False) as f:
                json.dump(data, f)
            Path(f.name).replace(self.path)
            self.pending = False
            self.error = ''
        except OSError:
            self.pending = False
            self.error = '저장 실패 · 쓰기 권한을 확인하세요'

    def commit(self, z):
        self.flags.add(z)
        self.saved_flags.add(z)
        self.saved_flags.update(
            u for u in self.flags if OWNER.get(u) == z or (z == 'B3' and u == 'B3.crack')
        )
        self.saved_dead.update(self.dead & self.roster[z])
        if self.roster[z] <= self.dead:
            if z in BONUS and not self.waypoints:
                self.tips.acquire('travel')
            self.safe.add(z)
        self.checkpoint = z
        self.seen.add(z)
        if self.combat.play_sound:
            self.combat.play_sound('save')
        self.pending = True

    def progress(self):
        for z in ('A0', 'A1', 'A2'):
            if not self.roster[z] <= self.dead:
                break
            if z not in self.safe:
                self.commit(z)
        for z, name in BOSS.items():
            if z + '.' + name in self.dead and z not in self.flags:
                # Only the first boss clear teaches a skill. S0 may also unlock fast travel.
                if name != 'CORE':
                    self.tips.acquire(name.lower())
                self.commit(z)
                self.update_inventory()
        for z, goal in GOALS.items():
            if goal in self.flags and z not in self.flags:
                self.commit(z)
        for z in sorted((self.flags & ZONES.keys()) - self.safe):
            if self.roster[z] <= self.dead:
                self.commit(z)
        for condition, gate in [
            ('T0', 'P10.LOCK'),
            ('G0', 'P13.LOCK'),
            ('S0', 'P15.LOCK'),
            ('S1', 'P16.LOCK'),
            ('R0', 'P18.BACK'),
            ('F0', 'P20.LOCK'),
            ('D0', 'P10.EXIT'),
            ('S0.anchor140', 'P12.LOCK'),
        ]:
            if condition in self.flags:
                self.flags.add(gate)
        if self.flags.intersection({'W0', 'W1', 'T0'}):
            self.flags.add('stern_pass')
        if 'S0' in self.flags and 'P24.LOCK' in self.flags:
            self.flags.add('P24.UNDER')
        self.complete = 'F1' in self.safe
        if self.flags - self.saved_flags and self.checkpoint:
            permanent = {
                u
                for u in self.flags
                if u.startswith('P')
                or u in ('R0.RELAY_W', 'B3.crack', 'F0.LOCK_J', 'F0.anchor142', 'S0.anchor140')
            }
            if permanent - self.saved_flags:
                self.saved_flags.update(permanent)
                self.pending = True
        if self.pending:
            # A bonus commit must not promote an unfinished parent encounter.
            if 'stern_pass' in self.flags:
                self.saved_flags.add('stern_pass')
            self.saved_flags.update(self.flags.intersection({'A.HATCH01', 'A.HATCH02', 'H0.hatch073'}))
            self.save()

    def locate(self):
        x, y = self.player.x, self.player.y
        if self.world.view.entry and 11087 <= x <= 12816 and 7350 <= y < 8611:
            return 'A3'
        if x < 8477 and 6380 <= x and 7100 <= y < 9720:
            return 'A0'
        if 8477 <= x <= 12980 and 7100 <= y < 9720:
            return 'A1' if y < 8540 else 'A2'
        if 11087 <= x < 12980 and 4900 <= y < 7350:
            return 'H0'
        if 9700 <= y:
            return 'F1' if x >= 14355 else 'F0'
        if 14900 < x < 17600 and 5300 < y < 7000:
            return 'B2'
        if 7400 <= x <= 8845 and 2450 <= y < 3700:
            return 'B1'
        if x >= 18299 and 2700 <= y < 4850:
            return 'B3'
        if 12905 <= x < 14043 and 4640 <= y < 4900:
            return 'D0'
        if 10875 <= x < 14514 and 2030 <= y < 4900:
            return 'S1'
        if (x < 6380 and y > 7000) or x < 2550 or (y < 3450 and x < 8555):
            return 'R0'
        if 13500 <= x <= 14600 and 3450 < y < 8230 and 'S0' in self.flags and y > 5150:
            return 'S1'
        if y < 2030:
            return 'G1' if x >= 12650 else 'E0'
        if y >= 7300:
            return 'S0' if x >= 18100 else 'S1'
        if x >= 18100 and y >= 4930:
            return 'S0' if x > 18560 else 'D0'
        if x >= 12900:
            return 'G0' if y < 4800 else 'D0'
        if x < 4800 and y >= 4900:
            return 'T0'
        return 'W1' if y < 4820 else 'W0'

    def interact(self):
        for uid, obj in self.world.view.active.items():
            target = self.world.interaction_target(uid, obj['box'])
            if target:
                self.flags.add(target)
        self.progress()

    def devices(self):
        w = self.world
        hero = self.player
        x, y = hero.x, hero.y
        for uid, (ax, ay) in PLATES.items():
            if any(
                abs((l + r) / 2 - ax) < 45 and abs(b - ay) < 3 and t - b >= 220
                for l, b, r, t in (wall['bounds'] for wall in self.combat.chain_walls)
            ):
                self.flags.add(uid)
        if (
            w.hook
            and not self.combat.grapple
            and (hero.is_grounded or hero.y < RULES['pins'][w.hook][0][1] - 15)
        ):
            cast, pin = RULES['pins'][w.hook]
            if (
                hero.is_grounded
                and abs(x - pin[0]) < 135
                and abs(y - cast[1]) < 20
                and (w.hook != 'F0.anchor142' or 'F0.LOCK_J' in self.flags)
            ):
                self.flags.add(w.hook)
            w.hook = None
        for uid, target in w.targets.items():
            if uid in w.closed and target not in w.walls:
                self.flags.add(uid)
        if self.combat.cloak:
            for uid in ('S1.SCAN_91', 'S1.SCAN_88.5'):
                l, b, r, t = w.view.ix[uid][0]
                if (
                    self.before_x >= (l + r) / 2 > x
                    and b <= y < t
                    and (uid.endswith('91') or 'S1.SCAN_91' in self.flags)
                ):
                    self.flags.add(uid)
            if abs(x - 18260) < 125 and abs(y - 2755) < 110:
                self.flags.add('P23.LOCK')
        elif 'S1.HANDLE' not in self.flags and 'S1.SCAN_88.5' not in self.flags:
            self.flags.discard('S1.SCAN_91')
        if 'S0' in self.flags and 13650 < x < 14500 and 5320 <= y < 5600 and hero.vy <= 0:
            self.flags.update(('P24.LOCK', 'P24.UNDER'))
        if 'E0' in self.flags and 2200 < x < 2552 and 4930 <= y <= 5300:
            self.flags.add('P25.LOCK')
        for obj in w.view.active.values():
            if (
                obj['kind'] == 'hazard'
                and obj['zone'] not in self.safe
                and self.combat.hazard_cooldown <= 0
                and touches(hero.get_bb(), obj.get('damage_box', obj['box']))
                and self.combat.take_damage(15)
            ):
                self.combat.hazard_cooldown = 1

    def update_view(self, dt):
        super().update_view(dt)
        self.world.art.time += dt
        self.world.refresh(self.player)
        self.encounters.sync()

    def update(self, dt):
        if self.map_open or self.complete or self.combat.hp <= 0:
            return
        w = self.world
        self.before_x = self.player.x
        old_flags = self.flags.copy()
        super().update(dt)
        if self.player.y < 1000:
            self.combat.hp = 0
            return
        if 'A.HATCH01' in self.flags and self.player.y < 8611 and 11087 < self.player.x < 12816:
            w.view.entry = True
        new_zone = self.locate()
        if new_zone != self.zone:
            self.previous, self.zone = self.zone, new_zone
        if self.zone not in self.seen:
            self.seen.add(self.zone)
            self.pending = True
        killed = self.encounters.finish(dt)
        self.dead.update(killed)
        for uid in killed:
            if OWNER[uid] in self.flags:
                self.saved_dead.add(uid)

        self.devices()
        if self.combat.play_sound:
            if (self.flags - old_flags) & PLATES.keys():
                self.combat.play_sound('plate')
            if (self.flags - old_flags) & ELECTRODES.keys():
                self.combat.play_sound('power')
        if killed or self.flags != old_flags or self.pending and self.checkpoint:
            self.pending = True
            self.progress()

    @property
    def waypoints(self):
        return sorted(BONUS & self.safe)

    def warp(self):
        if any(self.world.view.ix[uid][1] == 'boss' for uid in self.encounters.live):
            return False
        if not (
            self.waypoints
            and self.zone in self.safe
            and self.combat.can_switch_character()
            and self.combat.state == 'idle'
            and self.player.dash_remaining <= 0
        ):
            return False
        z = self.waypoints[self.cursor % len(self.waypoints)]
        self.combat.cancel_grapple()
        self.combat.projectiles.clear()
        self.combat.effects.clear()
        self.previous = self.zone
        self.zone = z
        self.place(ZONES[z]['waypoint'])
        self.map_open = False
        return True

    def event(self, event):
        key = event.key if event.type == p.SDL_KEYDOWN and not getattr(event, 'repeat', False) else None
        if self.map_open:
            if key in (p.SDLK_ESCAPE, p.SDLK_m):
                self.map_open = False
            elif key in (p.SDLK_LEFT, p.SDLK_RIGHT) and self.waypoints:
                self.cursor = (self.cursor + (1 if key == p.SDLK_RIGHT else -1)) % len(self.waypoints)
            elif key == p.SDLK_RETURN:
                self.warp()
            return True
        if key == p.SDLK_r and self.combat.hp > 0:
            return True
        if key == p.SDLK_r and self.combat.hp <= 0:
            if self.zone in self.flags and self.zone not in self.safe and self.previous in self.safe:
                self.retry_position = PADS[self.previous]
            return False
        if key == p.SDLK_m and self.combat.hp > 0 and not self.complete:
            clear_input(self.player)
            self.map_open = True
            self.cursor = 0
            return True
        if key == p.SDLK_e and self.combat.hp > 0 and not self.complete:
            self.interact()
            return True
        return False

    def draw_map(self, font):
        p.clear_canvas()
        art = self.world.art
        p.draw_rectangle(0, 0, 1280, 720, 10, 19, 23, filled=True)
        for x in range(60, 1240, 58):
            p.draw_line(x, 68, x, 646, 18, 33, 37)
        for y in range(78, 652, 58):
            p.draw_line(42, y, 1238, y, 18, 33, 37)
        ui.divider(40, 1240, 651)
        ui.divider(40, 1240, 67)

        def xy(x, y):
            return 90 + x / 21.5, 44 + y / 21.5

        seals = []
        for uid, (l, b, r, t), kind in minimap.geometry(self.world, self.seen):
            color = (133, 159, 166)
            if kind == 'gate':
                if minimap.unlocked(uid, self.flags):
                    color = CYAN
                else:
                    color = minimap.LOCKED
                    # The two leaves of P24 open together. Leave the neighboring
                    # hook seal clear on the floor just below them.
                    if uid != 'P24.UNDER':
                        x, y = xy((l + r) / 2, (b + t) / 2)
                        if uid == 'P10.EXIT':
                            x, y = x + 7, y - 13
                        seals.append((uid, x, y))
            elif kind == 'oneway':
                b = max(b, t - 20)
                color = (173, 202, 200)
            p.draw_rectangle(*xy(l, b), *xy(r, t), *color, filled=True)
        for uid, x, y in seals:
            p.draw_rectangle(x - 11, y - 10, x + 11, y + 10, 13, 19, 22, 225, filled=True)
            signals.emblem(art, uid, self.flags, x, y, 21)
        for zone in sorted(self.seen):
            x, y = xy(*ZONES[zone]['focus'])
            dx, dy = minimap.LABEL_OFFSETS.get(zone, (0, 0))
            x, y = x + dx, y + dy
            color = CYAN if zone in self.safe else ((247, 179, 100) if zone in self.flags else INK)
            font.draw(x + 1, y + 14, zone, (6, 14, 16))
            art.sprite('complete' if zone in self.safe else 'incomplete', x - 11, y + 15, 13, 13)
            font.draw(x, y + 15, zone, color)
        for index, z in enumerate(self.waypoints):
            x, y = xy(*ZONES[z]['waypoint'])
            art.sprite('bonus', x, y, 30 if index == self.cursor else 19)
        art.sprite('position', *xy(self.player.x, self.player.y), 24)
        art.sprite('bonus', 62, 684, 32)
        font.draw(91, 684, '7번 건선거    /    ' + ZONES[self.zone]['name'], ui.IVORY)
        if self.error:
            font.draw(854, 684, self.error, (251, 138, 102))
        if self.waypoints:
            dest = self.waypoints[self.cursor]
            token = {'B1': 'cargo', 'B2': 'book', 'B3': 'record', 'S0': 'cloak'}[dest]
            art.sprite(token, 70, 33, 43, 36)
            font.draw(107, 32, '← →   ' + ZONES[dest]['name'] + '     Enter 이동', ui.IVORY)
        for i, (mark, (name, key, _)) in enumerate(signals.SKILLS.items()):
            x = (420, 551, 661, 836, 1001)[i]
            art.sprite(mark, x, 32, 26, 16 if mark == 'plate' else 27)
            font.draw(x + 17, 32, name.upper() + ' ' + key, ui.IVORY)
        if not self.error:
            for x, symbol, label in [(846, 'position', '현재'), (965, 'locked', '잠금'),
                                     (1080, 'complete', '완료')]:
                art.sprite(symbol, x, 684, 21, 24)
                font.draw(x + 18, 684, label, ui.MUTED)
        font.draw(1160, 32, 'M 닫기', ui.BRASS)

    def draw(self, font):
        if self.map_open:
            self.draw_map(font)
            return
        super().draw(font)
        w = self.world
        for actor in self.encounters.fringe:
            actor.draw_sprite(w.camera_x, w.camera_y)

        playing = self.combat.hp > 0 and not self.complete and not self.inventory.is_open
        if playing:
            signals.draw_prompt(w, font)
            minimap.draw_minimap(w, self.player, self.seen, self.waypoints)
        if self.error:
            save_x = minimap.LEFT - 37 if playing else 1244
            w.art.sprite('save', save_x, 680, 26, 35, tint=(255, 86, 68))
        if self.combat.hp <= 0:
            p.draw_rectangle(0, 0, 1280, 720, 36, 4, 7, 115, filled=True)
        elif self.complete:
            w.art.sprite('bonus', 640, 635, 74)
        w.art.finish()
