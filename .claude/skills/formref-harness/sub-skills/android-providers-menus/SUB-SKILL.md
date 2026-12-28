---
name: android-providers-menus
description: FormRef on Android, the model providers of the Agent panel, the shared key store, the agent dock per platform and the titlebar and menus per platform. Load to change the Android shell or its build, what answers Not available on Android, a provider preset or the provider wire, where keys are kept, the Termux or Ollama tabs, the own titlebar on Linux and Windows, Use the Desktop's Titlebar, or the macOS menu bar.
---

# Android, providers, keys and menus

## Android

| File | Owns |
| --- | --- |
| `android/` | FormPDF's Kotlin and Chaquopy shell: `MainActivity.kt` (WebView, window key, `window.__FORM_PLATFORM__`, files in and out, Termux bridge), `Engine.kt`, `Files.kt`, and the family's `Termux.kt`, `EngineProvider.kt`, `SecretKey.kt` (copied unchanged except the package line) |
| `setup/build_android` | the window, the pydantic-core and rpds-py wheels (`setup/android_wheels.py`), formref-core for `aarch64-linux-android` as `jniLibs/arm64-v8a/libformref_core.so`, the staged engine and `formref_res`, the notices (`setup/notices_android.py`), the start check, Gradle |
| `setup/android_start_check` | starts the engine as Android and Chaquopy would, reopens it, kills it and starts again; run it after any change to the start, a requirement or a package that holds files |
| `backend/formref_android.py` | starts the engine in the app's process on 127.0.0.1 with the Keystore's data key; sets `FORMREF_ENGINE_PATH` to the native library folder; imports `formref_res`, since Chaquopy unpacks a package only when it is imported; `window_script()` puts the window's settings back |
| `backend/app/core/outbox.py`, `window_store.py` | finished files for Android's sheets (`POST /api/android/outbox`); the window's settings between starts (`PUT /api/window/store`) |
| `backend/app/core/android.py` | `available()`, `need()` and the plain sentences; ONNX Runtime, PDFium and resvg have no Android build |
| `frontend/src/app/window-work.ts` | their work in the window on Android: pdf.js, its legacy build (PDF pages, PDF text), ONNX Runtime Web (U2Net, IS-Net; WebGPU, else WebAssembly), resvg WebAssembly (SVG pictures for exports); loaded with `import()` from `/window/`, which `setup/build_android` fills |
| `backend/app/routers/android_window.py` | what the window hands back (`/api/android/`, 404 off Android): model files out; PDF pages, cutouts and SVG drawings in, stored as the engine stores its own |
| `frontend/src/lib/android.ts` | form factor, the bridge `save(token, path, name, mime)` and `saveFolder(token, path)` (`download()` for every save, after `beforeSave` work; `saveFolderToDevice()` for several files), files handed over by other apps |
| `frontend/src/app/save-file.ts` | the notice after a save: only once the shell answered, with the name it gave; nothing after a cancel |
| `frontend/src/lib/live.ts`, `turn-stream.ts` | a silent event stream is asked, replaced and caught up; an agent turn is read on |
| `frontend/src/app/touch.ts`, `frontend/src/ui/finger.ts`, `typing.ts` | two fingers on the board; a finger's reach (`reach()`, `nearestHandle()`); what may close when the keyboard opens |
| `frontend/src/ui/termux.ts` | the dock's Termux and Ollama tabs |

Rules: every program runs from `jniLibs` (never downloaded and run); VIEW and SEND take `content:` only, copied with a 256 MiB cap; every save or export calls `download()` from `lib/android.ts`, which uses Android's save sheet, never the WebView's download, one sheet at a time; on Android nothing closes on a change of height, only of width; ONNX Runtime is loaded only by `runtime()` in `backend/app/core/models.py`, which turns off its reports to Microsoft (`setup/no_telemetry.py` checks it); `EngineProvider.clear()` on stop, failed start and unexpected exit; no custom permission. A feature that needs a missing package calls `android.need(package)` and answers 501 with the Android sentence, unless the window does it: then the frontend branches on `onAndroid()` to `window-work.ts`, the engine keeps one shared code path for storing the result, and the desktop window and engine behave as before. The three window libraries are pinned devDependencies, never imported by Vite; PDF export and Click to select (SAM 2.1) stay unavailable. Form factors: `desktop` (at least 1024 dp with a pointer), `tablet` (at least 600 dp), `phone`; the full menu row shows on all of them and scrolls sideways.

## Providers (CONTRACTS.md C2)

`backend/app/agent/providers.py` holds the nine presets (OpenCode at `https://opencode.ai/inference/openai/v1`, OpenCode Go, Anthropic, OpenAI, xAI, Google, OpenRouter, Ollama, LM Studio) and providers of your own, stored as `providers` in `agent.json`. A stored OpenCode `/zen/v1` address keeps working. Keys are `provider:[id]` in the key store, sent only to their own provider's address, over https or to this device. The panel edits them in its Model provider section.

## Keys (CONTRACTS.md C5)

`backend/app/core/form_secrets.py` is the family's file, byte for byte; `core/keys.py` configures it once (`formref`, the data folder) and adds the sentence for where keys are. The OS keychain first; otherwise an AES-GCM 0600 file with its key in the user config folder; on Android the Keystore-wrapped key from `SecretKey.kt`. The cloud sign-ins (`cloud:[service]:account`, `cloud:google:client-secret`) live there too; plain copies of 0.48 and earlier are sealed on first read. The settings seal (`core/seal.py`) is separate and stays.

## Titlebar and menus (CONTRACTS.md C4)

The boot script in `frontend/index.html` decides before the first paint: Android sets `data-platform` and `data-form`; macOS gets `has-native-menus` (global menu bar only, never a menu row in the window); Linux and Windows get `has-own-titlebar`, or `has-desktop-titlebar` when Use the Desktop's Titlebar is on. `src-tauri/src/titlebar.rs` reads that setting before the window is built and injects `window.__FORMREF_TITLEBAR`; `frontend/src/ui/titlebar.ts` adds minimise, maximise or restore, close and the resize edges. One command list (`frontend/src/app/registry.ts`) feeds the menu row, the macOS menu bar, shortcuts and the agent catalogue.
