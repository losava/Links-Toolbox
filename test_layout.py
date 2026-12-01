"""Nothing on Settings or the Save editor draws over a neighbour or past its box.

    python test_layout.py
"""
import importlib.machinery
import os
import sys
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import theme


def load_pyw(name):
    path = str(Path(__file__).resolve().parent / (name + '.pyw'))
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    loader.exec_module(module)
    return module


def box(widget):
    x, y = widget.winfo_rootx(), widget.winfo_rooty()
    return x, y, x + widget.winfo_width(), y + widget.winfo_height()


def _inside(inner, outer):
    ix1, iy1, ix2, iy2 = box(inner)
    ox1, oy1, ox2, oy2 = box(outer)
    return ix1 >= ox1 - 2 and iy1 >= oy1 - 2 and ix2 <= ox2 + 2 and iy2 <= oy2 + 2


def overlap_area(a, b):
    ax1, ay1, ax2, ay2 = box(a)
    bx1, by1, bx2, by2 = box(b)
    width = min(ax2, bx2) - max(ax1, bx1)
    height = min(ay2, by2) - max(ay1, by1)
    if width <= 0 or height <= 0:
        return 0
    return width * height


def outside(child, parent):
    """True when child sticks out of parent by more than a border pixel."""
    cx1, cy1, cx2, cy2 = box(child)
    px1, py1, px2, py2 = box(parent)
    return cx1 < px1 - 3 or cy1 < py1 - 3 or cx2 > px2 + 3 or cy2 > py2 + 3


def short_fields(widget):
    """Entries, spinboxes and pills that have been squeezed shorter than they asked to be."""
    found = []

    def walk(w):
        for child in w.winfo_children():
            try:
                if not child.winfo_ismapped() or child.winfo_width() <= 2:
                    walk(child)
                    continue
                kind = child.winfo_class()
                if kind in ('TEntry', 'Entry', 'TSpinbox', 'TCombobox') or isinstance(child, theme.PillButton):
                    need = child.winfo_reqheight()
                    if need > 2 and child.winfo_height() + 1 < need:
                        found.append(f'{kind} height {child.winfo_height()} < requested {need}')
            except tk.TclError:
                continue
            walk(child)
    walk(widget)
    return found


def problems(widget):
    """Sibling overlaps, and children that draw past a parent that is not a scrolling canvas."""
    found = []

    def walk(w):
        kids = []
        for child in w.winfo_children():
            try:
                mapped = child.winfo_ismapped() and child.winfo_width() > 2 and child.winfo_height() > 2
            except tk.TclError:
                continue
            if not mapped:
                walk(child)
                continue
            scrolling = isinstance(w, tk.Canvas) and not hasattr(w.master, '_fit')
            card = isinstance(w, tk.Canvas) and hasattr(w.master, '_fit')
            if card and child.winfo_height() > w.winfo_height() + 4:
                found.append(f'{child.winfo_class()} taller than its card ({child.winfo_height()} > {w.winfo_height()})')
            if not scrolling and not card and outside(child, w):
                found.append(f'{child.winfo_class()} past {w.winfo_class()}')
            kids.append(child)
            walk(child)
        if isinstance(w, tk.Canvas):
            return
        if getattr(w, 'canvas', None) is not None:
            kids = [c for c in kids if c is not w.canvas]
        for i, a in enumerate(kids):
            for b in kids[i + 1:]:
                # the rounded card's canvas is the background, placed under the contents
                if a.winfo_manager() == 'place' or b.winfo_manager() == 'place':
                    continue
                # a button packed into a row frame is still a child of the bar, so its box
                # sits inside that row. That is not two controls drawn on top of each other.
                if overlap_area(a, b) > 12 and not _inside(a, b) and not _inside(b, a):
                    found.append(f'{a.winfo_class()} overlaps {b.winfo_class()}')
    walk(widget)
    return found


def test_settings_and_save_editor():
    import importlib.util
    toolbox = load_pyw('toolbox')
    toolbox.load_tools()
    root = tk.Tk()
    theme.apply(root)
    # smaller than the normal minimum, so the narrow pass is a real narrow window
    root.minsize(640, 480)
    failed = None
    try:
        app = toolbox.Toolbox(root)
        root.update()
        for width, height in ((1100, 760), (700, 640)):
            root.geometry(f'{width}x{height}')
            root.update()
            app.show('settings')
            for tab in (app.folders, app.look, app.updates):
                app.book.select(tab)
                root.update()
                bad = problems(tab) + short_fields(tab)
                assert not bad, f'settings {width}x{height}: {bad[:6]}'
            app.show('cheats')
            root.update()
            bad = problems(app.cheats) + short_fields(app.cheats)
            assert not bad, f'cheats {width}x{height}: {bad[:6]}'
            app.show('saves')
            root.update()
            for i in range(4):
                app.saves.book.select(i)
                root.update()
                name = app.saves.book.tab(i, 'text')
                bad = problems(app.saves) + short_fields(app.saves)
                assert not bad, f'save editor {name} {width}x{height}: {bad[:6]}'
    except AssertionError as err:
        failed = err
    finally:
        try:
            root.destroy()
        except tk.TclError:
            pass
    if failed:
        print(failed)
        os._exit(1)
    print('ok layout')
    os._exit(0)


if __name__ == '__main__':
    test_settings_and_save_editor()
