from dataclasses import dataclass
import settings as s


@dataclass(frozen=True)
class Character:
    name: str
    max_hp: int
    speed: float
    frames: tuple
    dash_frames: tuple


# The added sheets contain six right-facing poses above six left-facing poses.
# Use the right-facing row and flip it for consistent direction changes.
# New sheets have taller hair silhouettes; include the top padding without clipping.
NEW_FRAMES = tuple((x, 795, 440, 725) for x in (40, 490, 940, 1375, 1820, 2260))
CHARACTERS = (
    Character('dummy', 100, 300, s.WALK_FRAMES, s.DASH_FRAMES),
    Character('chain', 75, 360, NEW_FRAMES, NEW_FRAMES),
    Character('tail', 50, 430, NEW_FRAMES, NEW_FRAMES),
)
