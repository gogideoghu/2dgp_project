import unittest
from unittest.mock import Mock, patch

from characters import CHARACTERS
from player import Player
import settings as s


class AnimationTests(unittest.TestCase):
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
                            args = self.player.images[sheet].clip_composite_draw.call_args.args
                            self.assertEqual(args[:4], crop)
                            self.assertGreater(args[8], 0)
                            self.assertGreater(args[9], 0)
                            self.assertEqual(args[5], 'h' if facing < 0 else '')

    def test_chain_slam_body_anchor_matches_collision_feet(self):
        player = self.player
        player.equip_character(CHARACTERS[1])
        for facing in (-1, 1):
            player.facing = facing
            for index, elapsed in enumerate((.01, .14, .26), start=3):
                player.draw(10, 20, combat_state='slam_recovery', combat_elapsed=elapsed)
                args = player.images['air_combat'].clip_composite_draw.call_args.args
                _, frame, reference = player.character.air_combat_sprite(index)
                ax, ay = player.character.air_combat_anchor(index)
                scale = player.display_height / reference
                self.assertLess(reference, frame[3])
                self.assertAlmostEqual(args[7] - args[9]/2 + ay*scale, player.y-20)
                self.assertAlmostEqual(args[6] + facing*(ax-frame[2]/2)*scale, player.x-10)

    def test_chain_slam_recovery_uses_the_isolated_single_head_mace_frame(self):
        import json
        from pathlib import Path
        recipe = json.loads((Path(__file__).parent / 'tools' / 'atlas_sources' / 'recipe.json').read_text(encoding='utf-8-sig'))
        frame = recipe['chain']['air_combat.5']
        self.assertEqual(frame['source_file'], 'chain_recovery_fixed.png')
        self.assertEqual(frame['source'], [381, 321, 700, 715])

    def setUp(self):
        loader = patch('player.p.load_image', side_effect=lambda path: Mock(name=path))
        loader.start()
        self.addCleanup(loader.stop)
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
            args = player.images['actions'].clip_composite_draw.call_args.args
            self.assertEqual(args[5], 'h')
            left, _, width, _ = character.content_bounds(character.action_frames[4])
            self.assertAlmostEqual(args[6] - (left + width - 256) * player.display_height / 128,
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
                args = player.images[sheet].clip_composite_draw.call_args.args
                self.assertEqual(args[:4], frame)
                self.assertAlmostEqual(args[6], player.x - 10)
                self.assertAlmostEqual(args[7] - args[9] / 2 + 128 * player.display_height / reference, player.y)
                self.assertAlmostEqual(args[8] / args[9], frame[2] / frame[3])
                self.assertEqual(player.get_bb(), original_box)

    def test_combat_sheet_replaces_player_pose_without_changing_collision(self):
        player = self.player
        original_box = player.get_bb()
        for character in CHARACTERS:
            player.equip_character(character)
            player.draw(combat_state='attack', combat_elapsed=.20, combat_facing=-1)
            args = player.images['combat'].clip_composite_draw.call_args.args
            _, frame, _ = character.combat_sprite(2)
            self.assertEqual(args[:4], frame)
            self.assertEqual(args[5], 'h')
            self.assertEqual(player.get_bb(), original_box)
            player.draw(combat_state='dead', combat_elapsed=1)
            dead_args = player.images['combat'].clip_composite_draw.call_args.args
            self.assertEqual(dead_args[:4], character.combat_sprite(11)[1])

    def test_tail_attack_body_anchor_is_stable_and_hit_effect_is_not_clipped(self):
        player = self.player
        player.equip_character(CHARACTERS[2])
        for index, elapsed in enumerate((.01, .09, .20)):
            player.draw(combat_state='attack', combat_elapsed=elapsed)
            args = player.images['combat'].clip_composite_draw.call_args.args
            _, frame, reference = player.character.combat_sprite(index)
            self.assertEqual(args[:4], frame)
            self.assertAlmostEqual(args[6], player.x)
        player.draw(combat_state='attack', combat_elapsed=.20, combat_facing=-1)
        args = player.images['combat'].clip_composite_draw.call_args.args
        _, _, reference = player.character.combat_sprite(2)
        self.assertAlmostEqual(args[6], player.x)
        left, _, width, _ = player.character.content_bounds(player.character.combat_frames[2])
        self.assertLess(left + width, 480)
        self.assertGreater(left + width, 256)

    def test_death_frames_use_only_the_lower_fallen_pose_area(self):
        for character in CHARACTERS[:3]:
            _, frame, _ = character.combat_sprite(11)
            _, bottom, _, height = character.content_bounds(frame)
            self.assertEqual(bottom, 128)
            self.assertLess(height, 128)

    def test_tail_and_chain_air_attack_sheets_follow_combat_state(self):
        player = self.player
        player.equip_character(CHARACTERS[2])
        player.is_grounded = False
        player.facing = -1
        player.draw(combat_state='attack', combat_elapsed=.25, combat_facing=1)
        args = player.images['air_combat'].clip_composite_draw.call_args.args
        self.assertEqual(args[:4], player.character.air_combat_sprite(2)[1])
        self.assertEqual(args[5], '')
        player.equip_character(CHARACTERS[1])
        player.draw(combat_state='slam', combat_elapsed=.12)
        args = player.images['air_combat'].clip_composite_draw.call_args.args
        self.assertEqual(args[:4], player.character.air_combat_sprite(1)[1])
        player.draw(combat_state='slam_recovery', combat_elapsed=.2)
        args = player.images['air_combat'].clip_composite_draw.call_args.args
        self.assertEqual(args[:4], player.character.air_combat_sprite(4)[1])

    def test_tail_grapple_sheet_follows_skill_state(self):
        player = self.player
        player.equip_character(CHARACTERS[2])
        player.draw(combat_state='grapple_cast', combat_elapsed=.1, combat_facing=-1)
        args = player.images['skill'].clip_composite_draw.call_args.args
        self.assertEqual(args[:4], player.character.skill_sprite('grapple', 1)[1])
        self.assertEqual(args[5], 'h')
        player.draw(combat_state='grapple_pull', combat_elapsed=.2, combat_facing=1)
        args = player.images['skill'].clip_composite_draw.call_args.args
        self.assertEqual(args[:4], player.character.skill_sprite('grapple', 3)[1])
        player.draw(combat_state='grapple_pull', combat_elapsed=2, combat_facing=1)
        self.assertEqual(player.images['skill'].clip_composite_draw.call_args.args[:4], args[:4])

    def test_shadow_air_attack_parry_and_death_sequences(self):
        player = self.player
        player.equip_character(CHARACTERS[-1])
        self.assertEqual(player.character.name, 'shadow')
        player.is_grounded = False
        for index, elapsed in enumerate((0, .10, .20)):
            player.draw(combat_state='attack', combat_elapsed=elapsed, combat_facing=-1)
            args = player.images['air_combat'].clip_composite_draw.call_args.args
            self.assertEqual(args[:4], player.character.air_combat_frames[index])
            self.assertEqual(args[5], 'h')
        player.draw(combat_state='parry')
        self.assertEqual(player.images['combat'].clip_composite_draw.call_args.args[:4], player.character.combat_frames[0])
        for index, elapsed in ((9, 0), (10, .16), (11, .31), (11, 2)):
            player.draw(combat_state='dead', combat_elapsed=elapsed)
            self.assertEqual(player.images['combat'].clip_composite_draw.call_args.args[:4], player.character.combat_frames[index])

    def test_all_characters_guard_and_success_frames(self):
        for character in CHARACTERS:
            self.player.equip_character(character)
            for state, elapsed, index in (('parry', 0, 0), ('parry', s.PARRY_WINDOW, 3),
                                           ('parry_success', 0, 4), ('parry_success', .15, 5)):
                for facing in (-1, 1):
                    self.player.draw(combat_state=state, combat_elapsed=elapsed, combat_facing=facing)
                    args = self.player.images['combat'].clip_composite_draw.call_args.args
                    self.assertEqual(args[:4], character.combat_frames[index])
                    self.assertEqual(args[5], 'h' if facing < 0 else '')
