"""Playable levels share one player, combat simulation and renderer per session."""
from combat import Combat
from display import draw_scene
from player import Player


class Level:
    def __init__(self, world, play_sound=None):
        self.world = world
        self.player = Player()
        self.player.world = world
        self.combat = Combat(self.player, play_sound)
        self.inventory = None
        self.complete = False

    def update(self, dt):
        self.combat.update(dt)

    def draw(self, font):
        draw_scene(self.player, self.combat, font)
