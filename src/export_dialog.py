"""
Datei: src/export_dialog.py
Zweck: Dialog zum Exportieren eines Dienstplanmonats als Excel-Datei.
"""

from __future__ import annotations
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QFileDialog, QMessageBox, QCheckBox, QGroupBox,
    QLineEdit, QApplication, QFrame,
)
from PySide6.QtCore import Qt, QDate

import database as db
from excel_exporter import DienstplanExporter


class ExportDialog(QDialog):
    """Dialog: Monat wählen und als Excel exportieren."""

    def __init__(self, parent=None, vorwahl_jahr: int = None, vorwahl_monat: int = None):
        super().__init__(parent)
        self.setWindowTitle("Dienstplan exportieren")
        self.setModal(True)
        self.setMinimumWidth(500)

        heute = QDate.currentDate()
        self._vorwahl_jahr = vorwahl_jahr or heute.year()
        self._vorwahl_monat = vorwahl_monat or heute.month()

        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(14)

        # Titel
        titel = QLabel("Dienstplan als Excel exportieren")
        titel.setProperty("heading", "true")
        layout.addWidget(titel)

        # Monatsauswahl
        monat_box = QGroupBox("Zeitraum")
        monat_layout = QHBoxLayout(monat_box)

        monat_layout.addWidget(QLabel("Monat:"))
        self.cmb_monat = QComboBox()
        monate = [
            "Januar", "Februar", "März", "April", "Mai", "Juni",
            "Juli", "August", "September", "Oktober", "November", "Dezember",
        ]
        for i, m in enumerate(monate, start=1):
            self.cmb_monat.addItem(m, i)
        self.cmb_monat.setCurrentIndex(self._vorwahl_monat - 1)
        monat_layout.addWidget(self.cmb_monat)

        monat_layout.addSpacing(20)
        monat_layout.addWidget(QLabel("Jahr:"))
        self.cmb_jahr = QComboBox()
        heute = QDate.currentDate()
        for j in range(heute.year() - 3, heute.year() + 3):
            self.cmb_jahr.addItem(str(j), j)
        idx = self.cmb_jahr.findData(self._vorwahl_jahr)
        if idx >= 0:
            self.cmb_jahr.setCurrentIndex(idx)
        monat_layout.addWidget(self.cmb_jahr)
        monat_layout.addStretch()
        layout.addWidget(monat_box)

        # Ausgabepfad
        pfad_box = QGroupBox("Ausgabepfad")
        pfad_layout = QHBoxLayout(pfad_box)
        self.edt_pfad = QLineEdit()
        standard_export = db.get_setting("export_pfad", "")
        if standard_export:
            self.edt_pfad.setText(standard_export)
        else:
            self.edt_pfad.setPlaceholderText("Ausgabeverzeichnis wählen …")
        pfad_layout.addWidget(self.edt_pfad, stretch=1)
        btn_pfad = QPushButton("…")
        btn_pfad.setFixedWidth(36)
        btn_pfad.clicked.connect(self._pfad_waehlen)
        pfad_layout.addWidget(btn_pfad)
        layout.addWidget(pfad_box)

        # Optionen
        opt_box = QGroupBox("Exportoptionen")
        opt_layout = QVBoxLayout(opt_box)
        self.chk_highlight = QCheckBox(
            "Geänderte Einträge farblich hervorheben (goldgelb)"
        )
        self.chk_highlight.setChecked(False)
        opt_layout.addWidget(self.chk_highlight)
        layout.addWidget(opt_box)

        # Trennlinie
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        layout.addWidget(line)

        # Buttons
        btn_box = QHBoxLayout()
        btn_box.addStretch()
        self.btn_abbrechen = QPushButton("Abbrechen")
        self.btn_abbrechen.setProperty("secondary", "true")
        self.btn_abbrechen.clicked.connect(self.reject)
        self.btn_exportieren = QPushButton("Exportieren")
        self.btn_exportieren.clicked.connect(self._exportieren)
        btn_box.addWidget(self.btn_abbrechen)
        btn_box.addWidget(self.btn_exportieren)
        layout.addLayout(btn_box)

    def _pfad_waehlen(self):
        verzeichnis = QFileDialog.getExistingDirectory(
            self, "Ausgabeverzeichnis wählen",
            db.get_setting("export_pfad", ""),
        )
        if verzeichnis:
            self.edt_pfad.setText(verzeichnis)

    def _exportieren(self):
        monat = self.cmb_monat.currentData()
        jahr = self.cmb_jahr.currentData()
        ausgabe_dir = self.edt_pfad.text().strip()
        highlight = self.chk_highlight.isChecked()

        if not ausgabe_dir:
            QMessageBox.warning(self, "Kein Ausgabepfad", "Bitte wählen Sie ein Ausgabeverzeichnis aus.")
            return

        # Prüfen ob Monat existiert
        monat_row = db.get_monat(jahr, monat)
        if not monat_row:
            QMessageBox.warning(
                self, "Kein Dienstplan",
                f"Für {self._monat_name(monat)} {jahr} existieren keine Daten.\n"
                "Bitte importieren Sie zuerst einen Dienstplan.",
            )
            return

        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            eintraege = db.get_dienstplan_monat(jahr, monat)
            schicht_codes = db.get_schicht_codes_dict()

            dateiname = f"{monat:02d}.{monat:02d}.{jahr}.xlsx"
            ausgabe_pfad = Path(ausgabe_dir) / dateiname

            exporter = DienstplanExporter(schicht_codes=schicht_codes)
            exporter.export(
                eintraege=eintraege,
                jahr=jahr,
                monat=monat,
                ausgabe_pfad=ausgabe_pfad,
                highlight_geaendert=highlight,
            )

            # Audit-Log
            import os
            try:
                benutzer = os.getlogin()
            except Exception:
                benutzer = os.environ.get("USERNAME", "unbekannt")
            import sqlite3
            with db.get_connection() as conn:
                db.log_change(
                    conn, "EXPORT", "dienstplan_monate", monat_row["id"],
                    beschreibung=f"Export: {self._monat_name(monat)} {jahr} → {dateiname}",
                )
                conn.commit()

        except Exception as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Exportfehler", f"Export fehlgeschlagen:\n\n{exc}")
            return

        QApplication.restoreOverrideCursor()
        QMessageBox.information(
            self, "Export erfolgreich",
            f"Dienstplan wurde erfolgreich exportiert:\n{ausgabe_pfad}",
        )
        self.accept()

    def _monat_name(self, monat: int) -> str:
        monate = [
            "Januar", "Februar", "März", "April", "Mai", "Juni",
            "Juli", "August", "September", "Oktober", "November", "Dezember",
        ]
        return monate[monat - 1]
