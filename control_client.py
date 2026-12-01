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


# -- MIDI files: the melody (the highest note at each start), fitted to the ocarina by octaves
# The pitches the ocarina plays: each note's MIDI number with its bend, the smallest bend (ties to the lower note).
OCARINA_PITCH = {60 + i: n for i, n in enumerate(
    ('D--', 'D-', 'D', 'D+', 'F-', 'F', 'F+', 'F++', 'A-', 'A', 'A+', 'B', 'B+', 'D^-', 'D^', 'D^+', 'D^++'))}


def read_midi(data):
    """(notes, ticks_per_beat, first_tempo_bpm or None, names, tempos) from a Standard MIDI File's bytes. notes are
    (start_tick, pitch, end_tick, part), part being (track, channel); names are the tracks' own names. Drums
    (channel 10) are left out. tempos are the tempo changes, [(tick, microseconds a beat)]. ValueError for a file that
    is not MIDI."""
    import struct
    if data[:4] != b'MThd' or len(data) < 14:
        raise ValueError('that is not a MIDI file')
    _fmt, tracks, division = struct.unpack('>HHH', data[8:14])
    if division & 0x8000 or not division:
        raise ValueError('MIDI files timed in SMPTE frames are not read; save it with beats')
    pos, notes, bpm, names, tempos = 8 + struct.unpack('>I', data[4:8])[0], [], None, {}, []
    for track in range(tracks):
        if data[pos:pos + 4] != b'MTrk':
            break
        end = pos + 8 + struct.unpack('>I', data[pos + 4:pos + 8])[0]
        pos, tick, status, held = pos + 8, 0, 0, {}

        def number():
            nonlocal pos
            value = 0
            while True:
                byte = data[pos]
                pos += 1
                value = (value << 7) | (byte & 0x7F)
                if not byte & 0x80:
                    return value
        try:
            while pos < end:
                tick += number()
                if data[pos] & 0x80:
                    status = data[pos]
                    pos += 1
                if status == 0xFF:
                    kind = data[pos]
                    pos += 1
                    size = number()
                    if kind == 0x51 and size == 3:
                        tempos.append((tick, int.from_bytes(data[pos:pos + 3], 'big') or 500_000))
                        bpm = bpm or 60_000_000 / tempos[-1][1]
                    elif kind == 0x03 and track not in names:
                        names[track] = data[pos:pos + size].decode('latin-1').strip()
                    pos += size
                elif status in (0xF0, 0xF7):
                    pos += number()
                else:
                    kind, channel = status & 0xF0, status & 0x0F
                    a = data[pos]
                    b = data[pos + 1] if kind not in (0xC0, 0xD0) else 0
                    pos += 1 if kind in (0xC0, 0xD0) else 2
                    if channel == 9:
                        continue
                    if kind == 0x90 and b:
                        held.setdefault((a, channel), []).append(tick)
                    elif kind in (0x80, 0x90) and held.get((a, channel)):
                        notes.append((held[(a, channel)].pop(0), a, tick, (track, channel)))
        except IndexError:
            raise ValueError('the MIDI file is cut short')
        notes += [(t, a, tick, (track, ch)) for (a, ch), starts in held.items() for t in starts]
        pos = end
    if not notes:
        raise ValueError('the MIDI file has no notes in it (drums are left out)')
    return sorted(notes), division, bpm, names, sorted(tempos)


def midi_parts(data):
    """The parts of a MIDI file that have notes: [(part, label)], the label naming the track and its note count. A
    part named like a melody (melody, vocal, voice, lead) comes first, then the others, most notes first."""
    notes, _per_beat, _bpm, names, _tempos = read_midi(data)
    import re
    tune = lambda track: bool(re.search(r'melod|vocal|voice|lead|sing', names.get(track, ''), re.I))
    counts = {}
    for n in notes:
        counts[n[3]] = counts.get(n[3], 0) + 1
    return [((track, ch), f'{names.get(track) or f"Track {track + 1}"} (channel {ch + 1}): {n} notes')
            for (track, ch), n in sorted(counts.items(), key=lambda kv: (not tune(kv[0][0]), -kv[1]))]


