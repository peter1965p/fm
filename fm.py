#!/usr/bin/env python3
"""
fm.py — Dual-Pane Dateimanager mit Projekt-Scaffolder (F7)
Copyright (C) 2026 Päffgen IT | Vulkaneifel | www.paeffgen-it.de
GPL-3.0-or-later, siehe LICENSE

Neu gegenüber der letzten Version:
  - Menüleiste (Datei/Bearbeiten/Ansicht/Gehe zu/Hilfe)
  - Drag & Drop zwischen den Panes und in Unterordner, Strg+Ziehen kopiert
  - Eingebettetes Terminal (F4): echte Shell über pty.fork() + ANSI-
    Rendering über pyte, kein QProcess-Gefrickel — Farben, vim/htop/less
    und interaktive Prompts funktionieren wie in einem echten Terminal

Voraussetzung für React/Vue/Angular: Node.js + npm/npx im PATH.

Abhängigkeiten:
    pip install -r requirements.txt

Start:
    python3 fm.py [Startpfad]
"""

from __future__ import annotations

import configparser
import fcntl
import fnmatch
import grp
import json
import os
import pty
import pwd
import re
import shlex
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import termios
import zipfile
from datetime import datetime
from urllib.parse import quote as urlquote
from pathlib import Path

import psutil
import pyte
from PySide6.QtCore import (
    Property,
    QDir,
    QEasingCurve,
    QEvent,
    QItemSelectionModel,
    QMimeData,
    QMimeDatabase,
    QModelIndex,
    QObject,
    QPropertyAnimation,
    QRectF,
    QSize,
    QSocketNotifier,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QIcon,
    QImageReader,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPixmap,
    QShortcut,
)
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFileIconProvider,
    QFileSystemModel,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QStyleFactory,
    QTabBar,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolButton,
    QTreeView,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)


# --------------------------------------------------------------------------
# Design-System: dunkles, futuristisches Theme mit Cyan-Akzent. Ein
# App-weites QSS (siehe main()) deckt die meisten Standard-Widgets ab;
# die paar Stellen mit fest codierten Farben (Terminal, Flat-Header,
# Breadcrumb-Links, Toggle-Switch) referenzieren dieselben Konstanten,
# damit nichts aus dem Rahmen fällt.
# --------------------------------------------------------------------------

# Palette an SoftCenter angelehnt (softcenter/theme.py, Dark): neutrales
# Anthrazit, Amber als Akzent. _ACCENT_TEXT ist die Schriftfarbe auf
# Akzentflächen (dort "accent_text").
_BG = "#15171c"
_PANEL = "#1a1d22"
_PANEL_ALT = "#1e2127"
_BORDER = "#2e323b"
_TEXT = "#e6e8ec"
_TEXT_MUTED = "#8b919c"
_ACCENT = "#f59e0b"
_ACCENT_DIM = "#d97706"
_ACCENT_SOFT = "rgba(245, 158, 11, 40)"
_ACCENT_TEXT = "#1a1204"
_SIDEBAR = "#111318"


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


APP_STYLESHEET = f"""
QWidget {{
    background-color: {_BG};
    color: {_TEXT};
    font-size: 13px;
    selection-background-color: {_ACCENT};
    selection-color: {_ACCENT_TEXT};
}}

QToolTip {{
    background-color: {_PANEL_ALT};
    color: {_TEXT};
    border: 1px solid {_ACCENT_DIM};
    padding: 4px 8px;
    border-radius: 4px;
}}

QMenuBar {{
    background-color: {_PANEL};
    border-bottom: 1px solid {_BORDER};
    padding: 2px;
}}
QMenuBar::item {{
    background: transparent;
    padding: 4px 10px;
    border-radius: 4px;
}}
QMenuBar::item:selected {{
    background-color: {_ACCENT_SOFT};
    color: {_ACCENT};
}}
QMenu {{
    background-color: {_PANEL_ALT};
    border: 1px solid {_BORDER};
    padding: 4px;
    border-radius: 6px;
}}
QMenu::item {{
    padding: 6px 24px 6px 12px;
    border-radius: 4px;
}}
QMenu::item:selected {{
    background-color: {_ACCENT_SOFT};
    color: {_ACCENT};
}}
QMenu::separator {{
    height: 1px;
    background: {_BORDER};
    margin: 4px 8px;
}}

QStatusBar {{
    background-color: {_PANEL};
    border-top: 1px solid {_BORDER};
    color: {_TEXT_MUTED};
}}

QSplitter::handle {{
    background-color: {_BORDER};
}}
QSplitter::handle:hover {{
    background-color: {_ACCENT_DIM};
}}
QSplitter::handle:horizontal {{ width: 2px; }}
QSplitter::handle:vertical {{ height: 2px; }}

QTreeView, QListView, QTreeWidget, QListWidget {{
    background-color: {_BG};
    alternate-background-color: {_PANEL};
    border: none;
    outline: none;
}}
QTreeView::item, QListView::item, QTreeWidget::item, QListWidget::item {{
    padding: 3px 4px;
    border-radius: 3px;
}}
QTreeView::item:selected, QListView::item:selected,
QTreeWidget::item:selected, QListWidget::item:selected {{
    background-color: {_ACCENT_SOFT};
    color: {_TEXT};
    border: 1px solid {_ACCENT_DIM};
}}
QTreeView::item:hover, QListView::item:hover,
QTreeWidget::item:hover, QListWidget::item:hover {{
    background-color: {_PANEL_ALT};
}}
QHeaderView::section {{
    background-color: {_PANEL};
    color: {_TEXT_MUTED};
    padding: 5px 6px;
    border: none;
    border-bottom: 1px solid {_BORDER};
    border-right: 1px solid {_BORDER};
}}
QHeaderView::section:hover {{
    color: {_ACCENT};
}}

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox {{
    background-color: {_PANEL};
    border: 1px solid {_BORDER};
    border-radius: 5px;
    padding: 4px 8px;
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus {{
    border: 1px solid {_ACCENT};
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox QAbstractItemView {{
    background-color: {_PANEL_ALT};
    border: 1px solid {_BORDER};
    selection-background-color: {_ACCENT_SOFT};
    selection-color: {_ACCENT};
    outline: none;
}}

QPushButton, QToolButton {{
    background-color: {_PANEL_ALT};
    border: 1px solid {_BORDER};
    border-radius: 5px;
    padding: 5px 14px;
}}
QPushButton:hover, QToolButton:hover {{
    border-color: {_ACCENT_DIM};
    color: {_ACCENT};
}}
QPushButton:pressed, QToolButton:pressed {{
    background-color: {_ACCENT_DIM};
    color: {_ACCENT_TEXT};
}}
QPushButton:checked, QToolButton:checked {{
    background-color: {_ACCENT_SOFT};
    border-color: {_ACCENT};
    color: {_ACCENT};
}}
QDialogButtonBox QPushButton {{
    min-width: 80px;
}}

QTabBar::tab {{
    background-color: {_PANEL};
    color: {_TEXT_MUTED};
    padding: 5px 14px;
    border: 1px solid {_BORDER};
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 2px;
}}
QTabBar::tab:selected {{
    background-color: {_BG};
    color: {_ACCENT};
    border-bottom: 2px solid {_ACCENT};
}}
QTabBar::tab:hover {{
    color: {_TEXT};
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {_BORDER};
    border-radius: 5px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {_ACCENT_DIM};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 0;
}}
QScrollBar::handle:horizontal {{
    background: {_BORDER};
    border-radius: 5px;
    min-width: 24px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {_ACCENT_DIM};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border: 1px solid {_BORDER};
    border-radius: 3px;
    background-color: {_PANEL};
}}
QCheckBox::indicator:checked {{
    background-color: {_ACCENT};
    border-color: {_ACCENT};
}}

QTableWidget {{
    background-color: {_BG};
    gridline-color: {_BORDER};
    border: 1px solid {_BORDER};
    border-radius: 4px;
}}
QTableWidget::item:selected {{
    background-color: {_ACCENT_SOFT};
    color: {_TEXT};
}}

QGroupBox {{
    border: 1px solid {_BORDER};
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 6px;
}}
QGroupBox::title {{
    color: {_ACCENT};
    subcontrol-origin: margin;
    left: 8px;
    padding: 0 4px;
}}

QTabWidget::pane {{
    border: 1px solid {_BORDER};
    border-radius: 6px;
    top: -1px;
}}

QProgressBar {{
    background-color: {_PANEL};
    border: 1px solid {_BORDER};
    border-radius: 5px;
    text-align: center;
    color: {_TEXT};
    height: 16px;
}}
QProgressBar::chunk {{
    background-color: {_ACCENT_DIM};
    border-radius: 4px;
}}
"""


