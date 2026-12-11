import json
import logging
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


WORLD_COUNT = 4
STAGES_PER_WORLD = 9
STAGE_ROOT = Path(__file__).resolve().parent / 'stages'


def stage_path(world_number, stage_number):
    if not (1 <= world_number <= WORLD_COUNT and
            1 <= stage_number <= STAGES_PER_WORLD):
        raise ValueError('Stage is outside the four-world, nine-stage sequence.')
    return STAGE_ROOT / f'world_{world_number:02d}' / f'stage_{stage_number:02d}.json'


def next_stage(world_number, stage_number):
    if stage_number < STAGES_PER_WORLD:
        return world_number, stage_number + 1
    if world_number < WORLD_COUNT:
        return world_number + 1, 1
    return None


def _stage_pair(value):
    if isinstance(value, list) and len(value) == 2:
        world, stage = value
        if (type(world) is int and 1 <= world <= WORLD_COUNT and
                type(stage) is int and 1 <= stage <= STAGES_PER_WORLD):
            return world, stage
    return None


class StageProgress:
    def __init__(self, path=None):
        self.path = path
        self.cleared = set()
        self.resume_stage = None
        self.all_open = False

    @classmethod
    def load(cls, path=None):
        if path is None:
            path = Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'Replay' / 'progress.json'
        record = cls(path)
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return record
        if isinstance(data, dict):
            rows = data.get('cleared')
            if isinstance(rows, list):
                record.cleared = {pair for row in rows if (pair := _stage_pair(row))}
            record.all_open = data.get('all_open') is True
            pair = _stage_pair(data.get('resume'))
            if pair and record.unlocked(*pair):
                record.resume_stage = pair
        return record

    def unlocked(self, world, stage):
        if self.all_open or (world, stage) == (1, 1) or (world, stage) in self.cleared:
            return True
        previous = (world, stage - 1) if stage > 1 else (world - 1, STAGES_PER_WORLD)
        return previous in self.cleared

    def enter(self, world, stage):
        self.resume_stage = (world, stage)
        self._save()

    def finish(self, world, stage):
        self.cleared.add((world, stage))
        following = next_stage(world, stage)
        self.resume_stage = following if following and stage_path(*following).is_file() else (world, stage)
        self._save()

    def unlock_all(self):
        self.all_open = True
        self._save()

    def reset(self):
        self.cleared.clear()
        self.resume_stage = None
        self.all_open = False
        self._save()

    def _save(self):
        if self.path is None:
            return
        pending = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile('w', dir=self.path.parent, delete=False, encoding='utf-8') as file:
                pending = Path(file.name)
                json.dump({'cleared': sorted(self.cleared), 'resume': self.resume_stage,
                           'all_open': self.all_open}, file)
            pending.replace(self.path)
        except OSError as error:
            logging.warning('Could not save stage progress: %s', error)
        finally:
            if pending and pending.exists():
                pending.unlink(missing_ok=True)
