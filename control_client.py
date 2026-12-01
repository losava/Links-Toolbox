"""A small client for Longshot's control bridge.

Written from the public protocol description only (newline-delimited JSON on a local
socket or named pipe). It never sends a memory command and never sets HOS_CONTROL_MEM.

Windows: \\\\.\\pipe\\<name>
Linux: a socket path. The game creates the socket; this client only connects.
"""
import json
import os
import socket
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent / 'synth'))   # (Stepper Synth Player's shared code, in a source copy)
from songs import *   # noqa: F401,F403 (the notes, songs and readers, used here and by the pages as control_client.*)

PIPE_NAME = 'link-toolbox-cheats'
FORBIDDEN = ('mem_read', 'mem_read_many', 'mem_write')


def endpoint(name=PIPE_NAME):
    """The HOS_CONTROL value for this toolbox: a pipe name on Windows, a socket path on Linux."""
    if os.name == 'nt':
        prefix = '\\\\.\\pipe\\'
        return name if str(name).startswith(prefix) else prefix + str(name)
    base = os.environ.get('XDG_RUNTIME_DIR') or str(Path.home() / '.local' / 'share')
    folder = Path(base) / 'link-toolbox'
    folder.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(folder, 0o700)
    except OSError:
        pass
    return str(folder / f'{name}.sock')


def launch_env(base, path):
    """The environment Play uses, plus HOS_CONTROL. Guest memory stays off."""
    env = {k: v for k, v in dict(base).items() if k != 'HOS_CONTROL_MEM'}
    env['HOS_CONTROL'] = path
    return env


def cheats_available(app, launcher_build):
    """(enabled, explanation). Cheats are only for a build the Longshot Launcher made."""
    if app != 'Longshot':
        return False, 'Cheats are for Longshot only. Triforce and NX2navi do not have this connection.'
    if not launcher_build:
        return False, 'This Longshot folder is an older layout. Cheats need a build from the Longshot Launcher.'
    return True, ''


def quarter_hearts(quarters):
    """A quarter-heart count as hearts, with a leftover quarter when there is one."""
    if not isinstance(quarters, int) or isinstance(quarters, bool) or quarters < 0:
        return '—'
    whole, extra = divmod(quarters, 4)
    if extra:
        return f'{whole} {extra}/4'
    return str(whole)


def hearts_line(life, max_life):
    """life and max_life are quarter hearts."""
    return f'{quarter_hearts(life)} / {quarter_hearts(max_life)}'


def actions_allowed(reply):
    """Warp and Switch age stay off during a load, an event, or any state that is not play."""
    if not isinstance(reply, dict) or not reply.get('ok'):
        return False
    if reply.get('state') != 'play':
        return False
    game = reply.get('game')
    if not isinstance(game, dict):
        return False
    if game.get('event') or game.get('loading'):
        return False
    return True


def readout(reply):
    """The numbers the Cheats page shows, from one status reply."""
    game = reply.get('game') if isinstance(reply, dict) else None
    game = game if isinstance(game, dict) else {}
    pos = game.get('pos') if isinstance(game.get('pos'), list) else [None, None, None]
    def bit(n):
        return '—' if not isinstance(n, (int, float)) or isinstance(n, bool) else f'{n:.1f}'
    return {
        'state': (reply or {}).get('state') or '—',
        'hearts': hearts_line(game.get('life'), game.get('max_life')),
        'rupees': game.get('rupees') if isinstance(game.get('rupees'), int) else '—',
        'age': game.get('age') or '—',
        'map': map_name(game.get('map') or (reply or {}).get('map')) or '—',
        'xyz': f'{bit(pos[0] if len(pos) > 0 else None)}, {bit(pos[1] if len(pos) > 1 else None)}, '
               f'{bit(pos[2] if len(pos) > 2 else None)}',
    }


def destination_label(row):
    """One teleport destination as the list shows it."""
    if not isinstance(row, dict):
        return ''
    child = row.get('child') or '—'
    adult = row.get('adult') or '—'
    return f'{row.get("index", "?")}:  {child}  /  {adult}'


def map_name(name):
    """A map's name as a button shows it: 'KokiriForest_Child' -> 'Kokiri Forest'."""
    import re
    name = re.sub(r'_(Child|Adult)$', '', str(name or ''))
    name = name.replace('_', ' ')
    return re.sub(r'(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])', ' ', name).strip()


def warp_label(row):
    """One teleport destination as its button: the place, and both ages' maps when they differ."""
    if not isinstance(row, dict):
        return ''
    child, adult = map_name(row.get('child')), map_name(row.get('adult'))
    if child and adult and child != adult:
        return f'{child} / {adult}'
    return child or adult or str(row.get('index', '?'))


# -- the ocarina in the game: songs played with its own buttons, through the bridge's timed presses (as a player would)
# The notes, songs and readers are in songs.py (the synth folder: Stepper Synth Player's, shared).
TAKE_OUT = 'LEFT'                 # (the D-pad's left takes the ocarina out)
NOTE_HOLD_S = 0.1                 # seconds each button is held
TAKE_OUT_S = 1.4                  # seconds for Link to take the ocarina out before the first note
# Bends, held with a note as the remake bends it: + / - a semitone (the D-pad up / down), ++ / -- a whole tone (the
# left stick up / down).
BENDS = {'': None, '+': 'UP', '-': 'DOWN', '++': 'LUP', '--': 'LDOWN'}


