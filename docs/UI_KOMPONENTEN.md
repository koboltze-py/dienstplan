# UI-Komponenten & Corporate Design: DienstplanEdit

Alle UI-Komponenten orientieren sich **exakt** an Nesk3 (PySide6).
Copilot: verwende ausschließlich diese Farben, StyleSheets und Widget-Muster.

---

## 1. Corporate Design (`cd.py`)

```python
"""
Datei: src/cd.py
Zweck: Zentrale Definitionen aller Farben, Schriften, StyleSheets.
       Analog zu cd.py in Nesk3. NIE Farben außerhalb dieser Datei hardcoden.
"""


class CD:
    """DRK Corporate Design – DienstplanEdit."""

    # ── Primärfarben ──────────────────────────────────────────────────────
    ROT         = "#E2001A"     # DRK-Rot (Primärfarbe)
    ROT_DUNKEL  = "#B0001A"     # Hover/Pressed
    ROT_HELL    = "#FF4040"     # Akzent

    # ── Hell-Theme ────────────────────────────────────────────────────────
    HELL_BG           = "#F4F4F4"
    HELL_BG_WIDGET    = "#FFFFFF"
    HELL_BG_SIDEBAR   = "#2C2C2C"
    HELL_TEXT         = "#1A1A1A"
    HELL_TEXT_MUTED   = "#666666"
    HELL_BORDER       = "#DDDDDD"
    HELL_HOVER        = "#E8E8E8"
    HELL_SELEKTION    = "#FFF0F0"   # Helle Rotmarkierung
    HELL_SELEKTION_BD = "#E2001A"

    # ── Dunkel-Theme ──────────────────────────────────────────────────────
    DUNKEL_BG           = "#1E1E1E"
    DUNKEL_BG_WIDGET    = "#2C2C2C"
    DUNKEL_BG_SIDEBAR   = "#161616"
    DUNKEL_TEXT         = "#EEEEEE"
    DUNKEL_TEXT_MUTED   = "#999999"
    DUNKEL_BORDER       = "#444444"
    DUNKEL_HOVER        = "#383838"
    DUNKEL_SELEKTION    = "#3A1A1A"
    DUNKEL_SELEKTION_BD = "#E2001A"

    # ── Schriften ─────────────────────────────────────────────────────────
    FONT_FAMILY   = "Segoe UI"
    FONT_SIZE_SM  = 10
    FONT_SIZE_MD  = 11
    FONT_SIZE_LG  = 13
    FONT_SIZE_XL  = 16
    FONT_SIZE_XXL = 22

    # ── Abstände ──────────────────────────────────────────────────────────
    PADDING_SM  = 4
    PADDING_MD  = 8
    PADDING_LG  = 14
    PADDING_XL  = 20
    RADIUS_SM   = 4
    RADIUS_MD   = 6
    RADIUS_LG   = 10

    # ── Statusfarben ──────────────────────────────────────────────────────
    GRUEN   = "#27AE60"
    GELB    = "#F39C12"
    ORANGE  = "#E67E22"
    BLAU    = "#2980B9"
    LILA    = "#8E44AD"

    @classmethod
    def get_stylesheet(cls, theme: str = "hell") -> str:
        """
        Gibt das komplette QApplication-Stylesheet zurück.
        theme: 'hell' oder 'dunkel'
        """
        if theme == "dunkel":
            bg       = cls.DUNKEL_BG
            bg_w     = cls.DUNKEL_BG_WIDGET
            text     = cls.DUNKEL_TEXT
            text_m   = cls.DUNKEL_TEXT_MUTED
            border   = cls.DUNKEL_BORDER
            hover    = cls.DUNKEL_HOVER
            sel      = cls.DUNKEL_SELEKTION
            sel_bd   = cls.DUNKEL_SELEKTION_BD
        else:
            bg       = cls.HELL_BG
            bg_w     = cls.HELL_BG_WIDGET
            text     = cls.HELL_TEXT
            text_m   = cls.HELL_TEXT_MUTED
            border   = cls.HELL_BORDER
            hover    = cls.HELL_HOVER
            sel      = cls.HELL_SELEKTION
            sel_bd   = cls.HELL_SELEKTION_BD

        return f"""
        QMainWindow, QDialog, QWidget {{
            background-color: {bg};
            color: {text};
            font-family: '{cls.FONT_FAMILY}';
            font-size: {cls.FONT_SIZE_MD}pt;
        }}

        /* ── Buttons ──────────────────────────── */
        QPushButton {{
            background-color: {cls.ROT};
            color: #FFFFFF;
            border: none;
            border-radius: {cls.RADIUS_MD}px;
            padding: {cls.PADDING_SM}px {cls.PADDING_LG}px;
            font-size: {cls.FONT_SIZE_MD}pt;
            font-weight: bold;
            min-height: 28px;
        }}
        QPushButton:hover  {{ background-color: {cls.ROT_DUNKEL}; }}
        QPushButton:pressed {{ background-color: {cls.ROT_DUNKEL}; }}
        QPushButton:disabled {{
            background-color: {border};
            color: {text_m};
        }}
        QPushButton[secondary="true"] {{
            background-color: transparent;
            color: {cls.ROT};
            border: 2px solid {cls.ROT};
        }}
        QPushButton[secondary="true"]:hover {{
            background-color: {sel};
        }}
        QPushButton[flat="true"] {{
            background-color: transparent;
            color: {text};
            border: 1px solid {border};
        }}
        QPushButton[flat="true"]:hover {{ background-color: {hover}; }}

        /* ── Eingabefelder ────────────────────── */
        QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDateEdit, QComboBox {{
            background-color: {bg_w};
            color: {text};
            border: 1px solid {border};
            border-radius: {cls.RADIUS_SM}px;
            padding: {cls.PADDING_SM}px {cls.PADDING_MD}px;
            font-size: {cls.FONT_SIZE_MD}pt;
        }}
        QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
        QSpinBox:focus, QDateEdit:focus, QComboBox:focus {{
            border: 2px solid {cls.ROT};
        }}
        QComboBox::drop-down {{
            border: none;
            padding-right: 8px;
        }}

        /* ── Tabellen ─────────────────────────── */
        QTableWidget, QTableView {{
            background-color: {bg_w};
            color: {text};
            border: 1px solid {border};
            gridline-color: {border};
            selection-background-color: {sel};
            selection-color: {text};
            alternate-background-color: {hover};
        }}
        QTableWidget::item:selected, QTableView::item:selected {{
            background-color: {sel};
            border: 1px solid {sel_bd};
        }}
        QHeaderView::section {{
            background-color: {cls.ROT};
            color: #FFFFFF;
            font-weight: bold;
            padding: {cls.PADDING_SM}px {cls.PADDING_MD}px;
            border: none;
            border-right: 1px solid {cls.ROT_DUNKEL};
        }}
        QHeaderView::section:horizontal:first {{
            border-top-left-radius: {cls.RADIUS_SM}px;
        }}

        /* ── Scrollbars ───────────────────────── */
        QScrollBar:vertical {{
            background: {bg};
            width: 8px;
            border-radius: 4px;
        }}
        QScrollBar::handle:vertical {{
            background: {border};
            border-radius: 4px;
            min-height: 30px;
        }}
        QScrollBar::handle:vertical:hover {{ background: {cls.ROT}; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}

        /* ── GroupBox ─────────────────────────── */
        QGroupBox {{
            border: 1px solid {border};
            border-radius: {cls.RADIUS_MD}px;
            margin-top: 14px;
            padding: {cls.PADDING_MD}px;
            font-weight: bold;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 4px;
            color: {cls.ROT};
        }}

        /* ── Tabs ─────────────────────────────── */
        QTabWidget::pane {{
            border: 1px solid {border};
            border-radius: {cls.RADIUS_MD}px;
        }}
        QTabBar::tab {{
            background-color: {bg};
            color: {text_m};
            padding: {cls.PADDING_SM}px {cls.PADDING_LG}px;
            border-bottom: 2px solid transparent;
        }}
        QTabBar::tab:selected {{
            color: {cls.ROT};
            border-bottom: 2px solid {cls.ROT};
            font-weight: bold;
        }}
        QTabBar::tab:hover {{ color: {text}; }}

        /* ── Statusbar ────────────────────────── */
        QStatusBar {{
            background-color: {cls.ROT};
            color: #FFFFFF;
            font-size: {cls.FONT_SIZE_SM}pt;
        }}

        /* ── Labels ───────────────────────────── */
        QLabel[heading="true"] {{
            font-size: {cls.FONT_SIZE_XL}pt;
            font-weight: bold;
            color: {cls.ROT};
        }}
        QLabel[subheading="true"] {{
            font-size: {cls.FONT_SIZE_LG}pt;
            font-weight: bold;
        }}
        QLabel[muted="true"] {{ color: {text_m}; font-size: {cls.FONT_SIZE_SM}pt; }}

        /* ── Sidebar-Buttons (Navigation) ─────── */
        QPushButton[nav="true"] {{
            background-color: transparent;
            color: #CCCCCC;
            border: none;
            border-radius: {cls.RADIUS_MD}px;
            text-align: left;
            padding: {cls.PADDING_MD}px {cls.PADDING_LG}px;
            font-size: {cls.FONT_SIZE_MD}pt;
            font-weight: normal;
            min-height: 38px;
        }}
        QPushButton[nav="true"]:hover {{ background-color: #3A3A3A; color: #FFFFFF; }}
        QPushButton[nav="true"][active="true"] {{
            background-color: {cls.ROT};
            color: #FFFFFF;
            font-weight: bold;
        }}

        /* ── MessageBox / Dialoge ─────────────── */
        QMessageBox {{ background-color: {bg_w}; }}
        QDialog {{ background-color: {bg}; }}
        """
```

