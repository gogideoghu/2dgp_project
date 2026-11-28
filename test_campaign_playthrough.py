"""Opening-route replay using the same input and fixed timestep as main.py."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import pico2d as p

from campaign import Campaign
from campaign_rooms import MEDKIT_HP, ROOMS
from floorplan import PLANS


class OpeningRouteTests(TestCase):
    def setUp(self):
        with patch('player.p.load_image'):
            self.game = Campaign(None)

    def key(self, key, down):
        self.game.event(SimpleNamespace(type=p.SDL_KEYDOWN if down else p.SDL_KEYUP,
                                        key=key, repeat=False))

    def tap(self, key):
        self.key(key, True)
        self.key(key, False)

    def advance(self, frames):
        for _ in range(frames):
            self.game.update(1/120)
        self.assertGreater(self.game.combat.hp, 0)

    def walk(self, x, *, jump=False):
        player = self.game.player
        direction = p.SDLK_d if x > player.x else p.SDLK_a
        self.key(direction, True)
        if jump:
            self.tap(p.SDLK_w)
        for _ in range(600):
            self.advance(1)
            if abs(x-player.x) < 3:
                break
        self.key(direction, False)
        self.assertAlmostEqual(player.x, x, delta=3, msg=self.game.room_id)

    def land(self):
        for _ in range(240):
            if self.game.player.is_grounded:
                return
            self.advance(1)
        self.fail(f'Could not land in {self.game.room_id}')

    def defeat(self, enemy):
        for frame in range(360):
            if not enemy.hp:
                return
            if frame % 22 == 0:
                self.tap(p.SDLK_d if enemy.x > self.game.player.x else p.SDLK_a)
                self.tap(p.SDLK_u)
            self.advance(1)
        self.fail(f'{self.game.room_id}: {enemy.kind} at {enemy.x:.0f}, '
                  f'{enemy.y:.0f} had {enemy.hp} HP left. Player at '
                  f'{self.game.player.x:.0f}, {self.game.player.y:.0f}.')

    def use_door(self, expected):
        self.tap(p.SDLK_e)
        self.assertEqual(self.game.room_id, expected)

    def test_climb_the_east_hangar_branch_and_use_its_medkit(self):
        game = self.game
        plan = PLANS['chain']
        game.enter('chain', *plan.world(828.5,326))
        for x, top, landing in ((828.5,276,278), (846.5,227,229)):
            ladder_x, ladder_top = plan.world(x,top)
            self.walk(ladder_x)
            self.key(p.SDLK_w, True)
            for _ in range(240):
                self.advance(1)
                if game.player.y >= ladder_top:
                    break
            self.assertGreaterEqual(game.player.y, ladder_top)
            self.key(p.SDLK_d, True)
            self.advance(28)
            self.key(p.SDLK_d, False)
            self.key(p.SDLK_w, False)
            self.land()
            self.assertEqual(game.player.y, plan.world(x,landing)[1])
        self.walk(ROOMS['chain'].medkit[0])
        game.combat.hp = 20
        self.tap(p.SDLK_e)
        self.assertEqual(game.combat.hp, 20 + MEDKIT_HP)
        self.assertEqual(game.status, 'uncleared')

    def test_fresh_slot_fights_through_ruins_and_outer_passage_to_hub(self):
        game = self.game
        self.assertEqual(game.room_id, 'start')
        # Descend from the beacon, cross the two ledges over the spikes, then
        # drop into the guard's lane and fight it from the front.
        self.walk(782)
        self.walk(1010, jump=True)
        self.land()
        self.walk(1310, jump=True)
        self.walk(1495)
        self.land()
        self.defeat(game.combat.enemies[0])
        self.assertEqual(game.status, 'complete')

        self.walk(1580)
        self.walk(1650, jump=True)
        self.walk(1785, jump=True)
        self.land()
        self.walk(2007, jump=True)
        self.use_door('outer')
        self.use_door('start')
        self.assertFalse(any(enemy.hp for enemy in game.combat.enemies))
        self.use_door('outer')

        # Use the high path to get across the spikes and drop
        # behind the first guard. Advance through the second guard to the gunner.
        first, gunner, second = game.combat.enemies
        self.walk(665)
        self.land()
        self.walk(930, jump=True)
        self.walk(1095)
        self.land()
        self.defeat(first)
        self.walk(1150)
        self.walk(1352, jump=True)
        self.land()
        self.defeat(second)
        self.walk(1670)
        self.defeat(gunner)
        self.assertEqual(game.status, 'complete')
        self.walk(1925)
        self.walk(2110, jump=True)
        self.walk(2349)
        self.land()
        self.use_door('hub')
        self.advance(1)
        self.assertEqual(game.status, 'complete')
        self.use_door('outer')
        self.assertFalse(any(enemy.hp for enemy in game.combat.enemies))
        self.use_door('hub')
        self.walk(1476)
        self.land()
        self.use_door('shadow')
        self.use_door('hub')
