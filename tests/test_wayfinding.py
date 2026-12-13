"""Regression coverage for route hints, trigger ranges and both campaign maps."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import pico2d as p

from levels import minimap, signals
from levels.campaign import CampaignLevel
from levels.dock import HATCHES, INTERACT, INTERACT_REQUIRES, ROOF_STEPS, STATIC, UNUSED_STEPS, ZONES
from levels.stream import touches
from levels.wayfinding import lights


class WayfindingTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        with patch('player.p.load_image'):
            self.game = CampaignLevel(save_path=Path(root.name) / 'slot.json')
        self.addCleanup(self.game.close)
        self.world = self.game.world
        self.flags = self.game.flags
        self.player = self.game.player

    def test_chart_uses_every_collision_wall_and_runtime_seal(self):
        w = self.world
        w.view.entry = True
        chart = list(minimap.geometry(w, set(ZONES)))
        self.assertCountEqual([box for _, box, k in chart if k in STATIC], w.fixed)
        self.assertEqual({u: box for u, box, k in chart if k == 'gate'}, w.gates)
        self.assertIn(('W1.westBay', (4944, 2552, 5017, 4843), 'partition'), chart)
        self.assertIn(('P10.EXIT', (14000, 4553, 14043, 5322), 'gate'), chart)
        self.assertFalse(list(minimap.geometry(w, set())))
        for z in ZONES.values():
            x, y = z['focus']
            region = (x - 2000, y - 1100, x + 2000, y + 1100)
            self.assertCountEqual(list(minimap.geometry(w, set(ZONES), region)),
                                  [row for row in chart if touches(row[1], region)])

    def test_steps_on_return_and_after_guard_match_chart_and_collision(self):
        w = self.world
        chart = lambda: {u for u, _, _ in minimap.geometry(w, set(ZONES))}
        hidden = ROOF_STEPS | UNUSED_STEPS | {'A.R03'}
        self.assertTrue(hidden.isdisjoint(chart()))
        self.assertTrue(hidden.isdisjoint(w.view.collision((0, 0, w.width, w.height))))
        w.view.gone.add('A0.N01')
        self.game.place((7500, 8087))
        self.assertIn('A.R03', chart())
        self.assertIn('A.R03', w.planes)
        self.assertTrue(ROOF_STEPS.isdisjoint(chart()))
        self.flags.add('P18.BACK')
        self.game.place((7500, 9000))
        self.assertTrue(ROOF_STEPS <= chart())
        self.assertTrue(ROOF_STEPS <= w.view.collision((0, 0, w.width, w.height)).keys())
        self.assertTrue(UNUSED_STEPS.isdisjoint(chart()))

    def test_recovery_deck_is_a_single_floor_with_a_jump_back(self):
        self.flags.update(('A0', 'A1', 'A2', 'A3', 'H0', 'T0', 'P10.LOCK', 'stern_pass'))
        self.game.place((13428, 4640))
        self.assertEqual(self.game.locate(), 'D0')
        self.assertFalse(self.world.drop(self.player))
        for i in range(165):
            if i in (0, 45):
                self.player.jump_requested = True
            if self.player.y >= 4925 and self.player.x > 13296:
                self.player.keys.add(p.SDLK_a)
            else:
                self.player.keys.clear()
            self.game.update(1 / 120)
        self.assertTrue(self.player.is_grounded)
        self.assertEqual(self.player.y, 4930)
        self.assertAlmostEqual(self.player.x, 13296, delta=4)
        self.assertNotIn('P10.EXIT', self.flags)

    def prompt(self):
        self.world.route_lights = tuple(lights(self.flags, self.world.view.gone))
        with patch('levels.signals.keycap') as cap:
            signals.draw_prompt(self.world, Mock())
        return cap.call_args.args[3:] if cap.called else ()

    def test_e_only_at_valid_unfinished_devices(self):
        for uid in INTERACT:
            with self.subTest(uid=uid):
                self.flags.clear()
                l, b, r, _ = self.world.view.ix[uid][0]
                x = (l + r) / 2
                self.game.place((x, b))
                if uid in INTERACT_REQUIRES:
                    self.assertFalse(self.prompt())
                    self.flags.add(INTERACT_REQUIRES[uid])
                self.game.place((x + 131, b))
                self.assertFalse(self.prompt())
                self.game.place((x + 130, b))
                self.assertEqual(self.prompt(), ('E',))
                self.game.interact()
                self.assertFalse(self.prompt())
                if uid == 'W1.TAG2':
                    self.assertIn('W1.TAG', self.flags)

    def test_gate_crest_matches_each_skill_at_its_trigger(self):
        self.flags.update(('A3',))
        for uid, stage, pos, mark in [
            ('H0.hatch073', (), (11620, 6380), 'plate'),
            ('P10.EXIT', ('H0', 'T0'), (13296, 4930), 'grapple'),
            ('P14.LOCK', ('D0', 'G0'), (12800, 1450), 'fracture'),
            ('P16.LOCK', ('S0',), (13340, 3480), 'cloak'),
            ('P17.LOCK', ('E0',), (8640, 1450), 'power'),
        ]:
            with self.subTest(uid=uid):
                self.flags.update(stage)
                self.game.place(pos)
                self.assertEqual(signals.gate_mark(uid, self.flags), mark)
                name, key, _ = signals.SKILLS[mark]
                self.assertEqual(self.prompt(), (key, name))
        self.flags.add('S1.SCAN_88.5')
        self.assertEqual(signals.gate_mark('P16.LOCK', self.flags), 'open')
        for gate, zone in HATCHES.items():
            self.assertTrue(minimap.unlocked(gate, {zone}))

    def test_route_turns_after_tail_and_stays_on_real_surfaces(self):
        flags = {'A3', 'H0'}
        gone = set().union(*self.game.roster.values())
        self.assertIn((6760, 4930, 'west'), set(lights(flags, gone)))
        flags.add('T0')
        self.assertIn((6760, 4930, 'east'), set(lights(flags, gone)))
        floors = self.world.fixed + tuple(self.world.gates.values()) + tuple(
            box for uid, (box, k, *_) in self.world.view.ix.items()
            if k == 'oneway' and uid not in UNUSED_STEPS
        )
        progress = set()
        for flag in ('start', 'A0', 'A1', 'A2', 'A3', 'H0', 'T0', 'D0', 'G0', 'G1',
                     'S0', 'S1', 'E0', 'R0.RELAY_W', 'P18.BACK', 'P19.CAP',
                     'F0.LOCK_J', 'F0.anchor142', 'F0'):
            progress.add(flag)
            for x, y, symbol in lights(progress, gone):
                self.assertTrue(any(l <= x <= r and y == t for l, _, r, t in floors),
                                (flag, x, y, symbol))
        self.assertFalse(list(lights({'F1'}, gone)))
