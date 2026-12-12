import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pico2d as p

from characters import CHARACTERS
from combat import Combat
from player import Player


class StaminaTests(unittest.TestCase):
    def test_first_empty_cell_shows_recovery_in_both_gauges(self):
        self.player.stamina = 1
        self.player.stamina_recovery_time = .5
        self.combat.enemies.clear()
        with (patch('combat.p.draw_rectangle') as draw, patch('combat.p.draw_line'),
              patch('combat.p.load_font') as font):
            self.combat.draw(font.return_value, camera_x=77, camera_y=13)
        fills = [call.args[:4] for call in draw.call_args_list if call.args[4:] == (94, 220, 128)]
        left = self.player.x - 77 - (3 * 15 - 2) / 2
        bottom = self.player.y - 13 - 14
        self.assertEqual(fills, [(left, bottom, left+13, bottom+5),
                                 (left+15, bottom, left+21.5, bottom+5),
                                 (30, 29, 88, 34), (90, 29, 119, 34)])

    def setUp(self):
        self.loader = patch('player.p.load_image')
        self.loader.start()
        self.addCleanup(self.loader.stop)
        self.player = Player()
        self.combat = Combat(self.player)
        self.combat.enemies = []

    def test_character_maxima_and_switch_refill(self):
        self.assertEqual([character.max_stamina for character in CHARACTERS], [3, 3, 4, 2, 4, 4])
        self.player.stamina = 1
        self.combat.quiet_time = 4
        self.assertTrue(self.combat.try_equip_character(CHARACTERS[2]))
        self.assertEqual((self.player.stamina, self.player.max_stamina), (4, 4))

    def test_recovery_is_dt_based_and_partial_spending_keeps_progress(self):
        self.player.stamina = 1
        self.player.stamina_recovery_time = .8
        self.assertTrue(self.player.spend_stamina())
        self.player.update_stamina(.2)
        self.assertEqual(self.player.stamina, 1)
        self.assertAlmostEqual(self.player.stamina_recovery_time, 0)
        self.player.stamina = 0
        self.player.update_stamina(2.1)
        self.assertEqual(self.player.stamina, 2)
        self.assertAlmostEqual(self.player.stamina_recovery_time, .1)

    def test_dash_and_air_jump_cost_one_and_held_input_retries(self):
        self.player.handle_event(SimpleNamespace(type=p.SDL_KEYDOWN, key=p.SDLK_LSHIFT))
        self.player.update(.01)
        self.assertEqual(self.player.stamina, 2)
        self.player.dash_remaining = self.player.cooldown = 0
        self.player.stamina = 0
        self.player.stamina_recovery_time = .99
        self.player.keys = {p.SDLK_LSHIFT}
        self.player.dash_requested = True
        self.player.update(.01)
        self.assertGreater(self.player.dash_remaining, 0)
        self.assertEqual(self.player.stamina, 0)

        self.player.dash_remaining = self.player.cooldown = 0
        self.player.y, self.player.is_grounded = 300, False
        self.player.air_jump_available = True
        self.player.stamina = 1
        self.player.keys = {p.SDLK_w}
        self.player.jump_requested = True
        self.player.update(.01)
        self.assertFalse(self.player.air_jump_available)
        self.assertEqual(self.player.stamina, 0)

    def test_parry_costs_one_and_one_success_refund(self):
        self.assertTrue(self.combat.try_parry())
        self.assertEqual(self.player.stamina, 2)
        self.combat.receive_hit()
        self.assertEqual(self.player.stamina, 3)
        self.combat.state, self.combat.elapsed = 'parry', 0
        self.combat.invulnerable = 0
        self.combat.receive_hit()
        self.assertEqual(self.player.stamina, 3)

    def test_switch_requires_ground_and_noncombat(self):
        self.combat.quiet_time = 4
        self.player.is_grounded = False
        self.assertFalse(self.combat.try_equip_character(CHARACTERS[1]))
        self.player.is_grounded = True
        self.combat.quiet_time = 3.99
        self.assertFalse(self.combat.try_equip_character(CHARACTERS[1]))
        self.combat.quiet_time = 4
        self.assertTrue(self.combat.try_equip_character(CHARACTERS[1]))


if __name__ == '__main__':
    unittest.main()
