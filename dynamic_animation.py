"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  dynamic_animation
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Local, disposable animation cache for Finja's procedural clips.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Local, disposable animation cache for Finja's procedural clips.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import logging
from pathlib import Path

import numpy as np
from PySide6.QtCore import QIODevice, QRect, QSaveFile, Qt
from PySide6.QtGui import QImage, QPainter, QPainterPath, QTransform

from exceptions import AnimationGenerationError, AnimationLoadError, report_error
from json_store import write_json


WALL_CLIMB_KEY = "Generated.WallClimb"
WALL_CLIMB_FPS = 12
WALL_SOURCE_KEY = "Move.Walk.Left.B_Nomal"
WALL_ARM_ART = Path(__file__).with_name("assets") / "body walking left using arms .png"


@dataclass(frozen=True)
class AnimationContract:
    animation: str
    frames: int
    fps: int
    loop: bool
    start_frames: int
    release_frames: int
    anchor: str
    generated: bool
    frame_width: int
    frame_height: int
    spritesheet_path: str
    source_digest: str
    revision: int

    def manifest_entry(self, directory):
        entry = asdict(self)
        entry["spritesheet_path"] = str(directory / self.spritesheet_path)
        return entry


def _validate_sheet(image, contract):
    if (image.isNull() or not image.hasAlphaChannel()
            or image.width() != contract.frames * contract.frame_width
            or image.height() != contract.frame_height):
        raise AnimationLoadError("Dynamischer Clip hat falsche Maße oder keinen Alphakanal.",
                                 module="animation.generate")
    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
    pixels = np.frombuffer(rgba.constBits(), dtype=np.uint8).reshape(
        contract.frame_height, contract.frames, contract.frame_width, 4,
    )
    alpha = pixels[..., 3]
    if not (np.any(alpha > 0, axis=(0, 2)).all() and np.any(alpha == 0, axis=(0, 2)).all()):
        raise AnimationLoadError("Dynamischer Clip enthält leere oder undurchsichtige Frames.",
                                 module="animation.generate")


def _paint_reaching_arm(painter, arm_art, arm_outline, size, reach):
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.translate(size * 0.46, size * 0.448)
    painter.rotate(26 + 74 * reach)
    painter.scale(size * 0.00079, size * 0.00079)
    painter.translate(-278, -454)
    painter.setClipPath(arm_outline, Qt.ClipOperation.IntersectClip)
    painter.setOpacity(min(1.0, reach * 2.5))
    painter.drawImage(0, 0, arm_art)
    painter.restore()


def _build_wall_sheet(source, source_frames, arm_art, contract):
    size = contract.frame_width
    sheet = QImage(size * contract.frames, size, QImage.Format.Format_ARGB32_Premultiplied)
    sheet.fill(Qt.GlobalColor.transparent)
    arm_outline = QPainterPath()
    arm_outline.moveTo(100, 689)
    for x, y in ((103, 624), (168, 580), (177, 553), (215, 538), (245, 495),
                 (266, 449), (295, 430), (312, 468), (282, 543), (245, 598),
                 (196, 622), (145, 686)):
        arm_outline.lineTo(x, y)
    arm_outline.closeSubpath()
    intro = (0.0, 0.36, 0.78)
    loop = (0.86, 1.0, 0.86, 0.68, 0.52, 0.42, 0.55, 0.70)
    release = (0.76, 0.32, 0.0)
    with QPainter(sheet) as painter:
        for index, reach in enumerate(intro + loop + release):
            step = index - contract.start_frames
            source_index = step * source_frames // len(loop) if 0 <= step < len(loop) else 0
            pose = source.copy(source_index * size, 0, size, size)
            painter.save()
            painter.setClipRect(index * size, 0, size, size)
            painter.translate(index * size, 0)
            _paint_reaching_arm(painter, arm_art, arm_outline, size, reach)
            hem = round(size * 0.748)
            painter.drawImage(QRect(0, 0, size, hem), pose, QRect(0, 0, size, hem))
            feet = QRect(0, hem, size, size - hem)
            knee_bend = 0.16 * reach
            foot_reach = 0.36 * reach
            painter.setTransform(QTransform(1, 0, -foot_reach, 1 - knee_bend,
                                            foot_reach * hem, knee_bend * hem), True)
            painter.drawImage(feet, pose, feet)
            painter.restore()
    return sheet


