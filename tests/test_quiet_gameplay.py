"""Audio, gameplay overlays and one-time exploration tips."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from combat_audio import CUES
from display import game_canvas
from game_menu import Game
from levels.campaign import CampaignLevel
from levels.legacy_v2 import Campaign
from levels.mechanics import EXPLANATIONS, SECONDS
from levels.sandbox import SandboxLevel
from levels.tutorial import TutorialLevel


class UnlockTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.slot = Path(root.name) / 'save.json'
        images = patch('player.p.load_image')
        images.start()
        self.addCleanup(images.stop)
        self.sounds = []
        self.level = self.start()

    def start(self):
        level = CampaignLevel(play_sound=self.sounds.append, save_path=self.slot)
        self.addCleanup(level.close)
        return level

    def test_landing_and_leaving_combat_are_silent(self):
        self.assertNotIn('ready', CUES)
        level = self.level
        level.combat.quiet_time = 3.999
        self.assertFalse(level.combat.can_switch_character())
        level.update(1 / 120)
        self.assertTrue(level.combat.can_switch_character())
        level.player.is_grounded = False
        level.player.vy = -10
        for _ in range(3):
            level.update(1 / 120)
        self.assertTrue(level.combat.can_switch_character())
        self.assertEqual(self.sounds, [])
        level.combat.start_basic_attack()
        self.assertEqual(self.sounds, ['swing'])

    def test_each_ability_once_across_reentry_and_resume(self):
        level = self.level
        level.dead.update(level.opening)
        level.progress()
        self.assertFalse(level.tips.queue)
        for zone, hero in [('A3', 'chain'), ('T0', 'tail'), ('G0', 'gauntlet'), ('E0', 'shock')]:
            level.dead.update(level.roster[zone])
            level.progress()
            self.assertEqual(list(level.tips.queue), [hero])
            level.tips.update(SECONDS)
            level.update_inventory()
            level.progress()
            self.assertFalse(level.tips.queue)
            level = self.start()
            self.assertIn(hero, [c.name for c in level.inventory.characters])
            level.progress()
            self.assertFalse(level.tips.queue)
        level.dead.update(level.roster['F1'])
        level.progress()
        self.assertTrue(level.complete)
        self.assertFalse(level.tips.queue)

    def test_simultaneous_unlocks_are_sequenced_and_pause_with_menus(self):
        level = self.level
        level.dead.update(level.roster['S0'])
        level.progress()
        self.assertEqual(list(level.tips.queue), ['shadow', 'travel'])
        game = Game()
        game.level = level
        level.map_open = True
        game.update(20)
        level.map_open = False
        level.inventory.is_open = True
        game.update(20)
        level.inventory.is_open = False
        self.assertEqual(level.tips.remaining, SECONDS)
        for key in ('shadow', 'travel'):
            self.assertEqual(level.tips.queue[0], key)
            for _ in range(round(SECONDS * 120)):
                game.update(1 / 120)
        self.assertFalse(level.tips.queue)
        level = self.start()
        self.assertIn('S0', level.waypoints)
        level.flags.add('B1.LEDGER')
        level.dead.update(level.roster['B1'])
        level.progress()
        self.assertIn('B1', level.waypoints)
        self.assertFalse(level.tips.queue)

    def test_interaction_highlight_matches_real_range_and_required_unlock(self):
        level = self.level
        w = level.world
        box = w.view.ix['B2.LOG'][0]
        x, y = (box[0] + box[2]) / 2, box[1]
        level.place((x, y))
        self.assertIsNone(w.interaction_target('B2.LOG', box))
        level.interact()
        self.assertNotIn('B2.LOG', level.flags)
        level.flags.add('B2.anchor141')
        level.place((x + 131, y))
        self.assertIsNone(w.interaction_target('B2.LOG', box))
        level.place((x + 130, y))
        self.assertEqual(w.interaction_target('B2.LOG', box), 'B2.LOG')
        level.interact()
        self.assertIn('B2.LOG', level.flags)
        self.assertIsNone(w.interaction_target('B2.LOG', box))

    def test_tutorial_and_saved_v2_boss_do_not_repeat_tips(self):
        tutorial = TutorialLevel()
        tutorial.boss.hp = 0
        tutorial.update_objectives()
        self.assertEqual(list(tutorial.tips.queue), ['chain'])
        tutorial.tips.update(SECONDS)
        tutorial.update_objectives()
        self.assertFalse(tutorial.tips.queue)
        with patch('levels.legacy_v2.SAVE', self.slot):
            old = Campaign()
            old.level.boss.hp = 0
            old.update(1 / 120)
            self.assertEqual(list(old.tips.queue), ['chain'])
            old = Campaign()
            old.update(1 / 120)
            self.assertIn('chain', old.state['heroes'])
            self.assertFalse(old.tips.queue)


class GameplayTextTests(unittest.TestCase):
    def test_only_mechanic_descriptions_reach_the_font_during_play(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch('levels.campaign.SAVE', Path(folder) / 'slot.json'),
            patch('levels.legacy_v2.SAVE', Path(folder) / 'v2.json'),
            patch.dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'),
            game_canvas(True),
        ):
            game = Game()
            font = Mock()
            for factory in (SandboxLevel, TutorialLevel, Campaign, CampaignLevel):
                game.start(factory)
                game.draw(font, font)
                font.draw.assert_not_called()
            level = game.level
            try:
                for pos in [(7500, 8087), (11950, 8722), (11890, 6380), (13550, 4930)]:
                    level.place(pos)
                    game.draw(font, font)
                    font.draw.assert_not_called()
                level.dead.update(level.opening | level.roster['A3'])
                level.progress()
                game.draw(font, font)
                font.draw.assert_called_once()
                self.assertEqual(font.draw.call_args.args[2], EXPLANATIONS['chain'])
                font.reset_mock()
                level.tips.update(SECONDS)
                game.draw(font, font)
                level.combat.hp = 0
                game.draw(font, font)
                level.combat.hp = 50
                level.complete = True
                game.draw(font, font)
                font.draw.assert_not_called()
            finally:
                level.close()
                game.level = None