def fit_pitches(pitches):
    """Moves a melody by whole octaves so the most notes land in the ocarina's range (C4 to E5); a note still
    outside is moved by octaves on its own."""
    lo, hi = min(OCARINA_PITCH), max(OCARINA_PITCH)
    shift = max(range(-60, 61, 12), key=lambda k: (sum(lo <= p + k <= hi for p in pitches), -abs(k)))
    out = []
    for p in pitches:
        p += shift
        while p < lo:
            p += 12
        while p > hi:
            p -= 12
        out.append(p)
    return out


MIDI_LONGEST = 4                  # beats a note may last; a longer gap after it becomes rests


def midi_song(data, part=None):
    """(notes, bpm) for a MIDI file (one part, or all of them): the highest note at each start (notes starting
    within 1/8 of a beat count as one chord), fitted to the ocarina, each note's length the time to the next one (to
    1/16 of a beat; a long gap is written as rests). bpm is the file's first tempo (120, MIDI's default, without)."""
    raw, per_beat, bpm, _names, _tempos = read_midi(data)
    raw = [n for n in raw if part is None or n[3] == part]
    if not raw:
        raise ValueError('that part has no notes in it')
    starts, last = {}, None
    for start, pitch, end, _part in raw:
        if last is not None and start - last < per_beat / 8:
            start = last
        last = start
        if pitch > starts.get(start, (-1, 0))[0]:
            starts[start] = (pitch, end)
    ticks = sorted(starts)
    pitches = fit_pitches([starts[t][0] for t in ticks])
    out = []
    for i, (t, p) in enumerate(zip(ticks, pitches)):
        nxt = ticks[i + 1] if i + 1 < len(ticks) else t + max(per_beat, min(starts[t][1] - t, per_beat * 4))
        beats = max(1, round((nxt - t) / per_beat * 16)) / 16
        note, rest = OCARINA_PITCH[p], max(0.0, beats - MIDI_LONGEST)
        beats -= rest
        out.append(note if beats == 1 else f'{note}/{beats:g}')
        while rest > 0:
            chunk = min(rest, 16)
            out.append(REST if chunk == 1 else f'{REST}/{chunk:g}')
            rest -= chunk
    return ' '.join(out), round(bpm) if bpm else 120


# -- the same songs as MIDI notes, for a MIDI output (stepper motors): [(seconds, status, pitch, velocity)]
NOTE_PITCH = {'D': 62, 'F': 65, 'A': 69, 'B': 71, 'D^': 74}
BEND_STEPS = {'': 0, '+': 1, '-': -1, '++': 2, '--': -2}


def midi_events(data, part=None):
    """A MIDI file's notes as written (one part, or every part but drums), timed in seconds through its tempo
    changes: note on at the start, note off at the end, on the note's own channel."""
    raw, per_beat, _bpm, _names, tempos = read_midi(data)
    raw = [n for n in raw if part is None or n[3] == part]
    if not raw:
        raise ValueError('that part has no notes in it')
    marks, sec, last_tick, us = [(0, 0.0, 500_000)], 0.0, 0, 500_000         # (tick, seconds there, tempo from there)
    for tick, tempo in tempos:
        sec += (tick - last_tick) * us / per_beat / 1e6
        marks.append((tick, sec, tempo))
        last_tick, us = tick, tempo

    def seconds(tick):
        mark = max((m for m in marks if m[0] <= tick), key=lambda m: m[0])
        return mark[1] + (tick - mark[0]) * mark[2] / per_beat / 1e6
    events = []
    for start, pitch, end, (_track, channel) in raw:
        events.append((seconds(start), 0x90 | channel, pitch, 100))
        events.append((seconds(max(end, start + 1)), 0x80 | channel, pitch, 0))
    return sorted(events, key=lambda e: (e[0], e[1] & 0xF0 == 0x90))   # (offs before ons at the same moment)


