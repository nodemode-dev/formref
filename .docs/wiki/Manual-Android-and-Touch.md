# Manual: Android, Touch and Pen

Using FormRef with a finger or a pen, and the Android app. Back to [[User-Manual]].

The Android app is **in testing**: it is built from the same code as the desktop app, and a v0.49.0 APK is in the formai.tools download index, but it has not yet been checked on a physical Android device. Expect rough edges.

## Touch

- Tap to select, drag to move, and drag a handle to resize, as with a mouse.
- **There is no pinch zoom or two-finger pan on the board in this version.** Pan with the Pan Tool (H, or Edit > Tools > Pan Tool) and one finger; zoom with View > Zoom In and Zoom Out, Fit View (F) and Reset Zoom. The navigator (View > Toggle Navigator) shows where you are. A mouse or trackpad (wheel zoom, Space-drag or middle-button pan) is easier.
- Draw Mode follows a finger or a pen.

## The Android app

**Requirements:** Android 14 or later, 64-bit Arm (`arm64-v8a`), and an up-to-date Android System WebView.

**Install:** download `formref-<version>-android-arm64.apk` from formai.tools or the formcompiler release, open it on the device, and allow installs from that source.

**Layouts:** a wide window with a mouse or touchpad (DeX, Chromebooks, large Android screens) gets the desktop layout, a tablet the same layout with larger controls, and a phone one column with the side panels folded to their rails. Every menu stays in its row, which scrolls sideways when narrow.

### Opening pictures and boards

- Share pictures or a board file to FormRef from any app, or open them from Files; several at once work too. Each file can be up to 256 MiB.
- File > Open Board File... and Insert > Add Images use Android's file picker.

### Saving and exporting

Every save and export on Android goes through Android's create-document sheet (ACTION_CREATE_DOCUMENT):
1. Choose File > Save Board (.formref), an Export choice, or Images > Save Image As....
2. Android's sheet opens with the file's name filled in.
3. Pick the place: the device, an SD card, or a cloud provider on the device.
4. Tap Save.

Your boards themselves stay in the app and come back when you open it.

### What works and what does not

| Works on Android | Not on Android |
| --- | --- |
| Boards, pictures, notes, documents, tasks, tables, drawing and the vector tools | PDF export (it says "Not available on Android") |
| PNG export, `.formref` saving and reopening, palettes, Find Similar | Click to select in Remove Background |
| Remove Background with Subject (Auto), Object, Person and Sharp edges (loaded the first time you use it) | The terminal, Chat, and Claude Code, Codex and Cursor as Agent panel runners |
| PDF Pages to Images and searching PDF text | Install commands for agent programs |
| The Agent panel with a model provider; Google Drive and Dropbox | |

### Agents on Android

- The Agent panel's **Model provider** runner works with any provider set in the panel.
- With **Termux** installed, the dock's Termux tab lists Claude Code, Codex, OpenCode and Grok Build where Termux has them, each with a Start button, or shows the two steps that let FormRef use Termux: the Run commands permission, and `allow-external-apps=true` in `~/.termux/termux.properties`.
- Ollama is reached by its address, on another computer or in Termux.

## Related

[[Android]] · [[Manual-Agent-and-Terminal]] · [[Manual-Boards-and-Files]]
