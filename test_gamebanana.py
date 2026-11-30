"""GameBanana list, pictures and the install checks, with a fake network. No live site, no game folder.

    python test_gamebanana.py
"""
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import sys
import tempfile
from pathlib import Path

# The embedded Python does not put the script's folder on sys.path (the one next to python.exe is used).
sys.path.insert(0, str(Path(__file__).resolve().parent))

import gamebanana_ui as gb


def load_pyw(name):
    if name in sys.modules:
        return sys.modules[name]
    path = str(Path(__file__).resolve().parent / (name + '.pyw'))
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    loader.exec_module(module)
    return module


def jpeg_bytes():
    from PIL import Image
    im = Image.new('RGB', (12, 8), (180, 40, 40))
    buf = io.BytesIO()
    im.save(buf, 'JPEG')
    return buf.getvalue()


def webp_bytes():
    from PIL import Image
    im = Image.new('RGB', (10, 6), (20, 80, 40))
    buf = io.BytesIO()
    im.save(buf, 'WEBP')
    return buf.getvalue()


RECORD = {
    '_idRow': 748572,
    '_sName': 'Keyboard Prompts KEY',
    '_sProfileUrl': 'https://gamebanana.com/mods/748572',
    '_sVersion': '1',
    '_nLikeCount': 1,
    '_nViewCount': 65,
    '_bWasFeatured': False,
    '_bHasContentRatings': False,
    '_aSubmitter': {'_sName': 'chilichocolate'},
    '_aPreviewMedia': {'_aImages': [{
        '_sBaseUrl': 'https://images.gamebanana.com/img/ss/mods',
        '_sFile': '6b0d8ada71e0b.jpg',
        '_sFile220': '220-90_6b0d8ada71e0b.jpg',
    }]},
}


def page(records, count=None):
    return json.dumps({
        '_aMetadata': {'_nRecordCount': len(records) if count is None else count,
                       '_nPerpage': 12, '_bIsComplete': True},
        '_aRecords': records,
    }).encode()


def test_urls_and_parse():
    url = gb.index_url('Generic_Newest', 2)
    assert 'Generic_Game' in url and '26242' in url and 'Generic_Newest' in url and '_nPage=2' in url
    featured = gb.index_url('Generic_MostLiked', 1, featured=True)
    assert 'Generic_WasFeatured' in featured and 'Generic_MostLiked' in featured
    found = gb.search_url('malon', 1)
    assert '_sSearchString=malon' in found and '26242' in found and '_sTerm' not in found
    card = gb.parse_record(RECORD)
    assert card['name'] == 'Keyboard Prompts KEY'
    assert card['author'] == 'chilichocolate'
    assert card['downloads'] is None          # the list does not send it; do not invent one
    assert card['likes'] == 1 and card['views'] == 65
    assert card['thumb'].endswith('/220-90_6b0d8ada71e0b.jpg')
    bare = gb.parse_record({'_idRow': 5, '_sName': 'No picture'})
    assert bare['author'] == 'Unknown' and bare['thumb'] == '' and bare['downloads'] is None
    given = gb.parse_record({**RECORD, '_nDownloadCount': 16})
    assert given['downloads'] == 16
    rated = gb.parse_record({**RECORD, '_bHasContentRatings': True})
    assert rated['rated'] is True
    assert gb.parse_record({'nope': 1}) is None
    try:
        gb.parse_page(['not', 'a', 'page'])
    except ValueError:
        pass
    else:
        raise AssertionError('bad page')
    assert gb.page_count(30, 12) == 3 and gb.page_count(0, 12) == 1
    print('ok urls and parse')