def notes_events(notes, bpm=BPM):
    """Ocarina notes (as parse_notes gives them) as MIDI notes at bpm, each held for most of its length."""
    beat, t, events = 60 / max(20, min(400, bpm)), 0.0, []
    for token in notes:
        base, bend, beats = split_note(token)
        if base != REST:
            pitch = NOTE_PITCH[base] + BEND_STEPS[bend]
            events.append((t, 0x90, pitch, 100))
            events.append((t + beats * beat * 0.9, 0x80, pitch, 0))
        t += beats * beat
    return sorted(events, key=lambda e: (e[0], e[1] == 0x90))


# -- Ocarina Hero's songs from a copy of its source on this PC (the player's own download; nothing ships with the
# toolbox): src/core/songs/catalogue-index.ts lists them, catalogue/<id>.json holds each one's notes.
def ocarina_hero_songs_dir(folder):
    """The songs folder inside a picked folder (the download itself, its src, ..., or songs): Path or None."""
    from pathlib import Path
    folder = Path(folder)
    for sub in ('', 'songs', 'core/songs', 'src/core/songs'):
        here = folder / sub if sub else folder
        if (here / 'catalogue').is_dir():
            return here
    return None


def ocarina_hero_list(folder):
    """[{'id', 'title', 'subtitle', 'bpm', 'path'}] for the songs in a copy of Ocarina Hero, by title. ValueError when the
    folder holds none."""
    import re
    songs = ocarina_hero_songs_dir(folder)
    if songs is None:
        raise ValueError('no Ocarina Hero songs there: pick the ocarina-hero folder you downloaded')
    rows = []
    try:
        text = (songs / 'catalogue-index.ts').read_text(encoding='utf-8')
        rows = json.loads(text[text.index('[', text.index('=')):text.rindex(']') + 1])
    except (OSError, ValueError):
        rows = []                     # (no index: the file names stand in for titles)
    known = {r.get('id'): r for r in rows if isinstance(r, dict)}
    out = []
    for path in sorted((songs / 'catalogue').glob('*.json')):
        r = known.get(path.stem, {})
        title = r.get('title') or re.sub(r'^catalogue-', '', path.stem).replace('-', ' ').title()
        bpm = r.get('tempoBpm')
        out.append({'id': path.stem, 'title': str(title), 'subtitle': str(r.get('subtitle') or ''),
                    'bpm': round(bpm) if isinstance(bpm, (int, float)) and bpm > 0 else BPM, 'path': str(path)})
    if not out:
        raise ValueError('no Ocarina Hero songs there: pick the ocarina-hero folder you downloaded')
    return sorted(out, key=lambda r: r['title'].lower())


def ocarina_hero_file(path):
    """One song file: (its ocarina notes as this toolbox writes them, its melody [(midi, start_beat, beats)])."""
    from pathlib import Path
    doc = json.loads(Path(path).read_text(encoding='utf-8'))
    rows = [(n['pitch'], int(n.get('bend') or 0), float(n['startBeat'])) for n in doc.get('fixedNotes') or []]
    melody = [(int(n['midi']), float(n['startBeat']), float(n.get('durationBeats') or 0.5))
              for n in doc.get('melody') or []]
    if not rows:
        raise ValueError('that song has no ocarina notes')
    return from_fixed_notes(rows), melody


def melody_events(melody, bpm=BPM):
    """A melody [(midi, start_beat, beats)] as MIDI notes at bpm (its own pitches, for the Synth Player)."""
    beat = 60 / max(20, min(400, bpm))
    events = []
    for midi, start, beats in melody:
        events.append((start * beat, 0x90, midi, 100))
        events.append(((start + max(beats, 0.05)) * beat, 0x80, midi, 0))
    return sorted(events, key=lambda e: (e[0], e[1] == 0x90))


def search_songs(songs, text):
    """The songs whose title or subtitle has every word of text (any case, any order)."""
    words = str(text or '').lower().split()
    return [s for s in songs if all(w in (s['title'] + ' ' + s.get('subtitle', '')).lower() for w in words)]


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