class ToggleSwitch(QCheckBox):
    """Schlanker iOS-Style Switch mit animiert gleitendem Knopf — von Hand
    gemalt statt über QCheckBox::indicator-QSS, weil ein stylesheet-
    basierter Indicator keinen gleitenden Knopf hinbekommt (nur harte
    Zustandswechsel, kein Subelement zum Verschieben). checked=False ->
    Knopf links, checked=True -> Knopf rechts, mit kurzer Slide-Animation.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._track_w = 36
        self._track_h = 18
        self._knob_d = 13
        self._margin = 2.5
        self.setFixedSize(self._track_w, self._track_h)
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet("QCheckBox::indicator { width: 0; height: 0; }")

        self._knob_x = self._margin
        self._anim = QPropertyAnimation(self, b"knobPos", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._animate_to)

    def _animate_to(self, checked: bool) -> None:
        end = self._track_w - self._knob_d - self._margin if checked else self._margin
        self._anim.stop()
        self._anim.setStartValue(self._knob_x)
        self._anim.setEndValue(end)
        self._anim.start()

    def _get_knob_pos(self) -> float:
        return self._knob_x

    def _set_knob_pos(self, value: float) -> None:
        self._knob_x = value
        self.update()

    knobPos = Property(float, _get_knob_pos, _set_knob_pos)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)

        track_color = QColor(_ACCENT) if self.isChecked() else QColor(_BORDER)
        painter.setBrush(track_color)
        painter.drawRoundedRect(
            QRectF(0, 0, self._track_w, self._track_h), self._track_h / 2, self._track_h / 2
        )

        painter.setBrush(QColor("#f4f8fb"))
        knob_y = (self._track_h - self._knob_d) / 2
        painter.drawEllipse(QRectF(self._knob_x, knob_y, self._knob_d, self._knob_d))
        painter.end()


class TargetDirSwitch(QWidget):
    """Label 'Hier' — Toggle — Label 'In ~/Dev', mit Fett-Markierung
    der jeweils aktiven Seite.
    """

    changed = Signal()

    def __init__(self, here_path: Path, dev_path: Path, parent=None):
        super().__init__(parent)
        self.here_path = here_path
        self.dev_path = dev_path

        # Ohne das blähte QFormLayout diese Zeile in der Praxis auf ~330px
        # Höhe auf (sizeHint() meldet korrekt 28px, aber im Zusammenspiel
        # mit den Nachbar-Feldern im echten Dialog griff Qt trotzdem auf
        # vertikales Wachstum zurück) — Fixed erzwingt die sizeHint-Höhe.
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

        self.label_here = QLabel("Hier")
        self.label_dev = QLabel("In ~/Dev")
        self.switch = ToggleSwitch(self)
        self.switch.toggled.connect(self._on_toggled)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.label_here)
        layout.addWidget(self.switch)
        layout.addWidget(self.label_dev)
        layout.addStretch(1)

        self._on_toggled(False)

    def _on_toggled(self, checked: bool) -> None:
        active_style = "font-weight: bold;"
        inactive_style = "color: gray;"
        self.label_here.setStyleSheet(inactive_style if checked else active_style)
        self.label_dev.setStyleSheet(active_style if checked else inactive_style)
        self.changed.emit()

    def selected_path(self) -> Path:
        return self.dev_path if self.switch.isChecked() else self.here_path


# --------------------------------------------------------------------------
# Hilfsfunktionen
# --------------------------------------------------------------------------

def open_with_default_app(path: Path) -> None:
    try:
        subprocess.Popen(["xdg-open", str(path)])
    except FileNotFoundError:
        subprocess.Popen(["kde-open5", str(path)])


# kind:
#   "python" -> ein echtes venv wird angelegt und die Pakete installiert
#       (pip), welches Grundgerüst entsteht steuert "template" (siehe
#       _scaffold_python) — schnell, kein Netzwerk nötig außer für pip
#   "manual-node" / "manual-other" -> wir erzeugen die Basisdateien selbst
#       (schnell, kein Netzwerk nötig)
#   "npx" / "mix" -> wir rufen den offiziellen CLI-Generator auf (braucht
#       Node/npm bzw. Elixir/mix, Internet beim ersten Mal, dauert etwas)
#   "java-maven" / "java-gradle" -> wir erzeugen pom.xml/build.gradle +
#       Main.java selbst, kein Netzwerk nötig (Maven/Gradle müssen für den
#       späteren Build/Run selbst installiert sein, nicht fürs Anlegen)
STACK_PRESETS = {
    "Flask (Web)": {
        "kind": "python",
        "template": "flask",
        "base_image": "python:3.12-slim",
        "run_cmd": "python app.py",
        "default_packages": ["flask"],
    },
    "FastAPI (Web/API)": {
        "kind": "python",
        "template": "fastapi",
        "base_image": "python:3.12-slim",
        "run_cmd": "uvicorn main:app --reload --host 0.0.0.0",
        "default_packages": ["fastapi", "uvicorn[standard]"],
    },
    "Django (Web)": {
        "kind": "python",
        "template": "django",
        "base_image": "python:3.12-slim",
        "run_cmd": "python manage.py runserver 0.0.0.0:8000",
        "default_packages": ["django"],
    },
    "Python CLI-Tool (Click)": {
        "kind": "python",
        "template": "cli",
        "base_image": "python:3.12-slim",
        "run_cmd": "python cli.py --help",
        "default_packages": ["click"],
    },
    "Python-Paket (Library)": {
        "kind": "python",
        "template": "library",
        "base_image": "python:3.12-slim",
        "run_cmd": "pytest",
        "default_packages": ["pytest"],
    },
    "Python Data Science (Jupyter)": {
        "kind": "python",
        "template": "jupyter",
        "base_image": "python:3.12-slim",
        "run_cmd": "jupyter lab --ip=0.0.0.0 --allow-root",
        "default_packages": ["jupyterlab", "pandas", "numpy", "matplotlib"],
    },
    "Node": {
        "kind": "manual-node",
        "base_image": "node:22-slim",
        "run_cmd": "npm start",
        "default_packages": [],
    },
    "React (Vite)": {
        "kind": "npx",
        "base_image": "node:22-slim",
        "scaffold_cmd": ["npx", "--yes", "create-vite@latest", "{name}", "--", "--template", "react"],
        "run_cmd": "npm run dev -- --host 0.0.0.0",
        "default_packages": [],
    },
    "Vue (Vite)": {
        "kind": "npx",
        "base_image": "node:22-slim",
        "scaffold_cmd": ["npx", "--yes", "create-vite@latest", "{name}", "--", "--template", "vue"],
        "run_cmd": "npm run dev -- --host 0.0.0.0",
        "default_packages": [],
    },
    "Angular": {
        "kind": "npx",
        "base_image": "node:22-slim",
        "scaffold_cmd": ["npx", "--yes", "@angular/cli@latest", "new", "{name}", "--skip-git", "--defaults"],
        "run_cmd": "npm start -- --host 0.0.0.0",
        "default_packages": [],
    },
    "Java (Maven)": {
        "kind": "java-maven",
        "base_image": "maven:3.9-eclipse-temurin-21",
        "run_cmd": "mvn -q compile exec:java",
        "default_packages": [],
    },
    "Java (Gradle)": {
        "kind": "java-gradle",
        "base_image": "gradle:8-jdk21",
        "run_cmd": "gradle run",
        "default_packages": [],
    },
    "Phoenix (Elixir)": {
        "kind": "mix",
        "base_image": "elixir:1.17",
        "scaffold_cmd": ["mix", "phx.new", "{name}", "--install"],
        "run_cmd": "mix phx.server",
        "default_packages": [],
    },
    ".NET Web API": {
        "kind": "dotnet",
        "base_image": "mcr.microsoft.com/dotnet/sdk:10.0",
        "scaffold_cmd": ["dotnet", "new", "webapi", "-o", "{name}", "--no-https"],
        "run_cmd": "dotnet run --urls http://0.0.0.0:5000",
        "default_packages": [],
    },
    ".NET Razor Pages (Website)": {
        "kind": "dotnet",
        "base_image": "mcr.microsoft.com/dotnet/sdk:10.0",
        "scaffold_cmd": ["dotnet", "new", "webapp", "-o", "{name}", "--no-https"],
        "run_cmd": "dotnet run --urls http://0.0.0.0:5000",
        "default_packages": [],
    },
    ".NET MVC (Website)": {
        "kind": "dotnet",
        "base_image": "mcr.microsoft.com/dotnet/sdk:10.0",
        "scaffold_cmd": ["dotnet", "new", "mvc", "-o", "{name}", "--no-https"],
        "run_cmd": "dotnet run --urls http://0.0.0.0:5000",
        "default_packages": [],
    },
    "Sonstiges": {
        "kind": "manual-other",
        "base_image": "debian:bookworm-slim",
        "run_cmd": "bash",
        "default_packages": [],
    },
}

def _db_packages_key(preset: dict) -> str:
    """DB_PACKAGES-Schlüssel für ein Preset — bei kind == 'python' zählt
    das jeweilige Template, weil Flask/FastAPI/Django unterschiedliche
    DB-Pakete brauchen (andere ORMs), sonst reicht der kind."""
    if preset["kind"] == "python":
        return f"python-{preset['template']}"
    return preset["kind"]


# Nur Backend-Stacks bekommen die DB-Abfrage im Dialog angeboten — bei
# React/Vue/Angular (Frontend), CLI/Library/Jupyter (kein Web-Backend),
# Java/Phoenix (eigene DB-Konventionen, noch nicht verdrahtet) und
# "Sonstiges" ist das irrelevant.
DB_RELEVANT_PRESET_KEYS = {"python-flask", "python-fastapi", "python-django", "manual-node", "dotnet"}

# SQLite bewusst NICHT hier drin — dateibasiert, braucht keinen eigenen
# Container/Service, nur ein Paket (siehe DB_PACKAGES).
DB_SERVICE_PRESETS = {
    "PostgreSQL": {
        "image": "postgres:16-alpine",
        "port": 5432,
        "env": {"POSTGRES_USER": "app", "POSTGRES_PASSWORD": "app", "POSTGRES_DB": "app"},
    },
    "MySQL": {
        "image": "mysql:8",
        "port": 3306,
        "env": {"MYSQL_ROOT_PASSWORD": "app", "MYSQL_DATABASE": "app"},
    },
    "SQL Server": {
        "image": "mcr.microsoft.com/mssql/server:2022-latest",
        "port": 1433,
        "env": {"ACCEPT_EULA": "Y", "MSSQL_SA_PASSWORD": "YourStrong!Passw0rd"},
    },
}

DB_CHOICES = ["Keine", "SQLite", "PostgreSQL", "MySQL", "SQL Server"]

DB_PACKAGES = {
    "python-flask": {
        "SQLite": ["flask-sqlalchemy"],
        "PostgreSQL": ["flask-sqlalchemy", "psycopg2-binary"],
        "MySQL": ["flask-sqlalchemy", "mysqlclient"],
        "SQL Server": ["flask-sqlalchemy", "pyodbc"],
    },
    "python-fastapi": {
        "SQLite": ["sqlalchemy"],
        "PostgreSQL": ["sqlalchemy", "psycopg2-binary"],
        "MySQL": ["sqlalchemy", "mysqlclient"],
        "SQL Server": ["sqlalchemy", "pyodbc"],
    },
    "python-django": {
        "SQLite": [],  # Django hat SQLite eingebaut, kein Extra-Paket nötig
        "PostgreSQL": ["psycopg2-binary"],
        "MySQL": ["mysqlclient"],
        "SQL Server": ["mssql-django", "pyodbc"],
    },
    "manual-node": {
        "SQLite": ["sqlite3"],
        "PostgreSQL": ["pg"],
        "MySQL": ["mysql2"],
        "SQL Server": ["mssql"],
    },
    "dotnet": {
        "SQLite": ["Microsoft.EntityFrameworkCore.Sqlite"],
        "PostgreSQL": ["Npgsql.EntityFrameworkCore.PostgreSQL"],
        "MySQL": ["Pomelo.EntityFrameworkCore.MySql"],
        "SQL Server": ["Microsoft.EntityFrameworkCore.SqlServer"],
    },
}

_PACKAGES_HINT = {
    "python": "Zusätzliche pip-Pakete, eins pro Zeile",
    "manual-node": "Zusätzliche npm-Pakete, eins pro Zeile",
    "npx": "Zusätzliche npm-Pakete, eins pro Zeile (nach dem Scaffolding installiert)",
    "dotnet": "Zusätzliche NuGet-Pakete, eins pro Zeile",
    "java-maven": "Zusätzliche Maven-Abhängigkeiten, eine pro Zeile\nFormat: groupId:artifactId:version",
    "java-gradle": "Zusätzliche Gradle-Abhängigkeiten, eine pro Zeile\nFormat: group:artifact:version",
    "mix": "Phoenix verwaltet Abhängigkeiten selbst (mix.exs) — hier wird nichts installiert",
    "manual-other": "Freitext-Notiz, landet in der README",
}


# --------------------------------------------------------------------------
# Projekt-Scaffolder-Dialog
# --------------------------------------------------------------------------

class NewProjectDialog(QDialog):
    def __init__(self, current_pane_dir: Path, parent=None):
        super().__init__(parent)
        self.current_pane_dir = current_pane_dir
        self.dev_dir = Path.home() / "Dev"
        self.setWindowTitle("Neues Projekt anlegen")
        self.setMinimumWidth(480)
        # Bewusst KEIN resize() auf eine feste Höhe — QFormLayout verteilt
        # überschüssigen Platz sonst als Lücken zwischen die Zeilen statt
        # ihn ungenutzt zu lassen. Die natürliche sizeHint-Höhe reicht.

        self.name_edit = QLineEdit(self)
        self.name_edit.setPlaceholderText("z.B. mein-neues-projekt")

        self.target_switch = TargetDirSwitch(self.current_pane_dir, self.dev_dir, self)

        self.stack_combo = QComboBox(self)
        self.stack_combo.addItems(STACK_PRESETS.keys())
        self.stack_combo.currentTextChanged.connect(self._on_stack_changed)

        self.packages_edit = QPlainTextEdit(self)
        self.packages_edit.setPlaceholderText(
            "Zusätzliche Pakete, eins pro Zeile\n(bei React/Vue/Angular via npm install)"
        )
        self.packages_edit.setFixedHeight(70)

        self.db_label = QLabel("Datenbank:")
        self.db_combo = QComboBox(self)
        self.db_combo.addItems(DB_CHOICES)

        project_group = QGroupBox("Projekt", self)
        project_form = QFormLayout(project_group)
        project_form.addRow("Projektname:", self.name_edit)
        project_form.addRow("Zielordner:", self.target_switch)
        project_form.addRow("Stack:", self.stack_combo)
        project_form.addRow("Pakete:", self.packages_edit)
        project_form.addRow(self.db_label, self.db_combo)

        self.base_image_edit = QLineEdit(self)
        self.port_spin = QSpinBox(self)
        self.port_spin.setRange(0, 65535)

        self.env_table = QTableWidget(0, 2, self)
        self.env_table.setHorizontalHeaderLabels(["Variable", "Wert"])
        self.env_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.env_table.setFixedHeight(90)

        add_env_btn = QPushButton("+ Env-Var", self)
        add_env_btn.clicked.connect(self._add_env_row)
        remove_env_btn = QPushButton("– Zeile entfernen", self)
        remove_env_btn.clicked.connect(self._remove_env_row)

        env_btn_row = QHBoxLayout()
        env_btn_row.addWidget(add_env_btn)
        env_btn_row.addWidget(remove_env_btn)
        env_btn_row.addStretch(1)

        self.open_vscode_checkbox = QCheckBox("Nach dem Erstellen in VS Code öffnen", self)
        self.open_vscode_checkbox.setChecked(True)

        # Checkbare GroupBox statt separater Checkbox-Zeile + Extra-Widget:
        # Der Haken im Titel ersetzt docker_checkbox, der Inhalt klappt
        # per toggled() komplett ein/aus statt nur ausgegraut zu werden —
        # kompakter, wenn Docker nicht gebraucht wird (der Normalfall).
        self.docker_group = QGroupBox("Docker", self)
        self.docker_group.setCheckable(True)
        self.docker_group.setChecked(False)
        self.docker_group.setToolTip(
            "Projekt soll selbst in Docker laufen (nicht nur Dev-Container)"
        )

        docker_content = QWidget(self.docker_group)
        self._docker_content = docker_content
        docker_content_layout = QVBoxLayout(docker_content)
        docker_content_layout.setContentsMargins(0, 6, 0, 0)
        docker_form = QFormLayout()
        docker_form.addRow("Base-Image:", self.base_image_edit)
        docker_form.addRow("Port:", self.port_spin)
        docker_content_layout.addLayout(docker_form)
        docker_content_layout.addWidget(QLabel("Umgebungsvariablen:"))
        docker_content_layout.addWidget(self.env_table)
        docker_content_layout.addLayout(env_btn_row)

        docker_group_layout = QVBoxLayout(self.docker_group)
        docker_group_layout.addWidget(docker_content)
        self.docker_group.toggled.connect(docker_content.setVisible)
        docker_content.setVisible(False)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self
        )
        self.buttons.button(QDialogButtonBox.Ok).setText("Erstellen")
        self.buttons.accepted.connect(self._on_accept)
        self.buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(project_group)
        layout.addWidget(self.docker_group)
        layout.addWidget(self.open_vscode_checkbox)
        layout.addWidget(self.buttons)

        self._on_stack_changed(self.stack_combo.currentText())

    def _on_stack_changed(self, stack: str) -> None:
        preset = STACK_PRESETS[stack]
        self.base_image_edit.setText(preset["base_image"])
        default_port = {
            "Flask (Web)": 5000,
            "Python Data Science (Jupyter)": 8888,
            "React (Vite)": 5173,
            "Vue (Vite)": 5173,
            "Angular": 4200,
            ".NET Web API": 5000,
            ".NET Razor Pages (Website)": 5000,
            ".NET MVC (Website)": 5000,
            "Phoenix (Elixir)": 4000,
        }.get(stack, 8000)
        self.port_spin.setValue(default_port)
        self.packages_edit.setPlainText("\n".join(preset["default_packages"]))
        self.packages_edit.setPlaceholderText(_PACKAGES_HINT.get(preset["kind"], "Zusätzliche Pakete, eins pro Zeile"))

        db_relevant = _db_packages_key(preset) in DB_RELEVANT_PRESET_KEYS
        self.db_label.setVisible(db_relevant)
        self.db_combo.setVisible(db_relevant)
        if not db_relevant:
            self.db_combo.setCurrentText("Keine")

    def _add_env_row(self) -> None:
        row = self.env_table.rowCount()
        self.env_table.insertRow(row)
        self.env_table.setItem(row, 0, QTableWidgetItem(""))
        self.env_table.setItem(row, 1, QTableWidgetItem(""))

    def _remove_env_row(self) -> None:
        row = self.env_table.currentRow()
        if row >= 0:
            self.env_table.removeRow(row)

    def _collect_env_vars(self) -> dict[str, str]:
        env = {}
        for row in range(self.env_table.rowCount()):
            key_item = self.env_table.item(row, 0)
            val_item = self.env_table.item(row, 1)
            key = key_item.text().strip() if key_item else ""
            val = val_item.text().strip() if val_item else ""
            if key:
                env[key] = val
        return env

    def _on_accept(self) -> None:
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Fehlt", "Bitte einen Projektnamen eingeben.")
            return

        target_dir = self.target_switch.selected_path()
        target_dir.mkdir(parents=True, exist_ok=True)
        project_dir = target_dir / name
        if project_dir.exists():
            QMessageBox.warning(self, "Existiert schon", f"{project_dir} gibt es bereits.")
            return

        stack = self.stack_combo.currentText()
        packages = [
            p.strip() for p in self.packages_edit.toPlainText().splitlines() if p.strip()
        ]
        use_docker = self.docker_group.isChecked()
        base_image = self.base_image_edit.text().strip() or STACK_PRESETS[stack]["base_image"]
        port = self.port_spin.value()
        env_vars = self._collect_env_vars() if use_docker else {}
        db = self.db_combo.currentText() if self.db_combo.isVisible() else "Keine"

        self.buttons.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            create_project(
                project_dir=project_dir,
                stack=stack,
                packages=packages,
                use_docker=use_docker,
                base_image=base_image,
                port=port,
                env_vars=env_vars,
                db=db,
            )
        except FileNotFoundError as exc:
            QMessageBox.critical(
                self, "Werkzeug fehlt",
                f"Ein benötigtes Kommando wurde nicht gefunden: {exc}\n\n"
                "Für React/Vue/Angular werden Node.js + npm/npx im PATH gebraucht."
            )
            return
        except subprocess.CalledProcessError as exc:
            QMessageBox.critical(
                self, "Scaffolding fehlgeschlagen",
                f"Der Generator ist mit Fehler {exc.returncode} abgebrochen.\n"
                f"{exc.stderr.decode(errors='ignore') if exc.stderr else ''}"
            )
            return
        except Exception as exc:  # bewusst breit — Dialog soll nicht crashen
            QMessageBox.critical(self, "Fehler beim Anlegen", str(exc))
            return
        finally:
            QApplication.restoreOverrideCursor()
            self.buttons.setEnabled(True)

        if self.open_vscode_checkbox.isChecked():
            try:
                subprocess.Popen(["code", str(project_dir)])
            except FileNotFoundError:
                QMessageBox.information(
                    self, "Hinweis",
                    "Projekt wurde angelegt, aber 'code' ist nicht im PATH — "
                    "VS Code manuell öffnen."
                )

        self.created_path = project_dir
        self.accept()


# --------------------------------------------------------------------------
# Datei-/Projektgenerierung
# --------------------------------------------------------------------------

def _csharp_namespace(name: str) -> str:
    """Leitet den Root-Namespace so ab, wie `dotnet new` es aus dem
    Ordnernamen macht: ungültige Zeichen (z.B. Bindestriche) -> Unterstrich,
    führende Ziffer -> Unterstrich davor."""
    ns = re.sub(r"[^0-9A-Za-z_]", "_", name)
    if ns and ns[0].isdigit():
        ns = "_" + ns
    return ns or "App"


def _dotnet_connection_string(db: str, use_docker: bool, project_dir: Path) -> str:
    if db == "SQLite":
        return "Data Source=app.db"

    if use_docker and db in DB_SERVICE_PRESETS:
        preset = DB_SERVICE_PRESETS[db]
        host = f"{project_dir.name}-db"
        if db == "PostgreSQL":
            return (
                f"Host={host};Port={preset['port']};"
                f"Database={preset['env']['POSTGRES_DB']};"
                f"Username={preset['env']['POSTGRES_USER']};"
                f"Password={preset['env']['POSTGRES_PASSWORD']}"
            )
        if db == "MySQL":
            return (
                f"Server={host};Port={preset['port']};"
                f"Database={preset['env']['MYSQL_DATABASE']};"
                f"Uid=root;Pwd={preset['env']['MYSQL_ROOT_PASSWORD']}"
            )
        if db == "SQL Server":
            return (
                f"Server={host},{preset['port']};Database=app;"
                f"User Id=sa;Password={preset['env']['MSSQL_SA_PASSWORD']};"
                "TrustServerCertificate=True"
            )

    # Kein Docker -> es gibt keinen bekannten Hostnamen/Credentials, hier
    # kann nur ein Platzhalter für localhost stehen, den der User anpassen
    # muss (siehe CHANGE_ME).
    if db == "PostgreSQL":
        return "Host=localhost;Port=5432;Database=app;Username=postgres;Password=CHANGE_ME"
    if db == "MySQL":
        return "Server=localhost;Port=3306;Database=app;Uid=root;Pwd=CHANGE_ME"
    if db == "SQL Server":
        return (
            "Server=localhost,1433;Database=app;User Id=sa;"
            "Password=CHANGE_ME;TrustServerCertificate=True"
        )
    return ""


def _wire_dotnet_db(project_dir: Path, db: str, use_docker: bool) -> None:
    """Erzeugt Data/AppDbContext.cs, trägt die Connection-String in
    appsettings.json ein und registriert den DbContext in Program.cs.
    Best effort: funktioniert für die Standard-Top-Level-Statement-Vorlagen
    von `dotnet new webapi/webapp/mvc`. Bei stark angepassten Templates
    kann Program.cs manuell nachjustiert werden müssen."""
    namespace = _csharp_namespace(project_dir.name)
    conn_str = _dotnet_connection_string(db, use_docker, project_dir)

    # --- AppDbContext.cs -------------------------------------------------
    data_dir = project_dir / "Data"
    data_dir.mkdir(exist_ok=True)
    (data_dir / "AppDbContext.cs").write_text(
        "using Microsoft.EntityFrameworkCore;\n\n"
        f"namespace {namespace}.Data;\n\n"
        "public class AppDbContext : DbContext\n"
        "{\n"
        "    public AppDbContext(DbContextOptions<AppDbContext> options) : base(options)\n"
        "    {\n"
        "    }\n\n"
        "    // DbSets für deine Entities hier ergänzen, z.B.:\n"
        "    // public DbSet<Product> Products => Set<Product>();\n"
        "}\n"
    )

    # --- appsettings.json --------------------------------------------------
    appsettings_path = project_dir / "appsettings.json"
    if appsettings_path.exists():
        settings = json.loads(appsettings_path.read_text())
    else:
        settings = {}
    settings.setdefault("ConnectionStrings", {})["DefaultConnection"] = conn_str
    appsettings_path.write_text(json.dumps(settings, indent=2) + "\n")

    # --- Program.cs: usings + AddDbContext einhängen ------------------------
    program_path = project_dir / "Program.cs"
    if not program_path.exists():
        return  # unbekanntes Template-Layout — hier brechen wir lieber sauber ab

    if db == "MySQL":
        options_call = (
            'options.UseMySql(builder.Configuration.GetConnectionString("DefaultConnection"), '
            'ServerVersion.AutoDetect(builder.Configuration.GetConnectionString("DefaultConnection")))'
        )
    else:
        method = {"SQLite": "UseSqlite", "PostgreSQL": "UseNpgsql", "SQL Server": "UseSqlServer"}[db]
        options_call = f'options.{method}(builder.Configuration.GetConnectionString("DefaultConnection"))'

    usings = ["Microsoft.EntityFrameworkCore", f"{namespace}.Data"]
    if db == "PostgreSQL":
        usings.append("Npgsql.EntityFrameworkCore.PostgreSQL")

    lines = program_path.read_text().splitlines()
    using_lines = [f"using {u};" for u in usings] + [""]
    new_lines = using_lines + lines

    builder_idx = next(
        (i for i, line in enumerate(new_lines) if "WebApplication.CreateBuilder(args)" in line),
        None,
    )
    if builder_idx is None:
        return  # kein Top-Level-Statement-Template erkannt — nichts einhängen

    db_context_block = [
        "",
        "builder.Services.AddDbContext<AppDbContext>(options =>",
        f"    {options_call});",
    ]
    new_lines[builder_idx + 1:builder_idx + 1] = db_context_block
    program_path.write_text("\n".join(new_lines) + "\n")


def _patch_csproj_allow_missing_prune_data(project_dir: Path) -> None:
    """Workaround für NETSDK1226 auf bleeding-edge-SDKs (z.B. CachyOS'
    rolling-release dotnet-sdk-Paket): die Package-Pruning-Referenzdaten
    für den exakten Patch-Stand sind auf NuGet.org manchmal noch nicht
    synchron. Ohne diesen Fix bricht `dotnet add package` sofort ab."""
    csproj_files = list(project_dir.glob("*.csproj"))
    if not csproj_files:
        return
    csproj_path = csproj_files[0]
    content = csproj_path.read_text()
    if "AllowMissingPrunePackageData" in content:
        return  # schon gesetzt, nichts zu tun
    content = content.replace(
        "</PropertyGroup>",
        "    <AllowMissingPrunePackageData>true</AllowMissingPrunePackageData>\n  </PropertyGroup>",
        1,
    )
    csproj_path.write_text(content)


# --------------------------------------------------------------------------
# Python-Grundgerüste (echtes venv + pip install, dann Template-Dateien)
# --------------------------------------------------------------------------

_PYTHON_REQUIRED_PACKAGES = {
    "flask": ["flask"],
    "fastapi": ["fastapi", "uvicorn[standard]"],
    "django": ["django"],
    "cli": ["click"],
    "jupyter": ["jupyterlab"],
}


def _scaffold_python(project_dir: Path, template: str, packages: list[str]) -> None:
    # Nötige Pakete fürs Template IMMER sicherstellen, unabhängig davon ob
    # der Nutzer sie aus dem vorbelegten Pakete-Feld rausgelöscht hat —
    # sonst bricht z.B. django-admin unten mit "nicht gefunden" ab, ohne
    # dass der Grund offensichtlich wäre.
    merged = list(packages)
    for pkg in _PYTHON_REQUIRED_PACKAGES.get(template, []):
        if pkg not in merged:
            merged.append(pkg)
    packages = merged

    project_dir.mkdir(parents=True)
    (project_dir / "requirements.txt").write_text(
        "\n".join(packages) + ("\n" if packages else "")
    )

    subprocess.run(
        [sys.executable, "-m", "venv", "venv"], cwd=project_dir, check=True, capture_output=True,
    )
    venv_pip = project_dir / "venv" / "bin" / "pip"
    if packages:
        subprocess.run(
            [str(venv_pip), "install", "--disable-pip-version-check", *packages],
            cwd=project_dir, check=True, capture_output=True,
        )

    if template == "flask":
        (project_dir / "app.py").write_text(
            'from flask import Flask\n\n'
            'app = Flask(__name__)\n\n\n'
            '@app.route("/")\n'
            'def index():\n'
            '    return "Hallo aus Flask!"\n\n\n'
            'if __name__ == "__main__":\n'
            '    app.run(debug=True)\n'
        )
    elif template == "fastapi":
        (project_dir / "main.py").write_text(
            'from fastapi import FastAPI\n\n'
            'app = FastAPI()\n\n\n'
            '@app.get("/")\n'
            'def read_root():\n'
            '    return {"message": "Hallo aus FastAPI!"}\n'
        )
    elif template == "django":
        safe_name = re.sub(r"\W", "_", project_dir.name) or "project"
        if safe_name[0].isdigit():
            safe_name = f"_{safe_name}"
        subprocess.run(
            [str(project_dir / "venv" / "bin" / "django-admin"), "startproject", safe_name, "."],
            cwd=project_dir, check=True, capture_output=True,
        )
    elif template == "cli":
        (project_dir / "cli.py").write_text(
            'import click\n\n\n'
            '@click.command()\n'
            '@click.option("--name", default="Welt", help="Wen begrüßen?")\n'
            'def main(name: str) -> None:\n'
            '    click.echo(f"Hallo, {name}!")\n\n\n'
            'if __name__ == "__main__":\n'
            '    main()\n'
        )
    elif template == "library":
        pkg_name = re.sub(r"\W", "_", project_dir.name).strip("_").lower() or "package"
        src_dir = project_dir / "src" / pkg_name
        src_dir.mkdir(parents=True)
        (src_dir / "__init__.py").write_text(
            f'"""{project_dir.name}."""\n\n__version__ = "0.1.0"\n'
        )
        tests_dir = project_dir / "tests"
        tests_dir.mkdir()
        (tests_dir / "test_basic.py").write_text(
            f"from {pkg_name} import __version__\n\n\n"
            "def test_version():\n"
            '    assert __version__ == "0.1.0"\n'
        )
        (project_dir / "pyproject.toml").write_text(
            "[build-system]\n"
            'requires = ["setuptools>=68"]\n'
            'build-backend = "setuptools.build_meta"\n\n'
            "[project]\n"
            f'name = "{pkg_name}"\n'
            'version = "0.1.0"\n'
            'requires-python = ">=3.10"\n\n'
            "[tool.setuptools.packages.find]\n"
            'where = ["src"]\n\n'
            "[tool.pytest.ini_options]\n"
            'pythonpath = ["src"]\n'  # sonst findet pytest das src-Layout-Paket nicht ohne editable install
        )
    elif template == "jupyter":
        notebook = {
            "cells": [
                {
                    "cell_type": "markdown",
                    "metadata": {},
                    "source": [f"# {project_dir.name}\n", "\n", "Start-Notebook."],
                },
                {
                    "cell_type": "code",
                    "execution_count": None,
                    "metadata": {},
                    "outputs": [],
                    "source": ["import pandas as pd\n", "import numpy as np\n"],
                },
            ],
            "metadata": {
                "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                "language_info": {"name": "python", "version": "3"},
            },
            "nbformat": 4,
            "nbformat_minor": 5,
        }
        (project_dir / "analyse.ipynb").write_text(json.dumps(notebook, indent=2))
    else:
        raise ValueError(f"Unbekanntes Python-Template: {template}")


# --------------------------------------------------------------------------
# Java-Grundgerüste (pom.xml bzw. build.gradle + Main.java, kein Netzwerk
# beim Anlegen nötig — Maven/Gradle selbst holen sich Abhängigkeiten
# erst beim ersten Build)
# --------------------------------------------------------------------------

def _java_dependency_coords(packages: list[str]) -> list[tuple[str, str, str]]:
    """Pakete im Format groupId:artifactId:version parsen, alles andere
    (falsches Format) still ignorieren statt mit Traceback abzubrechen —
    das Feld ist Freitext, Tippfehler sollen das Anlegen nicht zerschießen."""
    coords = []
    for pkg in packages:
        parts = pkg.split(":")
        if len(parts) == 3:
            coords.append(tuple(parts))
    return coords


def _scaffold_java_maven(project_dir: Path, packages: list[str]) -> None:
    project_dir.mkdir(parents=True)
    src_main = project_dir / "src" / "main" / "java" / "com" / "example"
    src_main.mkdir(parents=True)
    (src_main / "Main.java").write_text(
        "package com.example;\n\n"
        "public class Main {\n"
        "    public static void main(String[] args) {\n"
        '        System.out.println("Hallo aus Java (Maven)!");\n'
        "    }\n"
        "}\n"
    )

    deps_xml = "\n".join(
        f"        <dependency>\n"
        f"            <groupId>{group}</groupId>\n"
        f"            <artifactId>{artifact}</artifactId>\n"
        f"            <version>{version}</version>\n"
        f"        </dependency>"
        for group, artifact, version in _java_dependency_coords(packages)
    )
    pom = f"""<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>{project_dir.name}</artifactId>
    <version>0.1.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.source>21</maven.compiler.source>
        <maven.compiler.target>21</maven.compiler.target>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
{deps_xml}
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.3.0</version>
                <configuration>
                    <mainClass>com.example.Main</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
"""
    (project_dir / "pom.xml").write_text(pom)


def _scaffold_java_gradle(project_dir: Path, packages: list[str]) -> None:
    project_dir.mkdir(parents=True)
    src_main = project_dir / "src" / "main" / "java" / "com" / "example"
    src_main.mkdir(parents=True)
    (src_main / "Main.java").write_text(
        "package com.example;\n\n"
        "public class Main {\n"
        "    public static void main(String[] args) {\n"
        '        System.out.println("Hallo aus Java (Gradle)!");\n'
        "    }\n"
        "}\n"
    )

    deps_lines = "\n".join(
        f"    implementation '{group}:{artifact}:{version}'"
        for group, artifact, version in _java_dependency_coords(packages)
    )
    build_gradle = f"""plugins {{
    id 'application'
}}

repositories {{
    mavenCentral()
}}

dependencies {{
{deps_lines}
}}

application {{
    mainClass = 'com.example.Main'
}}
"""
    (project_dir / "build.gradle").write_text(build_gradle)
    (project_dir / "settings.gradle").write_text(f"rootProject.name = '{project_dir.name}'\n")


def create_project(
    *,
    project_dir: Path,
    stack: str,
    packages: list[str],
    use_docker: bool,
    base_image: str,
    port: int,
    env_vars: dict[str, str],
    db: str = "Keine",
) -> None:
    preset = STACK_PRESETS[stack]
    kind = preset["kind"]

    # DB-Pakete VOR der Grundgerüst-Erzeugung mergen — die landen in
    # requirements.txt / package.json bzw. werden per `dotnet add` gezogen,
    # das passiert weiter unten mit der fertigen `packages`-Liste.
    if db != "Keine":
        for pkg in DB_PACKAGES.get(_db_packages_key(preset), {}).get(db, []):
            if pkg not in packages:
                packages.append(pkg)

    # --- Grundgerüst erzeugen -------------------------------------------
    if kind == "python":
        _scaffold_python(project_dir, preset["template"], packages)
    elif kind == "java-maven":
        _scaffold_java_maven(project_dir, packages)
    elif kind == "java-gradle":
        _scaffold_java_gradle(project_dir, packages)
    elif kind == "mix":
        # mix phx.new legt den Ordner selbst an, wie npx/dotnet — NICHT
        # vorher anlegen, sonst bricht der Generator ab.
        cmd = [part.format(name=project_dir.name) for part in preset["scaffold_cmd"]]
        subprocess.run(cmd, cwd=project_dir.parent, check=True, capture_output=True)
    elif kind == "manual-node":
        project_dir.mkdir(parents=True)
        package_json = {
            "name": project_dir.name,
            "version": "0.1.0",
            "main": "index.js",
            "scripts": {"start": "node index.js"},
            "dependencies": {pkg: "*" for pkg in packages},
        }
        (project_dir / "package.json").write_text(json.dumps(package_json, indent=2))
        (project_dir / "index.js").write_text('console.log("Hallo aus dem neuen Projekt!");\n')
    elif kind == "manual-other":
        project_dir.mkdir(parents=True)
        (project_dir / "README.md").write_text(
            f"# {project_dir.name}\n\nPakete: {', '.join(packages) or '-'}\n"
        )
    elif kind == "npx":
        # WICHTIG: project_dir NICHT vorher anlegen — der jeweilige
        # CLI-Generator (create-vite / @angular/cli) legt den Ordner
        # selbst an und bricht ab, wenn er schon existiert.
        cmd = [part.format(name=project_dir.name) for part in preset["scaffold_cmd"]]
        subprocess.run(
            cmd, cwd=project_dir.parent, check=True, capture_output=True,
        )
        if packages:
            subprocess.run(
                ["npm", "install", *packages], cwd=project_dir, check=True, capture_output=True,
            )
    elif kind == "dotnet":
        # dotnet new -o {name} legt den Ordner ebenfalls selbst an.
        cmd = [part.format(name=project_dir.name) for part in preset["scaffold_cmd"]]
        subprocess.run(
            cmd, cwd=project_dir.parent, check=True, capture_output=True,
        )
        _patch_csproj_allow_missing_prune_data(project_dir)
        for pkg in packages:
            subprocess.run(
                ["dotnet", "add", str(project_dir), "package", pkg],
                check=True, capture_output=True,
            )
        if db != "Keine":
            _wire_dotnet_db(project_dir, db, use_docker)
    else:
        raise ValueError(f"Unbekannter Preset-Typ: {kind}")

    # --- Docker ----------------------------------------------------------
    if use_docker:
        install_line = ""
        if kind == "python":
            install_line = "RUN pip install --no-cache-dir -r requirements.txt"
        elif kind in ("manual-node", "npx"):
            install_line = "RUN npm install"
        elif kind == "dotnet":
            install_line = "RUN dotnet restore"
        elif kind == "java-maven":
            install_line = "RUN mvn -q -B package -DskipTests"
        elif kind == "java-gradle":
            install_line = "RUN gradle build -x test"
        elif kind == "mix":
            install_line = "RUN mix deps.get && mix deps.compile"

        run_parts = preset["run_cmd"].split()
        cmd_json = ", ".join(f'"{part}"' for part in run_parts)

        dockerfile = f"""FROM {base_image}
