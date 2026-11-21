import unittest
from unittest.mock import patch
from tutorial import create_session
from characters import ATLAS_MANIFEST


class BossTests(unittest.TestCase):
    def test_hits_deal_damage_without_interrupting_boss_pattern(self):
        with patch('player.p.load_image'):
            _, _, combat = create_session()
        boss = combat.enemies[-1]
        boss.phase('windup')
        boss.elapsed = .5
        boss.hurt(10)
        boss.hurt(15, stun=1.0)
        self.assertEqual((boss.hp, boss.state, boss.elapsed), (425, 'windup', .5))
        boss.hurt(425)
        self.assertEqual((boss.hp, boss.state), (0, 'dead'))

    def test_repeated_terrain_pattern(self):
        with patch('player.p.load_image'):
            world, player, combat = create_session()
        boss = combat.enemies[-1]
        player.x, player.y = 2700, 80
        combat.hp = 10000
        seen = set()
        for _ in range(120*60):
            boss.update(1/120, combat)
            seen.add(boss.state)
            if boss.actor.wall_side:
                seen.add('wall')
            if boss.actor.dash_remaining:
                seen.add('dash')
        self.assertTrue({'climb', 'windup', 'leap', 'slam', 'slam_recovery', 'wall', 'dash'} <= seen, seen)
        self.assertGreaterEqual(boss.cycles, 3)
        boss.hp = 0
        before = (boss.x, boss.y)
        boss.update(1, combat)
        self.assertEqual(before, (boss.x, boss.y))

    def test_recovery_matches_body_scale_and_ground(self):
        left, bottom, width, height = ATLAS_MANIFEST['chain']['content_bounds']['air_combat.5']
        self.assertEqual(bottom, 128)
        reference = ATLAS_MANIFEST['chain']['frame_reference_heights']['air_combat.5']
        self.assertAlmostEqual(height, reference * .85)
        self.assertAlmostEqual(width/height, 700/715)
