"""The toolbox's dark theme (deep green and gold), for every ttk and tk widget the tools use, and a dark window title
bar on Windows 10/11.

    import theme; theme.apply(root)        # once, right after tk.Tk()
    theme.MUTED, theme.ERROR, ...           # the colours for text that is not the main text
"""
import ctypes
import os
import tkinter as tk
from tkinter import ttk

BG = '#121c19'          # windows, frames
PANEL = '#18261f'       # boxes, lists, fields
FIELD = '#0f1916'       # where you type
BORDER = '#34503f'
HOVER = '#22382d'
SELECT = '#2f5a45'      # picked rows, picked text
TEXT = '#e9efe6'
SOFT = '#c3d2c8'        # secondary text
MUTED = '#93a89b'       # hints
DIM = '#6f8478'         # off, missing, not editable
FAINT = '#5f7468'       # the watermark
GOLD = '#e4c783'        # the accent: headings, the picked tab
WARN = '#e8c46a'
ERROR = '#ff8f7a'       # edited, clashes, mistakes
FAMILY = 'Segoe UI' if os.name == 'nt' else 'DejaVu Sans'     # (Linux: a font most desktops have)
FONT = (FAMILY, 9)


# each tab's own colour
# 'Mods' is the old name of My Mods: a saved colour for it still applies (see load)
DEFAULT_TABS = {'Home': '#7ccf8a', 'My Mods': '#7ccf8a', 'Mods': '#7ccf8a', 'GameBanana': '#e6c35c',
                'Save editor': '#e4c783', 'Cheats': '#e6c35c', 'Synth Player': '#f58fc8', 'Settings': '#7fb3f5', 'Folders': '#7fb3f5',
                'Look': '#f58fc8', 'Updates': '#c9e26b',
                'Stats': '#ff8f8f', 'Inventory': '#f2b25c', 'Progress': '#b79cff', 'All entries': '#63cfc4'}
TAB_COLORS = dict(DEFAULT_TABS)
_count = 0

# the themes the Look tab offers: the base colours (the accent and the tabs' colours are picked apart)
PRESETS = {
    'Dark green': dict(BG='#121c19', PANEL='#18261f', FIELD='#0f1916', BORDER='#34503f', HOVER='#22382d',
                       SELECT='#2f5a45', TEXT='#e9efe6', SOFT='#c3d2c8', MUTED='#93a89b', DIM='#6f8478',
                       FAINT='#5f7468', WARN='#e8c46a', ERROR='#ff8f7a'),
    'Dark grey': dict(BG='#1c1c1e', PANEL='#252528', FIELD='#161618', BORDER='#3d3d42', HOVER='#303035',
                      SELECT='#3e4a5e', TEXT='#ececec', SOFT='#c8c8cc', MUTED='#9a9aa0', DIM='#76767c',
                      FAINT='#66666c', WARN='#e8c46a', ERROR='#ff8f7a'),
    'Dark blue': dict(BG='#10161f', PANEL='#16202c', FIELD='#0c121a', BORDER='#2f4359', HOVER='#1e2c3c',
                      SELECT='#284a6e', TEXT='#e6edf5', SOFT='#c0cddb', MUTED='#8ea2b8', DIM='#6a7d92',
                      FAINT='#5a6b80', WARN='#e8c46a', ERROR='#ff8f7a'),
    'Midnight purple': dict(BG='#17121f', PANEL='#1f1829', FIELD='#120e18', BORDER='#443659', HOVER='#2a2138',
                            SELECT='#4a3570', TEXT='#efe9f5', SOFT='#d0c6dc', MUTED='#a397b4', DIM='#7d7190',
                            FAINT='#6c6080', WARN='#e8c46a', ERROR='#ff8f8f'),
    'Light': dict(BG='#f3f2ee', PANEL='#ffffff', FIELD='#ffffff', BORDER='#c9c6bc', HOVER='#e7e4da',
                  SELECT='#cfe3d6', TEXT='#1d1f1c', SOFT='#3d423c', MUTED='#6b7068', DIM='#9a9e96',
                  FAINT='#a4a89f', WARN='#8a5a00', ERROR='#b3261e'),
}
DEFAULT_PRESET, DEFAULT_ACCENT = 'Dark green', '#e4c783'
PRESET = DEFAULT_PRESET


def load(settings=None):
    """Takes the colours chosen in the Look tab (settings['theme']: preset, accent, tabs) into this module."""
    global PRESET, GOLD
    if settings is None:
        try:
            import nxsave
            settings = nxsave.load_settings()
        except Exception:
            settings = {}
    t = settings.get('theme') or {}
    PRESET = t.get('preset') if t.get('preset') in PRESETS else DEFAULT_PRESET
    globals().update(PRESETS[PRESET])
    GOLD = t.get('accent') or DEFAULT_ACCENT
    TAB_COLORS.clear()
    TAB_COLORS.update(DEFAULT_TABS)
    saved = t.get('tabs') or {}
    TAB_COLORS.update({k: v for k, v in saved.items() if k in DEFAULT_TABS})
    # a colour picked for the old Mods tab follows the pages that replaced it, unless one was picked since
    if 'Mods' in saved:
        for name in ('My Mods', 'Home'):
            if name not in saved:
                TAB_COLORS[name] = saved['Mods']


