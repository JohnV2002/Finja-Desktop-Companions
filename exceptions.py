"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  exceptions
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Structured errors used locally by VPet Selfmade.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Structured errors used locally by VPet Selfmade.

Numeric codes are reserved in the repository-root error_contract.json legend.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
from __future__ import annotations

import logging
import traceback
from typing import Any, Optional

CODE_PREFIX = "VPET"


def set_code_prefix(prefix: str) -> None:
    global CODE_PREFIX
    CODE_PREFIX = (prefix or "APP").strip().upper()


class AppError(Exception):
    """Non-numbered base; concrete module errors own the numeric codes."""

    code_num: Optional[int] = None
    to_inbox: bool = True

    def __init__(self, message: str, module: str = "unknown", cause: Optional[Exception] = None, **context: Any) -> None:
        self.module = module
        self.context = context
        self.cause = cause
        super().__init__(message)

    @property
    def code(self) -> str:
        if self.code_num is None:
            raise TypeError("AppError base classes do not own an error code")
        return f"{CODE_PREFIX}-{self.code_num}"

    def for_dashboard(self) -> dict[str, Any]:
        target = self.cause if self.cause is not None else self
        trace = ""
        if getattr(target, "__traceback__", None) is not None:
            trace = "".join(traceback.format_exception(type(target), target, target.__traceback__, limit=4))
        return {
            "code": self.code,
            "message": str(self),
            "module": self.module,
            "context": self.context,
            "cause": f"{type(self.cause).__name__}: {self.cause}" if self.cause else None,
            "traceback": trace,
            "to_inbox": self.to_inbox,
        }


# Extra receivers for reported errors (e.g. the voluntary analytics in analytics.py). Each gets the AppError.
ERROR_SINKS: list = []


def report_error(error: AppError, *, level: int = logging.ERROR) -> None:
    """Log a handled structured error without changing graceful fallbacks."""
    logging.getLogger(error.module).log(
        level,
        "[%s] %s",
        error.code,
        error,
        exc_info=error.cause,
    )
    for sink in ERROR_SINKS:
        sink(error)


# Add concrete module errors only through `error-contract create`.

# --- VPET-100 [config] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class ConfigurationLoadError(AppError):
    code_num = 100
    def __init__(self, message: str = 'Configuration could not be loaded.', **kw):
        super().__init__(message, module=kw.pop('module', 'config'), **kw)

# --- VPET-101 [config] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class ConfigurationSaveError(AppError):
    code_num = 101
    def __init__(self, message: str = 'Configuration could not be saved.', **kw):
        super().__init__(message, module=kw.pop('module', 'config'), **kw)

# --- VPET-102 [config] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class DependencyUnavailableError(AppError):
    code_num = 102
    def __init__(self, message: str = 'An optional or required dependency is unavailable.', **kw):
        super().__init__(message, module=kw.pop('module', 'config'), **kw)

# --- VPET-300 [memory] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class SaveLoadError(AppError):
    code_num = 300
    def __init__(self, message: str = 'The game save could not be loaded.', **kw):
        super().__init__(message, module=kw.pop('module', 'memory'), **kw)

# --- VPET-301 [memory] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class SaveWriteError(AppError):
    code_num = 301
    def __init__(self, message: str = 'The game save could not be written.', **kw):
        super().__init__(message, module=kw.pop('module', 'memory'), **kw)

# --- VPET-302 [memory] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class DiaryWriteError(AppError):
    code_num = 302
    def __init__(self, message: str = 'A diary entry could not be written.', **kw):
        super().__init__(message, module=kw.pop('module', 'memory'), **kw)

# --- VPET-400 [session] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class AuthenticationError(AppError):
    code_num = 400
    def __init__(self, message: str = 'Authentication failed.', **kw):
        super().__init__(message, module=kw.pop('module', 'session'), **kw)

# --- VPET-500 [tool] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class VoiceInputError(AppError):
    code_num = 500
    def __init__(self, message: str = 'Voice input failed.', **kw):
        super().__init__(message, module=kw.pop('module', 'tool'), **kw)

# --- VPET-501 [tool] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class VoiceOutputError(AppError):
    code_num = 501
    def __init__(self, message: str = 'Voice output failed.', **kw):
        super().__init__(message, module=kw.pop('module', 'tool'), **kw)

# --- VPET-502 [tool] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class CacheBuildError(AppError):
    code_num = 502
    def __init__(self, message: str = 'The animation cache could not be built.', **kw):
        super().__init__(message, module=kw.pop('module', 'tool'), **kw)

# --- VPET-600 [pipeline] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class RuntimeTickError(AppError):
    code_num = 600
    def __init__(self, message: str = 'A runtime statistics tick failed.', **kw):
        super().__init__(message, module=kw.pop('module', 'pipeline'), **kw)

# --- VPET-601 [pipeline] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class AnimationDecisionError(AppError):
    code_num = 601
    def __init__(self, message: str = 'The animation state decision failed.', **kw):
        super().__init__(message, module=kw.pop('module', 'pipeline'), **kw)

# --- VPET-800 [host] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class ApplicationStartupError(AppError):
    code_num = 800
    def __init__(self, message: str = 'The application could not start.', **kw):
        super().__init__(message, module=kw.pop('module', 'host'), **kw)

