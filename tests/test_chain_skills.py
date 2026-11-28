import unittest
from unittest.mock import patch

from characters import CHARACTERS
from combat import Combat, ENEMY_HP, Enemy
from player import Player
import settings as s
from levels.sandbox import SandboxWorld
from boss import ChainBoss


class ChainSkillTests(unittest.TestCase):
    def setUp(self):
        self.loader = patch('player.p.load_image')
        self.loader.start()
        self.addCleanup(self.loader.stop)
        self.player = Player()
        self.player.equip_character(CHARACTERS[1])
        self.player.world = SandboxWorld()
        self.player.x = 1900
        self.combat = Combat(self.player)
        self.combat.enemies = []

    def advance(self, seconds):
        for _ in range(round(seconds * 120)):
            self.combat.update(1 / 120)

    def boss_cast(self, boss, skill):
        boss.pending = skill
        boss.phase('skill_warning')
        self.advance(s.CHAIN_BOSS_WARNING + .02)

    def test_boss_wall_dash_and_death_cleanup(self):
        boss = ChainBoss(self.player.world, self.player.x-110, self.player.y)
        self.combat.enemies = [boss]
        self.boss_cast(boss, 'chain_wall')
        self.assertEqual(self.combat.shield, 75-16)
        self.advance(.65)
        self.boss_cast(boss, 'chain_dash')
        self.advance(.24)
        self.assertEqual((self.combat.hp, self.combat.shield), (50, 75-16-13-16))
        self.assertEqual(self.combat.state, 'hurt')
        boss.hurt(boss.hp)
        self.assertFalse(self.player.world.chain_walls)

    def test_boss_rise_slam_combo(self):
        boss = ChainBoss(self.player.world, self.player.x-65, self.player.y)
        self.combat.enemies = [boss]
        boss.skill_turn = 1
        self.boss_cast(boss, 'chain_rise')
        self.advance(.20)
        self.assertGreater(self.player.y, s.GROUND_Y)
        seen = set()
        for _ in range(130):
            self.combat.update(1/120)
            seen.add(boss.state)
        self.assertTrue({'slam','slam_recovery'} <= seen, seen)
        self.assertLess(self.combat.shield, 75-s.CHAIN_RISE_DAMAGE)

    def test_i_rise_lifts_a_hit_enemy(self):
        enemy = Enemy(self.player.x + 65, 'melee')
        self.combat.enemies = [enemy]
        self.assertTrue(self.combat.use_skill(0))
        self.advance(.08)
        self.assertEqual(enemy.hp, ENEMY_HP - s.CHAIN_RISE_DAMAGE)
        self.assertGreater(enemy.y, s.GROUND_Y)
        self.assertGreater(self.player.y, s.GROUND_Y)

    def test_attack_breaks_own_wall_only_on_forward_active_hit(self):
        self.combat.use_skill(1)
        wall = self.combat.chain_walls[0]['bounds']
        self.player.x = wall[0]-60
        self.combat.state, self.combat.elapsed = 'attack', 0
        self.combat.attack_facing = -1
        self.advance(.12)
        self.assertTrue(self.combat.chain_walls)
        self.combat.attack_facing = 1
        self.combat.elapsed = 0
        self.advance(.05)
        self.assertTrue(self.combat.chain_walls)
        self.advance(.07)
        self.assertNotIn(wall, self.player.world.walls)
        self.assertFalse(self.player.world.chain_walls)
        self.assertFalse(self.combat.chain_walls)

    def test_shift_breaks_own_wall_on_contact(self):
        self.combat.use_skill(1)
        wall = self.combat.chain_walls[0]['bounds']
        self.advance(.25)
        self.player.x = wall[0]-80
        self.player.dash_requested = True
        self.advance(.025)
        self.assertTrue(self.combat.chain_walls)
        self.advance(.08)
        self.assertFalse(self.player.world.chain_walls)

    def test_rise_and_nearest_free_site_on_both_sides(self):
        for facing in (-1, 1):
            self.player.facing = facing
            center = self.player.x + facing*s.CHAIN_WALL_DISTANCE
            obstacle = (center-20, s.GROUND_Y, center+20, s.GROUND_Y+300)
            self.player.world.walls = (obstacle,)
            self.combat.skill_cooldowns[1] = 0
            self.combat.use_skill(1)
            record = self.combat.chain_walls[0]
            l, b, r, t = record['bounds']
            self.assertEqual(r if facing == 1 else l, obstacle[0] if facing == 1 else obstacle[2])
            self.assertEqual(t-b, 1)
            self.combat.update_chain_walls(s.CHAIN_WALL_RISE_TIME/2)
            self.assertAlmostEqual(record['bounds'][3]-b, s.CHAIN_WALL_HEIGHT/2)
            self.combat.update_chain_walls(s.CHAIN_WALL_RISE_TIME)
            self.assertEqual(record['bounds'][3]-b, s.CHAIN_WALL_HEIGHT)
            self.combat.cancel_chain_skills(clear_walls=True)
            self.assertEqual(self.player.world.walls, (obstacle,))

    def test_rising_wall_pushes_an_enemy_and_boss_wall_pushes_player(self):
        enemy = Enemy(self.player.x+s.CHAIN_WALL_DISTANCE+5, 'melee')
        self.combat.enemies = [enemy]
        self.combat.use_skill(1)
        self.assertEqual(enemy.get_bb()[0], self.combat.chain_walls[0]['bounds'][2])
        boss = ChainBoss(self.player.world, self.player.x-s.CHAIN_WALL_DISTANCE, self.player.y)
        self.combat.enemies.append(boss)
        self.boss_cast(boss, 'chain_wall')
        wall = boss.chain_walls[0]['bounds']
        self.assertTrue(self.player.get_bb()[2] <= wall[0] or self.player.get_bb()[0] >= wall[2])

    def test_j_wall_is_temporary_collision_geometry_and_damages_forward(self):
        enemy = Enemy(self.player.x + 100, 'melee')
        self.combat.enemies = [enemy]
        self.assertTrue(self.combat.use_skill(1))
        self.assertEqual(len(self.combat.chain_walls), 1)
        bounds = self.combat.chain_walls[0]['bounds']
        self.assertIn(bounds, self.player.world.walls)
        self.assertEqual(enemy.hp, ENEMY_HP - s.CHAIN_WALL_DAMAGE)
        self.advance(s.CHAIN_WALL_DURATION + .1)
        self.assertNotIn(bounds, self.player.world.walls)

    def test_k_dash_pushes_into_generated_wall_for_bonus_damage_and_stun(self):
        self.assertTrue(self.combat.use_skill(1))
        self.combat.state, self.combat.elapsed = 'idle', 0
        self.combat.skill_cooldowns[1] = 0
        enemy = Enemy(self.player.x + 70, 'melee')
        self.combat.enemies = [enemy]
        self.assertTrue(self.combat.use_skill(2))
        self.advance(.30)
        self.assertEqual(enemy.hp, ENEMY_HP - s.CHAIN_DASH_DAMAGE - s.CHAIN_DASH_WALL_DAMAGE)
        self.assertEqual(enemy.state, 'stunned')
        self.assertFalse(self.combat.chain_walls)

    def test_air_slam_grab_tracks_an_airborne_enemy_to_landing(self):
        self.player.y, self.player.is_grounded = 400, False
        enemy = Enemy(self.player.x, 'melee')
        enemy.y = 320
        self.combat.enemies = [enemy]
        self.combat.state = 'slam'
        self.advance(.05)
        self.assertIs(self.combat.chain_slam_target, enemy)
        self.advance(.5)
        self.assertEqual(self.player.y, s.GROUND_Y)
        self.assertIsNone(self.combat.chain_slam_target)


if __name__ == '__main__':
    unittest.main()
