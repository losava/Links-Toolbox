"""The Cheats page: a Longshot control-bridge client. It reads status and asks the game to warp or
change age. It does not read or write guest memory."""
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

import control_client
import midi_out
import nxsave
import theme

OCARINA_HERO = 'https://ocarinahero.app/#catalog'


class Page(ttk.Frame):
    def __init__(self, master, loader):
        super().__init__(master)
        self.loader = loader
        self.link = None
        self._stop = None
        self._thread = None
        self._inbox = queue.Queue()
        self._destinations = []
        self._status = None
        self._song = None                 # the song playing: {'out', 'since'} (stopped when the ocarina is put away)
        self._badge = tk.StringVar(value='Disconnected')

        outer, page = theme.scroll_frame(self)       # (many warp buttons: the page scrolls)
        outer.pack(fill='both', expand=True)
        head = theme.FlowBar(page)
        head.pack(fill='x')
        # (in the order they are used: start the game with the bridge, then connect)
        self.start_btn = theme.pill(head, 'Start with cheats connection', command=self.start_with_cheats)
        self.connect_btn = theme.pill(head, 'Connect', command=self.connect, kind=1)
        self.disconnect_btn = theme.pill(head, 'Disconnect', command=self.disconnect, kind=3, state='disabled')
        self.why = ttk.Label(page, text='', foreground=theme.MUTED, justify='left', wraplength=640)
        self.why.pack(anchor='w', pady=(8, 0))
        ttk.Label(page, textvariable=self._badge, font=(theme.FAMILY, 12, 'bold'), foreground=theme.GOLD).pack(
            anchor='w', pady=(8, 0))

        card, body = theme.section(page, 'Now')
        card.pack(fill='x', pady=(12, 0))
        self.lines = {}
        for key, title in (('hearts', 'Hearts'), ('rupees', 'Rupees'), ('age', 'Age'), ('map', 'Map'),
                           ('xyz', 'Position')):
            row = ttk.Frame(body, style='Card.TFrame')
            row.pack(fill='x', pady=2)
            ttk.Label(row, text=title, style='CardMuted.TLabel', width=12).pack(side='left')
            lab = ttk.Label(row, text='—', style='Card.TLabel')
            lab.pack(side='left')
            self.lines[key] = lab

        age, age_body = theme.section(page, 'Age')
        age.pack(fill='x', pady=(12, 0))
        age_bar = theme.FlowBar(age_body, style='Card.TFrame')
        age_bar.pack(fill='x')
        self.age_btn = theme.pill(age_bar, 'Switch age', command=self.switch_age, kind=2, state='disabled',
                                 canvas_bg=theme.PANEL)

        oc, oc_body = theme.section(page, 'Ocarina')
        oc.pack(fill='x', pady=(12, 0))
        ttk.Label(oc_body, text='Pick a song and Link plays it: the toolbox takes the ocarina out (D-pad left) and '
                  'presses its buttons for you at the song\'s timing, as you would.', style='CardMuted.TLabel',
                  justify='left').pack(anchor='w')
        self.oc_hint = oc_body.winfo_children()[-1]
        songs = theme.FlowBar(oc_body, style='Card.TFrame')
        songs.pack(fill='x', pady=(6, 0))
        self.song_btns = [theme.pill(songs, name, command=lambda n=notes: self.play_song(n), kind=1 + i % 3,
                                     state='disabled', canvas_bg=theme.PANEL)
                          for i, (name, notes) in enumerate(control_client.SONGS)]
        self.yours_label = ttk.Label(oc_body, text='Your songs', style='CardTitle.TLabel')
        self.yours_bar = theme.FlowBar(oc_body, style='Card.TFrame')
        self.your_btns = []
        mine = ttk.Frame(oc_body, style='Card.TFrame')
        mine.pack(fill='x', pady=(8, 0))
        self._mine = mine
        ttk.Label(mine, text='Your own notes', style='Card.TLabel').pack(side='left')
        self.own_notes = tk.StringVar(value='D F A B D^')
        ttk.Entry(mine, textvariable=self.own_notes, width=34).pack(side='left', padx=(8, 0))
        self.take_out = tk.BooleanVar(value=True)
        ttk.Checkbutton(mine, text='Take the ocarina out first', variable=self.take_out).pack(side='left', padx=(14, 0))
        speed = ttk.Frame(oc_body, style='Card.TFrame')
        speed.pack(fill='x', pady=(6, 0))
        ttk.Label(speed, text='BPM', style='Card.TLabel').pack(side='left')
        self.tempo = tk.StringVar(value=str(control_client.BPM))
        self.speed_scale = ttk.Scale(speed, from_=20, to=400, length=260, value=control_client.BPM,
                                     command=self._slid)
        self.speed_scale.pack(side='left', padx=(8, 0))
        self.tempo.trace_add('write', lambda *_: self.speed_scale.set(self.speed()))
        ttk.Spinbox(speed, textvariable=self.tempo, from_=20, to=400, increment=5, width=6).pack(side='left', padx=(8, 0))
        ttk.Label(speed, text="(beats a minute; a note is one beat unless it has a length, like A/0.5)",
                  style='CardMuted.TLabel').pack(side='left', padx=(8, 0))
        acts = theme.FlowBar(oc_body, style='Card.TFrame')
        acts.pack(fill='x', pady=(6, 0))
        self.own_btn = theme.pill(acts, 'Play my notes', command=self.play_own, state='disabled',
                                  canvas_bg=theme.PANEL)
        self.stop_btn = theme.pill(acts, 'Stop', command=self.stop_song, kind=3, state='disabled',
                                   canvas_bg=theme.PANEL)
        theme.pill(acts, 'Add song...', command=self.save_song, kind=2, canvas_bg=theme.PANEL)
        self.oc_note = ttk.Label(oc_body, text='', style='CardMuted.TLabel', justify='left')
        self.oc_note.pack(anchor='w', pady=(4, 0))
        self.forget_btn = theme.pill(acts, 'Forget a song...', command=self.forget_song, kind=3,
                                     canvas_bg=theme.PANEL)
        ttk.Label(oc_body, text='Notes: D F A B D^ (D^ is the high D). Bend one after it: + or - a semitone (the '
                  'D-pad), ++ or -- a whole tone (the left stick), so A+ or D^--. A length in beats goes after a / (A/0.5 is half a beat; one beat without one), and . is a rest. Songs from '
                  'ocarinahero.app come in with their lengths (Add song..., Get notes).', style='CardMuted.TLabel',
                  justify='left').pack(anchor='w', pady=(6, 0))
        self.oc_notation = oc_body.winfo_children()[-1]
        ttk.Label(oc_body, text='Check the notes (with the ocarina out): each button should play the note it '
                  'names. Tell the toolbox\'s author if one is wrong.', style='CardMuted.TLabel',
                  justify='left').pack(anchor='w', pady=(8, 0))
        self.oc_check = oc_body.winfo_children()[-1]
        tests = theme.FlowBar(oc_body, style='Card.TFrame')
        tests.pack(fill='x', pady=(4, 0))
        self.note_btns = [theme.pill(tests, f'{n.replace("^", " high")} ({control_client.NOTE_BUTTONS[n]})',
                                     command=lambda n=n: self.play_notes([n], take_out=False), kind=2,
                                     state='disabled', canvas_bg=theme.PANEL)
                          for n in control_client.NOTES]

        st, st_body = theme.section(page, 'Synth Player (stepper motors)')
        st.pack(fill='x', pady=(12, 0))
        ttk.Label(st_body, text='Play songs on stepper motors instead of the game: pick your board\'s USB (COM) port '
                  'and the baud its sketch reads MIDI at (close Hairless or the Arduino IDE first), or a MIDI device '
                  'for a synth. No game connection needed.',
                  style='CardMuted.TLabel', justify='left').pack(anchor='w')
        self.st_hint = st_body.winfo_children()[-1]
        dev_row = ttk.Frame(st_body, style='Card.TFrame')
        dev_row.pack(fill='x', pady=(6, 0))
        ttk.Label(dev_row, text='Play on', style='Card.TLabel').pack(side='left')
        self.device = tk.StringVar()
        self.device_box = ttk.Combobox(dev_row, textvariable=self.device, width=36, state='readonly')
        self.device_box.pack(side='left', padx=(8, 0))
        ttk.Button(dev_row, text='Refresh', command=self.refresh_devices).pack(side='left', padx=(6, 0))
        ttk.Label(dev_row, text='Baud (USB)', style='Card.TLabel').pack(side='left', padx=(14, 0))
        self.baud = tk.StringVar(value=str(nxsave.load_settings().get('stepper_baud') or 115200))
        ttk.Combobox(dev_row, textvariable=self.baud, values=('115200', '57600', '38400', '31250', '9600'),
                     width=8).pack(side='left', padx=(6, 0))
        st_acts = theme.FlowBar(st_body, style='Card.TFrame')
        st_acts.pack(fill='x', pady=(6, 0))
        theme.pill(st_acts, 'Play a MIDI file...', command=self.stepper_file, canvas_bg=theme.PANEL)
        theme.pill(st_acts, 'Play a song...', command=self.stepper_song, kind=2, canvas_bg=theme.PANEL)
        theme.pill(st_acts, 'Play my notes', command=self.stepper_own, kind=2, canvas_bg=theme.PANEL)
        theme.pill(st_acts, 'Stop', command=self.stepper_stop, kind=3, canvas_bg=theme.PANEL)
        self.st_note = ttk.Label(st_body, text='', style='CardMuted.TLabel', justify='left')
        self.st_note.pack(anchor='w', pady=(6, 0))
        self._stepper = None              # the playing song's stop Event
        self.refresh_devices()

        warp, warp_body = theme.section(page, 'Warp')
        warp.pack(fill='x', pady=(12, 0))
        self.warp_hint = ttk.Label(warp_body, text='Connect to the game: a button for each place you can warp to '
                                   'shows here. Click one to go there.', style='CardMuted.TLabel', justify='left')
        self.warp_hint.pack(anchor='w')
        self.warp_bar = theme.FlowBar(warp_body, style='Card.TFrame')
        self.warp_bar.pack(fill='x')
        self.warp_btns = []
        self._allowed = False
        self.note = ttk.Label(warp_body, text='', style='CardMuted.TLabel', justify='left')
        self.note.pack(anchor='w', pady=(8, 0))
        theme.watch_wrap(self, [self.why, self.note, self.warp_hint, self.oc_hint, self.oc_check, self.oc_notation,
                                self.st_hint, self.st_note, self.oc_note])
        self._show_your_songs()
        self.after(200, self._drain)
        self.refresh_availability()

    def refresh_availability(self):
        game = nxsave.game_dir()
        app = nxsave.app_of(game) if game.exists() else ''
        build = nxsave.launcher_version_of(game) is not None if game.exists() else False
        enabled, why = control_client.cheats_available(app, build)
        self.start_btn.set_state('normal' if enabled else 'disabled')
        self.why.configure(text='' if enabled else why)

    def connect(self):
        """Attach to the pipe or socket if a game is already serving it."""
        self._badge.set('Waiting')
        path = control_client.endpoint()

        def work():
            try:
                link = control_client.connect(path)
            except OSError as err:
                self._inbox.put(('down', str(err)))
                return
            self._inbox.put(('up', link))
        threading.Thread(target=work, daemon=True).start()

    def disconnect(self):
        self._halt()
        self._badge.set('Disconnected')
        self._set_actions(False)

    def start_with_cheats(self):
        """Launch this Longshot build the way Play does, with HOS_CONTROL set. Attach when the pipe is already there."""
        self.refresh_availability()
        if self.start_btn.instate(['disabled']):
            return
        path = control_client.endpoint()
        try:
            link = control_client.connect(path, timeout=0.4)
        except OSError:
            link = None
        if link is not None:
            self._inbox.put(('up', link))
            return
        mod = sys.modules.get('mod_loader')
        if mod is None:
            self.note.configure(text='The mod loader is not open.')
            return
        exe = mod.GAME_EXE
        if not exe.is_file():
            self.note.configure(text=f'{exe} is not there.')
            return
        env = control_client.launch_env(os.environ, path)
        self._badge.set('Waiting')
        subprocess.Popen(mod.play_command(exe), cwd=str(Path(exe).parent), env=env)
        self.note.configure(text='Longshot is starting with the cheats connection. Press Connect once it is up.')

    def warp(self, row):
        if not self.link or not self._allowed:
            return
        self._ask('teleport', to=row.get('index'))

    def _slid(self, value):
        if round(float(value)) != self.speed():
            self.tempo.set(str(round(float(value))))

    def speed(self):
        """The BPM box, 20 to 400 (the default when it is not a number)."""
        try:
            return max(20, min(400, round(float(str(self.tempo.get()).strip().upper().replace('BPM', '')))))
        except ValueError:
            return control_client.BPM

    def play_notes(self, notes, take_out=None):
        """Plays notes on the ocarina through the bridge (its timed presses); the reply comes at once (no wait)."""
        if not self.link or not self._allowed:
            return
        fps = (self._status or {}).get('fps')
        steps = control_client.song_steps(notes, self.speed(), self.take_out.get() if take_out is None else take_out,
                                          fps if isinstance(fps, (int, float)) and fps > 0 else 30)
        first, rest = control_client.next_chunk(steps, 0, control_client.CHUNK)
        self._ask('sequence', steps=first, units='frames', wait=False)
        # (a long song's rest goes in pieces; frame0, the frame it started on, comes with the bridge's reply)
        self._song = {'out': False, 'since': time.monotonic(), 'rest': rest, 'frame0': None}
        self.oc_note.configure(text='')

    def play_song(self, text, bpm=None):
        """Plays a song's notes; a song of your own sets the BPM box to its own first."""
        if bpm:
            self.tempo.set(str(bpm))
        self.play_notes(control_client.parse_notes(text))

    def play_own(self):
        try:
            notes = control_client.parse_notes(self.own_notes.get())
        except ValueError as err:
            self.note.configure(text=str(err))
            return
        self.play_notes(notes)

    # -- your own songs, kept in the toolbox's settings
    @staticmethod
    def your_songs():
        rows = nxsave.load_settings().get('ocarina_songs')
        return [r for r in rows if isinstance(r, dict) and r.get('name') and r.get('notes')]             if isinstance(rows, list) else []

    def _keep_songs(self, rows):
        nxsave.save_settings({**nxsave.load_settings(), 'ocarina_songs': rows})
        self._show_your_songs()

    def _show_your_songs(self):
        for b in self.your_btns:
            b.destroy()
        rows = self.your_songs()
        state = 'normal' if self._allowed else 'disabled'
        self.your_btns = [theme.pill(self.yours_bar, r['name'], command=lambda n=r['notes'], b=r.get('bpm'): self.play_song(n, b),
                                     kind=1 + i % 3, state=state, canvas_bg=theme.PANEL)
                          for i, r in enumerate(rows)]
        for button, row in zip(self.your_btns, rows):
            button.bind('<Button-3>', lambda e, r=row: self.song_menu(e, r))      # (right-click: Edit, Delete)
        if rows:
            self.yours_label.pack(anchor='w', pady=(10, 0), before=self._mine)
            self.yours_bar.pack(fill='x', pady=(4, 0), before=self._mine)
            self.yours_bar._width = 0
            self.yours_bar._layout(max(self.yours_bar.winfo_width(), 300))
        else:
            self.yours_label.pack_forget()
            self.yours_bar.pack_forget()
        self.forget_btn.set_state('normal' if rows else 'disabled')

    def song_menu(self, event, row):
        """A song of your own, right-clicked: Edit... or Delete."""
        menu = tk.Menu(self, tearoff=0, background=theme.PANEL, foreground=theme.TEXT,
                       activebackground=theme.SELECT, activeforeground=theme.TEXT, borderwidth=0)
        menu.add_command(label='Edit...', command=lambda: self.edit_song(row))
        menu.add_command(label='Delete', command=lambda: self.delete_song(row))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def edit_song(self, row):
        """The Add song window filled in with a song of yours; saving replaces it where it was."""
        got = self.ask_song(row['notes'], row['name'], row.get('bpm'), title='Edit song')
        if not got:
            return
        name, notes, bpm = got
        new = {'name': name, 'notes': notes, 'bpm': bpm}
        rows = [new if r['name'] == row['name'] else r for r in self.your_songs()
                if r['name'] == row['name'] or r['name'].lower() != name.lower()]     # (one song per name)
        self._keep_songs(rows if new in rows else rows + [new])
        self.oc_note.configure(text=f'Saved "{name}".')

    def delete_song(self, row):
        self._keep_songs([r for r in self.your_songs() if r['name'] != row['name']])
        self.oc_note.configure(text=f'Deleted "{row["name"]}".')

    def ask_song(self, notes='', song_name='', song_bpm=None, title='Add song'):
        """The Add song window: a name and the notes to play (with a link to Ocarina Hero's songbook to find some).
        (name, notes, bpm) with the notes checked, or None when closed."""
        win = tk.Toplevel(self)
        win.title(title)
        win.transient(self.winfo_toplevel())
        win.resizable(False, False)
        frm = ttk.Frame(win, padding=(16, 14))
        frm.pack(fill='both', expand=True)
        ttk.Label(frm, text='Ocarina Hero song link (optional): paste one and press Get notes, or import a MIDI file').pack(anchor='w')
        get_row = ttk.Frame(frm)
        get_row.pack(fill='x', pady=(4, 10))
        url = tk.StringVar()
        ttk.Entry(get_row, textvariable=url, width=44).pack(side='left', fill='x', expand=True)
        get_btn = ttk.Button(get_row, text='Get notes')
        get_btn.pack(side='left', padx=(6, 0))
        midi_btn = ttk.Button(get_row, text='Import MIDI...')
        midi_btn.pack(side='left', padx=(6, 0))
        ttk.Label(frm, text='Name').pack(anchor='w')
        name = tk.StringVar(value=song_name)
        name_box = ttk.Entry(frm, textvariable=name, width=56)
        name_box.pack(fill='x', pady=(4, 10))
        ttk.Label(frm, text='Notes it plays').pack(anchor='w')
        notes_var = tk.StringVar(value=notes)
        ttk.Entry(frm, textvariable=notes_var, width=56).pack(fill='x', pady=(4, 4))
        bpm_row = ttk.Frame(frm)
        bpm_row.pack(fill='x', pady=(2, 4))
        ttk.Label(bpm_row, text='BPM').pack(side='left')
        bpm_var = tk.StringVar(value=str(song_bpm or self.speed()))
        ttk.Spinbox(bpm_row, textvariable=bpm_var, from_=20, to=400, increment=5, width=6).pack(side='left', padx=(8, 0))
        ttk.Label(frm, text='D F A B D^ (D^ is the high D), spaces between. A+ / A- bends a semitone, A++ / A-- a '
                  'whole tone, /0.5 makes a note half a beat long, and . is a rest. Example: A D F/0.5 A/0.5. Ocarina Hero\'s button writing '
                  '(A, Y + D-pad down, X + Stick up) works too.', foreground=theme.MUTED, wraplength=460,
                  justify='left').pack(anchor='w')
        link = ttk.Label(frm, text='Find songs on Ocarina Hero (opens your browser), then copy a song\'s link',
                         foreground=theme.GOLD, cursor='hand2')
        link.pack(anchor='w', pady=(8, 0))
        link.bind('<Button-1>', lambda _e: __import__('webbrowser').open(OCARINA_HERO))
        problem = ttk.Label(frm, text='', foreground=theme.ERROR, wraplength=460, justify='left')
        problem.pack(anchor='w', pady=(6, 0))
        out = {}

        def get_notes():
            import re
            link_text = url.get().strip()
            if not re.fullmatch(control_client.OCARINA_HERO_SONG, link_text):
                problem.configure(text='Paste a song link like https://ocarinahero.app/song/catalogue-aizo/')
                return
            problem.configure(text='Getting the notes...')
            win.update_idletasks()
            try:
                import gamebanana_ui
                # shortcut: the fetch blocks the window (one small page, 30 s timeout); thread it if that bites.
                song, found, bpm = control_client.ocarina_hero_fetch(link_text, gamebanana_ui.fetch_bytes)
            except (OSError, ValueError) as err:
                problem.configure(text=f'Could not get the notes: {err}')
                return
            name.set(song)
            notes_var.set(found)
            if bpm:
                bpm_var.set(str(bpm))
            problem.configure(text=f'Got {len(found.split())} notes' + (f' at {bpm} BPM' if bpm else '') + ' from Ocarina Hero (thanks to its makers).')
        get_btn.configure(command=get_notes)

        def import_midi(path=None):
            from tkinter import filedialog
            path = path or filedialog.askopenfilename(parent=win, title='Import a MIDI file',
                                                      filetypes=[('MIDI files', '*.mid *.midi'), ('All files', '*.*')])
            if not path:
                return
            try:
                data = Path(path).read_bytes()
                parts = control_client.midi_parts(data)
                part = None
                pick = getattr(sys.modules.get('mod_loader'), 'pick_one', None)
                if len(parts) > 1 and pick:
                    choice = pick(win, 'Which part is the melody?', ['All parts (the highest note at each time)']
                                  + [label for _p, label in parts], [('all',)] + [p for p, _l in parts])
                    if choice is None:
                        return
                    part = None if choice == ('all',) else choice
                found, bpm = control_client.midi_song(data, part)
            except (OSError, ValueError) as err:
                problem.configure(text=f'Could not read that MIDI file: {err}')
                return
            if not name.get().strip():
                name.set(Path(path).stem[:40])
            notes_var.set(found)
            bpm_var.set(str(bpm))
            problem.configure(text=f'Got {len(found.split())} notes at {bpm} BPM from the MIDI file (its highest '
                              'notes, moved by octaves to fit the ocarina).')
        midi_btn.configure(command=import_midi)

        def ok(*_):
            if not name.get().strip():
                problem.configure(text='Give the song a name.')
                return
            try:
                bpm = max(20, min(400, round(float(bpm_var.get()))))
            except ValueError:
                problem.configure(text='BPM is a number, like 120.')
                return
            try:
                out['v'] = (name.get().strip()[:40], ' '.join(control_client.parse_notes(notes_var.get())), bpm)
            except ValueError as err:
                problem.configure(text=str(err))
                return
            win.destroy()
        row = ttk.Frame(frm)
        row.pack(fill='x', pady=(10, 0))
        ttk.Button(row, text='Cancel', command=win.destroy).pack(side='right')
        ttk.Button(row, text='Add' if title == 'Add song' else 'Save', command=ok).pack(side='right', padx=(0, 6))
        win.bind('<Return>', ok)
        win.bind('<Escape>', lambda _e: win.destroy())
        theme.center(win, self.winfo_toplevel())
        name_box.focus_set()
        win.grab_set()
        self.wait_window(win)
        return out.get('v')

    def save_song(self):
        """Adds a song of your own (a button): its name and notes, from the Add song window."""
        got = self.ask_song(self.own_notes.get())
        if not got:
            return
        name, notes, bpm = got
        rows = [r for r in self.your_songs() if r['name'].lower() != name.lower()]
        self._keep_songs(rows + [{'name': name, 'notes': notes, 'bpm': bpm}])
        self.note.configure(text=f'Added "{name}".')

    def forget_song(self):
        rows = self.your_songs()
        mod = sys.modules.get('mod_loader')
        pick = getattr(mod, 'pick_one', None)
        if not rows or pick is None:
            return
        gone = pick(self, 'Forget a song', [f'{r["name"]}:  {r["notes"]}' for r in rows], rows)
        if gone is not None:
            self._keep_songs([r for r in rows if r is not gone])

    def stop_song(self):
        """Lets go of every button the bridge holds or has queued (the song stops)."""
        self._song = None
        if self.link:
            self._ask('release', all=True)

    # -- stepper motors: songs on a MIDI output device
    def refresh_devices(self):
        """The list: each USB (COM) port first, then the MIDI output devices."""
        self._targets = {(kind if port in kind else f'{port} ({kind})'): ('serial', port) for port, kind in midi_out.serial_ports()}
        self._targets.update({f'MIDI: {name}': ('midi', i) for i, name in enumerate(midi_out.devices())})
        names = list(self._targets)
        self.device_box.configure(values=names)
        saved = nxsave.load_settings().get('stepper_device')
        if self.device.get() not in names:
            self.device.set(saved if saved in names else (names[0] if names else ''))
        if not names:
            self.st_note.configure(text='Nothing to play on: plug in your board, then press Refresh.'
                                   if os.name == 'nt' else 'Stepper motors are for Windows for now.')

    def _stepper_play(self, events, what):
        target = self._targets.get(self.device.get())
        if not target:
            self.st_note.configure(text='Pick where to play first (plug in your board, then press Refresh).')
            return
        if target[0] == 'serial':
            try:
                baud = int(self.baud.get())
            except ValueError:
                self.st_note.configure(text='Baud is a number, like 115200.')
                return
            target = (*target, baud)
            events = midi_out.for_steppers(events)      # (the board: motors on channels 1-4, notes it can play)
        self.stepper_stop()
        settings = nxsave.load_settings()
        keep = {'stepper_device': self.device.get(), 'stepper_baud': target[2] if target[0] == 'serial' else
                settings.get('stepper_baud')}
        if any(settings.get(k) != v for k, v in keep.items()):
            nxsave.save_settings({**settings, **keep})
        self._stepper = midi_out.play_in_background(target, events, lambda err: self._inbox.put(('stepper', err)))
        self.st_note.configure(text=f'Playing {what} on {self.device.get()}'
                               + (' (starting in 2 seconds while the board restarts).' if target[0] == 'serial' else '.'))

    def stepper_stop(self):
        if self._stepper:
            self._stepper.set()
            self._stepper = None

    def stepper_file(self, path=None):
        """A MIDI file played as written: one part (picked when there are several) or all of them."""
        from tkinter import filedialog
        settings = nxsave.load_settings()
        path = path or filedialog.askopenfilename(parent=self, title='Play a MIDI file',
                                                  initialdir=settings.get('midi_folder') or None,
                                                  filetypes=[('MIDI files', '*.mid *.midi'), ('All files', '*.*')])
        if not path:
            return
        if settings.get('midi_folder') != str(Path(path).parent):
            nxsave.save_settings({**settings, 'midi_folder': str(Path(path).parent)})
        try:
            data = Path(path).read_bytes()
            parts = control_client.midi_parts(data)
            part = None
            pick = getattr(sys.modules.get('mod_loader'), 'pick_one', None)
            if len(parts) > 1 and pick:
                choice = pick(self, 'Which part should play?', ['All parts'] + [label for _p, label in parts],
                              [('all',)] + [p for p, _l in parts])
                if choice is None:
                    return
                part = None if choice == ('all',) else choice
            events = control_client.midi_events(data, part)
        except (OSError, ValueError) as err:
            self.st_note.configure(text=f'Could not read that MIDI file: {err}')
            return
        self._stepper_play(events, Path(path).stem)

    def stepper_song(self):
        """One of the game's songs or your own, its ocarina notes as MIDI notes (a song of yours at its own BPM)."""
        pick = getattr(sys.modules.get('mod_loader'), 'pick_one', None)
        rows = [(name, notes, None) for name, notes in control_client.SONGS] + \
               [(r['name'], r['notes'], r.get('bpm')) for r in self.your_songs()]
        if pick is None:
            return
        row = pick(self, 'Play a song', [r[0] for r in rows], rows)
        if row is not None:
            self._stepper_play(control_client.notes_events(control_client.parse_notes(row[1]),
                                                           row[2] or self.speed()), row[0])

    def stepper_own(self):
        try:
            notes = control_client.parse_notes(self.own_notes.get())
        except ValueError as err:
            self.st_note.configure(text=str(err))
            return
        self._stepper_play(control_client.notes_events(notes, self.speed()), 'your notes')

    def switch_age(self):
        if not self.link:
            return
        game = (self._status or {}).get('game') or {}
        other = 'adult' if game.get('age') == 'child' else 'child'
        self._ask('age', to=other)

    def _ask(self, cmd, **args):
        link = self.link
        if link is None:
            return

        def work():
            try:
                reply = link.call(cmd, **args)
            except Exception as err:
                self._inbox.put(('lost', str(err)))
                return
            self._inbox.put(('did', reply))
        threading.Thread(target=work, daemon=True).start()

    def _halt(self):
        if self._stop is not None:
            self._stop.set()
        self._stop = None
        self._thread = None
        if self.link is not None:
            self.link.close()
        self.link = None

    def _begin(self, link):
        self._halt()
        self.link = link
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._poll, args=(link, self._stop), daemon=True)
        self._thread.start()
        self.disconnect_btn.set_state('normal')
        self._load_warps(link)

    def _load_warps(self, link):
        def work():
            try:
                reply = link.call('teleport')
            except Exception as err:
                self._inbox.put(('lost', str(err)))
                return
            self._inbox.put(('warps', reply))
        threading.Thread(target=work, daemon=True).start()

    def _poll(self, link, stop):
        while not stop.is_set():
            try:
                reply = link.call('status')
            except Exception as err:
                self._inbox.put(('lost', str(err)))
                return
            self._inbox.put(('status', reply))
            stop.wait(0.15 if self._song else 0.6)       # (faster while a song plays, to catch B quickly)

    def _drain(self):
        try:
            while True:
                kind, payload = self._inbox.get_nowait()
                if kind == 'up':
                    self._begin(payload)
                elif kind == 'down':
                    self._badge.set('Disconnected')
                    self.note.configure(text='Nothing is listening yet. Start with cheats connection, then Connect.')
                elif kind == 'lost':
                    self._halt()
                    self._badge.set('Disconnected')
                    self._set_actions(False)
                    self.note.configure(text='The connection closed.')
                elif kind == 'status':
                    self._show_status(payload)
                elif kind == 'stepper':
                    self.st_note.configure(text=f'Could not play: {payload}' if payload else 'Finished.')
                elif kind == 'warps':
                    self._show_warps(payload)
                elif kind == 'did':
                    if payload.get('ok'):
                        self.note.configure(text='Sent.')
                        if 'queued' in payload and self._song and self._song.get('frame0') is None:
                            self._song['frame0'] = payload.get('frame') or 0
                    else:
                        why = payload.get('message') or payload.get('error') or 'The game refused that.'
                        self.note.configure(text=why)
                        if self._song:            # (a song piece refused: stop it rather than play half)
                            self.stop_song()
                            self.oc_note.configure(text=f'The game refused the song: {why}')
        except queue.Empty:
            pass
        try:
            self.after(200, self._drain)
        except tk.TclError:
            pass

    def _show_status(self, reply):
        self._status = reply
        if self._song:
            if control_client.song_put_away(self._song, reply):
                self._song = None
                self.stop_song()
                self.oc_note.configure(text='The ocarina was put away, so the song stopped.')
            elif self._song.get('rest') and self._song.get('frame0') is not None:
                queued = (reply.get('input') or {}).get('queued') or 0
                elapsed = (reply.get('frame') or 0) - self._song['frame0']
                fps = reply.get('fps') if isinstance(reply.get('fps'), (int, float)) and reply['fps'] > 0 else 30
                room = control_client.QUEUE_MAX - 16 - queued
                if self._song['rest'][0]['at'] - elapsed < control_client.LEAD_S * fps and room >= 32:
                    piece, self._song['rest'] = control_client.next_chunk(self._song['rest'], elapsed, room)
                    self._ask('sequence', steps=piece, units='frames', wait=False)
            elif (time.monotonic() - self._song['since'] > 2 and not self._song.get('rest')
                  and not ((reply.get('input') or {}).get('queued'))):
                self._song = None             # (the song has finished)
        state = reply.get('state') or '—'
        self._badge.set(f'Connected · {state}')
        bits = control_client.readout(reply)
        for key, lab in self.lines.items():
            lab.configure(text=str(bits[key]))
        allowed = control_client.actions_allowed(reply)
        self._set_actions(allowed)
        if not allowed and reply.get('state') == 'play':
            self.note.configure(text='Warp and Switch age wait until the event or the load has finished.')

    def _show_warps(self, reply):
        for b in self.warp_btns:
            b.destroy()
        self._destinations = reply.get('destinations') if isinstance(reply.get('destinations'), list) else []
        state = 'normal' if self._allowed else 'disabled'
        self.warp_btns = [theme.pill(self.warp_bar, control_client.warp_label(row), command=lambda r=row: self.warp(r),
                                     kind=1 + i % 3, state=state, canvas_bg=theme.PANEL)
                          for i, row in enumerate(self._destinations) if isinstance(row, dict)]
        self.warp_hint.configure(text='Click a place to warp there (the map for Link\'s age now).' if self.warp_btns
                                 else 'The game listed no places to warp to.')
        self.warp_bar._width = 0                  # (laid out again now, and at the next size change)
        self.warp_bar._layout(max(self.warp_bar.winfo_width(), 300))

    def _set_actions(self, on):
        self._allowed = bool(on)
        state = 'normal' if on else 'disabled'
        for b in ([self.age_btn, self.own_btn, self.stop_btn] + self.warp_btns + self.song_btns + self.note_btns
                  + self.your_btns):
            b.set_state(state)
