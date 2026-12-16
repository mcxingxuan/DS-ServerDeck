# Dazzling Shadow Server Deck — User Manual

> Version 1.1.0 (public beta) · Windows 10 / 11 (x64) and Linux x86_64
>
> This manual follows the order "first launch → get one server running → daily operation → what to check when something breaks". If you are in a hurry, jump straight to Chapter 3 and Chapter 16 (troubleshooting).

---

## Contents

1. What this is
2. Install and first launch
3. One server in five minutes
4. Interface tour
5. Managing server instances
6. Download center
7. EULA: why the first start is blocked
8. Startup script generator
9. Instance page: overview / console / plugins / settings
10. Plugin web panels
11. Bot and phone remote control
12. Themes, language and the liquid background
13. Update notifications
14. Running on Linux
15. Data directory, backup and migration
16. Troubleshooting
17. Control API cheat sheet
18. Uninstall and feedback

---

## 1. What this is

**Dazzling Shadow Server Deck** is a desktop application that manages several Minecraft servers on one machine: download a core, start and stop it, watch the console, read the plugin list, open a plugin's own web panel inside the app, and control everything from a QQ bot or a phone browser.

It **does not modify** your server files and it does not proxy game traffic. It does exactly three things:

1. It launches the server process inside the directory you point at, using your startup script (or `java -jar`);
2. It reads that process's stdout / stderr in real time and can write commands back into its stdin;
3. It remembers the configuration of every instance, so everything is still there next time.

### Two builds

| Build | Size | Plugin web panels | Best for |
| --- | --- | --- | --- |
| Full | about 160 MB | opened as a tab inside the app | you do not want to switch browsers |
| **Lite** | about 45 MB | handed to the system browser | easy to copy, fast to start |

Both builds have identical features; the only difference is whether Chromium is bundled. In the Lite build, "Show inside the app" displays an explanatory page with a browser button instead of a blank view.

### Requirements

- Windows 10 1809 or newer / Windows 11, 64-bit; Linux x86_64;
- Running a server needs **Java 21** (Minecraft 1.20.5 and later, including the 26.x line). Older versions (1.16.5, 1.12.2 …) need Java 8 / 17 — follow whatever your server core requires;
- To *manage* servers the app itself does not need Java, but starting a server does, so either fill in the Java path or let the app find `java` on `PATH`.

---

## 2. Install and first launch

