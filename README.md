<img src="docs/icon.png" width="96" align="right" alt="Link's Tool Box icon">

# Link's Tool Box

**Mod loader and save editor for *The Legend of Zelda: Ocarina of Time* on [Longshot](https://git.magicbean.dev/MagicBeanDev/Longshot), the PC port** (still in development; see [Longshot](#longshot) below). It also works with Triforce, but I don't recommend it.

> [!NOTE]
> **This tool will probably become obsolete.** Longshot finally has mod support built in (its Mod API, since December 2026). Its launcher and in-game **Mods** tab now install mods, switch them on and off, set their order and build in code patches. Longshot is also starting to merge packs that change the same file and fix the size table, two jobs the toolbox did for you. Once Longshot's own mod support settles, you probably won't need this toolbox to load mods. I'll keep updating the toolbox anyway, because I like how it works. It still works with current Longshot builds, and some of its parts aren't in Longshot yet: the save editor, cheats, the GameBanana browser and the song players.

One small Windows app for everything around the game:

- **Find and install mods without leaving the app:** browse and search GameBanana's Ocarina of Time mods, and install one with a click. The toolbox remembers where each one came from and tells you when it has an update.
- **Switch your mods on and off** and set their order before you play. Clashes are shown, and packs two mods both change are merged for you.
- **Edit your saves** (hearts, magic, rupees, items, ammo, bottles, keys and story progress) using the names the game itself uses.
- **Cheats while you play (Longshot):** warp anywhere and switch Link's age with the game's own debug tools, and watch your hearts, rupees and position live.
- **A song player:** Link plays the game's songs, your own, songs from [Ocarina Hero](https://ocarinahero.app/#catalog) or a MIDI file on his ocarina for you. The same songs (or any MIDI file) can also play on **stepper motors** or a synth.

A sidebar opens Home, My Mods, GameBanana, the save editor, Cheats & Song Player, Synth Player, and Settings.

![Home: the game, Play, Start with cheats connection, and your mods](docs/home.png)

## Download

**Quickest (Windows):** paste this into PowerShell. It downloads the newest version and opens its installer (click **Install**, or **Upgrade** if it's installed already):

```powershell
irm https://raw.githubusercontent.com/losava/Links-Toolbox/main/install.ps1 | iex
```

Or get **`Link Toolbox.zip`** from the [Releases](../../releases) page, then use it either way:

- **Installed app (recommended):** double-click **`Install Link Toolbox.bat`** in the unzipped folder (details below). It stays in one place, so your settings (game, folders, shared builds, look) are kept through every update.
- **Portable:** unzip it anywhere (even a USB stick) and double-click **`Link Toolbox.bat`**. Nothing is installed: to remove it, delete the folder. It updates itself too, but a fresh download starts with no settings. You can install it later from its **Updates** tab (**Install as an app**), and its settings and backups come along.

**Install it (Windows):** in the unzipped folder, double-click **`Install Link Toolbox.bat`**. It installs the toolbox for you to `%LOCALAPPDATA%\Programs\Link Toolbox` (no admin needed), with Start menu and Desktop shortcuts, and an entry in **Windows Settings → Apps** to uninstall it. Running it again over an installed copy upgrades it and keeps your settings. Installing from a portable copy you've used brings that copy's settings and backups along.

**Updates:** the **Updates** tab shows your version and checks GitHub for a newer one, by itself when the toolbox opens (you can turn that off) or with a button. It only tells you: nothing changes until you click **Update now**. That downloads the new version, closes the toolbox, puts it in place and reopens it, keeping your settings, backups, names lists and icon. This works for both the portable and the installed app.

**Uninstall (installed app):** the Updates tab's **Uninstall Link's Tool Box (this app)** button, or Windows Settings → Apps. It removes only the toolbox app, its shortcuts and its Apps entry, after asking first. The game, your game saves and your mods are not touched. For the portable copy, just delete its folder.

**Linux (new, untested):** get **`Link Toolbox (Linux).tar.gz`** instead, unpack it (`tar xzf "Link Toolbox (Linux).tar.gz"`) and open **`Link Toolbox.sh`**. It uses your system's Python, which must be **3.10 or newer with Tk** (`python3-tk`, `python3-tkinter` or `tk`); on a Python older than 3.14 it also needs **zstandard** (`python3-zstandard` or `python-zstandard`) to read the game's packed files. If something is missing, the script says what to install. If the toolbox cannot start, it says why and writes the details to `Link Toolbox error.log` next to the script. It works best with Longshot's Linux build, whose saves are in `~/.local/share/longshot/save`. The slot picture needs Pillow, ImageMagick or ffmpeg. The Linux version hasn't been tried on a real Linux PC yet, so please report what works.

The first time, it also makes a **Link's Tool Box** shortcut with the toolbox's icon next to the `.bat` file (a `.bat` can't have an icon of its own), so you can use that shortcut from then on. There's nothing to install: the zip brings its own Python. You need Windows 10 or 11 and a game built with Longshot. The toolbox finds the game where Longshot's launcher built it (`Games\Longshot`), or asks you once for the folder that has `longshot.exe`.

## How to start the game (with your mods)

**Don't start `longshot.exe` yourself.** On the new Longshot Launcher, the `longshot.exe` in `versions\<version>\builds\default` plays a different profile: your saves won't show, and your mods' code patches (like Auto Jump) can be left out. Start the game one of these ways instead, and you get your mods and your saves:

- the **Play Longshot** shortcut on your Desktop (make it in the **Look** tab: **Play shortcut on the Desktop...**)
- the **Play** button on **Home** (it saves your mods, then starts the game the same way)
- **Save and play** on **My Mods**
- the Longshot Launcher's own **Play** button

After **Build game**, press **Play** in the window that says the build is done.

## Find mods on GameBanana (and keep them up to date)

The **GameBanana** page lists [GameBanana's Ocarina of Time mods](https://gamebanana.com/games/26242) right inside the toolbox, so you don't have to download zips and add them by hand.

1. Open **GameBanana** in the sidebar. Sort by **Newest**, **Most liked**, **Most downloaded** or **Most viewed**, or type in the search box and press **Search**. Switch between the **Big** view and **Cards**, and keep scrolling for more.
2. Press **View mod** on one you like, pick its file, and it is downloaded and installed. Each download is checked first: GameBanana's own virus-scan result, then an MD5 check that the file is the one GameBanana lists. Then it is added like any other mod.
3. Press **Save** on **My Mods** (or **Play**) to use it.

Already have a link? Paste a `https://gamebanana.com/mods/...` address into **From a link** on that page (or on My Mods) and it takes the same steps.

**Updates:** a mod you install from GameBanana remembers which mod and file it came from (a small `gamebanana.json` next to its `romfs` folder). My Mods looks for a newer file on GameBanana in the background, every few hours while the toolbox is open. When there is one, the mod's notes say **update on GameBanana**, and selecting it shows an **Update from GameBanana** button that downloads and installs the new file the same checked way, replacing the old one. Mods you added another way aren't looked up.

![The GameBanana page](docs/gamebanana.png)

## Mods included

The zip comes with six mods in its `mods` folder. Install them from **My Mods**: click **Add mods...**, pick **The mods that came with the toolbox**, then press **Save**.

Each mod can also be downloaded on its own (the **Download** links below): add its zip with **Add mods...** > **A .zip file**, or drag it onto the toolbox.

| Mod | What it does | Picture | Download |
|---|---|---|---|
| Young Link Mirror Shield | Young Link holds the Mirror Shield in his hand | <img src="docs/mod-mirror-shield.png" width="240" alt="Young Link with the Mirror Shield"> | [Download](https://github.com/losava/Links-Toolbox/releases/latest/download/Mod.Young.Link.Mirror.Shield.zip) |
| Young Link Hylian Shield | Young Link holds the Hylian Shield in his hand, like the Deku Shield | <img src="docs/mod-hylian-shield.png" width="240" alt="Young Link with the Hylian Shield"> | [Download](https://github.com/losava/Links-Toolbox/releases/latest/download/Mod.Young.Link.Hylian.Shield.zip) |
| Young Link All Items | Young Link can pick the adult's items in the menu (big swords, Mirror Shield, hookshot...) | <img src="docs/mod-all-items.png" width="240" alt="Young Link with the Megaton Hammer"> | [Download](https://github.com/losava/Links-Toolbox/releases/latest/download/Mod.Young.Link.All.Items.zip) |
| Biggoron One-Handed | The Biggoron Sword and the Giant's Knife swung with one hand | <img src="docs/mod-biggoron-one-handed.png" width="240" alt="Young Link with the Biggoron Sword in one hand"> | [Download](https://github.com/losava/Links-Toolbox/releases/latest/download/Mod.Biggoron.One-Handed.zip) |
| Young Link Adult Motions | Young Link gets the adult's motions for the big swords, hookshot, bow and hammer | | [Download](https://github.com/losava/Links-Toolbox/releases/latest/download/Mod.Young.Link.Adult.Motions.zip) |
| Young Link Two-Handed Swords *(comes switched off)* | The Biggoron Sword swung with both hands, as the adult does. Needs Young Link Adult Motions. | <img src="docs/mod-two-handed-swords.png" width="240" alt="Young Link holding the Biggoron Sword with both hands"> | [Download](https://github.com/losava/Links-Toolbox/releases/latest/download/Mod.Young.Link.Two-Handed.Swords.zip) |

*The pictures show young Link wearing PlayableMalonCostumes, a separate mod by another author that is not included.*

**Biggoron One-Handed** and **Young Link Two-Handed Swords** both change the Biggoron Sword's file, so only one can be on. One-Handed comes switched on. To swing it with two hands, switch One-Handed off and Two-Handed on in the Mods tab, then press **Save**.

They're made for **Ocarina of Time v131072** built with Longshot, and may not work on another version. Pressing Save also builds the size table (`~Size Table`) from your own game, and merges `.pack.zs` files that more than one mod changes (`~Merged Packs`).

## Features

### Home
The game you are playing and its Longshot (or Triforce) version, a gold **Play** button, **Start with cheats connection** (see [Cheats & Song Player](#cheats--song-player-longshot)), **Open Longshot Launcher**, **Switch game version**, and three counts: installed mods, mods turned on, and mods that lose a file to another mod. Under that, a short list. Click **On** to turn a mod on or off. **Play** uses the same path as **Save and play**, including `Longshot.exe play --profile` on a new launcher build. If the game needs building first, Play stays grey and says so: press **Build game** on My Mods. Home can also follow the build you pick in the Longshot Launcher, and tells you once a day when a newer Longshot is out (it only opens the launcher: it never downloads or builds anything itself).

### My Mods
- **Game** at the top picks whose mods you see: each game's `mods` folder (Triforce and NX2navi share one, Longshot has its own), plus any you keep from Settings, Folders. Save and play starts that game.
- Lists every mod in that `mods` folder. Click **On** to turn a mod on or off. The pane on the right shows that mod's folder, how many game files it has, and any clash. **All on** and **All off** change the whole list. Press **Save** to keep it.
- Set the order: when two mods replace the same file, the lower one wins, and clashes are shown in red.
- **Save and play** starts the game with your choice.
- **Add mods...** copies mods in: the ones that come with the toolbox, a folder you pick, or a **.zip** (from HookyCreator or a download). The mods inside a zip are found wherever they are in it.
- **Drag and drop** (Windows): drag mods from Explorer onto the window, any tab. It sorts them out: a code mod goes into Longshot's sources (it asks first), a `.zip` or a folder with `romfs` mods is copied in like Add mods, and anything else is listed as not added.
- **Mods with an `exefs` part** (`.ips` / `.pchtxt` patches, or a `subsdk` plugin such as exlaunch mods) are Switch code, which Longshot, Triforce and NX2navi never run: they compiled the game's code ahead of time. The toolbox says so when you add one and offers to add only its `romfs` part (which may do little without its code) or to skip it. `.rar` and `.7z` work like `.zip`.
- **Code mods...** (Longshot): mods that change how the game works, not just its files. See [Code mods](#code-mods-longshot) below.
- **Updates from GameBanana:** a mod installed from GameBanana shows **update on GameBanana** in its notes when a newer file is out, with an **Update from GameBanana** button. See [Find mods on GameBanana](#find-mods-on-gamebanana-and-keep-them-up-to-date).
- Builds the shared size table Triforce needs for mods that make game files bigger (the `~Size Table` folder), every time you press Save.
- **Merged packs.** A `.pack.zs` is one archive of many small files. When two mods that are on both carry one, Save merges them into `~Merged Packs` (the game's original, plus each mod's new and changed files inside it, removals kept) instead of letting the lower mod replace the whole archive. The lower mod still wins a file both changed, and that is shown in red with the other clashes. A pack only one mod carries is left as it is. The folder loads after your mods and before `~Size Table`, the size table counts it, and it is removed when nothing needs merging. Your own mod folders are never edited. Works for Triforce and Longshot.
- Won't change mods while the game is running, unless you tick **Save while the game runs** (on My Mods and in the save editor; it asks once and is remembered). The game then uses changed mods from its next start, and may write over an edited save when it saves itself.

![The Mods tab](docs/mods.png)

### GameBanana
**Discover mods** lists Ocarina of Time mods from [GameBanana](https://gamebanana.com/games/26242) (newest, most liked, most downloaded, most viewed), with search, a **Big** view and **Cards**, and endless scrolling. Each card shows the picture, the author, likes, downloads and views. **View mod** shows the files and installs one into the toolbox: the same checks as pasting a link (GameBanana's virus-scan result, an MD5 check, then the usual import, including a script pack that is not a mod). **Mod page** opens the site. **From a link** on that page pastes a `https://gamebanana.com/mods/...` address and runs the same steps. Pictures are kept in a small cache on your PC. A mod GameBanana has given a content rating is marked, not hidden. Installed mods are watched for updates: see [Find mods on GameBanana](#find-mods-on-gamebanana-and-keep-them-up-to-date).

### Cheats & Song Player (Longshot)
Connects to Longshot's own [control bridge](https://git.magicbean.dev/MagicBeanDev/Longshot/src/branch/main/docs/dev/reference/control-bridge.md) while you play:

- **Now:** your hearts, rupees, age, map and position, live.
- **Age:** **Switch age** flips Link between young and adult.
- **Warp:** a button for each place you can go. Click one to warp there (to the map for Link's age).

Warp and Switch age are the game's own debug tools (the same teleport and age switch as its Debug tab), so the game can say no, for example during a cutscene or a load; the buttons wait until it's done. Nothing reads or writes the game's memory.

**How to use it:** press **Start with cheats connection** (on Cheats or on Home), not Play: the bridge is only on when the game starts that way. Once you're in the game, press **Connect**. It works with a game built by the new Longshot Launcher.

![The Cheats & Song Player page: the game now, Age, and the Ocarina](docs/cheats.png)

#### Ocarina
Pick a song and Link plays it: the toolbox takes the ocarina out (D-pad left) and presses its buttons for you, as you would (L R A Y X for D F A B and the high D; the D-pad bends a note a semitone and the stick a whole tone).

- **The game's songs:** a button for each of the twelve, from Zelda's Lullaby to the Prelude of Light.
- **Your songs:** a **Search** box shows only the buttons that match, and **Sort** puts them A to Z, Z to A, newest or oldest first. **Add song...** saves one as its own button, with its name, notes and **BPM**. Type the notes in (`D F A B D^`, with `A+`/`A-` for a semitone bend, `A++`/`A--` for a whole tone, `A/0.5` for half a beat and `.` for a rest), paste a song's link from [Ocarina Hero](https://ocarinahero.app/#catalog) and press **Get notes** (it reads that one song's notes, with their real timing, when you ask), or **Import MIDI...** (it takes the melody part you pick and fits it to the ocarina).
- **Ocarina Hero songs...:** if you've downloaded [Ocarina Hero](https://github.com/ArielFalcon/ocarina-hero)'s source, point the toolbox at that folder once and search its songs by name and pick one, several (Ctrl or Shift) or **Select all**: **Play** (Link plays it at its BPM; it also gets a button) or **Add to my songs** (a button each). The songs are read from your copy; none ship with the toolbox.
- **BPM:** a slider and a box. The timing follows the game's own frame rate, so a song keeps its speed however fast the game runs.
- **Stop**, or press **B** in the game to put the ocarina away: the song stops at once and nothing else gets pressed. Long songs are sent in pieces (the game queues 256 presses at a time).

### Synth Player
Its own tab: plays songs on stepper motors, with no game needed. It is also an app of its own, [Stepper Synth Player](https://github.com/losava/Stepper-Synth-Player) (the same code: Link's Tool Box uses it from there), with the Arduino firmware for the board. Pick your board's USB (COM) port (an Arduino shows by its name, like *USB-SERIAL CH340 (COM5)*) and the baud its sketch reads MIDI at (115200 by default), and the toolbox sends the MIDI notes itself, so loopMIDI and Hairless MIDI-Serial aren't needed. Close Hairless or the Arduino IDE first: only one program can use the port. A Windows MIDI device (for a synth) works too.

- **Play a MIDI file...:** the song as written (its real pitches and tempo changes), the part you pick or all of them. The file then gets a button under **Your MIDI songs** (never twice), with **Search** and **Sort** (A to Z, Z to A, newest or oldest added): right-click one to **Rename...**, **Choose part...** or **Delete** the button (the file stays).
- **Song folder:** pick a folder of MIDI files, or your copy of Ocarina Hero, and each song gets a button, with **Search** and **Sort** (by name or file date). **Add all to my songs** puts them all under Your MIDI songs (none twice), or right-click one for **Add to my songs** (and a MIDI file's part). **Rescan** picks up new files.
- **Play a song...** (the game's songs and your ocarina songs), **Ocarina Hero songs...** (search your copy of Ocarina Hero's songs; they play from their original melody, and get a button under Your MIDI songs), **Play my notes** (with its own BPM), and **Stop** (it lets go of every note).
- **Notes the motors play cleanly:** stepper motors shake on some speeds instead of singing. The toolbox moves each song as a whole to land on the notes the motors play cleanly (measured on the author's board: F4 to B5 and a few lower notes), and moves any rough note left to a clean octave.

![The Synth Player tab](docs/synth-player.png)

### Save editor
Pick the **Game** whose saves you're editing (Triforce, NX2navi or Longshot: each keeps its own saves, and the top bar always shows which one and its folder), then a save slot. Each slot shows its summary and the picture the game took when you last saved.

| Tab | What you can do |
|---|---|
| **Stats** | Hearts (in quarter steps) and heart containers; magic meter and magic; wallet and rupees; **switch Link between young and adult**; bag and quiver sizes; ammo and counts; the five bottles and their contents; small keys for every dungeon. Quick buttons: Full hearts, Full magic, Full wallet, Fill all, All keys. |
| **Inventory** | All 104 items by their in-game names, with group and usual age. Give or take away items, pick several at once, or give everything missing. Won't take away equipped items. |
| **Progress** | More than 6,000 story flags (events, talks and Navi hints, dungeons, places, items found, mini-games...), searchable and filtered by group and state. |
| **All entries** | Every value in the slot's files, for advanced editing. |

Every list sorts by any column: click the heading, and click again to reverse. **Save and play** saves your edits and starts the game, with the mods as set on My Mods. **Save to...** writes the slot, with your edits, to every save location the toolbox finds (Triforce, NX2navi, Longshot, all ticked by default) and into any slot you pick, so one save can be the same in every game. What was there before goes to the backups.

**Switching age:** a save keeps Link's age in the map he's saved on. Outdoors, each area has a young and an adult map (`KakarikoVillage_Child` and `KakarikoVillage_Adult`), so **Switch to adult / young** moves him to the other age's map, together with the file-select screen and the save's "is a child" flag. Dungeons and houses have one map for both ages, so the editor asks you to save outside first.

**Stats**: hearts, magic, rupees, ammo, bottles, keys, bags and the slot picture

![The Stats tab](docs/stats.png)

**Inventory**: give or take away any item, sorted and filtered by group, age and what you have

![The Inventory tab](docs/inventory.png)

**Progress**: every story flag, searchable and filtered by group and state

![The Progress tab](docs/progress.png)

**All entries**: every value in the save, by name

![The All entries tab](docs/all-entries.png)

### Settings
**Folders**, **Look** and **Updates** live here.

**Folders.** **Games found** lists every game the toolbox finds, by app: Triforce, Longshot, and NX2navi (whose `ocarina.exe` can sit in the same folder as Triforce's). Pick one and press Apply: the toolbox reopens with that game's program for Save and play, its mods and its saves. Or set a different game, mods or saves folder by hand. Leave a box empty for the default. Folders you fill in by hand (ones the toolbox didn't find) are **kept as choices** if the Keep box is ticked: they show up in Games found, in My Mods' Game list and in the Save editor's Game list. The **Kept choices** list shows every kept folder, each with a **Forget** button to remove it.

Three things to know:
1. A brand-new build gets linked when the toolbox next opens. If a launcher makes a new build and you start the game straight away without opening the toolbox, that build’s mods folder starts out empty. Opening the toolbox once links it, after which the build has the shared mods. (Saves are different: new Longshot builds always have theirs, through the launcher.)

2. Play one game at a time. With shared saves, two games writing the same save files at once could overwrite each other’s progress. The toolbox refuses to set up or stop sharing while a game is running.

3.Don’t delete the shared folders. The builds only point at them. Stop sharing is the safe way back: it puts a real copy into every build first.

![The Folders tab](docs/folders.png)

**Look.** Five themes (Dark green, Dark grey, Dark blue, Midnight purple, Light), an accent colour, and a colour for every page. Changes show at once and are remembered.

**Icon:** Link's Tool Box (the default), a Triforce, or a square cut from any save slot's picture (a slider picks which part). The icon is used on the window and the taskbar, and on the shortcuts, which you can also make on your Desktop.

![The Look tab](docs/look.png)

## Longshot

[Longshot](https://git.magicbean.dev/MagicBeanDev/Longshot) is another PC port of the same game, by MagicBeanDev (a continuation of Hookshot). It loads mods by the same rules as Triforce: a `mods` folder in the game folder, a `romfs` folder in each mod, `_` or `-` at the start of a name turns a mod off, the mod whose name sorts last wins, and only one size table is used. That means the Mods tab, the included mods, merged packs and the size table work with it too. Its saves have the same layout, so the save editor reads them as well.

### Code mods (Longshot)

Some mods change how the game works, for example **Hyrule Armory**, which adds Sword and Shield frames to the HUD. Longshot turns the game's code into a PC program when it builds the game, so its `mods` folder can only replace game files. A code mod has to go into Longshot's own sources, and then the game is built again.

The Mods tab's **Code mods...** window does that:

- **Add code mod...** takes the mod's `.zip` (or **Add from a folder...** for one you've unzipped). It puts the mod into every Longshot version the Longshot Launcher has (`%LOCALAPPDATA%\LongshotLauncher\toolchains`), and its own game files (pictures...) into your Longshot `mods` folder.
- First it checks every place in Longshot's code the mod connects to. If a Longshot version moved one, nothing is changed and it tells you.
- Then press **Open the Longshot Launcher** and **Build** there. That's a full build, about as long as the first one, and it needs about 60 GB free while it runs. Your game, saves and settings stay. Until you build, the Mods tab shows a red line as a reminder.
- **Remove** takes a code mod out again (then Build once more).
- **After a Longshot update** the new version's sources come without the mods. The toolbox remembers them, the Mods tab says they're missing, and **Put them back** puts them all in; then Build.
- A mod's options (like `HOS_HHS_ARMORY=0`) are shown when you select it. They go in a text file named `longshot_env.txt` beside `longshot.exe`, with no Build needed.

It works with mod packages made the Hyrule HUD Suite way (a `mod.json` with a `longshot` folder). It does exactly what those packages' own `Install.cmd` does, and uses the same list of installed mods (`%LOCALAPPDATA%\HyruleHUDSuite\installed`), so mods put in either way show up in both.

### Several builds (any app)

Some apps put every build in a folder of its own (Longshot's launcher always does), so a new build starts with an empty `mods` folder. This works for **every app**: Triforce, Longshot, NX2navi or another one that reads a `mods` folder.

- **New builds:** when the toolbox starts and finds a newer build of the app you use, it asks once to **copy your mods across** (on/off and order kept) and **switch to the new build**. It uses the build's version file (`triforce_version.txt`, `longshot_version.txt`), or else the program's date. The old build is left as it was, and the merged packs and the size table are rebuilt for the new one. Tick **Bring my mods to new builds without asking** (Folders tab) to have it done automatically. The save editor's names are reused, so a new build opens straight away.
- **One shared mods folder (optional):** Folders tab → **Use one shared mods folder...** makes one folder (e.g. `Games\Link Toolbox mods`) that **every build of every app** uses. Each build's `mods` folder becomes a link to it (a Windows junction, no admin needed), so the app reads it as its own. New builds are linked as soon as the toolbox finds them, so there's nothing to copy, ever. The mods already in those folders are moved into it, and any with clashing names are kept in `mods (before sharing)`. **Stop sharing** removes the links (never the shared folder itself) and can copy the mods back into every build.
- **Shared saves (optional):** Folders tab → **Use one shared saves folder...** gives **Triforce and Longshot one "user" folder** (the saves with their `save-tx`, `save-backup` and `temp`), e.g. `Games\Link Toolbox saves`. Triforce's `game\user` and Longshot's `%APPDATA%\Longshot` (and each Longshot build's `user`) become links to it. Longshot builds already share their saves through the launcher, so this is about Triforce and Longshot playing the same saves.
  - **You pick whose saves to start from.** The others are **never mixed in or deleted**: they're kept as they are, renamed `… (before sharing)`. Every save is also copied into the toolbox's `backups` first.
  - **Stop sharing** removes the links and gives each its own copy of the shared saves.
  - NX2navi is left out: its `profile` folder holds another account and other data.

**Longshot is still in development** (release candidates for now), so support here is early: anything Longshot changes may need a toolbox update.

To use it, open the **Folders** tab, set **Game folder** to Longshot's game folder (the one with `longshot.exe`, usually in `Games\Longshot` in your user folder), press **Apply**, then open the toolbox again. After that:

- **Mods:** in `mods` in that game folder.
- **Saves:** in `%APPDATA%\Longshot\save` when the game is started from Longshot's launcher, or in `user\save` in the game folder.
- **Save and play:** starts `longshot.exe`.
- If Triforce isn't installed, the toolbox finds Longshot's game folder by itself.

## Safety

- **Close the game before saving a save.** A running game writes over the save files when it saves.
- Every save first copies the old files into `app\backups\<date and time>\`. The **Backups folder** button opens it.
- Hearts, magic and rupees are written to both `progress.sav` and `caption.sav`, so the file-select screen matches.

## Run from source

The toolbox is plain Python with tkinter, and needs **Python 3.14 or newer** (for `compression.zstd`), or Python 3.10 to 3.13 with the `zstandard` module.

```bat
python toolbox.pyw
```

`mod_loader.pyw` and `save_editor.pyw` also open on their own. `python toolbox.pyw --selftest` opens every page (Home, My Mods, GameBanana, Save editor, and Settings' Folders, Look and Updates) and closes again without writing anything.

To build the shareable zip (the scripts plus a copy of a Python 3.14 folder that has tkinter):

```bat
python make_share_zip.py --python "C:\path\to\python314"
```

It writes `share\Link Toolbox.zip`. Upload that to a GitHub release.

### Files

| File | What it is |
|---|---|
| `toolbox.pyw` | The main window: Home, My Mods, GameBanana, Save editor, Settings |
| `mod_loader.pyw` | My Mods |
| `gamebanana_ui.py` | The GameBanana page: the list, the pictures, and install |
| `cheats_ui.py`, `control_client.py` | The Cheats & Song Player page and its client for Longshot's control bridge (also the ocarina songs, Ocarina Hero and MIDI reading) |
| `synth/` | [Stepper Synth Player](https://github.com/losava/Stepper-Synth-Player) (a git submodule: `git submodule update --init`): the Synth Player page (`synth_ui.py`), the songs and MIDI reading (`songs.py`), and playing to the board (`midi_out.py`) |
| `save_editor.pyw` | The save editor |
| `nxsave.py` | Reads and writes the save files, finds the game and saves, reads entry names from the game files, and reads and writes SARC packs |
| `oot_catalog.py` | The item list, and where hearts, magic, rupees, bags, bottles and keys are kept in a save |
| `size_table.py` | Builds the size table for mods |
| `pack_merge.py` | Merges `.pack.zs` archives that more than one mod changes |
| `theme.py` | Themes, the sidebar and page colours |
| `jpeg_win.py` | Turns the slot picture into PNG with Windows' own decoder |
| `icons.py` | Draws the icons, makes `icon.ico` from them or from a slot picture, and makes the shortcuts |
| `updater.py` | The Updates tab: checks GitHub's newest release, downloads it and puts it in place |
| `install.py` | Installs for this Windows user (shortcuts, Settings → Apps entry), and uninstalls |
| `install.ps1` | The one-line install: downloads the newest release and opens its installer |
| `code_mods.py` | Code mods for Longshot: puts them into Longshot's sources (checked first), takes them out, puts them back after an update |
| `code_mods_ui.py` | The Code mods window |
| `dragdrop.py` | Mods dragged onto the window from Explorer (Windows) |
| `builds.py` | Several builds of any app: copies the mods to a new build and switches to it; the shared mods folder (folder links) |
| `make_share_zip.py` | Builds `Link Toolbox.zip` (and, with `--linux`, the Linux `.tar.gz`) |

The names of the save's entries aren't stored in this repository. The toolbox reads them from your own game files the first time and keeps them in `names-cache-<number>.json` (one for each game folder, so Triforce and Longshot each have their own).

## Support me

Link's Tool Box is free. If it helped you and you'd like to say thanks, you can tip me on Venmo: **[@Losava](https://venmo.com/u/Losava)**. Completely optional.

<img src="docs/venmo.png" width="200" alt="Venmo QR code for @Losava">

## Credits

Link's Tool Box by **Cum_Dumpster**, released under the [MIT License](LICENSE).

Made for [Longshot](https://git.magicbean.dev/MagicBeanDev/Longshot) (by MagicBeanDev and the Longshot contributors, a continuation of Hookshot by NotRexed). It also works with [Triforce](https://git.triforceproject.com/triforce/source). Neither is part of this project, and neither ships with it.

The song player's Ocarina Hero support reads songs from [ocarinahero.app](https://ocarinahero.app/) (by ArielFalcon) only when you paste a link, or from your own download of its source; none of its songs ship with the toolbox, and this project is not affiliated with it. The idea of playing songs for you comes from the Ocarina Player mod for the Switch emulators.

This is a fan-made tool, not affiliated with or endorsed by Nintendo. The source code in this repository contains no game files. The included mods are changed copies of a few game files, and are only in the release download. You need your own copy of the game.
