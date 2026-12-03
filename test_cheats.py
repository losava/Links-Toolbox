"""The Longshot control-bridge client, against a fake socket. No game, no memory commands.

    python test_cheats.py
"""
import json
import os
import socket
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import control_client as cc


STATUS = {
    'ok': True, 'frame': 100, 'protocol': 1, 'state': 'play',
    'map': 'KokiriForest_Child',
    'game': {'event': False, 'loading': False, 'age': 'child', 'life': 12, 'max_life': 20,
             'rupees': 30, 'pos': [1.5, 2, -3.25], 'map': 'KokiriForest_Child'},
}


UNIX = hasattr(socket, 'AF_UNIX')


def dial(server):
    """cc.connect where there are Unix sockets; on Windows the same Link over the fake bridge's TCP port."""
    if UNIX:
        return cc.connect(server.path)
    sock = socket.create_connection(server.path, timeout=2)
    sock.settimeout(None)
    return cc.Link(sock.makefile('rwb', buffering=0))


class FakeBridge(threading.Thread):
    """Speaks the bridge's newline JSON on a Unix socket (Windows, which has none: a local TCP port, as the
    named pipe needs the Win32 API), then can drop the client."""

    def __init__(self, path):
        super().__init__(daemon=True)
        self.path = path
        if UNIX:
            self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            if os.path.exists(path):
                os.remove(path)
            self.sock.bind(path)
        else:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.bind(('127.0.0.1', 0))
            self.path = self.sock.getsockname()
        self.sock.listen(1)
        self.alive = True
        self.drop_after = 0
        self.seen = []

    def run(self):
        while self.alive:
            self.sock.settimeout(0.2)
            try:
                conn, _addr = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            self._speak(conn)
            try:
                conn.close()
            except OSError:
                pass

    def _speak(self, conn):
        buf = b''
        done = 0
        while self.alive:
            if b'\n' not in buf:
                conn.settimeout(0.2)
                try:
                    chunk = conn.recv(4096)
                except socket.timeout:
                    continue
                if not chunk:
                    return
                buf += chunk
                continue
            raw, buf = buf.split(b'\n', 1)
            req = json.loads(raw.decode())
            self.seen.append(req.get('cmd'))
            reply = self._answer(req)
            conn.sendall((json.dumps(reply) + '\n').encode())
            done += 1
            if self.drop_after and done >= self.drop_after:
                return

    def _answer(self, req):
        cmd = req.get('cmd')
        base = {'id': req.get('id'), 'frame': 100}
        if cmd in cc.FORBIDDEN or str(cmd).startswith('mem_'):
            return {**base, 'ok': False, 'error': 'forbidden'}
        if cmd == 'status':
            return {**base, **STATUS}
        if cmd == 'teleport' and req.get('to') is None:
            return {**base, 'ok': True, 'destinations': [
                {'index': 0, 'child': 'KokiriForest_Child', 'adult': None},
                {'index': 1, 'child': 'HyruleField_Child', 'adult': 'HyruleField_Adult'}]}
        if cmd == 'teleport':
            return {**base, 'ok': True, 'sent': True, 'map': 'HyruleField_Child', 'accepted': True}
        if cmd == 'age':
            return {**base, 'ok': True, 'age': req.get('to') or 'adult', 'sent': True, 'accepted': True}
        return {**base, 'ok': False, 'error': 'unknown_cmd'}

    def close(self):
        self.alive = False
        try:
            self.sock.close()
        except OSError:
            pass


