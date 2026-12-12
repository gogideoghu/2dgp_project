import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pico2d as p

from characters import CHARACTERS
from controls import handle_movement
from levels.campaign import PADS, CampaignLevel
from levels.dock import ELECTRODES, PLATES, RULES, ZONES
from levels.stream import touches


class CampaignTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'progress.json'
        loader = patch('player.p.load_image')
        loader.start()
        self.addCleanup(loader.stop)
        self.start()

    def start(self):
        self.game = CampaignLevel(save_path=self.path)
        self.addCleanup(self.game.close)
        self.world = self.game.world
        self.hero = self.game.player

    def advance(self, count):
        for _ in range(count):
            self.game.update(1 / 120)

    def equip(self, name):
        self.game.combat.equip_character(next(c for c in CHARACTERS if c.name == name))

    def test_opening_checkpoint(self):
        self.assertEqual((self.hero.x, self.hero.y), (6737, 8622))
        self.assertEqual(len(self.game.inventory.characters), 1)
        self.assertEqual(len(self.game.opening), 17)
        self.game.dead = self.game.opening - {'A2.N17'}
        self.game.progress()
        self.game.place((11950, 8722))
        self.assertFalse(self.world.drop(self.hero))
        self.assertNotIn('A3.CHAIN', self.world.view.active)
        self.game.dead.add('A2.N17')
        self.game.progress()
        self.assertTrue(self.world.drop(self.hero))
        self.advance(145)
        self.assertTrue(self.world.drop(self.hero))
        self.advance(130)
        self.assertTrue(self.world.view.entry)
        self.assertIn('A3.CHAIN', self.game.encounters.live)
        self.game.combat.hp = 0
        self.start()
        self.assertEqual(self.game.dead, self.game.opening)
        self.assertEqual(self.hero.x, 11511)
        self.game.dead.add('A3.CHAIN')
        self.game.progress()
        self.start()
        self.assertEqual([c.name for c in self.game.inventory.characters], ['dummy', 'chain'])
        self.assertIn('A3.CHAIN', self.world.view.gone)

    def test_drop_and_ascending_pass(self):
        self.game.place((9120, 8198))
        down = SimpleNamespace(type=p.SDL_KEYDOWN, key=p.SDLK_s, repeat=False)
        handle_movement(down, self.hero)
        self.advance(15)
        self.assertLess(self.hero.y, 8198)
        self.assertFalse(self.hero.fast_falling)
        self.hero.y = 8250
        self.world.resolve(self.hero, 9120, 8050)
        self.assertEqual(self.hero.y, 8250)
        self.hero.y = 7970
        self.world.resolve(self.hero, 9120, 8250)
        self.assertEqual(self.hero.y, 8198)

    def test_pressure_uses_real_wall(self):
        self.equip('chain')
        x, y = PLATES['H0.CHAIN_STOP']
        self.game.place((x - 470, y))
        self.game.combat.use_skill(1)
        self.advance(48)
        self.assertNotIn('H0', self.game.flags)
        self.advance(600)
        self.game.place((x - 270, y))
        self.assertTrue(self.game.combat.use_skill(1))
        self.advance(42)
        self.assertIn('H0', self.game.flags)
        self.advance(610)
        self.assertTrue(self.world.flags.issuperset({'H0'}))
        self.assertFalse(self.world.chain_walls)

    def test_hook_requires_contact_and_landing(self):
        self.equip('tail')
        self.game.flags.add('P10.LOCK')
        self.game.place((13840, 4930))
        self.advance(2)
        self.assertNotIn('D0', self.game.flags)
        self.game.place(RULES['pins']['D0.anchor138'][0])
        self.assertTrue(self.game.combat.use_skill(0))
        self.advance(180)
        self.assertIn('D0', self.game.flags)

    def test_power_order_and_real_k(self):
        self.equip('shock')
        self.game.flags.add('E0')
        for key in ['R0.RELAY_N', 'P17.LOCK', 'R0.RELAY_W', 'R0.RELAY_N', 'P19.CAP']:
            x, y = ELECTRODES[key]
            self.game.place((x, y - 58))
            self.game.combat.skill_cooldowns[2] = 0
            self.assertTrue(self.game.combat.use_skill(2))
            self.advance(100)
            if 'P17.LOCK' not in self.game.flags and key == 'R0.RELAY_N':
                self.assertNotIn(key, self.game.flags)
            else:
                self.assertIn(key, self.game.flags)

    def test_sleep_and_boundary(self):
        self.game.place((7500, 8087))
        actor = self.game.encounters.live['A0.N01']
        actor.hp = 17
        for _ in range(100):
            self.game.place((6737, 8622))
            self.assertNotIn('A0.N01', self.game.encounters.live)
            self.game.place((7500, 8087))
            self.assertEqual(self.game.encounters.live['A0.N01'].hp, 17)
            view = self.world.view
            self.assertTrue(all(touches(view.render_box(u), self.world.eye) for u in view.last))
            self.assertEqual(len(view.last), len(set(view.last)))
            self.assertTrue(view.collision((7490, 8086, 7510, 8090)))
        reads = view.reads
        self.game.encounters.sync()
        self.assertEqual(reads, view.reads)

    def test_partial_and_bonus_save(self):
        self.game.dead.add('A0.N01')
        self.game.flags.add('B1.LEDGER')
        self.game.progress()
        self.assertNotIn('B1', self.game.safe)
        self.game.dead.update(self.game.roster['B1'])
        self.game.progress()
        self.start()
        self.assertNotIn('A0.N01', self.game.dead)
        self.assertEqual(self.game.waypoints, ['B1'])
        self.assertTrue(self.game.warp())
        self.assertEqual((self.hero.x, self.hero.y), tuple(ZONES['B1']['waypoint']))

    def test_both_routes(self):
        for selected in [('G0',), ('S0',), ('G0', 'S0')]:
            self.path.unlink(missing_ok=True)
            self.start()
            self.game.dead.update(self.game.opening)
            for z in ('A3', 'T0', *selected, 'E0', 'F1'):
                self.game.dead.update(self.game.roster[z])
                self.game.progress()
            self.assertTrue(self.game.complete)
            self.start()
            self.assertTrue(self.game.complete)
            self.assertEqual(len(self.game.inventory.characters), 4 + len(selected))

    def test_spawn_clearance(self):
        for z, (x, y) in PADS.items():
            body = (x - 24, y, x + 24, y + 145)
            self.assertFalse([b for b in self.world.fixed if touches(b, body)], z)
            self.assertTrue(
                any(
                    b[0] < x < b[2] and b[3] == y
                    for b, k, *_ in self.world.view.ix.values()
                    if k in ('solid', 'deck', 'oneway', 'hatch')
                ),
                z,
            )

    def test_locked_gate_sweeps_and_open_return(self):
        for uid in (
            'P10.LOCK',
            'P10.EXIT',
            'P12.LOCK',
            'P14.LOCK',
            'P16.LOCK',
            'P17.LOCK',
            'P20.LOCK',
            'P23.LOCK',
            'P25.LOCK',
            'P18.BACK',
        ):
            with self.subTest(gate=uid):
                left, bottom, right, _top = self.world.gates[uid]
                start = left - 100
                self.game.place((start, bottom + 7))
                self.hero.x = right + 100
                self.world.resolve(self.hero, start, bottom + 7)
                self.assertLessEqual(self.hero.x + 24, left)
                self.game.flags.add(uid)
                self.world.refresh(self.hero)
                self.assertNotIn(uid, self.world.closed)
                self.game.flags.discard(uid)

    def test_oneway_down_hold_and_locked_floor(self):
        self.game.place((10040, 4930))
        self.assertTrue(self.world.drop(self.hero))
        self.advance(140)
        self.assertEqual(self.hero.y, round(32.5 * 145))
        self.assertIsNone(self.world.skip)
        self.game.place((14941, 2755))
        self.assertFalse(self.world.drop(self.hero))
        self.game.flags.add('P13.LOCK')
        self.world.refresh(self.hero)
        self.assertTrue(self.world.drop(self.hero))

    def test_camera_sprite_fringe_is_not_an_attack(self):
        uid = 'A0.N01'
        self.game.place((7600, 8087))
        left, b, _right, _t = self.world.view.ix[uid][0]
        self.world.eye = (left - 1290, b - 250, left - 10, b + 470)
        self.game.encounters.sync()
        self.assertIn(uid, self.game.encounters.live)
        self.assertNotIn(self.game.encounters.live[uid], self.game.combat.enemies)
        self.world.eye = (left - 1980, b - 250, left - 700, b + 470)
        self.game.encounters.sync()
        self.assertNotIn(uid, self.game.encounters.live)

    def test_reject_duplicate_unknown_and_invalid_save(self):
        self.game.dead.update(self.game.opening)
        self.game.progress()
        data = json.loads(self.path.read_text())
        for key, value in [
            ('flags', data['flags'] + ['P99.FAKE']),
            ('dead', data['dead'] * 2),
            ('checkpoint', 'bad'),
            ('heroes', ['dummy', 'tail']),
            ('complete', ['F1']),
        ]:
            with self.subTest(key=key):
                self.path.write_text(json.dumps({**data, key: value}))
                self.start()
                self.assertIsNone(self.game.checkpoint)
                self.assertFalse(self.game.dead)
        self.path.write_text('{')
        self.start()
        self.assertIsNone(self.game.checkpoint)

    def test_bonus_does_not_clear_parent_or_unlock_warp_in_combat(self):
        self.game.flags.add('W0.BELL')
        self.game.dead.add('W0.melee306')
        self.game.progress()
        self.assertNotIn('W0', self.game.safe)
        self.game.flags.add('B1.LEDGER')
        self.game.dead.update(self.game.roster['B1'])
        self.game.progress()
        self.start()
        self.assertNotIn('W0', self.game.safe)
        self.assertIn('W0.melee306', self.game.dead)
        self.game.combat.quiet_time = 0
        self.assertFalse(self.game.warp())
        self.game.combat.quiet_time = 5
        self.hero.is_grounded = False
        self.assertFalse(self.game.warp())
        self.hero.is_grounded = True
        self.assertTrue(self.game.warp())

    def test_sensor_sequence_needs_cloak_and_correct_order(self):
        self.game.place((13340, 3480))
        self.hero.keys.add(p.SDLK_a)
        self.advance(260)
        self.assertNotIn('S1.SCAN_91', self.game.flags)
        self.game.place((12960, 3480))
        self.equip('shadow')
        self.hero.keys.add(p.SDLK_a)
        self.assertTrue(self.game.combat.use_skill(0))
        self.advance(105)
        self.assertNotIn('S1.SCAN_88.5', self.game.flags)

    def test_new_game_can_cancel_or_archive_previous_save(self):
        from game_menu import Game

        self.path.write_bytes(b'original')
        game = Game()

        def press(key):
            game.event(SimpleNamespace(type=p.SDL_KEYDOWN, key=key))

        with patch('levels.campaign.SAVE', self.path):
            press(p.SDLK_n)
            press(p.SDLK_ESCAPE)
            self.assertEqual(self.path.read_bytes(), b'original')
            press(p.SDLK_n)
            press(p.SDLK_RETURN)
            self.addCleanup(game.level.close)
            self.assertFalse(self.path.exists())
            self.assertEqual(next(self.path.parent.glob('campaign-v4-*.bak')).read_bytes(), b'original')
            self.assertEqual(game.level.zone, 'A0')
