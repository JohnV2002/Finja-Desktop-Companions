"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  settings_dialog
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: VPet-Einstellungen mit Live-Vorschau und Modellaktionen im Hintergrund.

  New in v0.10.0:
    - Schalter "Auch zu Videos und Spielen tanzen".

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

VPet-Einstellungen mit Live-Vorschau und Modellaktionen im Hintergrund.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from queue import Empty, SimpleQueue
from threading import Thread

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QCompleter, QDialog, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSlider, QCheckBox,
    QComboBox, QPushButton, QLineEdit, QPlainTextEdit, QScrollArea, QTabWidget,
)

import analytics
import autostart
import mod_loader
import screen_binding
import secrets_store
from pet_settings import FPS_CHOICES, NAME_MAX
from about_dialog import version_label
from exceptions import ConfigurationSaveError, ModelManagementError, report_error
import ui_text
from ui_text import tr
from voice import brain


TEXTURE_CHOICES = (("settings.texture.auto", 0), ("settings.texture.2k", 2048), ("settings.texture.4k", 4096),
                   ("settings.texture.8k", 8192))
LANGUAGE_NAMES = {"de": "Deutsch", "en": "English"}   # Sprachen ohne Eintrag zeigen ihren Code


def _hint_label(text):
    label = QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet("color: #999; font-size: 11px;")
    return label


def _section_label(text):
    lbl = QLabel(text)
    lbl.setStyleSheet("font-weight: bold; color: #00ff88; margin-top: 6px;")
    return lbl


def _run_model_job(results, provider, model):
    try:
        if model is None:
            results.put((brain.list_models(provider), None))
        else:
            brain.switch_model(provider, model)
            results.put((None, None))
    except ModelManagementError as error:
        report_error(error)
        results.put((None, error))
    except Exception as cause:
        error = ModelManagementError("Modellaktion fehlgeschlagen.", cause=cause,
                                     provider=provider)
        report_error(error)
        results.put((None, error))


def _run_model_check(results, provider, model):
    """Hintergrund: brain.check_model wirft nicht; nur ein unerwarteter Programmfehler landet hier im Log."""
    try:
        results.put(brain.check_model(provider, model))
    except Exception as cause:
        report_error(ModelManagementError("Modell-Test fehlgeschlagen.", cause=cause, provider=provider))
        results.put(brain.ModelCheck(brain.STATUS_FAILED))


def _money(value):
    """USD kurz: 0.0004 -> 0.0004, 1.25 -> 1.25."""
    return f"{value:.4f}".rstrip("0").rstrip(".") if value < 1 else f"{value:.2f}"


def _add_tab(tabs, title):
    content = QWidget()
    layout = QVBoxLayout(content)
    scroll = QScrollArea()
    scroll.setFrameShape(QScrollArea.Shape.NoFrame)
    scroll.setWidgetResizable(True)
    scroll.setWidget(content)
    tabs.addTab(scroll, title)
    return layout


class NoWheelComboBox(QComboBox):
    """QComboBox, die Mausrad-Scrollen ignoriert, solange sie nicht fokussiert
    ist -- sonst aendert blosses Drueberscrollen beim Durchsehen des Dialogs
    ungewollt die Auswahl (Qt-Standardverhalten, klassische Falle)."""

    def wheelEvent(self, event):
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


class NoWheelSlider(QSlider):
    """Gleiches Problem, gleicher Fix -- fuer Slider."""

    def wheelEvent(self, event):
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


