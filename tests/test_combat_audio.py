from unittest import TestCase
from unittest.mock import call, patch

from types import SimpleNamespace
import pico2d as p
from game_menu import Game
from levels.sandbox import SandboxLevel
from combat import Enemy
from combat_audio import CUES, combat_audio


class CombatAudioTests(TestCase):
    @patch('player.p.load_image')
    def test_attack_hit_defeat_and_parry_remain_connected_after_restart(self, _images):
        sounds = []
        app = Game(play_sound=sounds.append)
        app.start(SandboxLevel)
        app.event(SimpleNamespace(type=p.SDL_KEYDOWN, key=p.SDLK_r))
        game = app.level
        combat = game.combat
        foe = Enemy(game.player.x + 40, 'melee')
        foe.y = game.player.y
        combat.enemies = [foe]
        game.player.facing = 1
        combat.start_basic_attack()
        self.assertEqual(sounds, ['swing'])
        combat.elapsed = combat.weapon.windup
        combat.step_basic_attack()
        combat.step_basic_attack()
        combat.deal_damage(foe, foe.hp)
        combat.deal_damage(foe, 99)
        combat.state = 'idle'
        self.assertTrue(combat.try_parry())
        combat.receive_hit()
        combat.receive_hit()
        self.assertEqual(sounds, ['swing', 'hit', 'defeat', 'parry'])

    @patch('combat_audio.p')
    def test_no_device_needs_no_samples_or_playback(self, mixer):
        mixer.Mix_QuerySpec.return_value = 0
        with combat_audio() as play:
            for cue in CUES:
                play(cue)
        mixer.Mix_LoadWAV.assert_not_called()
        mixer.Mix_PlayChannel.assert_not_called()

    @patch('combat_audio.p')
    def test_same_cue_does_not_stack_while_a_parry_can_sound_over_an_impact(self, mixer):
        mixer.Mix_QuerySpec.return_value = 1
        mixer.Mix_LoadWAV.side_effect = range(1, len(CUES) + 1)
        mixer.Mix_Playing.side_effect = (0, 1, 0)
        with combat_audio() as play:
            play('hit')
            play('hit')
            play('parry')
        self.assertEqual(mixer.Mix_PlayChannel.call_args_list, [call(1, 2, 0), call(3, 4, 0)])
        self.assertEqual(mixer.Mix_FreeChunk.call_count, len(CUES))
