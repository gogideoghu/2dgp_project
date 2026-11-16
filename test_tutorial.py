import unittest
from unittest.mock import patch, Mock
from tutorial import create_session


class TutorialTests(unittest.TestCase):
    def setUp(self):
        with patch('player.p.load_image', return_value=Mock()):
            self.world, self.player, self.combat = create_session()

    def test_dummy_and_spawn_surface(self):
        self.assertEqual(self.player.character.name, 'dummy')
        self.assertTrue(any(l < self.player.x < r and t == self.player.y
                            for l, b, r, t in self.world.walls))
        self.assertEqual(len(self.combat.enemies), 9)

    def test_gate_requires_all_regular_enemies_but_not_boss(self):
        regular = [e for e in self.combat.enemies if e.kind != 'chain_boss']
        boss = next(e for e in self.combat.enemies if e.kind == 'chain_boss')
        for enemy in regular[:-1]:
            enemy.hp = 0
        self.world.update(self.combat)
        self.assertEqual(self.world.remaining_gate_enemies(self.combat), 1)
        self.assertIn(self.world.gate, self.world.walls)
        regular[-1].hp = 0
        self.world.update(self.combat)
        self.assertGreater(boss.hp, 0)
        self.assertEqual(self.world.remaining_gate_enemies(self.combat), 0)
        self.assertTrue(self.world.opened)
        self.assertNotIn(self.world.gate, self.world.walls)
        # Entering the gate must not freeze combat while the boss is alive.
        self.player.x, self.player.y = 551 * 6, 1100
        self.world.update(self.combat)
        self.assertFalse(self.world.complete)
        boss.hp = 0
        self.world.update(self.combat)
        self.assertTrue(self.world.complete)

    def test_trap_damage_and_respawn(self):
        left, bottom, right, top = self.world.hazards[0]
        self.player.x, self.player.y = (left+right)/2, bottom
        hp = self.combat.hp
        self.world.update(self.combat)
        self.assertEqual(self.combat.hp, hp-15)
        self.assertEqual((self.player.x, self.player.y), self.world.checkpoint)


if __name__ == '__main__':
    unittest.main()
