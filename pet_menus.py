"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  pet_menus
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Shop and activity dialogs for Finja.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Shop and activity dialogs for Finja.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import time

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QHeaderView, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout,
)

from pet_stats import FOODS, WORKS
from shop_icons import ShopIcons
from ui_text import tr

SHOP_ICON_PX = 48            # Anzeige-Groesse der Artikelbilder (gezeichnet wird groesser, siehe shop_icons)


TABLE_STYLE = """
QDialog { background: #272a2f; color: #ebedf0; font-family: "Segoe UI"; }
QLabel { color: #ebedf0; }
QLabel[summary="true"] { font-size: 15px; font-weight: bold; }
QTableWidget {
    background: #2b2e34;
    alternate-background-color: #33373e;
    color: #ebedf0;
    border: 1px solid #494e56;
    selection-background-color: #3a526a;
    selection-color: #fff;
}
QHeaderView::section {
    background: #3b4048;
    color: #fff;
    border: none;
    padding: 8px;
    font-weight: bold;
}
QTableWidget::item { padding: 5px 8px; }
QPushButton {
    background: #3a526a;
    color: #fff;
    border: 1px solid #57728e;
    border-radius: 4px;
    padding: 2px 9px;
    margin: 3px 6px;
}
QPushButton:hover { background: #466683; }
QPushButton:focus { border-color: #c4e0ff; }
QPushButton:disabled { background: #363b42; color: #b7bfca; border-color: #515964; }
"""


def _create_table(headers, row_count, flexible_column):
    table = QTableWidget(row_count, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.verticalHeader().hide()
    table.verticalHeader().setMinimumSectionSize(41)
    table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    header = table.horizontalHeader()
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    header.setSectionResizeMode(flexible_column, QHeaderView.ResizeMode.Stretch)
    header.setSectionResizeMode(len(headers) - 1, QHeaderView.ResizeMode.Fixed)
    header.resizeSection(len(headers) - 1, 120)
    return table


class FoodMenu(QDialog):
    STAT_KEYS = ("food", "drink", "feeling", "strength", "health", "exp", "likability")   # Text: stat.<key>

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self.setWindowTitle(tr("shop.title"))
        self.setStyleSheet(TABLE_STYLE)
        self.resize(800, 560)

        layout = QVBoxLayout(self)
        self.balance = QLabel()
        self.balance.setProperty("summary", True)
        self.needs = QLabel()
        self.needs.setWordWrap(True)
        layout.addWidget(self.balance)
        layout.addWidget(self.needs)

        self.table = _create_table(
            tuple(tr(k) for k in ("shop.col.item", "shop.col.effect", "shop.col.price", "shop.col.action")),
            len(FOODS), flexible_column=1,
        )
        self.table.setAccessibleName(tr("shop.table"))
        self.table.setIconSize(QSize(SHOP_ICON_PX, SHOP_ICON_PX))
        self.table.verticalHeader().setMinimumSectionSize(SHOP_ICON_PX + 8)
        icons = getattr(pet, "shop_icons", None) or ShopIcons(pet.mods.props())   # meist beim Laden vorbereitet
        self._rows = []
        for row, food in enumerate(FOODS):
            name = food["name"]
            effect = QTableWidgetItem()
            price = QTableWidgetItem(tr("shop.price", price=food['price']))
            price.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, 0, QTableWidgetItem(QIcon(icons.pixmap(food)), name))
            self.table.setItem(row, 1, effect)
            self.table.setItem(row, 2, price)
            button = QPushButton(tr("shop.buy"))
            button.setAccessibleName(tr("shop.buy_named", name=name, price=food['price']))
            button.clicked.connect(lambda checked=False, item=food: self._buy(item))
            self.table.setCellWidget(row, 3, button)
            self._rows.append((food, effect, button))
        layout.addWidget(self.table, 1)

        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        self.feedback.hide()
        layout.addWidget(self.feedback)

    def refresh(self):
        stats = self.pet.stats
        self.balance.setText(tr("shop.balance", money=f"{stats.money:.0f}"))
        self.needs.setText(tr("shop.needs", food=f"{stats.food:.0f}", drink=f"{stats.drink:.0f}",
                              feeling=f"{stats.feeling:.0f}"))
        now = time.time()
        for food, effects, button in self._rows:
            preference = stats.food_preference(food, now)
            values = [f"{tr('stat.' + key)} {food[key] * preference:+.1f}".removesuffix(".0")
                      for key in self.STAT_KEYS if food.get(key)]
            effects.setText("  ·  ".join(values))
            effects.setToolTip(tr("shop.freshness", percent=f"{preference:.0%}"))
            can_afford = stats.money >= food["price"]
            button.setEnabled(can_afford)
            button.setToolTip("" if can_afford else tr("shop.no_money"))

    def _buy(self, food):
        info = self.pet.buy_food_action(food)
        self.feedback.setText(tr("shop.eaten", name=food['name']) if info else tr("shop.no_money"))
        self.feedback.show()
        self.refresh()


class WorkMenu(QDialog):
    # Texte: work.type.<Typ> und work.reward.<Typ>

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self.setWindowTitle(tr("work.title"))
        self.setStyleSheet(TABLE_STYLE)
        self.resize(810, 520)

        layout = QVBoxLayout(self)
        self.summary = QLabel()
        self.summary.setProperty("summary", True)
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)

        self.table = _create_table(
            tuple(tr(f"work.col.{k}") for k in ("name", "type", "time", "effect", "unlock", "action")),
            len(WORKS), flexible_column=3,
        )
        self.table.setAccessibleName(tr("work.table"))
        self._rows = []
        for row, work in enumerate(WORKS):
            work_type = work["type"]
            effect = tr("work.effect", reward=tr(f"work.reward.{work_type.lower()}"),
                        food=f"{work['food']:g}", drink=f"{work['drink']:g}")
            values = (work["name"], tr(f"work.type.{work_type.lower()}"), tr("work.minutes", minutes=work['time']),
                      effect, tr("work.level", level=work['level_limit']) if work["level_limit"]
                      else tr("work.unlocked"))
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(value))
            button = QPushButton()
            button.clicked.connect(lambda checked=False, item=work: self._choose(item))
            self.table.setCellWidget(row, 5, button)
            self._rows.append((work, button))
        layout.addWidget(self.table, 1)

    def refresh(self):
        stats = self.pet.stats
        summary = tr("work.summary", level=stats.level, money=f"{stats.money:.0f}")
        if stats.now_work is not None:
            summary += tr("work.running", name=stats.now_work['name'], percent=f"{stats.work_progress():.0%}")
        elif stats.cal_mode() == "Ill":
            summary += tr("work.summary_ill")
        self.summary.setText(summary)
        for work, button in self._rows:
            allowed, reason = stats.can_work(work)
            running = stats.now_work is not None and stats.now_work["name"] == work["name"]
            button.setText(tr("work.stop" if running else "work.start"))
            button.setAccessibleName(tr("work.stop_named" if running else "work.start_named", name=work['name']))
            button.setEnabled(allowed)
            hint = {
                "ill": tr("work.ill"),
                "level": tr("work.from_level", level=work['level_limit']),
            }.get(reason, "")
            button.setToolTip(hint)

    def _choose(self, work):
        self.pet.start_work(work)
        self.close()
