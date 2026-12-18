# Manual: the Browser Clipper and Cloud Storage

Saving from web pages straight to a board, and keeping boards in Google Drive or Dropbox. Back to [[User-Manual]].

## The browser clipper

The clipper is a browser extension that saves what you right-click on a web page to the FormRef running on your computer: an image, selected text (as a note with the page address), a link, or the whole page. Its toolbar button saves the page.

**Install it**
1. Start FormRef.
2. Chrome, Edge, Brave or Arc: open the extensions page, turn on Developer mode, choose Load unpacked and pick the clipper folder from FormRef's repository. Firefox 128 or later: open about:debugging, This Firefox, Load Temporary Add-on, and pick the clipper's manifest file (it lasts until Firefox closes).
3. In FormRef, open **Preferences > Browser clipper** and press **Copy** (or File > Copy Browser Clipper Token).
4. In the clipper's options, paste the token and press Save and connect. It lists your boards when pairing works.

Clips land on the board open in FormRef, in a free spot near the middle of your last view, unless the options send them to a chosen board. **New token** in Preferences unpairs the clipper at once. If a site needs you to be signed in, the clipper downloads the image in your browser and sends it; for images from other sites, tick "Download images in the browser" in its options.

The clipper loads unpacked only: there is no signed or store build, and no Safari build.

## Cloud storage

Google Drive and Dropbox are off until you connect them, and they use your own app credentials: there is no FormRef account or server in between. Agents cannot move files to or from the cloud.

**Connect Google Drive**
1. In your Google Cloud project, create an OAuth client of type Desktop app and enable the Google Drive API.
2. Open **Preferences > Cloud storage**, paste the client ID and secret, press **Save**, then **Connect**. Sign in in the tab that opens; FormRef shows Connected.
3. By default FormRef sees only the files it created. Tick **Browse all of Drive** to also read the rest (read-only).

**Connect Dropbox**
1. In the Dropbox App Console, create an app with scoped access (write and read file contents, read metadata).
2. Paste its app key in Preferences > Cloud storage, press **Save**, then **Connect**, paste the code Dropbox shows, and press **Finish**.

**Use it**
- **File > Save Board to Cloud…** saves the board as a `.formref` board, a PNG picture or Markdown, into a formref folder in your Drive or Dropbox.
- **File > Open from Cloud…** browses your folders: a .formref, .istack or .json file opens as a new board, anything else is added to the open board.
- **Disconnect** forgets the sign-in. Files from the cloud are limited to 64 MiB.

## Related

[[Clipper]] · [[Cloud]] · [[Manual-Boards-and-Files]]
