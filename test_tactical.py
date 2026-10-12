import copy
import random
import unittest
from game_model import Game
from tactical_policy import tactical_policy, routes


class TacticalTests(unittest.TestCase):
    def test_walking_approach_does_not_stall_at_spawn(self):
        game = Game(0)
        self.assertEqual(tactical_policy(game, random.Random(0), False)[0], 'move')

    def test_reserves_attack_cost(self):
        game = Game(0)
        game.players[0].position = (0, 0)
        game.players[1].position = (3, 0)
        rng = random.Random(0)
        attacks = 0
        while game.players[0].cost:
            decision = tactical_policy(game, rng, False)
            if not decision:
                break
            self.assertTrue(game.act(*decision))
            attacks += decision[0] == 'attack'
        self.assertGreaterEqual(attacks, 1)
        self.assertLess(game.players[1].hp, game.players[1].max_hp)

    def test_claim_teleport_attack_combo(self):
        game = Game(0)
        game.players[0].position = (-2, 0)
        game.players[1].position = (2, 0)
        for tile in [(-2, 0), (-2, 1), (-2, 2), (-3, 0), (-3, 1), (-3, 2)]:
            game.tiles[tile].owner = 0
        rng = random.Random(0)
        actions = []
        while game.players[0].cost:
            decision = tactical_policy(game, rng)
            if not decision:
                break
            self.assertTrue(game.act(*decision))
            actions.append(decision[0])
        self.assertIn('claim', actions)
        self.assertIn('teleport', actions)
        self.assertIn('attack', actions)

    def test_existing_teleport_route(self):
        game = Game(0)
        game.players[0].position = (1, 0)
        game.tiles[3, 0].owner = 0
        self.assertEqual(tactical_policy(game, random.Random(0))[0], 'teleport')

    def test_denies_enemy_escape_tile(self):
        game = Game(0)
        game.players[0].position = (0, 0)
        game.players[1].position = (1, 0)
        game.players[0].cost = 1
        game.tiles[-3, 0].owner = 1
        action, target = tactical_policy(game, random.Random(0))
        self.assertEqual(action, 'claim')
        self.assertEqual(game.tiles[target].owner, 1)

    def test_every_planned_route_is_legal(self):
        game = Game(0)
        game.tiles[0, 0].owner = 0
        for target, plan in routes(game).items():
            clone = copy.deepcopy(game)
            for action, tile in plan:
                self.assertTrue(clone.act(action, tile), (target, plan, clone.message))
            self.assertEqual(clone.players[0].position, target)


if __name__ == '__main__':
    unittest.main()
