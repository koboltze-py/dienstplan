"""
Datei: src/settings.py
Zweck: Einstellungsansicht (Pfade, Theme, DB-Info).
       Hilfsfunktion load_theme() für main.py.
"""

from __future__ import annotations
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QGroupBox, QMessageBox, QFileDialog,
    QFrame, QApplication,
)
from PySide6.QtCore import Qt

import database as db
import auto_import as ai


def load_theme() -> str:
    """Liest das aktuell gespeicherte Theme aus der DB."""
    try:
        return db.get_setting("theme", "hell")
    except Exception:
        return "hell"


class SettingsView(QWidget):
    """Einstellungsansicht: Pfade, Theme, DB-Info."""

    def __init__(self, parent=None, app=None, main_window=None):
        super().__init__(parent)
        self._app = app
        self._main_window = main_window
        self._build_ui()
        self._lade_einstellungen()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(14)

        # Überschrift
        titel = QLabel("Einstellungen")
        titel.setProperty("heading", "true")
        layout.addWidget(titel)

        # ── Pfade ─────────────────────────────────────────────────────────
        pfad_box = QGroupBox("Dateipfade")
        pfad_layout = QVBoxLayout(pfad_box)
        pfad_layout.setSpacing(10)

        # Import-Pfad
        imp_row = QHBoxLayout()
        imp_row.addWidget(QLabel("Standard-Importpfad:"))
        self.edt_import = QLineEdit()
        self.edt_import.setPlaceholderText("Verzeichnis für Excel-Import …")
        imp_row.addWidget(self.edt_import, stretch=1)
        btn_imp = QPushButton("…")
        btn_imp.setFixedWidth(36)
        btn_imp.clicked.connect(lambda: self._pfad_waehlen(self.edt_import))
        imp_row.addWidget(btn_imp)
        pfad_layout.addLayout(imp_row)

        # Export-Pfad
        exp_row = QHBoxLayout()
        exp_row.addWidget(QLabel("Standard-Exportpfad:"))
        self.edt_export = QLineEdit()
        self.edt_export.setPlaceholderText("Verzeichnis für Excel-Export …")
        exp_row.addWidget(self.edt_export, stretch=1)
        btn_exp = QPushButton("…")
        btn_exp.setFixedWidth(36)
        btn_exp.clicked.connect(lambda: self._pfad_waehlen(self.edt_export))
        exp_row.addWidget(btn_exp)
        pfad_layout.addLayout(exp_row)

        # Auto-Import-Pfad
        ai_row = QHBoxLayout()
        ai_row.addWidget(QLabel("Auto-Import-Pfad:"))
        self.edt_auto_import = QLineEdit()
        self.edt_auto_import.setPlaceholderText("Ordner mit Tagesdienstplänen (DD.MM.YYYY.xlsx) …")
        ai_row.addWidget(self.edt_auto_import, stretch=1)
        btn_ai = QPushButton("…")
        btn_ai.setFixedWidth(36)
        btn_ai.clicked.connect(lambda: self._pfad_waehlen(self.edt_auto_import))
        ai_row.addWidget(btn_ai)
        pfad_layout.addLayout(ai_row)

        layout.addWidget(pfad_box)

        # ── Erscheinungsbild ──────────────────────────────────────────────
        theme_box = QGroupBox("Erscheinungsbild")
        theme_layout = QHBoxLayout(theme_box)

        theme_layout.addWidget(QLabel("Theme:"))
        self.cmb_theme = QComboBox()
        self.cmb_theme.addItem("Hell (Standard)", "hell")
        self.cmb_theme.addItem("Dunkel", "dunkel")
        self.cmb_theme.setMinimumWidth(160)
        theme_layout.addWidget(self.cmb_theme)
        theme_layout.addStretch()

        lbl_hinweis = QLabel("⚠ Theme-Änderungen werden nach Neustart vollständig übernommen.")
        lbl_hinweis.setProperty("muted", "true")
        theme_layout.addWidget(lbl_hinweis)

        layout.addWidget(theme_box)

        # ── Datenbank-Info ────────────────────────────────────────────────
        db_box = QGroupBox("Datenbank")
        db_layout = QVBoxLayout(db_box)

        db_pfad_row = QHBoxLayout()
        db_pfad_row.addWidget(QLabel("Datenbankdatei:"))
        self.lbl_db_pfad = QLabel()
        self.lbl_db_pfad.setProperty("muted", "true")
        self.lbl_db_pfad.setWordWrap(True)
        db_pfad_row.addWidget(self.lbl_db_pfad, stretch=1)
        db_layout.addLayout(db_pfad_row)

        db_info_row = QHBoxLayout()
        self.lbl_db_groesse = QLabel()
        self.lbl_db_groesse.setProperty("muted", "true")
        db_info_row.addWidget(self.lbl_db_groesse)

        btn_backup = QPushButton("🗄  Backup jetzt erstellen")
        btn_backup.setProperty("flat", "true")
        btn_backup.clicked.connect(self._backup_erstellen)
        db_info_row.addWidget(btn_backup)
        db_info_row.addStretch()
        db_layout.addLayout(db_info_row)

        layout.addWidget(db_box)

        # ── Spacer ────────────────────────────────────────────────────────
        layout.addStretch()

        # ── Trennlinie + Speichern ────────────────────────────────────────
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        layout.addWidget(line)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_zurueck = QPushButton("Zurücksetzen")
        btn_zurueck.setProperty("flat", "true")
        btn_zurueck.clicked.connect(self._lade_einstellungen)
        btn_row.addWidget(btn_zurueck)
        btn_speichern = QPushButton("Einstellungen speichern")
        btn_speichern.clicked.connect(self._speichern)
        btn_row.addWidget(btn_speichern)
        layout.addLayout(btn_row)

    def _lade_einstellungen(self):
        """Lädt aktuelle Einstellungen aus der DB."""
        try:
            self.edt_import.setText(db.get_setting("import_pfad", ""))
            self.edt_export.setText(db.get_setting("export_pfad", ""))
            self.edt_auto_import.setText(
                db.get_setting("auto_import_pfad", ai._STANDARD_SCAN_PFAD)
            )

            theme = db.get_setting("theme", "hell")
            idx = self.cmb_theme.findData(theme)
            if idx >= 0:
                self.cmb_theme.setCurrentIndex(idx)

            # DB-Pfad anzeigen
            db_pfad = db.DB_PATH
            self.lbl_db_pfad.setText(str(db_pfad))

            if db_pfad.exists():
                groesse_kb = db_pfad.stat().st_size / 1024
                self.lbl_db_groesse.setText(f"Größe: {groesse_kb:.1f} KB")
            else:
                self.lbl_db_groesse.setText("Datenbankdatei noch nicht erstellt.")

        except Exception as exc:
            QMessageBox.warning(
                self, "Fehler",
                f"Einstellungen konnten nicht geladen werden:\n{exc}",
            )

    def _speichern(self):
        """Speichert alle Einstellungen in die DB."""
        try:
            db.set_setting("import_pfad", self.edt_import.text().strip())
            db.set_setting("export_pfad", self.edt_export.text().strip())
            db.set_setting("auto_import_pfad", self.edt_auto_import.text().strip())

            neues_theme = self.cmb_theme.currentData()
            altes_theme = db.get_setting("theme", "hell")
            db.set_setting("theme", neues_theme)

            # Theme sofort anwenden wenn App-Referenz vorhanden
            if self._app and neues_theme != altes_theme:
                from cd import CD
                self._app.setStyleSheet(CD.get_stylesheet(neues_theme))

        except Exception as exc:
            QMessageBox.critical(
                self, "Fehler",
                f"Einstellungen konnten nicht gespeichert werden:\n{exc}",
            )
            return

        QMessageBox.information(
            self, "Gespeichert", "Einstellungen wurden erfolgreich gespeichert."
        )
        if self._main_window:
            self._main_window.set_status("Einstellungen gespeichert.", 4000)

    def _pfad_waehlen(self, ziel_feld: QLineEdit):
        aktuell = ziel_feld.text().strip()
        verzeichnis = QFileDialog.getExistingDirectory(
            self, "Verzeichnis auswählen", aktuell
        )
        if verzeichnis:
            ziel_feld.setText(verzeichnis)

    def _backup_erstellen(self):
        """Erstellt manuell ein DB-Backup."""
        try:
            backup_pfad = db.backup_db()
            if backup_pfad:
                QMessageBox.information(
                    self, "Backup erstellt",
                    f"Datenbankbackup wurde erstellt:\n{backup_pfad}",
                )
            else:
                QMessageBox.warning(
                    self, "Kein Backup",
                    "Es existiert noch keine Datenbank zum Sichern.",
                )
        except Exception as exc:
            QMessageBox.critical(
                self, "Fehler", f"Backup fehlgeschlagen:\n{exc}"
            )
