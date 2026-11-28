import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pico2d as p
import settings as s
from boss import GauntletBoss
from characters import CHARACTERS
from combat import Combat, Enemy
from controls import handle_character_event
from player import Player
from levels.sandbox import SandboxWorld


class GauntletTests(unittest.TestCase):
    def setUp(self):
        loader = patch('player.p.load_image')
        loader.start()
        self.addCleanup(loader.stop)
        self.session()

    def session(self, facing=1):
        self.actor = Player()
        self.actor.equip_character(CHARACTERS[3])
        self.actor.world = SandboxWorld()
        self.actor.x, self.actor.facing = 1900, facing
        self.combat = Combat(self.actor)
        self.enemy = Enemy(1900+65*facing, 'ranged')
        self.combat.enemies = [self.enemy]

    def press(self, key):
        for event_type in (p.SDL_KEYDOWN, p.SDL_KEYUP):
            handle_character_event(SimpleNamespace(type=event_type, key=key), self.actor, self.combat)

    def advance(self, seconds):
        for _ in range(round(seconds*120)):
            self.combat.update(1/120)

    def grab(self):
        self.press(p.SDLK_i)
        self.advance(.4)
        self.assertIs(self.combat.grab_target, self.enemy)
        self.assertEqual(self.enemy.state, 'grabbed')

    @patch('player.draw_pose')
    def test_basic_alternates_only_on_accepted_presses_and_hits_once(self, render):
        for motion in ('attack', 'gauntlet_offhand', 'attack'):
            before = self.enemy.hp
            self.press(p.SDLK_u)
            self.press(p.SDLK_u)
            self.assertEqual(self.combat.animation_state, motion)
            self.actor.draw(combat_state=motion, combat_elapsed=.15)
            crop = render.call_args.args[1]
            frames = (self.actor.character.combat_frames if motion == 'attack'
                      else self.actor.character.skill_frames[motion])
            self.assertEqual(crop, frames[2])
            self.advance(.25)
            self.assertEqual(before-self.enemy.hp, self.combat.weapon.damage)

    def test_knee_stops_at_body_and_wall_without_dash_stamina(self):
        self.enemy.x = self.actor.x+140
        self.press(p.SDLK_j)
        self.advance(.07)
        self.assertGreater(self.actor.x, 1900)
        self.assertEqual(self.enemy.hp, 75)
        self.advance(.44)
        self.assertEqual((self.combat.state, self.actor.stamina, self.actor.cooldown), ('idle', 2, 0))
        self.assertEqual(self.enemy.hp, 75-s.GAUNTLET_KNEE_DAMAGE)
        self.assertLessEqual(self.actor.get_bb()[2], self.enemy.get_bb()[0])
        self.session()
        self.actor.world.walls = ((1940, s.GROUND_Y, 1950, 600),)
        self.press(p.SDLK_j)
        self.advance(.5)
        self.assertEqual((self.actor.get_bb()[2], self.enemy.hp), (1940, 75))

    def test_grab_suspends_one_target_and_keeps_facing_for_all_finishes(self):
        for facing in (-1, 1):
            for key, finish in ((p.SDLK_s, 'down'), (p.SDLK_UP, 'jump'),
                                (p.SDLK_d, 'forward' if facing == 1 else 'back'),
                                (p.SDLK_LEFT, 'back' if facing == 1 else 'forward')):
                with self.subTest(facing=facing, finish=finish):
                    self.session(facing)
                    other = Enemy(self.enemy.x, 'melee')
                    self.combat.enemies.append(other)
                    self.grab()
                    self.assertIsNone(other.grabbed_by)
                    self.combat.enemies.remove(other)
                    pos = self.enemy.x, self.enemy.y
                    self.advance(.7)
                    self.assertEqual(pos, (self.enemy.x, self.enemy.y))
                    self.assertFalse(self.combat.projectiles)
                    self.actor.facing = -facing
                    self.press(key)
                    self.assertEqual(self.combat.finish, finish)
                    if finish == 'jump':
                        self.advance(.14)
                        self.assertGreater(self.actor.y, s.GROUND_Y+70)
                        self.assertAlmostEqual(self.enemy.y-self.actor.y, s.GAUNTLET_HAND_Y)
                    if finish == 'forward':
                        start = self.actor.x
                        self.advance(.15)
                        self.assertIs(self.enemy.grabbed_by, self.combat)
                        self.assertGreater((self.actor.x-start)*facing, 90)
                        self.assertAlmostEqual((self.enemy.x-self.actor.x)*facing, s.GAUNTLET_HAND_X)
                        self.advance(s.GAUNTLET_RUSH_TIME-.15+.01)
                        self.assertIsNone(self.combat.grab_target)
                        self.assertGreater(self.enemy.throw_velocity[0]*facing, 0)
                    for _ in range(144):
                        self.advance(1/120)
                        if self.combat.state == 'idle' and self.enemy.throw_velocity is None:
                            break
                    self.assertIsNone(self.enemy.grabbed_by)
                    self.assertEqual((self.combat.state, self.enemy.y), ('idle', s.GROUND_Y))
                    self.assertEqual(self.enemy.hp, 75-s.GAUNTLET_IMPACT_DAMAGE.get(finish, 0))
                    if finish == 'back':
                        self.assertLess((self.enemy.x-self.actor.x)*facing, 0)

    def test_forward_rush_impacts_once_when_either_body_reaches_wall(self):
        for facing in (-1, 1):
            for raised_wall in (False, True):
                with self.subTest(facing=facing, raised_wall=raised_wall):
                    self.session(facing)
                    self.grab()
                    edge = self.actor.x + 165*facing
                    bottom = self.enemy.y+5 if raised_wall else s.GROUND_Y
                    top = bottom + (120 if raised_wall else 50)
                    other_edge = edge + 4*facing
                    self.actor.world.walls = ((min(edge, other_edge), bottom,
                                               max(edge, other_edge), top),)
                    self.press(p.SDLK_RIGHT if facing > 0 else p.SDLK_LEFT)
                    self.advance(.27)
                    self.assertEqual(self.enemy.hp, 75-s.GAUNTLET_RUSH_WALL_DAMAGE)
                    self.assertIsNone(self.enemy.throw_velocity)
                    self.assertIsNone(self.enemy.grabbed_by)
                    body = self.enemy if raised_wall else self.actor
                    self.assertAlmostEqual(body.get_bb()[2 if facing > 0 else 0], edge)
                    self.advance(.4)
                    self.assertEqual(self.enemy.hp, 75-s.GAUNTLET_RUSH_WALL_DAMAGE)

    def test_jump_under_ceiling_and_throw_onto_platform(self):
        self.actor.world.walls = ((1800, 315, 2100, 345), (1780, 80, 2850, 130))
        self.actor.y = self.enemy.y = 130
        self.grab()
        self.assertLessEqual(self.enemy.get_bb()[3], 315)
        self.press(p.SDLK_w)
        for _ in range(100):
            self.advance(1/120)
            self.assertLessEqual(max(self.actor.get_bb()[3], self.enemy.get_bb()[3]), 315)
        self.assertEqual((self.enemy.y, self.enemy.hp), (130, 75-s.GAUNTLET_IMPACT_DAMAGE['jump']))
        self.advance(.6)
        self.grab()
        self.press(p.SDLK_RIGHT)
        self.advance(1.05)
        self.assertIsNone(self.enemy.throw_velocity)
        self.assertEqual(self.enemy.y, 130)

    def test_heavy_has_one_delayed_damage_sample_and_recovery(self):
        self.press(p.SDLK_k)
        self.advance(.50)
        self.assertEqual(self.enemy.hp, 75)
        self.advance(.08)
        self.assertEqual(self.enemy.hp, 75-s.GAUNTLET_HEAVY_DAMAGE)
        late = Enemy(self.enemy.x, 'melee')
        self.combat.enemies.append(late)
        self.advance(.35)
        self.assertEqual((late.hp, self.combat.state), (75, 'idle'))
        self.press(p.SDLK_k)
        self.assertEqual((self.combat.state, self.actor.stamina), ('idle', 2))

    def test_grab_interrupts_cleanup(self):
        for cause in ('victim death', 'caster death', 'world', 'hit', 'timeout', 'removed'):
            with self.subTest(cause=cause):
                self.session()
                self.grab()
                if cause == 'victim death':
                    self.enemy.hurt(self.enemy.hp)
                elif cause == 'caster death':
                    self.combat.take_damage(250)
                elif cause == 'world':
                    self.actor.world = SandboxWorld()
                    self.advance(.02)
                elif cause == 'hit':
                    self.combat.receive_hit()
                elif cause == 'timeout':
                    self.advance(s.GAUNTLET_HOLD_TIME+.1)
                else:
                    self.combat.enemies.clear()
                    self.advance(.02)
                self.assertIsNone(self.combat.grab_target)
                self.assertIsNone(self.enemy.grabbed_by)
                self.assertNotEqual(self.enemy.state, 'grabbed')

    def boss(self):
        boss = GauntletBoss(self.actor.world, self.actor.x-65, self.actor.y)
        self.combat.enemies = [boss]
        return boss

    def test_boss_ai_uses_shared_actions_and_all_finishes(self):
        for turn, action in enumerate(s.GAUNTLET_BOSS_ACTIONS):
            self.session()
            boss = self.boss()
            boss.skill_turn = turn
            self.advance(1/120)
            self.assertEqual((boss.state, boss.pending), ('windup', action))
            self.advance(s.GAUNTLET_BOSS_WARNING + 1/120)
            self.assertEqual(boss.state, action)
            if action != 'gauntlet_grab':
                self.advance(.65)
                self.assertLess(self.combat.shield, 125)
        for turn, finish in enumerate(s.GAUNTLET_BOSS_FINISHES):
            self.session()
            boss = self.boss()
            boss.skill_turn, boss.finish_turn = 1, turn
            self.advance(s.GAUNTLET_BOSS_WARNING + .17)
            self.assertIs(self.combat.grabbed_by, boss)
            for key in (p.SDLK_u, p.SDLK_i, p.SDLK_w, p.SDLK_LSHIFT, p.SDLK_SPACE):
                self.press(key)
            self.advance(.05)
            self.assertEqual((self.combat.state, self.actor.stamina), ('grabbed', 2))
            self.advance(s.GAUNTLET_LIFT_TIME + s.GAUNTLET_BOSS_HOLD)
            self.assertEqual(boss.finish, finish)
            for _ in range(180):
                self.advance(1/120)
                if not self.combat.grabbed_by and not self.combat.throw_velocity:
                    break
            self.assertIsNone(self.combat.grabbed_by)
            self.assertEqual(self.combat.shield, 125-{'down':13, 'back':14, 'jump':16, 'forward':0}[finish])
            if finish != 'forward':
                self.assertEqual(boss.state, 'gauntlet_recovery')
            self.press(p.SDLK_u)
            self.assertEqual(self.combat.state, 'attack')

    def test_boss_grab_can_be_parried_and_boss_death_releases_player(self):
        boss = self.boss()
        boss.skill_turn = 1
        self.advance(s.GAUNTLET_BOSS_WARNING)
        self.press(p.SDLK_SPACE)
        self.advance(.2)
        self.assertEqual((boss.state, self.actor.stamina, self.combat.shield), ('stunned', 2, 125))
        self.session()
        boss = self.boss()
        boss.skill_turn = 1
        self.advance(s.GAUNTLET_BOSS_WARNING + .17)
        boss.hurt(boss.hp)
        self.assertEqual((self.combat.state, self.combat.grabbed_by), ('idle', None))

    def test_boss_grab_misses_dash_and_detaches_on_room_change(self):
        boss = self.boss()
        boss.skill_turn = 1
        # Dash into a wall so the late grab still overlaps the player's body.
        right = self.actor.get_bb()[2]
        self.actor.world.walls = ((right, self.actor.y, right+40, self.actor.y+200),)
        self.advance(s.GAUNTLET_BOSS_WARNING)
        self.press(p.SDLK_LSHIFT)
        self.advance(.18)
        self.assertIsNone(self.combat.grabbed_by)
        self.assertEqual(boss.state, 'idle')
        self.session()
        boss = self.boss()
        boss.skill_turn = 1
        self.advance(s.GAUNTLET_BOSS_WARNING + .17)
        self.assertIs(self.combat.grabbed_by, boss)
        self.actor.world = SandboxWorld()
        self.combat.enemies.clear()
        self.advance(.02)
        self.assertEqual((boss.grab_target, self.combat.grabbed_by, self.combat.state), (None, None, 'idle'))
