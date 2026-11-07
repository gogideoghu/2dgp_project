"""Character definitions and packed-atlas frame lookup."""
from dataclasses import dataclass
import json
import settings as s


with (s.IMAGE_PATH.parent / 'atlas_manifest.json').open(encoding='utf-8-sig') as source:
    ATLAS_MANIFEST = json.load(source)
with (s.IMAGE_PATH.parent / 'sprite_frames.json').open(encoding='utf-8-sig') as source:
    FRAME_DATA = json.load(source)


def atlas_frame(name, sheet, frame):
    """Move a source-sheet bottom-left crop into its packed atlas."""
    placement = ATLAS_MANIFEST[name]['sheets'][sheet]
    x, y, width, height = frame
    return placement['x'] + x, placement['bottom'] + y, width, height


def atlas_frames(name, sheet, frames):
    return tuple(atlas_frame(name, sheet, tuple(frame)) for frame in frames)


def grid_frames(width, height, columns, rows):
    """Full cells, top-to-bottom in source reading order, for pico2d."""
    frames = []
    for row in range(rows):
        top, bottom = round(row * height / rows), round((row + 1) * height / rows)
        for column in range(columns):
            left, right = round(column * width / columns), round((column + 1) * width / columns)
            frames.append((left, height - bottom, right - left, bottom - top))
    return tuple(frames)


@dataclass(frozen=True)
class Character:
    name: str
    max_hp: int
    speed: float
    frames: tuple
    dash_frames: tuple
    idle_frame: tuple
    action_frames: tuple
    combat_frames: tuple
    combat_reference_height: float
    combat_x_offsets: tuple
    air_combat_frames: tuple
    air_combat_reference_height: float
    skills: tuple
    skill_frames: dict

    def sprite(self, animation, index=0):
        if animation == 'idle':
            return 'idle', self.idle_frame, self.idle_frame[3]
        if animation == 'walk':
            return 'walk', self.frames[index], max(frame[3] for frame in self.frames)
        indices = {'dash': (8, 9, 10, 11), 'jump': (0, 1, 2),
                   'fall': (2,), 'fast_fall': (6,), 'wall': (4, 5),
                   'wall_jump': (7,), 'land': (3,)}
        return 'actions', self.action_frames[indices[animation][index]], max(
            self.action_frames[index][3] for index in (2, 4))

    def combat_sprite(self, index):
        return 'combat', self.combat_frames[index], self.combat_reference_height

    def combat_x_offset(self, index):
        return self.combat_x_offsets[index]

    def air_combat_sprite(self, index):
        return 'air_combat', self.air_combat_frames[index], self.air_combat_reference_height

    def skill_sprite(self, skill, index):
        frames = self.skill_frames[skill]
        return 'skill', frames[index], max(frame[3] for frame in frames)


# Crops from original sheets; atlas_frame translates them during construction.
COMBAT_FRAME_DATA = {
    'dummy': ((19, 625, 251, 286), (479, 625, 246, 313), (853, 625, 404, 274),
              (1257, 625, 312, 285), (45, 313, 374, 312), (419, 313, 305, 312),
              (853, 313, 299, 312), (1331, 313, 218, 312), (53, 0, 211, 313),
              (482, 5, 264, 308), (859, 2, 298, 311), (1259, 4, 366, 180)),
    'chain': ((33, 623, 221, 310), (485, 623, 305, 273), (876, 623, 387, 283),
              (1263, 623, 369, 279), (33, 311, 362, 312), (492, 311, 350, 312),
              (842, 311, 396, 312), (1327, 311, 241, 312), (46, 0, 225, 311),
              (495, 8, 231, 303), (923, 8, 246, 303), (1293, 10, 336, 180)),
    'tail': ((18, 626, 400, 305), (418, 626, 359, 309), (847, 626, 458, 313),
             (1256, 626, 368, 299), (0, 313, 418, 313), (418, 313, 360, 313),
             (852, 313, 288, 313), (1293, 313, 281, 313), (67, 0, 207, 313),
             (476, 6, 236, 307), (852, 9, 345, 304), (1267, 2, 404, 180)),
}
COMBAT_X_OFFSETS = {'tail': (88, -43, 106, 0, 0, 0, 0, 0, 0, 0, 0, 0)}
AIR_COMBAT_FRAME_DATA = {
    'tail': ((90, 506, 327, 395), (564, 492, 542, 438), (1206, 469, 438, 450),
             (25, 11, 519, 426), (571, 51, 448, 354), (1186, 17, 374, 290)),
    'chain': ((85, 466, 293, 434), (562, 466, 563, 462), (1125, 466, 499, 464),
              (87, 8, 475, 458), (562, 1, 563, 465), (1125, 11, 533, 455)),
}
SKILL_FRAME_DATA = {
    'tail': {'grapple': ((55, 473, 422, 438), (575, 472, 540, 436), (1115, 479, 510, 417),
                         (27, 45, 530, 385), (557, 51, 558, 402), (1115, 25, 465, 360))},
}


def generated_data(name):
    sheets = ATLAS_MANIFEST[name]['sheets']
    walk = grid_frames(sheets['walk']['width'], sheets['walk']['height'], 6, 2)[:6]
    actions = grid_frames(sheets['actions']['width'], sheets['actions']['height'], 4, 3)
    combat = grid_frames(sheets['combat']['width'], sheets['combat']['height'], 4, 3)
    return walk, actions, combat, (0, 0, sheets['idle']['width'], sheets['idle']['height'])


def character(name, hp, speed, skills):
    if name in FRAME_DATA:
        source = FRAME_DATA[name]
        walk = atlas_frames(name, 'walk', source['walk'])
        actions = atlas_frames(name, 'actions', source['actions'])
        idle = atlas_frame(name, 'idle', source['idle'][0])
        combat = atlas_frames(name, 'combat', COMBAT_FRAME_DATA[name])
    else:
        walk, actions, raw_combat, raw_idle = generated_data(name)
        combat = atlas_frames(name, 'combat', raw_combat)
        idle = atlas_frame(name, 'idle', raw_idle)
    air = atlas_frames(name, 'air_combat', AIR_COMBAT_FRAME_DATA[name]) if name in AIR_COMBAT_FRAME_DATA else ()
    skills_frames = {skill: atlas_frames(name, 'skill', frames)
                     for skill, frames in SKILL_FRAME_DATA.get(name, {}).items()}
    return Character(name, hp, speed, walk, actions[8:12], idle, actions, combat,
                     max(frame[3] for frame in combat), COMBAT_X_OFFSETS.get(name, (0,) * len(combat)),
                     air, max((frame[3] for frame in air), default=0), skills, skills_frames)


CHARACTERS = tuple(character(*values) for values in (
    ('dummy', 100, 300, (None, None, None)),
    ('chain', 75, 360, (None, None, None)),
    ('tail', 50, 430, ('grapple', None, None)),
    ('gauntlet', 125, 330, (None, None, None)),
    ('shock', 80, 400, (None, None, None)),
))
