# User Manual

This is the FormRef user manual: how to collect, arrange and study references, written for the person using the app rather than for a developer. FormRef is a reference board: pictures, notes, documents, tasks, tables, links, maps, swatches and nested boards sit anywhere on an endless canvas, with study aids for drawing from reference and an agent that can arrange the board for you. It runs as a desktop app on macOS, Windows and Linux, in a browser, and (in testing) on Android. Boards and their original files stay on your computer; no account is needed.

The developer pages [[Shell]], [[Canvas]], [[Files]], [[Agent]], [[Clipper]] and [[Cloud]] go deeper on each area.

## The window

| Part | What it is |
| --- | --- |
| Title bar | The menus (on a Mac, in the menu bar at the top of the screen), the board tabs, and on Windows and Linux the window buttons |
| Left panel | Boards, layers and the tools; Ctrl+[ folds it to a rail |
| Canvas | The board. Drag on empty space to select; Space-drag or the middle button pans; the wheel zooms |
| Right panel | The inspector for what is selected, and the Agent panel; Ctrl+] folds it |
| Terminal dock | Shells, agent programs and Chat (Ctrl+J), at the bottom or on the right |

**Commands** (Ctrl+K) finds any command by name. **?** shows the keyboard shortcut sheet. Right-click the canvas or a selection for a menu of what applies there. On a Mac read Cmd for Ctrl and Option for Alt.

## The menus

| Menu | What is in it | Page |
| --- | --- | --- |
| File | Home, New, New Tab, New from Template, Open Board File, Open in New Tab, Open from Cloud…, Close Tab, Save Board (.formref), Save Board to Cloud…, Save as Template, Export, Rename, Duplicate and Delete Board, Open Trash, Copy Browser Clipper Token | [[Manual-Boards-and-Files]] |
| Edit | Undo, Redo, Paste, Duplicate, Synced Copy, Stop Syncing, Delete Selected, Select All, Deselect All, Select Duplicate Images, Find references, Saved Searches, Edit Board Labels, Open Note Editor, Format Note as Markdown, Fit Card to Text, Tools, Preferences | [[Manual-Canvas-and-Cards]], [[Manual-Organize-and-Find]] |
| View | Zoom, Fit View, Interface Size, Toggle Grid, Smart Guides, Toggle Navigator, Focus Mode, Grayscale Canvas, Flip View, Background Color, Present, Slideshow, Focus Image Reference, Compare Pictures, Timed Practice…, Practice Log… | [[Manual-Images-and-Study]] |
| Insert | Add Note, Document, Link, Task, Table, Column, Nested Board, Color Swatch, Images, Images from the Web…, Attach File, Shapes | [[Manual-Canvas-and-Cards]] |
| Images | Flip, Rotate, Crop, Lasso Crop, Grayscale, Pixel Art, Opacity, Value Study, Drawing Grid, Extract Palette, Picture Info…, Remove Background, Rating, Video, PDF Pages to Images..., Save Image As..., Replace or Relink Image | [[Manual-Images-and-Study]] |
| Organize | Pack, Sort, Group, Align, Space, Normalize Sizes, Snap, Layer, Lock, Hide, Connect, Connection Style, Copy or Move Selection to New Board, Path, Pathfinder | [[Manual-Organize-and-Find]], [[Manual-Drawing-and-Vector]] |
| Window | Toggle Left Panel, Toggle Right Panel, Open Agent, Show Terminal, New Terminal, Claude Code, Chat with Claude, Save Window Layout with Board, Forget Board Window Layout | [[Manual-Agent-and-Terminal]] |
| Help | Keyboard Shortcuts, Commands, Create Sample Board | [[Manual-Settings-and-Shortcuts]] |

## Pages of this manual

- [[Manual-Boards-and-Files]]: Home, boards and tabs, saving, opening, exporting, templates, Trash
- [[Manual-Canvas-and-Cards]]: moving around, adding pictures and cards, notes and documents, tables, comments
- [[Manual-Images-and-Study]]: crop and adjust, Remove Background, Value Study, palettes, comparing, timed practice, presenting
- [[Manual-Organize-and-Find]]: pack, sort, group, align, lock, connect, labels, tags, ratings, search
- [[Manual-Drawing-and-Vector]]: Draw Mode, and the optional vector tools
- [[Manual-Agent-and-Terminal]]: the Agent panel, the terminal dock, outside agents
- [[Manual-Clipper-and-Cloud]]: the browser clipper, Google Drive and Dropbox
- [[Manual-Settings-and-Shortcuts]]: Preferences, themes, languages, every shortcut
- [[Manual-Android-and-Touch]]: the Android app, touch and pen

## Common tasks

**Make a moodboard from a folder**
1. File > New (Ctrl+N).
2. Insert > Add Images (Ctrl+I), or drop the pictures on the canvas.
3. Organize > Pack (Ctrl+P) lays them out without gaps.
4. File > Save Board (.formref) (Ctrl+S) to keep a copy you can move to another computer.

**Study a reference for drawing**
1. Select a picture.
2. Images > Value Study to see it in 2 to 8 grey values, or Images > Drawing Grid.
3. View > Timed Practice… (Alt+T) to draw from a set of pictures one at a time.

**Connect two ideas**
1. Select two items.
2. Organize > Connect Selected (Ctrl+Shift+L), then Organize > Connection Style for dashes, arrowheads and color.

**Export the board**
1. File > Export > Export… (Ctrl+E).
2. Choose FormRef project, PNG image, SVG canvas, one of the PDF layouts, All pictures, Phone viewer, BeeRef board, Markdown or Board JSON.

**Undo**
Ctrl+Z undoes, Ctrl+Y or Ctrl+Shift+Z redoes. Every board change is one undo step.

## Browser and desktop

| | Desktop app | Browser |
| --- | --- | --- |
| Close Tab | Alt+W | Alt+W (the browser keeps Ctrl+W) |
| Window controls | Preferences > Window: Always on top, Always on bottom, Fullscreen, Window decorations, Window opacity, Click-through | Not available |
| Bring to front | Ctrl+Alt+F (Cmd+Option+F) from any app, and the tray icon | Not available |
| Menus | macOS: the system menu bar. Windows and Linux: FormRef's own titlebar (Linux: View > Use the Desktop's Titlebar) | In the window |

## When something goes wrong

- The window says it cannot reach FormRef's service: restart the app; from source run `./formref dev`, or `./formref doctor` to check the installation.
- An outside agent or `./formref import` says `outside_agents_off`: allow outside agents in the prompt the window shows, or in the Agent panel.
- A picture shows as missing: Images > Replace or Relink Image.

More, for developers, on [[Troubleshooting]].
