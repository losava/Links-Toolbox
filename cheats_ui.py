"""The Cheats page: a Longshot control-bridge client. It reads status and asks the game to warp or
change age. It does not read or write guest memory."""
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk

import control_client
import nxsave
import theme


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
        theme.watch_wrap(self, [self.why, self.note, self.warp_hint])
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
            stop.wait(0.6)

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
                elif kind == 'warps':
                    self._show_warps(payload)
                elif kind == 'did':
                    if payload.get('ok'):
                        self.note.configure(text='Sent.')
                    else:
                        self.note.configure(text=payload.get('message') or payload.get('error') or 'The game refused that.')
        except queue.Empty:
            pass
        try:
            self.after(200, self._drain)
        except tk.TclError:
            pass

    def _show_status(self, reply):
        self._status = reply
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
        for b in [self.age_btn] + self.warp_btns:
            b.set_state(state)