def test_lists_use_the_fake_fetch():
    seen = []

    def fetch(url):
        seen.append(url)
        if 'WasFeatured' in url:
            return page([{**RECORD, '_idRow': 7, '_sName': 'Featured hat', '_bWasFeatured': True}])
        if 'Search' in url:
            assert 'malon' in url and '26242' in url
            return page([{**RECORD, '_idRow': 9, '_sName': 'Playable Malon'}])
        assert 'MostDownloaded' in url and '26242' in url
        return page([RECORD], count=40)

    got = gb.list_mods('Generic_MostDownloaded', 3, fetch=fetch)
    assert got['records'][0]['id'] == 748572 and got['count'] == 40
    assert got['records'][0]['downloads'] is None
    found = gb.search_mods('malon', 1, fetch=fetch)
    assert found['records'][0]['name'] == 'Playable Malon'
    feat = gb.featured_mods(fetch=fetch)
    assert feat['records'][0]['featured'] is True and feat['records'][0]['name'] == 'Featured hat'
    assert all('gamebanana.com' in u for u in seen)
    counts = gb.download_counts([748572, 7], fetch=lambda url: (
        b'[[16],[3]]' if '748572' in url and 'downloads' in url else (_ for _ in ()).throw(AssertionError(url))))
    assert counts == {748572: 16, 7: 3}
    assert gb.download_counts([1], fetch=lambda url: b'not json') == {1: None}
    assert gb.parse_counts({'error': True}, [1]) == {1: None}
    print('ok lists')


def test_pictures_and_cache():
    jpg = jpeg_bytes()
    assert jpg[:2] == b'\xff\xd8'
    png = gb.image_to_png(jpg)
    assert png[:8] == b'\x89PNG\r\n\x1a\n'
    webp = webp_bytes()
    assert gb.image_to_png(webp)[:8] == b'\x89PNG\r\n\x1a\n'
    assert gb.image_to_png(b'not a picture') is None
    assert gb.image_to_png(b'') is None

    with tempfile.TemporaryDirectory() as tmp:
        calls = []

        def fetch(url):
            calls.append(url)
            return jpg

        folder = Path(tmp) / 'cache'
        url = 'https://images.gamebanana.com/img/ss/mods/220-90_test.jpg'
        first = gb.cached_png(url, fetch, folder)
        second = gb.cached_png(url, fetch, folder)
        assert first == second and len(calls) == 1
        assert list(folder.glob('*.png'))
        assert gb.cached_png('https://images.example/bad.jpg', lambda u: b'nope', folder) is None

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        now = 1_700_000_000
        old = folder / 'old.png'
        new = folder / 'new.png'
        old.write_bytes(b'old-png-bytes')
        new.write_bytes(b'new-png-bytes')
        os.utime(old, (now - 100, now - 100))
        os.utime(new, (now, now))
        gb.prune_cache(folder, max_files=1, max_bytes=10**9, max_age=10**9, now=now)
        left = {p.name for p in folder.glob('*.png')}
        assert left == {'new.png'}, left
        aged = folder / 'aged.png'
        aged.write_bytes(b'aged-png-bytes')
        os.utime(aged, (now - 50, now - 50))
        gb.prune_cache(folder, max_files=50, max_bytes=10**9, max_age=10, now=now)
        assert not aged.exists() and (folder / 'new.png').exists()
    print('ok pictures')