def mix(a, b, t):
    """Colour a moved t of the way to colour b."""
    pa, pb = (int(a[i:i + 2], 16) for i in (1, 3, 5)), (int(b[i:i + 2], 16) for i in (1, 3, 5))
    return '#' + ''.join(f'{round(x + (y - x) * t):02x}' for x, y in zip(pa, pb))


def sidebar_color():
    """A strip a little darker than the window, so the page list reads as its own column."""
    dark = int(BG[1:3], 16) + int(BG[3:5], 16) + int(BG[5:7], 16) < 420
    return mix(BG, '#000000', 0.28 if dark else 0.06)


def accent_ink():
    """Text that can be read on the accent colour (dark ink on gold, light ink on a dark accent)."""
    r, g, b = (int(GOLD[i:i + 2], 16) for i in (1, 3, 5))
    return '#1c1914' if (r * 299 + g * 587 + b * 114) >= 150000 else TEXT


def color_tabs(book, names):
    """Gives each tab of a notebook its own colour: a dot of it on the tab, and the open tab's name and background in
    it. names: the tabs' names, in order (their colours come from TAB_COLORS)."""
    global _count
    _count += 1
    style = f'Tabs{_count}.TNotebook'
    s = ttk.Style(book)
    s.configure(style, background=BG, bordercolor=BORDER, tabmargins=(2, 4, 2, 0))
    s.configure(style + '.Tab', background=PANEL, foreground=SOFT, bordercolor=BORDER, padding=(12, 4),
                lightcolor=PANEL, darkcolor=PANEL)
    book.configure(style=style)
    book._dots = []
    for tab, name in zip(book.tabs(), names):
        dot = tk.PhotoImage(master=book, width=10, height=10)
        book._dots.append(dot)
        book.tab(tab, image=dot, compound='left')

    def show(_e=None):
        s.configure(style, background=BG)
        s.configure(style + '.Tab', background=PANEL, foreground=SOFT, bordercolor=BORDER,
                    lightcolor=PANEL, darkcolor=PANEL)
        for dot, name in zip(book._dots, names):
            dot.put(TAB_COLORS.get(name, GOLD), to=(1, 1, 9, 9))
        try:
            name = names[book.index(book.select())]
        except (tk.TclError, IndexError):
            return
        color = TAB_COLORS.get(name, GOLD)
        s.map(style + '.Tab', background=[('selected', mix(BG, color, 0.22)), ('active', HOVER)],
              foreground=[('selected', color), ('active', TEXT)], bordercolor=[('selected', color)],
              lightcolor=[('selected', mix(BG, color, 0.22))], expand=[('selected', (1, 1, 1, 0))])
        s.configure(style, bordercolor=mix(BORDER, color, 0.5))
    book.bind('<<NotebookTabChanged>>', show, add='+')
    _books.append(show)
    show()


_books = []     # (each coloured notebook's redraw, for a change of colours while open)
_navs = []      # (the sidebar's redraw: the notebook strip is gone, the page list takes its colours)


def color_nav(paint):
    """paint() redraws the sidebar's selected page. Called again when the colours change."""
    if paint not in _navs:
        _navs.append(paint)
    paint()


def refresh(root, settings=None):
    """The Look tab's Apply: the new colours on everything open. (Hint texts take theirs when the tools open again.)"""
    load(settings)
    apply(root, reload=False)
    for show in _books:
        show()
    for paint in _navs:
        try:
            paint()
        except tk.TclError:
            pass
    for drawn in list(_drawn):
        try:
            drawn.redraw()
        except tk.TclError:
            try:
                _drawn.remove(drawn)
            except ValueError:
                pass


def dark_title_bar(win):
    """Windows 10 (build 18985+) and 11: the window's title bar dark too."""
    try:
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        on = ctypes.c_int(1)
        for attr in (20, 19):      # DWMWA_USE_IMMERSIVE_DARK_MODE (newer, older number)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(on), ctypes.sizeof(on)) == 0:
                break
    except (AttributeError, OSError):
        pass


def center(win, over=None):
    """Puts a window in the middle of the window it belongs to (over, else its parent's; the screen's while that one
    is not showing), kept on the screen."""
    try:
        win.update_idletasks()
        top = (over or win.master).winfo_toplevel()
        w, h = max(win.winfo_width(), win.winfo_reqwidth()), max(win.winfo_height(), win.winfo_reqheight())
        if top.winfo_viewable():
            x = top.winfo_rootx() + (top.winfo_width() - w) // 2
            y = top.winfo_rooty() + (top.winfo_height() - h) // 2
        else:
            x, y = (win.winfo_screenwidth() - w) // 2, (win.winfo_screenheight() - h) // 2
        x = min(max(0, x), max(0, win.winfo_screenwidth() - w))
        y = min(max(0, y), max(0, win.winfo_screenheight() - h))
        win.geometry(f'+{x}+{y}')
        win._centered = True
    except (tk.TclError, AttributeError):
        pass


def wrapping_label(parent, **kw):
    """A label whose text wraps to the room it has (a long status line takes two lines instead of pushing the
    buttons beside it off the window)."""
    lab = ttk.Label(parent, text='', anchor='w', justify='left', **kw)
    lab.bind('<Configure>', lambda e: lab.configure(wraplength=max(80, e.width - 4)))
    return lab


