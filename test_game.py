import unittest
from game_model import Game, MAX_HP, MAX_COST, DIRECTIONS, distance


class RulesTests(unittest.TestCase):
    def own(self, game, count, player=0):
        for tile in game.tiles.values():
            tile.owner = None
        for pos in sorted(game.tiles)[:count]:
            game.tiles[pos].owner = player

    def test_grid_and_health(self):
        game = Game(0)
        self.assertEqual(len(game.tiles), 61)
        self.assertEqual(MAX_HP, 24)
        self.assertTrue(all(p.hp == p.max_hp == 24 for p in game.players))
        self.assertTrue(all(distance((0, 0), d) == 1 for d in DIRECTIONS))

    def test_no_turn_limit_or_territory_victory(self):
        game = Game(0)
        self.own(game, 40)
        # No fire directions: territory and unequal HP must not determine a winner.
        game.players[0].hp = 1
        for _ in range(100):
            game.end_turn()
            self.assertFalse(game.finished)
        self.assertEqual(game.turn, 101)
        self.assertIsNone(game.winner)

    def test_scaling_boundaries(self):
        game = Game(0)
        for count in (0, 1, 2, 3, 5, 6, 7, 8, 9, 18, 30, 61):
            self.own(game, count)
            stage = count//3
            self.assertEqual(game.tile_stage(0), stage)
            for action in ('attack', 'teleport', 'claim', 'passive'):
                info = game.skill_info(0, action)
                self.assertEqual(info['final'], min(info['cap'], info['base']+stage*info['coefficient']))
                self.assertEqual(info['bonus'], info['final']-info['base'])

    def test_capture_lowers_opponent_power_immediately(self):
        game = Game(0)
        self.own(game, 3, 1)
        target = next(p for p,t in game.tiles.items() if t.owner == 1)
        self.assertEqual(game.effect(1, 'attack'), 3.5)
        game.claim(target, game.players[0].position)
        self.assertEqual(game.tile_stage(1), 0)
        self.assertEqual(game.effect(1, 'attack'), 3)
        self.assertIn('P2 STAGE 1 -> 0', game.feedback)

    def test_move_capture_and_invalid_action(self):
        game = Game(0)
        self.assertTrue(game.act('move', (-3, 0)))
        self.assertEqual(game.players[0].cost, 4)
        self.assertEqual(game.tiles[-3, 0].owner, 0)
        self.assertFalse(game.act('move', (0, 0)))
        self.assertEqual(game.players[0].cost, 4)

    def test_dynamic_teleport_range(self):
        game = Game(0)
        game.tiles[-1, 0].owner = 0
        self.assertFalse(game.act('teleport', (-1, 0)))
        game.tiles[-3, 1].owner = 0
        self.assertEqual(game.effect(0, 'teleport'), 3)
        self.assertTrue(game.act('teleport', (-1, 0)))

    def test_dynamic_claim_range(self):
        game = Game(0)
        self.assertFalse(game.act('claim', (0, 0)))
        self.assertTrue(game.act('claim', (-3, 0)))
        self.assertTrue(game.act('claim', (-2, 0)))
        self.assertTrue(game.act('claim', (0, 0)))

    def test_damage_and_knockout(self):
        game = Game(0)
        game.players[1].position = (-3, 0)
        game.players[1].hp = game.effect(0, 'attack')
        self.assertTrue(game.act('attack', (-3, 0)))
        self.assertEqual(game.players[1].hp, 0)
        self.assertEqual(game.winner, 0)
        turn = game.turn
        game.end_turn()
        self.assertEqual(game.turn, turn)
        self.assertFalse(game.act('move', (-4, 1)))

    def test_scaled_attack_and_two_hits_not_full_hp_ko(self):
        game = Game(0)
        self.own(game, 30)
        game.players[1].position = (-3, 0)
        self.assertTrue(game.act('attack', (-3, 0)))
        self.assertEqual(game.players[1].hp, 18)
        self.assertTrue(game.act('attack', (-3, 0)))
        self.assertFalse(game.finished)
        self.assertEqual(game.players[1].hp, 12)

    def test_scaled_passive_once_and_cap(self):
        game = Game(0)
        self.own(game, 30)
        game.players[1].position = next(p for p,t in game.tiles.items() if t.owner == 0)
        game.end_turn()
        self.assertEqual(game.players[1].hp, 22)
        game.end_turn()
        self.assertEqual(game.players[1].hp, 22)
        self.assertEqual(game.players[0].cost, MAX_COST)

    def test_spread_two_steps_then_stops(self):
        game = Game(0)
        game.claim((-2, 0), (-3, 0))
        self.assertEqual(game.tiles[-2, 0].spread_remaining, 2)
        game.end_turn()
        self.assertEqual(game.tiles[-1, 0].owner, 0)
        self.assertEqual(game.tiles[-1, 0].spread_remaining, 1)
        self.assertIsNone(game.tiles[0, 0].owner)
        game.end_turn()
        game.end_turn()
        self.assertEqual(game.tiles[0, 0].owner, 0)
        self.assertEqual(game.tiles[0, 0].spread_remaining, 0)
        for _ in range(8):
            game.end_turn()
        self.assertIsNone(game.tiles[1, 0].owner)

    def test_simultaneous_spread_unlimited_and_takes_enemy_land(self):
        game = Game(0)
        for r in (-1, 0, 1):
            game.claim((-2, r), (-3, r))
        game.tiles[-1, -1].owner = 1
        game.end_turn()
        for r in (-1, 0, 1):
            self.assertEqual(game.tiles[-1, r].owner, 0)
        self.assertIn('3 tiles captured', game.message)

    def test_blocked_frontier_does_not_restart(self):
        game = Game(0)
        game.claim((-2, 0), (-3, 0))
        game.tiles[-1, 0].owner = 0
        game.end_turn()
        self.assertEqual(game.tiles[-2, 0].spread_remaining, 0)
        game.tiles[-1, 0].owner = 1
        game.end_turn()
        game.end_turn()
        self.assertEqual(game.tiles[-1, 0].owner, 1)

    def test_recapture_resets_direction_and_budget(self):
        game = Game(0)
        game.claim((-2, 0), (-3, 0))
        game.active = 1
        game.claim((-2, 0), (-1, 0))
        self.assertEqual(game.tiles[-2, 0].direction, (-1, 0))
        self.assertEqual(game.tiles[-2, 0].spread_remaining, 2)

    def test_map_edge_consumes_frontier(self):
        game = Game(0)
        game.claim((4, 0), (3, 0))
        game.end_turn()
        self.assertEqual(game.tiles[4, 0].spread_remaining, 0)

    def test_skill_descriptions_are_live(self):
        game = Game(0)
        self.own(game, 7)
        lines = game.skill_lines(0, 'attack')
        self.assertIn('Tiles 7 / stage 2 / bonus +1', lines)
        self.assertIn('FINAL 4 damage', lines)

    def test_scaled_passive_can_finish_match(self):
        game = Game(0)
        self.own(game, 30)
        game.players[1].position = next(p for p,t in game.tiles.items() if t.owner == 0)
        game.players[1].hp = 1.5
        game.end_turn()
        self.assertEqual(game.players[1].hp, 0)
        self.assertEqual(game.winner, 0)
        self.assertTrue(game.finished)

    def test_full_health_survives_maximum_single_turn_burst(self):
        game = Game(0)
        self.own(game, 30)
        game.players[1].position = (-3, 0)
        self.assertTrue(game.act('attack', (-3, 0)))
        self.assertTrue(game.act('attack', (-3, 0)))
        self.assertFalse(game.act('attack', (-3, 0)))
        game.end_turn()
        self.assertEqual(game.players[1].hp, 10)
        self.assertFalse(game.finished)

    def test_hit_detection(self):
        from moving import center, pick_tile
        game = Game(0)
        for tile in game.tiles:
            self.assertEqual(pick_tile(*center(tile), game.tiles), tile)
        self.assertIsNone(pick_tile(0, 0, game.tiles))


if __name__ == '__main__':
    unittest.main()
