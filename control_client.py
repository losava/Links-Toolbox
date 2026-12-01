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


# -- the ocarina: songs played with the ocarina's own buttons, through the bridge's timed presses (as a player would)
# The five notes, low to high, and the button that plays each (the remake's L R A Y X, as Ocarina Player gives them).
NOTES = ('D', 'F', 'A', 'B', 'D^')
NOTE_BUTTONS = {'D': 'L', 'F': 'R', 'A': 'A', 'B': 'Y', 'D^': 'X'}
TAKE_OUT = 'LEFT'                 # (the D-pad's left takes the ocarina out)
SONGS = (                         # (the game's own songs, by their notes)
    ("Zelda's Lullaby", 'B D^ A B D^ A'),
    ("Epona's Song", 'D^ B A D^ B A'),
    ("Saria's Song", 'F A B F A B'),
    ("Sun's Song", 'A F D^ A F D^'),
    ('Song of Time', 'A D F A D F'),
    ('Song of Storms', 'D F D^ D F D^'),
    ('Minuet of Forest', 'D D^ B A B A'),
    ('Bolero of Fire', 'F D F D A F A F'),
    ('Serenade of Water', 'D F A A B'),
    ('Nocturne of Shadow', 'B A A D B A F'),
    ('Requiem of Spirit', 'D F D A F D'),
    ('Prelude of Light', 'D^ A D^ A B D^'),
)
BPM = 150                         # the speed when none is given: beats a minute, one note a beat
NOTE_HOLD_S = 0.1                 # seconds each button is held
TAKE_OUT_S = 1.4                  # seconds for Link to take the ocarina out before the first note


# Bends, held with a note as the remake bends it: + / - a semitone (the D-pad up / down), ++ / -- a whole tone (the
# left stick up / down); # is the same as +. A . is a rest (one note's time).
BENDS = {'': None, '+': 'UP', '-': 'DOWN', '++': 'LUP', '--': 'LDOWN'}
REST = '.'


# Ocarina Hero (ocarinahero.app) writes a song as the remake's buttons: "A, Y, X + Stick up, R + D-pad down".
BUTTON_NOTES = {v: k for k, v in NOTE_BUTTONS.items()}
BUTTON_BENDS = {'D-PAD UP': '+', 'D-PAD DOWN': '-', 'STICK UP': '++', 'STICK DOWN': '--'}
OCARINA_HERO_SONG = r'https://(www\.)?ocarinahero\.app/song/[A-Za-z0-9_-]+/?(#.*)?'


def is_button_tab(text):
    """True for Ocarina Hero's button writing (it names L R Y X, the D-pad or the stick; the notes never do)."""
    import re
    t = str(text or '').upper()
    return 'STICK' in t or 'D-PAD' in t or bool(re.search(r'(^|[\s,])(L|R|Y|X)($|[\s,+])', t))


def from_button_tab(text):
    """'A, Y + D-pad down, X + Stick up' -> 'A B- D^++'. ValueError naming a bad one."""
    out = []
    for raw in str(text or '').split(','):
        parts = [p.strip().upper() for p in raw.split('+') if p.strip()]
        if not parts:
            continue
        if parts[0] not in BUTTON_NOTES or any(p not in BUTTON_BENDS for p in parts[1:]) or len(parts) > 2:
            raise ValueError(f'"{raw.strip()}" is not an ocarina button (L R A Y X, with + D-pad up/down or + Stick up/down)')
        out.append(BUTTON_NOTES[parts[0]] + (BUTTON_BENDS[parts[1]] if len(parts) > 1 else ''))
    return ' '.join(out)


def ocarina_hero_song(page):
    """(name, notes, bpm) from an Ocarina Hero song page (the button tab it publishes for search engines, and the
    "190 BPM" it shows; bpm is None without one); ValueError when the page has none."""
    import re
    page = page.decode('utf-8', 'replace') if isinstance(page, bytes) else str(page)
    for block in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S):
        try:
            doc = json.loads(block)
        except ValueError:
            continue
        for item in doc.get('@graph', [doc]) if isinstance(doc, dict) else []:
            work = item.get('mainEntity') if isinstance(item, dict) else None
            if isinstance(work, dict) and isinstance(work.get('text'), str):
                about = item.get('about') if isinstance(item.get('about'), dict) else {}
                name = about.get('name') or str(work.get('name', '')).replace(' ocarina button tab', '')
                bpm = re.search(r'(\d{2,3}) BPM', page)
                return (str(name).strip()[:40] or 'Ocarina Hero song', from_button_tab(work['text']),
                        int(bpm.group(1)) if bpm else None)
    raise ValueError('that page has no song notes in it')


