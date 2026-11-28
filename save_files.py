"""Campaign slots and atomic JSON writes shared by saves and menu settings."""
import json
import math
from pathlib import Path
from tempfile import NamedTemporaryFile

from campaign_rooms import ROOMS


SAVE = Path(__file__).with_name('vessel_world_save.json')
SLOT_COUNT = 5


def slot_path(number, directory):
    if not 1 <= number <= SLOT_COUNT:
        raise ValueError('Unknown slot')
    return directory / (SAVE.name if number == 1 else f'vessel_world_save_{number}.json')


def write_json(path, data):
    stream = NamedTemporaryFile('w', dir=path.parent, prefix=path.stem+'-', suffix='.tmp',
                                encoding='utf-8', delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            json.dump(data, stream, ensure_ascii=False, allow_nan=False)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def valid_rooms(states):
    return isinstance(states, dict) and all(
        room in ROOMS and isinstance(state, dict)
        and state.get('status') in ('uncleared', 'partial', 'complete')
        and isinstance(state.get('hp', []), list)
        and all(finite(hp) and hp >= 0 for hp in state.get('hp', []))
        for room, state in states.items())


def read_save(path):
    data = json.loads(path.read_text(encoding='utf-8'))
    if (not isinstance(data, dict) or not valid_rooms(data.get('rooms'))
            or data.get('last', 'start') not in tuple(ROOMS)):
        raise ValueError('Invalid checkpoint')
    resume = data.get('resume')
    if resume is not None:
        if (not isinstance(resume, dict) or resume.get('room') not in tuple(ROOMS)
                or not valid_rooms(resume.get('session')) or resume['room'] not in resume['session']
                or resume.get('previous', '') not in (None, *ROOMS)
                or not isinstance(resume.get('character'), str)
                or not isinstance(resume.get('cooldowns'), list) or len(resume['cooldowns']) != 3
                or not all(finite(n) and n >= 0 for n in resume['cooldowns'])
                or not all(finite(resume.get(k)) for k in
                           ('x', 'y', 'hp', 'shield', 'stamina', 'stamina_time', 'facing',
                            'dash_cooldown', 'quiet_time', 'recovery_time'))
                or resume['hp'] <= 0):
            raise ValueError('Invalid manual save')
    return data
