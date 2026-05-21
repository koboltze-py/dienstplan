"""
Datei: src/main_window.py
Zweck: QMainWindow mit fester Sidebar (links, 210px) + QStackedWidget (rechts).
       Analog zu Nesk3 MainWindow.
"""

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QPushButton, QLabel, QStackedWidget, QFrame,
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont

from cd import CD
import auto_import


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
    FENSTER_TITEL = "DienstplanEdit – DRK Köln PRM  [α Alpha]"

    def __init__(self):
        super().__init__()
        self.setWindowTitle(self.FENSTER_TITEL)
        self.resize(1380, 820)
        self.setMinimumSize(960, 640)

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
        sep.setStyleSheet(f"background-color: {CD.HELL_BG_SIDEBAR};")
        layout.addWidget(sep)

        # Hauptbereich
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, stretch=1)

        # Statusbar
        self.statusBar().showMessage("Bereit  –  DRK Kreisverband Köln e.V. | Flughafen")

    def _make_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setFixedWidth(self.SIDEBAR_WIDTH)
        sidebar.setStyleSheet(f"background-color: {CD.HELL_BG_SIDEBAR};")

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        # Logo / Titel
        header = QWidget()
        header.setFixedHeight(88)
        header.setStyleSheet(f"background-color: {CD.ROT};")
        h_lay = QVBoxLayout(header)
        h_lay.setContentsMargins(0, 8, 0, 8)
        h_lay.setSpacing(2)
        lbl = QLabel("DRK Dienstplan")
        lbl.setStyleSheet(
            "color: white; font-size: 13pt; font-weight: bold; padding: 0 12px;"
        )
        lbl.setAlignment(Qt.AlignCenter)
        h_lay.addWidget(lbl)
        lbl2 = QLabel("Flughafen Köln/Bonn")
        lbl2.setStyleSheet("color: #FFCCCC; font-size: 9pt; padding: 0 12px;")
        lbl2.setAlignment(Qt.AlignCenter)
        h_lay.addWidget(lbl2)
        lbl_alpha = QLabel("α Alpha-Version")
        lbl_alpha.setStyleSheet(
            "color: #FFE08A; font-size: 8pt; font-weight: bold; padding: 0 12px;"
        )
        lbl_alpha.setAlignment(Qt.AlignCenter)
        h_lay.addWidget(lbl_alpha)
        layout.addWidget(header)
        layout.addSpacing(10)

        # Navigation
        nav_items = [
            ("📋  Dienstplan",       0),
            ("👥  Mitarbeiter",       1),
            ("📜  Änderungshistorie", 2),
            ("⚙️  Einstellungen",     3),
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

        # ── Sync-Button ───────────────────────────────────────────────────
        sync_sep = QFrame()
        sync_sep.setFrameShape(QFrame.HLine)
        sync_sep.setStyleSheet("background-color: #444;")
        sync_sep.setFixedHeight(1)
        layout.addWidget(sync_sep)

        self.btn_sync = QPushButton("🔄  Dienstpläne sync")
        self.btn_sync.setProperty("nav", "true")
        self.btn_sync.setProperty("active", "false")
        self.btn_sync.setCursor(Qt.PointingHandCursor)
        self.btn_sync.setStyleSheet(
            "QPushButton[nav='true'] { color: #AAAAAA; font-size: 10pt; }"
            "QPushButton[nav='true']:hover { color: white; }"
        )
        self.btn_sync.clicked.connect(self.starte_auto_import)
        layout.addWidget(self.btn_sync)

        self.lbl_sync_status = QLabel("")
        self.lbl_sync_status.setStyleSheet(
            "color: #888; font-size: 8pt; padding: 0 12px 6px 12px;"
        )
        self.lbl_sync_status.setWordWrap(True)
        layout.addWidget(self.lbl_sync_status)

        # Trennlinie
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("background-color: #444;")
        line.setFixedHeight(1)
        layout.addWidget(line)

        # Versionslabel
        ver_lbl = QLabel("v1.0.0  |  DRK Köln e.V.")
        ver_lbl.setStyleSheet("color: #666; font-size: 8pt; padding: 8px;")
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

    def set_status(self, message: str, timeout: int = 5000):
        self.statusBar().showMessage(message, timeout)

    # ── Auto-Import ──────────────────────────────────────────────────────────

    def starte_auto_import(self):
        """Scannt nach neuen Dateien und importiert sie im Hintergrund."""
        if hasattr(self, "_sync_worker") and self._sync_worker and self._sync_worker.isRunning():
            return  # bereits aktiv

        self.btn_sync.setEnabled(False)
        self.lbl_sync_status.setText("Suche neue Dateien …")
        self.statusBar().showMessage("Suche neue Tagesdienstpläne …")

        neue_dateien = auto_import.scan_neue_dateien()

        if not neue_dateien:
            self.btn_sync.setEnabled(True)
            self.lbl_sync_status.setText("Alles aktuell")
            self.statusBar().showMessage("Sync: Keine neuen Dienstpläne gefunden.", 5000)
            return

        anzahl = len(neue_dateien)
        self.lbl_sync_status.setText(f"{anzahl} neue Datei(en) …")
        self.statusBar().showMessage(f"Importiere {anzahl} neue Dienstpläne …")

        self._sync_worker = auto_import.AutoImportWorker(neue_dateien)
        self._sync_worker.fortschritt.connect(self._sync_fortschritt)
        self._sync_worker.fertig.connect(self._sync_fertig)
        self._sync_worker.fehler.connect(self._sync_fehler)
        self._sync_worker.start()

    def _sync_fortschritt(self, prozent: int, meldung: str):
        self.statusBar().showMessage(f"Sync {prozent}%: {meldung}")

    def _sync_fertig(self, dateien: int, eintraege: int):
        self.btn_sync.setEnabled(True)
        if dateien == 0:
            self.lbl_sync_status.setText("Keine neuen Daten")
            self.statusBar().showMessage("Sync abgeschlossen – keine neuen Einträge.", 6000)
        else:
            self.lbl_sync_status.setText(f"✓ {dateien} Datei(en) importiert")
            self.statusBar().showMessage(
                f"Sync: {dateien} Datei(en) importiert, {eintraege} Einträge.", 8000
            )
        # Dienstplan-Ansicht aktualisieren (Index 0)
        view = self.stack.widget(0)
        if hasattr(view, "aktualisieren"):
            view.aktualisieren()

    def _sync_fehler(self, dateiname: str, meldung: str):
        self.statusBar().showMessage(f"Sync-Fehler ({dateiname}): {meldung}", 8000)

    def auto_import_beim_start(self):
        """Wird nach dem Fenster-Show via QTimer aufgerufen."""
        QTimer.singleShot(800, self.starte_auto_import)
