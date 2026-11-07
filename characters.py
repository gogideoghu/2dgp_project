from dataclasses import dataclass
import json
import settings as s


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
        """Return sheet, crop and scale reference; collision size stays independent."""
        if animation == 'idle':
            return 'idle', self.idle_frame, self.idle_frame[3]
        if animation == 'walk':
            return 'walk', self.frames[index], max(f[3] for f in self.frames)
        indices = {'dash': (8, 9, 10, 11), 'jump': (0, 1, 2),
                   'fall': (2,), 'fast_fall': (6,), 'wall': (4, 5),
                   'wall_jump': (7,), 'land': (3,)}
        return 'actions', self.action_frames[indices[animation][index]], max(
            self.action_frames[i][3] for i in (2, 4))

    def combat_sprite(self, index):
        return 'combat', self.combat_frames[index], self.combat_reference_height

    def combat_x_offset(self, index):
        """Horizontal render-only offset in source pixels for a combat frame."""
        return self.combat_x_offsets[index]

    def air_combat_sprite(self, index):
        return 'air_combat', self.air_combat_frames[index], self.air_combat_reference_height

    def skill_sprite(self, skill, index):
        frames = self.skill_frames[skill]
        return 'skill', frames[index], max(frame[3] for frame in frames)


# Crops use pico2d's bottom-left coordinates, measured from the transparent assets.
with (s.IMAGE_PATH.parent / 'sprite_frames.json').open(encoding='utf-8-sig') as source:
    FRAME_DATA = json.load(source)

# Each combat sheet is four columns by three rows: attack sequence, hit reaction,
# then hurt/fall/death. Values are measured after transparent-background processing.
COMBAT_FRAME_DATA = {
    'dummy': ((19, 625, 251, 286), (479, 625, 246, 313), (853, 625, 404, 274),
              (1257, 625, 312, 285), (45, 313, 374, 312), (419, 313, 305, 312),
              (853, 313, 299, 312), (1331, 313, 218, 312), (53, 0, 211, 313),
              (482, 5, 264, 308), (859, 2, 298, 311), (1259, 4, 366, 180)),
    'chain': ((33, 623, 221, 310), (485, 623, 305, 273), (876, 623, 387, 283),
              (1263, 623, 369, 279), (33, 311, 362, 312), (492, 311, 350, 312),
              (842, 311, 396, 312), (1327, 311, 241, 312), (46, 0, 225, 311),
              (495, 8, 231, 303), (923, 8, 246, 303), (1293, 10, 336, 180)),
    'tail': ((18, 626, 400, 305), (418, 626, 359, 309), (847, 626, 409, 294),
             (1256, 626, 368, 299), (0, 313, 418, 313), (418, 313, 360, 313),
             (852, 313, 288, 313), (1293, 313, 281, 313), (67, 0, 207, 313),
             (476, 6, 236, 307), (852, 9, 345, 304), (1267, 2, 404, 180)),
}

# Wide weapon and effect poses do not have their body at the crop's center.
# Keep the body over the player's physical position while letting the effect
# extend forward.  Offsets are source pixels and are scaled at draw time.
COMBAT_X_OFFSETS = {
    'tail': (88, -43, 106, 0, 0, 0, 0, 0, 0, 0, 0, 0),
}

AIR_COMBAT_FRAME_DATA = {
    'tail': ((90, 506, 327, 395), (564, 492, 542, 438), (1206, 469, 438, 450),
             (25, 11, 519, 426), (571, 51, 448, 354), (1186, 17, 374, 290)),
    'chain': ((85, 466, 293, 434), (562, 466, 563, 462), (1125, 466, 499, 464),
              (87, 8, 475, 458), (562, 1, 563, 465), (1125, 11, 533, 455)),
}

SKILL_FRAME_DATA = {
    'tail': {
        'grapple': ((55, 473, 422, 438), (575, 472, 540, 436), (1115, 479, 510, 417),
                    (27, 45, 530, 385), (557, 51, 558, 402), (1115, 25, 465, 360)),
    },
}


def character(name, hp, speed, skills):
    data = FRAME_DATA[name]
    actions = tuple(tuple(f) for f in data['actions'])
    combat = COMBAT_FRAME_DATA[name]
    # The last basic tail hit frame contains the complete forward beam.  Its
    # original crop cut the end off just before the next pose begins.
    if name == 'tail':
        combat = combat[:2] + ((847, 626, 458, 313),) + combat[3:]
    air_combat = AIR_COMBAT_FRAME_DATA.get(name, ())
    skill_frames = SKILL_FRAME_DATA.get(name, {})
    return Character(name, hp, speed, tuple(tuple(f) for f in data['walk']),
                     actions[8:12], tuple(data['idle'][0]), actions, combat,
                     max(frame[3] for frame in combat),
                     COMBAT_X_OFFSETS.get(name, (0,) * len(combat)), air_combat,
                     max((frame[3] for frame in air_combat), default=0), skills, skill_frames)


CHARACTERS = tuple(character(*values) for values in
                   (('dummy', 100, 300, (None, None, None)),
                    ('chain', 75, 360, (None, None, None)),
                    ('tail', 50, 430, ('grapple', None, None))))
