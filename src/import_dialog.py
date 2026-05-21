"""
Datei: src/import_dialog.py
Zweck: Dialog zum Importieren von Excel-Dienstplänen in die Datenbank.
       Vorschau der erkannten Daten, Konfliktbehandlung, DB-Backup vor Import.
"""

from __future__ import annotations
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QFileDialog, QMessageBox,
    QProgressBar, QComboBox, QApplication, QFrame, QGroupBox,
    QCheckBox, QSizePolicy,
)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor

from cd import CD
import database as db
from excel_parser import DienstplanParser


# ──────────────────────────────────────────────────────────────────────────────
# Import-Worker (Thread)
# ──────────────────────────────────────────────────────────────────────────────

class ImportWorker(QThread):
    """Führt den eigentlichen Datenbankimport im Hintergrund-Thread aus."""

    fortschritt = Signal(int, str)   # (prozent, nachricht)
    fertig = Signal(int)             # anzahl_importiert
    fehler = Signal(str)

    def __init__(self, parse_ergebnis: dict, ueberschreiben: bool = True):
        super().__init__()
        self._ergebnis = parse_ergebnis
        self._ueberschreiben = ueberschreiben

    def run(self):
        try:
            ergebnis = self._ergebnis
            jahr = ergebnis["jahr"]
            monat = ergebnis["monat"]
            mitarbeiter_liste = ergebnis["mitarbeiter"]
            quelle = ergebnis.get("quelle_datei", "")

            gesamt = len(mitarbeiter_liste)
            gesamt_eintraege = 0

            self.fortschritt.emit(0, "Erstelle Datenbankbackup …")
            db.backup_db()

            self.fortschritt.emit(5, "Erstelle Monatseintrag …")
            monat_id = db.get_oder_erstelle_monat(
                jahr, monat,
                bezeichnung=ergebnis.get("bezeichnung"),
                quelle_datei=quelle,
            )

            for i, ma_data in enumerate(mitarbeiter_liste):
                nachname = ma_data["nachname"]
                vorname = ma_data["vorname"]
                gruppe = ma_data.get("gruppe", "")

                # Mitarbeiter in DB suchen oder anlegen
                ma_row = db.get_mitarbeiter_by_name(nachname, vorname)
                if ma_row:
                    ma_id = ma_row["id"]
                else:
                    ma_id = db.insert_mitarbeiter(
                        nachname=nachname,
                        vorname=vorname,
                        gruppe=gruppe,
                    )

                # Hubwagenfahrer-Flag aus Excel-Markierung übernehmen
                if ma_data.get("ist_hubwagenfahrer"):
                    db.set_hubwagenfahrer(ma_id, True)

                # Einträge als Batch vorbereiten
                eintraege_batch = []
                for datum_str, eintrag in ma_data["eintraege"].items():
                    eintraege_batch.append(
                        {
                            "mitarbeiter_id": ma_id,
                            "datum": datum_str,
                            "code": eintrag.get("code", ""),
                            "beginn": eintrag.get("beginn", ""),
                            "ende": eintrag.get("ende", ""),
                            "kommentar": eintrag.get("kommentar", ""),
                        }
                    )

                count = db.import_eintraege_batch(
                    monat_id, eintraege_batch, ueberschreiben=self._ueberschreiben
                )
                gesamt_eintraege += count

                prozent = 5 + int((i + 1) / gesamt * 90)
                self.fortschritt.emit(
                    prozent,
                    f"Importiere: {nachname} {vorname} ({i + 1}/{gesamt})",
                )

            # Quelle aktualisieren (falls Monat schon existierte)
            db.update_monat_quelle(monat_id, quelle)

            self.fortschritt.emit(100, "Import abgeschlossen.")
            self.fertig.emit(gesamt_eintraege)

        except Exception as exc:
            self.fehler.emit(str(exc))


# ──────────────────────────────────────────────────────────────────────────────
# Import-Dialog
# ──────────────────────────────────────────────────────────────────────────────