---

## 2. Hauptfenster-Struktur (`main_window.py`)

```python
"""
Datei: src/main_window.py
Struktur: QMainWindow mit fester Sidebar (links, 200px) + QStackedWidget (rechts).
Analog zu Nesk3 MainWindow.
"""

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QPushButton, QLabel, QStackedWidget, QStatusBar, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QPixmap
from cd import CD


class MainWindow(QMainWindow):
    """
    Hauptfenster DienstplanEdit.

    Sidebar-Navigationspunkte:
      - Dienstplan         → DienstplanView
      - Mitarbeiter        → MitarbeiterView
      - Änderungshistorie  → AuditView
      - Einstellungen      → SettingsView
    """

    SIDEBAR_WIDTH = 210
    FENSTER_TITEL = "DienstplanEdit – DRK Köln PRM"

    def __init__(self):
        super().__init__()
        self.setWindowTitle(self.FENSTER_TITEL)
        self.resize(1280, 780)
        self.setMinimumSize(900, 600)

        self._nav_buttons: list[QPushButton] = []
        self._build_ui()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Sidebar
        sidebar = self._make_sidebar()
        layout.addWidget(sidebar)

        # Trennlinie
        sep = QFrame()
        sep.setFrameShape(QFrame.VLine)
        sep.setFixedWidth(1)
        layout.addWidget(sep)

        # Hauptbereich
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, stretch=1)

        # Statusbar
        self.statusBar().showMessage("Bereit")

    def _make_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setFixedWidth(self.SIDEBAR_WIDTH)
        sidebar.setStyleSheet(f"background-color: {CD.HELL_BG_SIDEBAR};")

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        # Logo / Titel
        header = QWidget()
        header.setFixedHeight(70)
        header.setStyleSheet(f"background-color: {CD.ROT};")
        h_lay = QVBoxLayout(header)
        lbl = QLabel("DRK Dienstplan")
        lbl.setStyleSheet("color: white; font-size: 13pt; font-weight: bold; padding: 4px 12px;")
        lbl.setAlignment(Qt.AlignCenter)
        h_lay.addWidget(lbl)
        lbl2 = QLabel("Flughafen Köln/Bonn")
        lbl2.setStyleSheet("color: #FFCCCC; font-size: 9pt; padding: 0 12px;")
        lbl2.setAlignment(Qt.AlignCenter)
        h_lay.addWidget(lbl2)
        layout.addWidget(header)
        layout.addSpacing(8)

        # Navigation
        nav_items = [
            ("📋  Dienstplan",        0),
            ("👥  Mitarbeiter",        1),
            ("📜  Änderungshistorie",  2),
            ("⚙️  Einstellungen",      3),
        ]
        for label, idx in nav_items:
            btn = QPushButton(label)
            btn.setProperty("nav", "true")
            btn.setProperty("active", "false")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda checked, i=idx: self._nav_to(i))
            layout.addWidget(btn)
            self._nav_buttons.append(btn)

        layout.addStretch()

        # Versionslabel
        ver_lbl = QLabel("v1.0.0")
        ver_lbl.setStyleSheet("color: #666; font-size: 9pt; padding: 8px;")
        ver_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(ver_lbl)

        return sidebar

    def _nav_to(self, index: int):
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self._nav_buttons):
            btn.setProperty("active", "true" if i == index else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def add_view(self, widget: QWidget):
        self.stack.addWidget(widget)
```

