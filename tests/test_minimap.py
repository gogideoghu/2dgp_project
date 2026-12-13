"""V4 minimap rendering, discovery and HUD visibility."""

import os
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import Mock, patch

import pico2d as p

from display import game_canvas
from levels import minimap
from levels.campaign import CampaignLevel, ZONES
from levels.dock import CYAN


class MinimapTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        folder = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch.dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'))
        stack.enter_context(game_canvas(True))
        self.level = CampaignLevel(save_path=Path(folder) / 'slot.json')
        stack.callback(self.level.close)
        self.world, self.player = self.level.world, self.level.player

    def draw(self):
        with (
            patch.object(p, 'draw_rectangle', wraps=p.draw_rectangle) as boxes,
            patch.object(self.world.art, 'sprite', wraps=self.world.art.sprite) as icons,
        ):
            minimap.draw_minimap(self.world, self.player, self.level.seen, self.level.waypoints)
        return [call.args for call in boxes.call_args_list], [call.args for call in icons.call_args_list]

    def test_discovery_and_boss_mask_do_not_stream_new_objects(self):
        self.level.place((11950, 8722))
        view = self.world.view
        before = (view.reads, view.bytes_read, set(view.active))
        unknown, _ = self.draw()
        self.level.seen.update(('A2', 'A3'))
        hidden, _ = self.draw()
        self.assertGreater(len(hidden), len(unknown))
        self.assertFalse(minimap.charted(view, self.level.seen, 'A.P03'))
        view.entry = True
        self.assertTrue(minimap.charted(view, self.level.seen, 'A.P03'))
        revealed, _ = self.draw()
        self.assertGreater(len(revealed), len(hidden))
        self.assertEqual((view.reads, view.bytes_read, set(view.active)), before)

    def test_gate_and_waypoint_updates_are_immediate(self):
        self.level.place((11950, 8722))
        self.level.seen = {'A2'}
        closed, _ = self.draw()
        self.assertIn(minimap.LOCKED, [box[4:7] for box in closed])
        self.level.flags.add('A.HATCH01')
        opened, _ = self.draw()
        self.assertIn(CYAN, [box[4:7] for box in opened])
        self.assertNotIn(minimap.LOCKED, [box[4:7] for box in opened])
        self.level.place(ZONES['B1']['revive'])
        self.level.seen.add('B1')
        self.assertEqual([i[0] for i in self.draw()[1]], ['position'])
        self.level.safe.update(('B1', 'B2'))
        self.assertEqual([i[0] for i in self.draw()[1]], ['bonus', 'position'])

    def test_marker_moves_alone_during_jump_and_fast_fall(self):
        start, marker = self.draw()
        self.player.jump_requested = True
        for _ in range(46):
            self.level.update(1 / 120)
        raised, air = self.draw()
        self.assertEqual(raised, start)
        self.assertGreater(air[-1][2], marker[-1][2])
        self.player.fast_fall_requested = True
        for _ in range(35):
            self.level.update(1 / 120)
        self.assertTrue(self.player.is_grounded)
        self.assertEqual(self.draw(), (start, marker))

    def test_crop_and_marker_stay_in_the_upper_right_across_all_zones(self):
        self.level.seen = set(ZONES)
        self.level.safe = set(ZONES)
        for zone, data in ZONES.items():
            with self.subTest(zone=zone):
                self.level.place(data['focus'])
                boxes, icons = self.draw()
                for l, b, r, t, *_ in boxes:
                    self.assertTrue(1024 <= l <= r < 1280 and 555 <= b <= t < 720)
                for name, x, y, *_ in icons:
                    self.assertTrue(minimap.LEFT < x < minimap.RIGHT)
                    self.assertTrue(minimap.BOTTOM < y < minimap.TOP)
                self.assertEqual(icons[-1][0], 'position')

    def test_only_drawn_in_active_play(self):
        f = Mock()
        level = self.level
        with patch.object(minimap, 'draw_minimap', wraps=minimap.draw_minimap) as draw:
            level.draw(f)
            f.draw.assert_not_called()
            draw.assert_called_once()
            draw.reset_mock()
            level.map_open = True
            level.draw(f)
            level.map_open = False
            level.inventory.is_open = True
            level.draw(f)
            level.inventory.is_open = False
            level.combat.hp = 0
            level.draw(f)
            level.combat.hp = 50
            level.complete = True
            level.draw(f)
            draw.assert_not_called()
