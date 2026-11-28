import unittest
from unittest.mock import patch
from types import SimpleNamespace
import pico2d as p
import settings as s
from player import Player
from combat import Combat, Enemy, ENEMY_HP
from characters import CHARACTERS
from levels.sandbox import SandboxLevel, SandboxWorld


class AirAttackTests(unittest.TestCase):
    def make(self, index):
        with patch('player.p.load_image'):
            player = Player()
            player.equip_character(CHARACTERS[index])
        combat = Combat(player)
        combat.enemies = []
        player.is_grounded = False
        player.y = 400
        return player, combat

    def attack(self, player, combat):
        event = SimpleNamespace(type=p.SDL_KEYDOWN, key=p.SDLK_u)
        combat.handle_event(event)
        player.handle_event(event)

    def test_tail_rises_less_than_jump_and_hits(self):
        player, combat = self.make(2)
        enemy = Enemy(player.x+60, 'melee')
        enemy.y = 450
        combat.enemies = [enemy]
        self.attack(player, combat)
        peak = player.y
        for _ in range(60):
            combat.update(1/120)
            peak = max(peak, player.y)
        self.assertAlmostEqual(peak-400, s.TAIL_ATTACK_RISE, delta=1)
        self.assertLess(peak-400, s.JUMP_HEIGHT)
        self.assertEqual(enemy.hp, ENEMY_HP-combat.weapon.damage)

    def test_chain_landing_hits_both_sides_once(self):
        player, combat = self.make(1)
        combat.enemies = [Enemy(player.x-120, 'melee'), Enemy(player.x+120, 'melee'),
                          Enemy(player.x+250, 'melee')]
        self.attack(player, combat)
        combat.update(1/120)
        self.assertLess(player.vy, -1000)
        self.assertTrue(all(e.hp == ENEMY_HP for e in combat.enemies))
        for _ in range(40):
            combat.update(1/120)
        self.assertEqual([e.hp for e in combat.enemies], [35, 35, 75])
        self.assertEqual(player.y, s.GROUND_Y)

    def test_platform_slam_and_ground_attack(self):
        player, combat = self.make(1)
        player.world = SandboxWorld()
        player.x = 1315
        self.attack(player, combat)
        for _ in range(30):
            combat.update(1/120)
        self.assertEqual(player.y, s.GROUND_Y+140)
        self.assertIsNotNone(combat.impact_box)
        player.keys.clear()
        combat.state = 'idle'
        self.attack(player, combat)
        self.assertEqual(combat.state, 'attack')

    def test_enemies_and_projectiles_use_world(self):
        with patch('player.p.load_image'):
            level = SandboxLevel()
        player, combat = level.player, level.combat
        self.assertEqual(len(combat.enemies), 6)
        combat.projectiles = [[2000, 145, 330]]
        combat.update(1/120)
        self.assertEqual(len(combat.projectiles), 1)
        combat.projectiles = [[2590, 145, 330]]
        combat.update(.02)
        self.assertEqual(combat.projectiles, [])
        enemy = Enemy(2577, 'melee')
        player.x = 2800
        enemy.update(.1, combat)
        self.assertLessEqual(enemy.x+23, 2600)