WORKDIR /app
COPY . /app
{install_line}
EXPOSE {port}
CMD [{cmd_json}]
"""
        (project_dir / "Dockerfile").write_text(dockerfile)

        # Bei einer server-basierten DB (nicht SQLite) automatisch
        # Verbindungs-Env-Vars ergänzen — eigene, vom User gesetzte Werte
        # haben immer Vorrang (setdefault statt Überschreiben).
        effective_env_vars = dict(env_vars)
        db_service_name = f"{project_dir.name}-db"
        db_preset = DB_SERVICE_PRESETS.get(db)
        if db_preset is not None:
            effective_env_vars.setdefault("DB_HOST", db_service_name)
            effective_env_vars.setdefault("DB_PORT", str(db_preset["port"]))
            for k, v in db_preset["env"].items():
                effective_env_vars.setdefault(k, v)

        env_lines = "\n".join(f"{k}={v}" for k, v in effective_env_vars.items())
        (project_dir / ".env").write_text(env_lines + ("\n" if env_lines else ""))
        (project_dir / ".env.example").write_text(
            "\n".join(f"{k}=" for k in effective_env_vars) + ("\n" if effective_env_vars else "")
        )

        compose = {
            "services": {
                project_dir.name: {
                    "build": ".",
                    "ports": [f"{port}:{port}"],
                    "env_file": [".env"],
                    "volumes": [".:/app"],
                }
            }
        }
        if db_preset is not None:
            compose["services"][project_dir.name]["depends_on"] = [db_service_name]
            compose["services"][db_service_name] = {
                "image": db_preset["image"],
                "environment": db_preset["env"],
                "ports": [f'{db_preset["port"]}:{db_preset["port"]}'],
            }
        (project_dir / "docker-compose.yml").write_text(_dict_to_yaml(compose))

        devcontainer_dir = project_dir / ".devcontainer"
        devcontainer_dir.mkdir(exist_ok=True)
        devcontainer = {
            "name": project_dir.name,
            "dockerComposeFile": "../docker-compose.yml",
            "service": project_dir.name,
            "workspaceFolder": "/app",
        }
        (devcontainer_dir / "devcontainer.json").write_text(json.dumps(devcontainer, indent=2))

    # --- VS-Code-Settings --------------------------------------------------
    vscode_dir = project_dir / ".vscode"
    vscode_dir.mkdir(exist_ok=True)
    (vscode_dir / "settings.json").write_text(json.dumps({
        "files.exclude": {"**/__pycache__": True, "**/node_modules": True},
    }, indent=2))

    # --- Git ---------------------------------------------------------------
    gitignore_path = project_dir / ".gitignore"
    extra_ignores = ["venv/", "node_modules/", "__pycache__/", ".env", "dist/", ".angular/"]
    existing = gitignore_path.read_text().splitlines() if gitignore_path.exists() else []
    merged = existing + [line for line in extra_ignores if line not in existing]
    gitignore_path.write_text("\n".join(merged) + "\n")

    if not (project_dir / ".git").exists():
        try:
            subprocess.run(["git", "init"], cwd=project_dir, check=True, capture_output=True)
        except (FileNotFoundError, subprocess.CalledProcessError):
            pass  # Git optional — Projekt trotzdem nutzbar


def _dict_to_yaml(data: dict, indent: int = 0) -> str:
    """Minimaler YAML-Writer ohne externe Abhängigkeit (reicht für docker-compose)."""
    lines = []
    pad = "  " * indent
    for key, value in data.items():
        if isinstance(value, dict):
            lines.append(f"{pad}{key}:")
            lines.append(_dict_to_yaml(value, indent + 1))
        elif isinstance(value, list):
            lines.append(f"{pad}{key}:")
            for item in value:
                lines.append(f"{pad}  - {item}")
        else:
            lines.append(f"{pad}{key}: {value}")
    return "\n".join(lines) + "\n" if indent == 0 else "\n".join(lines)


# --------------------------------------------------------------------------
# Datei-Operationen: Clipboard, Papierkorb, Vorschau
# --------------------------------------------------------------------------

class Clipboard:
    """Kopieren/Ausschneiden läuft über die Zwischenablage des Systems: so lassen sich Dateien auch in andere Programme
    (Terminal, Chat, Mail, Dateien/Dolphin) einfügen und von dort hierher. Ein einzelnes Bild liegt zusätzlich als Bild darin."""

    CUT_KDE = "application/x-kde-cutselection"
    GNOME = "x-special/gnome-copied-files"

    def set(self, paths: list[Path], mode: str) -> None:
        urls = [QUrl.fromLocalFile(str(p)) for p in paths]
        daten = QMimeData()
        daten.setUrls(urls)
        daten.setText("\n".join(str(p) for p in paths))
        aktion = "cut" if mode == "cut" else "copy"
        daten.setData(self.GNOME, "\n".join([aktion] + [bytes(u.toEncoded()).decode() for u in urls]).encode())
        if mode == "cut":
            daten.setData(self.CUT_KDE, b"1")
        elif len(paths) == 1 and paths[0].is_file():
            leser = QImageReader(str(paths[0]))
            leser.setAutoTransform(True)
            bild = leser.read() if leser.canRead() else None
            if bild is not None and not bild.isNull():
                daten.setImageData(bild)
        QGuiApplication.clipboard().setMimeData(daten)

    def clear(self) -> None:
        QGuiApplication.clipboard().clear()

    @property
    def paths(self) -> list[Path]:
        daten = QGuiApplication.clipboard().mimeData()
        if daten is None or not daten.hasUrls():
            return []
        return [Path(u.toLocalFile()) for u in daten.urls() if u.isLocalFile()]

    @property
    def mode(self) -> str:
        daten = QGuiApplication.clipboard().mimeData()
        if daten is None or not daten.hasUrls():
            return ""
        ausgeschnitten = bytes(daten.data(self.CUT_KDE)) == b"1" or bytes(daten.data(self.GNOME)).startswith(b"cut")
        return "cut" if ausgeschnitten else "copy"


def move_to_trash(path: Path) -> None:
    """Verschiebt nach ~/.local/share/Trash gemäß freedesktop.org
    Trash-Spec (vereinfacht — reicht für den Alltag, kein Restore-UI)."""
    trash_files_dir = Path.home() / ".local" / "share" / "Trash" / "files"
    trash_info_dir = Path.home() / ".local" / "share" / "Trash" / "info"
    trash_files_dir.mkdir(parents=True, exist_ok=True)
    trash_info_dir.mkdir(parents=True, exist_ok=True)

    dest = trash_files_dir / path.name
    counter = 1
    while dest.exists():
        dest = trash_files_dir / f"{path.stem}_{counter}{path.suffix}"
        counter += 1

    shutil.move(str(path), str(dest))
    info_content = (
        "[Trash Info]\n"
        f"Path={path}\n"
        f"DeletionDate={datetime.now().strftime('%Y-%m-%dT%H:%M:%S')}\n"
    )
    (trash_info_dir / f"{dest.name}.trashinfo").write_text(info_content)


def unique_destination(dest: Path) -> Path:
    """Hängt bei Namenskonflikt " (Kopie N)" an, statt zu überschreiben."""
    if not dest.exists():
        return dest
    stem, suffix = dest.stem, dest.suffix
    counter = 1
    while True:
        candidate = dest.with_name(f"{stem} (Kopie {counter}){suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


# --------------------------------------------------------------------------
# Archive: entpacken, packen, Inhalt durchsuchen (zip + tar-Familie über
# die Standardbibliothek — keine externen Abhängigkeiten nötig)
# --------------------------------------------------------------------------

_TAR_MULTI_SUFFIXES = (".tar.gz", ".tar.bz2", ".tar.xz")
_TAR_SINGLE_SUFFIXES = (".tar", ".tgz", ".tbz2", ".txz")

_COMPRESS_FORMATS = {
    "zip": (".zip", "ZIP-Archiv (.zip)"),
    "tar.gz": (".tar.gz", "TAR.GZ-Archiv (.tar.gz)"),
    "tar.bz2": (".tar.bz2", "TAR.BZ2-Archiv (.tar.bz2)"),
    "tar.xz": (".tar.xz", "TAR.XZ-Archiv (.tar.xz)"),
}


def _archive_kind(path: Path) -> str | None:
    name = path.name.lower()
    if name.endswith(_TAR_MULTI_SUFFIXES) or name.endswith(_TAR_SINGLE_SUFFIXES):
        return "tar"
    if name.endswith(".zip"):
        return "zip"
    return None


def is_archive(path: Path) -> bool:
    return path.is_file() and _archive_kind(path) is not None


def archive_stem(path: Path) -> str:
    """Name ohne Archiv-Endung — bei .tar.gz & Co. beide Teile abschneiden,
    nicht nur .gz, sonst heißt der entpackte Ordner 'foo.tar'."""
    name = path.name
    for suf in _TAR_MULTI_SUFFIXES:
        if name.lower().endswith(suf):
            return name[: -len(suf)]
    return path.stem


def list_archive_entries(path: Path) -> list[tuple[str, bool, int]]:
    """Liefert (Pfad-im-Archiv, ist_verzeichnis, Größe) je Eintrag."""
    kind = _archive_kind(path)
    entries: list[tuple[str, bool, int]] = []
    if kind == "zip":
        with zipfile.ZipFile(path) as zf:
            for info in zf.infolist():
                entries.append((info.filename.rstrip("/"), info.is_dir(), info.file_size))
    elif kind == "tar":
        with tarfile.open(path) as tf:
            for member in tf.getmembers():
                entries.append((member.name.rstrip("/"), member.isdir(), member.size))
    return entries


def extract_archive(path: Path, dest_dir: Path, members: list[str] | None = None) -> None:
    """Entpackt nach dest_dir. members=None -> alles; sonst nur die
    angegebenen Pfade (inkl. aller Kind-Einträge, falls ein Ordner
    ausgewählt wurde)."""
    kind = _archive_kind(path)
    dest_dir.mkdir(parents=True, exist_ok=True)

    if kind == "zip":
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()
            if members is None:
                wanted = names
            else:
                exact = {m.rstrip("/") for m in members}
                prefixes = tuple(m.rstrip("/") + "/" for m in members)
                wanted = [n for n in names if n.rstrip("/") in exact or n.startswith(prefixes)]
            zf.extractall(dest_dir, members=wanted)
    elif kind == "tar":
        with tarfile.open(path) as tf:
            all_members = tf.getmembers()
            if members is not None:
                exact = {m.rstrip("/") for m in members}
                prefixes = tuple(m.rstrip("/") + "/" for m in members)
                all_members = [m for m in all_members if m.name.rstrip("/") in exact or m.name.startswith(prefixes)]
            tf.extractall(dest_dir, members=all_members, filter="data")
    else:
        raise ValueError(f"Unbekanntes Archivformat: {path.name}")


def create_archive(sources: list[Path], dest: Path, fmt: str) -> None:
    if fmt == "zip":
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
            for src in sources:
                base = src.parent
                if src.is_dir():
                    for entry in sorted(src.rglob("*")):
                        arcname = str(entry.relative_to(base))
                        if entry.is_dir():
                            zf.writestr(arcname + "/", "")
                        else:
                            zf.write(entry, arcname=arcname)
                    if not any(src.iterdir()):
                        zf.writestr(str(src.relative_to(base)) + "/", "")
                else:
                    zf.write(src, arcname=src.name)
        return

    mode = {"tar.gz": "w:gz", "tar.bz2": "w:bz2", "tar.xz": "w:xz"}.get(fmt)
    if mode is None:
        raise ValueError(f"Unbekanntes Zielformat: {fmt}")
    with tarfile.open(dest, mode) as tf:
        for src in sources:
            tf.add(src, arcname=src.name)


def format_kib(num_bytes: int) -> str:
    """Größe wie in Dolphin: „245,8 KiB“, mit Komma."""
    wert, einheit = float(num_bytes), "B"
    for einheit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if wert < 1024 or einheit == "TiB":
            break
        wert /= 1024
    text = f"{wert:.0f}" if einheit == "B" else f"{wert:.1f}".replace(".", ",")
    return f"{text} {einheit}"


RECENT_FILE = Path.home() / ".config" / "fm" / "zuletzt.json"


def recent_load() -> dict:
    try:
        d = json.loads(RECENT_FILE.read_text())
        return {"orte": [str(x) for x in d.get("orte", [])][:10], "dateien": [str(x) for x in d.get("dateien", [])][:10]}
    except (OSError, ValueError, AttributeError):
        return {"orte": [], "dateien": []}


def recent_add(art: str, path: Path) -> None:
    d = recent_load()
    liste = [x for x in d[art] if x != str(path)]
    d[art] = [str(path)] + liste[:9]
    try:
        RECENT_FILE.parent.mkdir(parents=True, exist_ok=True)
        RECENT_FILE.write_text(json.dumps(d))
    except OSError:
        pass


def human_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


class ArchiveViewerDialog(QDialog):
    """Inhalt eines Archivs als Baum anzeigen — das ist unser Ersatz für
    'in ein Archiv reinklicken wie in einen Ordner': QFileSystemModel
    kennt nur echte Verzeichnisse, ein virtuelles archive://-Dateisystem
    dafür umzubauen wäre ein eigenes Projekt. Der Dialog deckt den
    eigentlichen Bedarf (reinschauen + gezielt entpacken) ohne den
    Aufwand."""

    def __init__(self, archive_path: Path, parent=None):
        super().__init__(parent)
        self.archive_path = archive_path
        self.setWindowTitle(f"Archiv: {archive_path.name}")
        self.resize(560, 500)

        self.tree = QTreeWidget(self)
        self.tree.setHeaderLabels(["Name", "Größe"])
        self.tree.setColumnWidth(0, 340)
        self.tree.setSelectionMode(QTreeWidget.ExtendedSelection)
        self._populate()

        extract_all_btn = QPushButton("Alles entpacken nach …", self)
        extract_all_btn.clicked.connect(self._extract_all)
        extract_sel_btn = QPushButton("Auswahl entpacken nach …", self)
        extract_sel_btn.clicked.connect(self._extract_selected)
        close_btn = QPushButton("Schließen", self)
        close_btn.clicked.connect(self.reject)

        btn_row = QHBoxLayout()
        btn_row.addWidget(extract_all_btn)
        btn_row.addWidget(extract_sel_btn)
        btn_row.addStretch()
        btn_row.addWidget(close_btn)

        layout = QVBoxLayout(self)
        layout.addWidget(self.tree)
        layout.addLayout(btn_row)

    def _populate(self) -> None:
        try:
            entries = list_archive_entries(self.archive_path)
        except Exception as exc:
            QMessageBox.warning(self, "Fehler beim Lesen", str(exc))
            entries = []

        nodes: dict[str, QTreeWidgetItem] = {}
        for name, is_dir, size in sorted(entries, key=lambda e: e[0]):
            if not name:
                continue
            parts = name.split("/")
            path_acc = ""
            for i, part in enumerate(parts):
                path_acc = f"{path_acc}/{part}" if path_acc else part
                if path_acc in nodes:
                    continue
                is_last = i == len(parts) - 1
                size_text = "" if (not is_last or is_dir) else human_size(size)
                item = QTreeWidgetItem([part, size_text])
                parent_path = path_acc.rsplit("/", 1)[0] if "/" in path_acc else None
                if parent_path and parent_path in nodes:
                    nodes[parent_path].addChild(item)
                else:
                    self.tree.addTopLevelItem(item)
                nodes[path_acc] = item

    def _full_path(self, item: QTreeWidgetItem) -> str:
        parts = [item.text(0)]
        parent = item.parent()
        while parent is not None:
            parts.insert(0, parent.text(0))
            parent = parent.parent()
        return "/".join(parts)

    def _extract_all(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Entpacken nach …", str(self.archive_path.parent))
        if not chosen:
            return
        target = unique_destination(Path(chosen) / archive_stem(self.archive_path))
        try:
            extract_archive(self.archive_path, target)
            QMessageBox.information(self, "Fertig", f"Entpackt nach:\n{target}")
        except Exception as exc:
            QMessageBox.warning(self, "Fehler", str(exc))

    def _extract_selected(self) -> None:
        items = self.tree.selectedItems()
        if not items:
            QMessageBox.information(self, "Nichts ausgewählt", "Bitte Einträge in der Liste markieren.")
            return
        chosen = QFileDialog.getExistingDirectory(self, "Auswahl entpacken nach …", str(self.archive_path.parent))
        if not chosen:
            return
        members = [self._full_path(item) for item in items]
        try:
            extract_archive(self.archive_path, Path(chosen), members=members)
            QMessageBox.information(self, "Fertig", f"Entpackt nach:\n{chosen}")
        except Exception as exc:
            QMessageBox.warning(self, "Fehler", str(exc))


OFFICE_MIME_TYPES = {
    # Modern (OOXML)
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",  # docx
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",  # xlsx
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",  # pptx
    # Legacy Microsoft
    "application/msword",  # doc
    "application/vnd.ms-excel",  # xls
    "application/vnd.ms-powerpoint",  # ppt
    # OpenDocument
    "application/vnd.oasis.opendocument.text",  # odt
    "application/vnd.oasis.opendocument.spreadsheet",  # ods
    "application/vnd.oasis.opendocument.presentation",  # odp
}


def convert_to_pdf_via_libreoffice(path: Path, outdir: Path) -> Path | None:
    """Konvertiert Office-Dateien headless zu PDF (LibreOffice muss
    installiert sein: `sudo pacman -S libreoffice-fresh`). Dauert je nach
    Dateigröße/Komplexität ein paar Sekunden — läuft synchron, das UI
    steht in der Zeit still (siehe Wait-Cursor beim Aufruf)."""
    subprocess.run(
        ["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(outdir), str(path)],
        check=True, capture_output=True, timeout=60,
    )
    candidate = outdir / f"{path.stem}.pdf"
    return candidate if candidate.exists() else None


# Dateityp -> Kandidaten von Icon-Namen aus dem System-Theme (freedesktop
# Icon Naming Spec), der Reihe nach probiert. Qts eigene
# QFileIconProvider-Auflösung über QMimeType.iconName() trifft das bei
# vielen Alltagstypen nicht genau (v.a. Office-Open-XML-Mimetypes sind zu
# lang/spezifisch für die meisten Themes) — hier stattdessen die üblichen,
# von Breeze/Adwaita/etc. tatsächlich ausgelieferten generischen Namen.
_EXTENSION_ICON_NAMES: dict[str, tuple[str, ...]] = {
    # Office / Dokumente
    "doc": ("application-msword", "x-office-document"),
    "docx": ("application-vnd.openxmlformats-officedocument.wordprocessingml.document", "x-office-document"),
    "odt": ("application-vnd.oasis.opendocument.text", "x-office-document"),
    "rtf": ("application-rtf", "x-office-document"),
    "xls": ("application-vnd.ms-excel", "x-office-spreadsheet"),
    "xlsx": ("application-vnd.openxmlformats-officedocument.spreadsheetml.sheet", "x-office-spreadsheet"),
    "ods": ("application-vnd.oasis.opendocument.spreadsheet", "x-office-spreadsheet"),
    "csv": ("text-csv", "x-office-spreadsheet"),
    "ppt": ("application-vnd.ms-powerpoint", "x-office-presentation"),
    "pptx": ("application-vnd.openxmlformats-officedocument.presentationml.presentation", "x-office-presentation"),
    "odp": ("application-vnd.oasis.opendocument.presentation", "x-office-presentation"),
    "pdf": ("application-pdf", "x-office-document"),

    # Code / Skripte
    "py": ("text-x-python", "text-x-script"),
    "pyw": ("text-x-python", "text-x-script"),
    "js": ("text-x-javascript", "application-javascript"),
    "mjs": ("text-x-javascript", "application-javascript"),
    "ts": ("text-x-typescript", "text-x-javascript"),
    "tsx": ("text-x-typescript", "text-x-javascript"),
    "jsx": ("text-x-javascript",),
    "html": ("text-html",),
    "htm": ("text-html",),
    "css": ("text-css",),
    "json": ("application-json", "text-x-script"),
    "xml": ("application-xml", "text-xml"),
    "yaml": ("text-x-generic",),
    "yml": ("text-x-generic",),
    "md": ("text-markdown", "text-x-generic"),
    "sh": ("text-x-shellscript", "application-x-shellscript"),
    "bash": ("text-x-shellscript", "application-x-shellscript"),
    "zsh": ("text-x-shellscript", "application-x-shellscript"),
    "c": ("text-x-csrc",),
    "h": ("text-x-chdr",),
    "cpp": ("text-x-c++src",),
    "hpp": ("text-x-c++hdr",),
    "java": ("text-x-java",),
    "go": ("text-x-go", "text-x-generic"),
    "rs": ("text-x-rust", "text-x-generic"),
    "php": ("application-x-php",),
    "rb": ("text-x-ruby", "text-x-script"),
    "sql": ("text-x-sql", "application-sql"),
    "lua": ("text-x-lua",),
    "swift": ("text-x-swift", "text-x-generic"),
    "kt": ("text-x-kotlin", "text-x-generic"),

    # Archive
    "zip": ("application-zip", "package-x-generic"),
    "tar": ("application-x-tar", "package-x-generic"),
    "gz": ("application-x-compressed-tar", "package-x-generic"),
    "tgz": ("application-x-compressed-tar", "package-x-generic"),
    "bz2": ("application-x-bzip-compressed-tar", "package-x-generic"),
    "xz": ("application-x-xz-compressed-tar", "package-x-generic"),
    "7z": ("application-x-7z-compressed", "package-x-generic"),
    "rar": ("application-x-rar", "package-x-generic"),

    # Medien
    "mp3": ("audio-x-generic",),
    "wav": ("audio-x-generic",),
    "flac": ("audio-x-generic",),
    "ogg": ("audio-x-generic",),
    "mp4": ("video-x-generic",),
    "mkv": ("video-x-generic",),
    "avi": ("video-x-generic",),
    "webm": ("video-x-generic",),
    "mov": ("video-x-generic",),

    # Sonstiges
    "txt": ("text-x-generic",),
    "log": ("text-x-generic",),
    "conf": ("text-x-generic",),
    "cfg": ("text-x-generic",),
    "ini": ("text-x-generic",),
    "toml": ("text-x-generic",),
    "iso": ("application-x-cd-image",),
    "deb": ("package-x-generic",),
    "rpm": ("package-x-generic",),
    "exe": ("application-x-ms-dos-executable",),
}

# Für Dateien ohne (aussagekräftige) Endung, nach vollem Dateinamen (klein
# geschrieben) statt Suffix.
_FILENAME_ICON_NAMES: dict[str, tuple[str, ...]] = {
    "dockerfile": ("text-x-dockerfile", "text-x-generic"),
    "makefile": ("text-x-makefile", "text-x-generic"),
    "cmakelists.txt": ("text-x-cmake", "text-x-generic"),
}


class ThumbnailIconProvider(QFileIconProvider):
    """Standard-Icon-Provider von Qt liefert für viele Alltagstypen nur
    generische Mimetype-Icons aus dem System-Theme (Breeze usw.), weil die
    interne Auflösung über den vollen Mimetype-String läuft statt über die
    Dateiendung. Deshalb hier drei Stufen: (1) Bilder bekommen ein echtes
    Content-Thumbnail, (2) bekannte Endungen/Dateinamen (Word, Excel,
    Python, Code, Archive, ...) bekommen gezielt passende Theme-Icons,
    (3) alles andere fällt auf Qts Standardauflösung zurück."""

    THUMBNAIL_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "bmp", "webp", "ico"}
    THUMBNAIL_SIZE = 96

    def __init__(self):
        super().__init__()
        self._cache: dict[str, QIcon] = {}
        self._themed_cache: dict[str, QIcon | None] = {}

    def icon(self, info) -> QIcon:  # noqa: A003 — Qt-API-Name
        # QFileIconProvider.icon() hat zwei C++-Overloads: einen mit
        # QFileInfo (Normalfall bei jeder Zeile im Modell), einen mit
        # reinem IconType-Enum (generische Icons ohne Datei-Bezug, z.B.
        # in manchen Dialogen). Nur der erste Fall hat .isFile() usw. —
        # beim zweiten sofort an die Basisklasse durchreichen.
        try:
            is_file = info.isFile()
        except AttributeError:
            return super().icon(info)

        if not is_file:
            return super().icon(info)

        suffix = info.suffix().lower()

        if suffix in self.THUMBNAIL_EXTENSIONS:
            cache_key = f"{info.absoluteFilePath()}::{info.lastModified().toMSecsSinceEpoch()}"
            cached = self._cache.get(cache_key)
            if cached is not None:
                return cached

            reader = QImageReader(info.absoluteFilePath())
            reader.setAutoTransform(True)
            size = reader.size()
            if size.isValid():
                reader.setScaledSize(
                    size.scaled(self.THUMBNAIL_SIZE, self.THUMBNAIL_SIZE, Qt.KeepAspectRatio)
                )
            image = reader.read()
            if not image.isNull():
                icon = QIcon(QPixmap.fromImage(image))
                self._cache[cache_key] = icon
                return icon
            # Bild kaputt/nicht lesbar -> weiter zur Theme-Icon-Zuordnung

        themed = self._themed_icon(info.fileName(), suffix)
        if themed is not None:
            return themed

        return super().icon(info)

    def _themed_icon(self, filename: str, suffix: str) -> QIcon | None:
        lower_name = filename.lower()
        key = lower_name if lower_name in _FILENAME_ICON_NAMES else suffix
        candidates = _FILENAME_ICON_NAMES.get(lower_name) or _EXTENSION_ICON_NAMES.get(suffix)
        if not candidates:
            return None

        if key in self._themed_cache:
            return self._themed_cache[key]

        for name in candidates:
            icon = QIcon.fromTheme(name)
            if not icon.isNull():
                self._themed_cache[key] = icon
                return icon

        self._themed_cache[key] = None  # im Theme nicht vorhanden -> nicht nochmal probieren
        return None


class PreviewDialog(QDialog):
    """F3 — Vorschau: Bild wird gerendert, PDF-Seite 1 wird gerendert,
    Office-Dateien (docx/xlsx/pptx/doc/xls/ppt/odt/ods/odp) werden per
    LibreOffice headless zu PDF konvertiert und dann genauso angezeigt,
    Text wird angezeigt (erste 500 Zeilen), alles andere bekommt nur
    Metadaten."""

    def __init__(self, path: Path, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Vorschau — {path.name}")
        self.resize(700, 550)
        self._temp_dir: Path | None = None

        layout = QVBoxLayout(self)
        mime = QMimeDatabase().mimeTypeForFile(str(path))
        mime_name = mime.name()

        effective_path = path
        effective_mime = mime_name

        if mime_name in OFFICE_MIME_TYPES:
            self._temp_dir = Path(tempfile.mkdtemp(prefix="fm_preview_"))
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                pdf_path = convert_to_pdf_via_libreoffice(path, self._temp_dir)
            except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.CalledProcessError):
                pdf_path = None
            finally:
                QApplication.restoreOverrideCursor()

            if pdf_path is not None and pdf_path.exists():
                effective_path = pdf_path
                effective_mime = "application/pdf"
            else:
                layout.addWidget(QLabel(
                    "Konnte keine Vorschau erzeugen — LibreOffice (soffice) fehlt\n"
                    "oder die Konvertierung ist fehlgeschlagen.\n\n"
                    "Installieren mit: sudo pacman -S libreoffice-fresh",
                    self,
                ))
                effective_mime = None  # weitere Branches überspringen

        if effective_mime is None:
            pass
        elif effective_mime.startswith("image/"):
            pixmap = QPixmap(str(effective_path))
            label = QLabel(self)
            label.setPixmap(
                pixmap.scaled(660, 440, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
            label.setAlignment(Qt.AlignCenter)
            layout.addWidget(label)
        elif effective_mime == "application/pdf":
            doc = QPdfDocument(self)
            doc.load(str(effective_path))
            if doc.status() == QPdfDocument.Status.Ready and doc.pageCount() > 0:
                page_size = doc.pagePointSize(0)  # in Punkten (1/72 Zoll)
                display_width = 660

                # Supersampling: mit doppelter Ziel-Auflösung rendern, dann
                # sauber (SmoothTransformation) auf Anzeigegröße runterskalieren.
                # Ohne das wirkt kleine Schrift bei Direktrender auf 660px
                # blass/grau statt kontrastreich schwarz — Anti-Aliasing-Artefakt.
                render_scale_factor = 2
                scale = (
                    (display_width * render_scale_factor) / page_size.width()
                    if page_size.width() else 1.0
                )
                render_size = QSize(
                    max(1, int(page_size.width() * scale)),
                    max(1, int(page_size.height() * scale)),
                )
                image = doc.render(0, render_size)

                # QPdfDocument.render liefert ein Bild MIT Alpha-Kanal —
                # ohne weißen Seitenhintergrund sieht das auf dunklen
                # KDE-Themes verwaschen/grau aus, weil die transparenten
                # Kanten mit dem dunklen Fensterhintergrund verschmelzen.
                # Erst auf weiß compositen, dann erst runterskalieren.
                opaque_image = QPixmap(render_size)
                opaque_image.fill(Qt.white)
                painter = QPainter(opaque_image)
                painter.drawImage(0, 0, image)
                painter.end()

                display_height = int(display_width * page_size.height() / page_size.width()) \
                    if page_size.width() else render_size.height()
                display_pixmap = opaque_image.scaled(
                    display_width, display_height, Qt.KeepAspectRatio, Qt.SmoothTransformation
                )

                label = QLabel(self)
                label.setPixmap(display_pixmap)
                label.setAlignment(Qt.AlignCenter)

                scroll = QScrollArea(self)
                scroll.setWidget(label)
                scroll.setWidgetResizable(False)
                scroll.setAlignment(Qt.AlignCenter)
                layout.addWidget(scroll)

                caption_text = f"Seite 1 von {doc.pageCount()}"
                if doc.pageCount() > 1:
                    caption_text += " — nur erste Seite, Rest via Doppelklick/xdg-open"
                layout.addWidget(QLabel(caption_text, self))
            else:
                layout.addWidget(QLabel("PDF konnte nicht gerendert werden.", self))
        elif effective_mime.startswith("text/") or mime.inherits("text/plain"):
            try:
                text = effective_path.read_text(errors="replace")
                preview_text = "\n".join(text.splitlines()[:500])
            except Exception as exc:
                preview_text = f"Konnte nicht gelesen werden: {exc}"
            edit = QPlainTextEdit(self)
            edit.setReadOnly(True)
            edit.setPlainText(preview_text)
            edit.setFont(QFont("monospace"))
            layout.addWidget(edit)
        else:
            stat = path.stat()
            modified = datetime.fromtimestamp(stat.st_mtime).strftime("%d.%m.%Y %H:%M")
            info = QLabel(
                f"Keine Vorschau verfügbar für Typ: {mime_name or 'unbekannt'}\n\n"
                f"Größe: {stat.st_size:,} Bytes\n"
                f"Geändert: {modified}",
                self,
            )
            layout.addWidget(info)

        buttons = QDialogButtonBox(QDialogButtonBox.Close, self)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)

    def closeEvent(self, event) -> None:
        if self._temp_dir is not None and self._temp_dir.exists():
            shutil.rmtree(self._temp_dir, ignore_errors=True)
        super().closeEvent(event)


# --------------------------------------------------------------------------
# Breadcrumb + Pane
# --------------------------------------------------------------------------

class BreadcrumbBar(QFrame):
    """Pfadleiste wie in Dolphin: Ordner als flache Knöpfe mit Pfeilen, Stift rechts zum Eintippen."""

    def __init__(self, on_navigate, parent=None):
        super().__init__(parent)
        self._on_navigate = on_navigate
        self.setFrameShape(QFrame.StyledPanel)
        self.setFrameShadow(QFrame.Sunken)
        self.setMinimumHeight(30)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(4, 1, 2, 1)
        self._layout.setSpacing(0)

        self._crumb_container = QWidget(self)
        self._crumb_layout = QHBoxLayout(self._crumb_container)
        self._crumb_layout.setContentsMargins(0, 0, 0, 0)
        self._crumb_layout.setSpacing(0)
        self._layout.addWidget(self._crumb_container)

        self._edit = QLineEdit(self)
        self._edit.setFrame(False)
        self._edit.hide()
        self._edit.returnPressed.connect(self._commit_edit)
        self._edit.editingFinished.connect(self._leave_edit)
        self._layout.addWidget(self._edit, 1)
        self._layout.addStretch(1)

        self._pencil = QToolButton(self)
        self._pencil.setAutoRaise(True)
        self._pencil.setIcon(QIcon.fromTheme("document-edit"))
        self._pencil.setToolTip("Pfad eingeben (Strg+L)")
        self._pencil.clicked.connect(self.focus_edit)
        self._layout.addWidget(self._pencil)

        self.set_path(Path.home())

    def set_path(self, path: Path) -> None:
        self._path = path
        self._edit.setText(str(path))
        self._rebuild_crumbs()

    def _rebuild_crumbs(self) -> None:
        while self._crumb_layout.count():
            item = self._crumb_layout.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

        parts = self._path.parts
        accum = Path("/")
        for i, part in enumerate(parts):
            accum = Path(part) if i == 0 else accum / part
            if i == 0:
                pfeil = QLabel("", self._crumb_container)
                pfeil.setPixmap(QIcon.fromTheme("go-next").pixmap(14, 14))
                self._crumb_layout.addWidget(pfeil)
            btn = QToolButton(self._crumb_container)
            btn.setAutoRaise(True)
            btn.setText(part if i else "/")
            btn.setCursor(Qt.PointingHandCursor)
            if i == len(parts) - 1:
                font = btn.font()
                font.setBold(True)
                btn.setFont(font)
            btn.clicked.connect(lambda _=False, p=accum: self._on_navigate(p))
            self._crumb_layout.addWidget(btn)
            if i < len(parts) - 1 and i > 0:
                pfeil = QLabel("", self._crumb_container)
                pfeil.setPixmap(QIcon.fromTheme("go-next").pixmap(14, 14))
                self._crumb_layout.addWidget(pfeil)

    def focus_edit(self) -> None:
        self._crumb_container.hide()
        self._edit.show()
        self._edit.setFocus()
        self._edit.selectAll()

    def _leave_edit(self) -> None:
        self._edit.hide()
        self._crumb_container.show()

    def _commit_edit(self) -> None:
        text = self._edit.text().strip()
        candidate = Path(text).expanduser()
        if candidate.is_dir():
            self._on_navigate(candidate)
        self._leave_edit()
        self.set_path(self._path)


# --------------------------------------------------------------------------
# Views mit Drag & Drop
# --------------------------------------------------------------------------

class _DropTargetMixin:
    """Gemeinsame Drag&Drop-Logik für Listen- und Kachelansicht.

    QFileSystemModel bringt zwar eigene Drop-Behandlung mit, kann dabei
    aber nur verschieben (kein Kopieren) und weiß nichts vom jeweils
    anderen Pane. Deshalb hier komplett selbst behandelt — dropEvent()
    ruft bewusst kein super() auf, sondern übernimmt Kopieren/Verschieben
    über dieselbe Logik wie Ausschneiden/Einfügen (fm_pane.drop_items).
    """

    fm_pane: "FilePane"  # von FilePane direkt nach dem Erzeugen gesetzt

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        mime = event.mimeData()
        if not mime.hasUrls():
            event.ignore()
            return

        sources = [Path(url.toLocalFile()) for url in mime.urls() if url.isLocalFile()]
        sources = [p for p in sources if p.exists()]
        if not sources:
            event.ignore()
            return

        index = self.indexAt(event.position().toPoint())
        target_dir = self.fm_pane.current_path
        if index.isValid():
            path = Path(self.fm_pane.model.filePath(index))
            if path.is_dir():
                target_dir = path

        copy_mode = bool(event.modifiers() & Qt.ControlModifier)
        self.fm_pane.drop_items(sources, target_dir, copy=copy_mode)
        event.acceptProposedAction()


class FileTreeView(_DropTargetMixin, QTreeView):
    pass


class FileListView(_DropTargetMixin, QListView):
    pass


# --------------------------------------------------------------------------
# Rechte & Eigentümer (chmod/chown)
# --------------------------------------------------------------------------

_PERMISSION_BITS = {
    ("owner", "r"): stat.S_IRUSR, ("owner", "w"): stat.S_IWUSR, ("owner", "x"): stat.S_IXUSR,
    ("group", "r"): stat.S_IRGRP, ("group", "w"): stat.S_IWGRP, ("group", "x"): stat.S_IXGRP,
    ("other", "r"): stat.S_IROTH, ("other", "w"): stat.S_IWOTH, ("other", "x"): stat.S_IXOTH,
}


def _resolve_uid(name: str) -> int:
    try:
        return pwd.getpwnam(name).pw_uid
    except KeyError:
        try:
            return int(name)
        except ValueError:
            return -1


def _resolve_gid(name: str) -> int:
    try:
        return grp.getgrnam(name).gr_gid
    except KeyError:
        try:
            return int(name)
        except ValueError:
            return -1


class PermissionsDialog(QDialog):
    """chmod-Matrix (mit Oktal-Feld, beide Richtungen live synchron) +
    chown über Besitzer/Gruppen-Dropdown, vorbelegt mit den Werten des
    ersten ausgewählten Objekts. Bei mehreren Objekten wird beim OK genau
    dieser eine Rechte-/Eigentümer-Zustand auf alle angewendet, keine
    Tristate-Fummelei."""

    def __init__(self, paths: list[Path], parent=None):
        super().__init__(parent)
        self.paths = paths
        first = paths[0]
        st = first.stat()
        mode = stat.S_IMODE(st.st_mode)

        title = first.name if len(paths) == 1 else f"{len(paths)} Objekte"
        self.setWindowTitle(f"Rechte & Eigentümer — {title}")

        layout = QVBoxLayout(self)

        matrix = QWidget(self)
        matrix_layout = QVBoxLayout(matrix)
        head = QHBoxLayout()
        head.addWidget(QLabel(""), 1)
        for label in ("Lesen", "Schreiben", "Ausführen"):
            lbl = QLabel(label)
            lbl.setFixedWidth(80)
            head.addWidget(lbl)
        matrix_layout.addLayout(head)

        self.checks: dict[tuple[str, str], QCheckBox] = {}
        for group_key, group_label in (("owner", "Besitzer"), ("group", "Gruppe"), ("other", "Andere")):
            row = QHBoxLayout()
            row.addWidget(QLabel(group_label), 1)
            for perm in ("r", "w", "x"):
                cb = QCheckBox()
                cb.setFixedWidth(80)
                cb.setChecked(bool(mode & _PERMISSION_BITS[(group_key, perm)]))
                cb.toggled.connect(self._update_octal_from_checks)
                self.checks[(group_key, perm)] = cb
                row.addWidget(cb)
            matrix_layout.addLayout(row)
        layout.addWidget(matrix)

        octal_row = QHBoxLayout()
        octal_row.addWidget(QLabel("Oktal:"))
        self.octal_edit = QLineEdit(f"{mode:03o}")
        self.octal_edit.setFixedWidth(60)
        self.octal_edit.editingFinished.connect(self._apply_octal_to_checks)
        octal_row.addWidget(self.octal_edit)
        octal_row.addStretch()
        layout.addLayout(octal_row)

        owner_row = QFormLayout()
        self.owner_combo = QComboBox()
        self.group_combo = QComboBox()
        try:
            users = sorted(pwd.getpwall(), key=lambda u: u.pw_name)
            self.owner_combo.addItems([u.pw_name for u in users])
            idx = self.owner_combo.findText(pwd.getpwuid(st.st_uid).pw_name)
            if idx >= 0:
                self.owner_combo.setCurrentIndex(idx)
        except Exception:
            self.owner_combo.addItem(str(st.st_uid))
        try:
            groups = sorted(grp.getgrall(), key=lambda g: g.gr_name)
            self.group_combo.addItems([g.gr_name for g in groups])
            idx = self.group_combo.findText(grp.getgrgid(st.st_gid).gr_name)
            if idx >= 0:
                self.group_combo.setCurrentIndex(idx)
        except Exception:
            self.group_combo.addItem(str(st.st_gid))
        owner_row.addRow("Besitzer:", self.owner_combo)
        owner_row.addRow("Gruppe:", self.group_combo)
        layout.addLayout(owner_row)

        self.recursive_check = None
        if any(p.is_dir() for p in paths):
            self.recursive_check = QCheckBox("Auf Ordnerinhalt anwenden (rekursiv)")
            layout.addWidget(self.recursive_check)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _update_octal_from_checks(self) -> None:
        self.octal_edit.setText(f"{self.selected_mode():03o}")

    def _apply_octal_to_checks(self) -> None:
        try:
            mode = int(self.octal_edit.text().strip(), 8)
        except ValueError:
            return
        for key, cb in self.checks.items():
            cb.blockSignals(True)
            cb.setChecked(bool(mode & _PERMISSION_BITS[key]))
            cb.blockSignals(False)

    def selected_mode(self) -> int:
        mode = 0
        for key, cb in self.checks.items():
            if cb.isChecked():
                mode |= _PERMISSION_BITS[key]
        return mode

    def selected_owner(self) -> str:
        return self.owner_combo.currentText()

    def selected_group(self) -> str:
        return self.group_combo.currentText()

    def is_recursive(self) -> bool:
        return self.recursive_check is not None and self.recursive_check.isChecked()


# --------------------------------------------------------------------------
# Suche (Dateiname + Volltext), läuft im Hintergrund-Thread
# --------------------------------------------------------------------------

_SEARCH_CONTENT_MAX_BYTES = 5_000_000  # größere/binäre Dateien werden übersprungen


class SearchWorker(QObject):
    result_found = Signal(str, str)  # (Pfad, Fundstelle/Snippet — leer bei reiner Namenssuche)
    finished = Signal(int)

    def __init__(self, root: Path, name_pattern: str, content_pattern: str, case_sensitive: bool):
        super().__init__()
        self.root = root
        self.name_pattern = name_pattern
        self.content_pattern = content_pattern if case_sensitive else content_pattern.lower()
        self.case_sensitive = case_sensitive
        self._cancelled = False
        self._is_glob = any(ch in name_pattern for ch in "*?[]")
        self._name_needle = name_pattern if case_sensitive else name_pattern.lower()

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        count = 0
        for dirpath, _dirnames, filenames in os.walk(self.root):
            if self._cancelled:
                break
            for fname in filenames:
                if self._cancelled:
                    break
                if not self._name_matches(fname):
                    continue
                full = Path(dirpath) / fname
                if self.content_pattern:
                    snippet = self._search_content(full)
                    if snippet is None:
                        continue
                    self.result_found.emit(str(full), snippet)
                else:
                    self.result_found.emit(str(full), "")
                count += 1
        self.finished.emit(count)

    def _name_matches(self, fname: str) -> bool:
        if not self.name_pattern:
            return True
        if self._is_glob:
            return fnmatch.fnmatchcase(fname, self.name_pattern) if self.case_sensitive else fnmatch.fnmatch(fname, self.name_pattern)
        compare = fname if self.case_sensitive else fname.lower()
        return self._name_needle in compare

    def _search_content(self, path: Path) -> str | None:
        try:
            if path.stat().st_size > _SEARCH_CONTENT_MAX_BYTES:
                return None
            text = path.read_text(errors="ignore")
        except (OSError, UnicodeError):
            return None
        haystack = text if self.case_sensitive else text.lower()
        idx = haystack.find(self.content_pattern)
        if idx == -1:
            return None
        start = max(0, idx - 30)
        end = min(len(text), idx + len(self.content_pattern) + 30)
        return text[start:end].replace("\n", " ").strip()


class SearchDialog(QDialog):
    """Sucht rekursiv unter einem Startordner nach Dateiname (Substring
    oder Glob wie *.py) und optional Inhalt (Textdateien bis 5 MB).
    Läuft in einem QThread, damit die GUI währenddessen bedienbar bleibt
    und die Suche per Knopf abbrechbar ist."""

    def __init__(self, start_path: Path, navigate_callback, parent=None):
        super().__init__(parent)
        self.navigate_callback = navigate_callback
        self.setWindowTitle("Suchen")
        self.resize(680, 520)

        form = QFormLayout()
        self.root_edit = QLineEdit(str(start_path))
        browse_btn = QPushButton("…")
        browse_btn.setFixedWidth(30)
        browse_btn.clicked.connect(self._browse_root)
        root_row = QHBoxLayout()
        root_row.addWidget(self.root_edit)
        root_row.addWidget(browse_btn)
        form.addRow("Ordner:", root_row)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("z. B. *.py oder Teil des Namens")
        form.addRow("Dateiname enthält:", self.name_edit)

        self.content_edit = QLineEdit()
        self.content_edit.setPlaceholderText("optional — durchsucht Textdateien bis 5 MB")
        form.addRow("Inhalt enthält:", self.content_edit)

        self.case_check = QCheckBox("Groß-/Kleinschreibung beachten")
        form.addRow("", self.case_check)

        layout = QVBoxLayout(self)
        layout.addLayout(form)

        btn_row = QHBoxLayout()
        self.search_btn = QPushButton("Suchen")
        self.search_btn.clicked.connect(self._start_search)
        self.cancel_btn = QPushButton("Abbrechen")
        self.cancel_btn.clicked.connect(self._cancel_search)
        self.cancel_btn.setEnabled(False)
        btn_row.addWidget(self.search_btn)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.results = QTreeWidget(self)
        self.results.setHeaderLabels(["Pfad", "Fundstelle"])
        self.results.setColumnWidth(0, 400)
        self.results.itemDoubleClicked.connect(self._open_result)
        layout.addWidget(self.results)

        self.status_label = QLabel("")
        layout.addWidget(self.status_label)

        self._thread: QThread | None = None
        self._worker: SearchWorker | None = None

    def _browse_root(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Ordner wählen", self.root_edit.text())
        if chosen:
            self.root_edit.setText(chosen)

    def _start_search(self) -> None:
        root = Path(self.root_edit.text()).expanduser()
        if not root.is_dir():
            QMessageBox.warning(self, "Fehler", "Kein gültiger Ordner.")
            return
        name_pattern = self.name_edit.text().strip()
        content_pattern = self.content_edit.text().strip()
        if not name_pattern and not content_pattern:
            QMessageBox.information(self, "Hinweis", "Bitte Dateiname und/oder Inhalt angeben.")
            return

        self.results.clear()
        self.search_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.status_label.setText("Suche läuft …")

        self._thread = QThread(self)
        self._worker = SearchWorker(root, name_pattern, content_pattern, self.case_check.isChecked())
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.result_found.connect(self._add_result)
        self._worker.finished.connect(self._search_finished)
        self._worker.finished.connect(self._thread.quit)
        self._thread.start()

    def _cancel_search(self) -> None:
        if self._worker is not None:
            self._worker.cancel()

    def _add_result(self, path: str, snippet: str) -> None:
        self.results.addTopLevelItem(QTreeWidgetItem([path, snippet]))

    def _search_finished(self, count: int) -> None:
        prefix = "Abgebrochen" if self._worker and self._worker._cancelled else "Fertig"
        self.status_label.setText(f"{prefix} — {count} Treffer")
        self.search_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)

    def _open_result(self, item: QTreeWidgetItem, _column: int) -> None:
        self.navigate_callback(Path(item.text(0)))
        self.accept()

    def closeEvent(self, event) -> None:
        if self._worker is not None:
            self._worker.cancel()
        if self._thread is not None and self._thread.isRunning():
            self._thread.quit()
            self._thread.wait(2000)
        super().closeEvent(event)


# --------------------------------------------------------------------------
# Lesezeichen — persistente Liste in ~/.config/fm/bookmarks.json
# --------------------------------------------------------------------------

USER_DIRS_FILE = Path.home() / ".config" / "user-dirs.dirs"

_XDG_DIR_LABELS = [
    ("XDG_DESKTOP_DIR", "Schreibtisch"),
    ("XDG_DOCUMENTS_DIR", "Dokumente"),
    ("XDG_DOWNLOAD_DIR", "Downloads"),
    ("XDG_MUSIC_DIR", "Musik"),
    ("XDG_PICTURES_DIR", "Bilder"),
    ("XDG_VIDEOS_DIR", "Videos"),
]


def list_standard_folders() -> list[tuple[str, Path]]:
    """(Anzeigename, Pfad) für Home + die über xdg-user-dirs konfigurierten
    Standardordner — wie bei Dolphin/Nautilus oben in der Orte-Leiste.
    Namen kommen aus ~/.config/user-dirs.dirs (lokalisiert, z.B.
    'Dokumente' statt 'Documents'); nicht vorhandene Ordner werden
    ausgelassen statt einen toten Eintrag anzuzeigen."""
    folders = [("Persönlicher Ordner", Path.home())]

    values: dict[str, str] = {}
    if USER_DIRS_FILE.is_file():
        for line in USER_DIRS_FILE.read_text().splitlines():
            line = line.strip()
            if not line.startswith("XDG_") or "=" not in line:
                continue
            key, _, raw_value = line.partition("=")
            value = raw_value.strip().strip('"').replace("$HOME", str(Path.home()))
            values[key.strip()] = value

    for key, label in _XDG_DIR_LABELS:
        raw = values.get(key)
        if raw:
            path = Path(raw)
            if path.is_dir():
                folders.append((label, path))
    return folders


BOOKMARKS_FILE = Path.home() / ".config" / "fm" / "bookmarks.json"


def load_bookmarks() -> list[Path]:
    try:
        data = json.loads(BOOKMARKS_FILE.read_text())
        paths = [Path(p) for p in data]
    except (OSError, json.JSONDecodeError, TypeError):
        paths = [Path.home()]
    return [p for p in paths if p.is_dir()] or [Path.home()]


def save_bookmarks(paths: list[Path]) -> None:
    try:
        BOOKMARKS_FILE.parent.mkdir(parents=True, exist_ok=True)
        BOOKMARKS_FILE.write_text(json.dumps([str(p) for p in paths]))
    except OSError:
        pass


# --------------------------------------------------------------------------
# Laufwerke, Netzwerk, Cloud — für die Orte-Leiste. Alles über bereits auf
# dem System vorhandene Standard-Werkzeuge (psutil, udisksctl, gio/GVFS,
# GNOME Online Accounts), bewusst kein zusätzliches Drittool.
# --------------------------------------------------------------------------

# Btrfs-Subvolumes & System-interne Mountpoints sind für eine Orte-Leiste
# nur Rauschen (niemand will /var/log oder /boot anklicken) — alles unter
# diesen Präfixen wird ausgeblendet, "/" selbst bleibt als "System" sichtbar.
_DRIVE_SKIP_PREFIXES = ("/boot", "/srv", "/root", "/var", "/run", "/sys", "/proc", "/dev", "/tmp", "/efi")


def list_drive_places() -> list[tuple[str, Path, str]]:
    """(Anzeigename, Mountpoint, Blockgerät) für sinnvolle, nicht-interne
    Mountpoints."""
    places: list[tuple[str, Path, str]] = []
    seen: set[str] = set()
    try:
        partitions = psutil.disk_partitions(all=False)
    except Exception:
        partitions = []
    for part in partitions:
        mp_str = part.mountpoint
        if mp_str in seen:
            continue
        if mp_str != "/" and any(mp_str == p or mp_str.startswith(p + "/") for p in _DRIVE_SKIP_PREFIXES):
            continue
        seen.add(mp_str)
        mp = Path(mp_str)
        if mp_str == "/":
            label = "System (/)"
        else:
            label = mp.name or mp_str
        places.append((label, mp, part.device))
    return places


GOA_ACCOUNTS_FILE = Path.home() / ".config" / "goa-1.0" / "accounts.conf"


def list_google_accounts() -> list[tuple[str, str]]:
    """(Konto-ID, Anzeigename) je über GNOME Online Accounts eingerichtetem
    Google-Konto. Die Konto-ID ist exakt der Teil nach 'Account ' im
    Abschnittsnamen — identisch mit dem Host-Teil in der
    google-drive://<id>/-URI, die gvfs-goa fürs Mounten erwartet."""
    if not GOA_ACCOUNTS_FILE.is_file():
        return []
    parser = configparser.ConfigParser()
    try:
        parser.read(GOA_ACCOUNTS_FILE)
    except configparser.Error:
        return []
    accounts = []
    for section in parser.sections():
        if not section.startswith("Account ") or parser.get(section, "Provider", fallback="") != "google":
            continue
        account_id = section[len("Account "):]
        label = parser.get(section, "PresentationIdentity", fallback=None) or \
            parser.get(section, "Identity", fallback=account_id)
        accounts.append((account_id, label))
    return accounts