def test_parse_and_states():
    reply = cc.parse_line(json.dumps(STATUS))
    assert reply['state'] == 'play'
    assert cc.hearts_line(12, 20) == '3 / 5'
    assert cc.hearts_line(13, 20) == '3 1/4 / 5'
    shown = cc.readout(reply)
    assert shown['rupees'] == 30 and shown['age'] == 'child'
    assert shown['xyz'].startswith('1.5') and shown['map'] == 'Kokiri Forest'
    assert cc.actions_allowed(reply) is True
    loading = json.loads(json.dumps(STATUS))
    loading['game']['loading'] = True
    assert cc.actions_allowed(loading) is False
    event = json.loads(json.dumps(STATUS))
    event['game']['event'] = True
    assert cc.actions_allowed(event) is False
    menu = json.loads(json.dumps(STATUS))
    menu['state'] = 'menu'
    assert cc.actions_allowed(menu) is False
    assert cc.actions_allowed({'ok': False}) is False
    assert cc.destination_label({'index': 1, 'child': 'A', 'adult': 'B'}) == '1:  A  /  B'
    assert cc.warp_label({'index': 0, 'child': 'KokiriForest_Child', 'adult': 'KokiriForest_Adult'}) == 'Kokiri Forest'
    assert cc.warp_label({'index': 2, 'child': 'DekuTree_Child', 'adult': 'ForestTemple'}) == 'Deku Tree / Forest Temple'
    assert cc.warp_label({'index': 3}) == '3' and cc.warp_label(None) == ''
    # the ocarina: notes to the bridge's timed presses
    assert cc.parse_notes("b d' a, B d5 A") == ['B', 'D^', 'A', 'B', 'D^', 'A']
    for bad in ('D Q', '', 'C'):
        try:
            cc.parse_notes(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)
    steps = cc.song_steps(['B', 'D^', 'A'], 120, fps=60)          # 120 BPM at 60 frames a second: 30 frames a beat
    assert steps[0] == {'buttons': 'LEFT', 'at': 0, 'frames': 6}
    assert [x['buttons'] for x in steps[1:]] == ['Y', 'X', 'A']
    assert [x['at'] for x in steps[1:]] == [84, 114, 144]
    fast = cc.song_steps(['D', 'F'], 190, take_out=False, fps=35)    # the game's own rate counts, not 60
    assert [x['at'] for x in fast] == [0, 11] and fast[0]['frames'] == 4
    assert cc.song_steps(['D', 'F'], 9999, take_out=False, fps=35)[1]['at'] >= 3
    assert all(len(cc.parse_notes(notes)) >= 5 for _name, notes in cc.SONGS) and len(cc.SONGS) == 12
    assert set(cc.NOTE_BUTTONS.values()) == {'L', 'R', 'A', 'Y', 'X'}
    # bends (held with the note, from just before it) and rests
    assert cc.parse_notes('a+ F- D++ b-- A# . d^ d5') == ['A+', 'F-', 'D++', 'B--', 'A+', '.', 'D^', 'D^']
    bent = cc.song_steps(cc.parse_notes('A+ . D^--'), 120, take_out=False, fps=60)
    assert [(x['buttons'], x['at']) for x in bent] == [('UP', 0), ('A', 0), ('LDOWN', 58), ('X', 60)], bent
    for bad in ('A+++', '.', 'Ab'):
        try:
            cc.parse_notes(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)
    ok, why = cc.cheats_available('Triforce', True)
    assert ok is False and 'Triforce' in why
    ok, why = cc.cheats_available('NX2navi', False)
    assert ok is False
    ok, why = cc.cheats_available('Longshot', False)
    assert ok is False and 'older layout' in why
    assert cc.cheats_available('Longshot', True) == (True, '')
    env = cc.launch_env({'PATH': 'x', 'HOS_CONTROL_MEM': 'rw'}, r'\\.\pipe\link-toolbox-cheats')
    assert env['HOS_CONTROL'].endswith('link-toolbox-cheats')
    assert 'HOS_CONTROL_MEM' not in env
    try:
        cc.encode(1, 'mem_read', addr=1, size=4)
        raise AssertionError('memory command was encoded')
    except ValueError:
        pass
    print('ok parse and states')


