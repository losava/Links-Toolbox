"""Link's Tool Box: the mod loader and the save editor in one window.

    Home          the game, Play, and a short list of your mods
    My Mods       switch mods on and off, set their order, Save and play (mod_loader.pyw)
    GameBanana    browse Ocarina of Time mods and install one (gamebanana_ui.py)
    Save editor   every entry of a save by name, the Give buttons (save_editor.pyw)
    Settings      Folders, Look and Updates

Run:  python\\pythonw.exe save-editor\\toolbox.pyw      (or Link Toolbox.bat). The two still open on their own too.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# where a start-up failure is written: next to Link Toolbox.bat / .sh (the download's folder), else next to this file
LOG = os.path.join(HERE if any(os.path.isfile(os.path.join(HERE, n)) for n in ('Link Toolbox.bat', 'Link Toolbox.sh'))
                   else os.path.dirname(HERE), 'Link Toolbox error.log')


def log_error(text):
    """Adds a failure to Link Toolbox error.log (pythonw, or a double-clicked .sh, has no console to show it in) and
    prints it when there is a console. The log's path, or '' when it could not be written."""
    if sys.stderr:
        try:
            print(text, file=sys.stderr)
        except Exception:
            pass
    import platform
    import time
    head = f'--- {time.strftime("%Y-%m-%d %H:%M:%S")}  Python {platform.python_version()} ({sys.executable}), ' \
           f'{platform.platform()}\n'
    for path in (LOG, os.path.join(os.path.expanduser('~'), 'Link Toolbox error.log')):
        try:
            with open(path, 'a', encoding='utf-8') as f:
                f.write(head + text.rstrip() + '\n\n')
            return path
        except OSError:
            pass
    return ''


def show_crash(kind, exc, tb):
    """An error that stops the toolbox from starting: kept in the log and shown in a message box, so the window does
    not just vanish."""
    import traceback
    path = log_error(''.join(traceback.format_exception(kind, exc, tb)))
    try:
        import tkinter
        from tkinter import messagebox as mb
        r = tkinter.Tk()
        r.withdraw()
        mb.showerror("Link's Tool Box", "Link's Tool Box could not start:\n\n"
                     f'{kind.__name__}: {exc}\n\n' + (f'The details are in:\n{path}' if path else ''), parent=r)
        r.destroy()
    except Exception:
        pass


sys.excepthook = show_crash

import importlib.util  # noqa: E402
import tkinter as tk  # noqa: E402
from pathlib import Path  # noqa: E402
from tkinter import filedialog, messagebox, ttk  # noqa: E402

sys.path.insert(0, HERE)
import nxsave  # noqa: E402
import theme  # noqa: E402
import icons  # noqa: E402
import updater  # noqa: E402
import jpeg_win  # noqa: E402
from tkinter import colorchooser  # noqa: E402

BASE_TITLE = nxsave.APP_NAME
CREDIT = 'Cum_Dumpster'      # the watermark along the bottom of the window
# the sidebar: key, the label, the colour name (theme.TAB_COLORS)
NAV = (
    ('home', 'Home', 'Home'),
    ('mods', 'My Mods', 'My Mods'),
    ('banana', 'GameBanana', 'GameBanana'),
    ('saves', 'Save editor', 'Save editor'),
    ('cheats', 'Cheats & Song Player', 'Cheats'),
    ('synth', 'Synth Player', 'Synth Player'),
    ('settings', 'Settings', 'Settings'),
)


def load(name):
    """A .pyw module of this folder (import does not look at .pyw files). SourceFileLoader is used so a .pyw still
    loads where Python only treats .py as source (Linux)."""
    import importlib.machinery
    path = os.path.join(HERE, name + '.pyw')
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    loader.exec_module(module)
    return module


SUPPORT_URL = 'https://venmo.com/u/Losava'    # the Updates tab's "Support me" button: the author's Venmo (optional tips)
mod_loader = save_editor = None     # (loaded by main once the game's folder is known: they read it when loaded)


def ask_game_dir(root):
    """On a PC where the game is not where it usually is: ask once for its folder, kept in the settings."""
    messagebox.showinfo(BASE_TITLE, 'Where is the game?\n\nPick the folder that has Triforce.exe (or Longshot\'s longshot.exe) in it: '
                        'the game folder it built, with the romfs folder inside. For Longshot you can also pick the '
                        'folder its versions are built in (like Games\\Longshot\\rc): the newest one is used.', parent=root)
    while True:
        path = filedialog.askdirectory(parent=root, title='The game folder (with Triforce.exe or longshot.exe)', mustexist=True)
        if not path:
            return False
        if nxsave.resolve_game_dir(path):
            nxsave.save_settings({**nxsave.load_settings(), 'game_dir': os.path.normpath(path)})
            return True
        if not messagebox.askretrycancel(BASE_TITLE, f'{path}\n\nhas no Triforce.exe, longshot.exe or romfs folder.', parent=root):
            return False


def load_tools():
    global mod_loader, save_editor
    mod_loader = load('mod_loader')
    save_editor = load('save_editor')



