import unittest
from types import SimpleNamespace
from unittest.mock import patch
import pico2d as p
from player import Player
from combat import Combat, Enemy, ENEMY_DAMAGE, ENEMY_HP, MELEE_FRAMES, RANGED_FRAMES
import settings as s
from characters import CHARACTERS, GROUND_SWINGS
from levels.sandbox import SandboxWorld


class CombatTests(unittest.TestCase):
    def test_targeting_blocks_recovery_without_restarting_wait(self):
        enemy = Enemy(600, 'melee')
        self.combat.enemies = [enemy]
        self.combat.take_damage(100)
        enemy.set_state('chase')
        self.combat.update_recovery(6)
        self.assertEqual(self.combat.shield, 0)
        enemy.set_state('idle')
        self.combat.update_recovery(.5)
        self.assertAlmostEqual(self.combat.shield, 5)
        self.combat.skill_cooldowns[1] = 1.0
        self.assertFalse(self.combat.use_skill(1))
        self.combat.update_recovery(.5)
        self.assertAlmostEqual(self.combat.shield, 10)
        self.combat.handle_event(SimpleNamespace(type=p.SDL_KEYDOWN, key=p.SDLK_SPACE))
        self.combat.update_recovery(.5)
        self.assertAlmostEqual(self.combat.shield, 20)

    def test_miss_parry_and_shield_damage_clock(self):
        c = self.combat
        self.assertTrue(c.is_out_of_combat())
        self.press(p.SDLK_u)
        self.advance(.6)
        self.assertTrue(c.is_out_of_combat())
        self.assertTrue(c.try_parry())
        c.receive_hit()
        self.assertEqual(c.shield, c.max_shield)
        self.assertTrue(c.is_out_of_combat())
        self.advance(1)
        c.receive_hit()
        self.assertEqual(c.hp, c.max_hp)
        self.assertLess(c.shield, c.max_shield)
        self.assertEqual(c.quiet_time, 0)
        c.update_recovery(.1)
        c.receive_hit()  # Invulnerability after the previous hit.
        self.assertEqual(c.quiet_time, .1)

    def test_projectile_resets_clock_on_impact_and_trail_on_new_damage(self):
        self.equip(next(ch for ch in CHARACTERS if ch.name == 'shock'))
        c = self.combat
        self.assertTrue(c.use_skill(0))
        self.advance(.25)
        self.assertTrue(c.is_out_of_combat())
        enemy = Enemy(c.orbs[0][0]+18, 'melee')
        c.enemies = [enemy]
        self.advance(.04)
        self.assertLess(enemy.hp, ENEMY_HP)
        self.assertLess(c.quiet_time, .04)
        c.trails.append([enemy.x, enemy.y+12, .6, set()])
        c.update_recovery(.3)
        c.update_fields(.01)
        self.assertEqual(c.quiet_time, 0)
        c.update_recovery(.2)
        c.update_fields(.01)
        self.assertEqual(c.quiet_time, .2)

    def test_shield_overflow_and_recovery(self):
        self.combat.enemies.clear()
        self.combat.take_damage(115)
        self.assertEqual((self.combat.hp, self.combat.shield), (35, 0))
        self.combat.update_recovery(5.5)
        self.assertAlmostEqual(self.combat.shield, 20)
        self.combat.update_recovery(2.5)
        self.assertEqual((self.combat.hp, self.combat.shield), (35, 100))

    def test_ranged_shot_starts_at_muzzle_in_both_directions(self):
        for facing in (-1, 1):
            enemy = Enemy(600, 'ranged')
            enemy.facing = facing
            enemy.set_state('windup', .01)
            self.combat.projectiles.clear()
            self.combat.effects.clear()
            enemy.update(.02, self.combat)
            x, y, velocity = self.combat.projectiles[0]
            self.assertEqual((x, y), enemy.muzzle_position())
            self.assertGreater((x-enemy.x)*facing, 70)
            self.assertEqual(velocity, facing*330)
            self.assertEqual(self.combat.effects, [])

    def setUp(self):
        with patch('player.p.load_image'):
            self.player = Player()
        self.combat = Combat(self.player)
        self.combat.enemies = []

    def advance(self, seconds):
        for _ in range(round(seconds * 120)):
            self.combat.update(1 / 120)

    def press(self, key):
        event = SimpleNamespace(type=p.SDL_KEYDOWN, key=key)
        self.combat.handle_event(event)
        self.player.handle_event(event)

    def equip(self, character):
        with patch('player.p.load_image'):
            self.combat.equip_character(character)

    def test_attack_hits_once_and_only_forward(self):
        front = Enemy(self.player.x+60, 'melee')
        back = Enemy(self.player.x-60, 'melee')
        self.combat.enemies = [front, back]
        self.press(p.SDLK_u)
        self.advance(.3)
        self.assertEqual(front.hp, 50)
        self.assertEqual(back.hp, 75)
        self.advance(.25)
        self.assertEqual(self.combat.state, 'idle')

    def test_attack_ends_after_impact_without_recovery_animation(self):
        self.press(p.SDLK_u)
        self.advance(.21)
        self.assertEqual(self.combat.state, 'attack')
        self.advance(.02)
        self.assertEqual(self.combat.state, 'idle')

    def test_parry_success_failure_and_recovery(self):
        enemy = Enemy(700, 'melee')
        self.press(p.SDLK_SPACE)
        self.combat.receive_hit(enemy)
        self.assertEqual(self.combat.shield, 100)
        self.assertEqual(enemy.state, 'stunned')
        self.combat.invulnerable = 0
        self.combat.state, self.combat.elapsed = 'parry', s.PARRY_WINDOW
        self.combat.receive_hit()
        self.assertEqual(self.combat.shield, 100 - ENEMY_DAMAGE)

    def test_extended_parry_window_and_failed_guard_lock(self):
        self.press(p.SDLK_SPACE)
        self.advance(.25)
        self.combat.receive_hit()
        self.assertEqual(self.combat.shield, 100)
        self.assertEqual(self.combat.animation_state, 'parry_success')

        self.player.keys.clear()
        self.press(p.SDLK_SPACE)
        self.advance(.70)
        self.press(p.SDLK_u)
        self.assertEqual(self.combat.state, 'parry')
        self.advance(.06)
        self.assertEqual(self.combat.state, 'idle')

    def test_parry_success_visual_expires_and_allows_immediate_counter(self):
        self.press(p.SDLK_SPACE)
        self.combat.receive_hit()  # Projectile hits use the same success motion.
        self.assertEqual(self.combat.animation_state, 'parry_success')
        self.advance(.13)
        self.assertEqual(self.combat.animation_state, 'parry_success')
        self.assertGreater(self.combat.animation_elapsed, .12)
        self.advance(.12)
        self.assertEqual(self.combat.animation_state, 'idle')
        self.player.keys.clear()
        self.combat.invulnerable = 0
        self.press(p.SDLK_SPACE)
        self.combat.receive_hit()
        self.press(p.SDLK_u)
        self.assertEqual(self.combat.state, 'attack')
        self.assertEqual(self.combat.animation_state, 'sword_down')

    def test_dummy_sword_swings_advance_on_accepted_ground_attacks(self):
        for motion in ('sword_down', 'sword_thrust', 'sword_up', 'sword_down'):
            self.press(p.SDLK_u)
            self.combat.handle_event(SimpleNamespace(type=p.SDL_KEYDOWN, key=p.SDLK_u))
            self.assertEqual((self.combat.state, self.combat.animation_state), ('attack', motion))
            self.assertEqual(self.player.character.combat_pose(motion, .20, True, 0),
                             self.player.character.skill_sprite(motion, 2))
            self.player.handle_event(SimpleNamespace(type=p.SDL_KEYUP, key=p.SDLK_u))
            self.advance(.3)
        self.player.is_grounded = False
        self.press(p.SDLK_u)
        self.assertEqual(self.combat.animation_state, 'attack')

    def test_ground_weapon_variants_share_one_hit_and_the_same_clock(self):
        for character in CHARACTERS:
            self.equip(character)
            swings = GROUND_SWINGS.get(character.name, ('attack', 'gauntlet_offhand'))
            for motion in swings:
                with self.subTest(character=character.name, motion=motion):
                    enemy = Enemy(self.player.x+50, 'melee')
                    self.combat.enemies = [enemy]
                    self.press(p.SDLK_u)
                    self.press(p.SDLK_u)
                    self.assertEqual(self.combat.animation_state, motion)
                    self.player.handle_event(SimpleNamespace(type=p.SDL_KEYUP, key=p.SDLK_u))
                    self.advance(.08)
                    self.assertEqual(enemy.hp, ENEMY_HP)
                    self.advance(.12)
                    self.assertEqual(enemy.hp, ENEMY_HP-self.combat.weapon.damage)
                    self.assertEqual(self.combat.state, 'attack')
                    self.advance(.04)
                    self.assertEqual(self.combat.state, 'idle')
                    self.assertEqual(enemy.hp, ENEMY_HP-self.combat.weapon.damage)

    def test_dash_invulnerability_and_death(self):
        self.press(p.SDLK_LSHIFT)
        self.advance(.02)
        self.combat.receive_hit()
        self.assertEqual(self.combat.shield, 100)
        self.advance(.1)
        self.combat.receive_hit(followup=True)
        self.assertEqual((self.combat.shield, self.combat.state), (100, 'idle'))
        self.advance(.05)
        self.assertEqual(self.player.dash_remaining, 0)
        self.combat.receive_hit()
        self.assertEqual(self.combat.shield, 85)
        self.combat.shield = 0
        self.combat.hp = 1
        self.combat.invulnerable = 0
        self.combat.receive_hit()
        self.press(p.SDLK_d)
        x = self.player.x
        self.advance(.5)
        self.assertEqual(self.player.x, x)
        self.assertEqual(self.combat.state, 'dead')

    def test_enemy_telegraph_and_projectile(self):
        enemy = Enemy(self.player.x+150, 'ranged')
        self.combat.enemies = [enemy]
        self.advance(.4)
        self.assertEqual(enemy.state, 'windup')
        self.assertEqual(self.combat.shield, 100)
        self.advance(1)
        self.assertLess(self.combat.shield, 100)

    def test_action_lock_and_enemy_death(self):
        self.press(p.SDLK_u)
        self.press(p.SDLK_LSHIFT)
        self.advance(.02)
        self.assertEqual(self.player.dash_remaining, 0)
        enemy = Enemy(self.player.x+50, 'melee')
        enemy.hurt(100)
        self.combat.enemies = [enemy]
        self.advance(2)
        self.assertEqual(enemy.state, 'dead')
        self.assertEqual(self.combat.shield, 100)

    def test_melee_sprite_frames_follow_enemy_state(self):
        enemy = Enemy(700, 'melee')
        idle = enemy.sprite_frame()
        enemy.state, enemy.animation_time = 'chase', .2
        self.assertNotEqual(enemy.sprite_frame(), idle)
        enemy.state = 'windup'
        windup = enemy.sprite_frame()
        enemy.state = 'attack'
        self.assertNotEqual(enemy.sprite_frame(), windup)
        enemy.hurt(ENEMY_HP)
        self.assertEqual(enemy.sprite_frame(), MELEE_FRAMES[11])
        enemy.update(.15, self.combat)
        self.assertEqual(enemy.sprite_frame(), MELEE_FRAMES[12])
        self.assertEqual(enemy.state, 'dead')

    def test_ranged_frames_and_hit_effect_lifetime(self):
        enemy = Enemy(700, 'ranged')
        enemy.state = 'attack'
        self.assertEqual(enemy.sprite_frame(), RANGED_FRAMES[6])
        enemy.hurt(ENEMY_HP)
        self.assertFalse(enemy.targets_player)
        self.assertEqual(enemy.sprite_frame(), RANGED_FRAMES[11])
        enemy.update(.15, self.combat)
        self.assertEqual(enemy.sprite_frame(), RANGED_FRAMES[12])
        self.combat.spawn_effect(500, 200, duration=.1)
        self.combat.update(.05)
        self.assertEqual(len(self.combat.effects), 1)
        self.combat.update(.06)
        self.assertEqual(self.combat.effects, [])

    def test_enemy_death_frames_exclude_empty_upper_sheet_area(self):
        self.assertEqual(MELEE_FRAMES[12][3], 180)
        self.assertEqual(RANGED_FRAMES[12][3], 180)

    def test_skill_slots_are_character_data(self):
        self.assertTrue(all(all(character.skills) for character in CHARACTERS))
        self.press(p.SDLK_i)
        self.assertEqual(self.combat.state, 'guard_thrust')
        self.equip(CHARACTERS[2])
        self.press(p.SDLK_j)
        self.assertEqual(self.combat.state, 'wire_spin')

    def test_tail_grapple_attaches_to_wall_and_pulls_then_cancels(self):
        self.equip(CHARACTERS[2])
        self.player.world = SandboxWorld()
        self.player.x = 640
        start_x = self.player.x
        self.press(p.SDLK_i)
        self.assertEqual(self.combat.state, 'grapple_cast')
        self.assertEqual(self.combat.grapple['phase'], 'flying')
        for _ in range(11):
            self.combat.update(1 / 120)
        self.assertEqual(self.combat.state, 'grapple_pull')
        self.assertIsNone(self.combat.grapple['target'])
        self.assertGreater(self.player.x, start_x)
        self.player.keys.clear()
        self.press(p.SDLK_i)
        self.assertIsNone(self.combat.grapple)
        self.assertEqual(self.combat.state, 'idle')

    def test_tail_grapple_attaches_to_enemy(self):
        self.equip(CHARACTERS[2])
        self.player.y = 300
        self.player.is_grounded = False
        enemy = Enemy(self.player.x + 85, 'melee')
        enemy.y = 325
        self.combat.enemies = [enemy]
        self.press(p.SDLK_i)
        self.player.vy = 0
        self.combat.update(1 / 120)
        self.assertAlmostEqual(self.combat.grapple['y'], self.player.y + s.TAIL_GRAPPLE_HAND_Y, delta=1)
        for _ in range(1):
            self.combat.update(1 / 120)
        self.assertEqual(self.combat.state, 'grapple_pull')
        self.assertIs(self.combat.grapple['target'], enemy)
        self.assertEqual(enemy.hp, ENEMY_HP-s.TAIL_GRAPPLE_DAMAGE)
        self.assertEqual(enemy.state, 'stunned')
        self.assertGreater(enemy.timer, .5)
        self.assertGreater(self.player.x, s.PLAYER_START_X)


if __name__ == '__main__':
    unittest.main()
