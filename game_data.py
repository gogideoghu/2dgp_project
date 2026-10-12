"""Shared character/skill balance definitions. Effects are evaluated live."""
from dataclasses import dataclass

TILES_PER_STAGE = 3
BOARD_RADIUS = 4


@dataclass(frozen=True)
class Effect:
    stat: str
    base: float
    tile_coefficient: float
    cap: float
    unit: str

    def resolve(self, stage):
        value = min(self.cap, self.base + stage*self.tile_coefficient)
        return dict(base=self.base, coefficient=self.tile_coefficient,
                    bonus=value-self.base, final=value, cap=self.cap, unit=self.unit)


@dataclass(frozen=True)
class Skill:
    name: str
    cost: int
    effect: Effect
    description: str


@dataclass(frozen=True)
class Character:
    name: str
    max_hp: float
    max_cost: int
    skills: dict
    spread_steps: int


CHARACTERS = {
    'fire': Character('Fire', 24, 5, {
        'move': Skill('Move', 1, Effect('range', 1, 0, 1, 'tiles'), 'Move to an empty adjacent tile.'),
        'attack': Skill('Flame strike', 2, Effect('damage', 3, .5, 6, 'damage'), 'Strike an adjacent enemy.'),
        'teleport': Skill('Flame step', 1, Effect('range', 2, 1, 6, 'tiles'), 'Teleport to your own unoccupied tile.'),
        'claim': Skill('Ignite land', 1, Effect('range', 3, 1, 5, 'tiles'), 'Capture an unoccupied tile in range.'),
        'passive': Skill('Spreading fire', 0, Effect('damage', 1, .1, 2, 'damage'),
                         'Each capture spreads along its direction for two steps; burn enemy on owned land once.'),
    }, spread_steps=2)
}