def gvfs_root() -> Path:
    return Path(f"/run/user/{os.getuid()}/gvfs")


def find_gvfs_mount(prefix: str) -> Path | None:
    root = gvfs_root()
    if not root.is_dir():
        return None
    for entry in sorted(root.iterdir()):
        if entry.name.startswith(prefix):
            return entry
    return None


# --------------------------------------------------------------------------
# rclone — Alternative zu GOA/gvfs-goa für Google Drive: Google hat den
# breiten Drive-Dateizugriff auf verifizierte OAuth-Apps beschränkt, GNOME
# Online Accounts bekommt dafür praktisch keinen Zugriff mehr (nur noch
# Mail/Kalender/Kontakte/Aufgaben). rclone bringt einen eigenen, von Google
# noch akzeptierten Client mit und kann per FUSE einen echten, für fm ganz
# normal durchsuchbaren Ordner mounten.
# --------------------------------------------------------------------------

# rclone-Backend-Typ -> Anzeigename in der Cloud-Sektion. Google Drive und
# Google Fotos sind bei Google zwei komplett getrennte Dienste mit eigener
# API/eigenem OAuth — rclone bildet das als zwei verschiedene Remote-Typen
# ab, fm zeigt entsprechend zwei getrennte Orte.
_RCLONE_CLOUD_TYPES = {"drive": "Google Drive", "gphotos": "Google Fotos"}


def list_rclone_cloud_remotes() -> list[tuple[str, str, str]]:
    """(Remote-Name, Backend-Typ, Anzeigename) je konfiguriertem rclone-
    Remote, dessen Typ fm kennt (aktuell Drive und Google Fotos)."""
    if shutil.which("rclone") is None:
        return []
    try:
        result = subprocess.run(
            ["rclone", "listremotes", "--long"], capture_output=True, text=True, timeout=10,
        )
    except (subprocess.TimeoutExpired, OSError):
        return []
    if result.returncode != 0:
        return []
    remotes = []
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1] in _RCLONE_CLOUD_TYPES:
            remotes.append((parts[0].rstrip(":"), parts[1], _RCLONE_CLOUD_TYPES[parts[1]]))
    return remotes


def rclone_mount_dir(remote: str) -> Path:
    return Path.home() / ".local" / "share" / "fm" / "rclone" / remote


