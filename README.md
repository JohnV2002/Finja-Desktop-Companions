# Finja Desktop Companions v0.9.0

A desktop pet for Windows: Finja, a 3D fox girl, lives on your screen. She walks, climbs the walls, hangs from
the top of the screen, sleeps, eats what you buy her in the shop, dances to your music and reacts when you pet
or pick her up. If you want, she can also talk, listen and comment on what you are doing.

Inspired by and partly ported from [VPet-Simulator](https://github.com/LorisYounger/VPet) (Apache-2.0); see
[NOTICE.md](NOTICE.md).

## Features

- **Real-time 3D** with spring hair, blinking, facial expressions and lip sync (OpenGL 3.3).
- **Needs and stats** like the original VPet: food, drink, mood, health, work, study and play, a shop with props
  Finja actually holds while eating.
- **Voice and listening (optional):** local speech output (Qwen3-TTS) and speech recognition (Whisper or
  Higgs-STT). Everything runs on your PC; nothing is sent anywhere.
- **Brain (optional):** answers from a local model through Ollama (default) or LM Studio, or from OpenRouter
  with your own API key. Keys are stored in the Windows Credential Manager, never in a file.
- **Screen awareness (optional, off by default):** Finja can read the active window locally (OCR) and comment
  on it. In stream mode, windows on a block list (messengers, password managers by default) are skipped.
- **Mods:** Finja herself is a mod. Mods are data only (JSON, GLB, PNG), so a mod cannot run code on your PC.
  See [mods/README.md](mods/README.md).
- **German and English** user interface.

## Install

Download the Setup from [itch.io](https://j-apps.itch.io/finja-desktop-companions) (free) and run it. It installs per user, without admin rights.

- **Setup** (small): downloads the voice and listening models you pick from Hugging Face at a fixed version and
  checks each file's SHA-256.
- **Setup-Offline**: contains everything; download all parts (`.exe` and `.bin`) into one folder.

Both Setups let you pick a separate folder for the AI models (0.6 to 4 GB), for example on another drive. The
program itself stays in the installation folder. Uninstalling removes only the model files it installed there.

Requirements: Windows 10 or 11 (64-bit) and a graphics card with OpenGL 3.3. Vulkan makes voice and listening
fast; without it they fall back to the CPU.

## Privacy

- No telemetry. Optional diagnostics are off by default and only send anything if you turn them on and a
  server is configured.
- Screen awareness is off by default and works locally.
- The program itself downloads nothing; only the web Setup downloads models while installing.

## Run from source

```powershell
python -m venv venv
venv\Scripts\pip install -r requirements.txt
venv\Scripts\python vpet_app.py
```

Optional settings (local model names, an OpenRouter key, paths to the voice and listening runtimes) go into
`voice/.env`; [voice/.env.example](voice/.env.example) lists them. Never commit `voice/.env`.

Build the Windows version (folder with `Finja Desktop Companions.exe`, web and offline Setup):

```powershell
venv\Scripts\python build_exe.py --installer --offline-installer
```

## Tests

```powershell
venv\Scripts\python tests\run_tests.py
```

Thirteen tests check mods, texts, settings, keys, frame rate, voice, the release file list, analytics and the 3D sequences
(intro, scenes, reactions, flying, eating), without a pet window and without network. See
[tests/README.md](tests/README.md).

## Third-party parts

Models, native libraries and Python packages keep their own licences. They are listed in
[NOTICE.md](NOTICE.md), and the full texts are in [licenses](licenses).

## License

**MIT** (c) J. Apps — full text: repository root [`LICENSE`](LICENSE). The licence covers the source code. Finja as a
character, her name, voice and looks (3D model, sprites, artwork) are (c) J. Apps, all rights reserved; see
[NOTICE.md](NOTICE.md).

The MIT licence covers the source code. Finja as a character, her name, voice and looks (3D model, sprites,
artwork) are (c) J. Apps, all rights reserved.

## Support & Contact

- **Email:** contact@jappshome.de
- **Website:** [jappshome.de](https://jappshome.de)
- **Support:** [Buy Me a Coffee](https://buymeacoffee.com/J.Apps)