# -- message boxes in the toolbox's own look, centred on it (Windows places its own boxes where it likes)
def _box(buttons, default, cancel, title, message, parent=None, **_kw):
    """buttons: [(text, value)]; Enter: default, Esc / closing: cancel."""
    root = tk._default_root
    parent = parent or root
    if parent is None:
        return cancel
    win = tk.Toplevel(parent)
    win.title(title or 'Link\'s Tool Box')
    win.resizable(False, False)
    if parent.winfo_toplevel().winfo_viewable():
        win.transient(parent.winfo_toplevel())
    frm = ttk.Frame(win, padding=(18, 14))
    frm.pack(fill='both', expand=True)
    ttk.Label(frm, text=message or '', wraplength=480, justify='left').pack(anchor='w')
    out = {'v': cancel}
    row = ttk.Frame(frm)
    row.pack(fill='x', pady=(14, 0))
    first = None
    for text, value in reversed(buttons):
        b = ttk.Button(row, text=text, command=lambda v=value: (out.update(v=v), win.destroy()))
        b.pack(side='right', padx=(6, 0))
        if value == default:
            first = b
    win.bind('<Return>', lambda _e: (out.update(v=default), win.destroy()))
    win.bind('<Escape>', lambda _e: win.destroy())
    win.protocol('WM_DELETE_WINDOW', win.destroy)
    center(win, parent)
    win.lift()
    (first or win).focus_set()
    try:
        win.grab_set()
    except tk.TclError:
        pass
    win.wait_window()
    return out['v']


def install_message_boxes():
    """Every tkinter.messagebox call in the toolbox shows the toolbox's own box (same answers as before)."""
    from tkinter import messagebox as mb
    ok = [('OK', 'ok')]
    mb.showinfo = lambda title=None, message=None, **kw: _box(ok, 'ok', 'ok', title, message, **kw)
    mb.showwarning = lambda title=None, message=None, **kw: _box(ok, 'ok', 'ok', title, message, **kw)
    mb.showerror = lambda title=None, message=None, **kw: _box(ok, 'ok', 'ok', title, message, **kw)
    mb.askyesno = lambda title=None, message=None, **kw: _box([('Yes', True), ('No', False)], True, False, title,
                                                              message, **kw)
    mb.askyesnocancel = lambda title=None, message=None, **kw: _box(
        [('Yes', True), ('No', False), ('Cancel', None)], True, None, title, message, **kw)
    mb.askokcancel = lambda title=None, message=None, **kw: _box([('OK', True), ('Cancel', False)], True, False,
                                                                 title, message, **kw)
    mb.askretrycancel = lambda title=None, message=None, **kw: _box([('Retry', True), ('Cancel', False)], True, False,
                                                                    title, message, **kw)


def _mapped(e):
    """Every new window: a dark title bar, and centered on the window it belongs to (when it did not do it itself)."""
    w = e.widget
    if not isinstance(w, tk.Toplevel):
        return
    dark_title_bar(w)
    if not getattr(w, '_centered', False) and w.master is not None:
        center(w)