def rclone_service_name(remote: str) -> str:
    return f"fm-rclone-{remote}.service"


def rclone_is_mounted(remote: str) -> bool:
    try:
        result = subprocess.run(
            ["findmnt", str(rclone_mount_dir(remote))], capture_output=True, text=True, timeout=5,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False
    return result.returncode == 0


def ensure_rclone_service(remote: str) -> None:
    """Legt (bzw. erneuert) den systemd --user Service für diesen Remote an.
    WICHTIG: der eigentliche Mount läuft über systemd --user, NICHT direkt
    als Kindprozess von fm — ein per fusermount3 (setuid) gemounteter FUSE-
    Mount braucht Rechte, die ein durch no_new_privs beschränkter Prozess-
    baum nicht weitergeben kann. systemd --user ist davon unabhängig."""
    mount_dir = rclone_mount_dir(remote)
    mount_dir.mkdir(parents=True, exist_ok=True)
    service_dir = Path.home() / ".config" / "systemd" / "user"
    service_dir.mkdir(parents=True, exist_ok=True)
    rclone_bin = shutil.which("rclone") or "/usr/bin/rclone"
    fusermount_bin = shutil.which("fusermount3") or shutil.which("fusermount") or "/usr/bin/fusermount3"
    content = (
        f"[Unit]\nDescription=fm — rclone-Mount für {remote}\n\n"
        f"[Service]\nType=simple\n"
        f"ExecStart={rclone_bin} mount {remote}: {mount_dir} --vfs-cache-mode writes\n"
        f"ExecStop={fusermount_bin} -u {mount_dir}\n"
        f"Restart=on-failure\nRestartSec=5\n\n"
        f"[Install]\nWantedBy=default.target\n"
    )
    service_path = service_dir / rclone_service_name(remote)
    if not service_path.is_file() or service_path.read_text() != content:
        service_path.write_text(content)
        subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True, timeout=10)


# Google Fotos eignet sich schlecht für einen Live-Mount (Auflisten ist
# bei größeren Bibliotheken sehr langsam, teils minutenlang) — stattdessen
# echte lokale Kopie per rclone copy (nie löschend, nur hinzufügen/
# aktualisieren) nach ~/Bilder/Google Fotos, täglich per Timer aufgefrischt,
# genau wie beim fm-update-Timer.

def rclone_sync_target_dir() -> Path:
    return Path.home() / "Bilder" / "Google Fotos"


def rclone_sync_service_name(remote: str) -> str:
    return f"fm-rclone-sync-{remote}.service"


def rclone_sync_timer_name(remote: str) -> str:
    return f"fm-rclone-sync-{remote}.timer"


def ensure_rclone_sync_service(remote: str, source_subpath: str, target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    service_dir = Path.home() / ".config" / "systemd" / "user"
    service_dir.mkdir(parents=True, exist_ok=True)
    rclone_bin = shutil.which("rclone") or "/usr/bin/rclone"
    service_content = (
        f"[Unit]\nDescription=fm — rclone-Sync {remote}:{source_subpath} nach {target_dir}\n\n"
        f"[Service]\nType=oneshot\n"
        f'ExecStart={rclone_bin} copy "{remote}:{source_subpath}" "{target_dir}" --create-empty-src-dirs\n'
    )
    timer_content = (
        f"[Unit]\nDescription=Zeitplan für fm-rclone-Sync {remote}\n\n"
        f"[Timer]\nOnCalendar=daily\nPersistent=true\n\n"
        f"[Install]\nWantedBy=default.target\n"
    )
    service_path = service_dir / rclone_sync_service_name(remote)
    timer_path = service_dir / rclone_sync_timer_name(remote)
    changed = False
    if not service_path.is_file() or service_path.read_text() != service_content:
        service_path.write_text(service_content)
        changed = True
    if not timer_path.is_file() or timer_path.read_text() != timer_content:
        timer_path.write_text(timer_content)
        changed = True
    if changed:
        subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True, timeout=10)


def humanize_gvfs_name(name: str) -> str:
    """'smb-share:server=X,share=Y' -> 'SMB — X/Y', für eine lesbare
    Beschriftung in der Orte-Leiste statt des rohen GVFS-Verzeichnisnamens."""
    scheme, _, rest = name.partition(":")
    label = {
        "smb-share": "SMB", "ftp": "FTP", "sftp": "SFTP",
        "dav": "WebDAV", "davs": "WebDAV (TLS)", "nfs-share": "NFS",
    }.get(scheme, scheme)
    parts = dict(kv.split("=", 1) for kv in rest.split(",") if "=" in kv)
    host = parts.get("server") or parts.get("host") or ""
    share = parts.get("share") or parts.get("user") or ""
    detail = "/".join(p for p in (host, share) if p)
    return f"{label} — {detail}" if detail else label


class NetworkConnectDialog(QDialog):
    """Baut aus Protokoll/Server/Freigabe/Zugangsdaten eine gio-URI
    (smb://user:pass@host/share o.ä.). Zugangsdaten werden nirgends
    gespeichert, nur zum Verbindungsaufbau verwendet."""

    SCHEMES = ["smb", "ftp", "sftp", "dav", "davs", "nfs"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Netzwerkfreigabe verbinden")

        form = QFormLayout()
        self.scheme_combo = QComboBox(self)
        self.scheme_combo.addItems(self.SCHEMES)
        self.host_edit = QLineEdit(self)
        self.host_edit.setPlaceholderText("server.lokal oder 192.168.1.10")
        self.share_edit = QLineEdit(self)
        self.share_edit.setPlaceholderText("Freigabename/Pfad (optional)")
        self.user_edit = QLineEdit(self)
        self.user_edit.setPlaceholderText("optional — leer = anonym/gespeichert")
        self.pass_edit = QLineEdit(self)
        self.pass_edit.setEchoMode(QLineEdit.Password)
        form.addRow("Protokoll:", self.scheme_combo)
        form.addRow("Server:", self.host_edit)
        form.addRow("Freigabe/Pfad:", self.share_edit)
        form.addRow("Benutzer:", self.user_edit)
        form.addRow("Passwort:", self.pass_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self)
        buttons.button(QDialogButtonBox.Ok).setText("Verbinden")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def build_uri(self) -> str:
        host = self.host_edit.text().strip()
        if not host:
            return ""
        scheme = self.scheme_combo.currentText()
        share = self.share_edit.text().strip().strip("/")
        user = self.user_edit.text().strip()
        password = self.pass_edit.text()
        auth = ""
        if user:
            auth = urlquote(user, safe="")
            if password:
                auth += f":{urlquote(password, safe='')}"
            auth += "@"
        path = f"/{share}" if share else "/"
        return f"{scheme}://{auth}{host}{path}"


class BookmarksPanel(QWidget):
    """Andockbare Orte-Leiste links, wie bei Dolphin/Nautilus: Favoriten
    (eigene Lesezeichen), Laufwerke (gemountete Partitionen/Wechsel-
    datenträger), Netzwerk (SMB/FTP/... via gio/GVFS) und Cloud (Google
    Drive via GNOME Online Accounts). Favoriten persistieren nach
    ~/.config/fm/bookmarks.json, der Rest wird live abgefragt."""

    SECTION_FOLDERS = "Orte"
    SECTION_REMOTE = "Fremdgerät"
    SECTION_RECENT = "Zuletzt verwendet"
    SECTION_DRIVES = "Geräte"
    SECTION_FAVORITES = SECTION_FOLDERS   # Favoriten stehen bei den Orten
    SECTION_NETWORK = SECTION_REMOTE      # Netzwerk und Cloud stehen unter Fremdgerät
    SECTION_CLOUD = SECTION_REMOTE
    ICONS = {"Persönlicher Ordner": "user-home", "Schreibtisch": "user-desktop", "Dokumente": "folder-documents",
             "Downloads": "folder-download", "Musik": "folder-music", "Bilder": "folder-pictures", "Videos": "folder-videos"}

    def __init__(self, navigate_callback, get_active_dir, parent=None):
        super().__init__(parent)
        self.navigate_callback = navigate_callback
        self.get_active_dir = get_active_dir
        self.open_file_callback = open_with_default_app
        self.bookmarks: list[Path] = load_bookmarks()

        self.tree = QTreeWidget(self)
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(0)
        self.tree.setRootIsDecorated(False)
        self.tree.setIconSize(QSize(22, 22))
        self.tree.setFrameShape(QFrame.NoFrame)
        self.tree.setUniformRowHeights(False)
        self.tree.itemClicked.connect(self._on_item_clicked)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._show_context_menu)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.tree)

        self._sections: dict[str, QTreeWidgetItem] = {}
        for name in (self.SECTION_FOLDERS, self.SECTION_REMOTE, self.SECTION_RECENT, self.SECTION_DRIVES):
            section_item = QTreeWidgetItem([name])
            section_item.setFlags(Qt.ItemIsEnabled)  # Kopfzeile: nicht anklickbar
            font = section_item.font(0)
            font.setPointSizeF(font.pointSizeF() * 0.9)
            section_item.setFont(0, font)
            section_item.setForeground(0, QColor(130, 135, 145))
            section_item.setSizeHint(0, QSize(0, 34))
            self.tree.addTopLevelItem(section_item)
            section_item.setExpanded(True)
            self._sections[name] = section_item

        self.refresh_all()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_drives)
        self._timer.start(20000)

    def _clear_group(self, section: QTreeWidgetItem, grp: str) -> None:
        for i in reversed(range(section.childCount())):
            d = section.child(i).data(0, Qt.UserRole) or {}
            if d.get("grp") == grp:
                section.takeChild(i)

    def _tag_new(self, section: QTreeWidgetItem, grp: str) -> None:
        for i in range(section.childCount()):
            c = section.child(i)
            d = c.data(0, Qt.UserRole) or {}
            if "grp" not in d:
                c.setData(0, Qt.UserRole, {**d, "grp": grp})

    def refresh_all(self) -> None:
        self._refresh_folders()
        self._refresh_network()
        self._refresh_cloud()
        self._refresh_recent()
        self._refresh_drives()

    def note_place(self, path: Path) -> None:
        recent_add("orte", path)
        self._refresh_recent()

    def note_file(self, path: Path) -> None:
        recent_add("dateien", path)
        self._refresh_recent()

    def _refresh_recent(self) -> None:
        section = self._sections[self.SECTION_RECENT]
        section.takeChildren()
        d = recent_load()
        for titel, icon, art in (("Zuletzt geöffnete Dateien", "document-open-recent", "dateien"), ("Zuletzt verwendete Orte", "folder-open-recent", "orte")):
            eltern = QTreeWidgetItem([titel])
            eltern.setIcon(0, QIcon.fromTheme(icon))
            eltern.setSizeHint(0, QSize(0, 30))
            eltern.setData(0, Qt.UserRole, {"kind": "toggle"})
            section.addChild(eltern)
            for pfad in d[art]:
                pf = Path(pfad)
                if not pf.exists():
                    continue
                kind = "path" if art == "orte" else "file"
                kind_item = QTreeWidgetItem(["    " + (pf.name or str(pf))])
                kind_item.setToolTip(0, str(pf))
                kind_item.setSizeHint(0, QSize(0, 26))
                kind_item.setData(0, Qt.UserRole, {"kind": kind, "path": str(pf)})
                eltern.addChild(kind_item)

    # ----------------------------------------------------------------
    # Ordner (Home + XDG-Standardordner: Schreibtisch/Dokumente/...)
    # ----------------------------------------------------------------

    def _refresh_folders(self) -> None:
        section = self._sections[self.SECTION_FOLDERS]
        section.takeChildren()
        for label, path in list_standard_folders():
            item = QTreeWidgetItem([label])
            item.setIcon(0, QIcon.fromTheme(self.ICONS.get(label, "folder")))
            item.setToolTip(0, str(path))
            item.setSizeHint(0, QSize(0, 30))
            item.setData(0, Qt.UserRole, {"kind": "path", "path": str(path)})
            section.addChild(item)
        for path in self.bookmarks:
            item = QTreeWidgetItem([path.name or str(path)])
            item.setIcon(0, QIcon.fromTheme("folder-bookmark"))
            item.setToolTip(0, str(path))
            item.setSizeHint(0, QSize(0, 30))
            item.setData(0, Qt.UserRole, {"kind": "path", "path": str(path), "fav": True})
            section.addChild(item)
        trash = Path.home() / ".local/share/Trash/files"
        if trash.is_dir():
            item = QTreeWidgetItem(["Papierkorb"])
            item.setIcon(0, QIcon.fromTheme("user-trash"))
            item.setSizeHint(0, QSize(0, 30))
            item.setData(0, Qt.UserRole, {"kind": "path", "path": str(trash)})
            section.addChild(item)

    def _refresh_favorites(self) -> None:
        self._refresh_folders()

    def _add_path(self, path: Path) -> None:
        if path not in self.bookmarks:
            self.bookmarks.append(path)
            save_bookmarks(self.bookmarks)
            self._refresh_folders()

    def add_current(self) -> None:
        path = self.get_active_dir()
        if path not in self.bookmarks:
            self.bookmarks.append(path)
            save_bookmarks(self.bookmarks)
            self._refresh_favorites()

    def _remove_favorite(self, path: Path) -> None:
        if path in self.bookmarks:
            self.bookmarks.remove(path)
            save_bookmarks(self.bookmarks)
            self._refresh_favorites()

    # ----------------------------------------------------------------
    # Laufwerke
    # ----------------------------------------------------------------

    def _refresh_drives(self) -> None:
        section = self._sections[self.SECTION_DRIVES]
        section.takeChildren()
        for label, path, device in list_drive_places():
            item = QTreeWidgetItem([""])
            item.setToolTip(0, str(path))
            item.setSizeHint(0, QSize(0, 42))
            item.setData(0, Qt.UserRole, {"kind": "path", "path": str(path), "device": device})
            section.addChild(item)
            box = QWidget()
            box.setAttribute(Qt.WA_TransparentForMouseEvents)
            v = QVBoxLayout(box)
            v.setContentsMargins(10, 2, 10, 4)
            v.setSpacing(3)
            zeile = QHBoxLayout()
            zeile.setSpacing(8)
            ikon = QLabel()
            ikon.setPixmap(QIcon.fromTheme("drive-harddisk").pixmap(22, 22))
            zeile.addWidget(ikon)
            zeile.addWidget(QLabel(label), 1)
            v.addLayout(zeile)
            balken = QProgressBar()
            balken.setTextVisible(False)
            balken.setFixedHeight(4)
            try:
                nutzung = shutil.disk_usage(path)
                balken.setValue(int(nutzung.used * 100 / nutzung.total) if nutzung.total else 0)
                item.setToolTip(0, f"{path}\n{format_kib(nutzung.free)} frei von {format_kib(nutzung.total)}")
            except OSError:
                balken.setValue(0)
            v.addWidget(balken)
            self.tree.setItemWidget(item, 0, box)

    def _unmount_drive(self, device: str) -> None:
        if not device:
            QMessageBox.information(self, "Nicht möglich", "Kein Gerätepfad bekannt.")
            return
        try:
            result = subprocess.run(
                ["udisksctl", "unmount", "-b", device], capture_output=True, text=True, timeout=15,
            )
        except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
            QMessageBox.warning(self, "Fehler", str(exc))
            return
        if result.returncode != 0:
            QMessageBox.warning(self, "Aushängen fehlgeschlagen", result.stderr.strip() or "Unbekannter Fehler")
        self._refresh_drives()

    # ----------------------------------------------------------------
    # Netzwerk
    # ----------------------------------------------------------------

    def _refresh_network(self) -> None:
        section = self._sections[self.SECTION_REMOTE]
        self._clear_group(section, "network")
        connect_item = QTreeWidgetItem(["Netzwerk verbinden …"])
        connect_item.setIcon(0, QIcon.fromTheme("network-workgroup"))
        connect_item.setSizeHint(0, QSize(0, 30))
        connect_item.setData(0, Qt.UserRole, {"kind": "action", "action": "connect_network"})
        section.addChild(connect_item)
        root = gvfs_root()
        if root.is_dir():
            for entry in sorted(root.iterdir()):
                if entry.name.startswith(("google-drive:", "onedrive:", "owncloud:")):
                    continue  # eigener Cloud-Abschnitt zeigt diese
                item = QTreeWidgetItem([humanize_gvfs_name(entry.name)])
                item.setIcon(0, QIcon.fromTheme("folder-remote"))
                item.setSizeHint(0, QSize(0, 30))
                item.setToolTip(0, str(entry))
                item.setData(0, Qt.UserRole, {"kind": "path", "path": str(entry), "gio_mount": True})
                section.addChild(item)
        self._tag_new(section, "network")

    def _connect_network(self) -> None:
        dialog = NetworkConnectDialog(self)
        if dialog.exec() != QDialog.Accepted:
            return
        uri = dialog.build_uri()
        if not uri:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            result = subprocess.run(["gio", "mount", uri], capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Zeitüberschreitung", "Verbindung hat zu lange gedauert (Adresse/Zugangsdaten prüfen).")
            return
        except FileNotFoundError:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "gio fehlt", "Das Kommando 'gio' wurde nicht gefunden (Paket glib2).")
            return
        QApplication.restoreOverrideCursor()
        if result.returncode != 0:
            QMessageBox.warning(self, "Verbindung fehlgeschlagen", result.stderr.strip() or "Unbekannter Fehler")
            return
        self._refresh_network()

    def _unmount_gio_path(self, path: Path) -> None:
        try:
            result = subprocess.run(["gio", "mount", "-u", str(path)], capture_output=True, text=True, timeout=15)
        except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
            QMessageBox.warning(self, "Fehler", str(exc))
            return
        if result.returncode != 0:
            QMessageBox.warning(self, "Trennen fehlgeschlagen", result.stderr.strip() or "Unbekannter Fehler")
        self._refresh_network()
        self._refresh_cloud()

    # ----------------------------------------------------------------
    # Cloud (Google Drive via GNOME Online Accounts — kein Drittool,
    # dieselbe Technik wie bei Nautilus: gnome-control-center zum
    # Verbinden, gio zum Mounten, GVFS-FUSE macht den Mount für fm wie
    # jeden normalen Ordner durchsuchbar)
    # ----------------------------------------------------------------

    def _refresh_cloud(self) -> None:
        section = self._sections[self.SECTION_REMOTE]
        self._clear_group(section, "cloud")
        any_entries = False

        for remote, backend_type, display_name in list_rclone_cloud_remotes():
            if backend_type == "gphotos":
                # Google Fotos: kein Live-Mount (Auflisten ist zu langsam),
                # stattdessen echte lokale Kopie nach ~/Bilder/Google Fotos.
                label = f"{display_name} — {remote} (rclone, Sync nach Bilder)"
                action_data = {"kind": "action", "action": "open_rclone_sync", "remote": remote}
            else:
                mounted = rclone_is_mounted(remote)
                label = f"{display_name} — {remote} (rclone){' ●' if mounted else ''}"
                action_data = {"kind": "action", "action": "open_rclone", "remote": remote}
            item = QTreeWidgetItem([label])
            item.setIcon(0, QIcon.fromTheme("folder-cloud"))
            item.setSizeHint(0, QSize(0, 30))
            item.setData(0, Qt.UserRole, action_data)
            section.addChild(item)
            any_entries = True

        for account_id, label in list_google_accounts():
            item = QTreeWidgetItem([f"Google Drive — {label} (GOA)"])
            item.setIcon(0, QIcon.fromTheme("folder-cloud"))
            item.setSizeHint(0, QSize(0, 30))
            item.setData(0, Qt.UserRole, {"kind": "action", "action": "open_google", "account_id": account_id})
            section.addChild(item)
            any_entries = True

        if not any_entries:
            item = QTreeWidgetItem(["Google Drive verbinden …"])
            item.setIcon(0, QIcon.fromTheme("folder-cloud"))
            item.setSizeHint(0, QSize(0, 30))
            item.setData(0, Qt.UserRole, {"kind": "action", "action": "connect_google"})
            section.addChild(item)
        self._tag_new(section, "cloud")

    def _connect_google(self) -> None:
        if shutil.which("gnome-control-center") is None:
            QMessageBox.information(
                self, "Nicht verfügbar",
                "gnome-control-center ist nicht installiert — Google-Konto kann nicht "
                "eingerichtet werden (Paket: gnome-control-center).",
            )
            return
        # gnome-control-center verweigert den Start außerhalb von GNOME/Unity
        # ("Running gnome-control-center is only supported under GNOME and
        # Unity, exiting") — auf KDE/Xfce/etc. bricht es sonst sofort und
        # lautlos ab, ohne dass sich ein Fenster öffnet. XDG_CURRENT_DESKTOP
        # für den Aufruf zu überschreiben ist der verbreitete Workaround
        # dafür; der Online-Accounts-Dienst (goa-daemon) selbst läuft
        # Desktop-unabhängig.
        env = os.environ.copy()
        env["XDG_CURRENT_DESKTOP"] = "GNOME"
        subprocess.Popen(["gnome-control-center", "online-accounts"], env=env)
        QMessageBox.information(
            self, "Google-Konto verbinden",
            "Richte dein Google-Konto im sich öffnenden Fenster ein. Danach hier oben "
            "auf ⟳ (Aktualisieren) klicken, um Google Drive in der Orte-Leiste zu sehen.",
        )

    def _open_google(self, account_id: str) -> None:
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            subprocess.run(
                ["gio", "mount", f"google-drive://{account_id}/"],
                capture_output=True, text=True, timeout=30,
            )
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        QApplication.restoreOverrideCursor()
        mount = find_gvfs_mount("google-drive:")
        if mount is not None:
            self.navigate_callback(mount)
        elif gvfs_root().is_dir():
            self.navigate_callback(gvfs_root())
        else:
            QMessageBox.warning(self, "Nicht gefunden", "Google Drive konnte nicht gemountet werden.")

    def _open_rclone(self, remote: str) -> None:
        mount_dir = rclone_mount_dir(remote)
        was_mounted = rclone_is_mounted(remote)
        if not was_mounted:
            ensure_rclone_service(remote)
            # enable, nicht nur start: der Mount wird damit ein dauerhafter
            # Systemdienst, der automatisch bei der Anmeldung kommt — nicht
            # nur etwas, das fm bei Bedarf wegklickt-mountet.
            subprocess.run(
                ["systemctl", "--user", "enable", "--now", rclone_service_name(remote)],
                capture_output=True, timeout=15,
            )
            self._refresh_cloud()
            # Harte Fehlschläge (z.B. rclone-Binary fehlt) zeigen sich sofort
            # im Service-Status — das lohnt sich, unmittelbar zu prüfen,
            # statt den Nutzer 45s auf ein leeres Verzeichnis starren zu
            # lassen. Eine lange Google-Listing-Zeit dagegen ist normal und
            # kein Fehler, dafür ist der Poller unten da.
            time.sleep(0.5)
            status = subprocess.run(
                ["systemctl", "--user", "is-active", rclone_service_name(remote)],
                capture_output=True, text=True, timeout=10,
            )
            if status.stdout.strip() == "failed":
                QMessageBox.warning(
                    self, "Mount fehlgeschlagen",
                    f"Konnte {remote}: nicht mounten. Details: "
                    f"journalctl --user -u {rclone_service_name(remote)}",
                )
                return
        self.navigate_callback(mount_dir)
        if not was_mounted:
            # Das eigentliche Verzeichnislisting von Google kann je nach
            # Rate-Limit auf rclones geteiltem Client mehrere -zig Sekunden
            # dauern — NICHT blockierend abwarten (fühlt sich wie ein
            # Einfrieren an), sondern per Timer im Hintergrund pollen und
            # erneut navigieren, sobald wirklich Inhalt da ist. fm bleibt
            # währenddessen voll bedienbar.
            self._poll_rclone_ready(remote, attempts=0)

    def _poll_rclone_ready(self, remote: str, attempts: int) -> None:
        mount_dir = rclone_mount_dir(remote)
        try:
            has_content = rclone_is_mounted(remote) and any(mount_dir.iterdir())
        except OSError:
            has_content = False
        if has_content:
            self.navigate_callback(mount_dir)
            self._refresh_cloud()
            return
        if attempts >= 90:  # ~45s bei 0.5s Abstand, dann aufgeben (still)
            return
        QTimer.singleShot(500, lambda: self._poll_rclone_ready(remote, attempts + 1))

    def _disconnect_rclone(self, remote: str) -> None:
        # disable, nicht nur stop — sonst kommt der Mount beim nächsten
        # Login automatisch wieder (siehe enable in _open_rclone).
        subprocess.run(
            ["systemctl", "--user", "disable", "--now", rclone_service_name(remote)],
            capture_output=True, timeout=15,
        )
        self._refresh_cloud()

    def _open_rclone_sync(self, remote: str) -> None:
        target_dir = rclone_sync_target_dir()
        ensure_rclone_sync_service(remote, "media/all", target_dir)
        # Timer aktivieren (täglich neu synchronisieren) UND den ersten
        # Lauf sofort anstoßen — --no-block, weil ein Oneshot-Service
        # sonst den Aufrufer bis zum fertigen Durchlauf blockiert, bei
        # einer großen Fotobibliothek potenziell sehr lange.
        subprocess.run(
            ["systemctl", "--user", "enable", "--now", rclone_sync_timer_name(remote)],
            capture_output=True, timeout=15,
        )
        subprocess.run(
            ["systemctl", "--user", "start", "--no-block", rclone_sync_service_name(remote)],
            capture_output=True, timeout=15,
        )
        self.navigate_callback(target_dir)

    # ----------------------------------------------------------------
    # Gemeinsame Klick-/Kontextmenü-Behandlung
    # ----------------------------------------------------------------

    def _on_item_clicked(self, item: QTreeWidgetItem, _column: int) -> None:
        data = item.data(0, Qt.UserRole)
        if not data:
            return
        if data["kind"] == "toggle":
            item.setExpanded(not item.isExpanded())
        elif data["kind"] == "file":
            path = Path(data["path"])
            if path.exists():
                self.open_file_callback(path)
        elif data["kind"] == "path":
            path = Path(data["path"])
            if path.is_dir():
                self.navigate_callback(path)
        elif data["kind"] == "action":
            action = data["action"]
            if action == "connect_network":
                self._connect_network()
            elif action == "connect_google":
                self._connect_google()
            elif action == "open_google":
                self._open_google(data["account_id"])
            elif action == "open_rclone":
                self._open_rclone(data["remote"])
            elif action == "open_rclone_sync":
                self._open_rclone_sync(data["remote"])

    def _show_context_menu(self, pos) -> None:
        item = self.tree.itemAt(pos)
        if item is None or item.parent() is None:
            return  # Kopfzeilen haben kein Kontextmenü
        data = item.data(0, Qt.UserRole)
        if not data:
            return
        menu = QMenu(self)
        if data.get("fav"):
            menu.addAction("Entfernen", lambda: self._remove_favorite(Path(data["path"])))
        elif "device" in data:
            menu.addAction("Aushängen", lambda: self._unmount_drive(data.get("device", "")))
        elif data.get("grp") == "network" and data["kind"] == "path":
            menu.addAction("Trennen", lambda: self._unmount_gio_path(Path(data["path"])))
        elif data.get("grp") == "cloud" and data.get("action") == "open_rclone":
            menu.addAction("Trennen", lambda: self._disconnect_rclone(data["remote"]))
        elif data["kind"] == "path" and not data.get("fav") and data.get("grp") is None and item.parent() is self._sections[self.SECTION_FOLDERS]:
            menu.addAction("Zu Favoriten hinzufügen", lambda: self._add_path(Path(data["path"])))
        if not menu.isEmpty():
            menu.exec(self.tree.viewport().mapToGlobal(pos))


