"""Encounter fixtures use global landing positions. Travel between fixtures is not timed."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pico2d as p

from characters import CHARACTERS
from levels.campaign import BOSS, CampaignLevel
from levels.dock import ELECTRODES, PLATES, RULES


class RouteTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        loader = patch('player.p.load_image')
        loader.start()
        self.addCleanup(loader.stop)
        self.file = Path(temp.name) / 'slot.json'
        self.game = CampaignLevel(save_path=self.file)
        self.addCleanup(self.game.close)

    def tick(self, n):
        for _ in range(n):
            self.game.update(1 / 120)

    def stand(self, xy, name='dummy', direction=1):
        game = self.game
        self.assertIn(name, [c.name for c in game.inventory.characters])
        game.place(xy)
        game.combat.equip_character(next(c for c in CHARACTERS if c.name == name))
        game.player.facing = direction
        game.combat.quiet_time = 8
        game.combat.state = 'idle'
        game.combat.skill_cooldowns = [0, 0, 0]
        game.combat.shield = game.combat.max_shield
        self.tick(1)

    def cast(self, slot, n):
        self.assertTrue(self.game.combat.use_skill(slot))
        self.tick(n)

    def boss(self, zone):
        game = self.game
        uid = zone + '.' + BOSS[zone]
        l, y, r, _ = game.world.view.ix[uid][0]
        self.stand(((l + r) / 2 - 75, y))
        for i in range(2200):
            if uid in game.dead:
                break
            enemy = game.encounters.live.get(uid)
            if enemy:
                game.player.keys.clear()
                game.player.facing = 1 if enemy.x >= game.player.x else -1
                if abs(enemy.x - game.player.x) > 88:
                    game.player.keys.add(p.SDLK_d if enemy.x > game.player.x else p.SDLK_a)
                elif game.combat.state == 'idle' and i % 28 == 0:
                    game.combat.start_basic_attack()
            self.tick(1)
        self.assertIn(uid, game.dead, zone)
        self.assertIn(zone, game.flags)

    def hook(self, uid):
        cast, pin = RULES['pins'][uid]
        self.stand(cast, 'tail', 1 if pin[0] > cast[0] else -1)
        self.cast(0, 180)
        self.assertIn(uid, self.game.flags)

    def wall(self, uid):
        x, y = PLATES[uid]
        self.stand((x - 270, y), 'chain')
        self.cast(1, 45)
        self.assertIn(uid, self.game.flags)

    def electric(self, uid):
        x, y = ELECTRODES[uid]
        self.stand((x, y - 58), 'shock')
        self.cast(2, 100)
        self.assertIn(uid, self.game.flags)

    def play(self, branches):
        g = self.game
        # Opening roster and hatch input are exercised separately in test_campaign_v4.
        g.dead.update(g.opening)
        g.world.view.gone.update(g.dead)
        g.progress()
        g.world.view.entry = True
        self.boss('A3')
        self.wall('H0.CHAIN_STOP')
        self.stand((5655, 4930))
        g.interact()
        self.assertIn('stern_pass', g.flags)
        self.boss('T0')
        self.hook('T0.anchor139')
        self.hook('D0.anchor138')
        self.assertIn('P10.EXIT', g.flags)
        for branch in branches:
            if branch == 'G0':
                self.boss('G0')
                self.stand((12800, 1450), 'gauntlet', -1)
                self.cast(2, 110)
                self.assertIn('G1', g.flags)
            else:
                self.hook('S0.anchor140')
                self.boss('S0')
                self.stand((13340, 3480), 'shadow', -1)
                g.player.keys.add(p.SDLK_a)
                self.cast(0, 288)
                g.player.keys.clear()
                g.interact()
                self.assertIn('S1', g.flags)
        if len(branches) == 2:
            self.wall('P21.LOCK')
            self.hook('B2.anchor141')
            self.stand((15805, 6670))
            g.interact()
            self.assertIn('B2', g.safe)
            self.stand((18230, 2755), 'shadow')
            self.cast(0, 35)
            self.assertIn('P23.LOCK', g.flags)
            self.stand((19270, 3915), 'gauntlet', -1)
            self.cast(2, 110)
            self.stand((19720, 3915))
            g.interact()
            self.assertIn('B3', g.safe)
        self.boss('E0')
        for uid in ('P17.LOCK', 'R0.RELAY_W', 'R0.RELAY_N', 'P19.CAP'):
            self.electric(uid)
        self.wall('F0.LOCK_J')
        self.hook('F0.anchor142')
        self.electric('F0.FINAL_K')
        self.assertIn('P20.LOCK', g.flags)
        self.boss('F1')
        self.assertTrue(g.complete)
        replay = CampaignLevel(save_path=self.file)
        self.addCleanup(replay.close)
        self.assertTrue(replay.complete)
        self.assertEqual(len(replay.inventory.characters), 4 + len(branches))

    def test_gauntlet_only(self):
        self.play(['G0'])

    def test_shadow_only(self):
        self.play(['S0'])

    def test_shadow_then_gauntlet(self):
        self.play(['S0', 'G0'])