def apply(root, reload=True):
    if reload:
        load()
    s = ttk.Style(root)
    s.theme_use('clam')            # (the one built-in theme whose colours can all be changed)
    s.configure('.', background=BG, foreground=TEXT, fieldbackground=FIELD, bordercolor=BORDER,
                darkcolor=PANEL, lightcolor=PANEL, troughcolor=FIELD, selectbackground=SELECT,
                selectforeground=TEXT, insertcolor=TEXT, focuscolor=GOLD, font=FONT)
    s.map('.', foreground=[('disabled', DIM)], background=[('disabled', BG)])
    s.configure('TFrame', background=BG)
    s.configure('TLabel', background=BG, foreground=TEXT)
    s.configure('TLabelframe', background=BG, bordercolor=BORDER, relief='solid', borderwidth=1)
    s.configure('TLabelframe.Label', background=BG, foreground=GOLD, font=(FAMILY, 9, 'bold'))
    s.configure('TButton', background=PANEL, foreground=TEXT, bordercolor=BORDER, padding=(14, 7),
                lightcolor=PANEL, darkcolor=PANEL, focusthickness=1, font=(FAMILY, 9, 'bold'))
    s.map('TButton', background=[('disabled', BG), ('pressed', SELECT), ('active', HOVER)],
          foreground=[('disabled', DIM)], bordercolor=[('active', GOLD), ('focus', GOLD)])
    s.configure('TCheckbutton', background=BG, foreground=TEXT, indicatorbackground=FIELD,
                indicatorforeground=GOLD, upperbordercolor=BORDER, lowerbordercolor=BORDER)
    s.map('TCheckbutton', background=[('active', BG)], indicatorbackground=[('selected', FIELD), ('active', HOVER)])
    s.configure('TRadiobutton', background=BG, foreground=TEXT, indicatorbackground=FIELD,
                indicatorforeground=GOLD, upperbordercolor=BORDER, lowerbordercolor=BORDER)
    s.map('TRadiobutton', background=[('active', BG)], indicatorbackground=[('selected', FIELD), ('active', HOVER)])
    s.configure('Horizontal.TScale', background=GOLD, troughcolor=FIELD, bordercolor=BORDER,
                lightcolor=GOLD, darkcolor=GOLD)
    s.configure('Horizontal.TProgressbar', background=GOLD, troughcolor=FIELD, bordercolor=BORDER,
                lightcolor=GOLD, darkcolor=GOLD, thickness=10)
    for w in ('TEntry', 'TCombobox', 'TSpinbox'):
        s.configure(w, fieldbackground=FIELD, foreground=TEXT, background=PANEL, bordercolor=BORDER,
                    arrowcolor=GOLD, insertcolor=TEXT, lightcolor=FIELD, darkcolor=FIELD, padding=(4, 2))
        s.map(w, fieldbackground=[('readonly', FIELD), ('disabled', BG)], foreground=[('disabled', DIM)],
              bordercolor=[('focus', GOLD)], background=[('active', HOVER)], arrowcolor=[('disabled', DIM)],
              selectbackground=[('readonly', FIELD)], selectforeground=[('readonly', TEXT)])
    s.configure('TNotebook', background=BG, bordercolor=BORDER, tabmargins=(2, 4, 2, 0))
    s.configure('TNotebook.Tab', background=PANEL, foreground=SOFT, bordercolor=BORDER, padding=(12, 4),
                lightcolor=PANEL, darkcolor=PANEL)
    s.map('TNotebook.Tab', background=[('selected', BG), ('active', HOVER)],
          foreground=[('selected', GOLD), ('active', TEXT)], expand=[('selected', (1, 1, 1, 0))])
    s.configure('Treeview', background=PANEL, fieldbackground=PANEL, foreground=TEXT, bordercolor=BORDER,
                rowheight=20, lightcolor=PANEL, darkcolor=PANEL)
    s.map('Treeview', background=[('selected', SELECT)], foreground=[('selected', TEXT)])
    s.configure('Treeview.Heading', background=BG, foreground=GOLD, bordercolor=BORDER, relief='flat',
                font=(FAMILY, 9, 'bold'), lightcolor=BG, darkcolor=BG, padding=(4, 3))
    s.map('Treeview.Heading', background=[('active', HOVER)])
    for w in ('Vertical.TScrollbar', 'Horizontal.TScrollbar'):
        s.configure(w, background=PANEL, troughcolor=BG, bordercolor=BG, arrowcolor=MUTED,
                    lightcolor=PANEL, darkcolor=PANEL, gripcount=0)
        s.map(w, background=[('active', HOVER)])
    # plain tk widgets and the lists the comboboxes drop down
    root.configure(background=BG)
    for pattern, value in (('*Toplevel.background', BG), ('*Text.background', FIELD), ('*Text.foreground', TEXT),
                           ('*Text.insertBackground', TEXT), ('*Text.selectBackground', SELECT),
                           ('*Text.highlightThickness', 1), ('*Text.highlightColor', GOLD),
                           ('*Text.highlightBackground', BORDER), ('*Text.relief', 'flat'),
                           ('*Canvas.background', BG), ('*TCombobox*Listbox.background', PANEL),
                           ('*TCombobox*Listbox.foreground', TEXT),
                           ('*TCombobox*Listbox.selectBackground', SELECT),
                           ('*TCombobox*Listbox.selectForeground', TEXT), ('*TCombobox*Listbox.font', FONT)):
        root.option_add(pattern, value)
    s.configure('Swatch.TLabel', relief='solid', borderwidth=1, width=4)
    # the sidebar, the gold Play / Install button, and the cards on Home and GameBanana
    side = sidebar_color()
    ink = accent_ink()
    s.configure('Sidebar.TFrame', background=side)
    s.configure('Sidebar.TLabel', background=side, foreground=SOFT)
    s.configure('SidebarTitle.TLabel', background=side, foreground=GOLD, font=(FAMILY, 12, 'bold'))
    s.configure('SidebarMuted.TLabel', background=side, foreground=MUTED, font=(FAMILY, 8))
    s.configure('Gold.TButton', background=GOLD, foreground=ink, bordercolor=GOLD, padding=(16, 8),
                lightcolor=GOLD, darkcolor=GOLD, focusthickness=1, font=(FAMILY, 9, 'bold'))
    s.map('Gold.TButton', background=[('disabled', BG), ('pressed', mix(GOLD, '#000000', 0.18)),
                                     ('active', mix(GOLD, '#ffffff', 0.18))],
          foreground=[('disabled', DIM), ('pressed', ink), ('active', ink)],
          bordercolor=[('disabled', BORDER), ('active', GOLD)])
    # (no border: RoundCard draws the card's outline; this style is also every row inside a card, and a border here
    #  drew a square box around each of them)
    s.configure('Card.TFrame', background=PANEL, relief='flat', borderwidth=0, lightcolor=PANEL, darkcolor=PANEL)
    s.configure('Card.TLabel', background=PANEL, foreground=TEXT)
    s.configure('CardMuted.TLabel', background=PANEL, foreground=MUTED)
    s.configure('CardTitle.TLabel', background=PANEL, foreground=TEXT, font=(FAMILY, 10, 'bold'))
    s.configure('CardValue.TLabel', background=PANEL, foreground=GOLD, font=(FAMILY, 22, 'bold'))
    s.configure('CardWarn.TLabel', background=PANEL, foreground=WARN)
    s.configure('Banner.TFrame', background=PANEL)
    s.configure('BannerTitle.TLabel', background=PANEL, foreground=GOLD, font=(FAMILY, 20, 'bold'))
    s.configure('BannerSub.TLabel', background=PANEL, foreground=SOFT, font=(FAMILY, 11))
    s.configure('CardTitle.TLabel', font=(FAMILY, 12, 'bold'))
    dark_title_bar(root)
    root.bind_class('Toplevel', '<Map>', _mapped, add='+')
    install_message_boxes()