---

## 3. Widget-Muster für Dienstplan-Tabelle

```python
"""
Die Dienstplan-Haupttabelle ist ein QTableWidget.
Spalten: [Mitarbeiter-Name] [Gruppe] [Tag 1] [Tag 2] ... [Tag 31]
Zeilen:  je eine pro Mitarbeiter.

Wichtige Einstellungen:
"""
from PySide6.QtWidgets import QTableWidget, QTableWidgetItem
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

def configure_dienstplan_table(table: QTableWidget, tage: int):
    """Konfiguriert das QTableWidget für Dienstplanansicht."""
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QTableWidget.SelectItems)
    table.setEditTriggers(QTableWidget.NoEditTriggers)  # nur über Doppelklick-Dialog
    table.horizontalHeader().setDefaultSectionSize(42)
    table.verticalHeader().setDefaultSectionSize(28)
    table.horizontalHeader().setStretchLastSection(False)
    table.verticalHeader().setVisible(False)
    table.setShowGrid(True)
    table.setWordWrap(False)
    # Erste Spalte (Name) breiter
    table.setColumnWidth(0, 180)
    table.setColumnWidth(1, 80)   # Gruppe

def fill_cell(item: QTableWidgetItem, code: str, farbe_bg: str,
              farbe_fg: str, geaendert: bool = False):
    """Setzt Text, Farbe und Ausrichtung einer Tabellenzelle."""
    item.setText(code)
    item.setTextAlignment(Qt.AlignCenter)
    if geaendert:
        item.setBackground(QColor("#FFD700"))   # Goldgelb = verändert
    else:
        item.setBackground(QColor(farbe_bg))
    item.setForeground(QColor(farbe_fg))
```