class ImportDialog(QDialog):
    """Dialog: Excel-Dienstpläne auswählen, Vorschau und Import."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Dienstplan importieren")
        self.setModal(True)
        self.setMinimumSize(900, 620)
        self._parse_ergebnisse: list[dict] = []
        self._worker: ImportWorker | None = None
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(12)

        # Titel
        titel = QLabel("Excel-Dienstplan importieren")
        titel.setProperty("heading", "true")
        layout.addWidget(titel)

        # Dateiauswahl
        datei_box = QGroupBox("Dateien auswählen")
        datei_layout = QVBoxLayout(datei_box)

        datei_row = QHBoxLayout()
        self.lbl_dateien = QLabel("Keine Dateien ausgewählt.")
        self.lbl_dateien.setProperty("muted", "true")
        self.lbl_dateien.setWordWrap(True)
        datei_row.addWidget(self.lbl_dateien, stretch=1)
        self.btn_waehlen = QPushButton("Dateien auswählen …")
        self.btn_waehlen.clicked.connect(self._dateien_waehlen)
        datei_row.addWidget(self.btn_waehlen)
        datei_layout.addLayout(datei_row)

        layout.addWidget(datei_box)

        # Optionen
        optionen_box = QGroupBox("Importoptionen")
        opt_layout = QHBoxLayout(optionen_box)

        self.chk_ueberschreiben = QCheckBox(
            "Vorhandene Einträge überschreiben (empfohlen)"
        )
        self.chk_ueberschreiben.setChecked(True)
        opt_layout.addWidget(self.chk_ueberschreiben)
        opt_layout.addStretch()
        layout.addWidget(optionen_box)

        # Vorschau
        vorschau_box = QGroupBox("Vorschau erkannter Daten")
        vorschau_layout = QVBoxLayout(vorschau_box)

        self.lbl_vorschau_info = QLabel(
            "Wählen Sie Excel-Dateien aus, um eine Vorschau zu sehen."
        )
        self.lbl_vorschau_info.setProperty("muted", "true")
        vorschau_layout.addWidget(self.lbl_vorschau_info)

        self.tabelle_vorschau = QTableWidget()
        self.tabelle_vorschau.setAlternatingRowColors(True)
        self.tabelle_vorschau.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabelle_vorschau.verticalHeader().setVisible(False)
        self.tabelle_vorschau.setColumnCount(6)
        self.tabelle_vorschau.setHorizontalHeaderLabels(
            ["Format", "Bezeichnung", "Mitarbeiter", "Betreuer / Dispo / Krank", "Quelldatei", "Status"]
        )
        self.tabelle_vorschau.horizontalHeader().setStretchLastSection(True)
        vorschau_layout.addWidget(self.tabelle_vorschau)

        layout.addWidget(vorschau_box, stretch=1)

        # Fortschritt
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setMaximum(100)
        layout.addWidget(self.progress_bar)

        self.lbl_progress = QLabel("")
        self.lbl_progress.setProperty("muted", "true")
        self.lbl_progress.setVisible(False)
        layout.addWidget(self.lbl_progress)

        # Buttons
        btn_box = QHBoxLayout()
        btn_box.addStretch()
        self.btn_abbrechen = QPushButton("Abbrechen")
        self.btn_abbrechen.setProperty("secondary", "true")
        self.btn_abbrechen.clicked.connect(self.reject)
        self.btn_importieren = QPushButton("Importieren")
        self.btn_importieren.setEnabled(False)
        self.btn_importieren.clicked.connect(self._starte_import)
        btn_box.addWidget(self.btn_abbrechen)
        btn_box.addWidget(self.btn_importieren)
        layout.addLayout(btn_box)

    def _dateien_waehlen(self):
        """Öffnet Dateidialog und parst ausgewählte Excel-Dateien."""
        standard_pfad = db.get_setting("import_pfad", "")
        dateien, _ = QFileDialog.getOpenFileNames(
            self,
            "Excel-Dienstpläne auswählen",
            standard_pfad,
            "Excel-Dateien (*.xlsx *.xls)",
        )
        if not dateien:
            return

        QApplication.setOverrideCursor(Qt.WaitCursor)
        self._parse_ergebnisse = []
        parser = DienstplanParser()

        for pfad in dateien:
            ergebnis = parser.parse(Path(pfad))
            self._parse_ergebnisse.append(ergebnis)

        QApplication.restoreOverrideCursor()

        # Anzeige
        datei_namen = ", ".join(Path(p).name for p in dateien)
        self.lbl_dateien.setText(f"Ausgewählt: {datei_namen}")

        self._update_vorschau()
        self.btn_importieren.setEnabled(bool(self._parse_ergebnisse))

    def _update_vorschau(self):
        """Füllt die Vorschau-Tabelle mit den geparsten Ergebnissen."""
        self.tabelle_vorschau.setRowCount(len(self._parse_ergebnisse))

        for zeile, ergebnis in enumerate(self._parse_ergebnisse):
            fehler     = ergebnis.get("fehler", [])
            statistik  = ergebnis.get("statistik", {})
            fmt        = ergebnis.get("format", "monatsplan")
            ma_count   = statistik.get("mitarbeiter_erkannt", 0)

            # Spalte 0: Format
            fmt_label = "Tagesplan" if fmt == "tagesplan" else "Monatsplan"
            self.tabelle_vorschau.setItem(zeile, 0, QTableWidgetItem(fmt_label))

            # Spalte 1: Bezeichnung
            self.tabelle_vorschau.setItem(
                zeile, 1, QTableWidgetItem(ergebnis.get("bezeichnung", ""))
            )

            # Spalte 2: Mitarbeiter gesamt
            self.tabelle_vorschau.setItem(
                zeile, 2, QTableWidgetItem(str(ma_count))
            )

            # Spalte 3: Betreuer / Dispo / Krank (nur bei Tagesplan sinnvoll)
            if fmt == "tagesplan":
                b = statistik.get("betreuer_count", 0)
                d = statistik.get("dispo_count", 0)
                k = statistik.get("kranke_count", 0)
                detail = f"{b} / {d} / {k}"
            else:
                tage = statistik.get("tage_im_monat", 0)
                detail = f"{tage} Tage"
            self.tabelle_vorschau.setItem(zeile, 3, QTableWidgetItem(detail))

            # Spalte 4: Quelldatei
            self.tabelle_vorschau.setItem(
                zeile, 4, QTableWidgetItem(ergebnis.get("quelle_datei", ""))
            )

            # Spalte 5: Status
            if fehler:
                status_item = QTableWidgetItem(f"⚠ {'; '.join(fehler[:2])}")
                status_item.setForeground(QColor(CD.ORANGE))
            elif ma_count == 0:
                status_item = QTableWidgetItem("⚠ Keine Mitarbeiter erkannt")
                status_item.setForeground(QColor(CD.ORANGE))
            else:
                monat_row = db.get_monat(ergebnis["jahr"], ergebnis["monat"])
                if monat_row:
                    status_item = QTableWidgetItem("⚡ Monat bereits vorhanden")
                    status_item.setForeground(QColor(CD.GELB))
                else:
                    status_item = QTableWidgetItem("✓ Bereit zum Import")
                    status_item.setForeground(QColor(CD.GRUEN))
            self.tabelle_vorschau.setItem(zeile, 5, status_item)

        info_parts = []
        for e in self._parse_ergebnisse:
            s   = e.get("statistik", {})
            fmt = e.get("format", "monatsplan")
            if fmt == "tagesplan":
                info_parts.append(
                    f"{e.get('bezeichnung', '?')}: "
                    f"{s.get('mitarbeiter_erkannt', 0)} MA "
                    f"({s.get('betreuer_count', 0)} Betr. / "
                    f"{s.get('dispo_count', 0)} Dispo / "
                    f"{s.get('kranke_count', 0)} Krank)"
                )
            else:
                info_parts.append(
                    f"{e.get('bezeichnung', '?')}: "
                    f"{s.get('mitarbeiter_erkannt', 0)} Mitarbeiter"
                )
        self.lbl_vorschau_info.setText("  |  ".join(info_parts))

    def _starte_import(self):
        """Prüft Konflikte und startet den Import-Worker."""
        if not self._parse_ergebnisse:
            return

        # Konflikte prüfen
        konflikte = []
        for e in self._parse_ergebnisse:
            if db.get_monat(e["jahr"], e["monat"]):
                konflikte.append(e.get("bezeichnung", "?"))

        if konflikte and not self.chk_ueberschreiben.isChecked():
            antwort = QMessageBox.question(
                self,
                "Konflikte erkannt",
                f"Folgende Monate sind bereits vorhanden:\n"
                f"{', '.join(konflikte)}\n\n"
                "Sollen die vorhandenen Einträge überschrieben werden?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
            )
            if antwort == QMessageBox.Cancel:
                return
            ueberschreiben = antwort == QMessageBox.Yes
        else:
            ueberschreiben = self.chk_ueberschreiben.isChecked()

        # UI sperren
        self.btn_importieren.setEnabled(False)
        self.btn_waehlen.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.lbl_progress.setVisible(True)
        self.progress_bar.setValue(0)

        # Alle Ergebnisse nacheinander importieren (erstes Ergebnis)
        self._import_queue = list(self._parse_ergebnisse)
        self._ueberschreiben = ueberschreiben
        self._gesamt_importiert = 0
        self._naechsten_importieren()

    def _naechsten_importieren(self):
        if not self._import_queue:
            QMessageBox.information(
                self,
                "Import abgeschlossen",
                f"Der Import wurde erfolgreich abgeschlossen.\n"
                f"Importierte Einträge: {self._gesamt_importiert}",
            )
            self.accept()
            return

        ergebnis = self._import_queue.pop(0)
        self._worker = ImportWorker(ergebnis, self._ueberschreiben)
        self._worker.fortschritt.connect(self._update_fortschritt)
        self._worker.fertig.connect(self._import_fertig)
        self._worker.fehler.connect(self._import_fehler)
        self._worker.start()

    def _update_fortschritt(self, prozent: int, nachricht: str):
        self.progress_bar.setValue(prozent)
        self.lbl_progress.setText(nachricht)

    def _import_fertig(self, anzahl: int):
        self._gesamt_importiert += anzahl
        self._naechsten_importieren()

    def _import_fehler(self, fehlermeldung: str):
        QMessageBox.critical(
            self, "Importfehler",
            f"Beim Import ist ein Fehler aufgetreten:\n\n{fehlermeldung}",
        )
        self.btn_importieren.setEnabled(True)
        self.btn_waehlen.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.lbl_progress.setVisible(False)