# pills, chips and rounded cards, redrawn when the colours change
_drawn = []


def _track(widget):
    _drawn.append(widget)


def round_rect(canvas, x1, y1, x2, y2, r, **kw):
    """A pill or a rounded rectangle on a canvas (Tk has no rounded widget)."""
    r = max(0, min(int(r), int(x2 - x1) // 2, int(y2 - y1) // 2))
    if r < 2:
        return canvas.create_rectangle(x1, y1, x2, y2, **kw)
    points = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **kw)


def wheel_steps(delta=0, num=None, acc=0):
    """(steps, acc) for one wheel event. steps is what a list's yview_scroll wants (negative moves up).

    Windows sends delta 120 for one notch and smaller numbers for a trackpad; those add up until they
    make a notch. Linux sends Button-4 (up) and Button-5 (down) with no delta.
    """
    if num == 4:
        return -1, 0
    if num == 5:
        return 1, 0
    try:
        delta = int(delta or 0)
    except (TypeError, ValueError):
        return 0, acc
    if delta == 0:
        return 0, acc
    acc += delta
    if abs(acc) < 120:
        return 0, acc
    notches = int(acc / 120)          # toward zero, so a negative trackpad delta stays negative
    return -notches, acc - notches * 120


def attach_wheel(widget, scroll, cover_children=False):
    """The wheel scrolls this list while the pointer is over it.

    scroll(steps) moves the list (negative is up). cover_children: the list is a canvas with cards drawn
    on it, so the wheel has to work over those too, and only while the pointer is inside (other pages keep
    theirs). A burst of wheel events becomes one scroll on the next idle, instead of a redraw per notch.
    """
    state = {'acc': 0, 'pending': 0, 'job': None, 'on': False}

    def flush():
        state['job'] = None
        steps, state['pending'] = state['pending'], 0
        if steps and (state['on'] or not cover_children):
            try:
                scroll(steps)
            except tk.TclError:
                pass

    def on_wheel(event):
        if cover_children and not state['on']:
            return
        steps, state['acc'] = wheel_steps(getattr(event, 'delta', 0), getattr(event, 'num', None), state['acc'])
        if not steps:
            return 'break'
        state['pending'] += steps
        if state['job'] is None:
            try:
                state['job'] = widget.after_idle(flush)
            except tk.TclError:
                flush()
        return 'break'

    if not cover_children:
        # the event hits this widget itself (a list). 'break' keeps its own binding from scrolling a second time
        for seq in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
            widget.bind(seq, on_wheel, add='+')
        return

    def inside():
        try:
            x, y = widget.winfo_pointerxy()
            w = widget.winfo_containing(x, y)
        except tk.TclError:
            return False
        while w is not None:
            if w == widget:
                return True
            w = getattr(w, 'master', None)
        return False

    def grab(_e=None):
        state['on'] = True
        for seq in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
            try:
                widget.unbind_all(seq)
            except tk.TclError:
                pass
            widget.bind_all(seq, on_wheel)

    def drop():
        state['on'] = False
        state['acc'] = 0
        for seq in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
            try:
                widget.unbind_all(seq)
            except tk.TclError:
                pass

    def leave(_e=None):
        # Leave also fires when the pointer moves onto a card. Check again once that move has landed.
        try:
            widget.after_idle(lambda: drop() if not inside() else None)
        except tk.TclError:
            drop()

    widget.bind('<Enter>', grab, add='+')
    widget.bind('<Leave>', leave, add='+')
    widget.bind('<Map>', lambda _e: grab() if inside() else None, add='+')
    widget.bind('<Unmap>', lambda _e: drop(), add='+')
    widget.bind('<Destroy>', lambda _e: drop(), add='+')


def clip_canvas(canvas):
    """Windows does not clip a window drawn inside a canvas, so a fast scroll leaves copies of the pictures.
    Asking the canvas to clip its children keeps those copies inside the list. Other systems already clip."""
    if os.name != 'nt':
        return

    def apply(_e=None):
        try:
            hwnd = canvas.winfo_id()
            user = ctypes.windll.user32
            style = user.GetWindowLongW(hwnd, -16) | 0x02000000 | 0x04000000   # CLIPCHILDREN, CLIPSIBLINGS
            user.SetWindowLongW(hwnd, -16, style)
            user.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0027)   # NOSIZE | NOMOVE | NOZORDER | FRAMECHANGED
        except (AttributeError, OSError, tk.TclError):
            pass
    canvas.bind('<Map>', apply, add='+')
    try:
        if canvas.winfo_ismapped():
            apply()
    except tk.TclError:
        pass


