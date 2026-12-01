"""Browse Ocarina of Time mods on GameBanana and install one through the mod loader.

Game id 26242 (https://gamebanana.com/games/26242). The list, the search and the pictures come from
GameBanana's public API. Installing uses mod_loader.gamebanana_mod, gamebanana_files and
gamebanana_download (the MD5 check and the virus-scan result), then the same import as a dropped file.

List pictures are JPEG or WebP. Tk shows PNG and GIF only, so they are decoded with Pillow when it is
there, else jpeg_win for a plain JPEG, and kept in a small cache under the toolbox folder. Nothing is
fetched on the window's own thread.
"""
import hashlib
import html
import json
import os
import queue
import re
import sys
import threading
import time
import tkinter as tk
import urllib.parse
import urllib.request
from pathlib import Path
from tkinter import ttk

import theme

GAME_ID = 26242
GAME_PAGE = 'https://gamebanana.com/games/26242'
INDEX = 'https://gamebanana.com/apiv11/Mod/Index'
SEARCH = 'https://gamebanana.com/apiv11/Util/Search/Results'
# Index records leave out the download count. One Core call returns it for the whole page.
COUNTS = 'https://api.gamebanana.com/Core/Item/Data'
PER_PAGE = 12
FEATURED_PAGE = 8
SORTS = (
    ('newest', 'Newest', 'Generic_Newest'),
    ('liked', 'Most liked', 'Generic_MostLiked'),
    ('downloaded', 'Most downloaded', 'Generic_MostDownloaded'),
    ('viewed', 'Most viewed', 'Generic_MostViewed'),
)
CACHE_FILES = 300
CACHE_BYTES = 64 * 1024 * 1024
CACHE_AGE = 30 * 24 * 3600


