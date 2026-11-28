import unittest
from types import SimpleNamespace
import pico2d as p
from unittest.mock import patch, Mock
from levels.tutorial import TutorialLevel


class TutorialTests(unittest.TestCase):
    def setUp(self):
        with patch('player.p.load_image', return_value=Mock()):
            self.level = TutorialLevel()
        self.world, self.player, self.combat = self.level.world, self.level.player, self.level.combat
        self.combat.quiet_time = 4.0

    def test_dummy_and_spawn_surface(self):
        self.assertEqual(self.player.character.name, 'dummy')
        self.assertTrue(any(l < self.player.x < r and t == self.player.y
                            for l, b, r, t in self.world.walls))
        self.assertEqual(len(self.combat.enemies), 9)

    def test_boss_unlocks_two_selectable_characters(self):
        self.level.update_objectives()
        self.assertIsNone(self.level.inventory)
        boss = next(enemy for enemy in self.combat.enemies if enemy.kind == 'chain_boss')
        boss.hurt(boss.hp)
        self.level.update_objectives()
        inventory = self.level.inventory
        with patch('player.p.load_image', return_value=Mock()):
            for key, expected in ((p.SDLK_TAB, 'dummy'), (p.SDLK_2, 'chain'),
                                  (p.SDLK_3, 'chain'), (p.SDLK_1, 'dummy')):
                inventory.handle_event(SimpleNamespace(type=p.SDL_KEYDOWN, key=key),
                                       self.player, self.combat)
                self.assertEqual(self.player.character.name, expected)

    def test_gate_requires_regular_enemies_and_completion_requires_boss(self):
        regular = [e for e in self.combat.enemies if e.kind != 'chain_boss']
        boss = next(e for e in self.combat.enemies if e.kind == 'chain_boss')
        for enemy in regular[:-1]:
            enemy.hp = 0
        self.level.update_objectives()
        self.assertEqual(self.level.remaining_enemies, 1)
        self.assertIn(self.world.gate, self.world.walls)
        regular[-1].hp = 0
        self.level.update_objectives()
        self.assertGreater(boss.hp, 0)
        self.assertEqual(self.level.remaining_enemies, 0)
        self.assertTrue(self.world.opened)
        self.assertNotIn(self.world.gate, self.world.walls)
        # Entering the gate must not freeze combat while the boss is alive.
        self.player.x, self.player.y = 551 * 6, 1100
        self.level.update_objectives()
        self.assertFalse(self.level.complete)
        boss.hp = 0
        self.level.update_objectives()
        self.assertTrue(self.level.complete)

    def test_trap_damage_stays_in_place_and_has_own_cooldown(self):
        left, bottom, right, top = self.world.hazards[0]
        self.player.x, self.player.y = (left+right)/2, bottom
        position = self.player.x, self.player.y
        self.player.dash_remaining = .02
        self.level.update_objectives()
        self.assertEqual((self.combat.shield, self.combat.hazard_cooldown), (100, 0))
        self.player.dash_remaining = 0.
        self.level.update_objectives()
        self.level.update_objectives()
        self.assertEqual((self.combat.hp, self.combat.shield), (50, 85))
        self.assertEqual((self.player.x, self.player.y), position)
        self.assertEqual(self.combat.invulnerable, 0)
        self.combat.enemies.clear()
        self.combat.update(1)
        self.player.x, self.player.y = position
        self.level.update_objectives()
        self.assertEqual(self.combat.shield, 70)


if __name__ == '__main__':
    unittest.main()