class FlowBar(ttk.Frame):
    """A row of buttons that wraps onto the next line when the window is too narrow to keep them all."""

    def __init__(self, master, **kw):
        super().__init__(master, **kw)
        self._width = 0
        self.bind('<Configure>', self._on_configure)

    def _on_configure(self, event):
        if event.width < 2:
            return
        if getattr(self, '_laying', False):
            self._pending = event.width
            return
        if event.width == self._width:
            return
        self._width = event.width
        self._layout(event.width)
        pending = getattr(self, '_pending', None)
        self._pending = None
        if pending and pending != self._width and pending > 1:
            self._width = pending
            self._layout(pending)

    def _layout(self, width):
        if getattr(self, '_laying', False):
            return
        self._laying = True
        try:
            rows = getattr(self, '_rows', [])
            # (in the order they were added: winfo_children follows the drawing order, which raising them changes)
            now = [c for c in self.winfo_children() if c not in rows and c.winfo_exists()]
            kids = [c for c in getattr(self, '_order', []) if c in now]
            kids += [c for c in now if c not in kids]
            self._order = kids
            for child in kids:
                try:
                    child.pack_forget()
                except tk.TclError:
                    pass
                try:
                    child.grid_forget()
                except tk.TclError:
                    pass
            for row in rows:
                try:
                    row.destroy()
                except tk.TclError:
                    pass
            self._rows = []
            try:
                style = self.cget('style')
            except tk.TclError:
                style = ''
            current = None
            used = 0
            self.update_idletasks()               # (once for every button's size: per button it re-lays out the page)
            for child in kids:
                if getattr(child, '_hidden', False):          # (left out by a search)
                    continue
                w = max(child.winfo_reqwidth(), 1) + 8
                if current is None or (used and used + w > width):
                    current = ttk.Frame(self, style=style) if style else ttk.Frame(self)
                    current.pack(anchor='w', fill='x')
                    self._rows.append(current)
                    used = 0
                child.pack(in_=current, side='left', padx=(0, 8), pady=4)
                # (the row was made after the button, so it is drawn on top of it: raise the button over it. Tk's
                #  raise, as a canvas's own lift() moves its drawings, not the widget)
                child.tk.call('raise', child._w, current._w)
                used += w
            self.update_idletasks()
        finally:
            self._laying = False
        bubble_fit(self)


