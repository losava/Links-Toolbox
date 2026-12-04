"""A small mod loader for Triforce: switch the mods in game/mods on and off, set their order, then play.

Triforce reads the folders in game/mods by name:
    a folder whose name starts with - or _ is off
    when two mods carry the same file, the folder whose name sorts last wins
This window keeps that in the names: a mod that is on is "NN-<name>" (NN its place, the bottom of the list is the
highest number and wins), a mod that is off is "_<name>". Nothing happens to the folders until Save or Save and play.
Each save also writes "~Size Table" (size_table.py), the resource size table the mods that are on need, which
Triforce does not work out by itself; it sorts after every mod, so its table is the one served. When two or more of
those mods carry the same .pack.zs, Save writes "~Merged Packs" (pack_merge.py) as well: one archive with each mod's
changes inside it. That folder sorts after the mods and before ~Size Table, and the size table counts its files.

Run:  python\\pythonw.exe save-editor\\mod_loader.pyw      (or Mod Loader.bat)
"""
import os
import re
import shutil
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nxsave  # noqa: E402
import theme  # noqa: E402

GAME = nxsave.game_dir()
DEFAULT_MODS = nxsave.mods_dir_for(GAME)     # (Longshot with a shared mods folder: that one)
MODS = DEFAULT_MODS
GAME_EXE = nxsave.game_exe(GAME) or GAME / 'Triforce.exe'
PATCHES = nxsave.applies_patches(GAME)       # (Longshot nightly-591 and later builds mods' .ips / .pchtxt in)


def patch_build(game=None, mods=None):
    """A new-launcher build can't build code patches in yet (its builder needs Longshot's mod import first): the newest
    older-style Longshot build that does, and reads the same mods folder (the shared one), else None."""
    game = Path(game or GAME)
    if not nxsave.launcher_version_of(game) or nxsave.applies_patches(game):
        return None
    here = os.path.normcase(os.path.realpath(mods or MODS))
    for _v, d in nxsave.longshot_builds():
        if nxsave.applies_patches(d) and nxsave.program(d, 'longshot.exe') and \
                os.path.normcase(os.path.realpath(nxsave.mods_dir_for(d, 'Longshot'))) == here:
            return Path(d)
    return None


PATCH_BUILD = None


def set_mods_dir(path=None):
    """Use another mods folder (the toolbox's Folders tab); None: game/mods. Save and play starts the game program
    (Triforce.exe, or Longshot's longshot.exe) next to that folder when there is one there, else the game's."""
    global MODS, GAME_EXE, PATCH_BUILD
    MODS = Path(path) if path else DEFAULT_MODS
    GAME_EXE = nxsave.game_exe(MODS.parent) or nxsave.game_exe(GAME) or GAME / 'Triforce.exe'
    PATCH_BUILD = patch_build()


set_mods_dir(nxsave.load_settings().get('mods_dir'))
PREFIX = re.compile(r'^(?:[-_]+)?(?:\d+-)?')
RUNNING = nxsave.GAME_PROCESSES
# a short note on mods these scripts made, shown under the list when the mod is picked
NOTES = {
    'Young Link Adult Motions': 'Gives young Link the adult\'s motions (big swords, hookshot, bow, hammer). It carries '
                                'the size table, so Triforce shows the game\'s own button icons in texts while it is on.',
    'Young Link Two-Handed Swords': 'Needs "Young Link Adult Motions". Replaces the same file as "Biggoron One-Handed": '
                                    'have only one of the two on.',
    'Biggoron One-Handed': 'Replaces the same file as "Young Link Two-Handed Swords": have only one of the two on.',
    'Young Link All Items': 'Lets young Link pick the adult\'s items in the menu. Needed for the Mirror Shield, the big '
                            'swords, tunics and boots.',
    'All Items Both Ages': 'Both "Young Link All Items" and "Adult Link All Items" in one: have only one of the three on.',
    'Adult Link All Items': 'Lets adult Link pick the child\'s items in the menu.',
    'Adult Link Child Motions': 'Gives adult Link the child\'s motions (slingshot, boomerang, Deku Stick).',
    'Young Link Swords': 'Older: "Young Link All Items" does all of this and more.',
}


def plain(folder):
    return PREFIX.sub('', folder) or folder


EXEFS_WHY = ('An exefs part is code for the Switch: .ips / .pchtxt patches, or a plugin (subsdk1-9, like exlaunch '
             'mods). Longshot, Triforce and NX2navi turned the game\'s code into a PC program ahead of time, so they '
             'never run it: only a mod\'s romfs part (its game files) loads.')


WAITING_WHY = ("Its exefs part is code patches (.ips / .pchtxt). This build is the new Longshot Launcher's: its builder "
               "can't build code patches in yet (it needs Longshot's mod import, which isn't out yet). The mod stays "
               "on, so it's ready once Longshot can build it in. Its game files (romfs), if it has any, load now.")


ELSEWHERE_WHY = ("Its exefs part is code patches (.ips / .pchtxt). This build is the new Longshot Launcher's: its "
                 "builder can't build code patches in yet (it needs Longshot's mod import, which isn't out yet). Your "
                 "older build {build} does, so the mod stays on, and Save and play offers to start {build} instead.")


PATCH_WHY = ('Its exefs part is code patches (.ips / .pchtxt). This Longshot build applies them when the game is built: '
             'after Save, press Build game (below) to apply a new or changed patch.' +
             (' (On the new Longshot Launcher\'s builds, Save also puts the patch files in your profile\'s mods folder, '
              'where Longshot\'s builder reads them.)'))


def has_exefs(folder):
    """A mod folder with an exefs folder that has files in it."""
    d = Path(folder) / 'exefs'
    return d.is_dir() and any(p.is_file() for p in d.rglob('*'))


def patch_only(folder):
    """A mod whose exefs part is only code patches (.ips / .pchtxt), no plugin."""
    d = Path(folder) / 'exefs'
    files = [p for p in d.rglob('*') if p.is_file()] if d.is_dir() else []
    return bool(files) and all(p.suffix.lower() in ('.ips', '.pchtxt') for p in files)


def patches_used(folder):
    """The game in use applies this mod's code patches (Longshot nightly-591 and later)."""
    return PATCHES and patch_only(folder)


def _fnv32(data):
    """Longshot's checksum of a patch file (exefs_patches.txt)."""
    h = 0x811C9DC5
    for b in data:
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return '%08x' % h


def build_reasons(mods, game=None):
    """Why the game must be built again before playing, [] when Save and play is enough: code mods changed since the
    last build, or the code patches of the mods that are on (by the folder names Save gives them, as Longshot matches
    them) are not exactly the ones its last build put in (exefs_patches.txt), new or changed or switched off."""
    game = Path(game or GAME)
    if not nxsave.is_longshot(game):
        return []
    reasons = []
    try:
        import code_mods
        version = nxsave.longshot_version(game)
        if any(n for _r, v, n, _m in code_mods.status()['roots'] if v == version):
            reasons.append('Code mods changed since the game was last built.')
    except Exception:
        pass
    if not nxsave.applies_patches(game):
        return reasons
    built = {}
    try:
        for line in (game / 'exefs_patches.txt').read_text(encoding='utf-8', errors='replace').splitlines():
            parts = line.split('\t')
            if len(parts) >= 4 and not line.startswith('#'):
                built[(parts[0], parts[1])] = (parts[2], parts[3])
    except OSError:
        pass
    on = [m for m in mods if m.on and m.loads]
    wanted, moved = set(), set()
    for m in on:
        if not (m.patches or m.elsewhere):     # (elsewhere: an older build, asked from Save and play)
            continue
        name = m.target(on.index(m) + 1)
        d = MODS / m.folder / 'exefs'
        for f in sorted(d.iterdir()) if d.is_dir() else []:
            if f.is_file() and f.suffix.lower() in ('.ips', '.pchtxt'):
                wanted.add((name, f.name))
                h = _fnv32(f.read_bytes())
                have = built.get((name, f.name))
                if have is not None and have[0] == h:
                    continue
                # (the same patch built in under the mod's old folder name: it only moved in the list)
                old = next((k for k, (bh, _kd) in built.items() if k[1] == f.name and bh == h and plain(k[0]) == m.name),
                           None)
                if old:
                    moved.add(old)
                    reasons.append(f'{m.name}: moved in the list, so its folder is renamed, and Longshot finds code '
                                   'patches by folder name.')
                else:
                    reasons.append(f'{m.name}: its code patch ({f.name}) is not in the game yet.')
    for (mod, file), (_h, kind) in built.items():
        if kind in ('code', 'data') and (mod, file) not in wanted and (mod, file) not in moved:
            reasons.append(f'{plain(mod)}: its code patch ({file}) is still in the game, but the mod is off or gone.')
    return reasons


def code_only(src, depth=4):
    """The folders in src (up to depth down) that are a mod with only an exefs part: nothing the PC ports can load
    (code patches are, on a Longshot build that applies them: find_mod_folders has those)."""
    src = Path(src)
    out = []
    for dirpath, dirs, _files in os.walk(src):
        here = Path(dirpath)
        if 'exefs' in dirs and 'romfs' not in dirs and has_exefs(here) and not patches_used(here):
            out.append(here)
            dirs[:] = []
        elif len(here.relative_to(src).parts) >= depth:
            dirs[:] = []
    return out


def running():
    """The game programs running now that stop saving (Windows and Linux): none when the player ticked "Save while
    the game runs"."""
    name = nxsave.blocking_game()
    return [name] if name else []


