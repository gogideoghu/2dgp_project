import ctypes
import os
import unittest
from unittest.mock import Mock, patch

import pico2d as p
from display import canvas, game_canvas
from levels.sandbox import SandboxLevel
from combat import Enemy
from boss import ChainBoss, GauntletBoss
import settings as s
from visibility import Sight, shadow_span


class VisibilityTests(unittest.TestCase):
    @patch('player.p.load_image')
    def test_closed_gate_blocks_acquisition_and_interrupts_windup(self, _images):
        level = SandboxLevel()
        player, world, arena = level.player, level.world, level.combat
        player.x = 1506
        for enemy in (Enemy(1440, 'melee'), Enemy(1440, 'ranged'),
                      ChainBoss(world, 1440, s.GROUND_Y), GauntletBoss(world, 1440, s.GROUND_Y)):
            with self.subTest(enemy=enemy.kind):
                arena.projectiles.clear()
                for opened in (False, True, False, True):
                    world.update_sensor(opened, player.get_bb())
                    for _ in range(4 if opened else 100):
                        enemy.update(1/120, arena)
                    self.assertEqual(enemy.targets_player, opened)
                    if opened:
                        self.assertIn(enemy.state, ('windup', 'skill_warning'))
                    else:
                        self.assertIn(enemy.state, ('idle', 'waiting'))
                        self.assertEqual(arena.projectiles, [])

    def test_platform_blocks_downward_sight_and_can_be_seen_past_its_edge(self):
        wall = (10, 20, 30, 30)
        self.assertEqual(shadow_span((20, 40), wall, 10), (-10, 50))
        self.assertIsNone(shadow_span((20, 40), wall, 35))
        self.assertIsNone(shadow_span((20, 40), wall, 60))
        self.assertEqual(shadow_span((40, 25), wall, 25), (-float('inf'), 30))

    def test_gate_hides_enemy_and_blends_fog_until_opened(self):
        def pixel(x, y):
            color = (ctypes.c_uint8 * 4)()
            area = p.SDL_Rect(x, 719-y, 1, 1)
            self.assertEqual(p.SDL_RenderReadPixels(canvas.renderer, area, p.SDL_PIXELFORMAT_RGBA32, color, 4), 0)
            return color[0]

        with patch.dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'), game_canvas(True):
            level = SandboxLevel()
            world, player, combat = level.world, level.player, level.combat
            player.x = 1400
            world.follow(player)
            enemy = combat.enemies[0]
            enemy.x = 1510
            combat.enemies = [enemy]
            for opened in (False, True):
                world.update_sensor(opened, player.get_bb())
                sight = Sight(player, world)
                self.assertEqual(sight.visible(enemy.x, enemy.y+55), opened)
                p.SDL_SetRenderDrawColor(canvas.renderer, 200, 200, 200, 255)
                p.SDL_RenderClear(canvas.renderer)
                sight.draw_fog()
                self.assertEqual(pixel(640, 175), 200)
                behind = pixel(int(enemy.x-world.camera_x), 175)
                if opened:
                    self.assertEqual(behind, 200)
                else:
                    self.assertTrue(90 < behind < 190)
                with patch.object(enemy, 'draw_sprite') as sprite:
                    combat.draw(Mock(), world.camera_x, world.camera_y, sight=sight)
                    self.assertEqual(sprite.called, opened)