# --- VPET-801 [host] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class LogWriteError(AppError):
    code_num = 801
    def __init__(self, message: str = 'A diagnostic log entry could not be written.', **kw):
        super().__init__(message, module=kw.pop('module', 'host'), **kw)

# --- VPET-401 [session] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class NotLoggedInError(AppError):
    code_num = 401
    def __init__(self, message: str = 'No valid login session is available.', **kw):
        super().__init__(message, module=kw.pop('module', 'session'), **kw)

# --- VPET-602 [pipeline] owner=vpet-selfmade module= ---
# Ledger-reserved: do not reuse this number under prefix VPET
class AnimationLoadError(AppError):
    code_num = 602
    def __init__(self, message: str = 'An animation asset could not be loaded.', **kw):
        super().__init__(message, module=kw.pop('module', 'pipeline'), **kw)

# --- VPET-200 [llm] owner=vpet-selfmade module=brain.models ---
# Ledger-reserved: do not reuse this number under prefix VPET
class ModelManagementError(AppError):
    code_num = 200
    def __init__(self, message: str = 'Could not list or load local models.', **kw):
        super().__init__(message, module=kw.pop('module', 'brain.models'), **kw)

# --- VPET-603 [pipeline] owner=vpet-selfmade module=omni.lifecycle ---
# Ledger-reserved: do not reuse this number under prefix VPET
class OmniLifecycleError(AppError):
    code_num = 603
    def __init__(self, message: str = 'Could not run a screen observation session.', **kw):
        super().__init__(message, module=kw.pop('module', 'omni.lifecycle'), **kw)

# --- VPET-201 [llm] owner=vpet-selfmade module=omni.comment ---
# Ledger-reserved: do not reuse this number under prefix VPET
class OmniCommentError(AppError):
    code_num = 201
    def __init__(self, message: str = 'Could not generate an Omni screen comment.', **kw):
        super().__init__(message, module=kw.pop('module', 'omni.comment'), **kw)

# --- VPET-604 [pipeline] owner=vpet-selfmade module=omni.observation ---
# Ledger-reserved: do not reuse this number under prefix VPET
class OmniObservationError(AppError):
    code_num = 604
    def __init__(self, message: str = 'Could not capture, process or read a screen observation.', **kw):
        super().__init__(message, module=kw.pop('module', 'omni.observation'), **kw)

# --- VPET-202 [llm] owner=vpet-selfmade module=brain.response ---
# Ledger-reserved: do not reuse this number under prefix VPET
class ModelResponseError(AppError):
    code_num = 202
    def __init__(self, message: str = 'Could not obtain a response from the model.', **kw):
        super().__init__(message, module=kw.pop('module', 'brain.response'), **kw)

# --- VPET-605 [pipeline] owner=vpet-selfmade module=animation.generate ---
# Ledger-reserved: do not reuse this number under prefix VPET
class AnimationGenerationError(AppError):
    code_num = 605
    def __init__(self, message: str = 'Could not generate or publish a dynamic animation clip.', **kw):
        super().__init__(message, module=kw.pop('module', 'animation.generate'), **kw)

# --- VPET-606 [pipeline] owner=vpet-selfmade module=render3d.load ---
# Ledger-reserved: do not reuse this number under prefix VPET
class Model3DLoadError(AppError):
    code_num = 606
    def __init__(self, message: str = 'The 3D model could not be loaded.', **kw):
        super().__init__(message, module=kw.pop('module', 'render3d.load'), **kw)

# --- VPET-607 [pipeline] owner=vpet-selfmade module=render3d.gl ---
# Ledger-reserved: do not reuse this number under prefix VPET
class Render3DError(AppError):
    code_num = 607
    def __init__(self, message: str = 'The 3D renderer could not draw a frame.', **kw):
        super().__init__(message, module=kw.pop('module', 'render3d.gl'), **kw)

# --- VPET-608 [pipeline] owner=vpet-selfmade module=render.vsync ---
# Ledger-reserved: do not reuse this number under prefix VPET
class DisplaySyncError(AppError):
    code_num = 608
    def __init__(self, message: str = 'The display refresh sync could not be started; ticks fall back to the timer.', **kw):
        super().__init__(message, module=kw.pop('module', 'render.vsync'), **kw)

# --- VPET-503 [tool] owner=vpet-selfmade module=mods.loader ---
# Ledger-reserved: do not reuse this number under prefix VPET
class ModLoadError(AppError):
    code_num = 503
    def __init__(self, message: str = 'Mod ungueltig - wird uebersprungen', **kw):
        super().__init__(message, module=kw.pop('module', 'mods.loader'), **kw)

# --- VPET-609 [pipeline] owner=vpet-selfmade module=audio.meter ---
# Ledger-reserved: do not reuse this number under prefix VPET
class AudioMeterError(AppError):
    code_num = 609
    def __init__(self, message: str = 'The system audio level could not be read; dancing to music stays off.', **kw):
        super().__init__(message, module=kw.pop('module', 'audio.meter'), **kw)

# --- VPET-610 [pipeline] owner=vpet-selfmade module=shop.icons ---
# Ledger-reserved: do not reuse this number under prefix VPET
class ShopIconError(AppError):
    code_num = 610
    def __init__(self, message: str = 'A shop picture could not be rendered or cached; a placeholder is shown.', **kw):
        super().__init__(message, module=kw.pop('module', 'shop.icons'), **kw)

