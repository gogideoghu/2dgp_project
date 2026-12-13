"""Playable levels share one player, combat simulation and renderer per session."""
from combat import Combat
from display import draw_scene
from levels.mechanics import MechanicTips
from player import Player


class Level:
    def __init__(self, world, play_sound=None):
        self.world = world
        self.player = Player()
        self.player.world = world
        self.combat = Combat(self.player, play_sound)
        self.inventory = None
        self.tips = MechanicTips()
        self.complete = False

    def update_view(self, dt):
        self.world.track(self.player, dt=dt)

    def update(self, dt):
        self.update_view(dt)
        self.tips.update(dt)
        self.combat.update(dt)

    def draw(self, font):
        draw_scene(self.player, self.combat, font)
        if not self.complete and self.combat.hp > 0 and not (self.inventory and self.inventory.is_open):
            self.tips.draw(font)
