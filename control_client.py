"""A small client for Longshot's control bridge.

Written from the public protocol description only (newline-delimited JSON on a local
socket or named pipe). It never sends a memory command and never sets HOS_CONTROL_MEM.

Windows: \\\\.\\pipe\\<name>
Linux: a socket path. The game creates the socket; this client only connects.
"""
import json
import os
import socket
from pathlib import Path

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
        self.stream = stream
        self._next = 1
        self._buf = b''

    def call(self, cmd, **args):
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
