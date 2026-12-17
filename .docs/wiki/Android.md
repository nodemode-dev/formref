# Android

FormRef for Android is the same window and engine as the desktop app, in one APK for Android 14 or later on 64-bit Arm. Chaquopy runs the service's Python inside the app on 127.0.0.1, the Rust board engine (`formref-core`) runs as its own program from the app's native library folder (as `libformref_core.so`), and an Android WebView shows the window. The Android build is **in testing**: formcompiler's experimental Android job built a v0.49.0 APK, which is in the download index, but nobody has checked it on a physical device. `android/README.md` and `android/HASHOUT_LOG.md` are the shell's own notes.

## Layout

| Path | What lives there |
| --- | --- |
| `android/app/src/main/java/ai/nodemode/formref/MainActivity.kt` | The WebView, the window key and `window.__FORM_PLATFORM__` before the page's scripts, files in and out (VIEW, SEND and SEND_MULTIPLE in; ACTION_CREATE_DOCUMENT out), the Termux bridge |
| `android/app/src/main/java/ai/nodemode/formref/Engine.kt` | Unwraps the secrets key, starts `formref_android.start` once with the native library folder, publishes the engine to `EngineProvider` |
| `android/app/src/main/java/ai/nodemode/formref/Files.kt` | Copies `content:` files into the data folder's Inbox (256 MiB cap), and saves files the engine serves through Android's save sheet |
| `android/app/src/main/java/ai/nodemode/formref/Termux.kt`, `EngineProvider.kt`, `SecretKey.kt` | The family's shared files, unchanged except the package line |
| `android/app/build.gradle.kts` | minSdk 34, `arm64-v8a`, version from `src-tauri/tauri.conf.json`, signing, Chaquopy |
| `backend/formref_android.py` | The service's Android entry |
| `backend/app/routers/android_window.py` | `/api/android/`: takes the results of work the window does on Android (404 on a computer) |
| `frontend/src/app/window-work.ts` | The window-side replacements for packages Android lacks (below) |
| `setup/build_android`, `setup/android_wheels.py` | The build, and the Android wheels |

## How the APK is built

```sh
setup/build_android 0.49.0
```

It needs Java 17, the Android SDK (`ANDROID_SDK_ROOT`), Node 22, Python 3.13 as `python3.13` and Rust with the `aarch64-linux-android` target (for formref-core, pydantic-core and rpds-py). NDK 28.2.13676358 is installed unless `NDK_HOME` names one. The result is `release-dist/formref-<version>-android-arm64.apk`, signed with the release key when `FORMAI_ANDROID_KEYSTORE`, `FORMAI_ANDROID_KEYSTORE_PASSWORD`, `FORMAI_ANDROID_KEY_ALIAS` and `FORMAI_ANDROID_KEY_PASSWORD` are set (`FORMREF_ANDROID_*` and `FORMPDF_ANDROID_*` work as fallbacks), with Android's debug key otherwise. FormRef runs no formai-binaries program, so nothing is fetched from there.

In a release, formcompiler's experimental Android extra runs the same script with the release version ([[Releases]]).

## What works and what does not

ONNX Runtime, PDFium and resvg have no Android build for Python 3.13, so on Android the window does their work itself, loading the libraries the first time they are needed: pdf.js for PDF Pages to Images and PDF text in search, ONNX Runtime Web (WebGPU where the device offers it, WebAssembly otherwise) for Remove Background with Subject (Auto), Object cutout, Person cutout and Sharp edges, and resvg's WebAssembly build for SVG pictures in PNG exports, palettes and color sampling.

| In the Android app (as the code is written; untested on a device) | Not in the Android app |
| --- | --- |
| Boards, pictures, notes, documents, tasks, tables, drawing and the vector tools | PDF export (says "Not available on Android") |
| PNG export, `.formref` saving and reopening, palettes, Find Similar | Click to select (SAM 2.1) is not offered |
| Remove Background (the four models above), PDF pages, SVG pictures | The terminal tabs, Claude Code's Chat, and Claude Code, Codex and Cursor as Agent panel runners |
| The Agent panel with a model provider; Google Drive and Dropbox | The agent programs' Install commands |
| Claude Code, Codex, OpenCode and Grok Build in Termux; Ollama by address | Cursor and Antigravity |

## Saving through ACTION_CREATE_DOCUMENT

Every save and export on Android goes through ACTION_CREATE_DOCUMENT: the engine writes the file, `Files.kt` fetches it, and Android's create-document sheet opens with the file's name so the person picks the place (the device, an SD card or a cloud provider). The board itself is kept in the app's data folder like on a computer.

## Touch

The canvas pans with the Hand tool (H), the middle button or Space-drag, and zooms with the wheel or View > Zoom In and Zoom Out. There is no pinch zoom or two-finger pan in `frontend/src/app/gestures.ts`, so on a touch-only device use the Hand tool to pan, the View menu to zoom, and the navigator (M) to see where you are.

## The contract

1. The shell stays a copy of the suite's Android shell with FormRef's names; the shared files change only in step with the other Form apps.
2. A desktop-only command stays listed and disabled with its reason (`androidBlocked` in `frontend/src/app/commands.ts`), never hidden silently.
3. Work done in the window on Android goes back through `/api/android/` so the engine stores, lays out and records it exactly as its own: one undoable step per action.
4. Every save goes through ACTION_CREATE_DOCUMENT.

## Related

[[Architecture]] · [[Releases]] · [[Manual-Android-and-Touch]]
