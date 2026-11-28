import unittest
from unittest.mock import patch

from characters import CHARACTERS
from combat import Combat, Enemy
from player import Player
from vessel_skills import SKILLS
from levels.sandbox import SandboxWorld
import settings as s


class VesselSkillTests(unittest.TestCase):
    def setup_arena(self, name):
        with patch('player.p.load_image'):
            self.body = Player(next(c for c in CHARACTERS if c.name == name))
        self.world = self.body.world = SandboxWorld()
        self.world.walls = ()
        self.body.x, self.body.y = 500, s.GROUND_Y
        self.body.is_grounded = True
        self.arena = Combat(self.body)
        self.arena.enemies = []

    def enemy(self, x):
        target = Enemy(x, 'melee')
        target.hp = 200
        target.set_state('stunned', 4)
        self.arena.enemies.append(target)
        return target

    def advance(self, duration):
        for _ in range(round(duration*120)):
            self.arena.update(1/120)

    def test_every_new_skill_enters_plays_and_recovers(self):
        for character in CHARACTERS:
            for slot, name in enumerate(character.skills):
                if name not in SKILLS:
                    continue
                with self.subTest(name=name):
                    self.setup_arena(character.name)
                    self.assertTrue(self.arena.use_skill(slot))
                    self.assertFalse(self.arena.use_skill(slot))
                    spec = SKILLS[name]
                    poses = {character.combat_pose(name, spec.duration*i/12, True, 0)
                             for i in range(12)}
                    self.assertGreater(len(poses), 1)
                    self.advance(spec.duration+.03)
                    self.assertEqual(self.arena.state, 'idle')

    def test_wave_pierces_each_enemy_once_and_stops_at_wall(self):
        self.setup_arena('dummy')
        targets = [self.enemy(x) for x in (600, 790, 975)]
        self.world.walls = ((900, s.GROUND_Y, 916, s.GROUND_Y+180),)
        self.arena.use_skill(0)
        self.advance(.95)
        self.assertEqual([e.hp for e in targets], [187.5, 187.5, 200])
        self.assertEqual(self.body.x, 500)
        self.assertFalse(self.arena.waves)

    def test_wave_recasts_at_basic_attack_interval_without_interrupting_windup(self):
        self.setup_arena('dummy')
        enemy = self.enemy(535)
        enemy.set_state('windup', 1.)
        self.arena.use_skill(0)
        self.advance(26/120)
        self.assertFalse(self.arena.use_skill(0))
        self.advance(1/120)
        self.assertTrue(self.arena.use_skill(0))
        self.assertEqual(enemy.hp, 200-self.arena.weapon.damage/2)
        self.assertEqual(enemy.state, 'windup')
        self.assertAlmostEqual(enemy.timer, 1.-27/120)
        self.advance(.2)
        self.assertEqual(enemy.hp, 200-self.arena.weapon.damage)

    def test_rising_slash_carries_target_and_respects_boss_immunity(self):
        self.setup_arena('dummy')
        target, boss = self.enemy(554), self.enemy(580)
        boss.ignores_hit_stun = True
        self.arena.use_skill(1)
        self.advance(.38)
        self.assertGreater(self.body.y, s.GROUND_Y+100)
        self.assertAlmostEqual(target.y, self.body.y, delta=1)
        self.assertEqual(boss.y, s.GROUND_Y)
        self.assertEqual((target.hp, boss.hp), (168, 168))
        self.advance(.9)
        self.assertEqual(target.y, s.GROUND_Y)

    def test_spin_pushes_and_hits_four_times_in_input_direction(self):
        import pico2d as p
        self.setup_arena('dummy')
        target = self.enemy(450)
        self.world.walls = ((278, s.GROUND_Y, 300, s.GROUND_Y+180),)
        self.body.keys.add(p.SDLK_LEFT)
        self.arena.use_skill(2)
        self.advance(.1)
        self.assertEqual(target.hp, 189)
        self.assertLess(target.x, 450)
        self.advance(.48)
        self.assertEqual(target.hp, 156)
        self.assertGreaterEqual(target.get_bb()[0], 300)
        self.assertLess(self.body.x, 400)

    def test_spin_hits_both_sides_and_dash_hits_multiple_enemies(self):
        self.setup_arena('tail')
        a, b = self.enemy(421), self.enemy(585)
        self.arena.use_skill(1)
        self.advance(.56)
        self.assertEqual((a.hp, b.hp), (164, 164))
        a.x, b.x = 565, 686
        self.world.walls = ((740, s.GROUND_Y, 770, s.GROUND_Y+200),)
        self.arena.use_skill(2)
        self.advance(.36)
        self.assertEqual((a.hp, b.hp), (134, 134))
        self.assertLessEqual(self.body.get_bb()[2], 740)

    def test_airborne_hook_attaches_to_marked_anchor(self):
        self.setup_arena('tail')
        self.world.install_skill_objects()
        ax, ay = self.world.anchors[0]
        self.body.x = ax-60
        self.body.y = ay-s.TAIL_GRAPPLE_HAND_Y
        self.body.is_grounded = False
        self.arena.use_skill(0)
        self.advance(.025)
        self.assertEqual(self.arena.state, 'grapple_pull')
        self.assertEqual((self.arena.grapple['x'], self.arena.grapple['y']), (ax, ay))

    def test_cloak_bypasses_sensor_and_ambushes(self):
        self.setup_arena('shadow')
        self.world.install_skill_objects()
        self.body.x = 1410
        enemy = self.enemy(1455)
        enemy.set_state('idle')
        self.arena.use_skill(0)
        self.advance(.25)
        self.assertFalse(enemy.targets_player)
        self.assertNotIn(self.world.sensor_gate, self.world.walls)
        self.arena.start_basic_attack()
        self.advance(.4)
        self.assertEqual(enemy.hp, 157)
        self.assertIn(self.world.sensor_gate, self.world.walls)

    def test_shadow_step_and_back_attack(self):
        self.setup_arena('shadow')
        enemy = self.enemy(606)
        self.arena.use_skill(1)
        self.arena.receive_hit(enemy)
        self.advance(.18)
        self.assertGreater(self.body.x, enemy.x)
        self.body.facing = -1
        second = self.enemy(enemy.x-15)
        self.arena.use_skill(2)
        self.advance(.31)
        self.assertEqual(enemy.hp, 200)
        self.advance(.25)
        self.assertEqual(enemy.hp, 135)
        self.assertEqual(second.hp, 200)

    def test_orb_wall_trail_and_power_node(self):
        self.setup_arena('shock')
        wall = (590, s.GROUND_Y, 603, s.GROUND_Y+150)
        self.world.install_power_gate((545, s.GROUND_Y+58), wall)
        enemy = self.enemy(630)
        self.arena.use_skill(0)
        self.advance(.8)
        self.assertEqual(enemy.hp, 200)
        self.arena.use_skill(2)
        self.advance(.75)
        self.assertTrue(self.world.powered)
        self.assertNotIn(wall, self.world.walls)
        self.arena.use_skill(0)
        self.advance(.6)
        self.assertEqual(enemy.hp, 134)
        self.arena.use_skill(1)
        self.advance(.36)
        self.assertTrue(self.arena.trails)
        self.assertLess(enemy.hp, 134)
        self.advance(.7)
        self.assertFalse(self.arena.trails)

    def test_heavy_breaks_marked_wall_only(self):
        self.setup_arena('gauntlet')
        self.world.install_skill_objects()
        self.body.x = 325
        wall = self.world.fragile_wall
        self.arena.use_skill(2)
        self.advance(s.GAUNTLET_HEAVY_WINDUP+.05)
        self.assertNotIn(wall, self.world.walls)
        self.assertIn(self.world.sensor_gate, self.world.walls)

