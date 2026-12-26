# FormRef for Android

The Android app is the same window and the same engine as the desktop app. Chaquopy runs the engine's Python inside the app on 127.0.0.1, the Rust board engine (`formref-core`) runs as its own program from the app's native library folder (`lib/arm64-v8a/libformref_core.so`), and an Android WebView shows the window. It installs on Android 14 (API 34) and newer, `arm64-v8a`.

ONNX Runtime, PDFium (pypdfium2) and resvg have no Android build for Python 3.13: neither PyPI nor Chaquopy's package index publishes one. They are not in the APK. Their work is done in the window instead (`frontend/src/app/window-work.ts`), with libraries `setup/build_android` copies unmodified into `formref_res/frontend/dist/window/` and that load only on Android, the first time they are needed:

| Feature | In the window | Licence |
|---|---|---|
| PDF Pages to Images, PDF text for board search | pdf.js (`pdfjs-dist` 6.5.438, the legacy build with core-js 3.51.0 inside, so an older WebView can run it), its worker, CMaps, Foxit standard fonts and WebAssembly decoders (its GPL-licensed Liberation Sans is left out; the device's sans-serif stands in) | Apache-2.0 (fonts and decoders BSD-2-Clause, BSD-3-Clause, MIT) |
| Remove Background: Subject (Auto), Object cutout, Person cutout, Sharp edges | ONNX Runtime Web (`onnxruntime-web` 1.31.1), WebGPU when the device offers an adapter, WebAssembly otherwise, running the same ONNX files with FormCut's sizes, normalisation and shaping | MIT |
| SVG pictures in PNG exports, palettes and colour sampling | resvg (`@resvg/resvg-wasm` 2.6.2), unmodified | MPL-2.0 |

The window sends the results to the engine under `/api/android/` (`backend/app/routers/android_window.py`, 404 on a computer), which stores, lays out and records them exactly as its own: one undoable step per action, the cutout's original kept for Restore, the pages laid out beside the PDF. The engine serves the downloaded or bundled model files to the window from there; the U2NetP model ships in the APK as on the desktop. The page's security policy adds `'wasm-unsafe-eval'` on Android only. The desktop window bundle is unchanged apart from one small module that loads none of these.

Still not available on Android: PDF export (no permissive in-window PDF writer matches the engine's text-and-fonts export) answers "Not available on Android" in plain words, and Click to select (SAM 2.1) is not offered, since its encoder and point decoder have no window-side runner here. The board, pictures, notes, documents, drawing, the vector tools, PNG export, `.formref` saving and reopening, palettes, Find similar, the Agent panel with a model provider and Google Drive and Dropbox work. The canvas is HTML and SVG, so there is no WebGPU or WebGL path to port; the window records which of WebGPU, WebGL2 or neither the device offers.

## Build

From the repository root:

```bash
setup/build_android [VERSION]    # release-dist/formref-VERSION-android-arm64.apk
```

It needs Java 17, the Android SDK (`ANDROID_SDK_ROOT`), Node 22, Python 3.13 as `python3.13` and Rust with the `aarch64-linux-android` target (for formref-core, pydantic-core and rpds-py); the NDK 28.2.13676358 is installed unless `NDK_HOME` names one. Versions: AGP 8.13.2, Kotlin 2.2.21, Chaquopy 17.2.0, Gradle 8.14.3, Python 3.13 in the app. FormRef runs no formai-binaries program, so nothing is fetched from there.

The APK is signed with the family's release key when `FORMAI_ANDROID_KEYSTORE`, `FORMAI_ANDROID_KEYSTORE_PASSWORD`, `FORMAI_ANDROID_KEY_ALIAS` and `FORMAI_ANDROID_KEY_PASSWORD` are set (`FORMREF_ANDROID_*` and `FORMPDF_ANDROID_*` work as fallbacks), with Android's debug key otherwise.

Before the APK, `setup/android_start_check` starts the staged engine on the building computer with only the packages the APK carries (`FORMREF_ANDROID_CHECK_PYTHON` names a ready Python 3.13 for it). CI runs it too.

## What is here

| File | Role |
| --- | --- |
| `app/src/main/java/ai/nodemode/formref/MainActivity.kt` | the WebView, the window key and `window.__FORM_PLATFORM__` before the page's scripts, the kept settings script, files in and out, `form-resume` when the person comes back, the reason of a failed start with Try again, the Termux bridge for the page |
| `Engine.kt` | unwraps the secrets key, starts `formref_android.start` with the native library folder, keeps only a good start so Try again starts anew, publishes the engine to `EngineProvider`, clears it when the engine stops |
| `Files.kt` | `content:` files copied into the data folder's `Inbox` with a 256 MiB cap; files and folders in the data folder's `Outbox` copied to the place picked in Android's save or folder sheet |
| `Termux.kt`, `EngineProvider.kt`, `SecretKey.kt` | the family's shared files, unchanged except the package line |

The page calls `window.FormrefAndroid`; each answer comes back through `window.__formrefAndroidDone(token, text)`:

| Call | Answer |
| --- | --- |
| `save(token, path, name, mime)` | the name the file got, empty when it was not saved. `path` is in the `Outbox`; an `/api/` address and the older call without `mime` still work |
| `saveFolder(token, path)` | `{"files", "of", "name"}` as JSON, empty when the sheet was closed |
| `termuxProbe(token)`, `termuxAllow(token)`, `termuxStart(token, id)` | the state of Termux, the permission, the start |

## Form factors

The window reads `window.__FORM_PLATFORM__ = {os: "android", form}`: `desktop` on a window at least 1024 dp wide with a mouse or touchpad (DeX, Chromebook-class and large-screen Android), `tablet` at least 600 dp wide, `phone` otherwise. Desktop mode is the desktop layout; tablet is the same layout touch-sized; phone is one column, with the side panels closed until they are opened over the board. A touch or pen screen does not count as a mouse. The full menu row shows on every form factor and scrolls sideways when narrow.

## Not on Android

Besides the three packages above: the dock's terminal tabs, Claude Code, Codex and Cursor as Agent panel runners, Claude Code's Chat and the agent programs' Install commands each say so in the app. Claude Code, Codex, OpenCode and Grok Build run in Termux, started from the dock's Termux tab; Ollama is reached by its address, from the Agent panel's Model provider or the dock's Ollama tab.