def parse_notes(text):
    """'D F A B D^' -> the notes. A note may carry a bend (A+, F-, D++, B--, A#) and a length in beats after a /
    (A/0.5, F++/1.5; one beat without one), and '.' is a rest (./0.5 for half a beat). The high D is D^ (also D' or
    D5). Commas or spaces between. ValueError naming a bad one."""
    import re
    if is_button_tab(text):
        text = from_button_tab(text)
    out = []
    for raw in str(text or '').replace(',', ' ').split():
        t = raw.strip().upper().replace("'", '^').replace('#', '+')
        m = re.fullmatch(r'(?:(\.)|(D\^|D5|D4|D|F|A|B)(\+\+|--|\+|-)?)(?:/(\d*\.?\d+))?', t)
        beats = float(m.group(4)) if m and m.group(4) else 1.0
        if not m or not 0 < beats <= 16:
            raise ValueError(f'"{raw}" is not a note: use D F A B D^ (D^ is the high D), a bend after one '
                             '(A+ A- A++ A--), a length in beats (A/0.5), or . for a rest')
        note = REST if m.group(1) else {'D5': 'D^', 'D4': 'D'}.get(m.group(2), m.group(2)) + (m.group(3) or '')
        out.append(note if beats == 1 else f'{note}/{beats:g}')
    if not any(split_note(n)[0] != REST for n in out):
        raise ValueError('no notes: type them like D F A B D^')
    return out


def split_note(token):
    """'A++/0.5' -> ('A', '++', 0.5); 'D^-' -> ('D^', '-', 1.0); './2' -> ('.', '', 2.0)."""
    token, _, beats = token.partition('/')
    base = token.rstrip('+-') or token
    return base, token[len(base):], float(beats) if beats else 1.0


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


# Ocarina Hero keeps each song's notes, with their beats, in a file of its own that its page script names.
OH_PITCHES = {'D4': 'D', 'F4': 'F', 'A4': 'A', 'B4': 'B', 'D5': 'D^'}
OH_BENDS = {0: '', 1: '+', 2: '++', -1: '-', -2: '--'}


def from_fixed_notes(rows):
    """Ocarina Hero's notes ([(pitch, bend, start_beat), ...]) as this toolbox writes them, each note's length the
    time to the next one (to 1/16 of a beat). ValueError for a pitch or bend the ocarina cannot play."""
    out = []
    for i, (pitch, bend, start) in enumerate(rows):
        if pitch not in OH_PITCHES or bend not in OH_BENDS:
            raise ValueError(f'a note the ocarina cannot play ({pitch}, bend {bend})')
        nxt = rows[i + 1][2] if i + 1 < len(rows) else start + 1
        beats = max(1, round((nxt - start) * 16)) / 16
        note = OH_PITCHES[pitch] + OH_BENDS[bend]
        out.append(note if beats == 1 else f'{note}/{beats:g}')
    return ' '.join(out)


def ocarina_hero_fetch(url, fetch):
    """(name, notes, bpm) for an Ocarina Hero song link, fetch(url) -> bytes doing the reading. The notes come with
    their beats from the song's own file; when that cannot be found, the page's button list (one note a beat)."""
    import re
    from urllib.parse import urljoin
    text = lambda raw: raw.decode('utf-8', 'replace') if isinstance(raw, bytes) else str(raw)
    page = text(fetch(url))
    name, notes, bpm = ocarina_hero_song(page)
    slug = re.search(r'/song/([A-Za-z0-9_-]+)', url).group(1)
    try:
        for src in re.findall(r'<script[^>]+src="([^"]+\.js)"', page):
            script = text(fetch(urljoin(url, src)))
            file = re.search(re.escape(slug) + r'\.json"\s*:\s*\(\)\s*=>.*?import\(`([^`]+)`\)', script)
            if not file:
                continue
            song = text(fetch(urljoin(urljoin(url, src), file.group(1))))
            fixed = song[song.index('fixedNotes'):]
            num = r'(-?\d*\.?\d+(?:e-?\d+)?)'
            rows = [(p, int(b), float(s)) for p, b, s in re.findall(
                r'\{pitch:`(\w+)`,bend:(-?\d+),startBeat:' + num, fixed)]
            tempo = re.search(r'id:`' + re.escape(slug) + r'`[^}]*?tempoBpm:' + num, script)
            if rows:
                return name, from_fixed_notes(rows), round(float(tempo.group(1))) if tempo else bpm
    except (OSError, ValueError, AttributeError):
        pass                              # (the page's button list still plays, one note a beat)
    return name, notes, bpm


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