def test_fake_pipe_and_reconnect():
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, 'bridge.sock')
    server = FakeBridge(path)
    server.start()
    try:
        link = dial(server)
        got = link.call('status')
        assert got['ok'] and got['game']['life'] == 12
        listed = link.call('teleport')
        assert len(listed['destinations']) == 2
        # an event line must not be mistaken for the reply
        warped = link.call('teleport', to=1)
        assert warped['sent'] is True
        aged = link.call('age', to='adult')
        assert aged['age'] == 'adult'
        assert 'mem_read' not in server.seen
        # the status poll and button presses share the link from their own threads: each gets its own reply
        import threading
        got, threads = [], []
        for i in range(12):
            cmd = ('status', {}) if i % 2 else ('age', {'to': 'adult'})
            threads.append(threading.Thread(target=lambda c=cmd: got.append((c[0], link.call(c[0], **c[1])))))
        for t in threads:
            t.start()
        for t in threads:
            t.join(10)
        assert not any(t.is_alive() for t in threads), 'a call was left waiting'
        assert len(got) == 12 and all((c == 'status') == ('state' in r) for c, r in got), got
        # and never two at once on the pipe itself (a Windows pipe blocks a write behind a waiting read)
        import json, time

        class OneAtATime:
            def __init__(self):
                self.busy, self.overlap, self.replies = 0, False, []

            def _use(self, fn):
                self.busy += 1
                self.overlap |= self.busy > 1
                time.sleep(0.005)
                try:
                    return fn()
                finally:
                    self.busy -= 1

            def write(self, data):
                req = json.loads(data)
                self._use(lambda: self.replies.append(json.dumps({'id': req['id'], 'ok': True}).encode() + b'\n'))

            def flush(self):
                pass

            def read(self, _n):
                return self._use(lambda: self.replies.pop(0) if self.replies else b'')
        pipe = OneAtATime()
        shared = cc.Link(pipe)
        threads = [threading.Thread(target=lambda: shared.call('status')) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(10)
        assert not pipe.overlap and not any(t.is_alive() for t in threads)
        server.drop_after = 1
        try:
            link.call('status')
        except ConnectionError:
            pass
        else:
            # the drop closes after the reply, so the next call fails
            try:
                link.call('status')
            except ConnectionError:
                pass
            else:
                raise AssertionError('a dropped bridge still answered')
        link.close()
        server.drop_after = 0
        again = dial(server)
        assert again.call('status')['state'] == 'play'
        again.close()
    finally:
        server.close()
    print('ok fake pipe')


def test_ocarina_hero():
    assert cc.from_button_tab('L, R, A, Y, X') == 'D F A B D^'
    assert cc.from_button_tab('Y + D-pad down, X + Stick up, a + d-pad up, R + stick down') == 'B- D^++ A+ F--'
    assert cc.parse_notes('A, Y + D-pad down, X + Stick up') == ['A', 'B-', 'D^++']
    assert cc.parse_notes('A D F') == ['A', 'D', 'F']          # (the toolbox's own writing is not taken as buttons)
    for bad in ('A + Stick left', 'Q', 'A + D-pad up + Stick up'):
        try:
            cc.from_button_tab(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    page = ('<html><script type="application/ld+json">{"@graph":[{"@type":"WebPage","about":{"name":"Test Tune"},'
            '"mainEntity":{"@type":"CreativeWork","name":"Test Tune ocarina button tab","text":"A, Y + D-pad up, L"}}]}'
            '</script></html>')
    assert cc.ocarina_hero_song(page.encode()) == ('Test Tune', 'A B+ D', None)
    assert cc.ocarina_hero_song(page.replace('</html>', '<dd>190 BPM, about 20 seconds</dd></html>'))[2] == 190
    try:
        cc.ocarina_hero_song('<html>nothing</html>')
        raise AssertionError('no song')
    except ValueError:
        pass
    import re
    assert re.fullmatch(cc.OCARINA_HERO_SONG, 'https://ocarinahero.app/song/catalogue-aizo/')
    assert not re.fullmatch(cc.OCARINA_HERO_SONG, 'https://evil.example/song/x/')
    assert not re.fullmatch(cc.OCARINA_HERO_SONG, 'https://ocarinahero.app.evil.example/song/x/')
    # B: the ocarina out shows as an event; the event ending while presses are queued means it was put away
    song = {'out': False}
    st = lambda event, queued: {'ok': True, 'state': 'play', 'input': {'queued': queued}, 'game': {'event': event}}
    assert not cc.song_put_away(song, st(False, 40))          # (not out yet: Link is still taking it out)
    assert not cc.song_put_away(song, st(True, 30)) and song['out']
    assert cc.song_put_away(song, st(False, 20))              # put away mid-song
    assert not cc.song_put_away({'out': True}, st(False, 0))  # the song had finished
    assert not cc.song_put_away({'out': True}, None)
    # long songs go in pieces (the bridge queues 256 inputs): times counted from the song's first frame
    steps = [{'buttons': 'A', 'at': i * 10, 'frames': 4} for i in range(450)]
    first, rest = cc.next_chunk(steps, 0, cc.CHUNK)
    assert len(first) == cc.CHUNK and first[0]['at'] == 0 and len(rest) == 250
    piece, rest = cc.next_chunk(rest, 1900, 100)
    assert [x['at'] for x in piece[:2]] == [100, 110] and len(piece) == 100 and len(rest) == 150
    assert cc.next_chunk(rest, 99999, 10)[0][0]['at'] == 0             # (late: at once, never negative)
    # lengths in beats: A/0.5 is half a beat; the timing keeps to the beat (no drift) at the game's frame rate
    assert cc.parse_notes('A/0.5 f++/1.5 ./2 D/1') == ['A/0.5', 'F++/1.5', './2', 'D']
    assert cc.split_note('D^-/0.25') == ('D^', '-', 0.25) and cc.split_note('.') == ('.', '', 1.0)
    timed = cc.song_steps(cc.parse_notes('A/0.5 F/0.5 ./1 D'), 120, take_out=False, fps=60)
    assert [(x['buttons'], x['at']) for x in timed] == [('A', 0), ('R', 15), ('L', 60)], timed
    for bad in ('A/0', 'A/x', 'A/99'):
        try:
            cc.parse_notes(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    assert cc.from_fixed_notes([('F4', 2, 0), ('D4', 2, 0.5039), ('A4', 0, 0.9902), ('D5', -1, 2.0)]) ==         'F++/0.5 D++/0.5 A D^-'
    # the song's own file, found through the page's script (fake site)
    site = {
        'https://ocarinahero.app/song/tune/': page.replace('</html>', '<dd>99 BPM</dd><script type="module" '
                                                          'src="/assets/App.js"></script></html>'),
        'https://ocarinahero.app/assets/App.js': '{id:`tune`,title:`T`,tempoBpm:139.97,beatsPerBar:4}'
                                                 '"../songs/tune.json":()=>K(()=>import(`./tune.X1.js`).then(e=>e))',
        'https://ocarinahero.app/assets/tune.X1.js': 'var e={melody:[],fixedNotes:[{pitch:`B4`,bend:1,startBeat:0,'
                                                     'durationBeats:.4},{pitch:`L`,bend:0,startBeat:.5,durationBeats:.4}]}',
    }
    get = lambda u: site[u].encode()
    try:
        cc.ocarina_hero_fetch('https://ocarinahero.app/song/tune/', get)
    except ValueError:
        raise AssertionError('a bad note in the song file should fall back, not fail')
    assert cc.ocarina_hero_fetch('https://ocarinahero.app/song/tune/', get) == ('Test Tune', 'A B+ D', 99)
    site['https://ocarinahero.app/assets/tune.X1.js'] = site['https://ocarinahero.app/assets/tune.X1.js'].replace('`L`', '`A4`')
    assert cc.ocarina_hero_fetch('https://ocarinahero.app/song/tune/', get) == ('Test Tune', 'B+/0.5 A', 140)
    # MIDI: tempo, the highest note of a chord, running status, drums left out, octaves fitted
    import struct
    def var(n):
        out = [n & 0x7F]
        while n > 127:
            n >>= 7
            out.insert(0, (n & 0x7F) | 0x80)
        return bytes(out)
    ev = (var(0) + bytes([0xFF, 0x51, 3]) + (60_000_000 // 140).to_bytes(3, 'big')
          + var(0) + bytes([0x90, 60, 90]) + var(0) + bytes([67, 90])          # a chord (running status): G4 wins
          + var(0) + bytes([0x99, 36, 100])                                   # a drum, left out
          + var(240) + bytes([0x80, 60, 0]) + var(0) + bytes([0x80, 67, 0])
          + var(0) + bytes([0x90, 81, 80]) + var(480) + bytes([0x90, 81, 0])  # A5 (note on, velocity 0 = off)
          + var(0) + bytes([0xFF, 0x2F, 0]))
    mid = b'MThd' + struct.pack('>IHHH', 6, 0, 1, 480) + b'MTrk' + struct.pack('>I', len(ev)) + ev
    assert cc.midi_song(mid) == ('F++/0.5 A', 140), cc.midi_song(mid)
    assert [p for p, _l in cc.midi_parts(mid)] == [(0, 0)]                 # (the drum is not a part)
    # two tracks: a long gap becomes rests; the part named MELODY is listed first; a part alone is read
    def track(events):
        return b'MTrk' + struct.pack('>I', len(events)) + events
    named = lambda name: var(0) + bytes([0xFF, 0x03, len(name)]) + name
    gap = named(b'Bass') + var(0) + bytes([0x91, 50, 90]) + var(480) + bytes([0x81, 50, 0]) \
        + var(480 * 9) + bytes([0x91, 53, 90]) + var(480) + bytes([0x81, 53, 0])
    tune = named(b'MELODY') + var(0) + bytes([0x92, 69, 90]) + var(960) + bytes([0x82, 69, 0])
    two = b'MThd' + struct.pack('>IHHH', 6, 1, 2, 480) + track(gap) + track(tune)
    assert [l for _p, l in cc.midi_parts(two)] == ['MELODY (channel 3): 1 notes', 'Bass (channel 2): 2 notes']
    assert cc.midi_song(two, (0, 1)) == ('D/4 ./6 F', 120), cc.midi_song(two, (0, 1))
    assert cc.midi_song(two, (1, 2)) == ('A/2', 120)
    assert cc.parse_notes(cc.midi_song(two)[0])
    # MIDI out: notes as written, through a tempo change (120 BPM, then 60 from beat 1)
    slow = var(0) + bytes([0xFF, 0x51, 3]) + (500_000).to_bytes(3, 'big') + var(0) + bytes([0x90, 40, 90]) \
        + var(480) + bytes([0x80, 40, 0]) + var(0) + bytes([0xFF, 0x51, 3]) + (1_000_000).to_bytes(3, 'big') \
        + var(0) + bytes([0x90, 43, 90]) + var(480) + bytes([0x80, 43, 0])
    one = b'MThd' + struct.pack('>IHHH', 6, 0, 1, 480) + track(slow)
    assert cc.midi_events(one) == [(0.0, 0x90, 40, 100), (0.5, 0x80, 40, 0), (0.5, 0x90, 43, 100),
                                   (1.5, 0x80, 43, 0)], cc.midi_events(one)
    assert [e[1] for e in cc.midi_events(two, (1, 2))] == [0x92, 0x82]          # (the part's own channel)
    assert cc.notes_events(cc.parse_notes('A B+/0.5'), 60) == [(0.0, 0x90, 69, 100), (0.9, 0x80, 69, 0),
                                                              (1.0, 0x90, 72, 100), (1.45, 0x80, 72, 0)]
    # the player: in time order, stops when asked, always lets go of every note
    import threading
    import midi_out

    class FakePort:
        def __init__(self):
            self.sent, self.silenced = [], 0

        def send(self, status, a, b=0):
            self.sent.append((now[0], status, a))

        def silence(self):
            self.silenced += 1
    now = [0.0]
    tick = lambda wait: now.__setitem__(0, now[0] + wait)
    port, stop = FakePort(), threading.Event()
    midi_out.play(port, [(0, 0x90, 60, 100), (1.0, 0x80, 60, 0)], stop, clock=lambda: now[0], sleep=tick)
    assert [(round(t, 2), st) for t, st, _a in port.sent] == [(0, 0x90), (1.0, 0x80)] and port.silenced == 1
    port, now[0] = FakePort(), 0.0
    stopper = lambda wait: (tick(wait), now[0] >= 0.5 and stop.set())
    midi_out.play(port, [(0, 0x90, 60, 100), (2.0, 0x80, 60, 0)], stop, clock=lambda: now[0], sleep=stopper)
    assert len(port.sent) == 2 and port.sent[-1][1] == 0x80 and port.silenced == 1      # (stopped: its note let go)
    assert isinstance(midi_out.devices(), list)
    # a stepper board: motors on channels 1-4, one note each, notes moved into C2-B5, offs only to the motor playing
    ev = [(0, 0x95, 60, 100), (0, 0x95, 64, 100), (0, 0x9B, 96, 100),      # a chord on channel 6, a high note on 12
          (0.5, 0x95, 67, 100), (0.5, 0x95, 30, 100),                      # five notes at once: the oldest is taken over
          (1, 0x85, 60, 0), (1, 0x85, 64, 0), (1, 0x8B, 96, 0), (1, 0x85, 67, 0), (1, 0x85, 30, 0)]
    out = midi_out.for_steppers(ev, clean=None)
    ons = [(st & 0x0F, p) for _t, st, p, _v in out if st & 0xF0 == 0x90]
    offs = [(st & 0x0F, p) for _t, st, p, _v in out if st & 0xF0 == 0x80]
    assert ons == [(0, 60), (1, 64), (2, 72), (3, 67), (0, 42)], ons      # (96 -> 72, 30 -> 42)
    assert sorted(offs) == sorted([(1, 64), (2, 72), (3, 67), (0, 42)]), offs   # (60 was taken over: no off)
    assert all(36 <= p <= 83 and st & 0x0F < 4 for _t, st, p, _v in out)
    # a note-off arriving after the next note started on that motor does not stop it
    late = midi_out.for_steppers([(0, 0x90, 60, 100), (0.5, 0x90, 62, 100), (0.6, 0x80, 60, 0), (1, 0x80, 62, 0)],
                                 motors=1, clean=None)
    assert [(t, st) for t, st, _p, _v in late] == [(0, 0x90), (0.5, 0x90), (1, 0x80)], late
    # the motors' clean notes: the song moves as a whole onto them (Song of Storms' D F D^ off a rough D4, here made
    # rough on purpose: the owner's box measures D4 clean, so there it plays as written)
    storms = cc.notes_events(cc.parse_notes('D F D^ D F D^'), 150)
    rough_d4 = frozenset(range(36, 84)) - {61, 62, 63, 64}
    played = [p for _t, st, p, _v in midi_out.for_steppers(storms, clean=rough_d4) if st & 0xF0 == 0x90]
    assert all(p in rough_d4 for p in played) and played[:3] == [65, 68, 77], played         # (up 3: off D4)
    real = [p for _t, st, p, _v in midi_out.for_steppers(storms) if st & 0xF0 == 0x90]
    assert all(p in midi_out.STEPPER_CLEAN for p in real), real
    assert played[1] - played[0] == 3 and played[2] - played[0] == 12                      # (the tune is kept)
    assert midi_out.song_shift([70, 72, 75]) == 0                                           # (already clean: stays)
    assert midi_out.song_shift([]) == 0
    # every ocarina song lands wholly on clean notes
    for _name, notes in cc.SONGS:
        got = [p for _t, st, p, _v in midi_out.for_steppers(cc.notes_events(cc.parse_notes(notes))) if st & 0xF0 == 0x90]
        assert all(p in midi_out.STEPPER_CLEAN for p in got), (_name, got)
    # a rough note left after the move goes to its nearest clean octave; one with no clean octave stays in range
    rough = rough_d4 - {36, 50}                                                # (D4, D3 and C2 rough, on purpose)
    assert midi_out.fit_pitch(62, 36, 83, rough) == 74                         # (D4 -> D5)
    assert midi_out.fit_pitch(24, 36, 83, rough) == 48                         # (C1 -> C2 is rough -> C3)
    assert midi_out.fit_pitch(62, 36, 83, frozenset()) == 62
    assert cc.fit_pitches([86, 88, 74]) == [74, 76, 62] and cc.fit_pitches([40]) == [64]
    assert set(cc.OCARINA_PITCH) == set(range(60, 77))
    assert all(cc.parse_notes(n) for n in cc.OCARINA_PITCH.values())
    for bad in (b'nope', mid[:30], b'MThd' + struct.pack('>IHHH', 6, 0, 1, 0xE728)):
        try:
            cc.midi_song(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    # a copy of Ocarina Hero on this PC (a made-up two-song folder): the list, search, one song's notes and melody
    import json, shutil
    root = Path(tempfile.mkdtemp())
    songs = root / 'src' / 'core' / 'songs'
    (songs / 'catalogue').mkdir(parents=True)
    (songs / 'catalogue-index.ts').write_text('export const CATALOGUE_INDEX = ' + json.dumps([
        {'id': 'catalogue-tune-b', 'title': 'Zelda: Tune B', 'subtitle': 'Opening', 'tempoBpm': 139.98},
        {'id': 'catalogue-tune-a', 'title': 'Alpha Song', 'subtitle': '', 'tempoBpm': 96}]) + ';\n', encoding='utf-8')
    for name, fixed in (('catalogue-tune-a', [('A4', 0, 0), ('B4', 1, 0.5)]), ('catalogue-tune-b', [('D5', -1, 0)]),
                        ('catalogue-tune-c', [('F4', 2, 0)])):
        (songs / 'catalogue' / f'{name}.json').write_text(json.dumps({
            'melody': [{'midi': 81, 'startBeat': 0, 'durationBeats': 0.5}, {'midi': 83, 'startBeat': 0.5, 'durationBeats': 1}],
            'fixedNotes': [{'pitch': p, 'bend': b, 'startBeat': t, 'durationBeats': 0.5} for p, b, t in fixed]}),
            encoding='utf-8')
    for picked in (root, root / 'src', songs):
        assert cc.ocarina_hero_songs_dir(picked) == songs
    listed = cc.ocarina_hero_list(root)
    assert [(x['title'], x['bpm']) for x in listed] == [('Alpha Song', 96), ('Tune C', 150), ('Zelda: Tune B', 140)], listed
    assert [x['title'] for x in cc.search_songs(listed, 'tune ZELDA')] == ['Zelda: Tune B']
    assert [x['title'] for x in cc.search_songs(listed, 'opening')] == ['Zelda: Tune B']
    assert len(cc.search_songs(listed, '')) == 3
    notes, melody = cc.ocarina_hero_file(listed[0]['path'])
    assert notes == 'A/0.5 B+' and melody == [(81, 0.0, 0.5), (83, 0.5, 1.0)]
    assert cc.melody_events(melody, 120) == [(0.0, 0x90, 81, 100), (0.25, 0x80, 81, 0), (0.25, 0x90, 83, 100),
                                             (0.75, 0x80, 83, 0)]
    try:
        cc.ocarina_hero_list(root / 'src' / 'core')                 # (finds songs/catalogue below it)
        cc.ocarina_hero_list(tempfile.mkdtemp())
    except ValueError:
        pass
    else:
        raise AssertionError('an empty folder has no songs')
    shutil.rmtree(root)
    print('ok ocarina hero')


if __name__ == '__main__':
    test_parse_and_states()
    test_ocarina_hero()
    test_fake_pipe_and_reconnect()
    print('ok')
