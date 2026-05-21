"""
Datei: src/mitarbeiter_dialog.py
Zweck: MitarbeiterView (Listenansicht) und MitarbeiterDialog (Anlegen/Bearbeiten).
       Kein Löschen – nur Soft-Delete (Deaktivieren).
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QDialog, QLineEdit,
    QComboBox, QTextEdit, QMessageBox, QCheckBox, QGroupBox,
    QFrame, QApplication, QSizePolicy,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from cd import CD
import database as db


# ──────────────────────────────────────────────────────────────────────────────
# Mitarbeiter-Dialog (Anlegen / Bearbeiten)
# ──────────────────────────────────────────────────────────────────────────────

class MitarbeiterDialog(QDialog):
    """Dialog zum Anlegen oder Bearbeiten eines Mitarbeiters."""

    def __init__(self, parent=None, ma_id: int = None):
        super().__init__(parent)
        self._ma_id = ma_id
        self._ma_data = None
        self.setWindowTitle(
            "Mitarbeiter bearbeiten" if ma_id else "Neuer Mitarbeiter"
        )
        self.setModal(True)
        self.setMinimumWidth(460)

        if ma_id:
            self._ma_data = db.get_mitarbeiter_by_id(ma_id)

        self._build_ui()
        if self._ma_data:
            self._felder_besetzen()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(12)

        # Überschrift
        titel = QLabel(
            "Mitarbeiter bearbeiten" if self._ma_id else "Neuer Mitarbeiter"
        )
        titel.setProperty("heading", "true")
        layout.addWidget(titel)

        # Formular-GroupBox
        form_box = QGroupBox("Stammdaten")
        form_layout = QVBoxLayout(form_box)
        form_layout.setSpacing(8)

        # Name (Pflichtfeld)
        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("Nachname *:"))
        self.edt_nachname = QLineEdit()
        self.edt_nachname.setPlaceholderText("Nachname")
        name_row.addWidget(self.edt_nachname)
        name_row.addWidget(QLabel("Vorname *:"))
        self.edt_vorname = QLineEdit()
        self.edt_vorname.setPlaceholderText("Vorname")
        name_row.addWidget(self.edt_vorname)
        form_layout.addLayout(name_row)

        # Personalnummer
        pnr_row = QHBoxLayout()
        pnr_row.addWidget(QLabel("Personalnummer:"))
        self.edt_pnr = QLineEdit()
        self.edt_pnr.setPlaceholderText("z.B. MA-042")
        pnr_row.addWidget(self.edt_pnr)
        form_layout.addLayout(pnr_row)

        # Gruppe + Beschäftigungsart
        gb_row = QHBoxLayout()
        gb_row.addWidget(QLabel("Gruppe:"))
        self.edt_gruppe = QLineEdit()
        self.edt_gruppe.setPlaceholderText("z.B. PRM, EHS, Dispatch")
        gb_row.addWidget(self.edt_gruppe)
        gb_row.addSpacing(12)
        gb_row.addWidget(QLabel("Beschäftigungsart:"))
        self.cmb_beschaeftigung = QComboBox()
        self.cmb_beschaeftigung.addItems(
            ["", "Vollzeit", "Teilzeit", "Minijob", "Ehrenamt"]
        )
        gb_row.addWidget(self.cmb_beschaeftigung)
        form_layout.addLayout(gb_row)

        # Eintrittsdatum
        ein_row = QHBoxLayout()
        ein_row.addWidget(QLabel("Eintrittsdatum:"))
        self.edt_eintritt = QLineEdit()
        self.edt_eintritt.setPlaceholderText("YYYY-MM-DD")
        ein_row.addWidget(self.edt_eintritt)
        ein_row.addStretch()
        form_layout.addLayout(ein_row)

        # Notiz
        form_layout.addWidget(QLabel("Notiz:"))
        self.txt_notiz = QTextEdit()
        self.txt_notiz.setMaximumHeight(70)
        self.txt_notiz.setPlaceholderText("Optionale Bemerkung …")
        form_layout.addWidget(self.txt_notiz)

        layout.addWidget(form_box)

        # Pflichtfeld-Hinweis
        hint = QLabel("* Pflichtfelder")
        hint.setProperty("muted", "true")
        layout.addWidget(hint)

        # Buttons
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

    def _felder_besetzen(self):
        """Füllt Formularfelder mit vorhandenen Daten."""
        d = self._ma_data
        self.edt_nachname.setText(d["nachname"] or "")
        self.edt_vorname.setText(d["vorname"] or "")
        self.edt_pnr.setText(d["personalnummer"] or "")
        self.edt_gruppe.setText(d["gruppe"] or "")
        idx = self.cmb_beschaeftigung.findText(d["beschaeftigung"] or "")
        if idx >= 0:
            self.cmb_beschaeftigung.setCurrentIndex(idx)
        self.edt_eintritt.setText(d["eintritt"] or "")
        self.txt_notiz.setPlainText(d["notiz"] or "")

    def _speichern(self):
        nachname = self.edt_nachname.text().strip()
        vorname = self.edt_vorname.text().strip()

        if not nachname or not vorname:
            QMessageBox.warning(
                self, "Fehlende Angaben",
                "Bitte geben Sie Vor- und Nachname ein.",
            )
            return

        try:
            if self._ma_id:
                db.update_mitarbeiter(
                    self._ma_id,
                    nachname=nachname,
                    vorname=vorname,
                    personalnummer=self.edt_pnr.text().strip() or None,
                    gruppe=self.edt_gruppe.text().strip() or None,
                    beschaeftigung=self.cmb_beschaeftigung.currentText() or None,
                    eintritt=self.edt_eintritt.text().strip() or None,
                    notiz=self.txt_notiz.toPlainText().strip() or None,
                )
            else:
                db.insert_mitarbeiter(
                    nachname=nachname,
                    vorname=vorname,
                    personalnummer=self.edt_pnr.text().strip() or None,
                    gruppe=self.edt_gruppe.text().strip() or None,
                    beschaeftigung=self.cmb_beschaeftigung.currentText() or None,
                    eintritt=self.edt_eintritt.text().strip() or None,
                    notiz=self.txt_notiz.toPlainText().strip() or None,
                )
        except Exception as exc:
            QMessageBox.critical(
                self, "Fehler",
                f"Mitarbeiter konnte nicht gespeichert werden:\n{exc}",
            )
            return

        self.accept()


# ──────────────────────────────────────────────────────────────────────────────
# Mitarbeiter-Liste (View)
# ──────────────────────────────────────────────────────────────────────────────

class MitarbeiterView(QWidget):
    """Listenansicht aller Mitarbeiter mit CRUD-Aktionen."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self._lade_mitarbeiter()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)

        # Überschrift + Toolbar
        toolbar = QHBoxLayout()

        titel = QLabel("Mitarbeiterverwaltung")
        titel.setProperty("heading", "true")
        toolbar.addWidget(titel)
        toolbar.addStretch()

        # Filter
        self.edt_suche = QLineEdit()
        self.edt_suche.setPlaceholderText("Name / Gruppe suchen …")
        self.edt_suche.setMinimumWidth(200)
        self.edt_suche.textChanged.connect(self._filter_tabelle)
        toolbar.addWidget(self.edt_suche)

        self.chk_inaktive = QCheckBox("Inaktive anzeigen")
        self.chk_inaktive.stateChanged.connect(self._lade_mitarbeiter)
        toolbar.addWidget(self.chk_inaktive)

        toolbar.addSpacing(12)

        self.btn_neu = QPushButton("➕  Neu")
        self.btn_neu.clicked.connect(self._neuer_mitarbeiter)
        toolbar.addWidget(self.btn_neu)

        self.btn_bearbeiten = QPushButton("✏️  Bearbeiten")
        self.btn_bearbeiten.setProperty("secondary", "true")
        self.btn_bearbeiten.setEnabled(False)
        self.btn_bearbeiten.clicked.connect(self._bearbeiten)
        toolbar.addWidget(self.btn_bearbeiten)

        self.btn_deaktivieren = QPushButton("🚫  Deaktivieren")
        self.btn_deaktivieren.setProperty("flat", "true")
        self.btn_deaktivieren.setEnabled(False)
        self.btn_deaktivieren.clicked.connect(self._deaktivieren)
        toolbar.addWidget(self.btn_deaktivieren)

        layout.addLayout(toolbar)

        # Tabelle
        self.tabelle = QTableWidget()
        self.tabelle.setColumnCount(8)
        self.tabelle.setHorizontalHeaderLabels([
            "ID", "Personalnr.", "Nachname", "Vorname",
            "Gruppe", "Beschäftigung", "Eintritt", "Status",
        ])
        self.tabelle.setAlternatingRowColors(True)
        self.tabelle.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabelle.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabelle.setSelectionMode(QTableWidget.SingleSelection)
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.horizontalHeader().setStretchLastSection(True)
        self.tabelle.setColumnHidden(0, True)   # ID ausblenden
        self.tabelle.itemSelectionChanged.connect(self._auswahl_geaendert)
        self.tabelle.itemDoubleClicked.connect(self._bearbeiten)
        layout.addWidget(self.tabelle, stretch=1)

        # Info-Label
        self.lbl_info = QLabel("")
        self.lbl_info.setProperty("muted", "true")
        layout.addWidget(self.lbl_info)

    def _lade_mitarbeiter(self):
        """Lädt alle Mitarbeiter aus der DB in die Tabelle."""
        nur_aktive = not self.chk_inaktive.isChecked()
        try:
            mitarbeiter = db.get_mitarbeiter_alle(nur_aktive=nur_aktive)
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", f"Mitarbeiter konnten nicht geladen werden:\n{exc}")
            return

        self.tabelle.setRowCount(len(mitarbeiter))
        for zeile, ma in enumerate(mitarbeiter):
            aktiv = ma["aktiv"]

            id_item = QTableWidgetItem(str(ma["id"]))
            id_item.setData(Qt.UserRole, ma["id"])
            self.tabelle.setItem(zeile, 0, id_item)

            self.tabelle.setItem(zeile, 1, QTableWidgetItem(ma["personalnummer"] or ""))
            self.tabelle.setItem(zeile, 2, QTableWidgetItem(ma["nachname"] or ""))
            self.tabelle.setItem(zeile, 3, QTableWidgetItem(ma["vorname"] or ""))
            self.tabelle.setItem(zeile, 4, QTableWidgetItem(ma["gruppe"] or ""))
            self.tabelle.setItem(zeile, 5, QTableWidgetItem(ma["beschaeftigung"] or ""))
            self.tabelle.setItem(zeile, 6, QTableWidgetItem(ma["eintritt"] or ""))

            status_text = "Aktiv" if aktiv else "Inaktiv"
            status_item = QTableWidgetItem(status_text)
            if not aktiv:
                status_item.setForeground(QColor(CD.HELL_TEXT_MUTED))
                for col in range(8):
                    item = self.tabelle.item(zeile, col)
                    if item:
                        item.setForeground(QColor(CD.HELL_TEXT_MUTED))
            self.tabelle.setItem(zeile, 7, status_item)

        self.tabelle.resizeColumnsToContents()
        self.tabelle.setColumnHidden(0, True)
        self.lbl_info.setText(f"{len(mitarbeiter)} Mitarbeiter geladen.")
        self._filter_tabelle()

    def _filter_tabelle(self):
        suche = self.edt_suche.text().strip().lower()
        for zeile in range(self.tabelle.rowCount()):
            if not suche:
                self.tabelle.setRowHidden(zeile, False)
                continue
            zeile_text = ""
            for col in range(1, 7):
                item = self.tabelle.item(zeile, col)
                if item:
                    zeile_text += item.text().lower() + " "
            self.tabelle.setRowHidden(zeile, suche not in zeile_text)

    def _auswahl_geaendert(self):
        hat_auswahl = bool(self.tabelle.selectedItems())
        self.btn_bearbeiten.setEnabled(hat_auswahl)
        self.btn_deaktivieren.setEnabled(hat_auswahl)

        if hat_auswahl:
            zeile = self.tabelle.currentRow()
            id_item = self.tabelle.item(zeile, 0)
            if id_item:
                ma_id = id_item.data(Qt.UserRole)
                ma = db.get_mitarbeiter_by_id(ma_id)
                if ma:
                    aktiv = ma["aktiv"]
                    self.btn_deaktivieren.setText(
                        "✅  Reaktivieren" if not aktiv else "🚫  Deaktivieren"
                    )

    def _get_ausgewaehlte_ma_id(self) -> int | None:
        zeile = self.tabelle.currentRow()
        if zeile < 0:
            return None
        id_item = self.tabelle.item(zeile, 0)
        return id_item.data(Qt.UserRole) if id_item else None

    def _neuer_mitarbeiter(self):
        dialog = MitarbeiterDialog(parent=self)
        if dialog.exec() == QDialog.Accepted:
            self._lade_mitarbeiter()
            if self.window():
                self.window().set_status("Mitarbeiter angelegt.", 4000)

    def _bearbeiten(self):
        ma_id = self._get_ausgewaehlte_ma_id()
        if not ma_id:
            return
        dialog = MitarbeiterDialog(parent=self, ma_id=ma_id)
        if dialog.exec() == QDialog.Accepted:
            self._lade_mitarbeiter()
            if self.window():
                self.window().set_status("Mitarbeiter gespeichert.", 4000)

    def _deaktivieren(self):
        ma_id = self._get_ausgewaehlte_ma_id()
        if not ma_id:
            return

        ma = db.get_mitarbeiter_by_id(ma_id)
        if not ma:
            return

        aktiv = ma["aktiv"]
        name = f"{ma['nachname']} {ma['vorname']}"

        if aktiv:
            antwort = QMessageBox.question(
                self,
                "Mitarbeiter deaktivieren",
                f"Soll '{name}' wirklich deaktiviert werden?\n\n"
                "Der Mitarbeiter bleibt in historischen Dienstplänen sichtbar.",
                QMessageBox.Yes | QMessageBox.No,
            )
            if antwort != QMessageBox.Yes:
                return
            try:
                db.deactivate_mitarbeiter(ma_id)
                if self.window():
                    self.window().set_status(f"'{name}' wurde deaktiviert.", 4000)
            except Exception as exc:
                QMessageBox.critical(self, "Fehler", f"Deaktivierung fehlgeschlagen:\n{exc}")
        else:
            try:
                db.reactivate_mitarbeiter(ma_id)
                if self.window():
                    self.window().set_status(f"'{name}' wurde reaktiviert.", 4000)
            except Exception as exc:
                QMessageBox.critical(self, "Fehler", f"Reaktivierung fehlgeschlagen:\n{exc}")

        self._lade_mitarbeiter()