def fetch_bytes(url):
    """The bytes at url, as Link's Tool Box. Raises OSError when the site cannot be reached."""
    req = urllib.request.Request(url, headers={'User-Agent': "Link's Tool Box"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def read_json(raw):
    if isinstance(raw, bytes):
        raw = raw.decode('utf-8-sig')
    return json.loads(raw)


def index_url(sort, page, per_page=PER_PAGE, featured=False):
    """The mod list for this game, one sort and one page. featured: only mods GameBanana has featured."""
    q = [('_aFilters[Generic_Game]', str(GAME_ID)), ('_sSort', sort),
         ('_nPage', str(page)), ('_nPerpage', str(per_page))]
    if featured:
        q.append(('_aFilters[Generic_WasFeatured]', 'true'))
    return INDEX + '?' + urllib.parse.urlencode(q)


def search_url(text, page, per_page=PER_PAGE):
    """Search mods of this game. The parameter is _sSearchString (the other spelling is not a search)."""
    q = [('_sModelName', 'Mod'), ('_sSearchString', text), ('_idGameRow', str(GAME_ID)),
         ('_nPage', str(page)), ('_nPerpage', str(per_page))]
    return SEARCH + '?' + urllib.parse.urlencode(q)


def counts_url(ids):
    """One call for the download count of each mod id, in the same order."""
    q = []
    for i in ids:
        q += [('itemtype[]', 'Mod'), ('itemid[]', str(i)), ('fields[]', 'downloads')]
    return COUNTS + '?' + urllib.parse.urlencode(q) + '&format=json'


def thumb_url(rec):
    """The small preview picture, or '' when the mod has none."""
    images = ((rec.get('_aPreviewMedia') or {}).get('_aImages') or [])
    for img in images:
        if not isinstance(img, dict):
            continue
        base = (img.get('_sBaseUrl') or '').rstrip('/')
        name = img.get('_sFile220') or img.get('_sFile100') or img.get('_sFile')
        if base and name:
            return base + '/' + str(name).lstrip('/')
    return ''


def _count(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def parse_record(rec):
    """One list row as the card shows it, or None when it is not a mod. Downloads stay None when the list
    left them out: a later call fills them in. Never a made-up number."""
    if not isinstance(rec, dict) or not rec.get('_idRow'):
        return None
    author = rec.get('_aSubmitter') if isinstance(rec.get('_aSubmitter'), dict) else {}
    mid = rec['_idRow']
    return {
        'id': mid,
        'name': rec.get('_sName') or 'Mod',
        'author': author.get('_sName') or 'Unknown',
        'url': rec.get('_sProfileUrl') or f'https://gamebanana.com/mods/{mid}',
        'version': rec.get('_sVersion') or '',
        'likes': _count(rec.get('_nLikeCount')),
        'views': _count(rec.get('_nViewCount')),
        'downloads': _count(rec.get('_nDownloadCount')),
        'featured': bool(rec.get('_bWasFeatured')),
        'rated': bool(rec.get('_bHasContentRatings')),
        'thumb': thumb_url(rec),
        'description': short_blurb(rec.get('_sDescription') or rec.get('_sExcerpt') or ''),
    }


def parse_page(doc):
    """{'records', 'count', 'per_page', 'complete'} from an Index or Search reply."""
    if not isinstance(doc, dict) or not isinstance(doc.get('_aRecords'), list):
        raise ValueError('GameBanana sent something that is not a mod list.')
    meta = doc.get('_aMetadata') if isinstance(doc.get('_aMetadata'), dict) else {}
    records = [c for c in (parse_record(r) for r in doc['_aRecords']) if c]
    try:
        count = int(meta.get('_nRecordCount') or 0)
    except (TypeError, ValueError):
        count = 0
    try:
        per = int(meta.get('_nPerpage') or 0)
    except (TypeError, ValueError):
        per = 0
    return {'records': records, 'count': count, 'per_page': per, 'complete': bool(meta.get('_bIsComplete'))}


def page_count(count, per_page):
    if count <= 0 or per_page <= 0:
        return 1
    return (count + per_page - 1) // per_page


def list_mods(sort, page, per_page=PER_PAGE, fetch=None, featured=False):
    fetch = fetch or fetch_bytes
    return parse_page(read_json(fetch(index_url(sort, page, per_page, featured=featured))))


def search_mods(text, page, per_page=PER_PAGE, fetch=None):
    fetch = fetch or fetch_bytes
    return parse_page(read_json(fetch(search_url(text, page, per_page))))


def featured_mods(per_page=FEATURED_PAGE, fetch=None):
    return list_mods('Generic_Newest', 1, per_page, fetch=fetch, featured=True)


def parse_counts(doc, ids):
    """{id: download count or None} from the Core reply (a list of one-number lists, in the same order)."""
    out = {i: None for i in ids}
    rows = doc if isinstance(doc, list) else []
    for i, row in zip(ids, rows):
        n = row[0] if isinstance(row, list) and row else row
        if isinstance(n, int) and not isinstance(n, bool):
            out[i] = n
    return out


def download_counts(ids, fetch=None):
    """The download count of each id. Missing or failed stays None (shown as a dash, not a guess)."""
    if not ids:
        return {}
    fetch = fetch or fetch_bytes
    try:
        doc = read_json(fetch(counts_url(ids)))
    except (OSError, ValueError):
        return {i: None for i in ids}
    return parse_counts(doc, ids)


def image_to_png(data, max_edge=440):
    """JPEG, WebP, GIF or PNG bytes as a PNG Tk can show, shrunk to max_edge. None when nothing here can decode it."""
    if not data:
        return None
    png = _pillow_png(data, max_edge)
    if png:
        return png
    if data[:2] == b'\xff\xd8':
        try:
            import jpeg_win
            return jpeg_win.jpeg_to_png(data)
        except Exception:
            return None
    return None


def _pillow_png(data, max_edge):
    try:
        import io
        from PIL import Image
        im = Image.open(io.BytesIO(data))
        im.load()
        if im.mode not in ('RGB', 'RGBA'):
            im = im.convert('RGBA')
        im.thumbnail((max_edge, max_edge))
        out = io.BytesIO()
        im.save(out, 'PNG')
        return out.getvalue()
    except Exception:
        return None


def cache_dir():
    """Pictures already fetched. Not part of the download: the folder is made when the first picture is saved."""
    import nxsave
    return nxsave.HERE / 'cache' / 'gamebanana'


def cache_path(folder, url):
    name = hashlib.sha256(url.encode('utf-8')).hexdigest()[:32] + '.png'
    return Path(folder) / name


def prune_cache(folder, max_files=CACHE_FILES, max_bytes=CACHE_BYTES, max_age=CACHE_AGE, now=None):
    """Drops the oldest pictures once the cache is too big or too old. The folder itself stays."""
    folder = Path(folder)
    now = time.time() if now is None else now
    files = sorted((p for p in folder.glob('*.png') if p.is_file()), key=lambda p: p.stat().st_mtime)
    keep = []
    for p in files:
        try:
            old = now - p.stat().st_mtime > max_age
        except OSError:
            continue
        if old:
            p.unlink(missing_ok=True)
        else:
            keep.append(p)
    total = 0
    sized = []
    for p in keep:
        try:
            n = p.stat().st_size
        except OSError:
            continue
        sized.append((p, n))
        total += n
    while sized and (len(sized) > max_files or total > max_bytes):
        p, n = sized.pop(0)
        total -= n
        try:
            p.unlink(missing_ok=True)
        except OSError:
            pass


def cached_png(url, fetch, folder):
    """PNG bytes for url, from folder when already saved, else fetched and decoded. None when it cannot be shown.
    A failure is not saved, so a later try can still work."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = cache_path(folder, url)
    try:
        if path.is_file() and path.stat().st_size > 32:
            return path.read_bytes()
    except OSError:
        pass
    raw = fetch(url)
    if isinstance(raw, str):
        raw = raw.encode('utf-8')
    png = image_to_png(raw)
    if not png:
        return None
    tmp = path.with_suffix('.part')
    tmp.write_bytes(png)
    tmp.replace(path)
    try:
        prune_cache(folder)
    except OSError:
        pass
    return png


_TAGS = re.compile(r'<[^>]*>')
_BBCODE = re.compile(r'\[/?[^\]]+\]')


def plain_text(value):
    """Description text with HTML and BBCode tags taken out, and the gaps collapsed."""
    text = str(value or '')
    text = re.sub(r'(?i)<\s*br\s*/?\s*>', ' ', text)
    text = _TAGS.sub(' ', text)
    text = _BBCODE.sub(' ', text)
    text = html.unescape(text).replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', text).strip()


def short_blurb(value, limit=110):
    """plain_text cut to about two lines, with an ellipsis when something was cut off."""
    text = plain_text(value)
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if ' ' in cut:
        cut = cut.rsplit(' ', 1)[0]
    cut = cut.strip(' .,;:-')
    if not cut:
        cut = text[:limit].rstrip()
    return cut + '…'


# The bottom of the window is this far down the list (1 means the end is already on screen,
# which is also a short first page that does not fill the window).
NEAR_BOTTOM = 0.9


def view_fraction(pair):
    """The bottom edge from a canvas yview() pair. 1 means the end of the list is on screen."""
    try:
        return float(pair[1])
    except (TypeError, ValueError, IndexError):
        return 0.0


def more_wanted(last, loading, page, pages, hold=False, ended=False):
    """True when the list is near the bottom and another page should be fetched.

    loading: a fetch is already running (don't start a second one).
    hold: the last fetch failed; wait until the player scrolls again.
    ended: the last page was empty or already loaded.
    A short first page reports last == 1, so it asks for the next page too.
    """
    if loading or hold or ended or page >= pages:
        return False
    try:
        return float(last) >= NEAR_BOTTOM
    except (TypeError, ValueError):
        return False


def take_new(seen, records):
    """Records whose id is not in seen, in the same order. seen gains those ids."""
    out = []
    for rec in records or []:
        mid = rec.get('id')
        if mid in seen:
            continue
        seen.add(mid)
        out.append(rec)
    return out


def stat_line(card):
    """Likes, downloads and views. A dash where the list did not say."""
    def bit(label, n):
        return f'{label} {n:,}' if isinstance(n, int) else f'{label} -'
    return ' · '.join((bit('Likes', card.get('likes')), bit('Downloads', card.get('downloads')),
                       bit('Views', card.get('views'))))


def _loader_module():
    """mod_loader (a .pyw, already loaded by the toolbox)."""
    if 'mod_loader' in sys.modules:
        return sys.modules['mod_loader']
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mod_loader.pyw')
    spec = importlib.util.spec_from_file_location('mod_loader', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules['mod_loader'] = module
    spec.loader.exec_module(module)
    return module


class Browser(ttk.Frame):
    """The GameBanana page: search, the four lists, pictures, and installing into the toolbox."""

    def __init__(self, master, loader):
        super().__init__(master)
        self.loader = loader          # the mod loader (My Mods): install goes through it
        self.fetch = fetch_bytes
        self.sort = SORTS[0][2]
        self.page_no = 1
        self.query = ''
        self.count = 0
        self.per_page = PER_PAGE
        self._gen = 0
        self._loaded = False
        self._featured = []
        self._featured_i = 0
        self._stat_labels = {}
        self._records = []
        self.view = 'big'          # big: the wide cards. grid: smaller rounded cards
        self._cols = None
        self._scroll_at = 0.0
        self._body_size = None
        self._region_job = None
        self._seen = set()
        self._loading_more = False
        self._more_hold = False
        self._ended = False
        self._feed = 0
        self._more_lbl = None
        self._filling = False
        self._stick_top = False
        self._top_gen = 0
        self._thumb_slots = []
        self._jobs = queue.Queue()
        self._thumbs = queue.Queue()
        self._thumb_thread = None

        head = ttk.Frame(self, padding=(16, 14, 16, 0))
        head.pack(fill='x')
        ttk.Label(head, text='Discover mods', font=(theme.FAMILY, 16, 'bold'), foreground=theme.GOLD).pack(
            side='left')
        theme.PillButton(head, text='Open GameBanana', fill=theme.mix(theme.PANEL, theme.SELECT, 0.35),
                         command=lambda: self.open_url(GAME_PAGE)).pack(side='right')

        paste = ttk.Frame(self, padding=(16, 10, 16, 0))
        paste.pack(fill='x')
        ttk.Label(paste, text='From a link').pack(side='left')
        self.paste_var = tk.StringVar()
        entry = ttk.Entry(paste, textvariable=self.paste_var)
        entry.pack(side='left', fill='x', expand=True, padx=8)
        entry.bind('<Return>', lambda _e: self.add_pasted())
        theme.PillButton(paste, text='Add', primary=True, command=self.add_pasted).pack(side='left')
        ttk.Label(self, text='Paste a mod\'s GameBanana page. The file is checked, then added like any other mod.',
                  foreground=theme.MUTED).pack(anchor='w', padx=16, pady=(4, 0))

        find = ttk.Frame(self, padding=(16, 10, 16, 0))
        find.pack(fill='x')
        self.search_var = tk.StringVar()
        search = ttk.Entry(find, textvariable=self.search_var)
        search.pack(side='left', fill='x', expand=True)
        search.bind('<Return>', lambda _e: self.run_search())
        theme.PillButton(find, text='Search', fill=theme.mix(theme.PANEL, theme.HOVER, 0.5),
                         command=self.run_search).pack(side='left', padx=(8, 0))
        theme.PillButton(find, text='Clear', command=self.clear_search).pack(side='left', padx=(6, 0))

        sorts = theme.FlowBar(self, padding=(16, 10, 16, 0))
        sorts.pack(fill='x')
        self.sort_buttons = {}
        for key, label, sort in SORTS:
            btn = theme.PillButton(sorts, text=label, fill=theme.mix(theme.PANEL, theme.GOLD, 0.18),
                                   command=lambda s=sort: self.pick_sort(s))
            self.sort_buttons[sort] = btn
        self.view_big = theme.PillButton(sorts, text='Big', command=lambda: self.set_view('big'))
        self.view_cards = theme.PillButton(sorts, text='Cards', fill=theme.mix(theme.PANEL, theme.SELECT, 0.4),
                                          command=lambda: self.set_view('grid'))
        self._paint_sort()

        self.status = ttk.Label(self, text='Open this page to load mods.', foreground=theme.MUTED, padding=(16, 8))
        self.status.pack(anchor='w')

        # footer first, so it stays under the whole list (packing it after the list put it on the first card)
        pager = ttk.Frame(self, padding=(16, 10))
        pager.pack(side='bottom', fill='x')
        self.prev_btn = theme.PillButton(pager, text='Previous', command=lambda: self.turn(-1))
        self.prev_btn.pack(side='left')
        self.page_label = ttk.Label(pager, text='Page 1', foreground=theme.SOFT)
        self.page_label.pack(side='left', padx=12)
        self.next_btn = theme.PillButton(pager, text='Next', fill=theme.mix(theme.PANEL, theme.SELECT, 0.35),
                                        command=lambda: self.turn(1))
        self.next_btn.pack(side='left')

        wrap = ttk.Frame(self, padding=(10, 0, 10, 0))
        wrap.pack(fill='both', expand=True)
        self.canvas = tk.Canvas(wrap, highlightthickness=0, background=theme.BG, borderwidth=0)
        sb = ttk.Scrollbar(wrap, command=self._on_scrollbar)
        self.canvas.configure(yscrollcommand=self._on_yview)
        self._scrollbar = sb
        sb.pack(side='right', fill='y')
        self.canvas.pack(side='left', fill='both', expand=True)
        self.body = ttk.Frame(self.canvas)
        self._window = self.canvas.create_window((0, 0), window=self.body, anchor='nw')
        self.body.bind('<Configure>', self._on_body_configure)
        self.canvas.bind('<Configure>', self._on_canvas_configure)
        theme.clip_canvas(self.canvas)
        theme.attach_wheel(wrap, self._scroll, cover_children=True)

        self.featured_box = ttk.Frame(self.body, padding=(6, 4, 6, 0))
        self.cards = ttk.Frame(self.body, padding=(6, 4))
        self.cards.pack(fill='x')
        for col in range(3):
            self.cards.columnconfigure(col, weight=1, uniform='cards')
        self._set_pager()
        self.after(80, self._poll)

    def on_show(self):
        """The first time this page is in front: load the list. The self-test only opens the page."""
        if self._loaded or '--selftest' in sys.argv:
            return
        self._loaded = True
        self.load()
        self._load_featured()

    def restyle(self):
        try:
            self.canvas.configure(background=theme.BG)
            self._paint_sort()
        except tk.TclError:
            pass

    def open_url(self, url):
        import webbrowser
        webbrowser.open(url)

    def add_pasted(self):
        url = self.paste_var.get().strip()
        if not url:
            self.status['text'] = 'Paste a GameBanana mod link first.'
            return
        self.loader.from_link(url)

    def run_search(self):
        self.query = self.search_var.get().strip()
        self.page_no = 1
        self._paint_sort()
        self.load()

    def clear_search(self):
        self.search_var.set('')
        self.query = ''
        self.page_no = 1
        self._paint_sort()
        self.load()

    def pick_sort(self, sort):
        self.sort = sort
        self.query = ''
        self.search_var.set('')
        self.page_no = 1
        self._paint_sort()
        self.load()

    def turn(self, step):
        """Previous shows that page on its own. Next loads the following page onto the list (the same as scrolling)."""
        if step > 0:
            self._more_hold = False
            self._fetch_more()
            return
        nxt = self.page_no + step
        if nxt < 1:
            return
        self.page_no = nxt
        self.load()

    def load(self):
        self._gen += 1
        self._feed += 1
        gen = self._gen
        self._loading_more = False
        self._more_hold = False
        self._ended = False
        self._seen = set()
        self._stick_top = True
        try:
            self.canvas.yview_moveto(0)
        except tk.TclError:
            pass
        self.status['text'] = 'Loading mods from GameBanana...'
        query, sort, page = self.query, self.sort, self.page_no

        def work():
            if query:
                return search_mods(query, page, fetch=self.fetch)
            return list_mods(sort, page, fetch=self.fetch)

        def done(result, err):
            if gen != self._gen:
                return
            if err:
                self.status['text'] = f'GameBanana could not be reached. {err}'
                self._clear_cards()
                self._set_pager()
                return
            self.count = result['count']
            self.per_page = result['per_page'] or PER_PAGE
            self._records = result['records']
            self._ended = not result['records'] or page >= page_count(self.count, self.per_page or PER_PAGE)
            self._cols = None
            self._show_cards(self._records, gen)
            self._reset_list_view()
            if query:
                what = f'Search: {query}'
            else:
                what = next(label for _k, label, s in SORTS if s == sort)
            n = len(result['records'])
            self.status['text'] = f'{what}. {n} on this page.' if n else f'{what}. No mods on this page.'
            self._set_pager()
            self._load_counts([c['id'] for c in result['records'] if c['downloads'] is None], gen)
        self._run(work, done)

    def _load_featured(self):
        def work():
            return featured_mods(fetch=self.fetch)

        def done(result, err):
            self._featured = [] if err else result['records']
            self._featured_i = 0
            self._show_featured()
        self._run(work, done)

    def _load_counts(self, ids, gen):
        if not ids:
            return

        def work():
            return download_counts(ids, fetch=self.fetch)

        def done(result, err):
            if gen != self._gen or err or not result:
                return
            featured = getattr(self, '_featured_stats', None)
            for mid, n in result.items():
                lab = self._stat_labels.get(mid)
                if lab is None and featured is not None and getattr(featured, '_card', {}).get('id') == mid:
                    lab = featured
                if lab is None or n is None:
                    continue
                card = getattr(lab, '_card', None)
                if not card:
                    continue
                card['downloads'] = n
                try:
                    if hasattr(lab, 'show'):
                        lab.show(card)
                    else:
                        lab.configure(text=stat_line(card))
                except tk.TclError:
                    pass
        self._run(work, done)

    def set_view(self, mode):
        """Big keeps the wide cards. Cards is the smaller grid. The list itself is not fetched again.

        Rebuilding while the list is scrolled down used to leave the canvas looking at empty space, and
        the pictures stayed blank until the player moved the scrollbar. Put the view back at the top
        before anything else is drawn on top of that, then ask for the pictures that are now on screen.
        """
        if mode == self.view and self.cards.winfo_children():
            self._paint_sort()
            return
        self.view = mode
        self._cols = None
        self._feed += 1
        self._loading_more = False
        self._more_hold = False
        self._stick_top = True
        self._paint_sort()
        if self.view != 'big':
            self.featured_box.pack_forget()
        elif self._featured:
            self._show_featured()
        self._show_cards(self._records, self._gen)
        self._reset_list_view()

    def _reset_list_view(self):
        """New cards, then a new scroll region, then the top of the list, then the pictures on screen."""
        self._stick_top = True
        self._top_gen += 1
        token = self._top_gen
        self._place_at_top()
        try:
            self.after_idle(lambda: self._finish_top(token))
        except tk.TclError:
            self._finish_top(token)

    def _place_at_top(self):
        """Drop the old scroll offset first. Keeping it and only shrinking the region leaves a blank list."""
        try:
            self.update_idletasks()
            self.canvas.configure(scrollregion=(0, 0, 1, 1))
            self.canvas.yview_moveto(0)
            self.update_idletasks()
            self._apply_scrollregion()
            self.canvas.yview_moveto(0)
            self._scroll_at = 0.0
        except tk.TclError:
            pass

    def _finish_top(self, token):
        if token != self._top_gen:
            return
        self._place_at_top()
        self._stick_top = False
        self._load_visible_thumbs()
        self._check_bottom()

    def _apply_scrollregion(self):
        box = self.canvas.bbox('all')
        if not box:
            self.canvas.configure(scrollregion=(0, 0, 1, 1))
            return
        x1, y1, x2, y2 = box
        self.canvas.configure(scrollregion=(x1, y1, max(x2, x1 + 1), max(y2, y1 + 1)))

    def _on_scrollbar(self, *args):
        """A drag or a click on the scrollbar. The wheel and the deferred wheel burst use _scroll."""
        self._more_hold = False
        try:
            self.canvas.yview(*args)
        except tk.TclError:
            return
        self._check_bottom()

    def _on_yview(self, first, last):
        try:
            self._scrollbar.set(first, last)
        except tk.TclError:
            return
        self._check_bottom()

    def _check_bottom(self):
        """Read yview()[1] after a scroll or a newly added page, and fetch when the end is in view."""
        if self._filling or self._stick_top or not self._records:
            return
        try:
            last = view_fraction(self.canvas.yview())
        except tk.TclError:
            return
        self._maybe_more(last)

    def _maybe_more(self, last):
        if not self._records:
            return
        pages = page_count(self.count, self.per_page or PER_PAGE) if self.count else 1
        if not more_wanted(last, self._loading_more, self.page_no, pages, self._more_hold, self._ended):
            return
        self._fetch_more()

    def _fetch_more(self):
        """The next page, on a background thread, added under the cards already shown."""
        pages = page_count(self.count, self.per_page or PER_PAGE) if self.count else 1
        if self._loading_more or self._ended or self.page_no >= pages or not self._records:
            return
        self._loading_more = True
        token = self._feed
        page = self.page_no + 1
        query, sort = self.query, self.sort
        self._more_line('Loading more…')

        def work():
            if query:
                return search_mods(query, page, fetch=self.fetch)
            return list_mods(sort, page, fetch=self.fetch)

        def done(result, err):
            if token != self._feed:
                return
            self._loading_more = False
            if err:
                self._more_hold = True
                self._more_line('Could not load more. Scroll again to try.')
                return
            fresh = take_new(self._seen, result['records'])
            if result.get('count'):
                self.count = result['count']
            if result.get('per_page'):
                self.per_page = result['per_page']
            self.page_no = page
            pages_now = page_count(self.count, self.per_page or PER_PAGE)
            self._ended = not result['records'] or self.page_no >= pages_now
            self._records.extend(fresh)
            if fresh:
                self._append_cards(fresh, self._gen)
                self._load_counts([c['id'] for c in fresh if c['downloads'] is None], self._gen)
            self._more_line('' if self._ended else '')
            # the new cards change how far down the list the window sits; look again once they are laid out
            self.after_idle(self._check_bottom)
            if query:
                what = f'Search: {query}'
            else:
                what = next(label for _k, label, s in SORTS if s == sort)
            self.status['text'] = f'{what}. {len(self._records)} mods.'
            self._set_pager()
        self._run(work, done)

    def _more_line(self, text):
        if self._more_lbl is not None:
            try:
                self._more_lbl.destroy()
            except tk.TclError:
                pass
            self._more_lbl = None
        if not text:
            return
        self._more_lbl = ttk.Label(self.cards, text=text, foreground=theme.MUTED)
        self._place_more()

    def _place_more(self):
        if self._more_lbl is None:
            return
        cols = self._cols or 1
        kids = [w for w in self.cards.winfo_children() if isinstance(w, theme.RoundCard)]
        row = (len(kids) + cols - 1) // cols if kids else 0
        try:
            self._more_lbl.grid(row=row, column=0, columnspan=max(cols, 1), sticky='w', padx=8, pady=10)
        except tk.TclError:
            self._more_lbl = None

    def _scroll(self, steps):
        """One applied scroll: a wheel notch, or the deferred burst (several notches flushed together)."""
        self._scroll_at = time.monotonic()
        self._more_hold = False
        try:
            self.canvas.yview_scroll(int(steps), 'units')
        except tk.TclError:
            return
        self._check_bottom()

    def _on_body_configure(self, event):
        size = (event.width, event.height)
        if size == self._body_size:
            return
        self._body_size = size
        if self._region_job:
            return
        self._region_job = self.after_idle(self._sync_region)

    def _sync_region(self):
        self._region_job = None
        try:
            self._apply_scrollregion()
            if self._stick_top:
                self.canvas.yview_moveto(0)
        except tk.TclError:
            pass

    def _on_canvas_configure(self, event):
        try:
            self.canvas.itemconfigure(self._window, width=event.width)
        except tk.TclError:
            return
        self._reflow(event.width)

    def _reflow(self, width):
        kids = [w for w in self.cards.winfo_children() if isinstance(w, theme.RoundCard)]
        if not kids:
            return
        cols = max(1, (max(width, 1) - 12) // (340 if self.view == 'big' else 250))
        if cols == self._cols:
            return
        self._cols = cols
        for i, w in enumerate(kids):
            w.grid(row=i // cols, column=i % cols, sticky='nsew', padx=6, pady=6)
        for c in range(8):
            self.cards.columnconfigure(c, weight=1 if c < cols else 0, uniform='cards' if c < cols else '')
        self._place_more()

    def _show_cards(self, records, gen):
        self._filling = True
        try:
            self._clear_cards()
            self._stat_labels = {}
            self._cols = None
            self._seen = {c['id'] for c in records}
            if not records:
                ttk.Label(self.cards, text='No mods on this page.', foreground=theme.MUTED).grid(
                    row=0, column=0, sticky='w', padx=8, pady=12)
                return
            for i, card in enumerate(records):
                if self.view == 'grid':
                    self._add_grid_card(card, gen)
                else:
                    self._add_card(card, gen)
            self._reflow(self.canvas.winfo_width() or 900)
        finally:
            self._filling = False

    def _append_cards(self, records, gen):
        self._filling = True
        try:
            for card in records:
                if self.view == 'grid':
                    self._add_grid_card(card, gen)
                else:
                    self._add_card(card, gen)
            self._cols = None
            self._reflow(self.canvas.winfo_width() or 900)
        finally:
            self._filling = False

    def _clear_cards(self):
        self._more_lbl = None
        for w in self.cards.winfo_children():
            w.destroy()

    def _thumb_slot(self, parent, card, gen, height):
        slot = tk.Frame(parent, height=height, background=theme.PANEL)
        slot.pack(fill='x')
        slot.pack_propagate(False)
        thumb = ttk.Label(slot, text='No picture', style='CardMuted.TLabel', anchor='center')
        thumb.pack(expand=True, fill='both')
        if card['thumb']:
            thumb._thumb_url = card['thumb']
            thumb._thumb_gen = gen
            self._thumb_slots.append(thumb)
            self._want_thumb(card['thumb'], thumb, gen)
        return thumb

    def _add_card(self, card, gen):
        shell = theme.RoundCard(self.cards, radius=20)
        box = shell.inner
        self._thumb_slot(box, card, gen, 150)
        title = ttk.Label(box, text=card['name'], style='CardTitle.TLabel', justify='left')
        title.pack(anchor='w', pady=(8, 0))
        author = ttk.Label(box, text=f"by {card['author']}", style='CardMuted.TLabel', justify='left')
        author.pack(anchor='w')
        labels = [title, author]
        if card['version']:
            ver = ttk.Label(box, text=card['version'], style='CardMuted.TLabel', justify='left')
            ver.pack(anchor='w')
            labels.append(ver)
        stats = theme.StatsRow(box)
        stats.pack(fill='x', pady=(4, 0))
        stats.show(card)
        self._stat_labels[card['id']] = stats
        if card.get('description'):
            blurb = ttk.Label(box, text=card['description'], style='CardMuted.TLabel', justify='left')
            blurb.pack(anchor='w', pady=(6, 0))
            labels.append(blurb)
        if card['rated']:
            warn = ttk.Label(box, text='Has a content rating', style='CardWarn.TLabel', justify='left')
            warn.pack(anchor='w', pady=(2, 0))
            labels.append(warn)
        rowb = theme.EvenRow(box, gap=6, style='Card.TFrame')
        rowb.pack(fill='x', pady=(8, 0))
        theme.pill(rowb, 'View mod', command=lambda c=card: self.view_mod(c), canvas_bg=theme.PANEL)
        theme.pill(rowb, 'Mod page', command=lambda c=card: self.open_url(c['url']), kind=2,
                  canvas_bg=theme.PANEL)
        theme.watch_wrap(box, labels)

    def _add_grid_card(self, card, gen):
        shell = theme.RoundCard(self.cards, radius=22)
        box = shell.inner
        self._thumb_slot(box, card, gen, 170)
        title = ttk.Label(box, text=card['name'], style='CardTitle.TLabel', justify='left')
        title.pack(anchor='w', pady=(8, 0))
        author = ttk.Label(box, text=f"by {card['author']}", style='CardMuted.TLabel', justify='left')
        author.pack(anchor='w')
        labels = [title, author]
        stats = theme.StatsRow(box)
        stats.pack(fill='x', pady=(4, 0))
        stats.show(card)
        self._stat_labels[card['id']] = stats
        if card['rated']:
            warn = ttk.Label(box, text='Has a content rating', style='CardWarn.TLabel', justify='left')
            warn.pack(anchor='w')
            labels.append(warn)
        rowb = theme.EvenRow(box, gap=6, style='Card.TFrame')
        rowb.pack(fill='x', pady=(8, 0))
        theme.pill(rowb, 'Download', command=lambda c=card: self.view_mod(c), canvas_bg=theme.PANEL)
        theme.watch_wrap(box, labels)

    def _show_featured(self):
        for w in self.featured_box.winfo_children():
            w.destroy()
        mods = self._featured
        if not mods or self.view != 'big':
            self.featured_box.pack_forget()
            return
        self.featured_box.pack(fill='x', before=self.cards)
        i = min(self._featured_i, len(mods) - 1)
        self._featured_i = i
        card = mods[i]
        ttk.Label(self.featured_box, text='Featured', font=(theme.FAMILY, 10, 'bold'),
                  foreground=theme.GOLD).pack(anchor='w', padx=8)
        shell = theme.RoundCard(self.featured_box, radius=20)
        shell.pack(fill='x', padx=6, pady=(4, 8))
        row = shell.inner
        self._thumb_slot(row, card, self._gen, 140)
        title = ttk.Label(row, text=card['name'], style='CardTitle.TLabel', justify='left')
        title.pack(anchor='w', pady=(8, 0))
        author = ttk.Label(row, text=f"by {card['author']}", style='CardMuted.TLabel', justify='left')
        author.pack(anchor='w')
        stats = theme.StatsRow(row)
        stats.pack(fill='x', pady=(4, 6))
        stats.show(card)
        self._featured_stats = stats
        if card['downloads'] is None:
            self._load_counts([card['id']], self._gen)
        actions = theme.EvenRow(row, gap=6, style='Card.TFrame')
        actions.pack(fill='x')
        theme.pill(actions, 'View mod', command=lambda c=card: self.view_mod(c), canvas_bg=theme.PANEL)
        theme.watch_wrap(row, [title, author])
        nav = ttk.Frame(self.featured_box)
        nav.pack(anchor='w', padx=8)
        theme.PillButton(nav, text='Previous', command=lambda: self._move_featured(-1),
                         state='normal' if i > 0 else 'disabled').pack(side='left', padx=(0, 6))
        ttk.Label(nav, text=f'{i + 1} of {len(mods)}', foreground=theme.MUTED).pack(side='left', padx=8)
        theme.PillButton(nav, text='Next', fill=theme.mix(theme.PANEL, theme.SELECT, 0.35),
                         command=lambda: self._move_featured(1),
                         state='normal' if i < len(mods) - 1 else 'disabled').pack(side='left')

    def _move_featured(self, step):
        self._featured_i = min(max(0, self._featured_i + step), max(0, len(self._featured) - 1))
        self._show_featured()

    def view_mod(self, card):
        """The mod's files, then Install: the same checks and import as From a link."""
        win = tk.Toplevel(self)
        win.title(card['name'])
        win.transient(self.winfo_toplevel())
        win.geometry('540x460')
        frm = ttk.Frame(win, padding=16)
        frm.pack(fill='both', expand=True)
        ttk.Label(frm, text=card['name'], font=(theme.FAMILY, 13, 'bold')).pack(anchor='w')
        ttk.Label(frm, text=f"by {card['author']}" + (f'   ·   {card["version"]}' if card['version'] else ''),
                  foreground=theme.SOFT).pack(anchor='w')
        ttk.Label(frm, text=stat_line(card), foreground=theme.MUTED).pack(anchor='w', pady=(2, 6))
        if card['rated']:
            ttk.Label(frm, text='GameBanana has given this mod a content rating.',
                      foreground=theme.WARN).pack(anchor='w', pady=(0, 6))
        files_box = tk.Listbox(frm, height=8, activestyle='none', exportselection=False,
                               background=theme.PANEL, foreground=theme.TEXT, selectbackground=theme.SELECT,
                               selectforeground=theme.TEXT, highlightthickness=0, borderwidth=0, font=theme.FONT)
        files_box.pack(fill='both', expand=True)
        status = ttk.Label(frm, text='Looking up the files...', foreground=theme.MUTED, wraplength=480,
                           justify='left')
        status.pack(anchor='w', pady=(8, 0))
        bar = theme.FlowBar(frm)
        bar.pack(fill='x', pady=(12, 0))
        install = theme.pill(bar, 'Install', state='disabled')
        theme.pill(bar, 'Mod page', command=lambda: self.open_url(card['url']), kind=2)
        theme.pill(bar, 'Close', command=win.destroy, kind=3)
        theme.center(win, self)

        def work():
            return _loader_module().gamebanana_mod(card['url'])

        def done(info, err):
            try:
                if not win.winfo_exists():
                    return
            except tk.TclError:
                return
            if err:
                status['text'] = str(err)
                return
            mod = _loader_module()
            files = mod.gamebanana_files(info)
            if not files:
                status['text'] = 'This mod has no file to download.'
                return
            for f in files:
                files_box.insert('end', mod.file_label(f))
            files_box.selection_set(0)
            status['text'] = 'Install downloads the file, checks it, and adds it on My Mods. It asks first.'
            install['state'] = 'normal'

            def go():
                picked = files_box.curselection()
                chosen = files[picked[0] if picked else 0]
                win.destroy()
                self.loader.import_gamebanana_info(info, chosen)
            install.configure(command=go)
        self._run(work, done)

    def _set_pager(self):
        pages = page_count(self.count, self.per_page or PER_PAGE) if self.count else 0
        if pages:
            self.page_label['text'] = f'Page {self.page_no} of {pages}'
        else:
            self.page_label['text'] = f'Page {self.page_no}'
        self.prev_btn['state'] = 'normal' if self.page_no > 1 else 'disabled'
        more = bool(pages) and self.page_no < pages and not self._ended
        self.next_btn['state'] = 'normal' if more else 'disabled'

    def _paint_sort(self):
        for sort, btn in self.sort_buttons.items():
            btn.set_selected(sort == self.sort and not self.query)
        if getattr(self, 'view_big', None):
            self.view_big.set_selected(self.view == 'big')
            self.view_cards.set_selected(self.view == 'grid')

    def _content_y(self, widget):
        """How far down the scrolled list this widget is, in canvas pixels."""
        y = 0
        w = widget
        while w is not None and w is not self.body:
            try:
                y += w.winfo_y()
            except tk.TclError:
                return None
            w = getattr(w, 'master', None)
        return y

    def _load_visible_thumbs(self):
        """Ask again for pictures of the cards on screen.

        A view switch builds the cards while the list may still be scrolled down. Pictures fetched in
        that moment are easy to miss until the player scrolls. Once the list is back at the top, load
        the ones in view (and just past it) again.
        """
        alive = []
        for label in self._thumb_slots:
            try:
                if label.winfo_exists():
                    alive.append(label)
            except tk.TclError:
                pass
        self._thumb_slots = alive
        try:
            height = self.canvas.winfo_height()
            if height <= 1:
                height = 700
            top = self.canvas.canvasy(0)
            bottom = top + height + 80
        except tk.TclError:
            return
        for label in alive:
            url = getattr(label, '_thumb_url', '')
            if not url:
                continue
            y = self._content_y(label)
            if y is None or y > bottom or y + 30 < top:
                continue
            try:
                label._png = None
            except tk.TclError:
                continue
            self._want_thumb(url, label, getattr(label, '_thumb_gen', self._gen))

    def _apply_thumb(self, gen, label, png):
        if not png:
            return
        # a fast scroll is already redrawing the list; wait so a new picture is not painted on top of a ghost
        if time.monotonic() - self._scroll_at < 0.1:
            try:
                self.after(110, lambda: self._apply_thumb(gen, label, png))
            except tk.TclError:
                pass
            return
        try:
            if not label.winfo_exists():
                return
            if getattr(label, '_png', None) == png and getattr(label, '_photo', None) is not None:
                return
            img = tk.PhotoImage(master=label, data=png, format='png')
            base = img
            if img.width() > 400:
                img = img.subsample(2, 2)
        except tk.TclError:
            return
        label.configure(image=img, text='')
        label._photo = img          # (Tk drops a picture nothing holds, including one made with subsample)
        label._photo_base = base
        label._png = png

    def _want_thumb(self, url, label, gen):
        def job():
            try:
                png = cached_png(url, self.fetch, cache_dir())
            except Exception:
                png = None
            self._jobs.put((gen, label, png))
        if self._thumb_thread is None:
            self._thumb_thread = threading.Thread(target=self._thumb_loop, daemon=True)
            self._thumb_thread.start()
        self._thumbs.put(job)

    def _thumb_loop(self):
        while True:
            job = self._thumbs.get()
            try:
                job()
            except Exception:
                pass

    def _run(self, work, done):
        """work() on another thread; done(result, error) on the window's thread."""
        def job():
            try:
                result = work()
            except Exception as err:
                self._jobs.put((done, None, err))
            else:
                self._jobs.put((done, result, None))
        threading.Thread(target=job, daemon=True).start()

    def _poll(self):
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        try:
            while True:
                item = self._jobs.get_nowait()
                if len(item) == 3 and callable(item[0]):
                    done, result, err = item
                    try:
                        done(result, err)
                    except tk.TclError:
                        pass
                else:
                    gen, label, png = item
                    self._apply_thumb(gen, label, png)
        except queue.Empty:
            pass
        try:
            self.after(80, self._poll)
        except tk.TclError:
            pass