class Mod:
    def __init__(self, folder):
        self.folder = folder                      # the name on disk now
        self.name = plain(folder)
        self.on = not folder.startswith(('-', '_'))
        romfs = MODS / folder / 'romfs'
        self.files = set()
        self.paths = {}                    # lowercase path -> the spelling on disk (packs are merged by real path)
        if romfs.is_dir():
            for root, _d, names in os.walk(romfs):
                for n in names:
                    rel = (Path(root) / n).relative_to(romfs).as_posix()
                    low = rel.lower()
                    self.files.add(low)
                    self.paths[low] = rel
        self.exefs = has_exefs(MODS / folder)     # (code for the Switch: the PC ports never run it)
        self.patches = self.exefs and patches_used(MODS / folder)   # (code patches this Longshot build applies)
        # (code patches an older build reading the same mods folder builds in: kept on, not switched off by Save)
        self.elsewhere = self.exefs and not self.patches and PATCH_BUILD is not None and patch_only(MODS / folder)
        # (a new-launcher build with no older build to play them in: kept on too, waiting for Longshot's mod import)
        self.waiting = (self.exefs and not self.patches and not self.elsewhere and patch_only(MODS / folder)
                        and nxsave.launcher_version_of(GAME) is not None)
        self.loads = romfs.is_dir() or self.patches or self.elsewhere or self.waiting   # Triforce loads RomFS mods only

    def target(self, place):
        return f'{place:02d}-{self.name}' if self.on and self.loads else f'_{self.name}'


def scan():
    # (folders starting with ~ are the loader's own, ~Size Table and ~Merged Packs: not listed)
    mods = [Mod(p.name) for p in MODS.iterdir() if p.is_dir() and not p.name.endswith('.old')
            and not p.name.startswith('~')] if MODS.is_dir() else []
    # the order Triforce uses: by folder name; mods that are off go below, by name
    mods.sort(key=lambda m: (not m.on, m.folder.lower() if m.on else m.name.lower()))
    return mods


def clashes(mods, merged=()):
    """{mod name: [(other name, files both carry, whether this one wins)]} among the mods that are on, in list order:
    the lower in the list wins. merged: lowercase paths (a .pack.zs Save merges) that are not a whole file lost."""
    merged = set(merged)
    on = [m for m in mods if m.on and m.loads]
    out = {m.name: [] for m in on}
    for i, a in enumerate(on):
        for j, b in enumerate(on):
            if a is not b:
                n = len((a.files & b.files) - merged)
                if n:
                    out[a.name].append((b.name, n, i > j))
    return out


def apply(mods):
    """Renames the folders to their targets, through temporary names so no two names collide. Returns the renames."""
    on = [m for m in mods if m.on and m.loads]
    plan = []
    for m in mods:
        new = m.target(on.index(m) + 1 if m in on else 0)
        if new != m.folder:
            plan.append((m, new))
    names = {m.name for m in mods}
    if len(names) != len(mods):
        raise ValueError('two folders have the same name once their prefixes are taken off')
    temp = []
    for m, new in plan:
        t = MODS / f'.renaming-{m.name}'
        (MODS / m.folder).rename(t)
        temp.append((m, t, new))
    for m, t, new in temp:
        t.rename(MODS / new)
        m.folder = new
    # packs two mods share are merged, then one size table for the mods that are on (it counts the merged packs)
    import pack_merge
    try:
        pack_merge.refresh(MODS, [m.folder for m in on], log=lambda _s: None)
    finally:          # (the order list even when merging failed: the renamed folders must not load out of order)
        write_mods_list([m.folder for m in on])
        sync_profile_patches([m.folder for m in on if m.patches], romfs=[m.folder for m in on])
    return [(m.name, new) for m, _t, new in temp]


PROFILE_MARK = "Link's Tool Box"     # (mod.json's made_by: the profile mods the toolbox made, and may replace)


_PROTOCOL = {}


def profile_romfs(game=None):
    """The game plays its profile's mods folder (the builder sets HOS_MODS to <profile>\\mods: protocol 2, nightly-951
    and later), not the build's own mods folder: the mods that are on must be there too."""
    version = nxsave.launcher_version_of(Path(game or GAME))
    if version is None:
        return False
    exe = version / 'Longshot.exe'
    if exe not in _PROTOCOL:
        import code_mods
        _PROTOCOL[exe] = code_mods.builder_protocol(exe)
    return _PROTOCOL[exe] >= 2


def _link_tree(src, dest):
    """dest: the same files as src, each a hard link (no extra space; the game leaves folder links out), or a copy
    when it can't be (another drive)."""
    for dirpath, _dirs, names in os.walk(src):
        out = dest / Path(dirpath).relative_to(src)
        out.mkdir(parents=True, exist_ok=True)
        for n in names:
            try:
                os.link(Path(dirpath) / n, out / n)
            except OSError:
                shutil.copy2(Path(dirpath) / n, out / n)


def _drop_profile_mod(d):
    """Removes a profile mod folder the toolbox made: an old romfs folder link first (never the mod it points to);
    its hard links go with it (the mod's own files stay)."""
    if nxsave.is_link(d / 'romfs'):
        nxsave.remove_link(d / 'romfs')
    shutil.rmtree(d)


def sync_profile_patches(folders, game=None, romfs=()):
    """A new-launcher build builds in only the code patches of its profile's manifest mods (<profile>\\mods\\<name>
    with mod.json), so each mod that is on and has patch files gets one there under its own folder name (the name
    exefs_patches.txt and mods.json use): mod.json and a copy of its exefs patch files. Longshot's builder then builds
    them in at the next build (Build game, or a start: it builds again by itself when they changed). The ones the
    toolbox made earlier for mods now off or gone are taken out; mods the player put there are left alone.
    romfs: the mods that are on; when the game plays the profile's mods folder (profile_romfs), each of them (and
    ~Merged Packs, ~Size Table) gets one there too, its romfs files hard links to the mod's own (no extra space)."""
    import json
    game = Path(game or GAME)
    profile = nxsave.longshot_profile(game)
    if not profile or not nxsave.profile_patches(game):
        return
    root = profile / 'mods'
    linked = []
    if romfs and profile_romfs(game):
        linked = [f for f in list(romfs) + ['~Merged Packs', '~Size Table'] if (MODS / f / 'romfs').is_dir()]
    folders = list(dict.fromkeys(list(folders) + linked))
    want = set(folders)
    for d in list(root.iterdir()) if root.is_dir() else []:
        try:
            mine = json.loads((d / 'mod.json').read_text(encoding='utf-8')).get('made_by') == PROFILE_MARK
        except (OSError, ValueError, AttributeError):
            mine = False
        if mine and d.name not in want:
            _drop_profile_mod(d)
    for folder in folders:
        src, dest = MODS / folder / 'exefs', root / folder
        if (dest / 'mod.json').is_file():
            try:
                if json.loads((dest / 'mod.json').read_text(encoding='utf-8')).get('made_by') != PROFILE_MARK:
                    continue        # (the player's own mod of that name: not touched)
            except (OSError, ValueError, AttributeError):
                continue
        if (dest / 'exefs').is_dir():
            shutil.rmtree(dest / 'exefs')
        dest.mkdir(parents=True, exist_ok=True)
        patches = [f for f in sorted(src.iterdir()) if f.is_file() and f.suffix.lower() in ('.ips', '.pchtxt')] \
            if src.is_dir() else []
        if patches:
            (dest / 'exefs').mkdir()
            for f in patches:
                shutil.copy2(f, dest / 'exefs' / f.name)
        here = dest / 'romfs'
        if nxsave.is_link(here):          # (v1.7.1's folder link: the game leaves those out)
            nxsave.remove_link(here)
        elif here.is_dir():
            shutil.rmtree(here)           # (this folder's own hard links or copies: the mod's files stay)
        if folder in linked:
            _link_tree(Path(os.path.realpath(MODS / folder / 'romfs')), here)
        (dest / 'mod.json').write_text(json.dumps({
            'name': plain(folder), 'made_by': PROFILE_MARK, 'from': str(MODS / folder),
            'note': 'Put here by Link\'s Tool Box so Longshot loads this mod (its romfs files are hard links to the mod\'s) '
                    'and builds in its code patches. Switch the mod on or off in the toolbox: it updates this folder.'},
            indent=2) + '\n', encoding='utf-8')


def mods_lists(game=None):
    """The mods.json files a Longshot build reads its mods' order and switches from (its Insert menu's Mods tab: in
    the game folder, or beside the player's settings in the user folder; a new-launcher build: its profile's, made
    when missing); [] when it has none."""
    game = Path(game or GAME)
    found = [p for p in (game / 'mods.json', game / 'user' / 'mods.json') if p.is_file()]
    profile = nxsave.longshot_profile(game)      # (the new launcher's build: beside the profile's settings.ini)
    return found + [profile / 'mods.json'] if profile else found


def write_mods_list(on_folders, game=None):
    """The build's mods.json in the toolbox's order: the mods that are on, then ~Merged Packs and ~Size Table (they
    must load last). A mod mods.json doesn't name loads after every named one, so a renamed mod (07-WindGear) went
    after ~Merged Packs and its own files won over the merged ones. Other keys in the file are kept."""
    import json
    names = list(on_folders) + [f for f in ('~Merged Packs', '~Size Table') if (MODS / f).is_dir()]
    for path in mods_lists(game):
        try:
            doc = json.loads(path.read_text(encoding='utf-8-sig')) if path.is_file() else {}
            if not isinstance(doc, dict):
                continue
        except (OSError, ValueError):
            continue
        path.parent.mkdir(parents=True, exist_ok=True)    # (a profile's list is made when it has none)
        # (an entry's other keys kept, such as the launcher's launcherPatchHash for a code patch it accepted)
        old = {e.get('id'): e for e in doc.get('mods') or [] if isinstance(e, dict)}
        doc['mods'] = [{**old.get(f'local/{n}', {}), 'id': f'local/{n}', 'enabled': True} for n in names]
        lines = ['{', '  "mods": [']
        lines += [f'    {json.dumps(e)}' + (',' if i < len(names) - 1 else '') for i, e in enumerate(doc['mods'])]
        rest = {k: v for k, v in doc.items() if k != 'mods'}
        lines.append('  ]' + (',' if rest else ''))
        if rest:
            lines.append(json.dumps(rest, indent=2)[1:-1].strip('\n'))
        lines.append('}')
        path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    write_profile_list(names, game)


