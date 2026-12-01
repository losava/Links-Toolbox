"""The Synth Player page: songs on stepper motors (a board on a USB COM port) or a MIDI device, with no game needed.
MIDI files you play get a button; a song folder lists its MIDI files as buttons too."""
import os
import queue
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk

import control_client
import midi_out
import nxsave
import theme

MIDI_TYPES = ('.mid', '.midi')
FOLDER_MAX = 500                 # buttons shown for one folder


def ask_ocarina_hero(parent, actions):
    """A window to search Ocarina Hero's songs in the player's own copy of it (its folder kept in the settings, asked
    for the first time). Several can be picked (Ctrl or Shift, or Select all). actions: the buttons, [(label, key)].
    Returns (key, [songs picked]) or None when closed."""
    from tkinter import filedialog
    settings = nxsave.load_settings()
    folder = settings.get('ocarina_hero_folder')
    songs = None
    while songs is None:
        if not folder:
            folder = filedialog.askdirectory(parent=parent, title='The ocarina-hero folder you downloaded')
            if not folder:
                return None
        try:
            songs = control_client.ocarina_hero_list(folder)
        except ValueError as err:
            from tkinter import messagebox
            messagebox.showerror('Ocarina Hero songs', str(err), parent=parent)
            folder = None
    if settings.get('ocarina_hero_folder') != str(folder):
        nxsave.save_settings({**nxsave.load_settings(), 'ocarina_hero_folder': str(folder)})

    win = tk.Toplevel(parent)
    win.title('Ocarina Hero songs')
    win.transient(parent.winfo_toplevel())
    win.configure(background=theme.BG)
    frm = ttk.Frame(win, padding=(16, 14))
    frm.pack(fill='both', expand=True)
    ttk.Label(frm, text='Search').pack(anchor='w')
    text = tk.StringVar()
    entry = ttk.Entry(frm, textvariable=text, width=60)
    entry.pack(fill='x', pady=(4, 8))
    count = ttk.Label(frm, text='', foreground=theme.MUTED)
    count.pack(anchor='w')
    box = tk.Listbox(frm, height=18, width=70, activestyle='none', exportselection=False, selectmode='extended',
                     background=theme.PANEL,
                     foreground=theme.TEXT, selectbackground=theme.SELECT, selectforeground=theme.TEXT,
                     highlightthickness=0, borderwidth=0, font=theme.FONT)
    box.pack(fill='both', expand=True, pady=(4, 8))
    shown = []

    def refresh(*_):
        shown[:] = control_client.search_songs(songs, text.get())
        box.delete(0, 'end')
        for s in shown:
            box.insert('end', f'{s["title"]}  ·  {s["bpm"]} BPM' + (f'  ·  {s["subtitle"]}' if s['subtitle'] else ''))
        if shown:
            box.selection_set(0)
        counted()

    def counted(*_):
        picked = len(box.curselection())
        count.configure(text=f'{len(shown)} of {len(songs)} songs' + (f', {picked} picked' if picked > 1 else '')
                        + '  (Ctrl or Shift picks several)')
    text.trace_add('write', refresh)
    box.bind('<<ListboxSelect>>', counted)
    out = {}

    def choose(key):
        sel = box.curselection()
        if sel:
            out['v'] = (key, [shown[i] for i in sel])
            win.destroy()

    def pick_all():
        box.selection_set(0, 'end')
        counted()
    row = ttk.Frame(frm)
    row.pack(fill='x')
    ttk.Button(row, text='Close', command=win.destroy).pack(side='right')
    for label, key in reversed(actions):
        ttk.Button(row, text=label, command=lambda k=key: choose(k)).pack(side='right', padx=(0, 6))
    ttk.Button(row, text='Select all', command=pick_all).pack(side='right', padx=(0, 6))
    ttk.Label(row, text='Songs from your copy of Ocarina Hero (ocarinahero.app)', foreground=theme.MUTED).pack(side='left')
    box.bind('<Double-Button-1>', lambda _e: choose(actions[0][1]))
    win.bind('<Return>', lambda _e: choose(actions[0][1]))
    win.bind('<Escape>', lambda _e: win.destroy())
    refresh()
    theme.center(win, parent.winfo_toplevel())
    entry.focus_set()
    win.grab_set()
    parent.wait_window(win)
    return out.get('v')


