import unittest
from types import SimpleNamespace
from unittest.mock import patch
import pico2d as p
import settings as s
from campaign import Campaign
from campaign_rooms import REGIONS
from training import create_session
from characters import ATLAS_MANIFEST, CHARACTERS


class BossTests(unittest.TestCase):
    @patch('player.p.load_image')
    def test_late_dash_evades_each_boss_even_at_point_blank_range(self, _images):
        def encounter(name):
            game = Campaign(None)
            game.enter(name+'_boss', 1000)
            boss = game.combat.enemies[0]
            player = game.player
            player.x, player.y, player.facing = boss.x+62, boss.y, 1
            right = player.get_bb()[2]
            player.world.walls += ((right, boss.y, right+60, boss.y+210),)
            if name == 'gauntlet':
                boss.skill_turn = 1  # Open with the grab.
            return game

        for name, damage in (('chain',20), ('gauntlet',0), ('tail',14), ('shadow',14), ('shock',10)):
            with self.subTest(boss=name):
                game = encounter(name)
                for frame in range(150):
                    game.update(1/120)
                    if game.combat.shield < 100 or game.combat.grabbed_by:
                        break
                else:
                    self.fail('The stationary player was never hit')
                self.assertEqual(game.combat.shield, 100-damage)
                self.assertGreater(frame/120, .48)

                game = encounter(name)
                start_x = game.player.x
                for tick in range(frame+1):
                    if tick == frame-16:
                        game.event(SimpleNamespace(type=p.SDL_KEYDOWN, key=p.SDLK_LSHIFT))
                    game.update(1/120)
                self.assertEqual(game.player.x, start_x)
                self.assertTrue(0 < game.player.dash_remaining < .04)
                self.assertEqual((game.combat.shield, game.combat.grabbed_by, game.combat.state),
                                 (100, None, 'idle'))

    @patch('player.p.load_image')
    def test_campaign_bosses_finish_attacks_through_sword_and_launcher_hits(self, _images):
        for name in REGIONS:
            with self.subTest(boss=name):
                game = Campaign(None)
                game.enter(name + '_boss', 1000)
                combat, player = game.combat, game.player
                boss = combat.enemies[-1]
                combat.equip_character(next(c for c in CHARACTERS if c.name == 'chain'))
                player.x, player.y, player.facing = boss.x - 62, boss.y, 1
                for _ in range(2):
                    boss.update(1 / 120, combat)
                action = boss.state
                self.assertIn(action, ('skill_warning', 'windup', 'attack'))
                timers = boss.timer, boss.animation_time, getattr(boss, 'elapsed', None)
                position = boss.x, boss.y

                combat.start_basic_attack()
                combat.elapsed = combat.weapon.windup
                combat.step_basic_attack()
                self.assertTrue(combat.use_skill(0))
                combat.update_chain_rise()

                self.assertEqual(boss.max_hp - boss.hp, combat.weapon.damage + s.CHAIN_RISE_DAMAGE)
                self.assertEqual((boss.state, boss.x, boss.y), (action, *position))
                self.assertEqual((boss.timer, boss.animation_time, getattr(boss, 'elapsed', None)), timers)
                self.assertIsNone(combat.chain_rise_target)
                for _ in range(100):
                    boss.update(1 / 120, combat)
                self.assertTrue(combat.shield < combat.max_shield or combat.projectiles)

                combat.deal_damage(boss, boss.hp)
                self.assertEqual((boss.state, boss.hp), ('dead', 0))

    @patch('player.p.load_image')
    def test_counterattack_does_not_replace_parry_stun(self, _images):
        game = Campaign(None)
        game.enter('tail_boss', 1000)
        combat = game.combat
        boss = combat.enemies[-1]
        game.player.x = boss.x - 62
        self.assertTrue(combat.try_parry())
        boss.set_state('attack', .2)
        boss.update(1 / 120, combat)
        self.assertEqual(boss.state, 'stunned')
        remaining = boss.timer
        combat.deal_damage(boss, 20, remaining + 1)
        self.assertEqual((boss.hp, boss.state, boss.timer), (boss.max_hp - 20, 'stunned', remaining))
        boss.update(remaining + .01, combat)
        self.assertEqual(boss.state, 'idle')

    def test_hits_deal_damage_without_interrupting_boss_pattern(self):
        with patch('player.p.load_image'):
            _, _, combat = create_session()
        boss = combat.enemies[-1]
        boss.phase('windup')
        boss.elapsed = .5
        boss.hurt(10)
        boss.hurt(15, stun=1.0)
        self.assertEqual((boss.hp, boss.state, boss.elapsed), (425, 'windup', .5))
        boss.hurt(425)
        self.assertEqual((boss.hp, boss.state), (0, 'dead'))

    def test_repeated_terrain_pattern(self):
        with patch('player.p.load_image'):
            world, player, combat = create_session()
        boss = combat.enemies[-1]
        player.x, player.y = 2700, 80
        combat.hp = 10000
        seen = set()
        for _ in range(120*60):
            boss.update(1/120, combat)
            seen.add(boss.state)
            if boss.actor.wall_side:
                seen.add('wall')
            if boss.actor.dash_remaining:
                seen.add('dash')
        self.assertTrue({'climb', 'windup', 'leap', 'slam', 'slam_recovery', 'wall', 'dash'} <= seen, seen)
        self.assertGreaterEqual(boss.cycles, 3)
        boss.hp = 0
        before = (boss.x, boss.y)
        boss.update(1, combat)
        self.assertEqual(before, (boss.x, boss.y))

    def test_recovery_matches_body_scale_and_ground(self):
        left, bottom, width, height = ATLAS_MANIFEST['chain']['content_bounds']['air_combat.5']
        self.assertEqual(bottom, 128)
        reference = ATLAS_MANIFEST['chain']['frame_reference_heights']['air_combat.5']
        self.assertAlmostEqual(height, reference * .85)
        self.assertAlmostEqual(width/height, 700/715)
