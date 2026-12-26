# Manual: Android, Touch and Pen

Using FormRef with a finger or a pen, and the Android app. Back to [[User-Manual]].

The Android app is **in testing**: it is built from the same code as the desktop app, and a v0.49.0 APK is in the formai.tools download index, but it has not yet been checked on a physical Android device. Expect rough edges.

## Touch

- Tap to select, drag to move, and drag a handle to resize, as with a mouse.
- A finger takes the nearest handle, so you need not hit it exactly, and a tap that wobbles a little moves nothing. A mouse works as before.
- Two fingers move and zoom the board. What the first finger had begun is dropped without a change to the board. The Pan Tool (H, or Edit > Tools > Pan Tool), View > Zoom In and Zoom Out, Fit View (F), Reset Zoom and the navigator (View > Toggle Navigator) work too.
- Draw Mode follows a finger or a pen.

## The Android app

**Requirements:** Android 14 or later, 64-bit Arm (`arm64-v8a`), and an up-to-date Android System WebView.

**Install:** download `formref-<version>-android-arm64.apk` from formai.tools or the formcompiler release, open it on the device, and allow installs from that source.

**Layouts:** a wide window with a mouse or touchpad (DeX, Chromebooks, large Android screens) gets the desktop layout, a tablet the same layout with larger controls, and a phone one column with the side panels closed. On a narrow screen the side panels open over the board. Every menu stays in its row, which scrolls sideways when narrow. When the on-screen keyboard opens, menus and dialogs stay open and the field you type in stays in view.

**Between starts:** the theme, the language, panel sizes and the last open board come back. When you return to the app after a while, the board catches up with what changed.

**If it does not start:** the screen says why and has a Try again button.

### Opening pictures and boards

- Share pictures or a board file to FormRef from any app, or open them from Files; several at once work too. Each file can be up to 256 MiB.
- File > Open Board File... and Insert > Add Images use Android's file picker.

### Saving and exporting

Every save and export on Android goes through Android's create-document sheet (ACTION_CREATE_DOCUMENT):
1. Choose File > Save Board (.formref), an Export choice, or Images > Save Image As....
2. Android's sheet opens with the file's name filled in.
3. Pick the place: the device, an SD card, or a cloud provider on the device.
4. Tap Save. FormRef then says "Saved" with the name the file got. If you close the sheet, nothing is saved and nothing is said.

Export All Images, and Save Image As... or Export Selected with several pictures, ask for a folder once and put all the pictures in one new folder there.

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
