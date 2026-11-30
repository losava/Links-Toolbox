"""What the Longshot Launcher keeps on disk, read only.

    %LOCALAPPDATA%\\LongshotLauncher\\
        builds.json     every build it has made (some folders may already be gone)
        library.json    {"default": "<build id>"} is the build it has selected
        settings.json   defaultChannel / launcherChannel, currentProfile (not the build)
        versions\\<hash>\\longshot_release.json   the builder release that is installed

The game's own git (README) is https://git.magicbean.dev/MagicBeanDev/Longshot. The builder
asset is named like longshot-builder-nightly-951-....exe. This toolbox has no GitHub
repository URL for Longshot, so the "is a newer builder out?" check asks that git host's
release list (Forgejo). It never downloads or builds.
"""
import json
import os
import re
from pathlib import Path

RELEASES_URL = 'https://git.magicbean.dev/api/v1/repos/MagicBeanDev/Longshot/releases'
WATCH = ('library.json', 'builds.json', 'settings.json', 'launcher-settings.json')


def read_json(path):
    try:
        doc = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None


def parse_builds(doc, exists=os.path.isdir):
    """The builds whose folders are still there. doc is builds.json. Missing folders are skipped."""
    if not isinstance(doc, dict):
        return []
    out = []
    for raw in doc.get('builds') or []:
        if not isinstance(raw, dict):
            continue
        folder = str(raw.get('folder') or '').strip()
        if not folder or not exists(folder):
            continue
        out.append({
            'id': str(raw.get('id') or ''),
            'name': str(raw.get('name') or raw.get('version') or Path(folder).name),
            'folder': os.path.normpath(folder),
            'version': str(raw.get('version') or ''),
            'channel': str(raw.get('channel') or ''),
            'default': bool(raw.get('default')),
        })
    return out


def selected_id(library, builds):
    """library.json's default id, else the build flagged default, else ''."""
    if isinstance(library, dict):
        chosen = library.get('default')
        if isinstance(chosen, str) and chosen.strip():
            return chosen.strip()
    for build in builds or []:
        if build.get('default') and build.get('id'):
            return build['id']
    return ''


def selected_build(builds, library):
    """The build library.json points at, if that build is still on disk."""
    want = selected_id(library, builds)
    if not want:
        return None
    return next((b for b in builds if b.get('id') == want), None)


def file_stamp(root):
    """A cheap stamp of the launcher files that record the selection. Compare it; don't parse until it changes."""
    root = Path(root)
    bits = []
    for name in WATCH:
        path = root / name
        try:
            st = path.stat()
            bits.append((name, st.st_mtime_ns, st.st_size))
        except OSError:
            bits.append((name, None, None))
    return tuple(bits)


def selection_changed(old_id, new_id, old_stamp, new_stamp):
    """True when the watched files changed and the selected build id is a different non-empty one.

    The first look (old_stamp is None) only records what is selected; it is not a change.
    """
    if old_stamp is None or not new_id or new_id == old_id:
        return False
    return old_stamp != new_stamp


def snapshot(root, exists=os.path.isdir):
    """{'builds', 'selected', 'stamp'} from a launcher folder. selected is None when it can't be told."""
    root = Path(root)
    builds = parse_builds(read_json(root / 'builds.json'), exists)
    library = read_json(root / 'library.json')
    return {'builds': builds, 'selected': selected_build(builds, library), 'stamp': file_stamp(root)}


def installed_release(doc):
    """(version, channel) from longshot_release.json. channel is nightly or stable."""
    if not isinstance(doc, dict):
        return '', 'stable'
    version = str(doc.get('version') or '').strip()
    asset = doc.get('builder') or doc.get('asset') or ''
    if isinstance(asset, dict):
        asset = asset.get('name') or ''
    asset = str(asset)
    channel = str(doc.get('channel') or '').strip().lower()
    if channel not in ('nightly', 'stable'):
        blob = f'{version} {asset}'.lower()
        channel = 'nightly' if 'nightly' in blob else 'stable'
    return version, channel


def release_key(name):
    """A sort key. nightly-951 and v3.2.0 are different families and are not compared with each other."""
    text = str(name or '')
    nightly = re.search(r'nightly-(\d+)', text, re.I)
    if nightly:
        return ('nightly', int(nightly.group(1)))
    numbered = re.search(r'v?(\d+)\.(\d+)(?:\.(\d+))?', text)
    if numbered:
        return ('stable', int(numbered.group(1)), int(numbered.group(2)), int(numbered.group(3) or 0))
    return ('other', text)


def parse_remote_releases(doc):
    """[{tag, channel}] from the git host's release list."""
    if isinstance(doc, dict):
        doc = doc.get('releases') or doc.get('items') or []
    out = []
    for rel in doc or []:
        if not isinstance(rel, dict):
            continue
        tag = str(rel.get('tag_name') or rel.get('name') or '').strip()
        if not tag:
            continue
        assets = []
        for asset in rel.get('assets') or []:
            if isinstance(asset, dict) and asset.get('name'):
                assets.append(str(asset['name']))
        blob = ' '.join([tag, *assets]).lower()
        out.append({'tag': tag, 'channel': 'nightly' if 'nightly' in blob else 'stable'})
    return out


def newer_release(installed, channel, releases):
    """The newest release newer than installed on the same channel, or None."""
    mine = release_key(installed)
    if mine[0] == 'other':
        return None
    best = None
    best_key = mine
    for rel in releases or []:
        if rel.get('channel') != (channel or mine[0]):
            continue
        key = release_key(rel.get('tag'))
        if key[0] != mine[0]:
            continue
        if key > best_key:
            best, best_key = rel, key
    return best


def version_release_files(root):
    """longshot_release.json paths under versions\\ (the installed builder of each version)."""
    root = Path(root) / 'versions'
    try:
        versions = [p for p in root.iterdir() if p.is_dir()]
    except OSError:
        return []
    return [p / 'longshot_release.json' for p in versions if (p / 'longshot_release.json').is_file()]


def launcher_choice(game_dir, exe_exists, launcher_build):
    """(enabled, reason) for Open Longshot Launcher. A build the new launcher made, and the program is installed."""
    if not launcher_build:
        return False, 'This build is not from the Longshot Launcher.'
    if not exe_exists:
        return False, 'The Longshot Launcher is not installed.'
    return True, ''


def should_switch(current_dir, selected_folder, busy, unsaved, asked_id, selected_id, follow=True):
    """(action, reason). action is 'switch', 'ask', or '' (do nothing).

    busy: a Save, Build or Play job is running. unsaved: mods or a save have edits. asked_id: we already
    asked about this selection and the player said no.
    """
    if not follow or not selected_folder:
        return '', ''
    if os.path.normcase(os.path.normpath(str(current_dir or ''))) == os.path.normcase(os.path.normpath(selected_folder)):
        return '', ''
    if busy:
        return '', 'busy'
    if asked_id and asked_id == selected_id:
        return '', 'asked'
    if unsaved:
        return 'ask', ''
    return 'switch', ''
