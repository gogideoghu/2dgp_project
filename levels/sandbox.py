"""Basic combat and movement test map with all six characters."""
from boss import GauntletBoss
from combat import Enemy
from inventory import Inventory
from levels import Level
from world import World
import settings as s


SPAWN_X = 1900


class SandboxWorld(World):
    width, height = 3800, s.WORLD_HEIGHT
    base_walls = (
        (720, s.GROUND_Y, 880, s.GROUND_Y + 300),
        (1250, s.GROUND_Y, 1380, s.GROUND_Y + 140),
        (2600, s.GROUND_Y, 2730, s.GROUND_Y + 600),
        (3070, s.GROUND_Y, 3200, s.GROUND_Y + 600),
    )

    def install_skill_objects(self):
        ground = s.GROUND_Y
        self.fragile_wall = (375, ground, 419, ground+167)
        self.sensor_gate = (1460, ground, 1480, ground+180)
        self.anchors = ((2470, ground+216),)
        for bounds in (self.fragile_wall, self.sensor_gate):
            if bounds not in self.walls:
                self.walls += (bounds,)
        self.install_power_gate((3520, ground+60), (3600, ground, 3632, ground+185))


class SandboxLevel(Level):
    def __init__(self, play_sound=None, *, gauntlet_boss=False):
        super().__init__(SandboxWorld(), play_sound)
        self.world.install_skill_objects()
        self.player.x = SPAWN_X
        self.inventory = Inventory()
        self.combat.enemies = [Enemy(x, kind) for x, kind in (
            (1050, 'melee'), (1670, 'melee'), (2160, 'melee'),
            (2390, 'ranged'), (2870, 'ranged'), (3440, 'melee'))]
        if gauntlet_boss:
            self.combat.enemies.append(GauntletBoss(self.world, SPAWN_X+300, s.GROUND_Y))
        self.world.follow(self.player)
