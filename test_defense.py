import copy
import random
import unittest
from game_model import Game, distance
from tactical_policy import routes, tactical_policy
from defensive_policy import incoming_damage


class DefenseTests(unittest.TestCase):
    def test_threat_is_conservative_for_legal_routes(self):
        game = Game(0)
        game.players[0].position = (-2, 0)
        game.players[1].position = (2, 0)
        for p in ((2, 0), (1, 0), (0, 0)):
            game.tiles[p].owner = 1
        enemy_game = copy.deepcopy(game)
        enemy_game.active = 1
        exact = 0
        for target, path in routes(enemy_game).items():
            if distance(target, game.players[0].position) != 1:
                continue
            clone = copy.deepcopy(enemy_game)
            for action in path:
                self.assertTrue(clone.act(*action))
            hits = clone.players[1].cost//clone.skill_info(1, 'attack')['cost']
            exact = max(exact, hits*clone.effect(1, 'attack'))
        self.assertGreaterEqual(incoming_damage(game, 0), exact)