class SettingsDialog(QDialog):
    VLM_BACKEND_LABELS = [
        ("settings.omni.backend_local", "local"),
        ("settings.omni.backend_openrouter", "openrouter"),
    ]
    OMNI_LANG_LABELS = [
        ("settings.omni.lang_auto", "auto"),
        ("settings.omni.lang_en", "en"),
        ("settings.omni.lang_de", "de"),
    ]

    def __init__(self, pet):
        # Als nichtmodaler Dialog bleibt das Fenster über seiner Besitzerin, auch bei Always-on-top.
        super().__init__(pet)
        self.pet = pet
        self.setWindowTitle(tr("settings.title"))
        self.setStyleSheet("background:#2b2b2b; color:#ddd; font-family:Segoe UI;")
        self.resize(520, 520)

        outer_layout = QVBoxLayout(self)
        tabs = QTabWidget()
        self._tabs = tabs
        outer_layout.addWidget(tabs)
        s = pet.settings
        self._model_job = None
        self._model_results = SimpleQueue()
        self._model_poll = QTimer(self)
        self._model_poll.setInterval(50)
        self._model_poll.timeout.connect(self._finish_model_job)
        self._check_job = None
        self._check_results = SimpleQueue()
        self._check_poll = QTimer(self)
        self._check_poll.setInterval(100)
        self._check_poll.timeout.connect(self._finish_model_check)
        self._omni_status_label = None
        self._omni_status_poll = QTimer(self)
        self._omni_status_poll.setInterval(250)
        self._omni_status_poll.timeout.connect(self._refresh_omni_status)

        self._build_general_tab(_add_tab(tabs, tr("settings.tab.general")), pet)

        layout = _add_tab(tabs, tr("settings.tab.pet"))
        # --- Erscheinung ---
        layout.addWidget(_section_label(tr("settings.section.look")))
        layout.addWidget(QLabel(tr("settings.name")))
        self._name_edit = QLineEdit(s.get("name"))
        self._name_edit.setMaxLength(NAME_MAX)
        self._name_edit.setPlaceholderText(ui_text.DEFAULT_PET_NAME)
        self._name_edit.setToolTip(tr("settings.name_tip"))
        self._name_edit.editingFinished.connect(self._on_name_changed)
        layout.addWidget(self._name_edit)
        layout.addWidget(QLabel(tr("settings.size")))
        self._scale_slider = self._add_slider(layout, 10, 100, int(round(s.get("scale") * 100)),
                                               lambda v: pet.change_scale(v / 100.0))
        layout.addWidget(QLabel(tr("settings.opacity")))
        self._opacity_slider = self._add_slider(layout, 0, 100, int(s.get("opacity") * 100),
                                                 lambda v: pet.change_opacity(v / 100.0))
        self._streamer_check = QCheckBox(tr("settings.streamer"))
        self._streamer_check.setChecked(s.get("streamer_mode"))
        self._streamer_check.toggled.connect(self._on_streamer_toggled)
        layout.addWidget(self._streamer_check)
        self._render_3d_check = QCheckBox(tr("settings.render_3d"))
        self._render_3d_check.setChecked(s.get("render_3d"))
        self._render_3d_check.setToolTip(tr("settings.render_3d_tip"))
        self._render_3d_check.toggled.connect(pet.change_render_3d)
        layout.addWidget(self._render_3d_check)
        layout.addWidget(QLabel(tr("settings.texture")))
        self._texture_combo = NoWheelComboBox()
        for label, size in TEXTURE_CHOICES:
            self._texture_combo.addItem(tr(label), size)
        current = self._texture_combo.findData(s.get("render_3d_texture"))
        self._texture_combo.setCurrentIndex(max(0, current))
        self._texture_combo.setToolTip(tr("settings.texture_tip"))
        self._texture_combo.currentIndexChanged.connect(
            lambda _i: pet.change_render_3d_texture(self._texture_combo.currentData()))
        layout.addWidget(self._texture_combo)
        layout.addWidget(QLabel(tr("settings.fps")))
        self._fps_combo = NoWheelComboBox()
        for fps in FPS_CHOICES:
            self._fps_combo.addItem(tr("settings.fps_value", fps=fps) if fps else tr("settings.fps_screen"), fps)
        self._fps_combo.setCurrentIndex(max(0, self._fps_combo.findData(s.get("fps_limit"))))
        self._fps_combo.setToolTip(tr("settings.fps_tip"))
        self._fps_combo.currentIndexChanged.connect(
            lambda _i: pet.change_frame_rate(fps=self._fps_combo.currentData()))
        layout.addWidget(self._fps_combo)
        self._vsync_check = QCheckBox(tr("settings.vsync"))
        self._vsync_check.setChecked(s.get("vsync"))
        self._vsync_check.setToolTip(tr("settings.vsync_tip"))
        self._vsync_check.toggled.connect(lambda on: pet.change_frame_rate(vsync=on))
        layout.addWidget(self._vsync_check)
        layout.addWidget(QLabel(tr("settings.character")))
        self._character_combo = NoWheelComboBox()
        for character in pet.mods.characters():
            self._character_combo.addItem(character.name, character.id)
            self._character_combo.setItemData(self._character_combo.count() - 1,
                                              tr("settings.character_item_tip", description=character.description,
                                                 mod=character.mod).strip(),
                                              Qt.ItemDataRole.ToolTipRole)
        chosen = pet.mods.character(s.get("character"))
        self._character_combo.setCurrentIndex(max(0, self._character_combo.findData(chosen.id if chosen else "")))
        self._character_combo.setToolTip(tr("settings.character_tip"))
        self._character_combo.currentIndexChanged.connect(
            lambda _i: pet.change_character(self._character_combo.currentData()))
        layout.addWidget(self._character_combo)
        layout.addWidget(QLabel(tr("settings.monitor")))
        self._monitor_combo = NoWheelComboBox()
        self._monitor_combo.setToolTip(tr("settings.monitor_tip"))
        self._monitor_combo.currentIndexChanged.connect(self._on_monitor_changed)
        layout.addWidget(self._monitor_combo)
        self._monitor_hint = QLabel("")
        self._monitor_hint.setWordWrap(True)
        self._monitor_hint.setStyleSheet("color: #999; font-size: 11px;")
        layout.addWidget(self._monitor_hint)
        self._stage_w_title = QLabel(tr("settings.stage_width"))
        layout.addWidget(self._stage_w_title)
        self._stage_w_slider = self._add_slider(layout, 400, 2560, s.get("stage_width"),
                                                 lambda v: pet.change_stage_size(width=v))
        self._stage_h_title = QLabel(tr("settings.stage_height"))
        layout.addWidget(self._stage_h_title)
        self._stage_h_slider = self._add_slider(layout, 350, 1440, s.get("stage_height"),
                                                 lambda v: pet.change_stage_size(height=v))
        self.refresh_monitors()

        # --- Verhalten ---
        layout.addWidget(_section_label(tr("settings.section.behavior")))
        self._chatter_check = QCheckBox(tr("settings.chatter"))
        self._chatter_check.setToolTip(tr("settings.chatter_tip"))
        self._chatter_check.setChecked(s.get("idle_chatter"))
        self._chatter_check.toggled.connect(pet.change_idle_chatter)
        layout.addWidget(self._chatter_check)
        self._dance_check = QCheckBox(tr("settings.dance"))
        self._dance_check.setToolTip(tr("settings.dance_tip"))
        self._dance_check.setChecked(s.get("dance_to_music"))
        self._dance_check.toggled.connect(pet.change_dance_to_music)
        layout.addWidget(self._dance_check)
        self._any_sound_check = QCheckBox(tr("settings.dance_any"))
        self._any_sound_check.setToolTip(tr("settings.dance_any_tip"))
        self._any_sound_check.setChecked(s.get("dance_to_any_sound"))
        self._any_sound_check.setEnabled(s.get("dance_to_music"))
        self._any_sound_check.toggled.connect(pet.change_dance_to_any_sound)
        self._dance_check.toggled.connect(self._any_sound_check.setEnabled)
        layout.addWidget(self._any_sound_check)
        self._needs_pause_check = QCheckBox(tr("settings.needs_pause"))
        self._needs_pause_check.setChecked(not s.get("needs_enabled"))
        self._needs_pause_check.setToolTip(tr("settings.needs_pause_tip"))
        self._needs_pause_check.toggled.connect(pet.change_needs_paused)
        layout.addWidget(self._needs_pause_check)
        self._autostart_check = QCheckBox(tr("settings.autostart"))
        try:
            self._autostart_check.setChecked(autostart.is_enabled())
        except ConfigurationSaveError as error:
            report_error(error)
            self._autostart_check.setEnabled(False)
        self._autostart_check.setToolTip(tr("settings.autostart_tip"))
        self._autostart_check.toggled.connect(self._on_autostart_toggled)
        layout.addWidget(self._autostart_check)
        layout.addWidget(QLabel(tr("settings.bubble_seconds")))
        self._bubble_slider = self._add_slider(layout, 2, 15, int(s.get("bubble_seconds")),
                                                lambda v: pet.change_bubble_seconds(float(v)))
        layout.addStretch(1)

        layout = _add_tab(tabs, tr("settings.tab.voice"))
        self._voice_output_check = QCheckBox(tr("settings.voice_output"))
        self._voice_output_check.setToolTip(tr("settings.voice_output_tip"))
        self._voice_output_check.toggled.connect(pet.change_voice_output)
        layout.addWidget(self._voice_output_check)
        self._voice_input_check = QCheckBox(tr("settings.voice_input"))
        self._voice_input_check.setToolTip(tr("settings.voice_input_tip"))
        self._voice_input_check.toggled.connect(pet.change_voice_input)
        layout.addWidget(self._voice_input_check)
        self.sync_voice_switches()
        layout.addWidget(QLabel(tr("settings.volume")))
        self._volume_slider = self._add_slider(layout, 0, 100, int(s.get("voice_volume") * 100),
                                                lambda v: pet.change_voice_volume(v / 100.0))
        layout.addWidget(_hint_label(tr("settings.voice_hint")))
        mic_btn = QPushButton(tr("settings.mic_calibrate"))
        mic_btn.clicked.connect(pet.open_mic_calibration)
        layout.addWidget(mic_btn)
        layout.addStretch(1)

        layout = _add_tab(tabs, tr("settings.tab.brain"))
        layout.addWidget(QLabel(tr("settings.provider")))
        self._provider_combo = NoWheelComboBox()
        current_provider = pet.brain_provider()
        for value in brain.provider_ids():
            plugin = brain.PLUGINS.get(value)
            label = plugin.label if plugin is not None and plugin.label else tr(f"settings.provider.{value}")
            self._provider_combo.addItem(label, value)
        self._provider_combo.setCurrentIndex(max(0, self._provider_combo.findData(current_provider)))
        self._provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        layout.addWidget(self._provider_combo)

        # Modell-Auswahl: Ollama/LM Studio -> Liste der lokalen Modelle (plus "laden").
        # OpenRouter -> Feld mit Suchliste, eintippen geht auch; gilt ab der naechsten Antwort.
        model_row = QHBoxLayout()
        self._model_combo = NoWheelComboBox()
        self._model_combo.setMinimumContentsLength(24)
        self._model_combo.currentIndexChanged.connect(self._on_model_changed)
        self._model_edit_connected = None
        model_row.addWidget(self._model_combo)
        self._model_refresh_btn = QPushButton(tr("settings.model_refresh"))
        self._model_refresh_btn.setToolTip(tr("settings.model_refresh_tip"))
        self._model_refresh_btn.clicked.connect(self._refresh_models)
        model_row.addWidget(self._model_refresh_btn)
        layout.addLayout(model_row)

        self._model_load_btn = QPushButton(tr("settings.model_load"))
        self._model_load_btn.setToolTip(tr("settings.model_load_tip"))
        self._model_load_btn.clicked.connect(self._on_load_model_clicked)
        layout.addWidget(self._model_load_btn)
        self._model_status_label = QLabel("")
        self._model_status_label.setStyleSheet("color: #999; font-size: 11px;")
        layout.addWidget(self._model_status_label)

        self._model_hint_label = _hint_label(tr("settings.model_hint"))
        layout.addWidget(self._model_hint_label)
        self._provider_hint = _hint_label("")
        layout.addWidget(self._provider_hint)

        # API-Schluessel (nur Provider, die einen brauchen). Wird nie angezeigt, nur ersetzt oder entfernt.
        self._key_widget = QWidget()
        key_layout = QVBoxLayout(self._key_widget)
        key_layout.setContentsMargins(0, 0, 0, 0)
        key_layout.addWidget(_section_label(tr("settings.section.api_key")))
        key_row = QHBoxLayout()
        self._key_edit = QLineEdit()
        self._key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._key_edit.setPlaceholderText(tr("settings.api_key_placeholder"))
        self._key_edit.returnPressed.connect(self._on_key_saved)
        key_row.addWidget(self._key_edit, 1)
        self._key_save_btn = QPushButton(tr("settings.api_key_save"))
        self._key_save_btn.clicked.connect(self._on_key_saved)
        key_row.addWidget(self._key_save_btn)
        self._key_clear_btn = QPushButton(tr("settings.api_key_clear"))
        self._key_clear_btn.clicked.connect(self._on_key_cleared)
        key_row.addWidget(self._key_clear_btn)
        key_layout.addLayout(key_row)
        self._key_status = _hint_label("")
        key_layout.addWidget(self._key_status)
        key_layout.addWidget(_hint_label(tr("settings.api_key_hint")))
        layout.addWidget(self._key_widget)

        # Modell testen + Kosten
        self._check_widget = QWidget()
        check_layout = QVBoxLayout(self._check_widget)
        check_layout.setContentsMargins(0, 0, 0, 0)
        check_row = QHBoxLayout()
        self._check_btn = QPushButton(tr("settings.model_test"))
        self._check_btn.setToolTip(tr("settings.model_test_tip"))
        self._check_btn.clicked.connect(self._start_model_check)
        check_row.addWidget(self._check_btn)
        check_row.addStretch(1)
        check_layout.addLayout(check_row)
        self._check_status = _hint_label("")
        check_layout.addWidget(self._check_status)
        self._price_label = _hint_label("")
        check_layout.addWidget(self._price_label)
        layout.addWidget(self._check_widget)

        # Eigene Bedienelemente eines Plugin-Providers (z. B. Login), je Provider einmal gebaut.
        self._plugin_widgets = {}
        self._plugin_box = QVBoxLayout()
        layout.addLayout(self._plugin_box)

        self._update_model_row(current_provider)

        layout.addWidget(_section_label(tr("settings.section.persona")))
        layout.addWidget(_hint_label(tr("settings.persona_hint")))
        self._persona_edit = QPlainTextEdit()
        self._persona_edit.setPlaceholderText(brain.default_persona())
        self._persona_edit.setPlainText(s.get("persona_prompt"))
        self._persona_edit.setMinimumHeight(140)
        self._persona_edit.setStyleSheet("background:#1e1e1e; border:1px solid #444;")
        layout.addWidget(self._persona_edit)
        persona_row = QHBoxLayout()
        save_persona = QPushButton(tr("settings.persona_save"))
        save_persona.clicked.connect(self._on_persona_saved)
        persona_row.addWidget(save_persona)
        reset_persona = QPushButton(tr("settings.persona_reset"))
        reset_persona.clicked.connect(self._on_persona_reset)
        persona_row.addWidget(reset_persona)
        persona_row.addStretch(1)
        layout.addLayout(persona_row)
        self._persona_status = _hint_label("")
        layout.addWidget(self._persona_status)
        layout.addStretch(1)

        layout = _add_tab(tabs, tr("settings.tab.omni"))
        omni_available = getattr(pet, "omni_service", None) is not None
        if not omni_available:
            layout.addWidget(_hint_label(tr("settings.omni.missing")))
        else:
            self._omni_check = QCheckBox(tr("settings.omni.enable"))
            self._omni_check.setChecked(s.get("omni_enabled"))
            self._omni_check.toggled.connect(self._on_omni_toggled)
            layout.addWidget(self._omni_check)
            self._omni_status_label = QLabel()
            self._omni_status_label.setStyleSheet("color: #aaa;")
            layout.addWidget(self._omni_status_label)

            layout.addWidget(_hint_label(tr("settings.omni.hint")))

            self._omni_vision_check = QCheckBox(tr("settings.omni.vision"))
            self._omni_vision_check.setChecked(s.get("omni_vision_enabled"))
            self._omni_vision_check.toggled.connect(pet.change_omni_vision_enabled)
            layout.addWidget(self._omni_vision_check)

            layout.addWidget(QLabel(tr("settings.omni.backend")))
            self._omni_backend_combo = NoWheelComboBox()
            current_backend = s.get("omni_vlm_backend")
            for label, value in self.VLM_BACKEND_LABELS:
                self._omni_backend_combo.addItem(tr(label), value)
            bidx = next((i for i, (_, v) in enumerate(self.VLM_BACKEND_LABELS)
                        if v == current_backend), 0)
            self._omni_backend_combo.setCurrentIndex(bidx)
            self._omni_backend_combo.currentIndexChanged.connect(self._on_omni_backend_changed)
            layout.addWidget(self._omni_backend_combo)

            layout.addWidget(QLabel(tr("settings.omni.lang")))
            self._omni_lang_combo = NoWheelComboBox()
            current_lang = s.get("omni_lang")
            for label, value in self.OMNI_LANG_LABELS:
                self._omni_lang_combo.addItem(tr(label), value)
            lidx = next((i for i, (_, v) in enumerate(self.OMNI_LANG_LABELS)
                        if v == current_lang), 0)
            self._omni_lang_combo.setCurrentIndex(lidx)
            self._omni_lang_combo.currentIndexChanged.connect(self._on_omni_lang_changed)
            layout.addWidget(self._omni_lang_combo)

            layout.addWidget(QLabel(tr("settings.omni.ocr")))
            self._ocr_combo = NoWheelComboBox()
            for value in ("v5", "v6"):
                self._ocr_combo.addItem(tr(f"settings.omni.ocr_{value}"), value)
            self._ocr_combo.setCurrentIndex(max(0, self._ocr_combo.findData(s.get("ocr_model"))))
            self._ocr_combo.setToolTip(tr("settings.omni.ocr_tip"))
            self._ocr_combo.currentIndexChanged.connect(
                lambda _i: pet.change_ocr_model(self._ocr_combo.currentData()))
            layout.addWidget(self._ocr_combo)

            # --- Guardrails: was Omni NICHT sehen darf, wenn's live geht ---
            layout.addWidget(_section_label(tr("settings.omni.guardrails")))
            layout.addWidget(_hint_label(tr("settings.omni.guard_hint")))

            self._stream_mode_check = QCheckBox(tr("settings.omni.stream_mode"))
            self._stream_mode_check.setChecked(s.get("omni_stream_mode"))
            self._stream_mode_check.toggled.connect(pet.change_omni_stream_mode)
            layout.addWidget(self._stream_mode_check)

            self._auto_obs_check = QCheckBox(tr("settings.omni.auto_obs"))
            self._auto_obs_check.setChecked(s.get("omni_auto_detect_obs"))
            self._auto_obs_check.toggled.connect(pet.change_omni_auto_detect_obs)
            layout.addWidget(self._auto_obs_check)

            layout.addWidget(QLabel(tr("settings.omni.blocklist")))
            self._blocklist_edit = QLineEdit(", ".join(s.get("omni_stream_blocklist") or []))
            self._blocklist_edit.setToolTip(tr("settings.omni.blocklist_tip"))
            self._blocklist_edit.editingFinished.connect(self._on_blocklist_changed)
            layout.addWidget(self._blocklist_edit)

        layout.addStretch(1)

        layout = _add_tab(tabs, tr("settings.tab.mods"))
        self._build_mods_tab(layout, pet)
        layout.addStretch(1)
        bottom = QHBoxLayout()
        close_btn = QPushButton(tr("common.close"))
        close_btn.clicked.connect(self.close)
        bottom.addWidget(close_btn)
        bottom.addStretch(1)
        bottom.addWidget(version_label(self))      # Version + Build-Hash unten rechts
        outer_layout.addLayout(bottom)

    def _build_general_tab(self, layout, pet):
        """Sprache, Debug-Modus, freiwillige Diagnose-Daten, Über."""
        s = pet.settings
        layout.addWidget(QLabel(tr("settings.language")))
        self._language_combo = NoWheelComboBox()
        auto = ui_text.resolve_language("auto", pet.mods.languages())
        self._language_combo.addItem(tr("settings.language_auto", language=LANGUAGE_NAMES.get(auto, auto)), "auto")
        for code in pet.mods.languages() or ["en"]:
            self._language_combo.addItem(LANGUAGE_NAMES.get(code, code), code)
        self._language_combo.setCurrentIndex(max(0, self._language_combo.findData(s.get("ui_language"))))
        self._language_combo.currentIndexChanged.connect(
            lambda _i: self._on_language_changed(self._language_combo.currentData()))
        layout.addWidget(self._language_combo)
        self._language_hint = _hint_label(tr("settings.language_hint"))
        layout.addWidget(self._language_hint)

        layout.addWidget(_section_label(tr("settings.section.debug")))
        self._debug_check = QCheckBox(tr("settings.debug"))
        self._debug_check.setChecked(pet.show_debug)
        self._debug_check.setToolTip(tr("settings.debug_tip"))
        self._debug_check.toggled.connect(pet.set_debug)
        layout.addWidget(self._debug_check)

        layout.addWidget(_section_label(tr("settings.section.analytics")))
        self._analytics_check = QCheckBox(tr("settings.analytics"))
        self._analytics_check.setChecked(s.get("analytics_opt_in"))
        self._analytics_check.toggled.connect(self._on_analytics_toggled)
        layout.addWidget(self._analytics_check)
        layout.addWidget(_hint_label(tr("settings.analytics_hint")))
        self._analytics_status = _hint_label("")
        layout.addWidget(self._analytics_status)
        self._show_analytics_status(analytics.status())

        layout.addWidget(_section_label(tr("settings.section.about")))
        about_btn = QPushButton(tr("settings.about"))
        about_btn.clicked.connect(pet.open_about)
        layout.addWidget(about_btn)
        layout.addStretch(1)

    def _on_name_changed(self):
        name = self.pet.change_name(self._name_edit.text())
        if self._name_edit.text() != name:
            self._name_edit.setText(name)

    def _on_language_changed(self, lang):
        if lang:
            self.pet.change_ui_language(lang)
            self._language_hint.setText(tr("settings.language_hint"))

    def _on_analytics_toggled(self, checked):
        self._show_analytics_status(self.pet.change_analytics(checked))

    def _show_analytics_status(self, status):
        self._analytics_status.setText(tr(f"settings.analytics_status.{status}"))

    def busy(self):
        """Wird gerade ein Modell geladen oder getestet? Dann nicht neu aufbauen (Sprachwechsel wartet). Eine reine
        Modell-Suche darf verfallen: ihr Thread schreibt nur in seine Queue, das neue Fenster sucht selbst neu."""
        loading = self._model_job is not None and self._model_job[1] is not None
        return loading or self._check_job is not None

    def current_tab(self):
        return self._tabs.currentIndex()

    def set_current_tab(self, index):
        if 0 <= index < self._tabs.count():
            self._tabs.setCurrentIndex(index)

    def sync_debug(self, enabled):
        self._debug_check.blockSignals(True)
        self._debug_check.setChecked(enabled)
        self._debug_check.blockSignals(False)

    def _on_persona_saved(self):
        self.pet.change_persona_prompt(self._persona_edit.toPlainText())
        self._persona_status.setText(tr("settings.persona_saved" if self.pet.settings.get("persona_prompt")
                                        else "settings.persona_default"))

    def _on_persona_reset(self):
        self._persona_edit.setPlainText("")
        self._on_persona_saved()

    def _build_mods_tab(self, layout, pet):
        """Liste der Mods (Ordner mods/): an/aus wirkt nach Neustart, Fehler stehen direkt dabei."""
        layout.addWidget(_hint_label(tr("settings.mods.hint")))
        disabled = set(pet.settings.get("mods_disabled"))
        for mod in pet.mods.mods:
            title = f"{mod.name or mod.folder}  {mod.version}".strip()
            check = QCheckBox(title)
            check.setChecked(mod.state == "active" or (mod.state == "error" and mod.id not in disabled))
            check.setEnabled(bool(mod.id) and mod.id != mod_loader.CORE_ID)
            if mod.id == mod_loader.CORE_ID:
                check.setToolTip(tr("settings.mods.core_tip"))
            elif mod.id:
                check.toggled.connect(lambda on, mod_id=mod.id: pet.set_mod_enabled(mod_id, on))
            layout.addWidget(check)
            lines = [t for t in (mod.author and tr("settings.mods.by", author=mod.author), mod.description) if t]
            if mod.state == "error":
                lines.append(tr("settings.mods.error", error=mod.error))
            if lines:
                info = QLabel("\n".join(lines))
                info.setWordWrap(True)
                color = "#ff7b7b" if mod.state == "error" else "#999"
                info.setStyleSheet(f"color: {color}; font-size: 11px; margin-left: 22px;")
                layout.addWidget(info)

    def _add_slider(self, layout, lo, hi, value, on_change):
        row = QHBoxLayout()
        slider = NoWheelSlider(Qt.Horizontal)
        slider.setRange(lo, hi)
        slider.setValue(value)
        value_label = QLabel(str(value))
        value_label.setFixedWidth(36)
        slider.value_label = value_label

        def _changed(v):
            value_label.setText(str(v))
            on_change(v)

        slider.valueChanged.connect(_changed)
        row.addWidget(slider)
        row.addWidget(value_label)
        layout.addLayout(row)
        return slider

    def _on_autostart_toggled(self, checked):
        if not self.pet.change_autostart(checked):
            self._autostart_check.blockSignals(True)
            self._autostart_check.setChecked(not checked)
            self._autostart_check.blockSignals(False)

    def sync_stage_size(self, width, height):
        """Regler nachziehen, wenn die Buehne von selbst gewachsen ist (Finja groesser als Buehne)."""
        # Ohne blockSignals, damit die Zahl neben dem Regler mitlaeuft; change_stage_size
        # erkennt die unveraenderte Groesse und tut dann nichts.
        for slider, value in ((self._stage_w_slider, width), (self._stage_h_slider, height)):
            slider.setValue(value)

    def refresh_monitors(self):
        """Bildschirmliste neu aufbauen (Bildschirme koennen kommen und gehen)."""
        chosen = self.pet.settings.get("monitor")
        combo = self._monitor_combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(tr("settings.monitor_free"), "")
        combo.addItem(tr("settings.monitor_primary"), screen_binding.PRIMARY)
        for index, screen in enumerate(QGuiApplication.screens()):
            combo.addItem(screen_binding.describe(screen, index), screen.name())
        current = combo.findData(chosen)
        if current < 0:
            combo.addItem(tr("settings.monitor_missing"), chosen)
            current = combo.count() - 1
        combo.setCurrentIndex(current)
        combo.blockSignals(False)
        self._update_monitor_state()

    def _on_monitor_changed(self, _index):
        self.pet.change_monitor(self._monitor_combo.currentData())
        self._update_monitor_state()

    def _update_monitor_state(self):
        screen = self.pet.monitor_screen()
        bound = screen is not None
        for widget in (self._stage_w_title, self._stage_w_slider, self._stage_w_slider.value_label,
                       self._stage_h_title, self._stage_h_slider, self._stage_h_slider.value_label):
            widget.setEnabled(not bound)
        if not bound:
            self._monitor_hint.setText("")
            self._monitor_hint.hide()
            return
        area = screen.availableGeometry()
        factor = screen_binding.size_factor(screen)
        self._monitor_hint.setText(tr("settings.monitor_bound", width=area.width(), height=area.height(),
                                      factor=f"{factor:.2f}"))
        self._monitor_hint.show()

    def sync_scale(self, scale):
        """Groessenregler nachziehen, ohne erneut change_scale auszuloesen."""
        value = int(round(scale * 100))
        self._scale_slider.blockSignals(True)
        self._scale_slider.setValue(value)
        self._scale_slider.blockSignals(False)
        self._scale_slider.value_label.setText(str(self._scale_slider.value()))

    def sync_voice_switches(self):
        for check, key in ((self._voice_output_check, "voice_output_enabled"),
                           (self._voice_input_check, "voice_input_enabled")):
            check.blockSignals(True)
            check.setChecked(self.pet.settings.get(key))
            check.blockSignals(False)

    def _on_streamer_toggled(self, checked):
        if checked:
            self.pet.enable_streamer_mode()
        else:
            self.pet.reset_background_color()

    def _on_provider_changed(self, index):
        value = self._provider_combo.itemData(index)
        self.pet.change_brain_provider(value)
        self._update_model_row(value)

    def _update_model_row(self, provider):
        is_local = provider in brain.LOCAL_MODEL_PROVIDERS
        switchable = provider in brain.SWITCHABLE_MODEL_PROVIDERS
        self._set_model_typing(switchable and not is_local)
        self._model_combo.clear()
        self._model_combo.setVisible(switchable)
        self._model_refresh_btn.setVisible(switchable)
        self._model_load_btn.setVisible(is_local)
        self._model_status_label.setVisible(switchable)
        self._model_status_label.setText("")
        self._model_hint_label.setVisible(switchable and not is_local)
        public = provider not in brain.PLUGINS
        self._provider_hint.setText(tr(f"settings.provider_hint.{provider}") if public else "")
        self._provider_hint.setVisible(public)
        self._key_widget.setVisible(bool(brain.api_key_name(provider)))
        self._show_key_status(provider)
        plugin = brain.PLUGINS.get(provider)
        self._check_widget.setVisible(provider in brain.PROVIDERS and (plugin is None or plugin.endpoint is not None))
        self._check_status.setText("")
        self._show_price()
        self._show_plugin_widget(provider)
        if switchable:
            self._refresh_models()

    def _show_plugin_widget(self, provider):
        plugin = brain.PLUGINS.get(provider)
        if plugin is not None and provider not in self._plugin_widgets:
            widget = plugin.settings_widget(self)
            if widget is not None:
                self._plugin_box.addWidget(widget)
            self._plugin_widgets[provider] = widget
        for key, widget in self._plugin_widgets.items():
            if widget is not None:
                widget.setVisible(key == provider)

    def _on_load_model_clicked(self):
        provider = self.pet.settings.get("brain_provider")
        model = self._model_combo.currentData()
        if model:
            self._start_model_job(provider, model)

    def _set_model_typing(self, typing):
        """Cloud-Provider: Modell frei eintippen (mit Suche in der Liste). Lokal: nur auswaehlen."""
        combo = self._model_combo
        combo.setEditable(typing)
        if not typing:
            return
        combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        completer = combo.completer()
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        edit = combo.lineEdit()
        if self._model_edit_connected is not edit:
            edit.editingFinished.connect(self._on_model_typed)
            self._model_edit_connected = edit

    def _on_model_typed(self):
        provider = self.pet.settings.get("brain_provider")
        typed = self._model_combo.currentText().strip()
        if provider in brain.SWITCHABLE_MODEL_PROVIDERS and typed != self.pet.settings.model_for(provider):
            self.pet.change_provider_model(provider, typed)
            self._model_status_label.setText(tr("settings.model_next", model=typed) if typed
                                             else tr("settings.model_default"))
            self._check_status.setText("")
            self._show_price()

    def _refresh_models(self):
        provider = self.pet.settings.get("brain_provider")
        if provider in brain.SWITCHABLE_MODEL_PROVIDERS:
            self._start_model_job(provider)

    def _start_model_job(self, provider, model=None):
        if self._model_job is not None:
            return
        self._model_job = (provider, model)
        self._model_status_label.setText(tr("settings.model_loading", model=model) if model
                                         else tr("settings.model_searching"))
        for control in (self._provider_combo, self._model_combo,
                        self._model_refresh_btn, self._model_load_btn):
            control.setEnabled(False)
        try:
            Thread(target=_run_model_job, args=(self._model_results, provider, model),
                   name="vpet-model-job", daemon=True).start()
        except RuntimeError as cause:
            error = ModelManagementError("Modell-Worker konnte nicht starten.", cause=cause)
            report_error(error)
            self._model_results.put((None, error))
        self._model_poll.start()

    def _finish_model_job(self):
        try:
            models, error = self._model_results.get_nowait()
        except Empty:
            return
        self._model_poll.stop()
        provider, model = self._model_job
        self._model_job = None
        if model is None and provider != self.pet.settings.get("brain_provider"):
            # Waehrend die Liste lud, wurde der Provider gewechselt: Liste des neuen Providers holen.
            self._provider_combo.setEnabled(True)
            self._refresh_models()
            return
        if model is None:
            self._populate_models(provider, models or [])
        if error is not None:
            self._model_status_label.setText(f"{error} ({error.code})")
        elif model is not None:
            self._model_status_label.setText(tr("settings.model_loaded", model=model))
        else:
            self._model_status_label.setText("" if models else tr("settings.model_none"))
        self._provider_combo.setEnabled(True)
        self._model_refresh_btn.setEnabled(True)
        self._model_combo.setEnabled(self._model_combo.isEditable() or self._model_combo.count() > 0)
        self._model_load_btn.setEnabled(self._model_combo.currentData() is not None)

    def _populate_models(self, provider, models):
        self._model_combo.blockSignals(True)
        self._model_combo.clear()
        current = self.pet.settings.model_for(provider) or brain.default_model(provider)
        for model in models:
            self._model_combo.addItem(model, model)
        self._model_combo.setCurrentIndex(self._model_combo.findData(current))
        if self._model_combo.isEditable():
            self._model_combo.setEditText(current)  # auch ein eingetipptes Modell, das nicht in der Liste steht
        self._model_combo.blockSignals(False)
        self._show_price()

    def _on_model_changed(self, index):
        model = self._model_combo.itemData(index) if index >= 0 else None
        self._model_load_btn.setEnabled(model is not None)
        if model is not None:
            provider = self.pet.settings.get("brain_provider")
            self.pet.change_provider_model(provider, model)
            if provider not in brain.LOCAL_MODEL_PROVIDERS:
                self._model_status_label.setText(tr("settings.model_next", model=model))
            self._check_status.setText("")
            self._show_price()

    def _current_model(self):
        provider = self.pet.settings.get("brain_provider")
        return provider, self.pet.settings.model_for(provider) or brain.default_model(provider)

    # --- API-Schluessel ---
    def _show_key_status(self, provider, failed=False):
        name = brain.api_key_name(provider)
        if not name:
            return
        can_store = secrets_store.available()
        for control in (self._key_edit, self._key_save_btn):
            control.setEnabled(can_store)
        source = secrets_store.source(name)
        # crypto-contract: allow CC-CMP-001 vergleicht die Herkunft (Name des Speichers), kein Geheimnis
        self._key_clear_btn.setEnabled(can_store and source == secrets_store.SOURCE_STORE)
        if failed:
            self._key_status.setText(tr("settings.api_key_status.failed"))
        # crypto-contract: allow CC-CMP-001 vergleicht die Herkunft (Name des Speichers), kein Geheimnis
        elif not can_store and source == secrets_store.SOURCE_NONE:
            self._key_status.setText(tr("settings.api_key_unavailable"))
        else:
            self._key_status.setText(tr(f"settings.api_key_status.{source}"))

    def _on_key_saved(self):
        provider = self.pet.settings.get("brain_provider")
        name = brain.api_key_name(provider)
        value = self._key_edit.text().strip()
        if not name or not value:
            return
        ok = secrets_store.save(name, value)
        self._key_edit.clear()
        self._show_key_status(provider, failed=not ok)
        if ok:
            self._start_model_check()

    def _on_key_cleared(self):
        provider = self.pet.settings.get("brain_provider")
        name = brain.api_key_name(provider)
        if name:
            ok = secrets_store.save(name, "")
            self._show_key_status(provider, failed=not ok)
            self._check_status.setText("")

    # --- Modell-Test und Kosten ---
    def _show_price(self):
        provider, model = self._current_model()
        price = brain.model_price(provider, model)
        if provider in brain.LOCAL_MODEL_PROVIDERS:
            text = tr("settings.price.local")
        elif price is None:
            text = tr("settings.price.unknown")
        elif price == (0.0, 0.0):
            text = tr("settings.price.free")
        else:
            text = tr("settings.price.known", price_in=_money(price[0]), price_out=_money(price[1]),
                      reply=_money(brain.reply_cost(price)))
        self._price_label.setText(text)

    def _start_model_check(self):
        if self._check_job is not None:
            return
        provider, model = self._current_model()
        self._check_job = (provider, model)
        self._check_btn.setEnabled(False)
        self._check_status.setStyleSheet("color: #999; font-size: 11px;")
        self._check_status.setText(tr("settings.model_testing", model=model))
        try:
            Thread(target=_run_model_check, args=(self._check_results, provider, model),
                   name="vpet-model-check", daemon=True).start()
        except RuntimeError as cause:
            report_error(ModelManagementError("Modell-Test konnte nicht starten.", cause=cause, provider=provider))
            self._check_results.put(brain.ModelCheck(brain.STATUS_FAILED))
        self._check_poll.start()

    def _finish_model_check(self):
        try:
            result = self._check_results.get_nowait()
        except Empty:
            return
        self._check_poll.stop()
        provider, model = self._check_job
        self._check_job = None
        self._check_btn.setEnabled(True)
        if (provider, model) != self._current_model():
            self._check_status.setText("")   # inzwischen anderes Modell gewaehlt: altes Ergebnis passt nicht
            return
        text = tr(f"settings.model_status.{result.status}", model=model)
        if result.detail and not result.ok:
            text += f" ({result.detail})"
        self._check_status.setText(text)
        self._check_status.setStyleSheet("color: %s; font-size: 11px;" % ("#00ff88" if result.ok else "#ff8a65"))
        self._show_price()

    def _on_omni_toggled(self, checked):
        self.pet.change_omni_enabled(checked)
        self._refresh_omni_status()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_monitors()
        self.sync_voice_switches()
        self._refresh_omni_status()

    def hideEvent(self, event):
        self._omni_status_poll.stop()
        super().hideEvent(event)

    def _refresh_omni_status(self):
        if self._omni_status_label is None:
            return
        status = self.pet.omni_service.status()
        if status == "stopped":
            text = tr("settings.omni.status.stopped" if self._omni_check.isChecked()
                      else "settings.omni.status.off")
        else:
            text = tr(f"settings.omni.status.{status}")
        self._omni_status_label.setText(text)
        if status in ("starting", "stopping", "restarting") and self.isVisible():
            if not self._omni_status_poll.isActive():
                self._omni_status_poll.start()
        else:
            self._omni_status_poll.stop()

    def _on_omni_backend_changed(self, index):
        _, value = self.VLM_BACKEND_LABELS[index]
        self.pet.change_omni_vlm_backend(value)

    def _on_omni_lang_changed(self, index):
        _, value = self.OMNI_LANG_LABELS[index]
        self.pet.change_omni_lang(value)

    def _on_blocklist_changed(self):
        keywords = [w.strip() for w in self._blocklist_edit.text().split(",") if w.strip()]
        self.pet.change_omni_blocklist(keywords)
