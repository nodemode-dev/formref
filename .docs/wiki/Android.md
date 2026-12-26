# Android

FormRef for Android is the same window and engine as the desktop app, in one APK for Android 14 or later on 64-bit Arm. Chaquopy runs the service's Python inside the app on 127.0.0.1, the Rust board engine (`formref-core`) runs as its own program from the app's native library folder (as `libformref_core.so`), and an Android WebView shows the window. The Android build is **in testing**: formcompiler's experimental Android job built a v0.49.0 APK, which is in the download index, but nobody has checked it on a physical device. `android/README.md` and `android/HASHOUT_LOG.md` are the shell's own notes.

## Layout

| Path | What lives there |
| --- | --- |
| `android/app/src/main/java/ai/nodemode/formref/MainActivity.kt` | The WebView, the window key and `window.__FORM_PLATFORM__` before the page's scripts, files in and out (VIEW, SEND and SEND_MULTIPLE in; ACTION_CREATE_DOCUMENT and ACTION_OPEN_DOCUMENT_TREE out), the kept settings script, `form-resume` on return, the reason of a failed start with Try again, the Termux bridge |
| `android/app/src/main/java/ai/nodemode/formref/Engine.kt` | Unwraps the secrets key, starts `formref_android.start` with the native library folder and keeps only a good start, publishes the engine to `EngineProvider` |
| `android/app/src/main/java/ai/nodemode/formref/Files.kt` | Copies `content:` files into the data folder's Inbox (256 MiB cap), and copies files and folders from the data folder's Outbox to the place the person picked |
| `android/app/src/main/java/ai/nodemode/formref/Termux.kt`, `EngineProvider.kt`, `SecretKey.kt` | The family's shared files, unchanged except the package line |
| `android/app/build.gradle.kts` | minSdk 34, `arm64-v8a`, version from `src-tauri/tauri.conf.json`, signing, Chaquopy |
| `backend/formref_android.py` | The service's Android entry |
| `backend/app/routers/android_window.py` | `/api/android/`: takes the results of work the window does on Android, and finished files for the Outbox (404 on a computer) |
| `backend/app/core/window_store.py` | The window's settings, kept in `window-store.json` in the data folder |
| `frontend/src/app/window-work.ts` | The window-side replacements for packages Android lacks (below) |
| `setup/build_android`, `setup/android_wheels.py` | The build, and the Android wheels |
| `setup/android_start_check` | Starts the engine as Android would, before every APK and in CI |

## How the APK is built

```sh
setup/build_android 0.51.0
```

It needs Java 17, the Android SDK (`ANDROID_SDK_ROOT`), Node 22, Python 3.13 as `python3.13` and Rust with the `aarch64-linux-android` target (for formref-core, pydantic-core and rpds-py). NDK 28.2.13676358 is installed unless `NDK_HOME` names one. The result is `release-dist/formref-<version>-android-arm64.apk`, signed with the release key when `FORMAI_ANDROID_KEYSTORE`, `FORMAI_ANDROID_KEYSTORE_PASSWORD`, `FORMAI_ANDROID_KEY_ALIAS` and `FORMAI_ANDROID_KEY_PASSWORD` are set (`FORMREF_ANDROID_*` and `FORMPDF_ANDROID_*` work as fallbacks), with Android's debug key otherwise. FormRef runs no formai-binaries program, so nothing is fetched from there.

Before the APK is made, `setup/android_start_check` starts the staged engine on the building computer with only the packages the APK carries. It imitates Chaquopy, which puts a top-level package on disk only once Python imports it: that is why the window's files were missing before v0.51.0 (issue #29). It opens the window and a board, reopens twice, then kills the engine and starts again over the lock it left. `FORMREF_ANDROID_CHECK_PYTHON` names a ready Python 3.13 for it.

In a release, formcompiler's experimental Android extra runs the same script with the release version ([[Releases]]).

## What works and what does not

ONNX Runtime, PDFium and resvg have no Android build for Python 3.13, so on Android the window does their work itself, loading the libraries the first time they are needed: pdf.js (its legacy build, which also runs in an older WebView) for PDF Pages to Images and PDF text in search, ONNX Runtime Web (WebGPU where the device offers it, WebAssembly otherwise) for Remove Background with Subject (Auto), Object cutout, Person cutout and Sharp edges, and resvg's WebAssembly build for SVG pictures in PNG exports, palettes and color sampling.

| In the Android app (as the code is written; untested on a device) | Not in the Android app |
| --- | --- |
| Boards, pictures, notes, documents, tasks, tables, drawing and the vector tools | PDF export (says "Not available on Android") |
| PNG export, `.formref` saving and reopening, palettes, Find Similar | Click to select (SAM 2.1) is not offered |
| Remove Background (the four models above), PDF pages, SVG pictures | The terminal tabs, Claude Code's Chat, and Claude Code, Codex and Cursor as Agent panel runners |
| The Agent panel with a model provider; Google Drive and Dropbox | The agent programs' Install commands |
| Claude Code, Codex, OpenCode and Grok Build in Termux; Ollama by address | Cursor and Antigravity |

## Saving through ACTION_CREATE_DOCUMENT

Every save and export on Android goes through ACTION_CREATE_DOCUMENT: the window puts the finished file in the data folder's Outbox (`POST /api/android/outbox`), and Android's create-document sheet opens with the file's name so the person picks the place (the device, an SD card or a cloud provider). Several pictures go as one folder through the folder sheet (ACTION_OPEN_DOCUMENT_TREE). The notice waits for the shell's answer and uses the name Android gave; a closed sheet says nothing. The Outbox is emptied at each start. The board itself is kept in the app's data folder like on a computer.

## Settings and the live link

A WebView keeps the window's settings by address, and the address has the port in it. The engine takes the port of the last start when it is free, and keeps a copy of the settings in `window-store.json`; `formref_android.window_script()` puts them back before the page's first script. Entries that hold a key are left out.

Android can leave a connection open but dead while the app is in the background. The window asks its event stream for an answer when it comes back and when it was quiet for 17 s, and replaces a stream that stays silent ([[Engine-Contract]]). An agent turn is read on from its last event.

## Touch

Two fingers move and zoom the board (`frontend/src/app/touch.ts`), and a finger takes the nearest handle within 22 px (`frontend/src/ui/finger.ts`); the mouse keeps its own reach. On Android menus close on a change of width, not of height, so the on-screen keyboard closes nothing.

## Privacy

The app does not carry ONNX Runtime's desktop library, whose reports to Microsoft v0.51.0 switches off on computers; ONNX Runtime Web has none. The manifest turns off the usage statistics of Google's WebView.

## The contract

1. The shell stays a copy of the suite's Android shell with FormRef's names; the shared files change only in step with the other Form apps.
2. A desktop-only command stays listed and disabled with its reason (`androidBlocked` in `frontend/src/app/commands.ts`), never hidden silently.
3. Work done in the window on Android goes back through `/api/android/` so the engine stores, lays out and records it exactly as its own: one undoable step per action.
4. Every save goes through ACTION_CREATE_DOCUMENT, or the folder sheet for several files, and is only called saved once the shell answers.

## Related

[[Architecture]] · [[Releases]] · [[Manual-Android-and-Touch]]
