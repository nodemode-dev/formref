# Manual: Boards, Files and Export

Home, boards and tabs, saving, opening, exporting, templates and Trash. Back to [[User-Manual]].

## Home

With no board open, FormRef shows Home: **Start** (recent boards, the demo boards, templates), **Your boards** and **Templates**, with **New board**, **Open board file** and **Add references**. File > Home (Ctrl+Alt+H) or the mark in the top bar brings Home back; Escape or Back to Board returns to the open board. A demo board or the starter board opens as a new board of your own. FormRef never creates a board by itself, and closing the last tab shows Home.

## Boards and tabs

- **File > New** (Ctrl+N) opens a new board in a new tab; **New Tab** opens an empty tab; **New from Template** starts from a starter (moodboard, character sheet, storyboard, project plan) or one of your own templates.
- Several boards stay open as tabs. **Close Tab** is Alt+W (browsers keep Ctrl+W). The open tabs come back at the next start.
- **Rename Board**, **Duplicate Board** and **Delete Board** are in the File menu (also Preferences > Board).
- Boards save themselves as you work; every change goes through the board engine and is kept at once.

## Saving and opening board files

- **File > Save Board (.formref)** (Ctrl+S) writes a portable `.formref` file with the board and its original pictures, to move it to another computer or keep a copy.
- **File > Open Board File** (Ctrl+O) opens a `.formref` file as a board; **Open in New Tab** opens it beside the current one. FormRef also opens BeeRef `.bee` boards and iStack JSON boards.
- **Open from Cloud…** and **Save Board to Cloud…** use Google Drive or Dropbox once connected ([[Manual-Clipper-and-Cloud]]).
- **Save as Template** keeps the current board's items, links and canvas settings (without comments) as a template of your own.
- In the desktop app on a Mac, exports and saved boards arrive in the Downloads folder. On Android every save goes through Android's save sheet ([[Manual-Android-and-Touch]]).

## Export

**File > Export > Export…** (Ctrl+E) opens the Export board dialog:

| Choice | What you get |
| --- | --- |
| FormRef project | A portable `.formref` archive with the pictures |
| PNG image | The canvas as a picture |
| SVG canvas | A vector layout with the pictures embedded |
| PDF, whole board | The board on one page at full resolution |
| PDF, one page per item | Each reference fitted to a page, in reading order |
| PDF, print at 100% | The board tiled across pages; PDF paper is A4, Letter, A3 or Tabloid |
| All pictures | A ZIP of every picture's original file, numbered in reading order; tagged pictures carry their tags for Lightroom, Bridge and Windows |
| Phone viewer | One HTML page to open on a phone or tablet: read-only, pinch to zoom, works offline |
| BeeRef board | A `.bee` file that opens in BeeRef, with the original pictures |
| Markdown | Notes, links and tasks |
| Board JSON | The board's structured data; pictures stay outside |

Collapsed groups as stacks keeps collapsed groups as stacks in the export. The Export submenu also has **Export Canvas as PNG**, **Export All Images** and **Export Selected**. Images > **Save Image As...** saves one picture. A note or document can export itself as PDF, Word (.docx), Markdown or plain text from its editor.

PDF export is not available on Android.

## Trash

Deleted boards and anything removed from a board go to the Trash (File > Open Trash, or the left panel). **Restore** puts removed items back where they were, as one undo step, or brings a deleted board back. **Delete** removes one entry for good; **Empty Trash** (click twice) removes everything. Each board keeps its last 100 removals.

## Where files live

Boards and their pictures live in FormRef's data folder (`~/.formref/data` by default; `FORMREF_DATA_DIR` moves it).

## Related

[[Files]] · [[Manual-Canvas-and-Cards]]