class Toolbox:
    def __init__(self, root):
        self.root = root
        root.title(BASE_TITLE)
        root.geometry('1280x860')
        root.minsize(880, 620)
        self.titles = {}
        self.page = 'home'
        self.nav_mark = {}
        self.nav_buttons = {}
        self._page_job = None
        ttk.Label(root, text=f"{nxsave.APP_NAME}  ·  by {CREDIT}", foreground=theme.FAINT,
                  font=(theme.FAMILY, 8, 'italic')).pack(side='bottom', anchor='e', padx=10, pady=(0, 4))
        body = ttk.Frame(root)
        body.pack(fill='both', expand=True)
        self._build_sidebar(body)
        self.content = ttk.Frame(body)
        self.content.pack(side='left', fill='both', expand=True)
        self.content.rowconfigure(0, weight=1)
        self.content.columnconfigure(0, weight=1)

        self.mods = mod_loader.App(self.content, on_title=lambda t: self.set_title('mods', t),
                                   after_play=self.after_play)
        self.home = self.make_home()
        import gamebanana_ui
        self.banana = gamebanana_ui.Browser(self.content, self.mods)
        self.saves = save_editor.App(self.content, on_title=lambda t: self.set_title('saves', t),
                                     on_play=lambda: self.mods.play())
        import cheats_ui
        self.cheats = cheats_ui.Page(self.content, self.mods)
        import synth_ui
        self.synth = synth_ui.Page(self.content)
        self.settings = ttk.Frame(self.content)
        self.book = ttk.Notebook(self.settings)
        self.book.pack(fill='both', expand=True, padx=8, pady=8)
        self.folders = self.make_folders_tab()
        self.book.add(self.folders, text='Folders')
        self.look = self.make_look_tab()
        self.book.add(self.look, text='Look')
        self.updates = self.make_updates_tab()
        self.book.add(self.updates, text='Updates')
        theme.color_tabs(self.book, ['Folders', 'Look', 'Updates'])
        self.book.bind('<<NotebookTabChanged>>', lambda _e: self.on_settings_tab(), add='+')
        try:
            import dragdrop
            dragdrop.enable(root, self.dropped)
        except Exception:
            pass
        self.pages = {'home': self.home, 'mods': self.mods, 'banana': self.banana,
                      'saves': self.saves, 'cheats': self.cheats, 'synth': self.synth, 'settings': self.settings}
        self.mods.on_filled = self.refresh_home
        theme.color_nav(self.restyle_shell)
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.refresh_home()
        self._fit_window()
        self.show('home')
        self._launch_stamp = None
        self._launch_id = ''
        self._asked_launch = ''
        if '--selftest' not in sys.argv:
            self.root.after(2000, self._watch_launcher)
            self.root.after(2500, self._check_longshot_update)

    def _build_sidebar(self, body):
        side = ttk.Frame(body, style='Sidebar.TFrame', width=208)
        side.pack(side='left', fill='y')
        side.pack_propagate(False)
        self.sidebar = side
        self.sidebar_edge = tk.Frame(body, width=2, background=theme.GOLD)
        self.sidebar_edge.pack(side='left', fill='y')
        head = ttk.Frame(side, style='Sidebar.TFrame', padding=(14, 16, 14, 6))
        head.pack(fill='x')
        logo = self._logo_image()
        if logo is not None:
            ttk.Label(head, image=logo, style='Sidebar.TLabel').pack(anchor='w')
        ttk.Label(head, text="Link's Tool Box", style='SidebarTitle.TLabel').pack(anchor='w', pady=(8, 0))
        nav = ttk.Frame(side, style='Sidebar.TFrame', padding=(10, 10, 10, 8))
        nav.pack(fill='both', expand=True)
        side_bg = theme.sidebar_color()
        for i, (key, label, _color) in enumerate(NAV):
            # neighbouring pages get a slightly different resting colour, so the list is easier to scan
            fill = theme.mix(side_bg, theme.PANEL, 0.15) if i % 2 == 0 else theme.mix(side_bg, theme.HOVER, 0.65)
            btn = theme.PillButton(nav, text=label, command=lambda k=key: self.show(k), fill=fill,
                                  canvas_bg=side_bg)
            btn.pack(fill='x', pady=3)
            self.nav_buttons[key] = btn
        foot = ttk.Frame(side, style='Sidebar.TFrame', padding=(14, 8, 14, 16))
        foot.pack(fill='x', side='bottom')
        self.foot_game = ttk.Label(foot, text='', style='Sidebar.TLabel')
        self.foot_game.pack(anchor='w')
        self.foot_ver = ttk.Label(foot, text='', style='SidebarMuted.TLabel', wraplength=176, justify='left')
        self.foot_ver.pack(anchor='w', pady=(2, 0))

    def _logo_image(self):
        """The toolbox's own icon, small, for the sidebar. None when it cannot be drawn."""
        try:
            import icons
            path = icons.PNG
            if not path.is_file():
                photo = getattr(self.root, '_icon_photo', None)
                if photo is None:
                    return None
                self._logo = photo.subsample(max(1, photo.width() // 40), max(1, photo.height() // 40))
                return self._logo
            img = tk.PhotoImage(master=self.root, file=str(path))
            factor = max(1, img.width() // 40)
            self._logo = img.subsample(factor, factor)
            return self._logo
        except (tk.TclError, OSError, AttributeError):
            return None

    def _game_lines(self):
        """('Ocarina of Time', 'Longshot · nightly-…') for the sidebar and the Home banner."""
        game = nxsave.game_dir()
        if not game.exists():
            return 'Ocarina of Time', 'No game found'
        app = nxsave.app_of(game)
        if app == 'Game files':
            app = 'Game folder'
        try:
            ver = nxsave.build_version(game) or ''
        except Exception:
            ver = ''
        return 'Ocarina of Time', app + (f' · {ver}' if ver else '')

    def make_home(self):
        page = ttk.Frame(self.content)
        banner = tk.Frame(page, background=theme.GOLD)
        banner.pack(fill='x', padx=16, pady=(16, 0))
        self.banner_edge = banner
        inner = ttk.Frame(banner, style='Banner.TFrame', padding=(16, 14))
        inner.pack(fill='x', padx=1, pady=1)
        text = ttk.Frame(inner, style='Banner.TFrame')
        text.pack(fill='x')
        self.banner_title = ttk.Label(text, text='Ocarina of Time', style='BannerTitle.TLabel')
        self.banner_title.pack(anchor='w')
        self.banner_sub = ttk.Label(text, text='', style='BannerSub.TLabel')
        self.banner_sub.pack(anchor='w', pady=(2, 0))
        actions = theme.FlowBar(inner, style='Banner.TFrame')
        actions.pack(fill='x', pady=(10, 0))
        self.home_play = theme.pill(actions, 'Play', command=self.home_play_go, canvas_bg=theme.PANEL)
        self.home_cheats = theme.pill(actions, 'Start with cheats connection', command=self.home_cheats_go, kind=1,
                                      canvas_bg=theme.PANEL)
        self.launch_btn = theme.pill(actions, 'Open Longshot Launcher', command=self.open_longshot_launcher,
                                    kind=2, canvas_bg=theme.PANEL)
        self.switch_btn = theme.pill(actions, 'Switch game version', command=self.pick_game_version,
                                    kind=3, canvas_bg=theme.PANEL)
        self.home_play.bind('<Button-1>', lambda _e: self.home_play_why(), add='+')
        self.launch_hint = ttk.Label(page, text='', foreground=theme.MUTED, wraplength=720, justify='left')
        self.launch_hint.pack(anchor='w', padx=18, pady=(4, 0))
        self.follow_launcher = tk.BooleanVar(value=nxsave.load_settings().get('follow_launcher', True) != 'off')
        ttk.Checkbutton(page, text='Switch to the build picked in the Longshot Launcher',
                        variable=self.follow_launcher, command=self._save_follow_launcher).pack(
            anchor='w', padx=18)
        self.update_row = theme.FlowBar(page)
        self.update_note = ttk.Label(self.update_row, text='', foreground=theme.GOLD)
        theme.pill(self.update_row, 'Open Longshot Launcher', command=self.open_longshot_launcher)
        self.home_why = ttk.Label(page, text='', foreground=theme.MUTED, wraplength=720, justify='left')
        self.home_why.pack(anchor='w', padx=18, pady=(4, 0))

        cards = ttk.Frame(page)
        cards.pack(fill='x', padx=16, pady=(14, 0))
        self.stat_labels = {}
        self._home_cards = []
        for key, title in (('installed', 'Installed mods'), ('enabled', 'Turned on'), ('conflict', 'With conflicts')):
            shell = theme.RoundCard(cards, radius=16)
            self._home_cards.append(shell)
            ttk.Label(shell.inner, text=title, style='CardMuted.TLabel').pack(anchor='w')
            num = ttk.Label(shell.inner, text='0', style='CardValue.TLabel')
            num.pack(anchor='w')
            self.stat_labels[key] = num

        def reflow_cards(event):
            cols = 1 if event.width < 560 else 3
            for i, shell in enumerate(self._home_cards):
                shell.grid(row=i // cols, column=i % cols, sticky='nsew', padx=4, pady=4)
            for c in range(3):
                cards.columnconfigure(c, weight=1 if c < cols else 0)
        cards.bind('<Configure>', reflow_cards)

        ttk.Label(page, text='Your mods', font=(theme.FAMILY, 11, 'bold')).pack(anchor='w', padx=16, pady=(16, 4))
        ttk.Label(page, text='Click On to turn a mod on or off. Press Save on My Mods to keep it.',
                  foreground=theme.MUTED).pack(anchor='w', padx=16)
        listf = ttk.Frame(page, padding=(16, 6, 16, 12))
        listf.pack(fill='both', expand=True)
        self.home_tree = ttk.Treeview(listf, columns=('on', 'name'), show='headings', selectmode='browse')
        self.home_tree.heading('on', text='On')
        self.home_tree.heading('name', text='Mod')
        self.home_tree.column('on', width=64, stretch=False, anchor='center')
        self.home_tree.column('name', width=320, stretch=True, anchor='w')
        sb = ttk.Scrollbar(listf, command=self.home_tree.yview)
        self.home_tree.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        self.home_tree.pack(side='left', fill='both', expand=True)
        self.home_tree.tag_configure('off', foreground=theme.DIM)
        self.home_tree.tag_configure('clash', foreground=theme.ERROR)
        self.home_tree.bind('<Button-1>', self.home_click)
        self.home_tree.bind('<space>', lambda _e: self.home_toggle_selected())
        theme.attach_wheel(self.home_tree, lambda steps: self.home_tree.yview_scroll(steps, 'units'))
        return page

    def home_play_go(self):
        """Play, the same path as Save and play (it saves first, including a Longshot profile)."""
        if self.mods.play_btn.instate(['disabled']):
            return
        self.mods.play()

    def home_cheats_go(self):
        """The Cheats page's Start with cheats connection, from Home: unsaved mod changes saved first, as Play does."""
        if self.home_cheats.instate(['disabled']):
            return
        if self.mods.dirty and not self.mods.save():
            return
        self.show('cheats')
        self.cheats.start_with_cheats()

    def home_play_why(self):
        if self.home_play.instate(['disabled']):
            self.mods.why_greyed(self.mods.play_btn)

    def _save_follow_launcher(self):
        nxsave.save_settings({**nxsave.load_settings(),
                              'follow_launcher': True if self.follow_launcher.get() else 'off'})

    def _launch_state(self):
        """(enabled, reason) for the build the toolbox is using now."""
        import longshot_launch
        import code_mods
        game = nxsave.game_dir()
        return longshot_launch.launcher_choice(game, code_mods.launcher_exe() is not None,
                                               nxsave.launcher_version_of(game) is not None)

    def _refresh_launch(self):
        if not getattr(self, 'launch_btn', None):
            return
        enabled, why = self._launch_state()
        self.launch_btn.set_state('normal' if enabled else 'disabled')
        self.launch_hint.configure(text='' if enabled else why)

    def open_longshot_launcher(self):
        """Opens the Longshot Launcher. It does not start the game."""
        enabled, why = self._launch_state()
        if not enabled:
            self.launch_hint.configure(text=why)
            return
        import code_mods
        import subprocess
        exe = code_mods.launcher_exe()
        if not exe:
            return
        subprocess.Popen([str(exe)], cwd=str(exe.parent))

    def toast(self, text):
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.configure(background=theme.GOLD)
        frm = ttk.Frame(win, padding=(14, 10))
        frm.pack(padx=1, pady=1)
        ttk.Label(frm, text=text, font=(theme.FAMILY, 10, 'bold')).pack()
        theme.center(win, self.root)
        win.after(2200, win.destroy)

    def _unsaved(self):
        slot = getattr(self.saves, 'slot', None)
        return bool(self.mods.dirty or (slot and slot.dirty))

    def switch_game(self, path, app, note):
        """The same switch as Settings, Folders, Apply: remember the game and open the toolbox again."""
        import busy
        path = os.path.normpath(str(path))
        if os.path.normcase(path) == os.path.normcase(str(nxsave.game_dir())) and app == nxsave.app_of():
            return False
        if busy.jobs:
            return False
        if self._unsaved() and not (self.mods.may_close() and self.saves.may_close()):
            return False
        nxsave.save_settings({**nxsave.load_settings(), 'game_dir': path,
                              'game_app': '' if app in ('', 'Game files') else app,
                              'mods_dir': '', 'save_dir': ''})
        self.toast(note)
        self.root.after(1400, self.reopen)
        return True

    def pick_game_version(self):
        """A short list of Games found. Apply uses the same switch as the Folders tab."""
        found = nxsave.all_game_dirs()
        if not found:
            messagebox.showinfo(BASE_TITLE, 'No game was found.', parent=self.root)
            return
        win = tk.Toplevel(self.root)
        win.title('Switch game version')
        win.transient(self.root)
        frm = ttk.Frame(win, padding=16)
        frm.pack(fill='both', expand=True)
        ttk.Label(frm, text='Which game should the toolbox use?', font=(theme.FAMILY, 11, 'bold')).pack(anchor='w')
        pick = tk.IntVar(value=0)
        here = os.path.normcase(str(nxsave.game_dir()))
        for i, (app, path) in enumerate(found):
            if os.path.normcase(str(path)) == here:
                pick.set(i)
            ttk.Radiobutton(frm, text=f'{app}  —  {path}', value=i, variable=pick).pack(anchor='w', pady=2)
        bar = ttk.Frame(frm)
        bar.pack(fill='x', pady=(12, 0))

        def ok():
            app, path = found[pick.get()]
            win.destroy()
            name = nxsave.build_version(path) or app
            self.switch_game(path, app, f'Switched to {name}')
        theme.PillButton(bar, text='Cancel', command=win.destroy).pack(side='right')
        theme.PillButton(bar, text='Use this game', primary=True, command=ok).pack(side='right', padx=(0, 8))
        theme.center(win, self.root)
        win.grab_set()

    def _watch_launcher(self):
        import queue
        import threading
        import longshot_launch
        box = queue.Queue()

        def work():
            try:
                box.put(longshot_launch.snapshot(nxsave.launcher_home()))
            except Exception as err:
                box.put({'error': str(err)})
        threading.Thread(target=work, daemon=True).start()

        def ready():
            try:
                snap = box.get_nowait()
            except queue.Empty:
                self.root.after(300, ready)
                return
            if 'error' not in snap:
                self._apply_launcher_snapshot(snap)
            self.root.after(4000, self._watch_launcher)
        self.root.after(300, ready)

    def _apply_launcher_snapshot(self, snap):
        import busy
        import longshot_launch
        self.fill_found()
        try:
            self.mods.fill_games()
        except Exception:
            pass
        selected = snap.get('selected')
        stamp = snap.get('stamp')
        new_id = (selected or {}).get('id') or ''
        changed = longshot_launch.selection_changed(self._launch_id, new_id, self._launch_stamp, stamp)
        self._launch_stamp = stamp
        if not changed:
            if new_id:
                self._launch_id = new_id
            return
        folder = selected.get('folder')
        name = selected.get('name') or selected.get('version') or 'that build'
        action, _why = longshot_launch.should_switch(
            nxsave.game_dir(), folder, busy.jobs, self._unsaved(), self._asked_launch, new_id,
            follow=self.follow_launcher.get())
        self._launch_id = new_id
        if action == 'ask':
            self._asked_launch = new_id
            if not messagebox.askyesno('Longshot Launcher', f'The Longshot Launcher is now on {name}.\n\n'
                                       'Switch the toolbox to it? Changes you have not saved will be asked about.',
                                       parent=self.root):
                return
            action = 'switch'
        if action == 'switch':
            self._asked_launch = ''
            self.switch_game(folder, 'Longshot', f'Switched to {name} (picked in Longshot Launcher)')

    def _check_longshot_update(self):
        import threading
        import longshot_launch
        day = __import__('time').strftime('%Y-%m-%d')
        if nxsave.load_settings().get('longshot_update_day') == day:
            return
        nxsave.save_settings({**nxsave.load_settings(), 'longshot_update_day': day})
        home = nxsave.launcher_home()

        def work():
            version, channel = '', 'stable'
            for path in longshot_launch.version_release_files(home):
                version, channel = longshot_launch.installed_release(longshot_launch.read_json(path))
                if version:
                    break
            if not version:
                return None
            import json
            import urllib.request
            try:
                req = urllib.request.Request(longshot_launch.RELEASES_URL, headers={'User-Agent': "Link's Tool Box"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    raw = json.loads(r.read().decode('utf-8-sig'))
            except Exception:
                return None
            return longshot_launch.newer_release(version, channel, longshot_launch.parse_remote_releases(raw))

        def done():
            try:
                rel = box.get_nowait()
            except __import__('queue').Empty:
                self.root.after(400, done)
                return
            if rel:
                self.update_note.configure(text=f"A newer Longshot is out ({rel['tag']}). The launcher can update it.")
                self.update_row.pack(fill='x', padx=18, pady=(4, 0), before=self.home_why)
        box = __import__('queue').Queue()
        threading.Thread(target=lambda: box.put(work()), daemon=True).start()
        self.root.after(400, done)

    def home_click(self, event):
        if self.home_tree.identify_region(event.x, event.y) != 'cell':
            return
        if self.home_tree.identify_column(event.x) != '#1':
            return
        row = self.home_tree.identify_row(event.y)
        if row:
            self.home_tree.selection_set(row)
            self.mods.toggle(int(row))
            return 'break'

    def home_toggle_selected(self):
        sel = self.home_tree.selection()
        if sel:
            self.mods.toggle(int(sel[0]))

    def refresh_home(self):
        """The banner, the three counts and the short list, from the mod list as it is now."""
        try:
            title, sub = self._game_lines()
            self.banner_title.configure(text=title)
            self.banner_sub.configure(text=sub)
            self.foot_game.configure(text=title)
            self.foot_ver.configure(text=sub)
        except (tk.TclError, AttributeError):
            return
        mods = self.mods.mods
        on = sum(m.on and m.loads for m in mods)
        self.stat_labels['installed'].configure(text=str(len(mods)))
        self.stat_labels['enabled'].configure(text=str(on))
        self.stat_labels['conflict'].configure(text=str(self.mods.problems))
        self.home_tree.delete(*self.home_tree.get_children())
        notes = getattr(self.mods, 'clash_rows', ())
        for i, m in enumerate(mods):
            active = m.on and m.loads
            tag = 'off' if not active else ('clash' if i in notes else '')
            self.home_tree.insert('', 'end', iid=str(i), tags=(tag,) if tag else (),
                                  values=('On' if active else 'Off', m.name))
        disabled = self.mods.play_btn.instate(['disabled'])
        self.home_play.configure(state='disabled' if disabled else 'normal',
                                 style='TButton' if disabled else 'Gold.TButton')
        why = ''
        if disabled and getattr(self.mods, 'build_why', None):
            why = 'The game needs building first. Open My Mods and press Build game. Play stays here for after that.'
        elif disabled and nxsave.blocking_game():
            why = 'The game is running. Close it before Play, or tick Save while the game runs on My Mods.'
        self.home_why.configure(text=why)
        try:                # (Longshot Launcher builds only, and not when Play can't start the game either)
            self.cheats.refresh_availability()
            self.home_cheats.set_state('disabled' if disabled or self.cheats.start_btn.instate(['disabled'])
                                       else 'normal')
        except (tk.TclError, AttributeError):
            pass
        self._refresh_launch()

    def _fit_window(self):
        """Open large enough that each page's buttons fit, and never larger than the screen."""
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        margin_w, margin_h = 48, 80
        w = h = 0
        for frame in self.pages.values():
            frame.grid(row=0, column=0, sticky='nsew')
            self.root.update_idletasks()
            w = max(w, frame.winfo_reqwidth() + 240)
            h = max(h, frame.winfo_reqheight() + 48)
            frame.grid_remove()
        w = min(max(w, 1100), max(800, sw - margin_w))
        h = min(max(h, 760), max(560, sh - margin_h))
        self.root.geometry(f'{w}x{h}')
        self.root.minsize(min(860, max(640, sw - margin_w)), min(600, max(480, sh - margin_h)))

    def show(self, name):
        """Show one page. The others are taken off the screen (not merely covered), then the window is painted
        before any slow work, so the previous page does not stay drawn on top."""
        if name not in getattr(self, 'pages', {}):
            return
        nxt = self.pages[name]
        for key, frame in self.pages.items():
            if key != name and frame.winfo_ismapped():
                frame.grid_remove()
        self.page = name
        if not nxt.winfo_ismapped():
            nxt.grid(row=0, column=0, sticky='nsew')
        self.paint_nav()
        self.apply_window_title()
        try:
            self.content.update_idletasks()
            self.root.update_idletasks()
        except tk.TclError:
            pass
        self._defer_page_work(name)

    def _defer_page_work(self, name):
        if self._page_job is not None:
            try:
                self.root.after_cancel(self._page_job)
            except tk.TclError:
                pass
            self._page_job = None

        def work(n=name):
            self._page_job = None
            if self.page != n:
                return
            if n in ('home', 'mods'):
                self.mods.fill()
            elif n == 'banana':
                self.banana.on_show()
            elif n == 'cheats':
                self.cheats.refresh_availability()
        try:
            self._page_job = self.root.after_idle(work)
        except tk.TclError:
            pass

    def paint_nav(self):
        if not self.nav_buttons:
            return
        side = theme.sidebar_color()
        try:
            updates = self.book.tab(self.updates, 'text')
        except (tk.TclError, AttributeError):
            updates = ''
        self.nav_mark['settings'] = 'new' in updates.lower()
        for i, (key, label, _color) in enumerate(NAV):
            btn = self.nav_buttons[key]
            on = self.page == key
            text = ('* ' if self.nav_mark.get(key) and key != 'settings' else '') + label
            if key == 'settings' and self.nav_mark.get('settings'):
                text = label + '  ·  new'
            btn['text'] = text
            btn._canvas_bg = side
            btn._fill = theme.mix(side, theme.PANEL, 0.15) if i % 2 == 0 else theme.mix(side, theme.HOVER, 0.65)
            btn.set_selected(on)

    def restyle_shell(self):
        """New colours (the Look page) on the sidebar, Home and GameBanana."""
        try:
            self.sidebar_edge.configure(background=theme.GOLD)
            self.banner_edge.configure(background=theme.GOLD)
            self.home_tree.tag_configure('off', foreground=theme.DIM)
            self.home_tree.tag_configure('clash', foreground=theme.ERROR)
        except (tk.TclError, AttributeError):
            pass
        self.paint_nav()
        if getattr(self, 'banana', None) is not None:
            self.banana.restyle()
        if getattr(self, 'mods', None) is not None:
            self.mods.restyle()

    def apply_window_title(self):
        if self.page in ('home', 'mods'):
            text = self.titles.get('mods', 'Mod loader')
        elif self.page == 'saves':
            text = self.titles.get('saves', 'Save editor')
        elif self.page == 'banana':
            text = 'GameBanana'
        elif self.page == 'cheats':
            text = 'Cheats & Song Player'
        elif self.page == 'synth':
            text = 'Synth Player'
        elif self.page == 'settings':
            try:
                text = self.book.tab(self.book.select(), 'text')
            except tk.TclError:
                text = 'Settings'
        else:
            text = self.page
        dirty = text.startswith('* ')
        shown = text[2:] if dirty else text
        self.root.title(f'* {BASE_TITLE} - {shown}' if dirty else f'{BASE_TITLE} - {shown}')

    def on_settings_tab(self):
        if self.page == 'settings':
            self.apply_window_title()

    # -- the Folders tab: where the mods and the saves are, when not the usual places
    def make_folders_tab(self):
        outer, tab = theme.scroll_frame(self.book)
        settings = nxsave.load_settings()
        self.game_var = tk.StringVar(value=settings.get('game_dir', ''))
        self.mods_var = tk.StringVar(value=settings.get('mods_dir', ''))
        self.save_var = tk.StringVar(value=settings.get('save_dir', ''))
        self.game_at_start = nxsave.game_dir()
        rows = (('Game folder', self.game_var, self.found_game(),
                 'The folder with Triforce.exe or longshot.exe and romfs, or Longshot\'s folder of versions (like rc). '
                 'Used once the toolbox is opened again.'),
                ('Mods folder', self.mods_var, mod_loader.DEFAULT_MODS,
                 'The folder of mod folders the Mods tab lists and switches on and off.'),
                ('Saves folder', self.save_var, nxsave.default_saves(),
                 "A save's own folder (the one with slot_01, slot_02...), or a folder of those: the latest is used."))
        wrapped = []

        def remember_wrap(label):
            label.configure(wraplength=640)
            wrapped.append(label)
            return label

        def fit_wrap(event):
            if event.width < 80:
                return
            width = max(160, event.width - 28)
            for label in wrapped:
                try:
                    label.configure(wraplength=width)
                except tk.TclError:
                    pass
        tab.bind('<Configure>', fit_wrap, add='+')

        games, body = theme.section(tab, 'Games found')
        games.pack(fill='x')
        self.found_var = tk.StringVar()
        box = self.found_box = ttk.Combobox(body, textvariable=self.found_var, state='readonly')
        box.pack(fill='x')
        box.bind('<<ComboboxSelected>>', lambda _e: self.pick_found(box.current()))
        found_bar = theme.FlowBar(body, style='Card.TFrame')
        found_bar.pack(fill='x', pady=(8, 0))
        theme.pill(found_bar, 'Find games', command=self.find_games, canvas_bg=theme.PANEL)
        self.forget_btn = theme.pill(found_bar, 'Forget', command=self.forget_found, kind=3,
                                    state='disabled', canvas_bg=theme.PANEL)
        self.fill_found()
        now = os.path.normcase(str(self.game_at_start.resolve())) if self.game_at_start.exists() else ''
        self.app_at_start = nxsave.app_of(self.game_at_start)
        self.picked_app = settings.get('game_app', '')
        for i, (app, path) in enumerate(self.found):
            if os.path.normcase(str(path.resolve())) == now and app == self.app_at_start:
                box.current(i)
        hint = ('Pick one to play that game: the Game folder below is set to it, and its mods and saves are used.'
                if len(self.found) > 1 else 'Only one game folder was found. Another one can be picked below.')
        remember_wrap(ttk.Label(body, text=f'{hint}  (In use now: {nxsave.app_of(self.game_at_start)}.)',
                                style='CardMuted.TLabel', justify='left')).pack(anchor='w', pady=(8, 0))

        paths, path_body = theme.section(tab, 'Folders')
        paths.pack(fill='x', pady=(12, 0))
        for label, var, default, hint in rows:
            ttk.Label(path_body, text=label, style='CardTitle.TLabel').pack(anchor='w', pady=(8, 0))
            ttk.Entry(path_body, textvariable=var).pack(fill='x', pady=(4, 0))
            row = theme.FlowBar(path_body, style='Card.TFrame')
            row.pack(fill='x', pady=(6, 0))
            theme.pill(row, 'Browse...', command=lambda v=var, d=default: self.browse(v, d), kind=1,
                      canvas_bg=theme.PANEL)
            theme.pill(row, 'Default', command=lambda v=var: v.set(''), kind=2, canvas_bg=theme.PANEL)
            remember_wrap(ttk.Label(path_body, text=f'{hint}\nEmpty: the default, {default}',
                                    style='CardMuted.TLabel', justify='left')).pack(anchor='w', pady=(4, 0))
        self.keep_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(path_body, text='Keep the game, mods and saves folders I fill in here as choices (in Games '
                        'found, and in the Mods and Save editor Game lists)', variable=self.keep_var).pack(
            anchor='w', pady=(12, 0))

        kept, self.kept_box = theme.section(tab, 'Kept choices')
        kept.pack(fill='x', pady=(12, 0))
        self.kept_box.columnconfigure(1, weight=1)
        self.fill_kept()

        builds, lb = theme.section(tab, 'Builds (Triforce, Longshot, NX2navi, any app)')
        builds.pack(fill='x', pady=(12, 0))
        self.carry_var = tk.BooleanVar(value=nxsave.load_settings().get('carry_mods') is True)
        ttk.Checkbutton(lb, text='Bring my mods to new builds without asking (when the toolbox finds a newer build of '
                        'the app you use, it copies the mods across and switches to it)', variable=self.carry_var,
                        command=lambda: nxsave.save_settings({**nxsave.load_settings(),
                                                              'carry_mods': True if self.carry_var.get() else 'off'})
                        ).pack(anchor='w')
        ttk.Label(lb, text='Shared mods folder', style='CardTitle.TLabel').pack(anchor='w', pady=(10, 0))
        self.shared_label = remember_wrap(ttk.Label(lb, text='', style='CardMuted.TLabel', justify='left'))
        self.shared_label.pack(anchor='w', pady=(2, 0))
        share_mods = theme.FlowBar(lb, style='Card.TFrame')
        share_mods.pack(fill='x', pady=(6, 0))
        self.share_btn = theme.pill(share_mods, 'Use one shared mods folder...', command=self.share_mods,
                                   canvas_bg=theme.PANEL)
        self.unshare_btn = theme.pill(share_mods, 'Stop sharing', command=self.unshare_mods, kind=3,
                                     canvas_bg=theme.PANEL)
        ttk.Label(lb, text='Shared saves', style='CardTitle.TLabel').pack(anchor='w', pady=(12, 0))
        self.saves_label = remember_wrap(ttk.Label(lb, text='', style='CardMuted.TLabel', justify='left'))
        self.saves_label.pack(anchor='w', pady=(2, 0))
        share_saves = theme.FlowBar(lb, style='Card.TFrame')
        share_saves.pack(fill='x', pady=(6, 0))
        self.share_saves_btn = theme.pill(share_saves, 'Use one shared saves folder...', command=self.share_saves,
                                         kind=1, canvas_bg=theme.PANEL)
        self.unshare_saves_btn = theme.pill(share_saves, 'Stop sharing', command=self.unshare_saves, kind=3,
                                           canvas_bg=theme.PANEL)
        self.show_shared()

        remember_wrap(ttk.Label(
            tab, text='Triforce and Longshot only load mods from the mods folder in the game folder '
            f'({mod_loader.DEFAULT_MODS}). Mods kept anywhere else can be switched here but '
            'the game will not see them, unless that folder is next to another game program '
            '(then Save and play starts that one).',
            foreground=theme.WARN, justify='left')).pack(anchor='w', pady=(16, 0))
        bar = theme.FlowBar(tab)
        bar.pack(fill='x', pady=(14, 4))
        self.folders_status = ttk.Label(bar, text='', foreground=theme.SOFT)
        theme.pill(bar, 'Apply', command=self.apply_folders)
        return outer

    # -- the Look tab: the theme, the accent colour and each tab's colour
    # -- the Updates tab: this copy's version, the newest on GitHub, and updating to it
    def make_updates_tab(self):
        import queue
        outer, tab = theme.scroll_frame(self.book)
        kind = 'development copy'
        if os.name == 'nt' and not (updater.APP / '.git').exists():
            try:
                import install
                kind = 'installed app' if install.is_installed_copy() else 'portable'
            except Exception:
                kind = 'portable'
        elif os.name != 'nt':
            kind = 'Linux'
        card, body = theme.section(tab, f'{nxsave.APP_NAME} {nxsave.VERSION}')
        card.pack(fill='x')
        ttk.Label(body, text=kind, style='CardMuted.TLabel').pack(anchor='w')
        self.update_status = ttk.Label(body, text='Not checked yet.', style='CardMuted.TLabel', justify='left')
        self.update_status.pack(anchor='w', pady=(6, 0))
        bar = theme.FlowBar(body, style='Card.TFrame')
        bar.pack(fill='x', pady=(10, 0))
        self.check_btn = theme.pill(bar, 'Check for updates', command=self.check_updates, canvas_bg=theme.PANEL)
        self.update_btn = theme.pill(bar, 'Update now', command=self.update_now, kind=1, state='disabled',
                                    canvas_bg=theme.PANEL)
        theme.pill(bar, 'Release page', command=lambda: __import__('webbrowser').open(
            self.newest.get('page') or f'https://github.com/{updater.REPO}/releases'), kind=2, canvas_bg=theme.PANEL)
        theme.pill(bar, 'Support me (Venmo)', command=lambda: __import__('webbrowser').open(SUPPORT_URL), kind=3,
                  canvas_bg=theme.PANEL)
        self.auto_check = tk.BooleanVar(value=nxsave.load_settings().get('check_updates', True))
        ttk.Checkbutton(body, text='Check for updates when the toolbox opens', variable=self.auto_check,
                        command=lambda: nxsave.save_settings({**nxsave.load_settings(),
                                                              'check_updates': self.auto_check.get() or 'off'})).pack(
            anchor='w', pady=(10, 0))
        self.update_bar = ttk.Progressbar(body, mode='determinate', maximum=100)
        self.update_bar.pack(fill='x', pady=(12, 0))
        self.update_bar.pack_forget()
        ttk.Label(tab, text='What\'s new', font=(theme.FAMILY, 10, 'bold')).pack(anchor='w', pady=(14, 4))
        self.update_notes = tk.Text(tab, height=14, wrap='word', relief='flat', padx=8, pady=6, font=theme.FONT)
        self.update_notes.pack(fill='x')
        self.update_notes.insert('1.0', 'The newest release\'s notes show here once checked.')
        self.update_notes.configure(state='disabled')
        why = updater.can_update()
        note = ttk.Label(tab, text=why or 'Update now downloads the Windows download from GitHub, closes the toolbox, '
                         'puts the new version in and opens it again. Your settings, backups, names lists and icon '
                         'are kept.', foreground=theme.MUTED, justify='left', wraplength=640)
        note.pack(anchor='w', pady=(10, 0))
        mine = False
        if os.name == 'nt':
            try:
                import install
                mine = install.is_installed_copy()
            except Exception:
                pass
        row = theme.FlowBar(tab)
        row.pack(fill='x', pady=(14, 0))
        if mine or kind != 'portable':
            theme.pill(row, f'Uninstall {nxsave.APP_NAME} (this app)...', command=self.uninstall, kind=3,
                      state='normal' if mine else 'disabled')
            detail = (f"Removes only the {nxsave.APP_NAME} app: its folder, shortcuts and Windows Settings > "
                      'Apps entry. The game, your game saves and your mods are not touched. It asks first.') \
                if mine else 'Uninstalling is for the installed app.'
        else:
            theme.pill(row, 'Install as an app (recommended)...', command=self.install_app, kind=1)
            detail = (f"This is the portable {nxsave.APP_NAME}. It updates here too, but a new download starts "
                      'from scratch. Installed, it stays in one place and keeps your settings (game, folders, shared '
                      'builds, look) through every update. Your settings and backups from this copy come along. To '
                      'remove the portable copy, delete its folder.')
        detail_label = ttk.Label(tab, text=detail, foreground=theme.MUTED, justify='left', wraplength=640)
        detail_label.pack(anchor='w', pady=(8, 0))

        def fit_notes(event):
            if event.width < 80:
                return
            width = max(160, event.width - 24)
            for label in (self.update_status, note, detail_label):
                try:
                    label.configure(wraplength=width)
                except tk.TclError:
                    pass
        tab.bind('<Configure>', fit_notes, add='+')
        self.newest = {}
        self.update_q = queue.Queue()
        self.root.after(200, self.poll_updates)
        return outer

    def check_updates(self, quiet=False):
        """Asks GitHub for the newest release (on another thread: the window stays usable)."""
        import threading
        self.check_btn['state'] = 'disabled'
        if not quiet:
            self.update_status['text'] = 'Checking GitHub...'

        def work():
            try:
                self.update_q.put(('latest', (updater.latest(), quiet)))
            except Exception as err:      # (offline, GitHub down...)
                self.update_q.put(('error', (str(err), quiet)))
        threading.Thread(target=work, daemon=True).start()

    def poll_updates(self):
        try:
            while True:
                what, (arg, quiet) = self.update_q.get_nowait()
                self.check_btn['state'] = 'normal'
                if what == 'error':
                    if not quiet:
                        self.update_status['text'] = f'Could not reach GitHub: {arg}'
                elif what == 'latest':
                    self.show_latest(arg)
                elif what == 'progress':
                    self.update_bar['value'] = arg
        except Exception:
            pass
        self.root.after(200, self.poll_updates)

    def show_latest(self, rel):
        self.newest = rel
        self.update_notes.configure(state='normal')
        self.update_notes.delete('1.0', 'end')
        import re
        notes = re.sub(r'\*\*|`|^#+\s*', '', rel['notes'], flags=re.M)          # (GitHub's formatting marks)
        notes = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', notes).replace('\r', '')  # ([text](link) -> text)
        notes = re.sub(r'^(\s*)- ', lambda m: m.group(1) + '• ', notes, flags=re.M)
        self.update_notes.insert('1.0', f"{rel['version']}\n\n{notes}")
        self.update_notes.configure(state='disabled')
        newer = updater.is_newer(rel['version']) and rel.get('url')
        if newer:
            size = f" ({rel['size'] / 2**20:.0f} MB)" if rel.get('size') else ''
            self.update_status['text'] = f"{rel['version']} is out{size}: you have {nxsave.VERSION}."
            self.book.tab(self.updates, text='Updates (new)')
        else:
            self.update_status['text'] = f"You have the newest version ({nxsave.VERSION})."
        self.update_btn['state'] = 'normal' if newer and not updater.can_update() else 'disabled'
        self.paint_nav()

    def dropped(self, paths):
        self.show('mods')
        self.root.update_idletasks()
        self.mods.add_paths(paths)

    def install_app(self):
        """Opens the install window of this portable copy (the same one Install Link Toolbox.bat opens)."""
        import subprocess
        script = Path(__file__).resolve().parent / 'install.py'
        py = Path(sys.executable)
        py = py.with_name('pythonw.exe') if py.with_name('pythonw.exe').is_file() else py
        try:
            subprocess.Popen([str(py), str(script)], cwd=str(script.parent))
        except OSError as err:
            messagebox.showerror(nxsave.APP_NAME, f'The installer could not be opened:\n{err}', parent=self.root)
            return
        messagebox.showinfo(nxsave.APP_NAME, 'The install window is opening. Once it is installed, use the new '
                            f'"{nxsave.APP_NAME}" shortcut, and close this portable copy.', parent=self.root)

    def uninstall(self):
        """Asks twice (uninstall? keep backups and settings?), then the toolbox closes and is removed."""
        if not (self.mods.may_close() and self.saves.may_close()):
            return
        import install
        if install.uninstall(parent=self.root):
            self.root.destroy()        # (the uninstall script waits for this window to close)

    def update_now(self):
        rel = self.newest
        if not rel.get('url') or not (self.mods.may_close() and self.saves.may_close()):
            return
        if nxsave.game_running():
            messagebox.showwarning('Update', 'Close the game first, then update.', parent=self.root)
            return
        if not messagebox.askyesno('Update', f"Update to {rel['version']}?\n\nThe toolbox downloads it, closes, puts "
                                   'the new version in and opens again. Your settings, backups and icon are kept.',
                                   parent=self.root):
            return
        import threading
        self.update_btn['state'] = self.check_btn['state'] = 'disabled'
        self.update_bar.pack(fill='x', pady=(12, 0))
        self.update_status['text'] = f"Downloading {rel['version']}..."

        def work():
            try:
                updater.start(rel['url'], lambda done, total: self.update_q.put(
                    ('progress', (100 * done / total if total else 0, True))))
                self.root.after(0, self.root.destroy)        # the update script waits for this to close
            except Exception as err:
                self.update_q.put(('error', (f'The update failed: {err}', False)))
        threading.Thread(target=work, daemon=True).start()

    def make_look_tab(self):
        outer, tab = theme.scroll_frame(self.book)
        t = nxsave.load_settings().get('theme') or {}
        self.look_preset = tk.StringVar(value=theme.PRESET)
        self.look_accent = t.get('accent') or theme.DEFAULT_ACCENT
        self.look_tabs = dict(theme.TAB_COLORS)
        self.swatches = {}

        top, top_body = theme.section(tab, 'Theme')
        top.pack(fill='x')
        theme_row = theme.FlowBar(top_body, style='Card.TFrame')
        theme_row.pack(fill='x')
        ttk.Label(theme_row, text='Colours', style='Card.TLabel')
        box = ttk.Combobox(theme_row, textvariable=self.look_preset, values=list(theme.PRESETS), state='readonly',
                           width=20)
        box.bind('<<ComboboxSelected>>', lambda _e: self.apply_look())
        accent = theme.FlowBar(top_body, style='Card.TFrame')
        accent.pack(fill='x', pady=(8, 0))
        ttk.Label(accent, text='Accent', style='Card.TLabel')
        self.swatch(accent, 'accent', lambda: self.look_accent)
        ttk.Label(accent, text='headings, box titles, the buttons\' focus', style='CardMuted.TLabel')

        colours, colours_body = theme.section(tab, 'Tab colours')
        colours.pack(fill='x', pady=(12, 0))
        groups = (('Pages', ('Home', 'My Mods', 'GameBanana', 'Save editor', 'Cheats', 'Synth Player', 'Settings')),
                  ('Settings', ('Folders', 'Look', 'Updates')),
                  ('Save editor', ('Stats', 'Inventory', 'Progress', 'All entries')))
        for title, names in groups:
            ttk.Label(colours_body, text=title, style='CardMuted.TLabel').pack(anchor='w', pady=(8, 2))
            for name in names:
                row = theme.FlowBar(colours_body, style='Card.TFrame')
                row.pack(fill='x')
                ttk.Label(row, text=name, style='Card.TLabel', width=14)
                self.swatch(row, name, lambda n=name: self.look_tabs[n])

        self.make_icon_box(tab)

        bar = theme.FlowBar(tab)
        bar.pack(fill='x', pady=(16, 0))
        theme.pill(bar, 'Everything back to default', command=self.reset_look, kind=3)
        self.look_status = ttk.Label(bar, text='Changes show at once. A few hint texts take the new colours when '
                                      'the toolbox opens again.', foreground=theme.MUTED, justify='left',
                                      wraplength=640)
        self.close_on_play = tk.BooleanVar(value=nxsave.load_settings().get('close_on_play') is True)
        ttk.Checkbutton(tab, text='Close Link\'s Tool Box when Save and play starts the game',
                        variable=self.close_on_play,
                        command=lambda: nxsave.save_settings({**nxsave.load_settings(),
                                                              'close_on_play': self.close_on_play.get()})).pack(
            anchor='w', pady=(14, 0))

        def fit_look(event):
            if event.width > 80:
                self.look_status.configure(wraplength=max(160, event.width - 24))
        tab.bind('<Configure>', fit_look, add='+')
        return outer

    # -- the icon: drawn ones or a square of a save slot's picture; shortcuts that show it
    def make_icon_box(self, tab):
        card, box = theme.section(tab, 'Icon')
        card.pack(fill='x', pady=(12, 0))
        row = ttk.Frame(box, style='Card.TFrame')
        row.pack(fill='x')
        self.icon_preview = ttk.Label(row)
        self.icon_preview.pack(side='left', anchor='n', padx=(0, 12))
        opts = ttk.Frame(row, style='Card.TFrame')
        opts.pack(side='left', fill='x', expand=True)
        self.icon_pixels = None
        self.icon_kind = tk.StringVar(value="Link's Tool Box")
        for name in icons.STYLES:
            ttk.Radiobutton(opts, text=name, value=name, variable=self.icon_kind,
                            command=self.preview_icon).pack(anchor='w')
        slot_row = theme.FlowBar(opts, style='Card.TFrame')
        slot_row.pack(fill='x', pady=(4, 0))
        ttk.Radiobutton(slot_row, text='A save slot\'s picture:', value='slot', variable=self.icon_kind,
                        command=self.preview_icon)
        self.icon_slot = tk.StringVar()
        slot_box = ttk.Combobox(slot_row, textvariable=self.icon_slot, state='readonly', width=12,
                                values=[label for label, _ in self.saves.slots])
        slot_box.bind('<<ComboboxSelected>>', lambda _e: (self.icon_kind.set('slot'), self.preview_icon()))
        if self.saves.slots:
            slot_box.current(0)
        ttk.Label(opts, text='Which part (left to right)', style='CardMuted.TLabel').pack(anchor='w', pady=(6, 0))
        self.icon_offset = tk.DoubleVar(value=50)
        scale = ttk.Scale(opts, from_=0, to=100, variable=self.icon_offset,
                          command=lambda _v: self.icon_kind.get() == 'slot' and self.soon_preview())
        scale.pack(fill='x', pady=(2, 0))

        def fit_scale(event):
            if event.width > 40:
                scale.configure(length=max(80, event.width - 8))
        opts.bind('<Configure>', fit_scale, add='+')
        buttons = theme.FlowBar(box, style='Card.TFrame')
        buttons.pack(fill='x', pady=(8, 0))
        theme.pill(buttons, 'Use this icon', command=self.use_icon, canvas_bg=theme.PANEL)
        theme.pill(buttons, 'Shortcut on the Desktop', command=lambda: self.shortcut(1), kind=1, canvas_bg=theme.PANEL)
        theme.pill(buttons, 'Shortcut next to Link Toolbox.bat', command=lambda: self.shortcut(0), kind=2,
                  canvas_bg=theme.PANEL)
        theme.pill(buttons, 'Play shortcut on the Desktop...', command=self.play_shortcut, kind=3,
                  canvas_bg=theme.PANEL)
        self.icon_status = ttk.Label(box, text='A .bat file cannot have an icon: start the toolbox from a shortcut '
                                      'to see this one.', foreground=theme.MUTED, justify='left')
        self.icon_status.pack(anchor='w', pady=(6, 0))
        theme.watch_wrap(box, [self.icon_status])
        self._icon_job = None
        self.show_icon_file()

    def show_icon_file(self):
        """The preview: the icon in use."""
        try:
            icons.ensure()
            self._icon_img = tk.PhotoImage(master=self.root, file=str(icons.PNG)).subsample(2)
            self.icon_preview.configure(image=self._icon_img)
        except tk.TclError:
            pass

    def soon_preview(self):
        if self._icon_job:
            self.root.after_cancel(self._icon_job)
        self._icon_job = self.root.after(150, self.preview_icon)

    def slot_picture(self):
        """The PNG of the chosen slot's picture, None when it has none."""
        label = self.icon_slot.get()
        paths = dict(self.saves.slots).get(label, {})
        if 'caption' not in paths:
            return None
        try:
            sf = nxsave.SaveFile(paths['caption'])
        except (OSError, ValueError):
            return None
        e = next((e for e in sf.entries if e.hash == save_editor.cat.PICTURE), None)
        return jpeg_win.jpeg_to_png(e.value) if e is not None and isinstance(e.value, bytes) else None

    def preview_icon(self):
        self._icon_job = None
        kind = self.icon_kind.get()
        if kind == 'slot':
            png = self.slot_picture()
            if not png:
                self.icon_status['text'] = f'{self.icon_slot.get() or "That slot"} has no picture.'
                return
            px = icons.from_picture(png, self.icon_offset.get() / 100)
        else:
            px = icons.STYLES[kind]()
        self.icon_pixels = px
        self._icon_img = tk.PhotoImage(master=self.root, data=icons.png_encode(256, 256, px), format='png'
                                       ).subsample(2)
        self.icon_preview.configure(image=self._icon_img)
        self.icon_status['text'] = 'Preview. "Use this icon" puts it on the window and the shortcuts.'

    def use_icon(self):
        if self.icon_pixels is None:
            self.preview_icon()
        if self.icon_pixels is None:
            return
        try:
            icons.save(self.icon_pixels)
            icons.apply(self.root)
        except OSError as err:
            self.icon_status['text'] = f'The icon could not be written: {err}'
            return
        self.icon_status['text'] = ('Icon saved: on this window now, and on the shortcuts. (Windows may show the old '
                                    'one for a moment.)')

    def play_shortcut(self):
        """A Desktop shortcut that only starts the game (the toolbox's --play: no window), asked first. It finds the
        game in use each time, so it keeps working when Longshot updates to a new version folder."""
        app = nxsave.app_of()
        app = app if app in dict(nxsave.APPS) else 'the game'
        if not messagebox.askyesno('Play shortcut', f'Put a "Play {app}" shortcut on your Desktop?\n\nIt starts the '
                                   f'game straight away, the same way Save and play does ({app} with your mods and '
                                   'saves), without opening Link\'s Tool Box. It keeps working after Longshot '
                                   'updates.', parent=self.root):
            return
        name = f'Play {app}'
        lnk = icons.desktop_folder() / (f'{name}.lnk' if os.name == 'nt' else f'{name.lower().replace(" ", "-")}.desktop')
        ok = icons.make_shortcut(lnk, '--play', name, f'{name} with your mods (Link\'s Tool Box)')
        self.icon_status['text'] = f'Shortcut made: {lnk}' if ok else f'The shortcut could not be made at {lnk}.'

    def shortcut(self, which):
        lnk = icons.shortcuts()[which]
        ok = icons.make_shortcut(lnk)
        self.icon_status['text'] = f'Shortcut made: {lnk}' if ok else f'The shortcut could not be made at {lnk}.'

    def swatch(self, parent, key, get):
        """A square of a colour, then Pick and Default. parent is a FlowBar, which wraps the row when it is narrow."""
        sw = tk.Label(parent, width=4, background=get(), relief='solid', borderwidth=1, cursor='hand2')
        sw.bind('<Button-1>', lambda _e, k=key: self.pick_color(k))
        theme.pill(parent, 'Pick...', command=lambda k=key: self.pick_color(k), kind=1, canvas_bg=theme.PANEL)
        theme.pill(parent, 'Default', command=lambda k=key: self.default_color(k), kind=2, canvas_bg=theme.PANEL)
        self.swatches[key] = sw

    def pick_color(self, key):
        now = self.look_accent if key == 'accent' else self.look_tabs[key]
        _rgb, color = colorchooser.askcolor(color=now, parent=self.root,
                                            title='Accent colour' if key == 'accent' else f'Colour of the {key} tab')
        if not color:
            return
        if key == 'accent':
            self.look_accent = color
        else:
            self.look_tabs[key] = color
        self.apply_look()

    def default_color(self, key):
        if key == 'accent':
            self.look_accent = theme.DEFAULT_ACCENT
        else:
            self.look_tabs[key] = theme.DEFAULT_TABS[key]
        self.apply_look()

    def reset_look(self):
        self.look_preset.set(theme.DEFAULT_PRESET)
        self.look_accent = theme.DEFAULT_ACCENT
        self.look_tabs = dict(theme.DEFAULT_TABS)
        self.apply_look()

    def apply_look(self):
        """Keeps the choice in the settings and puts it on everything open."""
        tabs = {k: v for k, v in self.look_tabs.items() if v.lower() != theme.DEFAULT_TABS[k].lower()}
        look = {'preset': self.look_preset.get(), 'accent': self.look_accent, 'tabs': tabs}
        settings = {**nxsave.load_settings(), 'theme': look}
        try:
            nxsave.save_settings(settings)
        except OSError as err:
            self.look_status['text'] = f'Could not keep the choice: {err}'
        theme.refresh(self.root, settings)
        for key, sw in self.swatches.items():
            sw.configure(background=self.look_accent if key == 'accent' else self.look_tabs[key])
        self.saves.restyle()
        self.mods.restyle()

    def reopen(self):
        """Starts the toolbox again (a new game folder is read when it starts) and closes this one."""
        import subprocess
        py = sys.executable
        windowless = os.path.join(os.path.dirname(py), 'pythonw.exe')
        subprocess.Popen([windowless if os.path.isfile(windowless) else py, os.path.join(HERE, 'toolbox.pyw')],
                         cwd=HERE)
        self.root.destroy()

    def fill_found(self):
        """The Games found list: every game found, and the game folders kept from the Folders tab ('(kept)')."""
        self.found = nxsave.all_game_dirs()
        self.found_box['values'] = [f'{app}  —  {path}' + ('   (kept)' if nxsave.is_remembered('games', path)
                                                                else '') for app, path in self.found]
        self.forget_btn['state'] = 'disabled'

    # -- one shared mods folder for every build of every app (each build's mods folder becomes a link to it)
    def show_shared(self):
        shared = nxsave.shared_folder()
        legacy = nxsave.shared_mods() if not shared else None       # (v1.1.7's Longshot-only HOS_MODS)
        if shared:
            n = sum(1 for g in __import__('builds').all_builds() if nxsave.is_link(Path(g) / 'mods'))
            self.shared_label['text'] = (f'On: {shared}\n{n} build{"s" if n != 1 else ""} use it (new builds are '
                                         'linked to it when the toolbox finds them).')
        elif legacy:
            self.shared_label['text'] = f'On for Longshot only (HOS_MODS): {legacy}. Stop sharing turns it off.'
        else:
            self.shared_label['text'] = ('Off: each build uses the mods folder in its own folder. On: one folder for '
                                         'every build of every app, so a new build has your mods straight away.')
        self.share_btn['state'] = 'disabled' if shared or legacy else 'normal'
        self.unshare_btn['state'] = 'normal' if shared or legacy else 'disabled'
        saves = nxsave.load_settings().get('shared_saves')
        if saves:
            import builds
            n = sum(1 for _l, p in builds.save_places() if nxsave.is_link(p))
            self.saves_label['text'] = (f'On: {saves}\nYour Triforce builds use the same saves ({n} place'
                                        f'{"s" if n != 1 else ""} linked). Longshot keeps its own: its game refuses '
                                        'linked folders.')
        else:
            self.saves_label['text'] = ('Off: each Triforce build keeps its own saves. On: one "user" folder for all '
                                        'of them. Longshot keeps its own (its game refuses linked folders); NX2navi '
                                        'is left out.')
        self.share_saves_btn['state'] = 'disabled' if saves else 'normal'
        self.unshare_saves_btn['state'] = 'normal' if saves else 'disabled'

    def after_shared_change(self):
        mod_loader.DEFAULT_MODS = nxsave.mods_dir_for(mod_loader.GAME)
        if not self.mods.dirty:
            mod_loader.set_mods_dir(nxsave.load_settings().get('mods_dir') or None)
            self.mods.reload()
        self.show_shared()

    def share_mods(self):
        import builds
        if not (self.mods.may_close()):
            return
        if nxsave.game_running():
            messagebox.showwarning('Shared mods folder', 'Close the game first.', parent=self.root)
            return
        suggest = Path.home() / 'Games' / 'Link Toolbox mods'
        games = builds.all_builds()
        answer = messagebox.askyesnocancel(
            'Shared mods folder', 'Use one mods folder for every build of every app (Triforce, Longshot, NX2navi...)?'
            f'\n\nEach build\'s "mods" folder becomes a link to it ({len(games)} found now; new builds are linked when '
            'the toolbox finds them). The mods already in those folders are moved into it. "Stop sharing" undoes it.'
            f'\n\nUse this folder?\n  {suggest}\n\nYes: use it.   No: pick another folder.', parent=self.root)
        if answer is None:
            return
        folder = suggest if answer else Path(filedialog.askdirectory(parent=self.root, mustexist=False,
                                                                       title='The shared mods folder') or '')
        if not str(folder) or str(folder) == '.':
            return
        if any(builds.same(folder, Path(g) / 'mods') or builds.same(folder, g) for g in games):
            messagebox.showerror('Shared mods folder', 'Pick a folder outside the game folders.', parent=self.root)
            return
        import busy
        linked, failed = busy.run(self.root, f'Setting up the shared mods folder:\nmoving the mods into {folder} and '
                                  'linking every build to it...', lambda: builds.start_sharing(folder))
        self.after_shared_change()
        self.fill_found()
        msg = f'Shared mods folder on: {folder}\n\n{len(linked)} build{"s" if len(linked) != 1 else ""} now use it.'
        if failed:
            msg += '\n\nCould not link:\n' + '\n'.join(failed)
        (messagebox.showwarning if failed else messagebox.showinfo)('Shared mods folder', msg, parent=self.root)
        self.folders_status['text'] = f'Shared mods folder on: {folder}'

    def unshare_mods(self):
        import builds
        shared = nxsave.shared_folder() or nxsave.shared_mods()
        if not shared or not self.mods.may_close():
            return
        if nxsave.game_running():
            messagebox.showwarning('Stop sharing', 'Close the game first.', parent=self.root)
            return
        answer = messagebox.askyesnocancel(
            'Stop sharing', f'Stop the shared mods folder?\n  {shared}\n\nEach build gets its own mods folder again '
            '(the shared folder itself is left as it is).\n\nCopy the shared mods into every build\'s own mods '
            'folder?\nYes: copy them.   No: start them empty.', parent=self.root)
        if answer is None:
            return
        import busy
        done = busy.run(self.root, 'Stopping the shared mods folder:\nremoving the links' +
                        (' and copying the mods back into every build...' if answer else '...'),
                        lambda: builds.stop_sharing(copy_back=answer))
        self.after_shared_change()
        self.folders_status['text'] = (f'Shared mods folder off: {len(done)} build{"s" if len(done) != 1 else ""} use '
                                       'their own mods folder again.')

    # -- one shared "user" folder (the saves) for Triforce and Longshot
    def share_saves(self):
        import builds
        import time
        if not self.saves.may_discard():
            return
        busy_game = nxsave.game_running()
        if busy_game:
            messagebox.showwarning('Shared saves', f'Close {busy_game} first: a running game writes the saves.',
                                   parent=self.root)
            return
        places = builds.save_places(longshot=False)
        if len(places) < 2:
            messagebox.showinfo('Shared saves', 'Only one place with saves was found, so there is nothing to share.',
                                parent=self.root)
            return
        shared = Path.home() / 'Games' / 'Link Toolbox saves'
        choices = [(label, p) + builds.saves_summary(p) for label, p in places]
        if shared.is_dir() and builds.saves_summary(shared)[0]:
            choices.insert(0, ('The shared folder (already there)', shared) + builds.saves_summary(shared))
        choices = [c for c in choices if c[2]] or choices[:1]
        # the picker: whose saves the shared folder starts from
        win = tk.Toplevel(self.root)
        win.title('Shared saves')
        win.transient(self.root)
        win.resizable(False, False)
        frm = ttk.Frame(win, padding=16)
        frm.pack(fill='both', expand=True)
        ttk.Label(frm, text='One saves folder for your Triforce builds', font=(theme.FAMILY, 11, 'bold')).pack(
            anchor='w')
        ttk.Label(frm, text=f'Their "user" folders become links to\n  {shared}\n\nWhose saves should it start from? '
                            'The others are NOT mixed in or deleted: they are kept as they are, renamed '
                            '"... (before sharing)". Every save is also copied into the toolbox\'s backups first.',
                  wraplength=560, justify='left', foreground=theme.SOFT).pack(anchor='w', pady=(6, 10))
        pick = tk.IntVar(value=0)
        for i, (label, p, slots, last) in enumerate(choices):
            when = time.strftime('%Y-%m-%d %H:%M', time.localtime(last)) if last else 'no saves'
            ttk.Radiobutton(frm, text=f'{label}:  {slots} slot{"s" if slots != 1 else ""}, last saved {when}\n    {p}',
                            value=i, variable=pick).pack(anchor='w', pady=2)
        ttk.Label(frm, text='NX2navi is left out: its profile folder holds another account and other data.',
                  foreground=theme.MUTED).pack(anchor='w', pady=(8, 0))
        bar = theme.FlowBar(frm)
        bar.pack(fill='x', pady=(12, 0))
        answer = {}

        def ok():
            answer['i'] = pick.get()
            win.destroy()
        theme.pill(bar, 'Share the saves', command=ok)
        theme.pill(bar, 'Cancel', command=win.destroy, kind=3)
        theme.center(win, self.root)
        win.grab_set()
        self.root.wait_window(win)
        if 'i' not in answer:
            return
        label, source = choices[answer['i']][:2]
        import busy
        try:
            linked, failed, backup = busy.run(self.root, f'Setting up the shared saves from {label}:\nbacking every '
                                              'save up, then linking Triforce to it...',
                                              lambda: builds.start_sharing_saves(shared, source))
        except OSError as err:
            messagebox.showerror('Shared saves', f'It could not be set up:\n{err}\n\nYour saves were backed up first, '
                                 'in the toolbox\'s backups folder.', parent=self.root)
            return
        self.saves.load_file_list()
        self.show_shared()
        msg = (f'Shared saves on: {shared}\nStarted from: {label}\n\nLinked: ' + ', '.join(linked) +
               f'\n\nBackup of every save first: {backup}')
        if failed:
            msg += '\n\nCould not link:\n' + '\n'.join(failed)
        (messagebox.showwarning if failed else messagebox.showinfo)('Shared saves', msg, parent=self.root)

    def unshare_saves(self):
        import builds
        shared = nxsave.load_settings().get('shared_saves')
        if not shared or not self.saves.may_discard():
            return
        busy_game = nxsave.game_running()
        if busy_game:
            messagebox.showwarning('Stop sharing saves', f'Close {busy_game} first.', parent=self.root)
            return
        if not messagebox.askyesno('Stop sharing saves', f'Stop the shared saves?\n  {shared}\n\nTriforce and Longshot '
                                   'each get their own saves folder again, with a copy of the shared saves (the '
                                   'shared folder itself is left as it is).', parent=self.root):
            return
        import busy
        done = busy.run(self.root, 'Stopping the shared saves: removing the links and copying the saves back...',
                        builds.stop_sharing_saves)
        self.saves.load_file_list()
        self.show_shared()
        self.folders_status['text'] = f'Shared saves off: {len(done)} place{"s" if len(done) != 1 else ""} use their ' \
                                      'own saves folder again.'

    KEPT_KINDS = (('games', 'Game'), ('mods', 'Mods'), ('saves', 'Saves'))

    def fill_kept(self):
        """The Kept choices list: every kept game, mods and saves folder, each with a Forget button."""
        for w in self.kept_box.winfo_children():
            w.destroy()
        rows = [(kind, label, p) for kind, label in self.KEPT_KINDS for p in nxsave.remembered(kind)]
        if not rows:
            ttk.Label(self.kept_box, text='Nothing kept. Folders you fill in above (that were not found) are kept '
                     'here when you press Apply.', style='CardMuted.TLabel', justify='left',
                     wraplength=640).pack(anchor='w')
            return
        for kind, label, p in rows:
            row = theme.FlowBar(self.kept_box, style='Card.TFrame')
            row.pack(fill='x', pady=2)
            ttk.Label(row, text=label, style='Card.TLabel', foreground=theme.GOLD)
            missing = '' if os.path.isdir(p) else '   (not there any more)'
            ttk.Label(row, text=p + missing, style='Card.TLabel')
            theme.pill(row, 'Forget', command=lambda k=kind, q=p: self.forget_kept(k, q), kind=3,
                      canvas_bg=theme.PANEL)

    def forget_kept(self, kind, path):
        nxsave.remember(kind, path, keep=False)
        self.fill_kept()
        self.fill_found()
        self.mods.fill_games()
        if kind == 'saves' and self.saves.may_discard():     # (its Game list loses the folder)
            self.saves.load_file_list()
        self.folders_status['text'] = f'Forgotten: {path}'

    def find_games(self):
        """Looks for games again: Games found refreshed, new builds linked to the shared folders, a newer build of the
        game in use offered (the start-up does this only the first time)."""
        import builds
        before = len(self.found)
        try:
            switched = builds.check(self.root, offer=True, ask=True)
        except Exception as err:
            messagebox.showerror('Find games', f'Looking for games failed:\n{err}', parent=self.root)
            return
        self.fill_found()
        self.show_shared()
        if switched:
            if messagebox.askyesno('Find games', 'The toolbox needs to open again to use the new build. Open it again '
                                   'now?', parent=self.root):
                self.reopen()
            return
        n = len(self.found)
        self.folders_status['text'] = (f'Found {n} game folder{"s" if n != 1 else ""}' +
                                       (f' ({n - before} new)' if n > before else '') + '. Pick one in Games found to '
                                       'use it.')

    def forget_found(self):
        i = self.found_box.current()
        if i < 0:
            return
        _app, path = self.found[i]
        nxsave.remember('games', path, keep=False)
        self.fill_found()
        self.fill_kept()
        self.mods.fill_games()
        self.found_var.set('')
        self.folders_status['text'] = f'Forgotten: {path}'

    def pick_found(self, i):
        """A game picked in Games found: it becomes the Game folder; its own mods and saves folders (the defaults)."""
        if i < 0:
            return
        app, path = self.found[i]
        self.forget_btn['state'] = 'normal' if nxsave.is_remembered('games', path) else 'disabled'
        self.game_var.set(str(path))
        self.picked_app = app if app != 'Game files' else ''
        self.mods_var.set('')
        self.save_var.set('')
        self.folders_status['text'] = f'{app} picked. Press Apply to use it.'

    @staticmethod
    def found_game():
        """Where the game is found when none is picked."""
        saved = nxsave.load_settings()
        nxsave.SETTINGS_OVERRIDE = {k: v for k, v in saved.items() if k != 'game_dir'}
        try:
            return nxsave.find_game_dir() or '(not found)'
        finally:
            nxsave.SETTINGS_OVERRIDE = None

    def browse(self, var, default):
        start = var.get() or str(default)
        path = filedialog.askdirectory(parent=self.root, initialdir=start if os.path.isdir(start) else None,
                                       mustexist=True)
        if path:
            var.set(os.path.normpath(path))

    def apply_folders(self):
        mods_dir, save_dir = self.mods_var.get().strip().strip('"'), self.save_var.get().strip().strip('"')
        game = self.game_var.get().strip().strip('"')
        if game and not nxsave.resolve_game_dir(game):
            messagebox.showerror('Folders', f'{game}\n\nhas no Triforce.exe, longshot.exe or romfs folder: not the game folder.',
                                 parent=self.root)
            return
        for path, what in ((mods_dir, 'mods'), (save_dir, 'saves')):
            if path and not os.path.isdir(path):
                messagebox.showerror('Folders', f'The {what} folder is not there:\n{path}', parent=self.root)
                return
        if save_dir and not nxsave.save_dirs_in(save_dir):
            if not messagebox.askyesno('Folders', f'No save was found in\n{save_dir}\n\nUse it anyway?',
                                       parent=self.root):
                return
        if not (self.mods.may_close() and self.saves.may_close()):     # (each asks about its changes not saved)
            return
        same = lambda a, b: bool(a) and os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))
        if same(mods_dir, mod_loader.DEFAULT_MODS):
            mods_dir = ''
        if same(save_dir, nxsave.default_saves()):
            save_dir = ''
        self.mods_var.set(mods_dir)
        self.save_var.set(save_dir)
        nxsave.save_settings({**nxsave.load_settings(), 'mods_dir': mods_dir, 'save_dir': save_dir,
                              'game_dir': os.path.normpath(game) if game else '',
                              'game_app': self.picked_app if game else ''})
        if self.keep_var.get():    # folders filled in by hand, not found by the toolbox: kept as choices
            if game and not any(same(game, p) for _a, p in self.found):
                nxsave.remember('games', os.path.normpath(game))
            if save_dir and not any(same(save_dir, d) or same(save_dir, d.parent)
                                    for a, d in nxsave.all_save_locations() if a != 'Folders tab'):
                nxsave.remember('saves', os.path.normpath(save_dir))
            if mods_dir and not any(same(mods_dir, d) for l, d, _e in nxsave.all_mod_locations()
                                    if l != 'Folders tab'):
                nxsave.remember('mods', os.path.normpath(mods_dir))
            self.fill_found()
            self.fill_kept()
        if not same(str(nxsave.game_dir()), self.game_at_start) or nxsave.app_of() != self.app_at_start:
            self.folders_status['text'] = 'Saved. Open the toolbox again for the new game.'
            if messagebox.askyesno('Folders', f'Now playing {nxsave.app_of()} from\n{nxsave.game_dir()}\n\nThe '
                                   'toolbox needs to open again to use it. Open it again now?', parent=self.root):
                self.reopen()
            return
        mod_loader.set_mods_dir(mods_dir or None)
        self.mods.dirty = False
        self.mods.reload()
        self.saves.load_file_list()
        self.folders_status['text'] = (f'Saved. Mods tab: {len(self.mods.mods)} mods. Save editor: '
                                       f'{self.saves.save_file.path if self.saves.save_file else "no save found"}')

    def set_title(self, which, text):
        """Each page says what it would call its window; the window shows the one in front. A * is My Mods or the
        save editor while it has changes not saved."""
        self.titles[which] = text
        if which in ('mods', 'saves'):
            self.nav_mark[which] = text.startswith('* ')
        if not getattr(self, 'nav_buttons', None):
            return
        self.paint_nav()
        if (which == 'mods' and self.page in ('home', 'mods')) or (which == 'saves' and self.page == 'saves'):
            self.apply_window_title()

    def on_tab(self):
        """Kept so anything still calling it lands on the page the window is showing."""
        self.show(self.page)

    def after_play(self):
        """The game is starting: the toolbox stays open, unless the Look tab says to close it (and the save editor has
        no edits not saved)."""
        if nxsave.load_settings().get('close_on_play') is True:
            if self.saves.may_close():
                self.root.destroy()
            return
        self.mods.status['text'] += '   -   the game is starting'

    def close(self):
        if self.mods.may_close() and self.saves.may_close():
            self.root.destroy()


def report_callback_error(kind, exc, tb):
    """An error in a button or a timer: the window stays open; it is printed and kept in the log."""
    import traceback
    log_error(''.join(traceback.format_exception(kind, exc, tb)))


def main():
    root = tk.Tk()
    root.report_callback_exception = report_callback_error
    theme.apply(root)
    icons.apply(root)
    root.withdraw()                   # (shown once it is ready; meanwhile the start-up window says how far it is)
    import busy
    splash = busy.Splash(root)
    splash.step(5, 'Starting...')
    if '--selftest' not in sys.argv:
        icons.first_run()
        if os.name == 'nt':
            try:                      # (installed copy: Windows Settings > Apps shows the version after an update)
                import install
                install.refresh_version()
            except Exception:
                pass
    splash.step(15, 'Finding your game...')
    if nxsave.find_game_dir() is None and '--selftest' not in sys.argv:
        splash.close()
        if not ask_game_dir(root):
            root.destroy()
            return
        splash = busy.Splash(root)
    splash.step(30, 'Checking game builds and shared folders...')
    if '--selftest' not in sys.argv:  # new builds use the shared mods and saves; a newer build is offered at the
        try:                          # first start only (then from the Folders tab's Find games)
            import builds
            first = not nxsave.load_settings().get('builds_found')
            builds.check(splash.win, offer=first)
            if first:
                nxsave.save_settings({**nxsave.load_settings(), 'builds_found': True})
        except Exception:
            pass
    splash.step(45, 'Loading the mod loader and save editor...')
    load_tools()
    if '--selftest' not in sys.argv:  # (old copies of the toolbox's own mods an update left behind)
        try:
            mod_loader.tidy_bundled()
        except Exception:
            pass
    splash.step(60, 'Reading your mods, game files and saves...')
    box = Toolbox(root)
    splash.step(100, 'Ready')
    splash.close()
    root.deiconify()
    if not nxsave.zstd and '--selftest' not in sys.argv:    # (a Linux Python older than 3.14, without zstandard)
        root.after(800, lambda: messagebox.showwarning(
            BASE_TITLE, 'This Python cannot read the game\'s packed files, so Save in the Mods tab and the names in '
            f'the save editor will not work yet.\n\n{nxsave.NEED_ZSTD}\n\nThen open the toolbox again.', parent=root))
    if '--selftest' not in sys.argv and nxsave.load_settings().get('check_updates', True) is True:
        root.after(1500, lambda: box.check_updates(quiet=True))    # (quiet: no message when offline)
    if '--selftest' in sys.argv:      # open every page, switch the Settings tabs, close: nothing is written
        seen = []

        small = []

        def visit(name):
            box.show(name)
            seen.append(name)
            check(name)

        def check(name):     # (every button on the page drawn at a real size: an empty box or a 1-pixel one is a bug)
            root.update_idletasks()      # (drawing only: update() would run the other steps' timers in here)
            stack = [root]
            while stack:
                w = stack.pop()
                stack.extend(w.winfo_children())
                if isinstance(w, theme.PillButton) and w.winfo_viewable() and (w.winfo_width() <= 20 or
                                                                               w.winfo_height() <= 15):
                    small.append(f'{name}: {getattr(w, "text", w)} {w.winfo_width()}x{w.winfo_height()}')
                elif isinstance(w, theme.PillButton) and w.winfo_viewable():
                    # (drawn under another widget of the same row: the empty boxes of PR #6's first layout)
                    top = root.winfo_containing(w.winfo_rootx() + w.winfo_width() // 2,
                                                w.winfo_rooty() + w.winfo_height() // 2)
                    if top is not None and top is not w and getattr(top, 'master', None) is w.master:
                        small.append(f'{name}: {getattr(w, "text", w)} is under {top.winfo_class()}')

        def done():
            print('pages:', seen, '| showing:', box.page, '| title:', root.title(),
                  '| settings:', [box.book.tab(t, 'text') for t in box.book.tabs()],
                  '| mods listed:', len(box.mods.mods),
                  '| save file:', box.saves.save_file.path if box.saves.save_file else None,
                  '| buttons too small:', small or 'none')
            for job in root.tk.splitlist(root.tk.call('after', 'info')):    # (pages' timers, the Cheats poll among
                root.tk.call('after', 'cancel', job)                        #  them: not after the window is gone)
            root.destroy()
        root.report_callback_exception = lambda *a: (print('ERROR', a[1]), root.destroy())
        root.after(200, lambda: visit('saves'))
        root.after(400, lambda: visit('settings'))
        root.after(600, lambda: box.book.select(box.folders))
        root.after(800, lambda: box.book.select(box.look))
        root.after(1000, lambda: box.book.select(box.updates))
        root.after(1200, lambda: visit('banana'))
        root.after(1400, lambda: visit('home'))
        root.after(1600, lambda: visit('mods'))
        root.after(1800, lambda: visit('cheats'))
        root.after(2000, lambda: visit('synth'))
        root.after(2400, done)
    root.mainloop()


def play_only():
    """--play (the Play shortcut): starts the game in use the way Save and play does (a new-launcher build: its
    builder plays the launcher's profile, building again first when the mods' code patches changed), with no
    toolbox window. Says so in a message box when there is no game, or it is already running."""
    root = tk.Tk()
    root.withdraw()
    theme.apply(root)
    icons.apply(root)
    try:
        if nxsave.find_game_dir() is None:
            messagebox.showerror(BASE_TITLE, 'No game was found. Open Link\'s Tool Box and pick it in the Folders tab.',
                                 parent=root)
            return
        try:            # (a new build made since the toolbox last opened: linked to the shared mods and saves first)
            import builds
            builds.check(None, offer=False)
        except Exception:
            pass
        loader = load('mod_loader')
        exe = loader.GAME_EXE
        if not exe.is_file():
            messagebox.showerror(BASE_TITLE, f'{exe} is not there. Open Link\'s Tool Box to check the game.', parent=root)
            return
        running = nxsave.game_running()
        if running and running.lower() != 'longshotlauncher.exe':
            messagebox.showinfo(BASE_TITLE, f'{running} is running already.', parent=root)
            return
        cmd = loader.play_command(exe)
        import subprocess
        subprocess.Popen(cmd, cwd=str(Path(cmd[0]).parent))
    finally:
        root.destroy()


if __name__ == '__main__':
    play_only() if '--play' in sys.argv else main()