def test_install_checks():
    """The existing download path: archived files, the virus-scan result, the MD5, a generator, a private mod.
    Writes only into a temporary folder."""
    mod = load_pyw('mod_loader')
    info = {'name': 'Hat', 'game': 'The Legend of Zelda: Ocarina of Time (Switch 2)', 'files': [
        {'_sFile': 'old.zip', '_sDownloadUrl': 'http://example.invalid/old', '_bIsArchived': True,
         '_tsDateAdded': 5, '_sAvResult': 'clean'},
        {'_sFile': 'new.zip', '_sDownloadUrl': 'http://example.invalid/new', '_tsDateAdded': 1,
         '_sAvResult': 'clean'},
    ]}
    files = mod.gamebanana_files(info)
    assert [f['_sFile'] for f in files] == ['new.zip']
    assert mod.file_blocked(files[0]) == ''
    assert mod.file_blocked({}) == ''
    assert mod.file_blocked({'_sAvResult': 'clean'}) == ''
    assert mod.file_blocked({'_sAvResult': 'virus'}) == 'virus'
    only_old = mod.gamebanana_files({'files': [info['files'][0]]})
    assert only_old[0]['_sFile'] == 'old.zip'     # nothing current: the archived file is still offered

    body = b'hello mod zip'
    digest = hashlib.md5(body).hexdigest()

    def download(url, dest):
        Path(dest).write_bytes(body)

    with tempfile.TemporaryDirectory() as tmp:
        good = {'_sFile': 'Cool.zip', '_sDownloadUrl': 'http://example.invalid/x', '_sMd5Checksum': digest}
        path = mod.gamebanana_download(good, tmp, download=download)
        assert path.read_bytes() == body and path.parent == Path(tmp)
        bad = {'_sFile': 'Bad.zip', '_sDownloadUrl': 'http://example.invalid/y', '_sMd5Checksum': '0' * 32}
        try:
            mod.gamebanana_download(bad, tmp, download=download)
        except ValueError as err:
            assert 'checksum' in str(err)
        else:
            raise AssertionError('a bad checksum was kept')
        assert not (Path(tmp) / 'Bad.zip').exists()

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / 'make.py').write_text('print(1)\n', encoding='utf-8')
        assert mod.is_generator(root)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / 'romfs').mkdir()
        (root / 'romfs' / 'item.txt').write_bytes(b'x')
        assert not mod.is_generator(root)

    def fetch(url):
        assert url.endswith('999?_csvProperties=_sName,_aFiles,_aGame,_bIsPrivate,_bIsTrashed,_bIsWithheld') or \
            'Mod/999' in url
        return json.dumps({'_sName': 'Secret', '_bIsPrivate': True, '_aFiles': [],
                           '_aGame': {'_sName': 'Other'}}).encode()

    try:
        mod.gamebanana_mod('https://gamebanana.com/mods/999', fetch=fetch)
    except ValueError as err:
        assert 'private' in str(err)
    else:
        raise AssertionError('a private mod was accepted')
    print('ok install checks')


def test_wheel_steps():
    """Windows notches, a trackpad's small deltas, and Linux button 4 and 5."""
    import theme
    assert theme.wheel_steps(120, None, 0) == (-1, 0)
    assert theme.wheel_steps(-120, None, 0) == (1, 0)
    assert theme.wheel_steps(40, None, 0) == (0, 40)
    assert theme.wheel_steps(80, None, 40) == (-1, 0)
    acc = 0
    total = 0
    for _ in range(12):
        step, acc = theme.wheel_steps(10, None, acc)
        total += step
    assert total == -1 and acc == 0
    step, acc = theme.wheel_steps(-30, None, 0)
    assert step == 0 and acc == -30
    step, acc = theme.wheel_steps(-100, None, acc)
    assert step == 1 and acc == -10
    assert theme.wheel_steps(0, 4, 99) == (-1, 0)
    assert theme.wheel_steps(0, 5, 0) == (1, 0)

    # the binding: a wheel event over a child of the list scrolls that list, once
    import tkinter as tk
    root = tk.Tk()
    root.geometry('320x220')
    got = []
    frame = tk.Frame(root, width=280, height=160)
    frame.pack_propagate(False)
    frame.pack()
    child = tk.Label(frame, text='card')
    child.pack(fill='both', expand=True)
    theme.attach_wheel(frame, got.append, cover_children=True)
    root.update()
    frame.event_generate('<Enter>')
    child.event_generate('<MouseWheel>', delta=120)
    root.update()
    assert got == [-1], got
    root.destroy()
    print('ok wheel')


if __name__ == '__main__':
    test_urls_and_parse()
    test_lists_use_the_fake_fetch()
    test_pictures_and_cache()
    test_install_checks()
    test_wheel_steps()
    print('ok')