def write_profile_list(names, game=None):
    """Longshot with the Mod API (nightly-1007 and later) reads its mods' order and switches only from the profile's
    profile.json "mods" list, and a mod new in the profile's mods folder starts off. The toolbox's mods go there, on,
    in its order, after the player's own entries (lower in the list wins, so ~Merged Packs and ~Size Table stay last).
    Its entries carry made_by, so the ones of mods now off or gone are taken out; every other entry and key is kept.
    Code patches go in only from a Longshot mod (a folder with mod.toml): each mod that is on with exefs patches is
    imported by Longshot's own `mod import` (again when its patches changed), and the import's entry follows the
    toolbox's switch (kept when off, so its accepted warning still holds)."""
    import json
    profile = nxsave.longshot_profile(Path(game or GAME))
    path = profile / 'profile.json' if profile else None
    if not path or not path.is_file():
        return
    code = [n for n in names if _patch_files(MODS / n)]
    have = _imported_mods(profile)
    version = nxsave.launcher_version_of(Path(game or GAME))
    for n in code:
        old = _patch_files(have[n][1]) if n in have else []
        new = _patch_files(MODS / n)
        if ([f.name for f in old] != [f.name for f in new] or
                not all(f.read_bytes() == g.read_bytes() for f, g in zip(old, new))) and version:
            import_code_mod(version / 'Longshot.exe', profile, MODS / n)
    if code:
        have = _imported_mods(profile)
    code_ids = {have[n][0] for n in code if n in have}
    try:
        doc = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return
    if not isinstance(doc, dict) or doc.get('v', 1) != 1 or not isinstance(doc.get('mods', []), list):
        return        # (a newer format, or a list the game can't read: not written over)
    ids = {f'local/{n}' for n in names}
    keep = []
    for e in doc.get('mods', []):
        if isinstance(e, dict) and e.get('id') in code_ids:
            e.update(on=True, made_by=PROFILE_MARK, code=True)
        elif isinstance(e, dict) and e.get('made_by') == PROFILE_MARK and e.get('code'):
            e['on'] = False
        elif isinstance(e, dict) and (e.get('made_by') == PROFILE_MARK or e.get('id') in ids):
            continue
        keep.append(e)
    doc['mods'] = keep + [{'id': f'local/{n}', 'path': f'mods/{n}', 'on': True, 'made_by': PROFILE_MARK} for n in names]
    new = path.with_name('profile.json.new')
    new.write_text(json.dumps(doc, indent=2) + '\n', encoding='utf-8')
    os.replace(new, path)


def _patch_files(folder):
    """A mod folder's code patches (exefs .ips / .pchtxt), sorted."""
    ex = Path(folder) / 'exefs'
    return sorted(f for f in ex.iterdir() if f.is_file() and f.suffix.lower() in ('.ips', '.pchtxt')) if ex.is_dir() else []


