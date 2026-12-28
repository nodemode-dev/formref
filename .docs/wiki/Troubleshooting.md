# Troubleshooting

Real failure modes, taken from `CHANGELOG.md`, the HASHOUT logs, the [[MCP]] and [[Agent]] pages and the Android notes, each with its fix.

## Running from source

| Symptom | Cause | Fix |
| --- | --- | --- |
| The window cannot reach the service | The service on 127.0.0.1:8320 is not running | `./formref dev` starts both; `./formref doctor` lists the tools, whether the Python environment and the Rust core exist, and asks `/api/health` |
| `./formref doctor` says "Rust core: missing" | The board engine is not built | `./formref core` |
| `./formref doctor` says "Python environment: missing" | Install has not run | `./formref install` |
| `./formref import` or `./formref open` stops with `outside_agents_off` | The command line counts as an outside agent, and outside agents start off | Allow outside agents in the FormRef window (the prompt it shows, or the box in the Agent panel), then run the command again |
| Every MCP change is refused with 403 `outside_agents_off` | The same choice | Ask the person to allow outside agents in the window; an agent cannot change it, and should not retry in a loop |
| An MCP call times out | The change may have completed | Read the board back before retrying, and keep returned asset and item IDs to avoid duplicate imports |
| An import by path is refused | Files given by path must be under `FORMREF_MCP_IMPORT_DIR` (default `~/.formref/imports`) | Move the file there, or send base64 |
| A picture shows as missing media | Its original file is not registered (for example an iStack board from NodeMode that held only source paths) | Select it and use Images > Replace or Relink Image |
| Codex does not run from the Agent panel | This folder is not trusted in Codex, or Codex is not signed in | Trust the folder in Codex and sign in once in a terminal |

## Desktop app

| Symptom | Cause | Fix |
| --- | --- | --- |
| The Linux AppImage crashed at start on Wayland | It loaded its own bundled Wayland libraries | Fixed in v0.48.0: it uses the system's; `FORMREF_BUNDLED_WAYLAND=1` keeps the bundled copies |
| Windows: blank console windows opened while working on a board, and came back after being closed | The packaged engine has no console, so Windows opened one for each program it started, the board engine first | Fixed in v0.50.1: nothing FormRef starts in the background opens a window |
| Windows: agent programs and Chat failed with spaces in a path or quotes, line breaks, & or % in a message | The command interpreter changed the words | Fixed in v0.48.0 |
| Windows: the Terminal tab did not open a shell | COMSPEC was quoted or named a missing file | Fixed in v0.48.0 |
| Windows: installing over a running FormRef stopped with an error | The engine held its files | Fixed in v0.48.0: the installer closes the engine first |
| Windows: the build stopped with "unrecognized arguments" | The notices file and the next option ran together | Fixed in v0.47.1 |
| Windows: Codex and Cursor installed with npm did not start from the Agent panel | The npm launcher wrapped them | Fixed in v0.46.2: FormRef starts the wrapped program directly |
| The engine could not start, with no reason given | Nothing reported it | Since v0.44.0 the app shows one sentence, the engine's last lines, its exit code and where its log is |
| The Windows app opened to a blank window | An installer set the .js file type to text/plain in the registry | Fixed in v0.38.1: the engine serves scripts with their real types |
| The Windows app did not start without the Visual C++ Redistributable | formref-core linked the C runtime dynamically | Fixed in v0.38.1: it links statically |
| Ports collided with another Form app | Shared defaults | Since v0.37.5 FormRef uses 5320, 5321 and 8320 |

## Android

| Symptom | Cause | Fix |
| --- | --- | --- |
| PDF export says "Not available on Android" | No in-window PDF writer matches the engine's export | Export PNG, or export the PDF on a computer |
| Click to select is not offered | SAM 2.1 has no window-side runner on Android | Use Remove Background's other models |
| Agent programs say they are not available | The terminal and the agent programs run on a computer | Start them in Termux from the dock's Termux tab, or use a model provider in the Agent panel |
| The app shows only `{"detail": "Frontend is not built..."}` | The window's files were in the APK but never unpacked | Fixed in v0.51.0 (issue #29) |
| "FormRef could not start its engine" | The sentence after it is the engine's own reason | Try again on the same screen; if it stays, send that sentence with a report |
| An export says nothing | Android's sheet was closed without choosing a place, so nothing was saved | Export again and tap Save; since v0.51.0 the notice names the file once it is saved |
| The view cannot be pinched or panned with two fingers | Versions before v0.51.0 had no touch gestures on the board | Update, or use the Hand tool (H) to pan and View > Zoom In and Zoom Out |

The Android app has not been checked on a physical device.

## Related

[[Getting-Started]] · [[Development-Workflow]] · [[Android]]