def song_steps(notes, bpm=BPM, take_out=True, fps=30):
    """The bridge's sequence steps that play notes at bpm, each note lasting its beats (one without a length). The
    bridge counts the game's frames, so the seconds become frames at the game's own frame rate (fps, from status).
    The ocarina is taken out first (optional); a bend is held from just before its note to its end."""
    fps = max(10.0, min(240.0, float(fps or 30)))
    frames = lambda seconds: max(1, round(seconds * fps))
    beat = 60 / max(20, min(400, bpm))
    steps, t, start = [], 0.0, 0
    if take_out:
        steps.append({'buttons': TAKE_OUT, 'at': 0, 'frames': frames(NOTE_HOLD_S)})
        start = frames(TAKE_OUT_S)
    for token in notes:
        base, bend, beats = split_note(token)
        at = start + round(t * fps)
        t += beats * beat
        gap = max(3, start + round(t * fps) - at)
        if base == REST:
            continue
        hold = max(1, min(frames(NOTE_HOLD_S), gap - 2))
        if BENDS.get(bend):
            lead = min(2, at, gap - hold - 1)
            steps.append({'buttons': BENDS[bend], 'at': at - lead, 'frames': hold + lead})
        steps.append({'buttons': NOTE_BUTTONS[base], 'at': at, 'frames': hold})
    return steps


# The bridge queues at most 256 inputs, so a long song goes in pieces: CHUNK steps first, then each next piece once
# the song is within LEAD_S seconds of it, its times counted from the frame the first piece started on.
QUEUE_MAX = 256
CHUNK = 200
LEAD_S = 3.0


def next_chunk(rest, elapsed, room):
    """(the next piece, the steps left). rest: steps not sent yet, their 'at' counted from the song's first frame;
    elapsed: frames since then; room: inputs the bridge can still queue. The piece's times are from now."""
    n = max(0, min(len(rest), room))
    return [{**s, 'at': max(0, s['at'] - elapsed)} for s in rest[:n]], rest[n:]


def song_put_away(song, reply):
    """Watches a song as it plays, one status at a time. The game shows the ocarina out as an event, so an event that
    ends while the song's presses are still queued means the player put the ocarina away (B): True then, and the
    caller lets go of every button. song is {'out': bool, ...}; its 'out' is updated."""
    game = (reply or {}).get('game') if isinstance(reply, dict) else None
    game = game if isinstance(game, dict) else {}
    queued = ((reply or {}).get('input') or {}).get('queued') if isinstance(reply, dict) else None
    if game.get('event'):
        song['out'] = True
        return False
    playing = isinstance(queued, int) and queued > 0
    return bool(song.get('out') and playing)


def encode(req_id, cmd, **args):
    if cmd in FORBIDDEN or str(cmd).startswith('mem_'):
        raise ValueError('memory commands are not used')
    body = {'id': req_id, 'cmd': cmd}
    for key, value in args.items():
        if value is not None:
            body[key] = value
    return (json.dumps(body, separators=(',', ':')) + '\n').encode('utf-8')


def parse_line(line):
    if isinstance(line, bytes):
        line = line.decode('utf-8')
    doc = json.loads(line)
    if not isinstance(doc, dict):
        raise ValueError('bridge reply is not an object')
    return doc


class Link:
    """One connection. call() writes one request and reads until the matching reply."""

    def __init__(self, stream):
        import threading
        self.stream = stream
        self._next = 1
        self._buf = b''
        # One request at a time: the status poll and a button press run on their own threads, and without this one
        # could read (and drop) the other's reply and leave it waiting forever, blocking the pipe for every later click.
        self._lock = threading.Lock()

    def call(self, cmd, **args):
        with self._lock:
            number = self._next
            self._next += 1
            self.stream.write(encode(number, cmd, **args))
            self.stream.flush()
            while True:
                reply = self._read()
                if 'event' in reply and 'ok' not in reply:
                    continue
                if reply.get('id') == number:
                    return reply

    def close(self):
        close = getattr(self.stream, 'close', None)
        if close:
            try:
                close()
            except OSError:
                pass

    def _read(self):
        while b'\n' not in self._buf:
            chunk = self.stream.read(4096)
            if not chunk:
                raise ConnectionError('the bridge closed')
            self._buf += chunk
        line, self._buf = self._buf.split(b'\n', 1)
        return parse_line(line)


def connect(path, timeout=2):
    """Open the bridge at path. Raises OSError when nothing is listening."""
    if os.name == 'nt' or str(path).startswith('\\\\.\\pipe\\'):
        stream = open(path, 'r+b', buffering=0)
        return Link(stream)
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect(path)
    except OSError:
        sock.close()
        raise
    sock.settimeout(None)
    return Link(sock.makefile('rwb', buffering=0))