def terminal_befehl(ziel: Path) -> tuple[str, list[str]] | None:
    """Welches Terminal im Ordner `ziel` gestartet wird: zuerst Visual Death Term, dann der Systemstandard, dann Konsole."""
    for programm, argumente in (("visual-death-term", ["--ordner", str(ziel)]),
                                ("x-terminal-emulator", []),
                                ("konsole", ["--workdir", str(ziel)])):
        exe = shutil.which(programm)
        if exe:
            return exe, argumente
    return None


class FilePane(QWidget):
    def __init__(self, start_path: Path, status_callback, clipboard: Clipboard, parent=None):
        super().__init__(parent)
        self.current_path = start_path
        self._status_callback = status_callback
        self.clipboard = clipboard
        self.sibling: "FilePane | None" = None  # anderes Pane, für Auto-Refresh
        self.on_navigated: list = []     # Rückrufe (pane, pfad) nach jedem Ordnerwechsel
        self.on_file_opened: list = []   # Rückrufe (pfad) beim Öffnen einer Datei
        self.on_view_mode: list = []     # Rückrufe (modus) beim Umschalten der Ansicht
        self._hist: list[Path] = []
        self._hpos = -1
        self._folder_stats = (0, 0, 0)   # Ordner, Dateien, Bytes
        self._show_hidden = False

        self.model = QFileSystemModel(self)
        self.model.setRootPath(QDir.rootPath())
        self.model.setFilter(QDir.AllEntries | QDir.NoDotAndDotDot)  # wie Dolphin: Versteckte erst auf Wunsch (Strg+H)
        self.model.setReadOnly(False)  # Standard ist True -> Umbenennen (F2) wird verweigert
        self.model.setIconProvider(ThumbnailIconProvider())

        # Geteiltes Selection-Model: beide Views (Liste + Kacheln) tragen
        # exakt dieselbe Auswahl mit, auch beim Umschalten dazwischen.
        self.selection_model = QItemSelectionModel(self.model)

        self.view = FileTreeView(self)  # Listenansicht (Details, Spalten)
        self.view.fm_pane = self
        self.view.setModel(self.model)
        self.view.setSelectionModel(self.selection_model)
        self.view.setRootIndex(self.model.index(str(start_path)))
        self.view.setSortingEnabled(True)
        self.view.sortByColumn(0, Qt.AscendingOrder)
        self.view.setAlternatingRowColors(True)
        self.view.setUniformRowHeights(True)
        self.view.setColumnWidth(0, 260)
        self.view.setIconSize(QSize(22, 22))
        self.view.setSelectionMode(QTreeView.ExtendedSelection)
        self.view.setDragEnabled(True)
        self.view.setAcceptDrops(True)
        self.view.setDropIndicatorShown(True)
        self.view.setDragDropMode(QAbstractItemView.DragDrop)
        self.view.doubleClicked.connect(self._on_double_click)
        self.view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self._show_context_menu)

        self.grid_view = FileListView(self)  # Kachelansicht (Icons/Thumbnails)
        self.grid_view.fm_pane = self
        self.grid_view.setModel(self.model)
        self.grid_view.setSelectionModel(self.selection_model)
        self.grid_view.setRootIndex(self.model.index(str(start_path)))
        self.grid_view.setViewMode(QListView.IconMode)
        self.grid_view.setIconSize(QSize(64, 64))
        self.grid_view.setGridSize(QSize(140, 108))
        self.grid_view.setResizeMode(QListView.Adjust)
        self.grid_view.setMovement(QListView.Static)
        self.grid_view.setSpacing(8)
        self.grid_view.setWordWrap(True)
        self.grid_view.setSelectionMode(QListView.ExtendedSelection)
        self.grid_view.setDragEnabled(True)
        self.grid_view.setAcceptDrops(True)
        self.grid_view.setDropIndicatorShown(True)
        self.grid_view.setDragDropMode(QAbstractItemView.DragDrop)
        self.grid_view.doubleClicked.connect(self._on_double_click)
        self.grid_view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.grid_view.customContextMenuRequested.connect(self._show_context_menu)

        self.selection_model.selectionChanged.connect(self._update_status)

        self.view_stack = QStackedWidget(self)
        self.view_stack.addWidget(self.view)       # Index 0 = Liste
        self.view_stack.addWidget(self.grid_view)  # Index 1 = Kacheln

        # Tabs teilen sich Modell und Views dieses Panes (leichtgewichtig:
        # ein Tab ist im Kern nur ein gemerkter Pfad + Tab-Titel, kein
        # zweiter kompletter View-Baum) — Tab wechseln heißt intern
        # einfach navigate_to() auf den gemerkten Pfad.
        self.tabs: list[Path] = [start_path]
        self._switching_tab = False
        self.tab_bar = QTabBar(self)
        self.tab_bar.setTabsClosable(True)
        self.tab_bar.setMovable(True)
        self.tab_bar.setExpanding(False)
        self.tab_bar.setDrawBase(False)
        self.tab_bar.addTab(start_path.name or str(start_path))
        self.tab_bar.currentChanged.connect(self._on_tab_changed)
        self.tab_bar.tabCloseRequested.connect(self._close_tab)
        self.tab_bar.tabMoved.connect(self._on_tab_moved)

        new_tab_btn = QToolButton(self)
        new_tab_btn.setText("+")
        new_tab_btn.setToolTip("Neuer Tab (Strg+T)")
        new_tab_btn.setAutoRaise(True)
        new_tab_btn.clicked.connect(self.new_tab)

        self.tab_row_widget = QWidget(self)
        tab_row = QHBoxLayout(self.tab_row_widget)
        tab_row.setContentsMargins(0, 0, 0, 0)
        tab_row.setSpacing(0)
        tab_row.addWidget(self.tab_bar, 1)
        tab_row.addWidget(new_tab_btn)
        self.tab_row_widget.setVisible(False)

        self.breadcrumb = BreadcrumbBar(self.navigate_to, self)

        self.breadcrumb.setVisible(False)  # im Einzelmodus sitzt die Pfadleiste oben im Fenster

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.tab_row_widget)
        layout.addWidget(self.breadcrumb)
        layout.addWidget(self.view_stack)

        # WICHTIG: Shortcuts hängen an self (dem ganzen Pane), nicht an
        # self.view — sonst feuern sie nicht mehr, sobald die Kachelansicht
        # den Fokus hat statt der Liste. Kontext bleibt
        # WidgetWithChildrenShortcut: ohne das ist der Default
        # WindowShortcut, und zwei Panes mit identischen Shortcuts im
        # selben Fenster wären für Qt "ambiguous" — dann feuert KEINER
        # von beiden mehr, ohne Fehlermeldung.
        def _bind(key: str, slot):
            sc = QShortcut(QKeySequence(key), self, activated=slot)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            return sc

        _bind("Backspace", self.go_up)
        _bind("F5", self.refresh)
        _bind("F7", self.new_project)
        _bind("F3", self.preview_selection)
        _bind("F2", self.rename_selection)
        _bind("Delete", self.delete_selection)
        _bind("Ctrl+C", self.copy_selection)
        _bind("Ctrl+X", self.cut_selection)
        _bind("Ctrl+V", self.paste)
        _bind("Ctrl+F", self.open_search)
        _bind("Ctrl+T", self.new_tab)
        _bind("Ctrl+W", lambda: self._close_tab(self.tab_bar.currentIndex()))
        _bind("Ctrl+Tab", lambda: self._cycle_tab(1))
        _bind("Ctrl+Shift+Tab", lambda: self._cycle_tab(-1))

        self.navigate_to(start_path)

    def _active_view(self):
        return self.grid_view if self.view_stack.currentWidget() is self.grid_view else self.view

    def _set_view_mode(self, mode: str) -> None:
        if mode == "grid":
            self.view_stack.setCurrentWidget(self.grid_view)
        else:
            self.view_stack.setCurrentWidget(self.view)
        for cb in self.on_view_mode:
            cb(mode)

    def set_show_hidden(self, an: bool) -> None:
        f = QDir.AllEntries | QDir.NoDotAndDotDot
        self._show_hidden = an
        self.model.setFilter(f | QDir.Hidden if an else f)
        self.refresh()

    def view_mode(self) -> str:
        return "grid" if self.view_stack.currentWidget() is self.grid_view else "list"

    def set_icon_size(self, groesse: int) -> None:
        self.grid_view.setIconSize(QSize(groesse, groesse))
        self.grid_view.setGridSize(QSize(int(groesse * 2.2) + 12, groesse + 44))
        self.view.setIconSize(QSize(max(16, groesse // 3), max(16, groesse // 3)))

    def go_back(self) -> None:
        if self._hpos > 0:
            self._hpos -= 1
            self.navigate_to(self._hist[self._hpos], _verlauf=True)

    def go_forward(self) -> None:
        if self._hpos < len(self._hist) - 1:
            self._hpos += 1
            self.navigate_to(self._hist[self._hpos], _verlauf=True)

    def can_back(self) -> bool:
        return self._hpos > 0

    def can_forward(self) -> bool:
        return self._hpos < len(self._hist) - 1

    def navigate_to(self, path: Path, _verlauf: bool = False) -> None:
        if not path.is_dir():
            return
        if not _verlauf and not (self._hist and self._hist[self._hpos] == path):
            del self._hist[self._hpos + 1:]
            self._hist.append(path)
            self._hpos = len(self._hist) - 1
        self.current_path = path
        self._folder_stats = self._scan_folder(path, self._show_hidden)
        index = self.model.index(str(path))
        self.view.setRootIndex(index)
        self.grid_view.setRootIndex(index)
        self.breadcrumb.set_path(path)
        self._update_status()
        for cb in self.on_navigated:
            cb(self, path)

        # Beim Wechseln über die Tab-Leiste selbst (_on_tab_changed) NICHT
        # zurückschreiben — sonst würde jeder Tab beim Anklicken auf den
        # zuletzt aktiven Pfad überschrieben statt seinen eigenen zu zeigen.
        if not self._switching_tab and self.tabs:
            idx = self.tab_bar.currentIndex()
            if 0 <= idx < len(self.tabs):
                self.tabs[idx] = path
                self.tab_bar.setTabText(idx, path.name or str(path))

    # ----------------------------------------------------------------
    # Tabs
    # ----------------------------------------------------------------

    def new_tab(self) -> None:
        path = self.current_path
        self.tabs.append(path)
        index = self.tab_bar.addTab(path.name or str(path))
        self.tab_bar.setCurrentIndex(index)
        self.tab_row_widget.setVisible(len(self.tabs) > 1)

    def _on_tab_changed(self, index: int) -> None:
        if index < 0 or index >= len(self.tabs):
            return
        self._switching_tab = True
        try:
            self.navigate_to(self.tabs[index])
        finally:
            self._switching_tab = False

    def _close_tab(self, index: int) -> None:
        if len(self.tabs) <= 1 or index < 0 or index >= len(self.tabs):
            return
        del self.tabs[index]
        self.tab_bar.removeTab(index)
        self.tab_row_widget.setVisible(len(self.tabs) > 1)

    def _on_tab_moved(self, from_index: int, to_index: int) -> None:
        path = self.tabs.pop(from_index)
        self.tabs.insert(to_index, path)

    def _cycle_tab(self, delta: int) -> None:
        if len(self.tabs) <= 1:
            return
        new_index = (self.tab_bar.currentIndex() + delta) % len(self.tabs)
        self.tab_bar.setCurrentIndex(new_index)

    def go_up(self) -> None:
        parent = self.current_path.parent
        if parent != self.current_path:
            self.navigate_to(parent)

    def refresh(self) -> None:
        self.navigate_to(self.current_path)

    def new_project(self) -> None:
        dialog = NewProjectDialog(self.current_path, self)
        if dialog.exec() == QDialog.Accepted:
            self.refresh()

    def _on_double_click(self, index: QModelIndex) -> None:
        path = Path(self.model.filePath(index))
        if path.is_dir():
            self.navigate_to(path)
        elif is_archive(path):
            ArchiveViewerDialog(path, self).exec()
        else:
            open_with_default_app(path)
            for cb in self.on_file_opened:
                cb(path)

    @staticmethod
    def _scan_folder(path: Path, hidden: bool = False) -> tuple[int, int, int]:
        ordner = dateien = groesse = 0
        try:
            with os.scandir(path) as it:
                for n, e in enumerate(it):
                    if n >= 50000:
                        break
                    if not hidden and e.name.startswith("."):
                        continue
                    try:
                        if e.is_dir(follow_symlinks=False):
                            ordner += 1
                        else:
                            dateien += 1
                            groesse += e.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
        except OSError:
            pass
        return ordner, dateien, groesse

    def _update_status(self) -> None:
        """Statuszeile wie in Dolphin: „3 Ordner, 9 Dateien (245,8 KiB)“, bei Auswahl „2 Dateien ausgewählt (10,2 KiB)“."""
        pfade = set(self._selected_paths())
        if pfade:
            o = sum(1 for x in pfade if x.is_dir())
            d = len(pfade) - o
            groesse = 0
            for x in pfade:
                try:
                    if not x.is_dir():
                        groesse += x.stat().st_size
                except OSError:
                    pass
            teile = []
            if o:
                teile.append(f"{o} Ordner" if o != 1 else "1 Ordner")
            if d:
                teile.append(f"{d} Dateien" if d != 1 else "1 Datei")
            text = ", ".join(teile) + " ausgewählt" + (f" ({format_kib(groesse)})" if d else "")
        else:
            o, d, groesse = self._folder_stats
            teile = []
            if o or not d:
                teile.append(f"{o} Ordner" if o != 1 else "1 Ordner")
            if d:
                teile.append(f"{d} Dateien" if d != 1 else "1 Datei")
            text = ", ".join(teile) + (f" ({format_kib(groesse)})" if d else "")
        self._status_callback(text)

    def focus_breadcrumb_edit(self) -> None:
        self.breadcrumb.focus_edit()

    def open_terminal_here(self) -> None:
        """Externes Terminal im aktuellen Ordner; ist genau ein Ordner markiert, dort."""
        ziel = self.current_path
        markiert = self._selected_paths()
        if len(markiert) == 1 and markiert[0].is_dir():
            ziel = markiert[0]
        befehl = terminal_befehl(ziel)
        if befehl is None:
            QMessageBox.warning(self, "Kein Terminal", "Es wurde kein Terminalprogramm gefunden.")
            return
        subprocess.Popen([befehl[0], *befehl[1]], cwd=str(ziel), start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def open_search(self) -> None:
        dialog = SearchDialog(self.current_path, self._jump_to_result, self)
        dialog.exec()

    def _jump_to_result(self, path: Path) -> None:
        target_dir = path.parent if path.is_file() else path
        self.navigate_to(target_dir)
        index = self.model.index(str(path))
        if index.isValid():
            self.selection_model.select(
                index, QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows
            )
            self.selection_model.setCurrentIndex(index, QItemSelectionModel.Current)
            self._active_view().scrollTo(index)

    # ----------------------------------------------------------------
    # Auswahl-Helper
    # ----------------------------------------------------------------

    def _selected_paths(self) -> list[Path]:
        # nicht selectedRows(): die Kachelansicht markiert nur Spalte 0, dann gilt dort keine Zeile als "ganz markiert"
        indexes = [i for i in self.selection_model.selectedIndexes() if i.column() == 0]
        return [Path(self.model.filePath(idx)) for idx in indexes]

    def _refresh_all(self) -> None:
        """Aktualisiert dieses Pane und (falls vorhanden) das andere —
        wichtig nach Operationen, die ein Verzeichnis treffen könnten,
        das gerade im jeweils anderen Pane angezeigt wird (v.a. Drag&Drop
        zwischen den Panes)."""
        self.refresh()
        if self.sibling is not None:
            self.sibling.refresh()

    # ----------------------------------------------------------------
    # Copy / Cut / Paste / Drag & Drop
    # ----------------------------------------------------------------

    def copy_selection(self) -> None:
        paths = self._selected_paths()
        if not paths:
            return
        self.clipboard.set(paths, "copy")
        self._status_callback(f"{len(paths)} Objekt(e) in die Zwischenablage kopiert")

    def cut_selection(self) -> None:
        paths = self._selected_paths()
        if not paths:
            return
        self.clipboard.set(paths, "cut")
        self._status_callback(f"{len(paths)} Objekt(e) zum Verschieben ausgeschnitten")

    def paste(self) -> None:
        quellen, art = self.clipboard.paths, self.clipboard.mode      # einmal lesen: kommt evtl. aus einem anderen Programm
        if not quellen:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        errors: list[str] = []
        try:
            for src in quellen:
                if not src.exists():
                    continue
                dest = unique_destination(self.current_path / src.name)
                try:
                    if art == "copy":
                        if src.is_dir():
                            shutil.copytree(src, dest)
                        else:
                            shutil.copy2(src, dest)
                    elif art == "cut":
                        shutil.move(str(src), str(dest))
                except Exception as exc:
                    errors.append(f"{src.name}: {exc}")
        finally:
            QApplication.restoreOverrideCursor()

        if art == "cut" and not errors:
            self.clipboard.clear()

        self._refresh_all()
        if errors:
            QMessageBox.warning(self, "Teilweise fehlgeschlagen", "\n".join(errors))

    def drop_items(self, sources: list[Path], target_dir: Path, copy: bool) -> None:
        """Ziel eines Drag&Drop-Vorgangs: kopiert oder verschiebt sources
        nach target_dir. Strg beim Loslassen = Kopieren, sonst
        Verschieben (analog Dolphin/Nautilus)."""
        if not sources:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        errors: list[str] = []
        try:
            for src in sources:
                if not src.exists():
                    continue
                if target_dir == src or src in target_dir.parents:
                    errors.append(f"{src.name}: Ziel liegt innerhalb der Quelle")
                    continue
                if src.parent == target_dir and not copy:
                    continue  # bereits hier abgelegt -> nichts zu tun
                dest = unique_destination(target_dir / src.name)
                try:
                    if copy:
                        if src.is_dir():
                            shutil.copytree(src, dest)
                        else:
                            shutil.copy2(src, dest)
                    else:
                        shutil.move(str(src), str(dest))
                except Exception as exc:
                    errors.append(f"{src.name}: {exc}")
        finally:
            QApplication.restoreOverrideCursor()

        self._refresh_all()
        if errors:
            QMessageBox.warning(self, "Teilweise fehlgeschlagen", "\n".join(errors))

    # ----------------------------------------------------------------
    # Archive: entpacken / packen
    # ----------------------------------------------------------------

    def open_archive(self) -> None:
        paths = self._selected_paths()
        if paths and is_archive(paths[0]):
            ArchiveViewerDialog(paths[0], self).exec()

    def extract_here(self) -> None:
        archives = [p for p in self._selected_paths() if is_archive(p)]
        if not archives:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        errors: list[str] = []
        try:
            for archive in archives:
                dest = unique_destination(self.current_path / archive_stem(archive))
                try:
                    extract_archive(archive, dest)
                except Exception as exc:
                    errors.append(f"{archive.name}: {exc}")
        finally:
            QApplication.restoreOverrideCursor()
        self._refresh_all()
        if errors:
            QMessageBox.warning(self, "Teilweise fehlgeschlagen", "\n".join(errors))

    def extract_to(self) -> None:
        archives = [p for p in self._selected_paths() if is_archive(p)]
        if not archives:
            return
        chosen = QFileDialog.getExistingDirectory(self, "Entpacken nach …", str(self.current_path))
        if not chosen:
            return
        target_base = Path(chosen)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        errors: list[str] = []
        try:
            for archive in archives:
                dest = unique_destination(target_base / archive_stem(archive))
                try:
                    extract_archive(archive, dest)
                except Exception as exc:
                    errors.append(f"{archive.name}: {exc}")
        finally:
            QApplication.restoreOverrideCursor()
        self._refresh_all()
        if errors:
            QMessageBox.warning(self, "Teilweise fehlgeschlagen", "\n".join(errors))

    def compress_selection(self, fmt: str) -> None:
        paths = self._selected_paths()
        if not paths:
            return
        suffix, _label = _COMPRESS_FORMATS[fmt]
        default_name = (paths[0].stem if len(paths) == 1 else "archiv") + suffix
        name, ok = QInputDialog.getText(self, "Archiv erstellen", "Dateiname:", text=default_name)
        if not ok or not name.strip():
            return
        dest = unique_destination(self.current_path / name.strip())
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            create_archive(paths, dest, fmt)
        except Exception as exc:
            QMessageBox.warning(self, "Fehler", str(exc))
        finally:
            QApplication.restoreOverrideCursor()
        self._refresh_all()

    # ----------------------------------------------------------------
    # Löschen (Papierkorb) / Umbenennen / Vorschau
    # ----------------------------------------------------------------

    def delete_selection(self) -> None:
        paths = self._selected_paths()
        if not paths:
            self._status_callback("Löschen: nichts ausgewählt")
            return
        names = ", ".join(p.name for p in paths[:5]) + (" …" if len(paths) > 5 else "")
        reply = QMessageBox.question(
            self, "In den Papierkorb verschieben?",
            f"{len(paths)} Objekt(e) in den Papierkorb verschieben?\n\n{names}",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        errors: list[str] = []
        for p in paths:
            try:
                move_to_trash(p)
            except Exception as exc:
                errors.append(f"{p.name}: {exc}")
        self._refresh_all()
        if errors:
            QMessageBox.warning(self, "Teilweise fehlgeschlagen", "\n".join(errors))

    def rename_selection(self) -> None:
        idx = self.selection_model.currentIndex()
        if idx.isValid():
            self._active_view().edit(idx)

    def preview_selection(self) -> None:
        paths = self._selected_paths()
        if not paths or paths[0].is_dir():
            return
        PreviewDialog(paths[0], self).exec()

    def edit_permissions(self) -> None:
        paths = self._selected_paths()
        if not paths:
            return
        dialog = PermissionsDialog(paths, self)
        if dialog.exec() != QDialog.Accepted:
            return

        mode = dialog.selected_mode()
        wanted_uid = _resolve_uid(dialog.selected_owner())
        wanted_gid = _resolve_gid(dialog.selected_group())

        targets: list[Path] = []
        for p in paths:
            targets.append(p)
            if dialog.is_recursive() and p.is_dir():
                targets.extend(p.rglob("*"))

        errors: list[str] = []
        for target in targets:
            try:
                os.chmod(target, mode)
            except Exception as exc:
                errors.append(f"{target.name} (Rechte): {exc}")

            try:
                st = target.stat()
            except OSError:
                continue
            # Nur tatsächlich abweichende IDs setzen — chown auf die
            # bereits vorhandene eigene uid schlägt bei normalen Nutzern
            # mit "Operation not permitted" fehl (POSIX _POSIX_CHOWN_RESTRICTED),
            # auch wenn sich am Ergebnis nichts ändern würde.
            chown_uid = wanted_uid if wanted_uid not in (-1, st.st_uid) else -1
            chown_gid = wanted_gid if wanted_gid not in (-1, st.st_gid) else -1
            if chown_uid != -1 or chown_gid != -1:
                try:
                    os.chown(target, chown_uid, chown_gid)
                except Exception as exc:
                    errors.append(f"{target.name} (Besitzer): {exc}")

        self._refresh_all()
        if errors:
            shown = errors[:20]
            if len(errors) > 20:
                shown.append(f"… und {len(errors) - 20} weitere")
            QMessageBox.warning(self, "Teilweise fehlgeschlagen", "\n".join(shown))

    def create_folder(self) -> None:
        name, ok = QInputDialog.getText(self, "Neuer Ordner", "Name:")
        if ok and name.strip():
            try:
                (self.current_path / name.strip()).mkdir()
                self._refresh_all()
            except Exception as exc:
                QMessageBox.warning(self, "Fehler", str(exc))

    # ----------------------------------------------------------------
    # Kontextmenü
    # ----------------------------------------------------------------

    def _show_context_menu(self, pos) -> None:
        source_view = self.sender()

        # Standard-Dateimanager-Verhalten: Rechtsklick auf ein Element,
        # das (noch) nicht ausgewählt ist, wählt es aus, statt auf einer
        # evtl. veralteten/verlorenen Auswahl zu operieren. Ohne das
        # konnten Kontextmenü-Aktionen "leer" wirken, wenn die Auswahl
        # zwischenzeitlich nicht sauber im Selection-Model ankam.
        index_at_pos = source_view.indexAt(pos)
        if index_at_pos.isValid() and not self.selection_model.isSelected(index_at_pos.siblingAtColumn(0)):
            self.selection_model.select(
                index_at_pos,
                QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows,
            )
            self.selection_model.setCurrentIndex(index_at_pos, QItemSelectionModel.Current)

        selected_paths = self._selected_paths()
        archives = [p for p in selected_paths if is_archive(p)]

        menu = QMenu(self)
        menu.addAction("Vorschau (F3)", self.preview_selection)
        menu.addAction("Suchen (Strg+F)", self.open_search)
        if archives:
            menu.addSeparator()
            if len(archives) == 1:
                menu.addAction("Archiv öffnen", self.open_archive)
            menu.addAction("Hier entpacken", self.extract_here)
            menu.addAction("Entpacken nach …", self.extract_to)
        menu.addSeparator()
        menu.addAction("Ausschneiden (Strg+X)", self.cut_selection)
        menu.addAction("Kopieren (Strg+C)", self.copy_selection)
        paste_action = menu.addAction("Einfügen (Strg+V)", self.paste)
        paste_action.setEnabled(bool(self.clipboard.paths))
        menu.addSeparator()
        menu.addAction("Umbenennen (F2)", self.rename_selection)
        menu.addAction("Löschen (Entf)", self.delete_selection)
        if selected_paths:
            menu.addAction("Rechte & Eigentümer …", self.edit_permissions)
            menu.addSeparator()
            compress_menu = menu.addMenu("Komprimieren zu …")
            for fmt, (_suffix, label) in _COMPRESS_FORMATS.items():
                compress_menu.addAction(label, lambda checked=False, f=fmt: self.compress_selection(f))
        menu.addSeparator()
        menu.addAction("Neuer Ordner", self.create_folder)
        menu.addAction("Neues Projekt (F7)", self.new_project)
        menu.addAction("Terminal hier öffnen", self.open_terminal_here)
        menu.addSeparator()
        menu.addAction("Neuer Tab (Strg+T)", self.new_tab)
        menu.exec(source_view.viewport().mapToGlobal(pos))


# --------------------------------------------------------------------------
# Eingebettetes Terminal (echtes pty + ANSI-Emulation über pyte)
# --------------------------------------------------------------------------
#
# QProcess+Pipes reicht hier nicht: interaktive Programme (vim, htop, less,
# Passwort-Prompts) brauchen ein echtes pty mit Zeilendisziplin, Farben und
# Cursor-Steuerung. Deshalb pty.fork() (echtes Kind-Pty, keine Bibliothek
# nötig) + pyte (reiner Python-VT100/ANSI-Interpreter) für den Bildschirm-
# puffer, den wir selbst als Zeichengitter zeichnen.

_ANSI_BASE = {
    "black": (0, 0, 0), "red": (205, 49, 49), "green": (13, 188, 121),
    "brown": (229, 229, 16), "yellow": (229, 229, 16), "blue": (36, 114, 200),
    "magenta": (188, 63, 188), "cyan": (17, 168, 205), "white": (229, 229, 229),
}
_ANSI_BRIGHT = {
    "black": (102, 102, 102), "red": (241, 76, 76), "green": (35, 209, 139),
    "brown": (245, 245, 67), "yellow": (245, 245, 67), "blue": (59, 142, 234),
    "magenta": (214, 112, 214), "cyan": (41, 184, 219), "white": (255, 255, 255),
}
_ANSI_256_TABLE = (
    [_ANSI_BASE[n] for n in ("black", "red", "green", "brown", "blue", "magenta", "cyan", "white")]
    + [_ANSI_BRIGHT[n] for n in ("black", "red", "green", "brown", "blue", "magenta", "cyan", "white")]
)


def _color_from_256(index: int) -> tuple[int, int, int]:
    if index < 16:
        return _ANSI_256_TABLE[index]
    if index < 232:
        index -= 16
        r, g, b = index // 36, (index % 36) // 6, index % 6
        scale = lambda v: 0 if v == 0 else 55 + v * 40
        return (scale(r), scale(g), scale(b))
    gray = 8 + (index - 232) * 10
    return (gray, gray, gray)


def _resolve_terminal_color(value, bold: bool, default_rgb: tuple[int, int, int]) -> QColor:
    if value in (None, "default"):
        return QColor(*default_rgb)
    if isinstance(value, str) and value.isdigit():
        return QColor(*_color_from_256(int(value)))
    if value in _ANSI_BASE:
        table = _ANSI_BRIGHT if bold else _ANSI_BASE
        return QColor(*table[value])
    return QColor(*default_rgb)


_TERMINAL_KEY_SEQUENCES = {
    Qt.Key_Up: b"\x1b[A",
    Qt.Key_Down: b"\x1b[B",
    Qt.Key_Right: b"\x1b[C",
    Qt.Key_Left: b"\x1b[D",
    Qt.Key_Home: b"\x1b[H",
    Qt.Key_End: b"\x1b[F",
    Qt.Key_Insert: b"\x1b[2~",
    Qt.Key_Delete: b"\x1b[3~",
    Qt.Key_PageUp: b"\x1b[5~",
    Qt.Key_PageDown: b"\x1b[6~",
    Qt.Key_Backspace: b"\x7f",
    Qt.Key_Tab: b"\t",
    Qt.Key_Return: b"\r",
    Qt.Key_Enter: b"\r",
    Qt.Key_Escape: b"\x1b",
}


class TerminalWidget(QWidget):
    """Ein Terminal-Emulator-Widget: echte Shell über pty.fork(), Bildschirm-
    interpretation über pyte, Rendering von Hand (kein fertiges Qt-Terminal-
    Widget für PySide6 verfügbar)."""

    def __init__(self, start_path: Path, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.setCursor(Qt.IBeamCursor)

        self._font = QFont("DejaVu Sans Mono")
        self._font.setStyleHint(QFont.Monospace)
        self._font.setPointSize(11)
        self._bold_font = QFont(self._font)
        self._bold_font.setBold(True)
        metrics = QFontMetrics(self._font)
        self._cell_w = max(1, metrics.horizontalAdvance("M"))
        self._cell_h = max(1, metrics.height())
        self._ascent = metrics.ascent()

        self._bg_rgb = _hex_to_rgb(_BG)
        self._fg_rgb = _hex_to_rgb(_TEXT)
        self._bg_color = QColor(*self._bg_rgb)
        self._cursor_color = QColor(_ACCENT)
        self._cursor_color.setAlpha(150)

        self.screen = pyte.HistoryScreen(80, 24, history=4000, ratio=0.5)
        self.stream = pyte.Stream(self.screen)

        self.master_fd: int | None = None
        self.pid: int | None = None
        self._alive = False
        self._notifier: QSocketNotifier | None = None

        self.start_shell(start_path)

    # ------------------------------------------------------------
    # Prozess-Lebenszyklus
    # ------------------------------------------------------------

    def is_alive(self) -> bool:
        return self._alive

    def start_shell(self, cwd: Path) -> None:
        if self._alive:
            return
        pid, master_fd = pty.fork()
        if pid == 0:
            try:
                os.chdir(str(cwd))
            except OSError:
                pass
            os.environ["TERM"] = "xterm-256color"
            shell = os.environ.get("SHELL", "/bin/bash")
            try:
                os.execvp(shell, [shell])
            except OSError:
                os.execvp("/bin/sh", ["/bin/sh"])
            os._exit(1)  # nur falls exec fehlschlägt

        self.pid = pid
        self.master_fd = master_fd
        fcntl.fcntl(master_fd, fcntl.F_SETFL, os.O_NONBLOCK)
        self._alive = True
        self._notifier = QSocketNotifier(master_fd, QSocketNotifier.Read, self)
        self._notifier.activated.connect(self._on_master_ready)
        self._resize_pty(self.screen.lines, self.screen.columns)
        self.update()

    def shutdown(self) -> None:
        """Beim Schließen des Hauptfensters: Shell (inkl. evtl. laufender
        Kindprozesse wie Editoren) sauber beenden statt sie verwaist im
        Hintergrund weiterlaufen zu lassen."""
        if self._alive and self.pid:
            try:
                os.killpg(os.getpgid(self.pid), signal.SIGHUP)
                os.waitpid(self.pid, 0)  # blockierend: Shell beendet sich binnen Millisekunden
            except (ProcessLookupError, PermissionError, ChildProcessError, OSError):
                pass
        self._teardown()

    def _teardown(self) -> None:
        self._alive = False
        if self._notifier is not None:
            self._notifier.setEnabled(False)
            self._notifier = None
        if self.master_fd is not None:
            try:
                os.close(self.master_fd)
            except OSError:
                pass
            self.master_fd = None
        if self.pid is not None:
            try:
                os.waitpid(self.pid, os.WNOHANG)
            except ChildProcessError:
                pass

    def _on_master_ready(self) -> None:
        if not self._alive or self.master_fd is None:
            return
        try:
            data = os.read(self.master_fd, 65536)
        except OSError:
            data = b""
        if not data:
            self._teardown()
            self.stream.feed(
                "\r\n[Shell beendet — F4 schließt das Panel, "
                "erneutes Öffnen startet eine neue Shell.]\r\n"
            )
            self.update()
            return
        self.stream.feed(data.decode("utf-8", "replace"))
        self.update()

    def _resize_pty(self, rows: int, cols: int) -> None:
        if self.master_fd is None:
            return
        winsize = struct.pack("HHHH", rows, cols, 0, 0)
        try:
            fcntl.ioctl(self.master_fd, termios.TIOCSWINSZ, winsize)
            if self.pid:
                os.kill(self.pid, signal.SIGWINCH)
        except OSError:
            pass

    def cd_to(self, path: Path) -> None:
        if not self._alive or self.master_fd is None:
            return
        os.write(self.master_fd, f"cd {shlex.quote(str(path))}\n".encode())

    # ------------------------------------------------------------
    # Tastatur / Maus
    # ------------------------------------------------------------

    def event(self, event) -> bool:
        # Verhindert, dass fm-weite Shortcuts (Tab = Pane wechseln,
        # Strg+C/X/V, ...) Tastendrücke abfangen, während das Terminal
        # den Fokus hat — die sollen bei der Shell ankommen. F4 bleibt
        # bewusst ausgenommen, damit man das Panel wieder zuklappen kann.
        if event.type() == QEvent.ShortcutOverride:
            if event.key() != Qt.Key_F4:
                event.accept()
                return True
        return super().event(event)

    def keyPressEvent(self, event) -> None:
        if not self._alive or self.master_fd is None:
            return
        key = event.key()
        mods = event.modifiers()

        if mods & Qt.ControlModifier and Qt.Key_A <= key <= Qt.Key_Z:
            os.write(self.master_fd, bytes([key - Qt.Key_A + 1]))
            return

        data = _TERMINAL_KEY_SEQUENCES.get(key)
        if data is not None:
            os.write(self.master_fd, data)
            return

        text = event.text()
        if text:
            os.write(self.master_fd, text.encode("utf-8", "ignore"))

    def wheelEvent(self, event) -> None:
        if event.angleDelta().y() > 0:
            self.screen.prev_page()
        else:
            self.screen.next_page()
        self.update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        cols = max(10, self.width() // self._cell_w)
        rows = max(3, self.height() // self._cell_h)
        if (rows, cols) != (self.screen.lines, self.screen.columns):
            self.screen.resize(rows, cols)
            self._resize_pty(rows, cols)

    # ------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), self._bg_color)
        painter.setFont(self._font)
        cw, ch = self._cell_w, self._cell_h
        buffer = self.screen.buffer

        for row in range(self.screen.lines):
            line = buffer.get(row)
            if not line:
                continue
            for col, char in line.items():
                if col >= self.screen.columns:
                    continue
                fg = _resolve_terminal_color(char.fg, char.bold, self._fg_rgb)
                bg = _resolve_terminal_color(char.bg, False, self._bg_rgb)
                if char.reverse:
                    fg, bg = bg, fg
                x, y = col * cw, row * ch
                if bg != self._bg_color:
                    painter.fillRect(x, y, cw, ch, bg)
                if char.data and char.data != " ":
                    painter.setFont(self._bold_font if char.bold else self._font)
                    painter.setPen(fg)
                    painter.drawText(x, y + self._ascent, char.data)

        if not self.screen.cursor.hidden and self.hasFocus():
            cx, cy = self.screen.cursor.x, self.screen.cursor.y
            painter.fillRect(cx * cw, cy * ch, cw, ch, self._cursor_color)
        painter.end()


_FLAT_HEADER_BG = f"background-color: {_PANEL};"
_FLAT_TITLE_STYLE = f"color: {_TEXT_MUTED}; font-size: 11px; font-weight: 600; letter-spacing: 0.5px;"
_FLAT_BUTTON_STYLE = f"""
    QToolButton {{
        color: {_TEXT_MUTED};
        font-size: 11px;
        border: none;
        background: transparent;
        padding: 2px 6px;
    }}
    QToolButton:hover {{
        color: {_ACCENT};
        background: {_PANEL_ALT};
        border-radius: 3px;
    }}
"""


class TerminalPanel(QWidget):
    """Terminal-Widget plus schmale Kopfleiste (Titel + 'in aktuellen
    Ordner wechseln'), unten im Hauptfenster ein-/ausblendbar (F4)."""

    def __init__(self, get_active_dir, parent=None):
        super().__init__(parent)
        self._get_active_dir = get_active_dir
        self.terminal = TerminalWidget(get_active_dir(), self)

        header = QWidget(self)
        header.setFixedHeight(22)
        header.setStyleSheet(_FLAT_HEADER_BG)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(8, 0, 4, 0)
        header_layout.setSpacing(2)

        title = QLabel("Terminal", header)
        title.setStyleSheet(_FLAT_TITLE_STYLE)

        cd_btn = QToolButton(header)
        cd_btn.setText("→ aktueller Ordner")
        cd_btn.setToolTip("cd in den Ordner, der im aktiven Pane offen ist")
        cd_btn.setStyleSheet(_FLAT_BUTTON_STYLE)
        cd_btn.clicked.connect(lambda: self.terminal.cd_to(self._get_active_dir()))
        close_btn = QToolButton(header)
        close_btn.setText("✕")
        close_btn.setToolTip("Terminal ausblenden (F4)")
        close_btn.setStyleSheet(_FLAT_BUTTON_STYLE)
        close_btn.clicked.connect(lambda: self.setVisible(False))
        header_layout.addWidget(title)
        header_layout.addStretch()
        header_layout.addWidget(cd_btn)
        header_layout.addWidget(close_btn)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(header)
        layout.addWidget(self.terminal)

    def ensure_alive(self) -> None:
        if not self.terminal.is_alive():
            self.terminal.start_shell(self._get_active_dir())

    def shutdown(self) -> None:
        self.terminal.shutdown()


# --------------------------------------------------------------------------
# System-Manager: Prozesse + Ressourcen-Monitor (via psutil)
# --------------------------------------------------------------------------

class Sparkline(QWidget):
    """Schlanke Verlaufsgrafik (0-100%) für z.B. CPU-Last — kein eigenes
    Chart-Toolkit nötig für so ein kleines Diagramm."""

    def __init__(self, max_points: int = 60, parent=None):
        super().__init__(parent)
        self.max_points = max_points
        self._data: list[float] = []
        self.setMinimumHeight(40)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)

    def set_data(self, values: list[float]) -> None:
        self._data = values[-self.max_points:]
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(_PANEL))
        if len(self._data) >= 2:
            w, h = self.width(), self.height()
            step = w / max(1, self.max_points - 1)
            offset = self.max_points - len(self._data)
            points = []
            for i, value in enumerate(self._data):
                x = (offset + i) * step
                y = h - (min(100.0, max(0.0, value)) / 100.0) * h
                points.append((x, y))
            pen = painter.pen()
            pen.setColor(QColor(_ACCENT))
            pen.setWidth(2)
            painter.setPen(pen)
            for (x1, y1), (x2, y2) in zip(points, points[1:]):
                painter.drawLine(int(x1), int(y1), int(x2), int(y2))
        painter.end()


class _NumericItem(QTableWidgetItem):
    """QTableWidgetItem, das numerisch statt alphabetisch sortiert (sonst
    landet '100' vor '20')."""

    def __init__(self, value: float, text: str):
        super().__init__(text)
        self._value = value

    def __lt__(self, other) -> bool:
        if isinstance(other, _NumericItem):
            return self._value < other._value
        return super().__lt__(other)


class ProcessManagerTab(QWidget):
    COLUMNS = ("PID", "Name", "Nutzer", "CPU %", "RAM", "Befehl")

    def __init__(self, parent=None):
        super().__init__(parent)
        self._proc_cache: dict[int, psutil.Process] = {}

        self.filter_edit = QLineEdit(self)
        self.filter_edit.setPlaceholderText("Nach Name/Befehl filtern …")

        self.table = QTableWidget(0, len(self.COLUMNS), self)
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        self.table.setSortingEnabled(False)

        count_label_row = QHBoxLayout()
        self.count_label = QLabel("")
        self.count_label.setStyleSheet(f"color: {_TEXT_MUTED};")
        count_label_row.addWidget(self.filter_edit, 1)
        count_label_row.addWidget(self.count_label)

        layout = QVBoxLayout(self)
        layout.addLayout(count_label_row)
        layout.addWidget(self.table)

        self.filter_edit.textChanged.connect(self._refresh)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._refresh)

    def start_polling(self) -> None:
        self._refresh()
        self.timer.start(2000)

    def stop_polling(self) -> None:
        self.timer.stop()

    def _show_context_menu(self, pos) -> None:
        row = self.table.rowAt(pos.y())
        if row < 0:
            return
        pid = int(self.table.item(row, 0).text())
        menu = QMenu(self)
        menu.addAction("Beenden (SIGTERM)", lambda: self._signal_pid(pid, "term"))
        menu.addAction("Erzwingen (SIGKILL)", lambda: self._signal_pid(pid, "kill"))
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def _signal_pid(self, pid: int, mode: str) -> None:
        try:
            proc = psutil.Process(pid)
            proc.terminate() if mode == "term" else proc.kill()
        except psutil.NoSuchProcess:
            pass
        except psutil.AccessDenied:
            QMessageBox.warning(
                self, "Keine Berechtigung",
                f"Prozess {pid} gehört einem anderen Nutzer — ohne Root nicht beendbar.",
            )

    def _refresh(self) -> None:
        filter_text = self.filter_edit.text().strip().lower()
        current_pids = set(psutil.pids())
        for pid in list(self._proc_cache):
            if pid not in current_pids:
                del self._proc_cache[pid]

        rows = []
        for pid in current_pids:
            proc = self._proc_cache.get(pid)
            if proc is None:
                try:
                    proc = psutil.Process(pid)
                    proc.cpu_percent(None)  # Baseline — erster Wert ist immer 0.0
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
                self._proc_cache[pid] = proc
            try:
                name = proc.name()
                user = proc.username()
                cpu = proc.cpu_percent(None)
                rss = proc.memory_info().rss
                cmdline = " ".join(proc.cmdline()) or f"[{name}]"
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
            if filter_text and filter_text not in name.lower() and filter_text not in cmdline.lower():
                continue
            rows.append((pid, name, user, cpu, rss, cmdline))

        rows.sort(key=lambda r: r[3], reverse=True)  # nach CPU% absteigend, wie htop
        self._populate(rows)
        self.count_label.setText(f"{len(rows)} Prozesse")

    def _populate(self, rows: list[tuple]) -> None:
        self.table.setRowCount(len(rows))
        for row_idx, (pid, name, user, cpu, rss, cmdline) in enumerate(rows):
            self.table.setItem(row_idx, 0, _NumericItem(pid, str(pid)))
            self.table.setItem(row_idx, 1, QTableWidgetItem(name))
            self.table.setItem(row_idx, 2, QTableWidgetItem(user))
            self.table.setItem(row_idx, 3, _NumericItem(cpu, f"{cpu:.1f}"))
            self.table.setItem(row_idx, 4, _NumericItem(rss, human_size(rss)))
            self.table.setItem(row_idx, 5, QTableWidgetItem(cmdline))


class ResourceMonitorTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        psutil.cpu_percent(percpu=True)  # erste Messung verwerfen (Baseline)
        self._last_net = psutil.net_io_counters()
        self._last_disk = psutil.disk_io_counters()
        self._cpu_history: list[float] = []

        layout = QVBoxLayout(self)

        cpu_group = QGroupBox("CPU", self)
        cpu_layout = QVBoxLayout(cpu_group)
        self.cpu_bar = QProgressBar(self)
        self.cpu_bar.setFormat("Gesamt: %p%")
        cpu_layout.addWidget(self.cpu_bar)
        self.sparkline = Sparkline(parent=self)
        cpu_layout.addWidget(self.sparkline)
        self.core_bars_layout = QVBoxLayout()
        cpu_layout.addLayout(self.core_bars_layout)
        self._core_bars: list[QProgressBar] = []
        layout.addWidget(cpu_group)

        mem_group = QGroupBox("Speicher", self)
        mem_layout = QVBoxLayout(mem_group)
        self.ram_bar = QProgressBar(self)
        self.swap_bar = QProgressBar(self)
        mem_layout.addWidget(QLabel("RAM:"))
        mem_layout.addWidget(self.ram_bar)
        mem_layout.addWidget(QLabel("Swap:"))
        mem_layout.addWidget(self.swap_bar)
        layout.addWidget(mem_group)

        io_group = QGroupBox("Netzwerk & Datenträger", self)
        io_form = QFormLayout(io_group)
        self.net_label = QLabel("–")
        self.disk_label = QLabel("–")
        io_form.addRow("Netzwerk ↓/↑:", self.net_label)
        io_form.addRow("Datenträger lesen/schreiben:", self.disk_label)
        layout.addWidget(io_group)

        layout.addStretch(1)

        self._interval_ms = 1500
        self.timer = QTimer(self)
        self.timer.setInterval(self._interval_ms)
        self.timer.timeout.connect(self._refresh)

    def start_polling(self) -> None:
        self._refresh()
        self.timer.start()

    def stop_polling(self) -> None:
        self.timer.stop()

    def _ensure_core_bars(self, count: int) -> None:
        while len(self._core_bars) < count:
            bar = QProgressBar(self)
            bar.setFormat(f"Kern {len(self._core_bars)}: %p%")
            bar.setMaximumHeight(14)
            self._core_bars.append(bar)
            self.core_bars_layout.addWidget(bar)

    def _refresh(self) -> None:
        percpu = psutil.cpu_percent(percpu=True)
        overall = sum(percpu) / len(percpu) if percpu else 0.0
        self.cpu_bar.setValue(round(overall))
        self._cpu_history.append(overall)
        if len(self._cpu_history) > self.sparkline.max_points:
            self._cpu_history.pop(0)
        self.sparkline.set_data(self._cpu_history)

        self._ensure_core_bars(len(percpu))
        for bar, pct in zip(self._core_bars, percpu):
            bar.setValue(round(pct))

        vm = psutil.virtual_memory()
        self.ram_bar.setValue(round(vm.percent))
        self.ram_bar.setFormat(f"{human_size(vm.used)} / {human_size(vm.total)} (%p%)")
        sm = psutil.swap_memory()
        self.swap_bar.setValue(round(sm.percent))
        self.swap_bar.setFormat(
            f"{human_size(sm.used)} / {human_size(sm.total)} (%p%)" if sm.total else "kein Swap"
        )

        elapsed = self._interval_ms / 1000
        net = psutil.net_io_counters()
        recv_rate = (net.bytes_recv - self._last_net.bytes_recv) / elapsed
        sent_rate = (net.bytes_sent - self._last_net.bytes_sent) / elapsed
        self._last_net = net
        self.net_label.setText(f"{human_size(int(recv_rate))}/s ↓  /  {human_size(int(sent_rate))}/s ↑")

        disk = psutil.disk_io_counters()
        if disk is not None and self._last_disk is not None:
            read_rate = (disk.read_bytes - self._last_disk.read_bytes) / elapsed
            write_rate = (disk.write_bytes - self._last_disk.write_bytes) / elapsed
            self.disk_label.setText(f"{human_size(int(read_rate))}/s lesen  /  {human_size(int(write_rate))}/s schreiben")
        self._last_disk = disk


class SystemManagerDialog(QDialog):
    """Eigenständiges, nicht-modales Fenster (F6) — Prozesse und
    Ressourcen fürs Erste; Pakete/Dienste/Mounts/Autostart folgen als
    weitere Tabs in späteren Ausbaustufen."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("System-Manager")
        self.setWindowFlag(Qt.Window, True)
        self.resize(760, 560)

        self.process_tab = ProcessManagerTab(self)
        self.resource_tab = ResourceMonitorTab(self)

        self.tabs = QTabWidget(self)
        self.tabs.addTab(self.process_tab, "Prozesse")
        self.tabs.addTab(self.resource_tab, "Ressourcen")

        layout = QVBoxLayout(self)
        layout.addWidget(self.tabs)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.process_tab.start_polling()
        self.resource_tab.start_polling()

    def hideEvent(self, event) -> None:
        self.process_tab.stop_polling()
        self.resource_tab.stop_polling()
        super().hideEvent(event)


# --------------------------------------------------------------------------
# Selbst-Update über Releases (Git-Tags im Format vX.Y.Z)
#
# Die installierte Version ist der neueste Release-Tag, der im aktuellen
# Stand enthalten ist (git tag --merged HEAD) — es gibt bewusst keine
# Versionskonstante im Code, die man beim Release vergessen könnte. Ein
# Update ist ein fast-forward-Merge auf den neuesten Tag: bricht bei
# abweichender Historie oder kollidierenden lokalen Änderungen sauber ab,
# statt etwas zu überschreiben, und zieht nie mehr als den Release-Stand
# (kein "jeden Commit von master").
# --------------------------------------------------------------------------

REPO_DIR = Path(__file__).resolve().parent
_RELEASE_TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


def _git(repo: Path, *args: str, timeout: int = 20) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=timeout,
    )


def _release_key(tag: str) -> tuple[int, int, int] | None:
    match = _RELEASE_TAG_RE.match(tag)
    return tuple(int(part) for part in match.groups()) if match else None


def current_version(repo: Path = REPO_DIR) -> str | None:
    """Neuester Release-Tag im aktuellen Stand; None = noch kein Release
    (Entwicklungsstand) oder kein Git-Checkout."""
    try:
        result = _git(repo, "tag", "--merged", "HEAD")
    except (OSError, subprocess.TimeoutExpired):
        return None
    tags = [t for t in result.stdout.split() if _release_key(t)]
    return max(tags, key=_release_key) if tags else None


def check_and_apply_update(repo: Path = REPO_DIR, apply: bool = True) -> dict:
    """Holt die Tags vom Remote und aktualisiert (apply=True) auf den
    neuesten Release. Ergebnis: current, latest, available, applied, error."""
    info = {"current": current_version(repo), "latest": None,
            "available": False, "applied": False, "error": ""}
    try:
        fetch = _git(repo, "fetch", "--tags", "--quiet", "origin", timeout=30)
        if fetch.returncode != 0:
            info["error"] = fetch.stderr.strip() or "git fetch fehlgeschlagen"
            return info
        tags = [t for t in _git(repo, "tag").stdout.split() if _release_key(t)]
        if not tags:
            return info
        latest = max(tags, key=_release_key)
        info["latest"] = latest
        if _git(repo, "merge-base", "--is-ancestor", latest, "HEAD").returncode == 0:
            return info  # Release ist schon enthalten
        info["available"] = True
        if not apply:
            return info

        before = _git(repo, "rev-parse", "HEAD").stdout.strip()
        merge = _git(repo, "merge", "--ff-only", "--quiet", latest, timeout=60)
        if merge.returncode != 0:
            info["error"] = (merge.stderr or merge.stdout).strip() or "Merge nicht möglich"
            return info
        changed = _git(repo, "diff", "--name-only", before, "HEAD").stdout.split()
        if "requirements.txt" in changed:
            pip = subprocess.run(
                [sys.executable, "-m", "pip", "install", "-q", "-r", str(repo / "requirements.txt")],
                capture_output=True, text=True, timeout=300,
            )
            if pip.returncode != 0:
                info["error"] = "Release installiert, aber pip install schlug fehl: " + pip.stderr.strip()[-300:]
        info["applied"] = True
    except (OSError, subprocess.TimeoutExpired) as exc:
        info["error"] = str(exc)
    return info


class UpdateWorker(QObject):
    finished = Signal(dict)

    def run(self) -> None:
        self.finished.emit(check_and_apply_update())


ABOUT_LOGO = REPO_DIR / "assets" / "paeffgen-it-logo.jpg"


def _rounded_logo(path: Path, width: int, radius: int, dpr: float) -> QPixmap | None:
    """Logo auf 'width' (logische Pixel) skaliert, mit abgerundeten Ecken
    und passend zur Bildschirmauflösung (dpr), damit es auf HiDPI nicht
    verwaschen wirkt."""
    source = QPixmap(str(path))
    if source.isNull():
        return None
    scaled = source.scaledToWidth(int(width * dpr), Qt.SmoothTransformation)
    scaled.setDevicePixelRatio(dpr)
    out = QPixmap(scaled.size())
    out.setDevicePixelRatio(dpr)
    out.fill(Qt.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, width, scaled.height() / dpr), radius, radius)
    painter.setClipPath(clip)
    painter.drawPixmap(0, 0, scaled)
    painter.end()
    return out


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Über fm")
        self.setFixedWidth(460)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 18)
        layout.setSpacing(10)

        logo = _rounded_logo(ABOUT_LOGO, 412, 12, self.devicePixelRatioF())
        if logo is not None:
            logo_label = QLabel(self)
            logo_label.setPixmap(logo)
            logo_label.setAlignment(Qt.AlignCenter)
            layout.addWidget(logo_label)
            layout.addSpacing(6)

        title = QLabel(f"fm  <span style='color:{_TEXT_MUTED}; font-weight:400;'>"
                       f"{current_version() or 'Entwicklungsstand'}</span>", self)
        title.setStyleSheet("font-size: 22px; font-weight: 700;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel("Dual-Pane Dateimanager mit Projekt-Scaffolder", self)
        subtitle.setAlignment(Qt.AlignCenter)
        layout.addWidget(subtitle)

        features = QLabel(
            "Kopieren/Ausschneiden/Einfügen, Drag & Drop (Strg+Ziehen = Kopieren), "
            "Papierkorb, Vorschau und Projekt-Generator (F7).", self)
        features.setWordWrap(True)
        features.setAlignment(Qt.AlignCenter)
        features.setStyleSheet(f"color: {_TEXT_MUTED};")
        layout.addWidget(features)

        layout.addSpacing(6)
        credit = QLabel("Konzeption, Entwicklung und Design by <b>Peter Päffgen</b>", self)
        credit.setAlignment(Qt.AlignCenter)
        credit.setStyleSheet(f"color: {_ACCENT}; font-size: 14px;")
        layout.addWidget(credit)

        company = QLabel(
            "Päffgen IT | Vulkaneifel | "
            f"<a href='https://www.paeffgen-it.de' style='color:{_TEXT_MUTED};'>www.paeffgen-it.de</a>"
            " · GPL-3.0-or-later", self)
        company.setAlignment(Qt.AlignCenter)
        company.setOpenExternalLinks(True)
        company.setStyleSheet(f"color: {_TEXT_MUTED}; font-size: 11px;")
        layout.addWidget(company)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok, self)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


class MainWindow(QMainWindow):
    def __init__(self, start_path: Path):
        super().__init__()
        self.setWindowTitle("Visual Death Dateien")
        self.resize(1400, 800)
        self.setWindowIcon(QIcon.fromTheme("visualdeath-dateien", QIcon.fromTheme("system-file-manager")))

        self.status = QStatusBar(self)
        self.setStatusBar(self.status)
        self.status_text = QLabel("", self)
        self.status.addWidget(self.status_text, 1)
        self.zoom = QSlider(Qt.Horizontal, self)
        self.zoom.setRange(32, 128)
        self.zoom.setValue(64)
        self.zoom.setFixedWidth(120)
        self.zoom.setToolTip("Symbolgröße")
        self.zoom.valueChanged.connect(self._set_zoom)
        self.status.addPermanentWidget(self.zoom)

        self.clipboard = Clipboard()
        self.left = FilePane(start_path, self._status_from_left, self.clipboard)
        self.right = FilePane(start_path, self._status_from_right, self.clipboard)
        self.left.sibling = self.right
        self.right.sibling = self.left
        self.active_pane = self.left
        self.left._set_view_mode("grid")   # wie Dolphin: Symbolansicht
        self.right._set_view_mode("grid")

        pane_splitter = QSplitter(Qt.Horizontal, self)
        pane_splitter.addWidget(self.left)
        pane_splitter.addWidget(self.right)
        pane_splitter.setSizes([700, 700])
        self.right.setVisible(False)       # geteilte Ansicht nur auf Wunsch („Teilen“)

        self.bookmarks_panel = BookmarksPanel(
            self._navigate_active_pane, lambda: self.active_pane.current_path, self
        )
        self.bookmarks_panel.setMinimumWidth(150)
        self.bookmarks_panel.setMaximumWidth(300)

        top_splitter = QSplitter(Qt.Horizontal, self)
        top_splitter.addWidget(self.bookmarks_panel)
        top_splitter.addWidget(pane_splitter)
        top_splitter.setSizes([190, 1210])
        top_splitter.setStretchFactor(0, 0)
        top_splitter.setStretchFactor(1, 1)

        self.terminal_panel = TerminalPanel(lambda: self.active_pane.current_path, self)
        self.terminal_panel.setVisible(False)

        main_splitter = QSplitter(Qt.Vertical, self)
        main_splitter.addWidget(top_splitter)
        main_splitter.addWidget(self.terminal_panel)
        main_splitter.setSizes([650, 250])

        # Obere Leiste wie in Dolphin: Zurück/Vor, Ansicht, Pfad, Teilen, Suche, Menü
        leiste = QWidget(self)
        zeile = QHBoxLayout(leiste)
        zeile.setContentsMargins(6, 4, 6, 4)
        zeile.setSpacing(4)
        self.back_btn = QToolButton(self)
        self.back_btn.setIcon(QIcon.fromTheme("go-previous"))
        self.back_btn.setToolTip("Zurück")
        self.back_btn.setAutoRaise(True)
        self.back_btn.clicked.connect(lambda: self.active_pane.go_back())
        self.fwd_btn = QToolButton(self)
        self.fwd_btn.setIcon(QIcon.fromTheme("go-next"))
        self.fwd_btn.setToolTip("Vor")
        self.fwd_btn.setAutoRaise(True)
        self.fwd_btn.clicked.connect(lambda: self.active_pane.go_forward())
        self.view_btn = QToolButton(self)
        self.view_btn.setIcon(QIcon.fromTheme("view-list-icons"))
        self.view_btn.setToolTip("Ansicht")
        self.view_btn.setAutoRaise(True)
        self.view_btn.setPopupMode(QToolButton.InstantPopup)
        view_menu_top = QMenu(self.view_btn)
        view_menu_top.addAction(QIcon.fromTheme("view-list-icons"), "Symbole", lambda: self._set_view("grid"))
        view_menu_top.addAction(QIcon.fromTheme("view-list-details"), "Details", lambda: self._set_view("list"))
        self.view_btn.setMenu(view_menu_top)
        self.top_breadcrumb = BreadcrumbBar(lambda pfad: self.active_pane.navigate_to(pfad), self)
        self.split_btn = QToolButton(self)
        self.split_btn.setIcon(QIcon.fromTheme("view-split-left-right"))
        self.split_btn.setText("Teilen")
        self.split_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.split_btn.setToolTip("Ansicht teilen: zweiter Ordner daneben")
        self.split_btn.setAutoRaise(True)
        self.split_btn.setCheckable(True)
        self.split_btn.toggled.connect(self._apply_split)
        self.search_btn = QToolButton(self)
        self.search_btn.setIcon(QIcon.fromTheme("edit-find"))
        self.search_btn.setToolTip("Suchen (Strg+F)")
        self.search_btn.setAutoRaise(True)
        self.search_btn.clicked.connect(lambda: self.active_pane.open_search())
        self.menu_btn = QToolButton(self)
        self.menu_btn.setIcon(QIcon.fromTheme("application-menu"))
        self.menu_btn.setToolTip("Menü")
        self.menu_btn.setAutoRaise(True)
        self.menu_btn.setPopupMode(QToolButton.InstantPopup)
        self.hamburger_menu = QMenu(self.menu_btn)
        self.menu_btn.setMenu(self.hamburger_menu)
        for w in (self.back_btn, self.fwd_btn, self.view_btn):
            zeile.addWidget(w)
        zeile.addWidget(self.top_breadcrumb, 100)
        zeile.addStretch(1)  # hält die Knöpfe rechts, solange die Pfadleiste (geteilte Ansicht) ausgeblendet ist
        for w in (self.split_btn, self.search_btn, self.menu_btn):
            zeile.addWidget(w)

        mitte = QWidget(self)
        spalte = QVBoxLayout(mitte)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(0)
        spalte.addWidget(leiste)
        spalte.addWidget(main_splitter, 1)
        self.setCentralWidget(mitte)

        for pane in (self.left, self.right):
            pane.on_navigated.append(self._pane_navigated)
            pane.on_file_opened.append(self.bookmarks_panel.note_file)
            pane.on_view_mode.append(lambda modus, p=pane: self._view_mode_changed(p, modus))

        self.left.view.clicked.connect(lambda _: self._set_active(self.left))
        self.left.grid_view.clicked.connect(lambda _: self._set_active(self.left))
        self.right.view.clicked.connect(lambda _: self._set_active(self.right))
        self.right.grid_view.clicked.connect(lambda _: self._set_active(self.right))

        QShortcut(QKeySequence("Tab"), self, activated=self._toggle_active_pane)
        QShortcut(QKeySequence("Ctrl+L"), self, activated=self._focus_pathbar)
        QShortcut(QKeySequence("F4"), self, activated=self._toggle_terminal)
        QShortcut(QKeySequence("Ctrl+B"), self, activated=self._toggle_bookmarks)
        QShortcut(QKeySequence("Ctrl+D"), self, activated=lambda: self.bookmarks_panel.add_current())
        QShortcut(QKeySequence("F6"), self, activated=self._open_system_manager)
        QShortcut(QKeySequence("Alt+Left"), self, activated=lambda: self.active_pane.go_back())
        QShortcut(QKeySequence("Alt+Right"), self, activated=lambda: self.active_pane.go_forward())
        QShortcut(QKeySequence("Alt+Up"), self, activated=lambda: self.active_pane.go_up())
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, activated=lambda: self.split_btn.toggle())

        self.system_manager: SystemManagerDialog | None = None

        self._build_menu_bar()
        self._sync_top()

        # Update-Suche: einmal kurz nach dem Start, danach alle 6 Stunden.
        # FM_NO_UPDATE_CHECK=1 schaltet sie ab (Tests, Offline-Betrieb).
        self._update_thread: QThread | None = None
        self._update_worker: UpdateWorker | None = None
        self._update_manual = False
        if not os.environ.get("FM_NO_UPDATE_CHECK"):
            self._startup_update_timer = QTimer(self)
            self._startup_update_timer.setSingleShot(True)
            self._startup_update_timer.timeout.connect(lambda: self._check_updates(manual=False))
            self._startup_update_timer.start(5000)
            self._periodic_update_timer = QTimer(self)
            self._periodic_update_timer.setInterval(6 * 60 * 60 * 1000)
            self._periodic_update_timer.timeout.connect(lambda: self._check_updates(manual=False))
            self._periodic_update_timer.start()

    def closeEvent(self, event) -> None:
        self.terminal_panel.shutdown()
        if self.system_manager is not None:
            self.system_manager.close()
        if self._update_thread is not None and self._update_thread.isRunning():
            self._update_thread.quit()
            self._update_thread.wait(3000)
        super().closeEvent(event)

    # ----------------------------------------------------------------
    # Selbst-Update (Releases)
    # ----------------------------------------------------------------

    def _check_updates(self, manual: bool) -> None:
        if self._update_thread is not None and self._update_thread.isRunning():
            return
        self._update_manual = manual
        if manual:
            self._meldung("Suche nach Updates …")
        thread = QThread(self)
        worker = UpdateWorker()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_update_result)
        worker.finished.connect(thread.quit)
        self._update_thread, self._update_worker = thread, worker
        thread.start()

    def _on_update_result(self, info: dict) -> None:
        manual = self._update_manual
        if info["applied"]:
            self._meldung(f"fm {info['latest']} installiert — Neustart aktiviert es")
            text = f"fm wurde auf {info['latest']} aktualisiert.\n\nJetzt neu starten?"
            if info["error"]:
                text += f"\n\nHinweis: {info['error']}"
            answer = QMessageBox.question(
                self, "Update installiert", text, QMessageBox.Yes | QMessageBox.No,
            )
            if answer == QMessageBox.Yes:
                self._restart()
        elif info["error"]:
            if manual:
                QMessageBox.warning(self, "Update fehlgeschlagen", info["error"])
                self._meldung("Update-Suche fehlgeschlagen")
        elif manual:
            current = info["current"] or "Entwicklungsstand (noch kein Release)"
            if info["latest"] is None:
                QMessageBox.information(self, "Updates", f"Es gibt noch keinen Release.\n\nAktuell: {current}")
            else:
                QMessageBox.information(self, "Updates", f"fm ist aktuell ({current}).")
            self._meldung('')

    def _restart(self) -> None:
        subprocess.Popen([sys.executable, *sys.argv])
        self.close()

    def _open_system_manager(self) -> None:
        if self.system_manager is None:
            self.system_manager = SystemManagerDialog(self)
        self.system_manager.show()
        self.system_manager.raise_()
        self.system_manager.activateWindow()

    def _navigate_active_pane(self, path: Path) -> None:
        self.active_pane.navigate_to(path)

    def _toggle_terminal(self) -> None:
        visible = not self.terminal_panel.isVisible()
        self.terminal_panel.setVisible(visible)
        if visible:
            self.terminal_panel.ensure_alive()
            self.terminal_panel.terminal.setFocus()
        else:
            self.active_pane._active_view().setFocus()

    def _toggle_bookmarks(self) -> None:
        self.bookmarks_panel.setVisible(not self.bookmarks_panel.isVisible())

    # ----------------------------------------------------------------
    # Menüleiste
    # ----------------------------------------------------------------

    def _build_menu_bar(self) -> None:
        # Menü-Einträge binden bewusst KEINE eigenen QKeySequence-Shortcuts
        # (setShortcut) — die Tastenkürzel existieren bereits als
        # WidgetWithChildrenShortcut je Pane (siehe FilePane.__init__).
        # Ein zweiter Shortcut mit derselben Sequenz auf Fenster-Ebene
        # würde Qt als "ambiguous" werten -> beide feuern dann gar nicht
        # mehr. Die "\t..."-Suffixe sind daher rein optische Hinweise.
        menu_bar = self.hamburger_menu
        self.menuBar().setVisible(False)

        file_menu = menu_bar.addMenu("&Datei")
        file_menu.addAction("Neuer Ordner", lambda: self.active_pane.create_folder())
        file_menu.addAction("Neues Projekt …\tF7", lambda: self.active_pane.new_project())
        file_menu.addAction("Terminal hier öffnen", lambda: self.active_pane.open_terminal_here())
        file_menu.addSeparator()
        file_menu.addAction("Neuer Tab\tStrg+T", lambda: self.active_pane.new_tab())
        file_menu.addAction("Tab schließen\tStrg+W", lambda: self.active_pane._close_tab(self.active_pane.tab_bar.currentIndex()))
        file_menu.addSeparator()
        file_menu.addAction("Aktualisieren\tF5", lambda: self.active_pane.refresh())
        file_menu.addSeparator()
        quit_action = file_menu.addAction("Beenden\tStrg+Q", self.close)
        quit_action.setShortcut(QKeySequence("Ctrl+Q"))

        edit_menu = menu_bar.addMenu("&Bearbeiten")
        edit_menu.addAction("Ausschneiden\tStrg+X", lambda: self.active_pane.cut_selection())
        edit_menu.addAction("Kopieren\tStrg+C", lambda: self.active_pane.copy_selection())
        edit_menu.addAction("Einfügen\tStrg+V", lambda: self.active_pane.paste())
        edit_menu.addSeparator()
        edit_menu.addAction("Umbenennen\tF2", lambda: self.active_pane.rename_selection())
        edit_menu.addAction("Löschen\tEntf", lambda: self.active_pane.delete_selection())
        edit_menu.addSeparator()
        edit_menu.addAction("Rechte & Eigentümer …", lambda: self.active_pane.edit_permissions())
        edit_menu.addSeparator()
        edit_menu.addAction("Suchen …\tStrg+F", lambda: self.active_pane.open_search())

        view_menu = menu_bar.addMenu("&Ansicht")
        view_menu.addAction("Listenansicht", lambda: self.active_pane._set_view_mode("list"))
        view_menu.addAction("Kachelansicht", lambda: self.active_pane._set_view_mode("grid"))
        view_menu.addSeparator()
        hidden_action = view_menu.addAction("Versteckte Dateien anzeigen")
        hidden_action.setCheckable(True)
        hidden_action.setShortcut(QKeySequence("Ctrl+H"))
        hidden_action.toggled.connect(self._toggle_hidden)
        view_menu.addAction("Vorschau\tF3", lambda: self.active_pane.preview_selection())
        view_menu.addSeparator()
        view_menu.addAction("Terminal ein-/ausblenden\tF4", self._toggle_terminal)
        view_menu.addAction("Orte-Leiste ein-/ausblenden\tStrg+B", self._toggle_bookmarks)

        system_menu = menu_bar.addMenu("&System")
        system_menu.addAction("System-Manager …\tF6", self._open_system_manager)

        archive_menu = menu_bar.addMenu("A&rchiv")
        archive_menu.addAction("Archiv öffnen", lambda: self.active_pane.open_archive())
        archive_menu.addAction("Hier entpacken", lambda: self.active_pane.extract_here())
        archive_menu.addAction("Entpacken nach …", lambda: self.active_pane.extract_to())
        archive_menu.addSeparator()
        for fmt, (_suffix, label) in _COMPRESS_FORMATS.items():
            archive_menu.addAction(
                f"Auswahl komprimieren zu {label}",
                lambda checked=False, f=fmt: self.active_pane.compress_selection(f),
            )

        go_menu = menu_bar.addMenu("&Gehe zu")
        go_menu.addAction("Nach oben\tBackspace", lambda: self.active_pane.go_up())
        go_menu.addAction("Pfad eingeben …\tStrg+L", self._focus_pathbar)
        go_menu.addAction("Home", lambda: self.active_pane.navigate_to(Path.home()))
        go_menu.addSeparator()
        go_menu.addAction("Anderes Pane aktivieren\tTab", self._toggle_active_pane)

        help_menu = menu_bar.addMenu("&Hilfe")
        help_menu.addAction("Nach Updates suchen …", lambda: self._check_updates(manual=True))
        help_menu.addAction("Über fm", self._show_about)

    def _show_about(self) -> None:
        AboutDialog(self).exec()

    def _meldung(self, text: str) -> None:
        self.status_text.setText(text)

    def _set_active(self, pane: FilePane) -> None:
        self.active_pane = pane
        self._sync_top()

    def _sync_top(self) -> None:
        pane = self.active_pane
        self.top_breadcrumb.set_path(pane.current_path)
        self.back_btn.setEnabled(pane.can_back())
        self.fwd_btn.setEnabled(pane.can_forward())
        self.setWindowTitle(f"{pane.current_path.name or pane.current_path} — Visual Death Dateien")
        self.view_btn.setIcon(QIcon.fromTheme("view-list-icons" if pane.view_mode() == "grid" else "view-list-details"))

    def _pane_navigated(self, pane: FilePane, path: Path) -> None:
        self.bookmarks_panel.note_place(path)
        if pane is self.active_pane:
            self._sync_top()

    def _view_mode_changed(self, pane: FilePane, modus: str) -> None:
        if pane is self.active_pane:
            self._sync_top()

    def _set_view(self, modus: str) -> None:
        self.active_pane._set_view_mode(modus)

    def _toggle_hidden(self, an: bool) -> None:
        self.left.set_show_hidden(an)
        self.right.set_show_hidden(an)

    def _set_zoom(self, groesse: int) -> None:
        self.left.set_icon_size(groesse)
        self.right.set_icon_size(groesse)

    def _apply_split(self, an: bool) -> None:
        self.right.setVisible(an)
        for pane in (self.left, self.right):
            pane.breadcrumb.setVisible(an)
        self.top_breadcrumb.setVisible(not an)
        if not an:
            self.active_pane = self.left
        self._sync_top()

    def _toggle_active_pane(self) -> None:
        self.active_pane = self.right if self.active_pane is self.left else self.left
        self.active_pane._active_view().setFocus()

    def _focus_pathbar(self) -> None:
        if self.top_breadcrumb.isVisible():
            self.top_breadcrumb.focus_edit()
        else:
            self.active_pane.focus_breadcrumb_edit()

    def _status_from_left(self, text: str) -> None:
        self.status_text.setText(text)

    def _status_from_right(self, text: str) -> None:
        if hasattr(self, "right") and self.right.isVisible():
            self.status_text.setText(text)


def ensure_desktop_entry() -> None:
    """Starterdateien dieses fm auf den Visual-Death-Namen und das Symbol bringen (install.sh legte sie früher mit „fm“ an)."""
    icon = "visualdeath-dateien" if (QIcon.hasThemeIcon("visualdeath-dateien") or Path("/usr/share/icons/hicolor/48x48/apps/visualdeath-dateien.png").exists()) else None
    mein_start = str(Path(__file__).resolve().parent / "fm")
    for datei in (Path.home() / ".local/share/applications").glob("*.desktop"):
        try:
            text = datei.read_text()
        except OSError:
            continue
        if datei.name != "fm.desktop" and not re.search(rf"^Exec={re.escape(mein_start)}(\s|$)", text, flags=re.M):
            continue
        neu = re.sub(r"^Name=.*$", "Name=Visual Death Dateien", text, count=1, flags=re.M)
        if icon:
            neu = re.sub(r"^Icon=.*$", f"Icon={icon}", neu, count=1, flags=re.M)
        if neu != text:
            try:
                datei.write_text(neu)
            except OSError:
                pass


def main() -> None:
    start = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else Path.home()
    if "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper():
        os.environ.setdefault("QT_QPA_PLATFORMTHEME", "kde")  # Farben, Symbole und Schriften des Systems, wie bei Dolphin
    app = QApplication(sys.argv)
    app.setApplicationName("fm")
    app.setDesktopFileName("fm")  # Leiste und Menü ordnen das Fenster so dem Starter „Visual Death Dateien“ mit Symbol zu
    ensure_desktop_entry()
    if "Breeze" in QStyleFactory.keys() and not os.environ.get("FM_EIGENES_THEMA"):
        app.setStyle("Breeze")  # wie Dolphin: Stil und Farbschema kommen vom System
    else:
        app.setStyle("Fusion")  # ohne Breeze: eigenes dunkles Thema
        app.setStyleSheet(APP_STYLESHEET)
    window = MainWindow(start)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()