def _imported_mods(profile):
    """{name: (id, folder)} of the profile's Longshot mods (folders with mod.toml), by the name in their mod.toml."""
    import tomllib
    out = {}
    for d in (Path(profile) / 'mods').iterdir() if (Path(profile) / 'mods').is_dir() else []:
        try:
            t = tomllib.loads((d / 'mod.toml').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if isinstance(t.get('name'), str) and isinstance(t.get('id'), str):
            out[t['name']] = (t['id'], d)
    return out


def import_code_mod(exe, profile, folder):
    """Longshot's own import of an emulator mod (its patches as they are) into a Longshot mod in the profile, on; the
    player accepts its warning in the game's Mods tab. Quietly nothing on a Longshot without `mod import`."""
    try:
        subprocess.run([str(exe), '--profile', str(profile), '--output', 'json', 'mod', 'import', str(folder)],
                       capture_output=True, text=True, timeout=120, encoding='utf-8', errors='replace',
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.SubprocessError):
        pass


def play_command(exe, older=None):
    """How Save and play starts the game. A new-launcher build: its version's builder plays the launcher's profile
    (`Longshot.exe play --profile <profile>`: it builds again first when the mods' patches changed, then starts the
    game with that profile's saves and settings). Started directly, the game would hand over to the builder with
    the builder's own default profile (versions\\<v>\\profile) instead. Other builds: the game's program."""
    game = Path(older) if older else GAME
    version, profile = nxsave.launcher_version_of(game), nxsave.longshot_profile(game)
    if version and profile and (version / 'Longshot.exe').is_file():
        return [str(version / 'Longshot.exe'), 'play', '--profile', str(profile), '--output', 'user']
    return [str(exe)]


# the mods that come with the shared toolbox: Link Toolbox\mods, next to its app folder
BUNDLED = Path(__file__).resolve().parent.parent / 'mods'


def mod_folders(src):
    """The mod folders in a folder (a folder with romfs in it is one mod itself)."""
    src = Path(src)
    is_mod = lambda p: (p / 'romfs').is_dir() or patches_used(p)
    if is_mod(src):
        return [src]
    return sorted(p for p in src.iterdir() if p.is_dir() and is_mod(p)) if src.is_dir() else []


def find_mod_folders(src, depth=4):
    """The mod folders anywhere in a folder, up to depth folders down (a zip's own layout: Mod\\romfs, Mods\\A\\romfs...)."""
    src = Path(src)
    out = []
    for dirpath, dirs, _files in os.walk(src):
        here = Path(dirpath)
        if 'romfs' in dirs or ('exefs' in dirs and patches_used(here)):
            out.append(here)
            dirs[:] = []
        elif len(here.relative_to(src).parts) >= depth:
            dirs[:] = []
    return sorted(out, key=lambda p: p.name.lower())


ARCHIVES = ('.zip', '.rar', '.7z', '.tar', '.gz', '.tgz')

# -- GameBanana: a mod's page link -> its files (the site's public API), one downloaded and checked
GB_MOD = re.compile(r'gamebanana\.com/mods/(?:download/)?(\d+)', re.I)
GB_API = 'https://gamebanana.com/apiv11/Mod/{}?_csvProperties=_sName,_aFiles,_aGame,_bIsPrivate,_bIsTrashed,_bIsWithheld'


def gamebanana_mod(url, fetch=None):
    """{'name', 'game', 'files'} of a GameBanana mod page link; ValueError when it is not one or cannot be had."""
    import json
    import urllib.request
    m = GB_MOD.search(url or '')
    if not m:
        raise ValueError(f'{url}\n\nis not a GameBanana mod page (https://gamebanana.com/mods/<number>).')
    if fetch is None:
        def fetch(u):
            req = urllib.request.Request(u, headers={'User-Agent': "Link's Tool Box"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
    try:
        doc = json.loads(fetch(GB_API.format(m.group(1))))
    except ValueError:
        raise ValueError('GameBanana sent something that is not the mod\'s details.') from None
    if not isinstance(doc, dict) or '_sName' not in doc:
        raise ValueError(f'GameBanana has no mod {m.group(1)}' + (f': {doc.get("_sErrorMessage")}' if
                                                                  isinstance(doc, dict) and doc.get('_sErrorMessage') else '.'))
    if doc.get('_bIsPrivate') or doc.get('_bIsTrashed') or doc.get('_bIsWithheld'):
        raise ValueError(f'{doc["_sName"]} is private, withheld or deleted on GameBanana.')
    files = [f for f in doc.get('_aFiles') or [] if isinstance(f, dict) and f.get('_sDownloadUrl') and f.get('_sFile')]
    return {'id': int(m.group(1)), 'name': doc['_sName'], 'game': (doc.get('_aGame') or {}).get('_sName', ''),
            'files': files}


def gamebanana_files(info):
    """The files worth offering: the current ones (old versions are 'archived' there), the newest first."""
    files = [f for f in info['files'] if not f.get('_bIsArchived')] or info['files']
    return sorted(files, key=lambda f: f.get('_tsDateAdded') or 0, reverse=True)


def file_label(f):
    size = f.get('_nFilesize') or 0
    return f'{f["_sFile"]}' + (f'  (version {f["_sVersion"]})' if f.get('_sVersion') else '') + \
        (f', {size / 1048576:.1f} MB' if size >= 1048576 else f', {size // 1024 + 1} KB' if size else '')


def file_blocked(f):
    """GameBanana's virus-scan result when the file must not be downloaded; '' when it is clean or not scanned."""
    result = f.get('_sAvResult')
    if result in (None, '', 'clean'):
        return ''
    return str(result)


def gamebanana_download(f, folder, download=None):
    """The file into folder, under its own name (no folders in it), checked against GameBanana's MD5."""
    import hashlib
    if download is None:
        import updater
        download = updater.download
    name = re.sub(r'[\\/:*?"<>|]', '_', Path(f['_sFile']).name).strip(' .') or 'mod.zip'
    dest = Path(folder) / name
    n = 2
    while dest.exists():               # (never over a file that is there already: name (2).zip, (3)...)
        dest = Path(folder) / f'{Path(name).stem} ({n}){Path(name).suffix}'
        n += 1
    download(f['_sDownloadUrl'], dest)
    want = (f.get('_sMd5Checksum') or '').lower()
    if want and hashlib.md5(dest.read_bytes()).hexdigest() != want:
        dest.unlink()
        raise ValueError('the download is not the file GameBanana lists (its checksum differs): try again.')
    return dest


GB_SOURCE = 'gamebanana.json'      # (in a mod's folder, beside romfs: the GameBanana mod and file it came from)
GB_RECHECK = 3 * 3600               # (seconds between looks for updates)


def gamebanana_source(folder):
    """{'id', 'name', 'page', 'file', 'file_id', 'version', 'added'} of a mod installed from GameBanana, else None."""
    import json
    try:
        d = json.loads((Path(folder) / GB_SOURCE).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) and d.get('id') else None


def remember_gamebanana(folder, info, f):
    """Notes in the mod's folder which GameBanana mod and file it was installed from, so updates can be found."""
    import json
    (Path(folder) / GB_SOURCE).write_text(json.dumps({
        'id': info['id'], 'name': info['name'], 'page': f'https://gamebanana.com/mods/{info["id"]}',
        'file': f.get('_sFile', ''), 'file_id': f.get('_idRow'), 'version': f.get('_sVersion') or '',
        'added': f.get('_tsDateAdded') or 0}, indent=1) + '\n', encoding='utf-8')


def newer_file(source, info):
    """GameBanana's newest current file of the mod when it is newer than the one it was installed from, else None."""
    files = gamebanana_files(info)
    if not files or files[0].get('_idRow') == source.get('file_id'):
        return None
    top = files[0]
    return top if (top.get('_tsDateAdded') or 0) > (source.get('added') or 0) else None


def gamebanana_updates(folders, fetch=None):
    """{folder: (info, newer file)} for the mods in MODS installed from GameBanana that have a newer file there.
    A mod GameBanana can't be asked about now (offline, private, deleted) is left out."""
    out = {}
    for folder in folders:
        source = gamebanana_source(MODS / folder)
        if not source:
            continue
        try:
            info = gamebanana_mod(source.get('page') or f'https://gamebanana.com/mods/{source["id"]}', fetch)
        except (ValueError, OSError):
            continue
        f = newer_file(source, info)
        if f is not None:
            out[folder] = (info, f)
    return out


def is_generator(src, depth=2):
    """A download of scripts that build a mod (a .py / .ps1 / .bat near the top, no romfs): not a mod to copy."""
    src = Path(src)
    for dirpath, dirs, files in os.walk(src):
        if any(f.lower().endswith(('.py', '.ps1', '.bat', '.cmd')) for f in files):
            return True
        if len(Path(dirpath).relative_to(src).parts) >= depth:
            dirs[:] = []
    return False


def download_folder():
    """Where "From a link" keeps what it downloads: the user's Downloads folder (else the home folder)."""
    d = Path.home() / 'Downloads'
    return d if d.is_dir() else Path.home()


def ask_text(parent, title, prompt, initial=''):
    """A line of text, in the toolbox's own look (the stock dialog ignores the theme); None when closed or empty."""
    win = tk.Toplevel(parent)
    win.title(title)
    win.transient(parent)
    win.resizable(False, False)
    frm = ttk.Frame(win, padding=(16, 14))
    frm.pack(fill='both', expand=True)
    ttk.Label(frm, text=prompt, wraplength=460, justify='left').pack(anchor='w')
    var = tk.StringVar(value=initial)
    entry = ttk.Entry(frm, textvariable=var, width=64)
    entry.pack(fill='x', pady=(8, 12))
    out = {}
    row = ttk.Frame(frm)
    row.pack(fill='x')
    ok = lambda *_: (out.setdefault('v', var.get().strip()), win.destroy())
    ttk.Button(row, text='Cancel', command=win.destroy).pack(side='right')
    ttk.Button(row, text='OK', command=ok).pack(side='right', padx=(0, 6))
    win.bind('<Return>', ok)
    win.bind('<Escape>', lambda _e: win.destroy())
    theme.center(win, parent)
    entry.focus_set()
    entry.select_range(0, 'end')
    win.grab_set()
    parent.wait_window(win)
    return out.get('v') or None


def pick_one(parent, title, labels, items):
    """A small list to pick one of; None when closed."""
    win = tk.Toplevel(parent)
    win.title(title)
    win.transient(parent)
    win.configure(background=theme.BG)
    box = tk.Listbox(win, height=min(len(labels), 10), width=max(40, min(90, max(map(len, labels)) + 2)),
                     activestyle='none', exportselection=False, background=theme.PANEL, foreground=theme.TEXT,
                     selectbackground=theme.SELECT, selectforeground=theme.TEXT, highlightthickness=0,
                     borderwidth=0, font=theme.FONT)
    for t in labels:
        box.insert('end', t)
    box.selection_set(0)
    box.pack(padx=12, pady=(12, 6), fill='both', expand=True)
    out = {}
    row = ttk.Frame(win)
    row.pack(padx=12, pady=(0, 12), fill='x')
    ok = lambda *_: (out.setdefault('i', box.curselection()[0] if box.curselection() else 0), win.destroy())
    ttk.Button(row, text='Cancel', command=win.destroy).pack(side='right')
    ttk.Button(row, text='OK', command=ok).pack(side='right', padx=(0, 6))
    box.bind('<Double-1>', ok)
    theme.center(win, parent)
    win.grab_set()
    parent.wait_window(win)
    return items[out['i']] if 'i' in out else None


def unpack_archive(path):
    """A .rar / .7z / .tar.gz unpacked into a new temporary folder (the caller removes it), with the tar.exe Windows 10
    and 11 have (bsdtar: it reads RAR and 7-Zip too), or tar elsewhere. No file may land outside the folder."""
    import tempfile
    tar = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'tar.exe' if os.name == 'nt' else 'tar'
    if os.name == 'nt' and not Path(tar).is_file():
        raise OSError(f'{Path(path).name}: this Windows has no tar.exe to open it. Unpack it yourself, then add the '
                      'folder.')
    listing = subprocess.run([str(tar), '-tf', str(path)], capture_output=True, text=True, errors='replace',
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if listing.returncode != 0:
        raise OSError(f'{Path(path).name} could not be read: {listing.stderr.strip()[:200]}')
    for name in listing.stdout.splitlines():
        parts = Path(name.replace('\\', '/')).parts
        if name.startswith(('/', '\\')) or (len(name) > 1 and name[1] == ':') or '..' in parts:
            raise OSError(f'{Path(path).name} has a file that points outside its folder ({name}): not used.')
    tmp = Path(tempfile.mkdtemp(prefix='link-toolbox-zip-'))
    r = subprocess.run([str(tar), '-xf', str(path), '-C', str(tmp)], capture_output=True, text=True, errors='replace',
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if r.returncode != 0:
        shutil.rmtree(tmp, ignore_errors=True)
        raise OSError(f'{Path(path).name} could not be unpacked: {r.stderr.strip()[:200]}')
    return tmp


def unpack_mod_zip(zip_path):
    """(temporary folder, folder to add from) for a mod archive (.zip, .rar, .7z...); the caller removes the temporary
    folder. An archive with romfs (or exefs) at its top is one mod, named after the archive."""
    import code_mods
    zip_path = Path(zip_path)
    tmp = code_mods.unpack_zip(zip_path) if zip_path.suffix.lower() == '.zip' else unpack_archive(zip_path)
    if (tmp / 'romfs').is_dir() or (tmp / 'exefs').is_dir():
        inner = tmp / '_mod' / re.sub(r'[<>:"/\\|?*]', '', zip_path.stem).strip()
        inner.parent.mkdir()
        inner.mkdir()
        for p in list(tmp.iterdir()):
            if p.name != '_mod':
                shutil.move(str(p), str(inner / p.name))
        return tmp, inner.parent
    return tmp, tmp


BUNDLED_LIST = 'bundled.txt'    # (written by make_share_zip: the names of the download's own mods, one a line)


def bundled_mods(folder=None):
    """The mods that came with the toolbox, one per mod: an update copies the new folders in but leaves the old ones
    (renumbered mods, like 04-Biggoron One-Handed now 05-Biggoron One-Handed). The download's bundled.txt says which
    are the current ones; without it (1.2.0 and older), the newest copy of each mod."""
    folder = Path(folder or BUNDLED)
    found = [p for p in mod_folders(folder) if not p.name.startswith('~')]
    listed = folder / BUNDLED_LIST
    try:
        names = [n.strip() for n in listed.read_text(encoding='utf-8').splitlines() if n.strip()]
    except OSError:
        names = None
    if names:
        current = [p for p in found if p.name in names]
        if current:
            return current
    newest = {}
    for p in found:
        key = plain(p.name).lower()
        stamp = max((f.stat().st_mtime for f in p.rglob('*') if f.is_file()), default=0)
        if key not in newest or stamp > newest[key][0]:
            newest[key] = (stamp, p)
    return sorted((p for _s, p in newest.values()), key=lambda p: p.name)


def tidy_bundled(folder=None):
    """Removes the old copies an update left in the toolbox's own mods folder (the same mod under an old name). Only
    there, only folders with romfs in them, and only a mod that has a current copy. Returns the names removed."""
    import shutil
    folder = Path(folder or BUNDLED)
    if not folder.is_dir() or nxsave.is_link(folder) or not (folder / BUNDLED_LIST).is_file():
        return []
    try:                               # (never a game's own mods folder)
        games = {nxsave.mods_dir_for(p).resolve() for _a, p in nxsave.all_game_dirs()}
    except Exception:
        games = set()
    if folder.resolve() in games:
        return []
    keep = bundled_mods(folder)
    current = {plain(p.name).lower() for p in keep}
    gone = []
    for p in mod_folders(folder):
        if p in keep or p.name.startswith('~') or plain(p.name).lower() not in current or nxsave.is_link(p):
            continue
        try:
            shutil.rmtree(p)
            gone.append(p.name)
        except OSError:
            pass
    return gone


def install(folders, replace, romfs_only=()):
    """(romfs_only: plain names whose exefs part is left behind)"""
    return _install(folders, replace, {n.lower() for n in romfs_only})


def _install(folders, replace, romfs_only):
    """Copies mod folders into the mods folder. replace(name) says whether to overwrite a mod already there (the same
    name without its NN- / _ prefix). Returns (added, replaced, skipped) names."""
    import shutil
    MODS.mkdir(parents=True, exist_ok=True)
    have = {plain(p.name).lower(): p for p in MODS.iterdir() if p.is_dir()}
    added, replaced, skipped = [], [], []
    for i, src in enumerate(folders):
        name = plain(src.name)
        if src.name.startswith('~'):              # a loader folder (~Size Table, ~Merged Packs): Save builds it again
            if not (MODS / src.name).exists():
                shutil.copytree(src, MODS / src.name)
            continue
        old = have.get(name.lower())
        if old is not None:
            if Path(old).resolve() == src.resolve() or not replace(name):
                skipped.append(name)
                continue
            shutil.rmtree(old)
            replaced.append(name)
        else:
            added.append(name)
        # (a mod added is on, after the others and in the order it came in: Save numbers it; one that came switched
        #  off, its name starting with _ or -, stays off)
        off = src.name.startswith(('_', '-'))
        leave = (lambda d, names: ['exefs'] if Path(d) == src else []) if name.lower() in romfs_only else None
        shutil.copytree(src, MODS / (f'_{name}' if off else f'9{i:02d}-{name}'), ignore=leave)
    return added, replaced, skipped


class App(ttk.Frame):
    """The mod loader, as a frame: in a window of its own (main) or as a tab of the Link toolbox (toolbox.pyw).
    on_title(text): the title it would like its window to have; after_play(): what happens once the game is started
    (by default the window closes)."""

    def __init__(self, master=None, on_title=None, after_play=None):
        super().__init__(master)
        self.on_title = on_title or (lambda text: self.winfo_toplevel().title(text))
        self.after_play = after_play or (lambda: self.winfo_toplevel().destroy())
        self.mods = []
        self.pack_notes = {}
        self.row_notes = {}
        self.problems = 0
        self.dirty = False
        self.on_filled = None          # (the toolbox's Home page redraws from this list)
        self.gb_updates = {}           # (mod name -> (GameBanana info, its newer file)) for mods installed from there
        self._gb_checked = 0
        self._gb_result = None
        self.last_added = []
        self.find_var = tk.StringVar()

        top = ttk.Frame(self, padding=(10, 10, 10, 4))
        top.pack(fill='x')
        # whose mods these are: each game's mods folder (Triforce and NX2navi share one), or one kept in Folders
        game_row = ttk.Frame(top)
        game_row.pack(fill='x')
        ttk.Label(game_row, text='Game').pack(side='left')
        self.game_var = tk.StringVar()
        self.game_box = ttk.Combobox(game_row, textvariable=self.game_var, state='readonly', width=20)
        self.game_box.pack(side='left', padx=(6, 12))
        self.game_box.bind('<<ComboboxSelected>>', lambda _e: self.pick_game())
        self.game_rows = []
        self.where = ttk.Label(top, text=f'Mods in {MODS}', foreground=theme.SOFT, justify='left')
        self.where.pack(fill='x', pady=(4, 0))
        top.bind('<Configure>', lambda e: self.where.configure(wraplength=max(160, e.width - 16)))
        actions = theme.FlowBar(self, padding=(10, 2, 10, 4))
        actions.pack(fill='x')
        theme.PillButton(actions, text='Add mods...', primary=True, command=self.add_mods)
        theme.PillButton(actions, text='Import folder...', fill=theme.mix(theme.PANEL, theme.GOLD, 0.2),
                         command=self.import_folder)
        theme.PillButton(actions, text='From a link...', fill=theme.mix(theme.PANEL, theme.SELECT, 0.35),
                         command=self.from_link)
        theme.PillButton(actions, text='Code mods...', fill=theme.mix(theme.PANEL, theme.HOVER, 0.85),
                         command=self.code_mods)
        theme.PillButton(actions, text='Refresh', command=self.reload)
        theme.PillButton(actions, text='Open folder', command=lambda: nxsave.open_folder(MODS))
        # (code mods changed since the last Build: a line saying so)
        self.code_line = ttk.Label(self, text='', foreground=theme.ERROR, padding=(10, 0, 10, 4), cursor='hand2')
        self.code_line.bind('<Button-1>', lambda _e: self.code_mods())

        find = ttk.Frame(self, padding=(10, 0, 10, 6))
        find.pack(fill='x')
        ttk.Label(find, text='Find').pack(side='left')
        find_entry = ttk.Entry(find, textvariable=self.find_var)
        find_entry.pack(side='left', fill='x', expand=True, padx=(6, 8))
        theme.PillButton(find, text='All on', command=lambda: self.set_all(True)).pack(side='left')
        theme.PillButton(find, text='All off', fill=theme.mix(theme.PANEL, theme.HOVER, 0.7),
                         command=lambda: self.set_all(False)).pack(side='left', padx=(6, 0))

        mid = ttk.Frame(self, padding=(10, 0))
        mid.pack(fill='both', expand=True)
        mid.columnconfigure(0, weight=1)
        mid.columnconfigure(1, minsize=220, weight=0)
        mid.rowconfigure(0, weight=1)
        left = ttk.Frame(mid)
        left.grid(row=0, column=0, sticky='nsew')
        self.tree = ttk.Treeview(left, columns=('on', 'name', 'state'), show='headings', selectmode='browse')
        for col, text, width, stretch, anchor in (('on', 'On', 46, False, 'center'), ('name', 'Mod', 220, True, 'w'),
                                                  ('state', 'Notes', 280, True, 'w')):
            self.tree.heading(col, text=text, anchor=anchor)
            self.tree.column(col, width=width, stretch=stretch, anchor=anchor)
        sb = ttk.Scrollbar(left, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        self.tree.pack(side='left', fill='both', expand=True)
        self.tree.tag_configure('off', foreground=theme.DIM)
        self.tree.tag_configure('clash', foreground=theme.ERROR)
        self.tree.bind('<Button-1>', self.click)
        self.tree.bind('<space>', lambda _e: self.toggle())
        self.tree.bind('<<TreeviewSelect>>', lambda _e: self.show_note())
        theme.attach_wheel(self.tree, lambda steps: self.tree.yview_scroll(steps, 'units'))

        detail = ttk.Frame(mid, padding=(12, 0, 0, 0))
        detail.grid(row=0, column=1, sticky='nsew')
        self.detail_name = ttk.Label(detail, text='Select a mod', font=(theme.FAMILY, 12, 'bold'), wraplength=260,
                                     justify='left')
        self.detail_name.pack(anchor='w')
        self.detail_badge = ttk.Label(detail, text='')
        self.detail_badge.pack(anchor='w', pady=(2, 0))
        self.detail_folder = ttk.Label(detail, text='', foreground=theme.MUTED, wraplength=260, justify='left')
        self.detail_folder.pack(anchor='w')
        self.detail_files = ttk.Label(detail, text='', foreground=theme.SOFT, wraplength=260, justify='left')
        self.detail_files.pack(anchor='w', pady=(4, 0))
        self.note = ttk.Label(detail, text='', foreground=theme.SOFT, wraplength=260, justify='left')
        self.note.pack(anchor='w', pady=(6, 0))
        theme.PillButton(detail, text='On / off', command=self.toggle).pack(fill='x', pady=(12, 0))
        move = ttk.Frame(detail)
        move.pack(fill='x', pady=(4, 0))
        theme.PillButton(move, text='Up', command=lambda: self.move(-1)).pack(side='left', padx=(0, 4))
        theme.PillButton(move, text='Down', fill=theme.mix(theme.PANEL, theme.HOVER, 0.7),
                         command=lambda: self.move(1)).pack(side='left')
        self.open_btn = theme.PillButton(detail, text='Open this mod', fill=theme.mix(theme.PANEL, theme.SELECT, 0.35),
                                         command=self.open_selected)
        self.open_btn.pack(fill='x', pady=(4, 0))
        self.update_btn = theme.PillButton(detail, text='Update from GameBanana', primary=True,
                                           command=self.update_from_gamebanana)
        ttk.Label(detail, text='The lower mod wins when two mods replace the same file. Press Save to keep this.',
                  foreground=theme.MUTED, wraplength=260, justify='left').pack(anchor='w', pady=(10, 0))
        if os.name == 'nt':
            ttk.Label(detail, text='You can also drag .zip files or folders here.', foreground=theme.MUTED,
                      wraplength=260, justify='left').pack(anchor='w', pady=(8, 0))
        bottom = ttk.Frame(self, padding=10)
        bottom.pack(fill='x')
        # buttons on their own wrapping row, so a narrow window cannot cut Save and play off
        bar = theme.FlowBar(bottom)
        bar.pack(fill='x')
        self.play_btn = theme.PillButton(bar, text='Save and play', primary=True, command=self.play)
        self.save_btn = theme.PillButton(bar, text='Save', command=self.save)
        self.build_btn = None
        if nxsave.is_longshot(GAME):      # (code patches and code mods go in when Longshot builds the game)
            self.build_btn = theme.PillButton(bar, text='Build game',
                                              fill=theme.mix(theme.PANEL, theme.SELECT, 0.45),
                                              command=self.build_game)
        ttk.Checkbutton(bar, text='Save while the game runs', variable=nxsave.ignore_running_var(self),
                        command=self.toggle_ignore_running)
        for b in filter(None, (self.play_btn, self.build_btn)):
            b.bind('<Double-1>', lambda _e, b=b: self.why_greyed(b))
            b.bind('<Button-1>', lambda _e, b=b: self.why_greyed(b) if b.instate(['disabled']) else None, add='+')
        self.status = theme.wrapping_label(bottom)
        self.status.pack(fill='x', pady=(6, 0))
        self.reload()
        self.find_var.trace_add('write', lambda *_: self.fill(self.selected()))

    # -- which game's mods
    def fill_games(self):
        """The Game list: every mods folder found (and the one in use, when it is none of them)."""
        self.game_rows = nxsave.all_mod_locations()
        here = os.path.normcase(str(MODS.resolve())) if MODS.exists() else os.path.normcase(str(MODS))
        if not any(os.path.normcase(str(d.resolve())) == here for _l, d, _e in self.game_rows):
            self.game_rows.insert(0, ('Mods folder', MODS, GAME_EXE))
        self.game_box['values'] = [label for label, _d, _e in self.game_rows]
        for i, (_l, d, _e) in enumerate(self.game_rows):
            if os.path.normcase(str(d.resolve())) == here:
                self.game_box.current(i)

    def pick_game(self):
        global MODS, GAME_EXE
        label, d, exe = self.game_rows[self.game_box.current()]
        if os.path.normcase(str(d)) == os.path.normcase(str(MODS)):
            return
        if self.dirty and not messagebox.askyesno('Mod loader', 'Forget the changes you have not saved?', parent=self):
            self.fill_games()
            return
        MODS = d
        # Save and play: the game in use when it is one of this folder's games (Triforce / NX2navi share one)
        now = nxsave.app_of()
        apps = label.split(' / ')
        game = d.parent
        mine = nxsave.program(game, dict(nxsave.APPS)[now]) if now in apps else None
        GAME_EXE = mine or exe or GAME_EXE
        self.dirty = False
        self.reload()
        self.status['text'] += f'   -   {label}: Save and play starts {GAME_EXE.name}'

    # -- the list
    def reload(self):
        if self.dirty and not messagebox.askyesno('Mod loader', 'Forget the changes you have not saved?', parent=self):
            return
        self.mods = scan()
        self.dirty = False
        self.after_idle(self.check_gamebanana)
        self.where['text'] = f'Mods in {MODS}'
        self.fill_games()
        self.fill()
        self.show_code_line()

    # -- code mods (Longshot: built into the game; code_mods.py)
    def show_code_line(self):
        text = ''
        try:
            import code_mods
            st = code_mods.status()
            needs = [v for _r, v, n, _m in st['roots'] if n]
            missing = [v for _r, v, _n, m in st['roots'] if m]
            if missing:
                text = (f'Code mods are missing in Longshot {", ".join(missing)} (a Longshot update): click here, '
                        'then Put them back and Build.')
            elif needs:
                text = 'Code mods changed: the game needs building again (Build game, below; or click here).'
        except Exception:
            pass
        self.code_line['text'] = text
        if text:
            self.code_line.pack(fill='x', after=self.winfo_children()[0])
        else:
            self.code_line.pack_forget()

    def build_game(self):
        """Longshot built again (code patches and code mods go in then); unsaved changes are saved first."""
        import code_mods_ui
        if self.dirty and messagebox.askyesno('Build the game', 'Save your mod changes first, so the build uses '
                                              'them?', parent=self) and not self.save():
            return
        try:        # (the profile's copies of the code patches up to date first: the build takes only those)
            on = [m for m in self.mods if m.on and m.loads]
            sync_profile_patches([m.folder for m in on if m.patches], romfs=[m.folder for m in on])
        except OSError:
            pass
        code_mods_ui.build_game(self, GAME, on_done=lambda _ok: self.after_code_change(), play=self.play,
                                missing=lambda: build_reasons(scan()))

    def code_mods(self):
        import code_mods_ui
        win = code_mods_ui.CodeMods(self, on_change=self.after_code_change)
        win.grab_set()

    def after_code_change(self):
        """A code mod's game files go into the mods folder: the list shows them (unless edits are not saved yet)."""
        if not self.dirty:
            self.mods = scan()
        self.fill()                       # (also: Build game / Save and play follow what the game now needs)
        self.show_code_line()

    def fill(self, keep=None):
        self.tree.delete(*self.tree.get_children())
        try:                          # (member clashes inside a .pack.zs; a failure keeps the whole-file clash)
            import pack_merge
            pack, merged = pack_merge.ui_clashes(MODS, self.mods)
        except Exception:
            pack, merged = {}, set()
        self.pack_notes = {name: note for name, (_lost, _won, note) in pack.items() if note}
        cl = clashes(self.mods, merged)
        problems = 0
        query = self.find_var.get().strip().lower()
        self.row_notes = {}
        self.clash_rows = set()
        for i, m in enumerate(self.mods):
            if not m.loads:
                state, tag = ('Switch code only (exefs): the PC ports cannot run it' if m.exefs else
                              'not a RomFS mod: the game does not load it'), 'off'
            elif not m.on:
                state, tag = '', 'off'
            else:
                plost, pwon = pack.get(m.name, ((), ()))[:2]
                lost = [f'{o} wins {n} file{"s" if n > 1 else ""}' for o, n, wins in cl.get(m.name, []) if not wins]
                won = [f'over {o} ({n})' for o, n, wins in cl.get(m.name, []) if wins]
                lost += list(plost)
                won += list(pwon)
                state = '; '.join(lost + won)
                tag = 'clash' if lost else ''
                problems += bool(lost)
            if m.patches:
                state = ('code patch: build the game again to apply changes' + (f'; {state}' if state else '')
                         if m.on else state)
            elif m.waiting:
                state = ('code patch: kept on; this build can\'t build it in yet (waits for Longshot\'s mod import)' +
                         (f'; {state}' if state else '') if m.on else state)
            elif m.elsewhere:
                state = (f'code patch: not built into this build; {PATCH_BUILD.name} has it' +
                         (f'; {state}' if state else '') if m.on else state)
            elif m.loads and m.exefs:
                state = 'its exefs part (Switch code) is skipped' + (f'; {state}' if state else '')
            if m.name in self.gb_updates:
                v = self.gb_updates[m.name][1].get('_sVersion')
                state = f'update on GameBanana{f" (version {v})" if v else ""}' + (f'; {state}' if state else '')
            self.row_notes[i] = state
            if tag == 'clash':
                self.clash_rows.add(i)
            if query and query not in m.name.lower() and query not in m.folder.lower():
                continue
            self.tree.insert('', 'end', iid=str(i), tags=(tag,) if tag else (),
                             values=('On' if m.on and m.loads else 'Off', m.name, state))
        if keep is not None and self.tree.exists(str(keep)):
            self.tree.selection_set(str(keep))
            self.tree.see(str(keep))
        on = sum(m.on and m.loads for m in self.mods)
        text = f'{on} of {len(self.mods)} mods on'
        if problems:
            text += f'   -   {problems} lose files or pack members to another mod (red)'
        if self.dirty:
            text += '   -   not saved'
        if self.gb_updates:
            n = len(self.gb_updates)
            text += f'   -   {n} mod{"s have" if n > 1 else " has"} an update on GameBanana'
        busy = running()
        if busy:
            text += f'   -   {", ".join(busy)} is running: close it before saving (or tick Save while the game runs)'
        elif nxsave.ignore_running() and nxsave.game_running():
            text += f'   -   {nxsave.game_running()} is running: changed mods are used from its next start'
        state = 'disabled' if busy else 'normal'
        self.save_btn['state'] = state
        self.play_btn['state'] = state
        self.build_why = build_reasons(self.mods) if self.build_btn else []
        if self.build_btn:
            # the right next step only: Build game when the game needs building first, else Save and play
            self.build_btn['state'] = 'normal' if self.build_why and not busy else 'disabled'
            if self.build_why:
                self.play_btn['state'] = 'disabled'
                text += '   -   the game needs building first: press Build game'
        self.problems = problems
        self.status['text'] = text
        self.play_btn.configure(style='Gold.TButton' if str(self.play_btn['state']) == 'normal' else 'TButton')
        self.on_title(('* ' if self.dirty else '') + 'Mod loader')
        self.show_note()
        if self.on_filled:
            self.on_filled()

    def why_greyed(self, button):
        """A click on the greyed-out one of Build game / Save and play: why, and which one to use."""
        if not button.instate(['disabled']):
            return
        busy = running()
        if busy:
            why = f'{", ".join(busy)} is running: close it first (or tick Save while the game runs).'
        elif button is self.play_btn:
            why = ('The game needs building first, so Save and play would start it without these changes:\n\n' +
                   '\n'.join('  - ' + r for r in self.build_why) +
                   '\n\nPress Build game: it saves your mods and builds the game. Then play.')
        else:
            why = ('Nothing needs building: no code patch or code mod changed since the game was last built. Mods '
                   'that only replace game files are used straight away, so Save and play is enough.')
        messagebox.showinfo('Mod loader', why, parent=self)

    def selected(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def show_note(self):
        i = self.selected()
        if i is None or i >= len(self.mods):
            self.detail_name['text'] = 'Select a mod'
            self.detail_badge['text'] = ''
            self.detail_folder['text'] = ''
            self.detail_files['text'] = ''
            self.note['text'] = 'The list is every mod in this folder. On, off and order are kept when you press Save.'
            self.update_btn.pack_forget()
            return
        m = self.mods[i]
        on = m.on and m.loads
        self.detail_name['text'] = m.name
        self.detail_badge['text'] = 'On' if on else 'Off'
        self.detail_badge.configure(foreground=theme.GOLD if on else theme.DIM)
        self.detail_folder['text'] = m.folder
        n = len(m.files)
        source = gamebanana_source(MODS / m.folder)
        self.detail_files['text'] = f'{n} game file{"s" if n != 1 else ""}' + (
            f'\nFrom GameBanana: {source.get("file") or source.get("name")}'
            + (f' (version {source["version"]})' if source.get('version') else '') if source else '')
        if m.name in self.gb_updates:
            self.update_btn.pack(fill='x', pady=(4, 0), after=self.open_btn)
        else:
            self.update_btn.pack_forget()
        extra = '\n'.join(t for t in (self.row_notes.get(i, ''), NOTES.get(m.name, ''), self.pack_notes.get(m.name, ''),
                                      PATCH_WHY if m.patches else
                                      ELSEWHERE_WHY.format(build=PATCH_BUILD.name) if m.elsewhere else
                                      WAITING_WHY if m.waiting else
                                      EXEFS_WHY if m.exefs else '') if t)
        self.note['text'] = extra
        clash = False
        if self.tree.exists(str(i)):
            clash = 'clash' in (self.tree.item(str(i), 'tags') or ())
        self.note.configure(foreground=theme.ERROR if clash else theme.SOFT)

    def check_gamebanana(self, force=False):
        """In the background: which mods installed from GameBanana have a newer file there (at most every
        GB_RECHECK seconds, or now with force). The list shows them when the answer comes."""
        import threading
        import time
        folders = [m.folder for m in self.mods if gamebanana_source(MODS / m.folder)]
        if not folders or self._gb_result is not None or (not force and time.time() - self._gb_checked < GB_RECHECK):
            return
        self._gb_checked = time.time()
        box = self._gb_result = []

        def work():
            try:
                box.append(gamebanana_updates(folders))
            except Exception:
                box.append({})
        threading.Thread(target=work, daemon=True).start()
        self.after(500, self._gb_done)

    def _gb_done(self):
        box = self._gb_result
        if not box:
            self.after(500, self._gb_done)
            return
        self._gb_result = None
        names = {m.folder: m.name for m in self.mods}
        self.gb_updates = {names[f]: v for f, v in box[0].items() if f in names}
        self.fill(self.selected())

    def update_from_gamebanana(self):
        """The selected mod's newer file from GameBanana: the same checked download and import, replacing it."""
        i = self.selected()
        if i is None or i >= len(self.mods) or self.mods[i].name not in self.gb_updates:
            return
        info, f = self.gb_updates[self.mods[i].name]
        self.import_gamebanana_info(info, chosen=f)

    def open_selected(self):
        i = self.selected()
        folder = MODS if i is None or i >= len(self.mods) else MODS / self.mods[i].folder
        nxsave.open_folder(folder)

    def click(self, event):
        if self.tree.identify_region(event.x, event.y) == 'cell' and self.tree.identify_column(event.x) == '#1':
            row = self.tree.identify_row(event.y)
            if row:
                self.tree.selection_set(row)
                self.toggle()
                return 'break'

    def toggle(self, index=None):
        i = self.selected() if index is None else index
        if i is None or not 0 <= i < len(self.mods) or not self.mods[i].loads:
            return
        m = self.mods[i]
        m.on = not m.on
        if m.on:      # a mod switched on goes to the bottom of the mods that are on: it wins
            self.mods.remove(m)
            self.mods.insert(sum(x.on and x.loads for x in self.mods), m)
        else:
            self.mods.remove(m)
            self.mods.append(m)
        self.dirty = True
        self.fill(self.mods.index(m))

    def set_all(self, on):
        """Turns every mod that can load on or off. Save still has to be pressed."""
        if on:
            ons = [m for m in self.mods if m.on and m.loads]
            add = [m for m in self.mods if m.loads and not m.on]
            rest = [m for m in self.mods if not m.loads]
            if not add:
                return
            for m in add:
                m.on = True
            self.mods = ons + add + rest
        else:
            if not any(m.on and m.loads for m in self.mods):
                return
            for m in self.mods:
                if m.loads:
                    m.on = False
        self.dirty = True
        self.fill()

    def move(self, d):
        i = self.selected()
        if i is None:
            return
        j = i + d
        if not 0 <= j < len(self.mods) or self.mods[j].on != self.mods[i].on:
            return
        self.mods[i], self.mods[j] = self.mods[j], self.mods[i]
        self.dirty = True
        self.fill(j)

    # -- adding mods
    def import_folder(self):
        """A folder of mods (or one mod folder), the same copy as Add mods' folder choice."""
        from tkinter import filedialog
        if running():
            messagebox.showwarning('Add mods', f'Close {", ".join(running())} first.', parent=self)
            return
        if self.dirty and not messagebox.askyesno('Add mods', 'Forget the changes you have not saved?', parent=self):
            return
        path = filedialog.askdirectory(parent=self, mustexist=True,
                                       title='A mod folder (with romfs inside), or a folder of mods')
        if path:
            self._add_from(Path(path), None)

    def add_mods(self):
        """Copies mods into the mods folder: the ones that came with the toolbox, or any folder picked."""
        from tkinter import filedialog
        busy = running()
        if busy:
            messagebox.showwarning('Add mods', f'Close {", ".join(busy)} first.', parent=self)
            return
        if self.dirty and not messagebox.askyesno('Add mods', 'Forget the changes you have not saved?', parent=self):
            return
        try:
            tidy_bundled()
        except Exception:
            pass
        bundled = bundled_mods()
        # one question, three plain answers (two yes/no boxes in a row sent people to a folder picker by mistake)
        choices = ['A .zip file (or .rar / .7z): a download, HookyCreator...', 'A folder (a mod with romfs inside, '
                   'or a folder of mods)']
        if bundled:
            choices.append(f'The {len(bundled)} mods that came with the toolbox')
        kind = pick_one(self, 'Add mods: what do you want to add?', choices, ['zip', 'folder', 'bundled'][:len(choices)])
        if kind is None:
            return
        src = BUNDLED if kind == 'bundled' else None
        tmp = None
        if src is None:
            if kind == 'zip':
                path = filedialog.askopenfilename(parent=self, title='The mod (.zip)',
                                                  filetypes=[('Mod files', '*.zip *.rar *.7z *.tar *.gz *.tgz'),
                                                             ('All files', '*.*')])
                if not path:
                    return
                try:
                    tmp, src = unpack_mod_zip(Path(path))
                except Exception as err:
                    messagebox.showerror('Add mods', f'{Path(path).name} could not be opened:\n{err}', parent=self)
                    return
                import code_mods
                if code_mods.find_packages(tmp):          # (a code mod: it goes into Longshot's sources instead)
                    shutil.rmtree(tmp, ignore_errors=True)
                    if messagebox.askyesno('Add mods', f'{Path(path).name} is a code mod: it is built into the game by '
                                           'Longshot, not copied into the mods folder.\n\nOpen the Code mods window '
                                           'to add it there?', parent=self):
                        self.code_mods()
                    return
            else:
                path = filedialog.askdirectory(parent=self, mustexist=True,
                                               title='A mod folder (with romfs inside), or a folder of mods')
                if not path:
                    return
                src = Path(path)
        try:
            self._add_from(src, bundled, deep=tmp is not None)
        finally:
            if tmp:
                shutil.rmtree(tmp, ignore_errors=True)

    def _add_from(self, src, bundled, deep=False):
        folders = (bundled + [p for p in mod_folders(BUNDLED) if p.name.startswith('~')] if src == BUNDLED
                   else find_mod_folders(src) if deep else mod_folders(src))
        if not folders:
            if code_only(src):
                messagebox.showinfo('Add mods', f'{src}\n\nis Switch code only (an exefs part, no romfs).\n\n{EXEFS_WHY}',
                                    parent=self)
            else:
                messagebox.showinfo('Add mods', f'{src}\n\nhas no mods in it: a mod is a folder with a "romfs" folder '
                                    'inside.', parent=self)
            return
        self._add_folders(folders)

    def _add_folders(self, folders):
        # (the questions first: the copying then runs in the background, with the Working... window)
        # mods with an exefs part: only their romfs part can load on the PC ports
        code = [s for s in folders if not s.name.startswith('~') and has_exefs(s) and not patches_used(s)]
        romfs_only = set()
        if code:
            answer = messagebox.askyesnocancel(
                'Add mods', 'These mods have an exefs part:\n\n' + '\n'.join('  ' + plain(s.name) for s in code) +
                f'\n\n{EXEFS_WHY}\n\nWithout their code, their romfs part may do nothing, or only part of what the '
                'mod is for (new menu text with nothing behind it, for example).\n\nYes: add only their romfs part.'
                '   No: skip these mods.', icon='warning', parent=self)
            if answer is None:
                return False
            if answer:
                romfs_only = {plain(s.name) for s in code}
            else:
                folders = [s for s in folders if s not in code]
                if not folders:
                    self.status['text'] += '   -   nothing added'
                    return False
        have = {plain(p.name).lower(): p for p in MODS.iterdir() if p.is_dir()} if MODS.is_dir() else {}
        replace = set()
        for src in folders:
            name = plain(src.name)
            old = have.get(name.lower())
            if src.name.startswith('~') or old is None or Path(old).resolve() == src.resolve():
                continue
            if messagebox.askyesno('Add mods', f'"{name}" is there already. Replace it with this copy?', parent=self):
                replace.add(name)
        try:
            import busy
            added, replaced, skipped = busy.run(self, f'Copying {len(folders)} mod{"s" if len(folders) != 1 else ""} '
                                                f'into\n{MODS}...',
                                                lambda: install(folders, lambda n: n in replace, romfs_only))
        except OSError as err:
            messagebox.showerror('Add mods', f'The mods could not be copied:\n{err}', parent=self)
            self.dirty = False
            self.reload()
            return False
        self.mods = scan()
        self.last_added = list(added) + list(replaced)
        self.dirty = bool(added or replaced)
        self.fill()
        if added or replaced:
            self.status['text'] += f'   -   added {len(added) + len(replaced)}: press Save to use them'
        else:
            self.status['text'] += '   -   nothing new to add'
        return bool(added or replaced)

    # -- dropped on the window (dragdrop.py): each thing dropped is sorted out
    def add_paths(self, paths):
        """Files and folders dragged in: a code mod (a package with mod.json and a "longshot" folder, in a zip or a
        folder) goes into Longshot's sources after asking; any other zip or folder with romfs mods in it is copied into
        the mods folder like Add mods; anything else is said. True when something was imported."""
        import code_mods
        if running():
            messagebox.showwarning('Add mods', f'Close {", ".join(running())} first.', parent=self)
            return False
        code, normal, bad, tmps = [], [], [], []

        def sort_out():                    # (in the background: big zips take a while to unpack; no Tk in here)
            for p in (Path(x) for x in paths):
                try:
                    if p.is_file() and p.suffix.lower() in ARCHIVES:
                        tmp, src = unpack_mod_zip(p)
                        tmps.append(tmp)
                    elif p.is_dir():
                        src = p
                    else:
                        bad.append(f'{p.name}: not a mod archive (.zip, .rar, .7z) or a folder')
                        continue
                    if code_mods.find_packages(src):
                        code.append((p, src))
                    elif find_mod_folders(src):
                        normal.extend(find_mod_folders(src))
                    elif code_only(src):
                        bad.append(f'{p.name}: Switch code only (an exefs part, no romfs): Longshot, Triforce and '
                                   'NX2navi cannot run it')
                    elif is_generator(src):
                        bad.append(f'{p.name}: scripts that make the mod on your PC from your game files, not a mod '
                                   'itself. The toolbox does not run downloaded scripts: follow its README (it can '
                                   'write into the mods folder itself).')
                    else:
                        bad.append(f'{p.name}: no mod in it (a mod has a "romfs" folder, a code mod a mod.json)')
                except Exception as err:
                    bad.append(f'{p.name}: {err}')
        try:
            import busy
            names = ', '.join(Path(x).name for x in paths)
            busy.run(self, f'Opening {names[:80]}{"..." if len(names) > 80 else ""}...', sort_out, title='Add mods')
            if bad:
                messagebox.showinfo('Add mods', 'Not added:\n\n' + '\n'.join(bad), parent=self)
            done = False
            for p, src in code:
                done = self.add_code_mod(p, src) or done
            if normal:
                if self.dirty and not messagebox.askyesno('Add mods', 'Forget the changes you have not saved?',
                                                          parent=self):
                    return done
                done = self._add_folders(normal) or done
            return done
        finally:
            for t in tmps:
                shutil.rmtree(t, ignore_errors=True)

    # -- a mod's page on GameBanana: its file downloaded, then added as a dropped file is
    def from_link(self, url=None):
        """Paste a page, or pass the page (the GameBanana tab's box). Lookup, then the same import either way."""
        import busy
        if running():
            messagebox.showwarning('Add mods', f'Close {", ".join(running())} first.', parent=self)
            return
        if not url:
            try:
                clip = self.clipboard_get()
            except tk.TclError:
                clip = ''
            url = ask_text(self, 'From a link', 'A mod\'s page on GameBanana (like https://gamebanana.com/mods/742970):',
                           clip if GB_MOD.search(clip or '') else '')
        if not url:
            return
        try:
            info = busy.run(self, 'Looking up the mod on GameBanana...', lambda: gamebanana_mod(url),
                            title='From a link')
        except (ValueError, OSError) as err:
            messagebox.showerror('From a link', str(err), parent=self)
            return
        self.import_gamebanana_info(info)

    def import_gamebanana_info(self, info, chosen=None):
        """The file pick, the virus-scan warning, the MD5-checked download, then import. chosen: a file already picked
        (View mod); otherwise the only file, or a list to pick from. Nothing is downloaded when the scan is not clean."""
        import busy
        if running():
            messagebox.showwarning('Add mods', f'Close {", ".join(running())} first.', parent=self)
            return
        files = gamebanana_files(info)
        if not files:
            messagebox.showinfo('From a link', f'{info["name"]} has no file to download.', parent=self)
            return
        if 'ocarina' not in info['game'].lower() and not messagebox.askyesno(
                'From a link', f'{info["name"]} is a mod for {info["game"] or "another game"}, not Ocarina of Time.\n\n'
                'Add it anyway?', icon='warning', parent=self):
            return
        if chosen is None:
            f = files[0] if len(files) == 1 else pick_one(self, f'{info["name"]}: which file?',
                                                           [file_label(x) for x in files], files)
        else:
            f = chosen
        if f is None:
            return
        blocked = file_blocked(f)
        if blocked:
            messagebox.showerror('From a link', f'{f.get("_sFile", "That file")}: GameBanana\'s virus scan says '
                                 f'"{blocked}". Not downloaded.', parent=self)
            return
        folder = download_folder()
        if not messagebox.askyesno('From a link', f'Download {file_label(f)}\nfrom {info["name"]} on GameBanana, into '
                                   f'{folder}?', parent=self):
            return
        try:
            path = busy.run(self, f'Downloading {f["_sFile"]}...', lambda: gamebanana_download(f, folder),
                            title='From a link')
        except (ValueError, OSError) as err:
            messagebox.showerror('From a link', f'{f["_sFile"]} could not be downloaded:\n{err}', parent=self)
            return
        # the download is kept until it is in: imported first, then (if wanted) deleted
        if not messagebox.askyesno('From a link', f'Downloaded:\n{path}\n\nImport it now?', parent=self):
            self.status['text'] += f'   -   downloaded {path.name} (not imported): it is in {folder}'
            return
        self.last_added = []
        if not self.add_paths([str(path)]):
            messagebox.showinfo('From a link', f'{path.name} was not imported, so it is kept:\n{path}', parent=self)
            return
        names = {n.lower() for n in self.last_added}
        for m in self.mods:
            if m.name.lower() in names:
                try:
                    remember_gamebanana(MODS / m.folder, info, f)
                except OSError:
                    pass
                self.gb_updates.pop(m.name, None)
        self.fill(self.selected())
        if messagebox.askyesno('From a link', f'{path.name} is imported.\n\nDelete the downloaded file?\n{path}',
                               parent=self):
            try:
                path.unlink()
            except OSError as err:
                messagebox.showerror('From a link', f'{path.name} could not be deleted:\n{err}', parent=self)

    def add_code_mod(self, dropped, src):
        """A code mod dropped in: into Longshot's sources (asked first), then Build."""
        import busy
        import code_mods
        if not messagebox.askyesno('Code mods', f'{dropped.name} is a code mod: it changes how the game works, so it '
                                   'goes into Longshot\'s own sources, and then you press Build in the Longshot '
                                   'Launcher (a full build).\n\nPut it in?', parent=self):
            return False
        try:
            names = busy.run(self, 'Putting the code mod into Longshot\'s sources...',
                             lambda: code_mods.install(src), title='Code mods')
        except (code_mods.CodeModError, OSError) as err:
            messagebox.showerror('Code mods', str(err), parent=self)
            return False
        finally:
            self.after_code_change()
        if messagebox.askyesno('Code mods', f'Put in: {", ".join(names)}\n\nNow press Build in the Longshot Launcher. '
                               'Open it now?', parent=self):
            exe = code_mods.launcher_exe()
            if exe:
                subprocess.Popen([str(exe)], cwd=str(exe.parent))
        return True

    # -- saving and playing
    def save(self):
        busy = running()
        if busy:
            messagebox.showwarning('Mod loader', f'Close {", ".join(busy)} first.', parent=self)
            return False
        try:
            import busy
            mods = list(self.mods)
            done = busy.run(self, 'Saving the mods, merging packs and building the size table from the game files...',
                            lambda: apply(mods))
        except (OSError, ValueError) as err:
            messagebox.showerror('Mod loader', f'Saving did not finish:\n{err}', parent=self)
            self.dirty = False
            self.reload()
            return False
        self.dirty = False
        self.mods = scan()
        self.fill()
        self.status['text'] = (self.status['text'] + f'   -   saved ({len(done)} renamed)')
        return True

    def play(self):
        if not GAME_EXE.is_file():
            messagebox.showerror('Mod loader', f'{GAME_EXE} is not there.', parent=self)
            return
        exe, older = GAME_EXE, None
        names = [m.name for m in self.mods if m.on and m.elsewhere]
        if names:        # (code patches this new-launcher build can't build in: offer the older build that does)
            one = len(names) == 1
            answer = messagebox.askyesnocancel('Save and play', (
                f'{", ".join(names)} {"is a code patch" if one else "are code patches"}. This build '
                f"({nxsave.build_version(GAME) or GAME.name}, the new Longshot Launcher's) can't build code patches "
                f'in yet, so {"it" if one else "they"} would not work in it.\n\n'
                f'Play {PATCH_BUILD.name} instead? It builds them in and uses the same mods.\n\n'
                f"Yes: play {PATCH_BUILD.name}\nNo: play this build without them\nCancel: don't play"), parent=self)
            if answer is None:
                return
            if answer:
                older = PATCH_BUILD
                exe = nxsave.program(older, 'longshot.exe')
        if self.save():
            if older:
                write_mods_list([m.folder for m in self.mods if m.on and m.loads], older)
                need = build_reasons(self.mods, older)
                if need:
                    messagebox.showinfo('Save and play', f'Saved. {older.name} must be built again first:\n\n' +
                                        '\n'.join(need) + f'\n\nIn the Folders tab, pick {older.name} under Games '
                                        'found, open the toolbox again, then press Build game.', parent=self)
                    return
            already = nxsave.game_running()
            if already:          # ("Save while the game runs" is on: saved, but no second copy of the game)
                messagebox.showinfo('Mod loader', f'Saved. {already} is running already, so it was not started again: '
                                    'restart it to use the changed mods.', parent=self)
                return
            subprocess.Popen(play_command(exe, older), cwd=str(exe.parent))
            self.after_play()

    def toggle_ignore_running(self):
        """The "Save while the game runs" checkbox: asked once when ticked, then remembered."""
        var = nxsave.ignore_running_var(self)
        if var.get() and not messagebox.askyesno('Save while the game runs', nxsave.IGNORE_RUNNING_WARNING,
                                                 icon='warning', parent=self):
            var.set(False)
        nxsave.set_ignore_running(var.get())
        self.fill()

    def restyle(self):
        """New theme colours (the toolbox's Look tab) on what does not follow the ttk styles by itself."""
        self.tree.tag_configure('off', foreground=theme.DIM)
        self.tree.tag_configure('clash', foreground=theme.ERROR)
        self.where.configure(foreground=theme.SOFT)
        self.detail_folder.configure(foreground=theme.MUTED)
        self.detail_files.configure(foreground=theme.SOFT)
        self.show_note()
        self.play_btn.configure(style='Gold.TButton' if str(self.play_btn['state']) == 'normal' else 'TButton')

    def may_close(self):
        """True when the window may close: nothing unsaved, or the player said to drop it."""
        return not self.dirty or messagebox.askyesno('Mod loader', 'Close without saving your mod changes?', parent=self)

    def close(self):
        if self.may_close():
            self.winfo_toplevel().destroy()


def main():
    if '--list' in sys.argv:          # what the window would show, without it
        mods = scan()
        cl = clashes(mods)
        on = [m for m in mods if m.on and m.loads]
        for m in mods:
            print(f'{"on " if m.on and m.loads else "off"}  {m.folder:40} -> {m.target(on.index(m) + 1 if m in on else 0):40}'
                  f' {len(m.files):3} files  {cl.get(m.name, "")}')
        return
    root = tk.Tk()
    theme.apply(root)
    import icons
    icons.apply(root)
    root.geometry('1000x560')
    root.minsize(860, 420)
    app = App(root)
    app.pack(fill='both', expand=True)
    root.protocol('WM_DELETE_WINDOW', app.close)
    try:
        import dragdrop
        dragdrop.enable(root, app.add_paths)
    except Exception:
        pass
    root.mainloop()


if __name__ == '__main__':
    main()