def _keep_setting(key, value):
    settings = nxsave.load_settings()
    if settings.get(key) != value:
        nxsave.save_settings({**settings, key: value})


def _date(path):
    """A file's date (its last change), for sorting by newest; 0 when it can't be read."""
    try:
        return Path(path).stat().st_mtime
    except OSError:
        return 0


def _tool(name):
    """mod_loader's small dialogs (ask_text, pick_one), when it is loaded."""
    return getattr(sys.modules.get('mod_loader'), name, None)


class Page(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        outer, page = theme.scroll_frame(self)
        outer.pack(fill='both', expand=True)
        self._inbox = queue.Queue()
        self._stepper = None              # the playing song's stop Event

        box, body = theme.section(page, 'Play on')
        box.pack(fill='x')
        self.hint = ttk.Label(body, text='Play songs on stepper motors: pick your board\'s USB (COM) port and the baud '
                              'its sketch reads MIDI at (close Hairless or the Arduino IDE first), or a MIDI device for '
                              'a synth. No game needed.', style='CardMuted.TLabel', justify='left')
        self.hint.pack(anchor='w')
        row = ttk.Frame(body, style='Card.TFrame')
        row.pack(fill='x', pady=(6, 0))
        ttk.Label(row, text='Play on', style='Card.TLabel').pack(side='left')
        self.device = tk.StringVar()
        self.device_box = ttk.Combobox(row, textvariable=self.device, width=36, state='readonly')
        self.device_box.pack(side='left', padx=(8, 0))
        ttk.Button(row, text='Refresh', command=self.refresh_devices).pack(side='left', padx=(6, 0))
        ttk.Label(row, text='Baud (USB)', style='Card.TLabel').pack(side='left', padx=(14, 0))
        self.baud = tk.StringVar(value=str(nxsave.load_settings().get('stepper_baud') or 115200))
        ttk.Combobox(row, textvariable=self.baud, values=('115200', '57600', '38400', '31250', '9600'),
                     width=8).pack(side='left', padx=(6, 0))
        notes_row = ttk.Frame(body, style='Card.TFrame')
        notes_row.pack(fill='x', pady=(6, 0))
        ttk.Label(notes_row, text='Notes', style='Card.TLabel').pack(side='left')
        self.own_notes = tk.StringVar(value='D F A B D^')
        ttk.Entry(notes_row, textvariable=self.own_notes, width=34).pack(side='left', padx=(8, 0))
        ttk.Label(notes_row, text='BPM', style='Card.TLabel').pack(side='left', padx=(14, 0))
        self.bpm = tk.StringVar(value=str(control_client.BPM))
        ttk.Spinbox(notes_row, textvariable=self.bpm, from_=20, to=400, increment=5, width=6).pack(side='left',
                                                                                              padx=(6, 0))
        acts = theme.FlowBar(body, style='Card.TFrame')
        acts.pack(fill='x', pady=(6, 0))
        theme.pill(acts, 'Play a MIDI file...', command=self.play_file, canvas_bg=theme.PANEL)
        theme.pill(acts, 'Play a song...', command=self.play_song, kind=2, canvas_bg=theme.PANEL)
        theme.pill(acts, 'Ocarina Hero songs...', command=self.play_ocarina_hero, kind=1, canvas_bg=theme.PANEL)
        theme.pill(acts, 'Play my notes', command=self.play_own, kind=2, canvas_bg=theme.PANEL)
        theme.pill(acts, 'Stop', command=self.stop, kind=3, canvas_bg=theme.PANEL)
        self.note = ttk.Label(body, text='', style='CardMuted.TLabel', justify='left')
        self.note.pack(anchor='w', pady=(6, 0))

        box, body = theme.section(page, 'Your MIDI songs')
        box.pack(fill='x', pady=(12, 0))
        self.songs_hint = ttk.Label(body, text='Every MIDI file or Ocarina Hero song you play gets a button here. '
                                    'Right-click one to rename it, choose its part, or delete the button (the file '
                                    'stays).',
                                    style='CardMuted.TLabel', justify='left')
        self.songs_hint.pack(anchor='w')
        self.songs_bar = theme.FlowBar(body, style='Card.TFrame')
        self.songs_tools = theme.ListTools(body, self.songs_bar,
                                           sort=nxsave.load_settings().get('sort_synth_songs') or 'A to Z',
                                           on_sort=lambda v: _keep_setting('sort_synth_songs', v))
        self.songs_tools.pack(anchor='w', pady=(6, 0))
        self.songs_bar.pack(fill='x', pady=(6, 0))
        self.song_btns = []

        box, body = theme.section(page, 'Song folder')
        box.pack(fill='x', pady=(12, 0))
        row = ttk.Frame(body, style='Card.TFrame')
        row.pack(fill='x')
        self.folder_label = ttk.Label(row, text='', style='Card.TLabel')
        self.folder_label.pack(side='left')
        ttk.Button(row, text='Choose folder...', command=self.choose_folder).pack(side='left', padx=(10, 0))
        ttk.Button(row, text='Rescan', command=self.show_folder).pack(side='left', padx=(6, 0))
        self.add_all_btn = ttk.Button(row, text='Add all to my songs', command=self.add_folder)
        self.add_all_btn.pack(side='left', padx=(6, 0))
        self.folder_hint = ttk.Label(body, text='', style='CardMuted.TLabel', justify='left')
        self.folder_hint.pack(anchor='w', pady=(6, 0))
        self.folder_bar = theme.FlowBar(body, style='Card.TFrame')
        self.folder_find = theme.ListTools(body, self.folder_bar,
                                           sort=nxsave.load_settings().get('sort_synth_folder') or 'A to Z',
                                           on_sort=lambda v: _keep_setting('sort_synth_folder', v))
        self._folder_rows = []                # (each folder button's song: {name, path, bpm?})
        self.folder_bar.pack(fill='x', pady=(6, 0))
        self.folder_btns = []

        theme.watch_wrap(self, [self.hint, self.note, self.songs_hint, self.folder_hint])
        self.refresh_devices()
        self.show_songs()
        self.show_folder()
        self.after(200, self._drain)

    # -- where to play
    def refresh_devices(self):
        """The list: each USB (COM) port first, then the MIDI output devices."""
        self._targets = {(kind if port in kind else f'{port} ({kind})'): ('serial', port)
                         for port, kind in midi_out.serial_ports()}
        self._targets.update({f'MIDI: {name}': ('midi', i) for i, name in enumerate(midi_out.devices())})
        names = list(self._targets)
        self.device_box.configure(values=names)
        saved = nxsave.load_settings().get('stepper_device')
        if self.device.get() not in names:
            self.device.set(saved if saved in names else (names[0] if names else ''))
        if not names:
            self.note.configure(text='Nothing to play on: plug in your board, then press Refresh.'
                                if os.name == 'nt' else 'Stepper motors are for Windows for now.')

    def _play(self, events, what):
        target = self._targets.get(self.device.get())
        if not target:
            self.note.configure(text='Pick where to play first (plug in your board, then press Refresh).')
            return False
        if target[0] == 'serial':
            try:
                baud = int(self.baud.get())
            except ValueError:
                self.note.configure(text='Baud is a number, like 115200.')
                return False
            target = (*target, baud)
            events = midi_out.for_steppers(events)      # (the board: motors on channels 1-4, notes it plays cleanly)
        self.stop()
        settings = nxsave.load_settings()
        keep = {'stepper_device': self.device.get(), 'stepper_baud': target[2] if target[0] == 'serial' else
                settings.get('stepper_baud')}
        if any(settings.get(k) != v for k, v in keep.items()):
            nxsave.save_settings({**settings, **keep})
        self._stepper = midi_out.play_in_background(target, events, lambda err: self._inbox.put(err))
        self.note.configure(text=f'Playing {what} on {self.device.get()}'
                            + (' (starting in 2 seconds while the board restarts).' if target[0] == 'serial' else '.'))
        return True

    def stop(self):
        if self._stepper:
            self._stepper.set()
            self._stepper = None

    def _drain(self):
        try:
            while True:
                err = self._inbox.get_nowait()
                self.note.configure(text=f'Could not play: {err}' if err else 'Finished.')
        except queue.Empty:
            pass
        try:
            self.after(200, self._drain)
        except tk.TclError:
            pass

    # -- MIDI files
    @staticmethod
    def _parts():
        parts = nxsave.load_settings().get('synth_parts')
        return parts if isinstance(parts, dict) else {}

    def _part(self, path, data, ask=False):
        """The part to play: the one kept for this file, else picked when the file has several (kept then).
        Returns (part or None for all of them, chosen) or None when the picker was closed."""
        kept = self._parts().get(str(path))
        if kept is not None and not ask:
            return (None if kept == 'all' else tuple(kept)), True
        parts = control_client.midi_parts(data)
        pick = _tool('pick_one')
        if len(parts) < 2 or pick is None:
            return None, False
        choice = pick(self, 'Which part should play?', ['All parts'] + [label for _p, label in parts],
                      ['all'] + [list(p) for p, _l in parts])
        if choice is None:
            return None
        settings = nxsave.load_settings()
        nxsave.save_settings({**settings, 'synth_parts': {**self._parts(), str(path): choice}})
        return (None if choice == 'all' else tuple(choice)), True

    def play_path(self, path, ask_part=False):
        """Plays a MIDI file as written (its part kept or picked), or an Ocarina Hero song file. True when it started."""
        path = Path(path)
        if path.suffix.lower() == '.json':
            row = next((r for r in self.songs() if r['path'] == str(path)), {})
            return self.play_hero_song({'path': str(path), 'title': row.get('name') or path.stem,
                                        'bpm': row.get('bpm') or control_client.BPM})
        try:
            data = path.read_bytes()
            got = self._part(path, data, ask_part)
            if got is None:
                return False
            events = control_client.midi_events(data, got[0])
        except FileNotFoundError:
            self.note.configure(text=f'That file is gone: {path}. Right-click its button to delete it.')
            return False
        except (OSError, ValueError) as err:
            self.note.configure(text=f'Could not read that MIDI file: {err}')
            return False
        return self._play(events, self._name_of(path))

    def _name_of(self, path):
        for r in self.songs():
            if r['path'] == str(path):
                return r['name']
        return Path(path).stem

    def play_file(self, path=None):
        """Play a MIDI file...: picks one, plays it, and gives it a button under Your MIDI songs."""
        from tkinter import filedialog
        settings = nxsave.load_settings()
        path = path or filedialog.askopenfilename(parent=self, title='Play a MIDI file',
                                                  initialdir=settings.get('midi_folder') or None,
                                                  filetypes=[('MIDI files', '*.mid *.midi'), ('All files', '*.*')])
        if not path:
            return
        path = str(Path(path))
        if settings.get('midi_folder') != str(Path(path).parent):
            nxsave.save_settings({**settings, 'midi_folder': str(Path(path).parent)})
        if self.play_path(path):
            self.add_songs([{'name': Path(path).stem[:40], 'path': path}])

    # -- Your MIDI songs (kept in the settings)
    @staticmethod
    def songs():
        rows = nxsave.load_settings().get('synth_songs')
        return [r for r in rows if isinstance(r, dict) and r.get('name') and r.get('path')] \
            if isinstance(rows, list) else []

    def _keep(self, rows):
        nxsave.save_settings({**nxsave.load_settings(), 'synth_songs': rows})
        self.show_songs()

    def show_songs(self):
        for b in self.song_btns:
            b.destroy()
        rows = self.songs()
        self.song_btns = [theme.pill(self.songs_bar, r['name'], command=lambda p=r['path']: self.play_path(p),
                                     kind=1 + i % 3, canvas_bg=theme.PANEL) for i, r in enumerate(rows)]
        for b, r in zip(self.song_btns, rows):
            midi = not r['path'].lower().endswith('.json')       # (an Ocarina Hero song has one part)
            b.bind('<Button-3>', lambda e, row=r, midi=midi: self._menu(e, [('Rename...', lambda: self.rename(row))]
                   + ([('Choose part...', lambda: self.choose_part(row['path']))] if midi else [])
                   + [('Delete', lambda: self.delete(row))]))
        self.songs_tools.set_items([(b, r['name'], i) for i, (b, r) in enumerate(zip(self.song_btns, rows))])

    def add_songs(self, new):
        """Adds songs ({name, path, bpm?}) to Your MIDI songs, leaving out any already there (the same file).
        Returns how many were added."""
        known = {os.path.normcase(r['path']) for r in self.songs()}
        fresh = []
        for row in new:
            key = os.path.normcase(row['path'])
            if key not in known:
                known.add(key)
                fresh.append(row)
        if fresh:
            self._keep(self.songs() + fresh)
        return len(fresh)

    def add_folder(self):
        """Add all to my songs: every song in the song folder gets a button under Your MIDI songs (none twice)."""
        if not self._folder_rows:
            self.note.configure(text='Pick a song folder first.')
            return
        added = self.add_songs(self._folder_rows)
        there = len(self._folder_rows) - added
        self.note.configure(text=f'Added {added} song{"s" * (added != 1)} to Your MIDI songs'
                            + (f' ({there} {"was" if there == 1 else "were"} there already).' if there else '.'))

    def _menu(self, event, items):
        menu = tk.Menu(self, tearoff=0, background=theme.PANEL, foreground=theme.TEXT,
                       activebackground=theme.SELECT, activeforeground=theme.TEXT, borderwidth=0)
        for label, command in items:
            menu.add_command(label=label, command=command)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def rename(self, row):
        ask = _tool('ask_text')
        name = ask(self, 'Rename', 'A name for this song:', row['name']) if ask else None
        if name and name.strip():
            self._keep([{**r, 'name': name.strip()[:40]} if r['path'] == row['path'] else r for r in self.songs()])

    def choose_part(self, path):
        """Picks the part again for a file (the next plays use it)."""
        try:
            data = Path(path).read_bytes()
            got = self._part(path, data, ask=True)
        except (OSError, ValueError) as err:
            self.note.configure(text=f'Could not read that MIDI file: {err}')
            return
        if got and not got[1]:
            self.note.configure(text='That file has only one part.')
        elif got:
            self.note.configure(text=f'{Path(path).stem} plays ' + ('all its parts.' if got[0] is None else
                                                                    'the part you picked.'))

    def delete(self, row):
        self._keep([r for r in self.songs() if r['path'] != row['path']])
        self.note.configure(text=f'Deleted the button for "{row["name"]}" (the file is still there).')

    # -- the song folder
    def choose_folder(self):
        from tkinter import filedialog
        settings = nxsave.load_settings()
        folder = filedialog.askdirectory(parent=self, title='A folder of MIDI songs',
                                         initialdir=settings.get('synth_folder') or settings.get('midi_folder') or None)
        if folder:
            nxsave.save_settings({**settings, 'synth_folder': str(Path(folder))})
            self.show_folder()

    def show_folder(self):
        """A button for each MIDI file in the song folder (looked at again on Rescan)."""
        for b in self.folder_btns:
            b.destroy()
        self.folder_btns, self._folder_rows = [], []
        folder = nxsave.load_settings().get('synth_folder')
        self.folder_label.configure(text=folder or 'No folder picked yet')
        if not folder:
            self.folder_hint.configure(text='Pick a folder of MIDI files: each one gets a button. Right-click one to '
                                       'choose its part.')
            return
        if control_client.ocarina_hero_songs_dir(folder):      # (a copy of Ocarina Hero: its songs, not MIDI files)
            self._show_ocarina_hero(folder)
            return
        try:
            files = sorted((p for p in Path(folder).iterdir() if p.suffix.lower() in MIDI_TYPES and p.is_file()),
                           key=lambda p: p.name.lower())
        except OSError as err:
            self.folder_hint.configure(text=f'That folder could not be read: {err}')
            return
        shown = files[:FOLDER_MAX]
        self._folder_rows = [{'name': p.stem[:40], 'path': str(p), 'date': _date(p)} for p in shown]
        self.folder_hint.configure(text=f'{len(files)} MIDI file{"s" * (len(files) != 1)}'
                                   + (f' (the first {FOLDER_MAX} shown)' if len(files) > FOLDER_MAX else '')
                                   + '. Right-click one to choose its part.')
        self.folder_btns = [theme.pill(self.folder_bar, p.stem[:40], command=lambda p=p: self.play_path(p),
                                       kind=1 + i % 3, canvas_bg=theme.PANEL) for i, p in enumerate(shown)]
        self._folder_done()

    def _show_ocarina_hero(self, folder):
        """The song folder is a copy of Ocarina Hero: a button for each of its songs (played from its melody)."""
        try:
            songs = control_client.ocarina_hero_list(folder)
        except ValueError as err:
            self.folder_hint.configure(text=str(err))
            return
        shown = songs[:FOLDER_MAX]
        self._folder_rows = [{'name': s['title'][:40], 'path': s['path'], 'bpm': s['bpm'], 'date': _date(s['path']),
                              'find': s['title'] + ' ' + s['subtitle']} for s in shown]
        self.folder_hint.configure(text=f'{len(songs)} songs from your copy of Ocarina Hero'
                                   + (f' (the first {FOLDER_MAX} shown)' if len(songs) > FOLDER_MAX else '') + '.')
        self.folder_btns = [theme.pill(self.folder_bar, s['title'][:40], command=lambda s=s: self.play_hero_song(s),
                                       kind=1 + i % 3, canvas_bg=theme.PANEL) for i, s in enumerate(shown)]
        self._folder_done()

    def _folder_done(self):
        """The folder's buttons: right-click to add one to Your MIDI songs (and a MIDI file's part); search, sort."""
        for b, r in zip(self.folder_btns, self._folder_rows):
            items = [('Add to my songs', lambda r=r: self._add_one(r))]
            if not r['path'].lower().endswith('.json'):
                items.append(('Choose part...', lambda r=r: self.choose_part(r['path'])))
            b.bind('<Button-3>', lambda e, items=items: self._menu(e, items))
        if self.folder_btns:
            self.folder_find.pack(anchor='w', pady=(6, 0), before=self.folder_bar)
        else:
            self.folder_find.pack_forget()
        self.folder_find.set_items([(b, r.get('find') or r['name'], r['date'])
                                    for b, r in zip(self.folder_btns, self._folder_rows)])

    def _add_one(self, row):
        added = self.add_songs([{k: v for k, v in row.items() if k in ('name', 'path', 'bpm')}])
        self.note.configure(text=f'Added "{row["name"]}" to Your MIDI songs.' if added else
                            f'"{row["name"]}" is in Your MIDI songs already.')

    # -- ocarina songs
    def play_song(self):
        """One of the game's songs or your own ocarina songs, as MIDI notes (yours at their own BPM)."""
        pick = _tool('pick_one')
        rows = [(name, notes, None) for name, notes in control_client.SONGS]
        saved = nxsave.load_settings().get('ocarina_songs')
        rows += [(r['name'], r['notes'], r.get('bpm')) for r in (saved if isinstance(saved, list) else [])
                 if isinstance(r, dict) and r.get('name') and r.get('notes')]
        if pick is None:
            return
        row = pick(self, 'Play a song', [r[0] for r in rows], rows)
        if row is not None:
            self._play(control_client.notes_events(control_client.parse_notes(row[1]), row[2] or self.speed()), row[0])

    def play_ocarina_hero(self):
        """An Ocarina Hero song (searched in your copy of it), played from its own melody at its own BPM."""
        got = ask_ocarina_hero(self, [('Play', 'play'), ('Add to my songs', 'add')])
        if not got:
            return
        key, picked = got
        if key == 'play':
            picked = picked[:1]
        added = self.add_songs([{'name': s['title'][:40], 'path': s['path'], 'bpm': s['bpm']} for s in picked])
        if key == 'play':
            self.play_hero_song(picked[0])
        else:
            there = len(picked) - added
            self.note.configure(text=f'Added {added} song{"s" * (added != 1)} to Your MIDI songs'
                                + (f' ({there} {"was" if there == 1 else "were"} there already).' if there else '.'))

    def play_hero_song(self, song):
        try:
            _notes, melody = control_client.ocarina_hero_file(song['path'])
        except (OSError, ValueError, KeyError) as err:
            self.note.configure(text=f'Could not read that song: {err}')
            return False
        return self._play(control_client.melody_events(melody, song['bpm']), song['title'])

    def speed(self):
        try:
            return max(20, min(400, round(float(self.bpm.get()))))
        except ValueError:
            return control_client.BPM

    def play_own(self):
        try:
            notes = control_client.parse_notes(self.own_notes.get())
        except ValueError as err:
            self.note.configure(text=str(err))
            return
        self._play(control_client.notes_events(notes, self.speed()), 'your notes')
