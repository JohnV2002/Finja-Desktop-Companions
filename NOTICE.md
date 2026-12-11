# Finja Desktop Companions – Third-Party Notices

Finja Desktop Companions is made by J. Apps. The program code is released under the MIT License. Finja as a character,
her name, voice and looks (3D model, sprites, artwork) are © J. Apps, all rights reserved.

Finja Desktop Companions contains or downloads the third-party software and models listed below. Each part stays
under its own licence. The full licence texts are in the `licenses` folder next to this file.
For Python packages, the texts shipped by each package are in `licenses/python/<package>/`.

## Speech, listening and text recognition (models)

| Part | Used for | Licence | Source |
|---|---|---|---|
| Qwen3-TTS 12Hz 1.7B Base, Tokenizer 12Hz (GGUF, Q4_K_M) | Voice output | Apache-2.0 | Qwen team, Alibaba; GGUF by Serveurperso on Hugging Face (`Serveurperso/Qwen3-TTS-GGUF`) |
| Neutral voice reference (`runtime/tts/ref`) | Voice output | Apache-2.0 (generated) | Made with Qwen3-TTS 12Hz 1.7B VoiceDesign from a text description; no recording of a real person |
| Whisper large-v3-turbo (q5_0), Whisper tiny | Listening (small model), language detection | MIT | OpenAI; ggml files from `ggerganov/whisper.cpp` on Hugging Face |
| Higgs Audio v3 STT (GGUF, Q4_K) | Listening (large model) | Apache-2.0 | Boson AI (`bosonai/higgs-audio-v3-stt`); GGUF by `cstr/higgs-audio-v3-stt-GGUF` |
| PP-OCRv5 / PP-OCRv6 and text angle classifier (ONNX) | Reading on-screen text | Apache-2.0 | Baidu / PaddleOCR, distributed with RapidOCR (see `licenses/python/rapidocr/MODEL_LICENSES.md`) |

The web Setup downloads the voice and listening models from Hugging Face at a fixed version and checks
each file's SHA-256. The program itself does not download anything.

## Native programs and libraries

| Part | Licence | Notes |
|---|---|---|
| qwentts.cpp (`tts-server.exe`) | MIT | © The omnivoice.cpp authors, `licenses/qwentts.cpp-MIT.txt` |
| CrispASR (`crispasr.exe`, `crispasr.dll`) | MIT | © The ggml authors and others, `licenses/CrispASR-MIT.txt` |
| ggml (`ggml*.dll`, Vulkan and CPU back-ends) | MIT | © The ggml authors, `licenses/ggml-MIT.txt` |
| whisper.cpp (`whisper.dll`) | MIT | © The ggml authors, `licenses/whisper.cpp-MIT.txt` |
| Qt 6 (via PySide6 / Shiboken6) | LGPL-3.0 | See below |
| PortAudio (via sounddevice) | MIT | © Ross Bencina, Phil Burk, `licenses/PortAudio-MIT.txt`. Only the standard build (no ASIO) is included. |
| libsndfile (via soundfile) | LGPL-2.1 | `licenses/python/soundfile/` and `_internal/_soundfile_data/COPYING` |
| FFmpeg (in OpenCV, `opencv_videoio_ffmpeg*.dll`) | LGPL-2.1 | `licenses/python/opencv-python-headless/LICENSE-3RD-PARTY.txt` |
| ONNX Runtime | MIT | `licenses/python/onnxruntime/` incl. ThirdPartyNotices |
| Python 3.13 runtime incl. OpenSSL, libffi, SQLite | PSF-2.0 and others | `licenses/Python-LICENSE.txt` |
| Microsoft Visual C++ runtime (`vcruntime140*.dll`, `msvcp140.dll`) | Microsoft redistributable | Shipped as allowed by the Visual Studio redistribution terms |

### Qt / PySide6 (LGPL-3.0)

Finja Desktop Companions uses Qt 6 through PySide6 under the GNU Lesser General Public License v3
(`licenses/LGPL-3.0.txt`, which builds on `licenses/GPL-3.0.txt`). Qt and PySide6 are not modified.
They are separate files in `_internal/PySide6` and `_internal/shiboken6` and can be replaced with
compatible versions of your own. Source code: <https://download.qt.io/official_releases/qt/> and
<https://pypi.org/project/PySide6/> (version 6.12.1).

## Python packages

| Package | Version | Licence |
|---|---|---|
| certifi | 2026.11.20 | MPL-2.0 |
| cffi | 2.1.1 | MIT-0 |
| charset-normalizer | 3.5.3 | MIT |
| colorama | 0.4.6 | BSD-3-Clause |
| colorlog | 6.12.0 | MIT |
| idna | 3.21 | BSD-3-Clause |
| jaraco.classes, jaraco.context, jaraco.functools | 3.4.0, 6.1.2, 4.6.0 | MIT |
| keyring | 25.7.0 | MIT |
| more-itertools | 11.2.1 | MIT |
| mss | 10.2.0 | MIT |
| numpy | 2.5.5 | BSD-3-Clause and others |
| omegaconf | 2.4.0 | BSD-3-Clause |
| onnxruntime | 1.32.0 | MIT |
| opencv-python-headless | 5.1.0.95 | Apache-2.0 (FFmpeg: LGPL-2.1) |
| packaging | 26.4 | Apache-2.0 or BSD-2-Clause |
| pillow | 13.0.0 | MIT-CMU |
| psutil | 7.2.2 | BSD-3-Clause |
| pyclipper | 1.4.0 | MIT |
| pycparser | 3.12 | BSD-3-Clause |
| PyGetWindow, PyRect | 0.0.9, 0.2.0 | BSD-3-Clause |
| PyOpenGL | 3.1.10 | BSD-3-Clause |
| PySide6, shiboken6 | 6.12.1 | LGPL-3.0 |
| pywin32-ctypes | 0.2.3 | BSD-3-Clause |
| PyYAML | 6.0.4 | MIT |
| rapidocr | 3.10.0 | Apache-2.0 |
| requests | 2.34.2 | Apache-2.0 |
| setuptools | 84.2.1 | MIT |
| shapely | 2.2.0 | BSD-3-Clause (GEOS: LGPL-2.1) |
| sounddevice | 0.5.6 | MIT |
| soundfile | 0.14.0 | BSD-3-Clause |
| tqdm | 4.70.1 | MPL-2.0 and MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |
| urllib3 | 2.8.0 | MIT |

## Ideas and game mechanics

Stats, values and game mechanics were adapted from VPet-Simulator by LorisYounger, Apache-2.0
(`licenses/VPet-Simulator-Apache-2.0.txt`), and rewritten in Python. No artwork, sounds or files of
VPet-Simulator are included.

## Contact

J. Apps – <https://jappshome.de>
