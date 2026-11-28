import unittest
from unittest.mock import patch

import settings as s
from boss import ChainBoss, GauntletBoss
from combat import Enemy, PARRY_CUE_LEAD, shot_delay
from levels.sandbox import SandboxLevel


class ParryCueTests(unittest.TestCase):
    @patch('player.p.load_image')
    def test_pressing_on_first_flash_parries_actual_hit(self, _images):
        for kind in ('melee', 'ranged', 'chain', 'gauntlet'):
            with self.subTest(kind=kind):
                level = SandboxLevel()
                arena = level.combat
                if kind == 'chain':
                    enemy = ChainBoss(level.world, 2000, s.GROUND_Y)
                elif kind == 'gauntlet':
                    enemy = GauntletBoss(level.world, 2000, s.GROUND_Y)
                else:
                    enemy = Enemy(2000, kind)
                level.player.x = enemy.x + (300 if kind == 'ranged' else 60)
                arena.enemies = [enemy]
                pressed = False
                for _ in range(240):
                    delays = [enemy.time_to_hit(arena)]
                    delays.extend(shot_delay(arena, *shot[:3]) for shot in arena.projectiles)
                    if not pressed and min(delays) <= PARRY_CUE_LEAD:
                        if kind == 'ranged':
                            self.assertTrue(arena.projectiles)
                        self.assertTrue(arena.try_parry())
                        pressed = True
                    arena.update(1/120)
                    if arena.parry_success_timer > 0:
                        break
                self.assertTrue(pressed)
                self.assertGreater(arena.parry_success_timer, 0)
                self.assertEqual(arena.shield, arena.max_shield)