def _cached_wall_climb(source_entry, directory):
    size, height, count = (source_entry[field] for field in ("frame_width", "frame_height", "frames"))
    if not (type(size) is int and 0 < size <= 1024 and height == size
            and type(count) is int and 1 <= count <= 32):
        raise AnimationGenerationError("Die Klettervorlage hat kein unterstütztes Frame-Format.")
    source_bytes = Path(source_entry["spritesheet_path"]).read_bytes()
    arm_bytes = WALL_ARM_ART.read_bytes()
    source_hash = sha256(source_bytes + arm_bytes).hexdigest()
    contract = AnimationContract(
        animation="wall_climb", frames=14, fps=WALL_CLIMB_FPS, loop=True,
        start_frames=3, release_frames=3, anchor="left", generated=True,
        frame_width=size, frame_height=size,
        spritesheet_path=f"wall-climb-v2-{source_hash[:16]}.png", source_digest=source_hash, revision=2,
    )
    directory.mkdir(parents=True, exist_ok=True)
    metadata = directory / "wall_climb.json"
    spritesheet = directory / contract.spritesheet_path
    if metadata.is_file() and spritesheet.is_file():
        try:
            if json.loads(metadata.read_text(encoding="utf-8")) == asdict(contract):
                _validate_sheet(QImage(str(spritesheet)), contract)
                return contract.manifest_entry(directory)
        except (OSError, ValueError, AnimationLoadError) as cause:
            report_error(AnimationLoadError("Klettercache wird neu aufgebaut.",
                                           module="animation.generate", cause=cause), level=logging.WARNING)

    source = QImage.fromData(source_bytes)
    if source.isNull() or (source.width(), source.height()) != (size * count, size):
        raise AnimationGenerationError("Die Laufanimation konnte nicht als Klettervorlage gelesen werden.")
    arm_art = QImage.fromData(arm_bytes)
    if arm_art.isNull() or arm_art.width() < 319 or arm_art.height() < 689:
        raise AnimationGenerationError("Die Originalzeichnung für Finjas Greifarm fehlt oder ist ungültig.")
    sheet = _build_wall_sheet(source, count, arm_art, contract)
    _validate_sheet(sheet, contract)
    output = QSaveFile(str(spritesheet))
    if not output.open(QIODevice.OpenModeFlag.WriteOnly):
        raise AnimationGenerationError("Der Klettercache kann nicht geöffnet werden.")
    if not sheet.save(output, "PNG"):
        output.cancelWriting()
        raise AnimationGenerationError("Das Kletter-Spritesheet konnte nicht geschrieben werden.")
    if not output.commit():
        raise AnimationGenerationError("Das Kletter-Spritesheet konnte nicht übernommen werden.")
    write_json(metadata, asdict(contract))
    return contract.manifest_entry(directory)


class DynamicAnimations:
    def __init__(self, directory):
        self._directory = Path(directory)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="vpet-animation")
        self._pending = None

    def request_wall_climb(self, source_entry):
        if self._pending is None:
            self._pending = self._executor.submit(_cached_wall_climb, dict(source_entry), self._directory)

    def take_finished(self):
        if self._pending is None or not self._pending.done():
            return None
        job, self._pending = self._pending, None
        try:
            return job.result()
        except AnimationGenerationError as error:
            report_error(error)
        except Exception as cause:
            report_error(AnimationGenerationError("Kletteranimation konnte nicht erzeugt werden.", cause=cause))
        return None

    @property
    def building(self):
        return self._pending is not None

    def close(self):
        self._executor.shutdown(wait=False, cancel_futures=True)
