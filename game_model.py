"""Land Lords rules: unlimited turns, live territory scaling, KO victory."""
from dataclasses import dataclass
import random
from game_data import CHARACTERS, BOARD_RADIUS, TILES_PER_STAGE

DIRECTIONS = ((1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1))
MAX_COST = CHARACTERS['fire'].max_cost
MAX_HP = CHARACTERS['fire'].max_hp
ACTION_COST = {k: v.cost for k, v in CHARACTERS['fire'].skills.items() if k != 'passive'}


def distance(a, b):
    q, r = a[0]-b[0], a[1]-b[1]
    return max(abs(q), abs(r), abs(q+r))


def outward(origin, target):
    q, r = target[0]-origin[0], target[1]-origin[1]
    if q == r == 0:
        return None
    return max(DIRECTIONS, key=lambda d: q*d[0]+r*d[1]+(q*d[1]+r*d[0])/2)


@dataclass
class Tile:
    owner: int | None = None
    direction: tuple | None = None
    spread_remaining: int = 0


@dataclass
class Player:
    position: tuple
    hp: float | None = None
    cost: int | None = None
    character: str = 'fire'

    def __post_init__(self):
        if self.hp is None:
            self.hp = self.max_hp
        if self.cost is None:
            self.cost = self.max_cost

    @property
    def definition(self):
        return CHARACTERS[self.character]

    @property
    def max_hp(self):
        return self.definition.max_hp

    @property
    def max_cost(self):
        return self.definition.max_cost


class Game:
    def __init__(self, first_player=None):
        radius = BOARD_RADIUS
        self.tiles = {(q, r): Tile() for q in range(-radius, radius+1)
                      for r in range(-radius, radius+1) if distance((0, 0), (q, r)) <= radius}
        self.players = [Player((-radius, 0)), Player((radius, 0))]
        self.active = random.randrange(2) if first_player is None else first_player
        self.turn = 1  # Monotonic action-turn identifier, never a countdown.
        self.finished = False
        self.winner = None
        self.result = ''
        self.feedback = ''
        self.feedback_revision = 0
        self.message = f'P{self.active+1} starts. Expand territory to empower skills.'
        for i, player in enumerate(self.players):
            self.tiles[player.position].owner = i

    def territory(self, player):
        return sum(t.owner == player for t in self.tiles.values())

    def tile_stage(self, player):
        return self.territory(player)//TILES_PER_STAGE

    def skill_info(self, player, action):
        skill = self.players[player].definition.skills[action]
        count = self.territory(player)
        stage = count//TILES_PER_STAGE
        return dict(name=skill.name, cost=skill.cost, description=skill.description,
                    stat=skill.effect.stat, tiles=count, stage=stage, **skill.effect.resolve(stage))

    def effect(self, player, action):
        return self.skill_info(player, action)['final']

    def skill_lines(self, player, action):
        s = self.skill_info(player, action)
        return [f"{s['name']} | cost {s['cost']}",
                f"Base {s['base']:g} + stage x {s['coefficient']:g} (cap {s['cap']:g})",
                f"Tiles {s['tiles']} / stage {s['stage']} / bonus +{s['bonus']:g}",
                f"FINAL {s['final']:g} {s['unit']}"]

    def _stage_feedback(self, before):
        changes = [f'P{i+1} STAGE {old} -> {self.tile_stage(i)}'
                   for i, old in enumerate(before) if old != self.tile_stage(i)]
        if changes:
            self.feedback = ' | '.join(changes)
            self.feedback_revision += 1

    def error(self, action, target):
        if self.finished:
            return 'Match over. Press R to restart.'
        if action not in ACTION_COST or target not in self.tiles:
            return 'Choose a tile on the board.'
        actor, enemy = self.players[self.active], self.players[1-self.active]
        if actor.cost < self.skill_info(self.active, action)['cost']:
            return 'Not enough cost. End your turn.'
        dist = distance(actor.position, target)
        if action == 'move' and (dist != 1 or target == enemy.position):
            return 'Move to an empty adjacent tile.'
        if action == 'attack' and (target != enemy.position or dist != 1):
            return 'Attack the adjacent enemy character.'
        if action == 'teleport' and (self.tiles[target].owner != self.active or
                target in (actor.position, enemy.position) or dist > self.effect(self.active, 'teleport')):
            return f'Teleport to your own empty tile within {self.effect(self.active, "teleport"):g}.'
        if action == 'claim' and (dist > self.effect(self.active, 'claim') or
                self.tiles[target].owner == self.active or target == enemy.position):
            return f'Claim a new empty tile within {self.effect(self.active, "claim"):g}.'
        return None

    def valid_targets(self, action):
        return {pos for pos in self.tiles if self.error(action, pos) is None}

    def claim(self, target, origin, direction=None, spread_remaining=None):
        before = [self.tile_stage(i) for i in (0, 1)]
        tile = self.tiles[target]
        tile.owner = self.active
        tile.direction = direction if direction is not None else outward(origin, target)
        tile.spread_remaining = (self.players[self.active].definition.spread_steps
                                 if spread_remaining is None else spread_remaining) if tile.direction else 0
        self._stage_feedback(before)

    def deal_damage(self, player, amount):
        self.players[player].hp = max(0, round(self.players[player].hp-amount, 4))
        self.check_knockout()

    def act(self, action, target):
        error = self.error(action, target)
        if error:
            self.message = error
            return False
        actor = self.players[self.active]
        cost = self.skill_info(self.active, action)['cost']
        actor.cost -= cost
        detail = ''
        if action == 'move':
            origin = actor.position
            actor.position = target
            if self.tiles[target].owner != self.active:
                self.claim(target, origin)
        elif action == 'teleport':
            actor.position = target
        elif action == 'claim':
            self.claim(target, actor.position)
        elif action == 'attack':
            damage = self.effect(self.active, 'attack')
            self.deal_damage(1-self.active, damage)
            detail = f' / {damage:g} damage'
        self.message = f'P{self.active+1}: {action} (-{cost} cost){detail}.'
        return True

    def check_knockout(self):
        for i, player in enumerate(self.players):
            if player.hp <= 0:
                self.finished = True
                self.winner = 1-i
                self.result = f'P{self.winner+1} wins by knockout!'
                return True
        return False

    def end_turn(self):
        if self.finished:
            return
        before = [self.tile_stage(i) for i in (0, 1)]
        spread = {}
        # Each frontier is consumed once. Its child inherits one fewer step,
        # never a fresh full budget. Snapshot avoids same-turn chain spreading.
        for pos, tile in sorted(self.tiles.items()):
            if tile.owner == self.active and tile.direction is not None and tile.spread_remaining > 0:
                remaining = tile.spread_remaining-1
                tile.spread_remaining = 0
                target = pos[0]+tile.direction[0], pos[1]+tile.direction[1]
                if target in self.tiles and self.tiles[target].owner != self.active:
                    existing = spread.get(target)
                    if existing is None or remaining > existing[1]:
                        spread[target] = (tile.direction, remaining)
        for target, (direction, remaining) in spread.items():
            self.claim(target, target, direction, spread_remaining=remaining)
        self._stage_feedback(before)
        enemy = self.players[1-self.active]
        damage = 0
        if self.tiles[enemy.position].owner == self.active:
            damage = self.effect(self.active, 'passive')
            self.deal_damage(1-self.active, damage)
        self.message = f'Fire: {len(spread)} tiles captured / {damage:g} damage.'
        if self.finished:
            return
        self.active = 1-self.active
        self.turn += 1
        self.players[self.active].cost = self.players[self.active].max_cost
        self.message = f'P{self.active+1} turn. ' + self.message
