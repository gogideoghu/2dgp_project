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

    def test_gate_requires_every_enemy(self):
        for enemy in self.combat.enemies[:-1]:
            enemy.hp = 0
        self.world.update(self.combat)
        self.assertIn(self.world.gate, self.world.walls)
        self.combat.enemies[-1].hp = 0
        self.world.update(self.combat)
        self.assertTrue(self.world.opened)
        self.assertNotIn(self.world.gate, self.world.walls)

    def test_trap_damage_and_respawn(self):
        left, bottom, right, top = self.world.hazards[0]
        self.player.x, self.player.y = (left+right)/2, bottom
        hp = self.combat.hp
        self.world.update(self.combat)
        self.assertEqual(self.combat.hp, hp-15)
        self.assertEqual((self.player.x, self.player.y), self.world.checkpoint)


if __name__ == '__main__':
    unittest.main()