1. Download `DazzlingShadow-ServerDeck-1.1.0-win64-Lite.exe` into a folder **you can write to** (for example `D:\Minecraft\`). Do not put it in `C:\Program Files\`, which is read-only for normal users.
2. Double-click it. On first run Windows may show "Windows protected your PC" — click "More info → Run anyway".
3. The first launch shows the **user agreement**: click "Agree" to continue; "Decline and exit" closes the process immediately.
4. After agreeing you land on the main window. With no instances yet the right side is an empty state: drag a server folder into the window, or click "Add server".

### Where data lives

The app prefers to stay portable:

1. If the environment variable `DSSD_HOME` is set, that directory is used;
2. Otherwise `Data\` next to the executable;
3. If that directory is not writable, it falls back to `C:\Users\<you>\.dazzling-shadow-serverdeck\`.

Deleting `Data\` is a factory reset: instance list, settings and the accepted agreement all go away — but the server files under `Data\servers\` go with them, **so back up first**.

### Directory layout

```
DazzlingShadow-ServerDeck-1.1.0-win64-Lite.exe
Data\
├─ instances.json        instance list (name, path, script, memory, RCON)
├─ settings.json         global settings (theme, language, API port and token, bot config)
├─ servers\
│  └─ <instance name>\   ← this is your real server directory: world / plugins / server.properties
└─ logs\                 the app's own logs
```

`Data\servers\<instance name>\` is the **real server directory**, not a copy. Edit `server.properties`, drop in plugins or back up `world` in your file manager and the app sees the change immediately.

---

## 3. One server in five minutes

**Route A: start from nothing (recommended for a first run)**

1. Click "Download center" in the action bar.
2. On the "Servers" page pick a core (Paper, for example), choose a version (latest by default), keep the default target folder (`Data\servers`) and click "Download server jar".
3. When the progress bar finishes, the result bar at the bottom shows `✅ Download complete: paper 26.4 · …`. Click "Add as server" in that bar.
4. The new instance appears on the left and is selected automatically. Click "Start" in the top right.
5. If the directory is empty you get the **EULA dialog**: click "Agree and start", the app writes `eula.txt` (`eula=true`) on the spot and continues booting.
6. The console starts scrolling. When `Done (x.xxxs)! For help, type "help"` appears the server is up. Type commands into the box on the "Console" page (no leading `/` needed) and press Enter.

**Route B: take over an existing server**

1. Click "Add server", or drag the server folder into the window.
2. After you pick the directory the app detects things by itself: `start.bat` / `start.sh` / `run.bat` / `启动.bat` and similar scripts win, and only when there is no script does it fall back to `java -jar <jar>`.
3. Confirm, and click "Start".

> If you want the app to start the server through your script (so the memory and JVM flags inside the script are used), select that `.bat` / `.sh` when adding. If you want the app to build the command line itself, leave the script field empty.

---

## 4. Interface tour

```
┌───────────────────────────────────────────────────────────────┐
│ Add server  Downloads  Startup script  Bot  Help  About  Quit  │  ← action bar
│                                     [theme][liquid][中/EN]     │
├──────────────┬────────────────────────────────────────────────┤
│ instances    │  name  status  [Open folder][Restart][Stop][Start]│
│ ● Demo       │  Overview │ Console │ Plugins │ Settings         │
│   stopped    │                                                │
│ ● Production │  content of the selected tab                    │
│   running 2  │                                                │
├──────────────┴────────────────────────────────────────────────┤
│ Control service: running · port 8720      Theme: Deep Space    │  ← status bar
└───────────────────────────────────────────────────────────────┘
```

- **Action bar**: no drop-downs, no second level — every feature is one button, in the order Add server → Downloads → Startup script → Bot → Help → About → Quit. The bot button sits right after the startup script because its connection state is something you check often; global settings (theme, language, remote API, bot parameters) live inside the "About" dialog, and "About → Settings" is always one click away. Shortcuts: `Ctrl+N` add server, `Ctrl+,` about and settings, `F1` help.
- **Instance list**: grouped as running / error / stopped, with the online player count while running. Left click switches instance; right click opens a menu (start / stop / restart / open folder / remove). Multi-select is deliberately not supported — one instance at a time avoids accidental actions.
- **Tabs on the right**: Overview (status cards + quick actions + recent log), Console (full log + command input), Plugins (scan results and web panels), Settings (path, script, memory, RCON for that instance).
- **Status bar**: control API state and port, current theme, version.

Interface transitions are animated: switching instances cross-fades the whole page in 180 ms, switching tabs takes 160 ms, changing theme softens the window over 200 ms. To turn animation off, set `MCSD_ANIM_SCALE=0` before launching.

---

## 5. Managing server instances

| Action | How | Notes |
| --- | --- | --- |
| Create | "Add server" / `Ctrl+N` / drag a folder | an empty name is filled from the directory name |
| Switch | click it in the list | the first switch loads the plugin list and log history |
| Start | "Start" in the top right | the EULA dialog appears first when there is no `eula.txt` |
| Stop | "Stop" in the top right | sends `stop` so the server saves, then force-kills after the timeout |
| Restart | "Restart" in the top right | stop then start with the same configuration |
| Open folder | "Open folder" in the top right | opens your file manager |
| Remove | right click → "Remove" | **deletes the config entry only, never the server files** |

The instance settings page keeps only what is needed:

- **Server directory**: changing it re-points the instance;
- **Startup script**: leave empty to use `java -jar`;
- **Java path**: keep `java` to use `PATH`, or give an absolute path;
- **Memory limit**: only used in `java -jar` mode; with a script, `-Xmx` inside the script decides;
- **RCON port / password**: needed for "Broadcast", "Player list" and "Reload data"; if `server.properties` does not have `enable-rcon=true`, those buttons report that they cannot connect.

---

## 6. Download center

"Download center" in the action bar has two pages: **Servers** and **Plugins**.

### Servers page

- 14 cores as chips: Vanilla, Paper, Folia, Purpur, Leaves, Fabric, Mohist, Youer, Silkard, Leaf, Mili, Lophine, Lecithin, Spigot (mirror).
- **Lophine / Lecithin** are two branches of the same upstream: Lophine is the technical-play mainline (MorninggloryClip launcher), Lecithin is derived from it and adds Bukkit / Paper / Spigot plugin API compatibility (Paperclip launcher). Pick Lophine for technical servers, Lecithin when older plugins refuse to load.
- Clicking a core chip loads its version list, newest first; Paper and Folia already filter out `-rc` / `-pre` previews.
- "Latest" jumps back to the first entry, "Refresh" fetches again.
- Version lists come from the official upstream endpoints: the Mojang manifest, PaperMC fill v3, PurpurMC, LeavesMC, Fabric meta, MohistMC and GitHub Releases.
- **GitHub rate-limit fallback**: Leaf / Mili / Lophine / Lecithin live on GitHub, where anonymous requests are limited to 60 per hour and then answer 403. The app then reads `releases.atom` and parses the release page instead, so versions and direct links still work.

### Plugins page

- Source: Modrinth / Hangar (PaperMC) / SpigotMC; keyword search with an optional MC version filter.
- **Double-click a result to download**; SpigotMC needs a login, so its resource page is opened instead.
- **Required dependencies**: with "Also download required dependencies" ticked (the default) the app reads Modrinth dependency declarations, installs only `required` ones (optional dependencies are left alone) and recurses two levels — ViaBackwards pulls ViaVersion, while EssentialsX has no dependency and installs alone.
- When a plugin is selected, a dependency card resolves first and states "X requires: Y, Z (downloaded together)".
- Four "common dependency" chips: PlaceholderAPI / Vault / ProtocolLib / LuckPerms — one click searches and downloads; no manual search needed.
- An empty plugin folder means the save directory above is used; pointing it at the target instance's `plugins\` is recommended.

### Result bar

Every download leaves a result at the bottom of the window:

- success: `✅ Download complete: <name> · <size>` with the full path, plus an "Add as server" button for server jars;
- with dependencies: `✅ Download complete: EssentialsX · 2.4 MB, also installed Vault, PlaceholderAPI`;
- failure: `⚠️ Download failed: <reason>` together with a message box.

The result bar does not disappear when closed; while a download is running the window refuses to close and tells you to wait for the progress bar.

---

## 7. EULA: why the first start is blocked

A Minecraft server (official, and derivatives such as Paper / Purpur) must accept Mojang's end-user licence agreement before it will run; without `eula.txt` it exits immediately.

What the app does:

1. Before starting it checks the instance directory for `eula.txt` containing `eula=true`;
2. If there is none it shows a dialog: the title says this server has not accepted the Minecraft EULA, the body names the file that will be written, and the link goes to the full EULA text;
3. "Agree and start" writes `eula.txt` (a single line `eula=true`) and continues starting;
4. "Cancel" starts nothing and **adds no file to the directory**;
5. On automatic startup, instances without an accepted EULA are skipped silently.

You can also do it by hand: create `eula.txt` in the instance directory with `eula=true` and save.

---

## 8. Startup script generator

"Startup script" in the action bar. Parameters on the left, the generated script on the right — copy it, save it as a file, or write it straight into the current instance directory.

| Parameter | Meaning |
| --- | --- |
| Memory | slider 1–32 GB plus 4 / 8 / 12 / 16 / 24 / 32 GB shortcuts |
| Server name | used in comments and the suggested file name only |
| Core file name | for example `server.jar`, `paper-26.4.jar` |
| Java path | `java` or an absolute path |
| Output format | `start.sh` (Linux / macOS), `start.bat` (Windows), single-line command |
| Garbage collector | Aikar's G1GC (clear win above 4 GB), ZGC (large heaps / low pause), basic flags |
| Game version | 1.20.5+ / 1.18–1.20.4 / 1.17 / 1.16.5 and older (selects default JVM flags) |
| Initial memory equals max | writes `-Xms` = `-Xmx`, reducing heap-growth jitter |
| UTF-8 encoding | adds `-Dfile.encoding=UTF-8` to avoid mojibake |
| No GUI | adds `--nogui` |
| Auto restart on crash | wraps the command in a `while` / `:loop` |
| MorninggloryClip · fetch core from Mojang | when the jar is missing, downloads it for the chosen version from the official Mojang manifest (`piston-meta`); all three failure modes report clearly |
| MorninggloryClip · Mixin injection | injects `mcg-mixin-agent.jar` with `-javaagent` when present, otherwise falls back to `-Dmixin.env.disableRefMap=true` without blocking startup |

Generated output (identical to the built-in template):

```bash
#!/usr/bin/env bash
set -u
cd "$(dirname "$0")"
MIN_RAM=8G
MAX_RAM=8G

java -Xms$MIN_RAM -Xmx$MAX_RAM -Dfile.encoding=UTF-8 -XX:+UseG1GC ... -jar server.jar --nogui

echo "Server stopped. Press Enter to close."
read -r
```

The Windows variant replaces the variables with `%MIN_RAM%` / `%MAX_RAM%`; the rest is the same. If the downloaded `start.sh` is not executable, run `chmod +x start.sh` first.

---

## 9. Instance page: overview / console / plugins / settings

### Overview

Four cards: run state, online players, memory usage, service port (including the RCON port). Below them are quick actions (save world / broadcast / player list / reload data) and a recent-log summary. Ports and passwords are changed in `server.properties`; the app only reads them.

### Console

- Live output, decoded line by line as UTF-8 or GB18030, so GBK output on Windows is no longer mojibake;
- type a command and press Enter — **no leading `/`** (one is stripped if you add it);
- "Open full console" expands the complete log, searchable and copyable;
- on a crash the reason is appended to the log (out of memory, Java too old, port already in use, …).

### Plugins

- Recursively scans `plugins\*.jar`, reads `plugin.yml` / `paper-plugin.yml` and recognises eight common web panels (BlueMap, Dynmap, Plan, CMI, LuckPerms and others), reading their real ports;
- for plugins it cannot identify, right click → "Set port manually";
- the status column shows whether the panel is up (online / no response / external site / —).

### Settings

See the notes under the table in Chapter 5. The page keeps only path, script, Java, memory and RCON; changes apply immediately and the next start uses them.

---

## 10. Plugin web panels

Right-click a plugin that ships a web interface:

- **Show inside the app**: opens an embedded tab in the plugins page, with the plugin name in the top left and a red "Close view" in the top right;
- **Show in browser**: hands the URL to the system default browser;
- **Copy address**, **Set port manually** and **Plugin homepage** are in the same menu.

The Lite build has no bundled Chromium, so "Show inside the app" displays an explanatory page with an "Open in browser" button. Use the Full build if you want the embedded view.

While a panel is displayed the status column shows "◎ shown in app" and the first menu entry becomes "Close view".

---

## 11. Bot and phone remote control

"Bot" offers two channels with the same commands:

| Command | Effect |
| --- | --- |
| `status` | lists every instance with run state and player count |
| `start` / `stop` / `restart` | acts on an instance; `start #2` targets the second one |
| `cmd <text>` | sends a command to the server console |
| `log` | returns the recent log |
| `plugins` | returns the plugin list with panel addresses |
| `version` | returns the app version |

- **QQ official bot**: fill in AppID / AppSecret, connects over WebSocket and needs no public IP;
- **OneBot v11**: fill in the HTTP API address and token (for example the `ws://127.0.0.1:3001` that NapCat / Lagrange expose) and use "Test connection";
- **Permissions**: all members / group admins only / group owner only, shared by both channels. Direct messages have no group identity, so under stricter levels only the whitelist gets through.

### Phone web panel

The control API listens on `8720` by default; on the same Wi-Fi open `http://<computer-ip>:8720/m` in a phone browser to see status and send commands. The phone panel is off by default and has to be enabled under "Settings → Remote"; requests must carry `X-Token`, and the token can be viewed or reset in settings.

> Security note: the control API has no HTTPS and is meant for a home or intranet. For public use put it behind a reverse proxy with TLS and change the default port.

---

## 12. Themes, language and the liquid background

- **Four themes**: Deep Space Purple (brand), Night Emerald, Morning Mist (light, for daytime / projectors), Dusk Teal. One click applies it and the choice is remembered.
- **Liquid background**: the "liquid" switch on the right of the action bar. When on, soft colour blobs drift slowly behind the UI and use a little CPU; turn it off on low-end machines.
- **中 / EN**: the rightmost button in the action bar switches the whole interface — dialogs, toasts and error messages included — through one shared string table, with no leftover text in the other language.

---

## 13. Update notifications

About two seconds after launch the app quietly asks GitHub whether `mcxingxuan/DS-ServerDeck` has a release newer than yours. It **compares version numbers only**: nothing is downloaded, nothing is replaced, no file on your machine is touched, and if the network is down nothing changes on screen.

**When a new version exists**, an action-bar button appears ("New version vX.Y") and the status bar mentions it. Clicking it opens the release notes:

- the top two lines show your version, the newest version and its release date;
- the middle shows the release notes from the GitHub release page (lists and bold supported);
- below that, the asset file names of that release, so you can find them on the download page;
- three buttons at the bottom: "Open download page" (GitHub), "Later" (closes this dialog only), "Skip this version" (remembers that version and stops asking about it, while newer ones still notify).

The "Check for updates at startup" checkbox decides whether the next launch checks automatically; it can be changed in the update dialog at any time and is written to `Data/settings.json` immediately.

**To check right now**: "About" → "Check for updates" in the lower left. If you are current it simply says "You are up to date (v1.1.0)" instead of opening an empty window.

**If the GitHub API is rate-limited**: the public API limits by IP, and several machines on one network hit that easily. On 403 / 429 the app switches to the release Atom feed (`releases.atom`) to read the newest tag; only the release notes body is missing in that case — the buttons still work.

---

## 14. Running on Linux

**Run the packaged single file**:

```bash
chmod +x DazzlingShadow-ServerDeck-1.1.0-linux-x86_64
./DazzlingShadow-ServerDeck-1.1.0-linux-x86_64
```

**From source**: `./run.sh` (needs Python 3.10+ and `pip install -r requirements.txt`).

**Build it yourself**: `pip install pyinstaller && bash tools/build_linux.sh`; the artifact lands in `dist-linux/DazzlingShadow-ServerDeck`.

Linux specifics:

- **Process groups**: servers start in their own process group, so "Stop" sends `SIGTERM` to the whole group and `SIGKILL` if it is still there 1.5 s later. A java process forked by `start.sh` therefore never survives as an orphan holding memory and the port.
- **Java detection**: besides `PATH` the app looks at `JAVA_HOME` and the usual distribution locations `/usr/lib/jvm/*/bin/java`, `/usr/java/*`, `/opt/java/*` and Homebrew's `openjdk*`. After `apt install openjdk-21-jre-headless` on Ubuntu you normally do not have to fill in a path.
- **Opening folders**: on machines without a desktop portal (bare window managers, SSH with X11 forwarding) it falls back to `xdg-open` / `gio open`, and only when both are missing does it write one line to the log.
- **Running as root**: bundled Chromium must drop its sandbox as root, so the app sets `QTWEBENGINE_DISABLE_SANDBOX=1` when UID 0 is detected; normal users are unaffected. The Linux build ships without Chromium anyway and hands plugin panels to the system browser, like Windows Lite.
- **Data directory**: same as Windows — `Data/` next to the program, falling back to `~/.dazzling-shadow-serverdeck` when that is not writable; `DSSD_HOME` overrides both.

---

## 15. Data directory, backup and migration

- Instance list: `Data\instances.json`
- Global settings: `Data\settings.json` (API port, token, bot secrets — **do not share it**)
- Server data: `Data\servers\<instance name>\`

**Backup**: copy the whole `Data\servers\<instance name>\` directory (stop the server first so it saves). For the app configuration only `instances.json` and `settings.json` are needed.

**Move to another computer**: copy the executable plus the whole `Data\` directory. The Java path may differ on the new machine — adjust it in the instance settings.

---

## 16. Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| The EULA dialog appears on start | no `eula.txt` in the directory | click "Agree and start", or create `eula.txt` with `eula=true` |
| Download finished but the file is missing | the result bar was ignored, or it went elsewhere | read the path in the result bar at the bottom of the download center and click "Open folder"; "Add as server" also works there |
| The server exits instantly with one log line | wrong Java version | 1.20.5+ needs Java 21; point the Java path in instance settings at the 21 `javaw.exe` / `java` |
| Mojibake in the log | the server prints GBK | the app already adapts; if it persists add `-Dfile.encoding=UTF-8` to the startup script |
| Status stays on "no response" | the server is generating a world / loading chunks | wait 30 s; if it keeps going, read the last console lines |
| Every RCON button fails | RCON is off in `server.properties` | set `enable-rcon=true`, `rcon.port`, `rcon.password` and restart the server |
| A plugin panel will not open (Lite) | no bundled Chromium | right click → "Show in browser", or use the Full build |
| The plugin list is empty | the instance has no `plugins\` directory yet | install a plugin, then click "Rescan" |
| The phone cannot open `/m` | the phone panel is off, or you are on another network | enable it in settings; check the same Wi-Fi and that the firewall allows 8720 |
| All instances vanished on a new computer | `Data\` was not copied | copy the whole `Data\` directory, not just the executable |
| Files gone after removing an instance? | they were not deleted | "Remove" only drops the config; the files are still in `Data\servers\` — add the folder again |
| The interface stutters | liquid background plus a large window | turn "liquid" off, or set `MCSD_ANIM_SCALE=0` to disable transitions |

### The app's own logs

Check `Data\logs\` first — the original error text is in there. When reporting a problem, include a log excerpt and the version number (bottom right of the status bar); it saves a lot of back and forth.

---

## 17. Control API cheat sheet

Default base `http://127.0.0.1:8720`. Everything except `/api/ping` needs `X-Token: <token>`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/ping` | liveness check, no auth |
| GET | `/api/snapshot` | state snapshot of all instances |
| GET | `/api/instances` | instance list |
| GET | `/api/instances/{id}` | one instance in detail |
| POST | `/api/instances/{id}/action` | `{"action": "start"/"stop"/"restart"}` |
| POST | `/api/instances/{id}/command` | `{"command": "list"}` |
| GET | `/api/instances/{id}/logs?offset=0&limit=200` | incremental log |
| GET | `/api/instances/{id}/plugins?force=1` | plugins with panel addresses |
| POST | `/api/instances/{id}/plugins/rescan` | rescan plugins |
| GET | `/m` | phone panel (must be enabled in settings) |
| POST | `/onebot/event` | OneBot v11 report endpoint |

---

## 18. Uninstall and feedback

- **Uninstall**: delete the executable and the `Data\` directory. No registry keys, no services, no background process left behind.
- **Feedback**: "About" in the action bar contains the feedback channel and the user agreement. Include the version number, an excerpt from `Data\logs\` and the steps to reproduce.

---

© Dazzling Shadow · Released under the MIT licence. Minecraft is a trademark of Mojang Studios; this project is not affiliated with it.