# Finja Desktop Companions v0.10.0

![Finja Desktop Companions](docs/media/banner.png)

[![Download on itch.io](https://img.shields.io/badge/itch.io-Download_free-FA5C5C?style=for-the-badge&logo=itchdotio&logoColor=white)](https://j-apps.itch.io/finja-desktop-companions)
[![Latest release](https://img.shields.io/github/v/release/JohnV2002/Finja-Desktop-Companions?style=for-the-badge&logo=github)](https://github.com/JohnV2002/Finja-Desktop-Companions/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)
[![Windows 10/11](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white)](#install)

[![Tests](https://github.com/JohnV2002/Finja-Desktop-Companions/actions/workflows/tests.yml/badge.svg)](https://github.com/JohnV2002/Finja-Desktop-Companions/actions/workflows/tests.yml)
[![codecov](https://codecov.io/github/JohnV2002/Finja-Desktop-Companions/graph/badge.svg)](https://codecov.io/github/JohnV2002/Finja-Desktop-Companions)
[![Quality Gate Status](https://sonarcloud.io/api/project_badges/measure?project=JohnV2002_Finja-Desktop-Companions&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=JohnV2002_Finja-Desktop-Companions)
[![CodeQL](https://github.com/JohnV2002/Finja-Desktop-Companions/actions/workflows/codeql.yml/badge.svg)](https://github.com/JohnV2002/Finja-Desktop-Companions/actions/workflows/codeql.yml)
[![Trivy](https://github.com/JohnV2002/Finja-Desktop-Companions/actions/workflows/trivy.yml/badge.svg)](https://github.com/JohnV2002/Finja-Desktop-Companions/actions/workflows/trivy.yml)
[![MegaLinter](https://github.com/JohnV2002/Finja-Desktop-Companions/actions/workflows/megalinter.yml/badge.svg)](https://github.com/JohnV2002/Finja-Desktop-Companions/actions/workflows/megalinter.yml)
[![Dependency Guard](https://github.com/JohnV2002/Finja-Desktop-Companions/actions/workflows/dependency-guard.yml/badge.svg)](https://github.com/JohnV2002/Finja-Desktop-Companions/actions/workflows/dependency-guard.yml)

A desktop pet for Windows: Finja, a 3D fox girl, lives on your screen. She walks, climbs the walls, hangs from
the top of the screen, sleeps, eats what you buy her in the shop, dances to your music and reacts when you pet
or pick her up. If you want, she can also talk, listen and comment on what you are doing.

Inspired by and partly ported from [VPet-Simulator](https://github.com/LorisYounger/VPet) (Apache-2.0); see
[NOTICE.md](NOTICE.md).

<p>
  <img src="docs/media/screenshot_desktop.png" width="49%" alt="Finja walking and standing">
  <img src="docs/media/screenshot_shop.png" width="49%" alt="Finja eating, drinking and opening a gift">
</p>

## Features

- **Real-time 3D** with spring hair, blinking, facial expressions and lip sync (OpenGL 3.3).
- **Lots to do:** ten jobs with their own animations, soap bubbles, cheek pinching, hugging her knees under a blanket,
  and fireworks at New Year.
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

## New in v0.10.0

- Animations for all ten jobs, a door at the start, a cardboard box at the end, bubbles, heart, cheek pinching, New Year.
- Much smoother transitions, a cleaned-up 3D model, a skirt that falls naturally when she sits.
- She dances to music apps and music sites only, no longer to every video (can be changed in the settings).
- Mapo tofu in the shop, new models for sushi and short ribs.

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

The same tests run on every push in GitHub Actions (Windows, software OpenGL through Mesa), together with
CodeQL, Trivy, MegaLinter, SonarCloud, Codecov and a dependency guard (`tools/dependency_guard.py`).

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

[![Website](https://img.shields.io/badge/Website-J.%20Apps-007bff?style=for-the-badge)](https://jappshome.de)
[![Discord](https://img.shields.io/badge/Discord-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://discord.gg/c55C6ggQ5K)
[![Twitch](https://img.shields.io/badge/Twitch-9146FF?style=for-the-badge&logo=twitch&logoColor=white)](https://www.twitch.tv/sodakiller1)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy_Me_a_Coffee-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/J.Apps)

- **Email:** contact@jappshome.de
- **Website:** [jappshome.de](https://jappshome.de)
- **Support:** [Buy Me a Coffee](https://buymeacoffee.com/J.Apps)