---

## 4. Standard-Dialog-Muster

Alle Dialoge erben von `QDialog` und folgen diesem Muster:

```python
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout,
                                QPushButton, QLabel, QDialogButtonBox)
from PySide6.QtCore import Qt

class MusterDialog(QDialog):
    def __init__(self, parent=None, titel="Dialog"):
        super().__init__(parent)
        self.setWindowTitle(titel)
        self.setModal(True)
        self.setMinimumWidth(420)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(12)

        # Titel-Label
        title = QLabel("Überschrift")
        title.setProperty("heading", "true")
        layout.addWidget(title)

        # ... Formularfelder ...

        # Buttons (Speichern / Abbrechen)
        btn_box = QHBoxLayout()
        btn_box.addStretch()
        self.btn_abbrechen = QPushButton("Abbrechen")
        self.btn_abbrechen.setProperty("secondary", "true")
        self.btn_abbrechen.clicked.connect(self.reject)
        self.btn_speichern = QPushButton("Speichern")
        self.btn_speichern.clicked.connect(self._speichern)
        btn_box.addWidget(self.btn_abbrechen)
        btn_box.addWidget(self.btn_speichern)
        layout.addLayout(btn_box)

    def _speichern(self):
        # Validierung → accept() oder Fehlermeldung
        self.accept()
```

---

## 5. `main.py` – Einstiegspunkt

```python
"""
Datei: src/main.py
"""
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont

# Projektpfad
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(Path(__file__).parent))

from cd import CD
from database import init_db
from main_window import MainWindow
from dienstplan_view import DienstplanView
from mitarbeiter_dialog import MitarbeiterView
from audit_view import AuditView
from settings import SettingsView


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("DienstplanEdit")
    app.setOrganizationName("DRK Kreisverband Köln e.V.")

    # Einstellungen laden (Theme)
    from settings import load_theme
    theme = load_theme()

    # Stylesheet anwenden
    app.setStyleSheet(CD.get_stylesheet(theme))

    # Standardschrift
    font = QFont(CD.FONT_FAMILY, CD.FONT_SIZE_MD)
    app.setFont(font)

    # Datenbank initialisieren
    init_db()

    # Hauptfenster
    win = MainWindow()
    win.add_view(DienstplanView())
    win.add_view(MitarbeiterView())
    win.add_view(AuditView())
    win.add_view(SettingsView())
    win._nav_to(0)
    win.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
```

---

## 6. Wichtige Konventionen

| Thema | Regel |
|---|---|
| Fehlermeldungen | `QMessageBox.critical(self, "Fehler", "...")` |
| Erfolgsmeldungen | `QMessageBox.information(self, "Erfolg", "...")` |
| Bestätigungen | `QMessageBox.question(self, "Bestätigen", "...", QMessageBox.Yes \| QMessageBox.No)` |
| Dateidialoge | `QFileDialog.getOpenFileName(...)` / `getOpenFileNames(...)` |
| Statusbar | `self.window().statusBar().showMessage("...", 4000)` |
| Loader/Warte | `QApplication.setOverrideCursor(Qt.WaitCursor)` / `restoreOverrideCursor()` |
| Keine globalen Variablen | Daten immer per `database.py`-Funktionen laden |
| Audit-Pflicht | **Jede** Datenänderung muss `log_change()` aufrufen |
