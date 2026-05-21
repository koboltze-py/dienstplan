"""
Datei: src/audit_view.py
Zweck: Ansicht der vollständigen Änderungshistorie (Audit-Log).
       Filterbar nach Zeitraum, Aktion, Benutzer. Export als CSV.
"""

from __future__ import annotations
import csv
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QComboBox, QLineEdit,
    QDateEdit, QFileDialog, QMessageBox, QGroupBox, QApplication,
)
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QColor

from cd import CD
import database as db


class AuditView(QWidget):
    """Änderungshistorie – alle Datenbankänderungen tabellarisch."""

    SPALTEN = ["Zeitstempel", "Benutzer", "Aktion", "Tabelle", "Datensatz-ID",
               "Feld", "Alter Wert", "Neuer Wert", "Beschreibung"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self._lade_changes()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)

        # Überschrift
        titel = QLabel("Änderungshistorie")
        titel.setProperty("heading", "true")
        layout.addWidget(titel)

        # Filter-GroupBox
        filter_box = QGroupBox("Filter")
        filter_layout = QHBoxLayout(filter_box)
        filter_layout.setSpacing(10)

        filter_layout.addWidget(QLabel("Von:"))
        self.edt_von = QDateEdit()
        self.edt_von.setCalendarPopup(True)
        self.edt_von.setDate(QDate.currentDate().addDays(-30))
        self.edt_von.setDisplayFormat("dd.MM.yyyy")
        filter_layout.addWidget(self.edt_von)

        filter_layout.addWidget(QLabel("Bis:"))
        self.edt_bis = QDateEdit()
        self.edt_bis.setCalendarPopup(True)
        self.edt_bis.setDate(QDate.currentDate())
        self.edt_bis.setDisplayFormat("dd.MM.yyyy")
        filter_layout.addWidget(self.edt_bis)

        filter_layout.addWidget(QLabel("Aktion:"))
        self.cmb_aktion = QComboBox()
        self.cmb_aktion.addItems([
            "Alle", "IMPORT", "EDIT", "ADD_MA", "REMOVE_MA",
            "DEACTIVATE_MA", "DELETE", "EXPORT", "SETTINGS",
        ])
        self.cmb_aktion.setMinimumWidth(110)
        filter_layout.addWidget(self.cmb_aktion)

        filter_layout.addWidget(QLabel("Benutzer:"))
        self.edt_benutzer = QLineEdit()
        self.edt_benutzer.setPlaceholderText("Benutzername …")
        self.edt_benutzer.setMinimumWidth(120)
        filter_layout.addWidget(self.edt_benutzer)

        btn_suchen = QPushButton("🔍  Suchen")
        btn_suchen.clicked.connect(self._lade_changes)
        filter_layout.addWidget(btn_suchen)

        filter_layout.addStretch()

        btn_csv = QPushButton("📥  CSV Export")
        btn_csv.setProperty("secondary", "true")
        btn_csv.clicked.connect(self._export_csv)
        filter_layout.addWidget(btn_csv)

        btn_aktualisieren = QPushButton("🔄  Aktualisieren")
        btn_aktualisieren.setProperty("flat", "true")
        btn_aktualisieren.clicked.connect(self._lade_changes)
        filter_layout.addWidget(btn_aktualisieren)

        layout.addWidget(filter_box)

        # Tabelle
        self.tabelle = QTableWidget()
        self.tabelle.setColumnCount(len(self.SPALTEN))
        self.tabelle.setHorizontalHeaderLabels(self.SPALTEN)
        self.tabelle.setAlternatingRowColors(True)
        self.tabelle.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabelle.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.horizontalHeader().setStretchLastSection(True)
        self.tabelle.setSortingEnabled(True)
        layout.addWidget(self.tabelle, stretch=1)

        # Info
        self.lbl_info = QLabel("Lade Daten …")
        self.lbl_info.setProperty("muted", "true")
        layout.addWidget(self.lbl_info)

    def _lade_changes(self):
        """Lädt Audit-Einträge mit aktiven Filtern."""
        von_datum = self.edt_von.date().toString("yyyy-MM-dd")
        bis_datum = self.edt_bis.date().toString("yyyy-MM-dd")
        aktion = self.cmb_aktion.currentText()
        benutzer = self.edt_benutzer.text().strip()

        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            eintraege = db.get_changes(
                von_datum=von_datum,
                bis_datum=bis_datum,
                aktion=aktion,
                benutzer=benutzer if benutzer else None,
                limit=1000,
            )
        except Exception as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Fehler", f"Änderungshistorie konnte nicht geladen werden:\n{exc}")
            return
        finally:
            QApplication.restoreOverrideCursor()

        self.tabelle.setSortingEnabled(False)
        self.tabelle.setRowCount(len(eintraege))

        # Aktions-Farben
        aktion_farben = {
            "IMPORT":       CD.BLAU,
            "EDIT":         CD.GELB,
            "ADD_MA":       CD.GRUEN,
            "DEACTIVATE_MA": CD.ORANGE,
            "EXPORT":       CD.LILA,
            "SETTINGS":     CD.HELL_TEXT_MUTED,
            "DELETE":       CD.ROT,
        }

        for zeile, e in enumerate(eintraege):
            werte = [
                e["zeitstempel"],
                e["benutzer"],
                e["aktion"],
                e["tabelle"] or "",
                str(e["datensatz_id"]) if e["datensatz_id"] else "",
                e["feld"] or "",
                e["alter_wert"] or "",
                e["neuer_wert"] or "",
                e["beschreibung"] or "",
            ]
            farbe = aktion_farben.get(e["aktion"])

            for col, wert in enumerate(werte):
                item = QTableWidgetItem(wert)
                if col == 2 and farbe:   # Aktions-Spalte einfärben
                    item.setForeground(QColor(farbe))
                    item.setFont(item.font())
                self.tabelle.setItem(zeile, col, item)

        self.tabelle.resizeColumnsToContents()
        self.tabelle.setSortingEnabled(True)
        self.lbl_info.setText(f"{len(eintraege)} Einträge gefunden.")

    def _export_csv(self):
        """Exportiert die aktuell angezeigte Tabelle als CSV-Datei."""
        pfad, _ = QFileDialog.getSaveFileName(
            self, "CSV exportieren", "aenderungshistorie.csv",
            "CSV-Dateien (*.csv)",
        )
        if not pfad:
            return

        try:
            with open(pfad, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(self.SPALTEN)
                for zeile in range(self.tabelle.rowCount()):
                    if self.tabelle.isRowHidden(zeile):
                        continue
                    row_data = []
                    for col in range(self.tabelle.columnCount()):
                        item = self.tabelle.item(zeile, col)
                        row_data.append(item.text() if item else "")
                    writer.writerow(row_data)
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", f"CSV-Export fehlgeschlagen:\n{exc}")
            return

        QMessageBox.information(
            self, "Export erfolgreich",
            f"Änderungshistorie wurde exportiert:\n{pfad}",
        )
