"""Archive fresh local game snapshots, independently of browser traffic."""
from datetime import datetime
from pathlib import Path
import json
import time
import traceback

ROOT = Path(__file__).resolve().parents[1] / '.wot-local/telemetry'


class Recorder:
    def __init__(self, folder):
        self.folder = folder
        self.path = None
        self.last = None
        self.state = None
        self.battle = None

    def accept(self, row, now):
        stamp = row['timestamp']
        state = row['state']
        if stamp == self.last or not -0.25 <= now - stamp <= 2:
            return
        key = row.get('battle_key')
        if key and key != self.battle and state == 'battle':
            self.path = None
            self.battle = key
        if self.path is None:
            if state != 'battle':
                return
            self.folder.mkdir(parents=True, exist_ok=True)
            name = datetime.fromtimestamp(stamp).strftime('%Y-%m-%d_%H-%M-%S_%f')
            self.path = self.folder / (name + '.jsonl')
        if state == 'battle' or self.state != state:
            line = json.dumps(row, allow_nan=False, separators=(',', ':'))
            with self.path.open('a', encoding='utf8') as f:
                f.write(line + '\n')
        self.last, self.state = stamp, state
        if state in ('idle', 'offline'):
            self.path = None


def record():
    recorder = Recorder(ROOT / 'battles')
    source = ROOT / 'latest.json'
    while True:
        time.sleep(.05)
        try:
            row = json.loads(source.read_bytes())
        except (OSError, ValueError):
            continue
        try:
            recorder.accept(row, time.time())
        except Exception:
            traceback.print_exc()
            time.sleep(5)