class PillButton(tk.Canvas):
    """A rounded button: bold text, extra padding, a hover colour. primary: the gold one."""

    def __init__(self, master, text, command=None, primary=False, fill=None, canvas_bg=None, state='normal'):
        self._canvas_bg = canvas_bg or BG
        super().__init__(master, height=36, highlightthickness=0, background=self._canvas_bg,
                         borderwidth=0, cursor='hand2')
        self._text = text
        self._command = command
        self._primary = primary
        self._fill = fill
        self._disabled = state == 'disabled'
        self._hover = False
        self._selected = False
        _track(self)
        self.bind('<Enter>', self._enter)
        self.bind('<Leave>', self._leave)
        self.bind('<Button-1>', self._press)
        self.bind('<Configure>', lambda _e: self.redraw())
        super().configure(width=self._needed())
        self.redraw()

    def _needed(self):
        return max(84, 28 + len(self._text) * 8)

    def _enter(self, _e=None):
        self._hover = True
        self.redraw()

    def _leave(self, _e=None):
        self._hover = False
        self.redraw()

    def _press(self, _e=None):
        if self._disabled or self._command is None:
            return
        self._command()

    def set_state(self, state):
        self._disabled = state == 'disabled'
        super().configure(cursor='arrow' if self._disabled else 'hand2')
        self.redraw()

    def instate(self, states):
        return self._disabled if 'disabled' in states else not self._disabled

    def __getitem__(self, key):
        if key == 'state':
            return 'disabled' if self._disabled else 'normal'
        if key == 'text':
            return self._text
        raise KeyError(key)

    def __setitem__(self, key, value):
        if key == 'state':
            self.set_state(value)
            return
        if key == 'text':
            self._text = value
            super().configure(width=self._needed())
            self.redraw()
            return
        raise KeyError(key)

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            kw.update(cnf)
        if 'state' in kw:
            self.set_state(kw.pop('state'))
        if 'text' in kw:
            self._text = kw.pop('text')
            super().configure(width=self._needed())
        if 'style' in kw:
            self._primary = kw.pop('style') == 'Gold.TButton'
        if 'command' in kw:
            self._command = kw.pop('command')
        self.redraw()
        if kw:
            return super().configure(**kw)

    config = configure

    def set_selected(self, on):
        self._selected = bool(on)
        self.redraw()

    def redraw(self):
        self.delete('all')
        w = self.winfo_width()
        if w < 4:
            w = self._needed()
        h = self.winfo_height()
        if h < 4:
            h = 34
        if self._disabled:
            fill, ink = BG, DIM
        elif self._selected or self._primary:
            fill = mix(GOLD, '#ffffff', 0.16) if self._hover else GOLD
            ink = accent_ink()
        else:
            fill = self._fill or PANEL
            if self._hover:
                fill = mix(fill, TEXT, 0.14)
            ink = TEXT
        try:
            super().configure(background=self._canvas_bg)
        except tk.TclError:
            return
        round_rect(self, 1, 1, w - 2, h - 2, h // 2, fill=fill, outline=fill)
        self.create_text(w / 2, h / 2, text=self._text, fill=ink, font=(FAMILY, 9, 'bold'))


class Chip(tk.Canvas):
    """A rounded count. One line, or a label with the number under it so three chips can share one width."""

    def __init__(self, master, text, fill=None, lines=None):
        self._fill = fill or mix(PANEL, GOLD, 0.28)
        self._lines = tuple(lines) if lines else (text,)
        self._text = text
        tall = len(self._lines) > 1
        super().__init__(master, height=40 if tall else 24, highlightthickness=0, background=PANEL, borderwidth=0)
        _track(self)
        super().configure(width=88 if tall else max(72, 20 + len(text) * 7))
        self.bind('<Configure>', lambda _e: self.redraw())
        self.redraw()

    def set_text(self, text):
        self._text = text
        self._lines = (text,)
        super().configure(width=max(72, 20 + len(text) * 7), height=24)
        self.redraw()

    def redraw(self):
        self.delete('all')
        tall = len(self._lines) > 1
        w = self.winfo_width()
        if w < 4:
            w = 88 if tall else max(72, 20 + len(self._text) * 7)
        h = self.winfo_height()
        if h < 4:
            h = 36 if tall else 22
        try:
            super().configure(background=PANEL)
        except tk.TclError:
            return
        round_rect(self, 1, 1, w - 2, h - 2, h // 2, fill=self._fill, outline=self._fill)
        if tall:
            self.create_text(w / 2, h * 0.34, text=self._lines[0], fill=TEXT, font=(FAMILY, 8, 'bold'))
            self.create_text(w / 2, h * 0.70, text=self._lines[1], fill=TEXT, font=(FAMILY, 9, 'bold'))
        else:
            self.create_text(w / 2, h / 2, text=self._lines[0], fill=TEXT, font=(FAMILY, 8, 'bold'))


class RoundCard(tk.Frame):
    """A rounded card. Put the contents in .inner.

    The inner frame is packed, so the card's height is the real height of what is in it.
    The canvas is only the rounded background; it does not set anyone's height.
    """

    def __init__(self, master, radius=18, padding=12):
        super().__init__(master, background=BG, highlightthickness=0, bd=0)
        self.radius = radius
        self.canvas = tk.Canvas(self, highlightthickness=0, background=BG, borderwidth=0, height=1)
        self.canvas.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.inner = ttk.Frame(self, style='Card.TFrame', padding=padding)
        self.inner.pack(fill='both', expand=True, padx=3, pady=3)
        self.inner.lift()
        _track(self)
        self.bind('<Configure>', lambda _e: self.redraw())
        self.inner.bind('<Configure>', self._fit)

    def _fit(self, _e=None):
        self.redraw()

    def redraw(self):
        try:
            w = max(self.winfo_width(), 20)
            h = max(self.winfo_height(), 20)
        except tk.TclError:
            return
        self.canvas.configure(width=w, height=h, background=BG)
        self.canvas.delete('card')
        round_rect(self.canvas, 2, 2, w - 2, h - 2, self.radius, fill=PANEL, outline=mix(BORDER, GOLD, 0.4),
                   width=1, tags='card')


class EvenRow(ttk.Frame):
    """One row of widgets, each the same width, the same gap, and none wider than this row.

    The width comes from the row's own Configure event (the card's real width), not from how
    wide the text would like to be.
    """

    def __init__(self, master, gap=6, **kw):
        super().__init__(master, **kw)
        self.gap = gap
        self._width = 0
        self.bind('<Configure>', self._on_configure)

    def _on_configure(self, event):
        if event.width < 2 or event.width == self._width:
            return
        self._width = event.width
        self.layout(event.width)

    def layout(self, width):
        kids = [w for w in self.winfo_children() if w.winfo_exists()]
        n = len(kids)
        if n < 1 or width < 2:
            return
        slot = max(1, (width - self.gap * (n - 1)) // n)
        for i in range(8):
            self.columnconfigure(i, minsize=0, weight=0, uniform='')
        for i, child in enumerate(kids):
            try:
                child.configure(width=slot)
            except tk.TclError:
                pass
            child.grid(row=0, column=i, sticky='nsew', padx=(0 if i == 0 else self.gap, 0))
            self.columnconfigure(i, minsize=slot, weight=1)
        bubble_fit(self)


class StatsRow(EvenRow):
    """Likes, downloads and views: one shared chip style, equal width, equal gaps, text centered."""

    def __init__(self, master):
        super().__init__(master, gap=6, style='Card.TFrame')

    def show(self, card):
        self._card = card
        for w in self.winfo_children():
            w.destroy()
        self._width = 0
        fill = mix(PANEL, GOLD, 0.30)
        bits = (('Likes', card.get('likes')), ('Downloads', card.get('downloads')), ('Views', card.get('views')))
        for label, n in bits:
            value = f'{n:,}' if isinstance(n, int) else '-'
            Chip(self, f'{label} {value}', fill=fill, lines=(label, value))
        self.layout(self.winfo_width())


def bubble_fit(widget):
    """Ask every rounded card above widget to measure its contents again."""
    seen = set()
    w = getattr(widget, 'master', None)
    while w is not None and id(w) not in seen:
        seen.add(id(w))
        fit = getattr(w, '_fit', None)
        if callable(fit):
            fit()
        w = getattr(w, 'master', None)


def watch_wrap(frame, labels):
    """Keep each label's wrapping inside the frame. Runs again whenever the frame's width changes."""
    def fit(_event=None):
        try:
            width = frame.winfo_width()
        except tk.TclError:
            return
        if width < 20:
            return
        wrap = max(40, width - 28)
        for label in labels:
            try:
                box = label.master.winfo_width()       # (a label in a card: never wider than the card's inside)
                label.configure(wraplength=min(wrap, box - 4) if box > 60 else wrap)
            except tk.TclError:
                pass
    frame.bind('<Configure>', fit, add='+')
    for master in {label.master for label in labels} - {frame}:
        master.bind('<Configure>', fit, add='+')     # (cards get their width after the page does)
    try:
        fit(type('E', (), {'width': frame.winfo_width()})())
    except tk.TclError:
        pass


def on_typing(var, run, wait=250):
    """Runs run() once typing in var's box pauses for wait ms (a search over many buttons is not redone per key)."""
    job = []

    def later(*_):
        widget = var._root
        if job:
            widget.after_cancel(job.pop())
        job.append(widget.after(wait, run))
    var.trace_add('write', later)


class ListTools(ttk.Frame):
    """Search and Sort over a FlowBar of buttons, with a count: buttons not matching are hidden, the rest put in the
    order picked. set_items([(button, name, age)]): age is when it was added (bigger is newer), or a file's date."""
    SORTS = ('A to Z', 'Z to A', 'Newest first', 'Oldest first')

    def __init__(self, master, bar, sort='A to Z', on_sort=None):
        super().__init__(master, style='Card.TFrame')
        self.bar, self.items, self.on_sort = bar, [], on_sort
        ttk.Label(self, text='Search', style='Card.TLabel').pack(side='left')
        self.search = tk.StringVar()
        ttk.Entry(self, textvariable=self.search, width=28).pack(side='left', padx=(8, 0))
        ttk.Label(self, text='Sort', style='Card.TLabel').pack(side='left', padx=(14, 0))
        self.sort = tk.StringVar(value=sort if sort in self.SORTS else self.SORTS[0])
        ttk.Combobox(self, textvariable=self.sort, values=self.SORTS, width=13, state='readonly').pack(
            side='left', padx=(6, 0))
        self.count = ttk.Label(self, text='', style='CardMuted.TLabel')
        self.count.pack(side='left', padx=(10, 0))
        on_typing(self.search, self.apply)
        self.sort.trace_add('write', lambda *_: (self.apply(), self.on_sort and self.on_sort(self.sort.get())))

    def set_items(self, items):
        self.items = list(items)
        self.apply()

    def apply(self):
        words = self.search.get().lower().split()
        how = self.sort.get()
        if how in ('Newest first', 'Oldest first'):
            ordered = sorted(self.items, key=lambda it: it[2], reverse=how == 'Newest first')
        else:
            ordered = sorted(self.items, key=lambda it: it[1].lower(), reverse=how == 'Z to A')
        shown = 0
        for button, name, _age in self.items:
            button._hidden = not all(w in name.lower() for w in words)
            shown += not button._hidden
        total = len(self.items)
        self.count.configure(text=f'{shown} of {total}' if words else f'{total} song{"s" * (total != 1)}')
        self.bar._order = [it[0] for it in ordered]
        self.bar._width = 0
        try:
            self.bar._layout(max(self.bar.winfo_width(), 300))
        except tk.TclError:
            pass


def pill(parent, text, command=None, kind=0, state='normal', canvas_bg=None):
    """A pill button. kind 0 is the gold one; 1, 2 and 3 are the alternating tints used along a row."""
    fills = (None, mix(PANEL, GOLD, 0.22), mix(PANEL, SELECT, 0.45), mix(PANEL, HOVER, 0.8))
    return PillButton(parent, text=text, command=command, primary=(kind == 0),
                      fill=fills[kind % 4], canvas_bg=canvas_bg or BG, state=state)


def section(parent, title):
    """A rounded card and the frame to put its contents in. Pack or grid the card.

    The body does not stretch a middle column: a note after a spinbox stays next to it.
    """
    card = RoundCard(parent, radius=16, padding=(12, 10))
    ttk.Label(card.inner, text=title, style='CardTitle.TLabel').pack(anchor='w', pady=(0, 8))
    body = ttk.Frame(card.inner, style='Card.TFrame')
    body.pack(fill='x', pady=(0, 4))
    return card, body


def scroll_frame(parent):
    """(outer, inner). outer fills the page; inner is the scrolled contents, so a long page is not cut off."""
    outer = ttk.Frame(parent)
    canvas = tk.Canvas(outer, highlightthickness=0, background=BG, borderwidth=0)
    bar = ttk.Scrollbar(outer, command=canvas.yview)
    canvas.configure(yscrollcommand=bar.set)
    bar.pack(side='right', fill='y')
    canvas.pack(side='left', fill='both', expand=True)
    inner = ttk.Frame(canvas, padding=16)
    win = canvas.create_window(0, 0, window=inner, anchor='nw')

    def fit_inner(_e=None):
        try:
            canvas.configure(scrollregion=canvas.bbox('all') or (0, 0, 0, 0))
        except tk.TclError:
            pass

    def fit_width(event):
        try:
            canvas.itemconfigure(win, width=event.width)
        except tk.TclError:
            pass

    inner.bind('<Configure>', fit_inner)
    canvas.bind('<Configure>', fit_width)
    clip_canvas(canvas)
    attach_wheel(outer, lambda steps: canvas.yview_scroll(int(steps), 'units'), cover_children=True)

    class _Bg:
        def redraw(_self):
            try:
                canvas.configure(background=BG)
            except tk.TclError:
                pass

    _track(_Bg())
    return outer, inner
