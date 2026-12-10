"""The Longshot Launcher's build list and the build it has selected. No real launcher folder.

    python test_longshot_launch.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import longshot_launch as ll

BUILDS = {
    'format': 1,
    'home': r'C:\Users\Island\AppData\Local\LongshotLauncher',
    'builds': [
        {'id': 'old', 'name': 'nightly-786-79d192c6', 'folder': r'C:\gone\builds\default',
         'version': 'nightly-786', 'channel': 'nightly', 'default': False},
        {'id': 'now', 'name': 'nightly-951-28cb22b9', 'folder': r'C:\live\versions\abc\builds\default',
         'version': 'nightly-951-28cb22b9', 'channel': 'nightly', 'default': False},
        {'id': 'stable', 'name': 'v3.0.0', 'folder': r'C:\live\versions\def\builds\default',
         'version': 'v3.0.0', 'channel': 'stable', 'default': True},
    ],
}
HERE = {r'C:\live\versions\abc\builds\default', r'C:\live\versions\def\builds\default'}


def exists(path):
    return str(path) in HERE


def test_builds_skip_missing():
    got = ll.parse_builds(BUILDS, exists)
    assert [b['id'] for b in got] == ['now', 'stable']
    assert got[0]['name'] == 'nightly-951-28cb22b9'
    assert got[0]['channel'] == 'nightly'
    assert ll.parse_builds(None, exists) == []
    assert ll.parse_builds({'builds': [{'folder': ''}]}, exists) == []
    print('ok builds')


def test_library_selection():
    builds = ll.parse_builds(BUILDS, exists)
    assert ll.selected_id({'default': 'now', 'format': 1}, builds) == 'now'
    assert ll.selected_build(builds, {'default': 'now'})['folder'].endswith('abc\\builds\\default') or \
        ll.selected_build(builds, {'default': 'now'})['name'].startswith('nightly-951')
    # a default id whose folder is gone is not a selection
    assert ll.selected_build(builds, {'default': 'old'}) is None
    # no library.json: the build flagged default
    assert ll.selected_id(None, builds) == 'stable'
    assert ll.selected_build(builds, None)['id'] == 'stable'
    print('ok selection')


def test_change_detection():
    assert ll.selection_changed('now', 'stable', None, (('a', 2, 1),)) is False
    assert ll.selection_changed('now', 'stable', (('a', 1, 1),), (('a', 2, 1),)) is True
    assert ll.selection_changed('now', 'now', (('a', 1, 1),), (('a', 2, 1),)) is False
    assert ll.selection_changed('now', '', (('a', 1, 1),), (('a', 2, 1),)) is False
    # same id, file touched: not a new selection
    assert ll.selection_changed('now', 'now', (('a', 1, 1),), (('a', 1, 1),)) is False
    assert ll.should_switch(r'C:\old', r'C:\new', busy=False, unsaved=False, asked_id='', selected_id='b') == ('switch', '')
    assert ll.should_switch(r'C:\same', r'C:\same', busy=False, unsaved=False, asked_id='', selected_id='b') == ('', '')
    assert ll.should_switch(r'C:\old', r'C:\new', busy=True, unsaved=False, asked_id='', selected_id='b') == ('', 'busy')
    assert ll.should_switch(r'C:\old', r'C:\new', busy=False, unsaved=True, asked_id='', selected_id='b') == ('ask', '')
    assert ll.should_switch(r'C:\old', r'C:\new', busy=False, unsaved=True, asked_id='b', selected_id='b') == ('', 'asked')
    assert ll.should_switch(r'C:\old', r'C:\new', busy=False, unsaved=False, asked_id='', selected_id='b', follow=False) == ('', '')
    print('ok change')


def test_launcher_button():
    assert ll.launcher_choice(r'C:\game', True, True) == (True, '')
    enabled, why = ll.launcher_choice(r'C:\triforce', True, False)
    assert enabled is False and 'not from the Longshot Launcher' in why
    enabled, why = ll.launcher_choice(r'C:\game', False, True)
    assert enabled is False and 'not installed' in why
    print('ok button')


def test_update_notice():
    installed = {'version': 'nightly-951-28cb22b9', 'channel': 'nightly',
                 'builder': 'longshot-builder-nightly-951-28cb22b9-windows-x64.exe'}
    version, channel = ll.installed_release(installed)
    assert version.startswith('nightly-951') and channel == 'nightly'
    remote = ll.parse_remote_releases([
        {'tag_name': 'nightly-940', 'assets': [{'name': 'longshot-builder-nightly-940-windows-x64.exe'}]},
        {'tag_name': 'nightly-960', 'assets': [{'name': 'longshot-builder-nightly-960-windows-x64.exe'}]},
        {'tag_name': 'v3.2.0', 'assets': [{'name': 'longshot-builder-v3.2.0-windows-x64.exe'}]},
    ])
    newer = ll.newer_release(version, channel, remote)
    assert newer['tag'] == 'nightly-960'
    assert ll.newer_release('nightly-960', 'nightly', remote) is None
    # a stable release is not "newer" for a nightly install
    assert ll.newer_release('nightly-951', 'nightly', [{'tag': 'v9.0.0', 'channel': 'stable'}]) is None
    print('ok update')


def test_shared_saves_leave_longshot():
    """Shared saves link Triforce alone; a Longshot save folder linked before becomes its own folder again with a
    copy of the shared saves (its sandbox refuses links). Fake folders in a temp folder only."""
    import tempfile
    import builds
    import nxsave
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        shared, tri, prof, data = t / 'shared', t / 'tri', t / 'prof', t / 'roaming'
        (shared / 'save').mkdir(parents=True)
        (shared / 'save' / 'slot.sav').write_text('x')
        (tri / 'user').mkdir(parents=True)
        (prof / 'mods').mkdir(parents=True)
        nxsave.make_link(prof / 'saves', shared)
        nxsave.make_link(data, shared)
        saved = (nxsave.all_game_dirs, nxsave.longshot_profile, builds.longshot_data, nxsave.load_settings,
                 builds.is_main)
        nxsave.all_game_dirs = lambda: [('Triforce', tri), ('Longshot', t / 'game')]
        nxsave.longshot_profile = lambda _g: prof
        builds.longshot_data = lambda: data
        nxsave.load_settings = lambda: {'shared_saves': str(shared)}
        builds.is_main = lambda _g: True
        try:
            assert [label for label, _p in builds.save_places(longshot=False)] == ['Triforce']
            assert builds.ensure_save_links() == ['Triforce']
            assert nxsave.is_link(tri / 'user')
            for place in (prof / 'saves', data):
                assert not nxsave.is_link(place) and (place / 'save' / 'slot.sav').read_text() == 'x', place
            assert (shared / 'save' / 'slot.sav').is_file()
        finally:
            (nxsave.all_game_dirs, nxsave.longshot_profile, builds.longshot_data, nxsave.load_settings,
             builds.is_main) = saved
            if nxsave.is_link(tri / 'user'):
                nxsave.remove_link(tri / 'user')


def test_new_game_program():
    """nightly-1421 calls Longshot's game longshot-game.exe: still a Longshot game folder. A fake folder only."""
    import tempfile
    import nxsave
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'longshot-game.exe').write_bytes(b'')
        assert nxsave.program(tmp, 'longshot.exe') == Path(tmp) / 'longshot-game.exe'
        assert nxsave.apps_in(tmp) == ['Longshot'] and nxsave.is_game_dir(tmp)
    print('ok longshot-game.exe')


if __name__ == '__main__':
    test_builds_skip_missing()
    test_library_selection()
    test_change_detection()
    test_launcher_button()
    test_update_notice()
    print('ok')
    test_shared_saves_leave_longshot()
    test_new_game_program()
