import unittest
from unittest.mock import Mock, patch

from characters import CHARACTERS
from player import Player
from motion import TRACKS, sample
from sprite_motion import lattice, offsets
import settings as s


class AnimationTests(unittest.TestCase):
    def test_idle_and_landing_have_no_vertical_deformation(self):
        # Rise moves the body vertically; shoulder rotation can lift the weapon tip.
        for action in ('idle', 'land'):
            for time, pose in TRACKS[action].keys:
                with self.subTest(action=action, time=time):
                    self.assertEqual((pose.rise, pose.arc), (0, 0))

    def test_authored_tracks_have_motion_and_close_their_loops(self):
        for name, track in TRACKS.items():
            with self.subTest(clip=name):
                times = [t for t, _ in track.keys]
                self.assertEqual((times[0], times[-1]), (0, 1))
                self.assertEqual(times, sorted(set(times)))
                self.assertGreater(len({value for _, value in track.keys}), 1)
                if track.loop:
                    self.assertEqual(track.keys[0][1], track.keys[-1][1])
                    self.assertEqual(track.at(0), track.at(track.seconds))
                else:
                    self.assertEqual(track.at(track.seconds*3), track.keys[-1][1])

    def test_skinning_keeps_soles_planted_and_moves_weapon_separately(self):
        import math
        for character in CHARACTERS:
            _, frame, ref = character.sprite('idle')
            points, _ = lattice(frame, character.content_bounds(frame), (256,128), ref, (4096,3584))
            pose = sample(character.name, 'attack', s.BASIC_ATTACK_WINDUP)
            radians = math.radians(pose.arc)
            delta = [offsets(pt, pose, math.cos(radians), math.sin(radians)) for pt in points]
            soles = [d for pt, d in zip(points, delta) if pt[1] <= 0]
            self.assertTrue(soles)
            self.assertTrue(all(d == (0,0) for d in soles))
            self.assertGreater(len(set(delta)), 6)

    def test_thrust_keeps_secondary_torso_travel_under_one_seventh_of_body_height(self):
        # At the upper chest the hip shift and shoulder lean act together.
        # Check their full backswing-to-contact excursion on the attack clock.
        samples = [sample('dummy', 'sword_thrust', s.ATTACK_ANIMATION_DURATION*i/120)
                   for i in range(121)]
        torso = [pose.hip + pose.lean for pose in samples]
        self.assertLess(min(torso), 0)
        self.assertGreater(max(torso), 0)
        self.assertLess(max(torso)-min(torso), 100/7)

    def test_all_character_animation_frames_draw_in_both_directions(self):
        for character in CHARACTERS:
            self.player.equip_character(character)
            for facing in (-1, 1):
                self.player.facing = facing
                self.player.dash_direction = facing
                self.player.wall_side = facing
                for state, count in (('idle', 1), ('walk', 6), ('dash', 4),
                                     ('jump', 3), ('fall', 1), ('fast_fall', 1),
                                     ('wall', 1), ('wall_jump', 1), ('land', 1)):
                    for index in range(count):
                        with self.subTest(character=character.name, state=state, frame=index, facing=facing):
                            self.player.animation, self.player.frame_index = state, index
                            self.player.draw()
                            sheet, crop, _ = character.sprite(state, index)
                            args = self.render.call_args.args
                            self.assertIs(args[0], self.player.images[sheet])
                            self.assertEqual(args[1], crop)
                            self.assertGreater(args[2], 0)
                            self.assertGreater(args[7], 0)
                            self.assertEqual(args[8], facing)

    def test_chain_slam_body_anchor_matches_collision_feet(self):
        player = self.player
        player.equip_character(CHARACTERS[1])
        for facing in (-1, 1):
            player.facing = facing
            for index, elapsed in enumerate((.01, .14, .26), start=3):
                player.draw(10, 20, combat_state='slam_recovery', combat_elapsed=elapsed)
                args = self.render.call_args.args
                _, frame, reference = player.character.air_combat_sprite(index)
                self.assertEqual(args[4], player.character.air_combat_anchor(index))
                self.assertLess(reference, frame[3])
                self.assertAlmostEqual(args[6], player.y-20)
                self.assertAlmostEqual(args[5], player.x-10)

    def test_chain_slam_recovery_uses_the_isolated_single_head_mace_frame(self):
        import json
        from pathlib import Path
        recipe = json.loads((Path(__file__).resolve().parents[1] / 'tools' / 'atlas_sources' / 'recipe.json').read_text(encoding='utf-8-sig'))
        frame = recipe['chain']['air_combat.5']
        self.assertEqual(frame['source_file'], 'chain_recovery_fixed.png')
        self.assertEqual(frame['source'], [381, 321, 700, 715])

    def setUp(self):
        loader = patch('player.p.load_image', side_effect=lambda path: Mock(name=path))
        loader.start()
        self.addCleanup(loader.stop)
        renderer = patch('player.draw_pose')
        self.render = renderer.start()
        self.addCleanup(renderer.stop)
        self.player = Player()

    def test_air_wall_and_landing_transitions_for_each_character(self):
        player = self.player
        for character in CHARACTERS:
            player.equip_character(character)
            player.is_grounded = False
            player.vy = 400
            player.update_animation(.06, 1)
            self.assertEqual((player.animation, player.frame_index), ('jump', 1))
            player.vy = -50
            player.update_animation(.01, 1)
            self.assertEqual(player.animation, 'fall')
            player.wall_side = -1
            player.update_animation(.25, 1)
            self.assertEqual((player.animation, player.frame_index), ('wall', 0))
            player.draw()
            args = self.render.call_args.args
            self.assertEqual(args[8], -1)
            left, _, width, _ = character.content_bounds(character.action_frames[4])
            reference = character.sprite('wall', 0)[2]
            self.assertAlmostEqual(args[5] - (left + width - 256) * player.display_height / reference,
                                   player.x - s.COLLISION_WIDTH / 2)
            player.wall_side = 0
            player.fast_falling = True
            player.update_animation(.01, 0)
            self.assertEqual(player.animation, 'fast_fall')
            player.is_grounded = True
            player.fast_falling = False
            player.update_animation(.01, 0)
            self.assertEqual(player.animation, 'land')
            player.update_animation(.2, 0)
            player.update_animation(.01, 0)
            self.assertEqual(player.animation, 'idle')

    def test_sheets_feet_and_collision_are_independent(self):
        player = self.player
        original_box = player.get_bb()
        for state, count in (('idle', 1), ('walk', 6), ('dash', 4), ('jump', 3),
                             ('fall', 1), ('fast_fall', 1), ('wall_jump', 1), ('land', 1)):
            for index in range(count):
                player.animation, player.frame_index = state, index
                player.draw(10)
                sheet, frame, reference = player.character.sprite(state, index)
                args = self.render.call_args.args
                self.assertEqual(args[1], frame)
                self.assertAlmostEqual(args[5], player.x - 10)
                self.assertAlmostEqual(args[6], player.y)
                self.assertEqual((args[2], args[7]), (reference, player.display_height))
                self.assertEqual(player.get_bb(), original_box)

    def test_combat_sheet_replaces_player_pose_without_changing_collision(self):
        player = self.player
        original_box = player.get_bb()
        for character in CHARACTERS:
            player.equip_character(character)
            player.draw(combat_state='attack', combat_elapsed=.20, combat_facing=-1)
            args = self.render.call_args.args
            _, frame, _ = character.combat_sprite(2)
            self.assertEqual(args[1], frame)
            self.assertEqual(args[8], -1)
            self.assertEqual(player.get_bb(), original_box)
            player.draw(combat_state='dead', combat_elapsed=1)
            dead_args = self.render.call_args.args
            self.assertEqual(dead_args[1], character.combat_sprite(11)[1])

    def test_tail_attack_body_anchor_is_stable_and_hit_effect_is_not_clipped(self):
        player = self.player
        player.equip_character(CHARACTERS[2])
        for index, elapsed in enumerate((.01, .09, .20)):
            player.draw(combat_state='attack', combat_elapsed=elapsed)
            args = self.render.call_args.args
            _, frame, reference = player.character.combat_sprite(index)
            self.assertEqual(args[1], frame)
            self.assertAlmostEqual(args[5], player.x)
        player.draw(combat_state='attack', combat_elapsed=.20, combat_facing=-1)
        args = self.render.call_args.args
        _, _, reference = player.character.combat_sprite(2)
        self.assertAlmostEqual(args[5], player.x)
        left, _, width, _ = player.character.content_bounds(player.character.combat_frames[2])
        self.assertLess(left + width, 480)
        self.assertGreater(left + width, 256)

    def test_death_frames_use_only_the_lower_fallen_pose_area(self):
        for character in CHARACTERS[:3]:
            _, frame, reference = character.combat_sprite(11)
            _, bottom, _, height = character.content_bounds(frame)
            self.assertEqual(bottom, 128)
            self.assertLess(height, reference)

    def test_tail_and_chain_air_attack_sheets_follow_combat_state(self):
        player = self.player
        player.equip_character(CHARACTERS[2])
        player.is_grounded = False
        player.facing = -1
        for index in range(5):
            elapsed = (index + .5) * s.ATTACK_ANIMATION_DURATION / 5
            player.draw(combat_state='attack', combat_elapsed=elapsed, combat_facing=1)
            args = self.render.call_args.args
            self.assertEqual(args[1], player.character.air_combat_sprite(index)[1])
            self.assertEqual(args[8], 1)
        player.equip_character(CHARACTERS[1])
        player.draw(combat_state='slam', combat_elapsed=.12)
        args = self.render.call_args.args
        self.assertEqual(args[1], player.character.air_combat_sprite(1)[1])
        player.draw(combat_state='slam_recovery', combat_elapsed=.2)
        args = self.render.call_args.args
        self.assertEqual(args[1], player.character.air_combat_sprite(4)[1])

    def test_tail_grapple_sheet_follows_skill_state(self):
        player = self.player
        player.equip_character(CHARACTERS[2])
        player.draw(combat_state='grapple_cast', combat_elapsed=.1, combat_facing=-1)
        args = self.render.call_args.args
        self.assertEqual(args[1], player.character.skill_sprite('grapple', 1)[1])
        self.assertEqual(args[8], -1)
        player.draw(combat_state='grapple_pull', combat_elapsed=.2, combat_facing=1)
        args = self.render.call_args.args
        self.assertEqual(args[1], player.character.skill_sprite('grapple', 3)[1])
        player.draw(combat_state='grapple_pull', combat_elapsed=2, combat_facing=1)
        self.assertEqual(self.render.call_args.args[1], args[1])

    def test_shadow_air_attack_parry_and_death_sequences(self):
        player = self.player
        player.equip_character(CHARACTERS[-1])
        self.assertEqual(player.character.name, 'shadow')
        player.is_grounded = False
        for index, elapsed in enumerate((0, .10, .20)):
            player.draw(combat_state='attack', combat_elapsed=elapsed, combat_facing=-1)
            args = self.render.call_args.args
            self.assertEqual(args[1], player.character.air_combat_frames[index])
            self.assertEqual(args[8], -1)
        player.draw(combat_state='parry')
        self.assertEqual(self.render.call_args.args[1], player.character.combat_frames[0])
        for index, elapsed in ((9, 0), (10, .16), (11, .31), (11, 2)):
            player.draw(combat_state='dead', combat_elapsed=elapsed)
            self.assertEqual(self.render.call_args.args[1], player.character.combat_frames[index])

    def test_all_characters_guard_and_success_frames(self):
        for character in CHARACTERS:
            self.player.equip_character(character)
            for state, elapsed, index in (('parry', 0, 0), ('parry', s.PARRY_WINDOW, 3),
                                           ('parry_success', 0, 4), ('parry_success', .15, 5)):
                for facing in (-1, 1):
                    self.player.draw(combat_state=state, combat_elapsed=elapsed, combat_facing=facing)
                    args = self.render.call_args.args
                    self.assertEqual(args[1], character.combat_frames[index])
                    self.assertEqual(args[8], facing)

    def test_hurt_and_death_sequences_for_every_character(self):
        for character in CHARACTERS:
            for state, first, step in (('hurt', 6, .06), ('dead', 9, .15)):
                for index, elapsed in ((0, -.5), (0, 0), (1, step), (2, 2*step), (2, 1)):
                    pose = character.combat_pose(state, elapsed, True, 0)
                    self.assertEqual(pose, character.combat_sprite(first + index))
