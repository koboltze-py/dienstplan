"""
Datei: src/dienstplan_view.py
Zweck: Haupt-GUI – Dienstplan-Ansicht im Nesk3-Stil.

Tagesplan-Ansicht (Standard):
  Tabelle: Kategorie | Name | Dienst | Von | Bis
  Abschnitte: Tagdienst / Nachtdienst / Sonstige / Krank-Tag / Krank-Nacht
  Doppelklick → Bearbeitungsdialog (Dienst + Von + Bis)

Monatsplan-Ansicht (umschaltbar):
  Kalender-Raster: Name | Gr. | Tag 1 … Tag 31
"""

from __future__ import annotations
import calendar
from datetime import datetime, timedelta

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QComboBox, QLineEdit,
    QDialog, QTextEdit, QMessageBox, QApplication, QFrame,
    QHeaderView, QDateEdit, QStackedWidget, QSizePolicy,
    QAbstractItemView, QMenu, QSpinBox,
)
from PySide6.QtCore import Qt, QDate, Signal
from PySide6.QtGui import QColor, QFont

from cd import CD
import database as db


# ── Dienst-Kategorisierung (analog Nesk3) ────────────────────────────────────

_TAG_BETREUER   = frozenset({'T', 'T10', 'T8', 'FB', 'FB1', 'FB2'})
_TAG_DISPO      = frozenset({'DT', 'DT3'})
_NACHT_BETREUER = frozenset({'N', 'N10', 'NF'})
_NACHT_DISPO    = frozenset({'DN', 'DN3', 'D'})
_KRANK_CODES    = frozenset({'K', 'KRANK'})

_ALLE_DIENST_TYPEN = [
    'T', 'T10', 'T8',
    'DT', 'DT3',
    'N', 'N10', 'NF',
    'DN', 'DN3', 'D',
    'K', 'FB', 'FB1', 'FB2',
    'F', 'S', 'U', 'FE', 'AZ',
]
_ALLE_ZEITEN = (
    [f"{h:02d}:{m:02d}" for h in range(5, 24) for m in (0, 15, 30, 45)]
    + ['00:00', '01:00', '02:00', '03:00', '04:00']
)


def _kategorie(code: str) -> str:
    """Gibt die Kategorie eines Dienst-Kürzels zurück."""
    c = (code or "").strip().upper()
    if c in _KRANK_CODES:
        return "krank"
    if c in _TAG_DISPO:
        return "tag_dispo"
    if c in _TAG_BETREUER:
        return "tag_betr"
    if c in _NACHT_DISPO:
        return "nacht_dispo"
    if c in _NACHT_BETREUER:
        return "nacht_betr"
    return "sonst"


# ── Bearbeitungsdialog (Nesk3-Stil) ──────────────────────────────────────────

class EditDienstDialog(QDialog):
    """Dialog zum Bearbeiten von Dienst-Kürzel, Von- und Bis-Zeit."""

    def __init__(self, eintrag: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Dienst bearbeiten")
        self.setMinimumWidth(360)
        self.setModal(True)
        self._eintrag = eintrag
        self.result_data: dict | None = None
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 16, 20, 16)

        # Name + Datum
        name_lbl = QLabel(
            f"{self._eintrag.get('nachname', '')} "
            f"{self._eintrag.get('vorname', '')}"
        )
        name_lbl.setFont(QFont(CD.FONT_FAMILY, CD.FONT_SIZE_LG, QFont.Weight.Bold))
        name_lbl.setStyleSheet(f"color: {CD.HELL_TEXT};")
        layout.addWidget(name_lbl)

        datum_lbl = QLabel(self._eintrag.get("datum", ""))
        datum_lbl.setStyleSheet(f"color: {CD.HELL_TEXT_MUTED}; font-size: 10pt;")
        layout.addWidget(datum_lbl)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet(f"color: {CD.HELL_BORDER};")
        layout.addWidget(line)

        # Dienst ComboBox
        layout.addWidget(QLabel("Dienst:"))
        self.cmb_dienst = QComboBox()
        self.cmb_dienst.setEditable(True)
        self.cmb_dienst.addItems(_ALLE_DIENST_TYPEN)
        current_dienst = (self._eintrag.get("schicht_code") or "").strip().upper()
        idx = self.cmb_dienst.findText(current_dienst)
        if idx >= 0:
            self.cmb_dienst.setCurrentIndex(idx)
        else:
            self.cmb_dienst.setCurrentText(current_dienst)
        layout.addWidget(self.cmb_dienst)

        # Von ComboBox
        layout.addWidget(QLabel("Von:"))
        self._schnellzeiten_leiste(layout, "von")
        self.cmb_von = QComboBox()
        self.cmb_von.setEditable(True)
        self.cmb_von.addItems(_ALLE_ZEITEN)
        self.cmb_von.setCurrentText(self._eintrag.get("beginn_zeit") or "")
        layout.addWidget(self.cmb_von)

        # Bis ComboBox
        layout.addWidget(QLabel("Bis:"))
        self._schnellzeiten_leiste(layout, "bis")
        self.cmb_bis = QComboBox()
        self.cmb_bis.setEditable(True)
        self.cmb_bis.addItems(_ALLE_ZEITEN)
        self.cmb_bis.setCurrentText(self._eintrag.get("ende_zeit") or "")
        layout.addWidget(self.cmb_bis)

        # Verlauf anzeigen (nur bei geänderten Einträgen)
        if self._eintrag.get("ist_geaendert"):
            geaendert_von_alt = self._eintrag.get("geaendert_von") or ""
            verlauf_zeile = QHBoxLayout()
            verlauf_info = QLabel(
                f"⚠ Geändert von: <b>{geaendert_von_alt}</b>" if geaendert_von_alt
                else "⚠ Eintrag wurde geändert"
            )
            verlauf_info.setStyleSheet("color: #FF6600; font-size: 9pt;")
            verlauf_info.setTextFormat(Qt.RichText)
            verlauf_zeile.addWidget(verlauf_info)
            verlauf_zeile.addStretch()
            btn_verlauf = QPushButton("📋 Verlauf")
            btn_verlauf.setFixedHeight(24)
            btn_verlauf.setStyleSheet(
                f"QPushButton {{ font-size: 9pt; padding: 1px 8px; "
                f"background: {CD.HELL_BG}; border: 1px solid {CD.HELL_BORDER}; "
                f"border-radius: 3px; color: {CD.HELL_TEXT}; }}"
                f"QPushButton:hover {{ background: {CD.HELL_HOVER}; }}"
            )
            btn_verlauf.clicked.connect(self._zeige_verlauf)
            verlauf_zeile.addWidget(btn_verlauf)
            layout.addLayout(verlauf_zeile)

        # Trennlinie
        line2 = QFrame()
        line2.setFrameShape(QFrame.HLine)
        line2.setStyleSheet(f"color: {CD.HELL_BORDER};")
        layout.addWidget(line2)

        # Pflichtfeld: Geändert von
        layout.addWidget(QLabel("Geändert von: *"))
        self.edt_geaendert_von = QLineEdit()
        self.edt_geaendert_von.setPlaceholderText("Name des Bearbeiters eingeben …")
        layout.addWidget(self.edt_geaendert_von)

        # Optionales Feld: Grund der Änderung
        layout.addWidget(QLabel("Grund der Änderung:"))
        self.edt_grund = QLineEdit()
        self.edt_grund.setPlaceholderText("z. B. Tausch, Krankmeldung, Korrektur …")
        layout.addWidget(self.edt_grund)

        # Buttons
        btn_box = QHBoxLayout()
        btn_box.addStretch()
        btn_abbrechen = QPushButton("Abbrechen")
        btn_abbrechen.setProperty("secondary", "true")
        btn_abbrechen.clicked.connect(self.reject)
        btn_speichern = QPushButton("Speichern")
        btn_speichern.clicked.connect(self._speichern)
        btn_box.addWidget(btn_abbrechen)
        btn_box.addWidget(btn_speichern)
        layout.addLayout(btn_box)

    def _zeige_verlauf(self):
        """Öffnet den Änderungshistorie-Dialog für diesen Eintrag."""
        dlg = HistorieDialog(eintrag=self._eintrag, parent=self)
        dlg.exec()

    def _schnellzeiten_leiste(self, layout, ziel: str):
        """Fügt eine Zeile +15/+30/+45/+60-Buttons ein. ziel='von'|'bis'."""
        row = QHBoxLayout()
        row.setSpacing(4)
        for minuten in (15, 30, 45, 60):
            btn = QPushButton(f"+{minuten}")
            btn.setFixedHeight(22)
            btn.setStyleSheet(
                "QPushButton { font-size: 9pt; padding: 1px 6px; "
                f"background: {CD.HELL_BG}; border: 1px solid {CD.HELL_BORDER}; "
                f"border-radius: 3px; color: {CD.HELL_TEXT}; }}"
                f"QPushButton:hover {{ background: {CD.HELL_HOVER}; }}"
            )
            btn.clicked.connect(lambda checked=False, m=minuten, z=ziel: self._addiere_minuten(z, m))
            row.addWidget(btn)
        row.addStretch()
        layout.addLayout(row)

    def _addiere_minuten(self, ziel: str, minuten: int):
        """Addiert 'minuten' auf die aktuelle Zeit im Von- oder Bis-Feld."""
        cmb = self.cmb_von if ziel == "von" else self.cmb_bis
        zeit_str = cmb.currentText().strip()
        try:
            t = datetime.strptime(zeit_str, "%H:%M")
            t = t + timedelta(minutes=minuten)
            cmb.setCurrentText(t.strftime("%H:%M"))
        except ValueError:
            pass

    def _speichern(self):
        geaendert_von = self.edt_geaendert_von.text().strip()
        if not geaendert_von:
            QMessageBox.warning(
                self,
                "Pflichtfeld fehlt",
                "Bitte gib an, wer die Änderung vorgenommen hat.",
            )
            self.edt_geaendert_von.setFocus()
            return
        self.result_data = {
            "dienst":        self.cmb_dienst.currentText().strip().upper(),
            "von":           self.cmb_von.currentText().strip(),
            "bis":           self.cmb_bis.currentText().strip(),
            "geaendert_von": geaendert_von,
            "grund":         self.edt_grund.text().strip(),
        }
        self.accept()


# ── Dialog: Änderungshistorie eines Eintrags ─────────────────────────────────



class EntfernenDialog(QDialog):
    """Pflichtfelder: Entfernt von + Grund, bevor ein Eintrag entfernt wird."""

    def __init__(self, eintrag: dict, parent=None):
        super().__init__(parent)
        self._eintrag   = eintrag
        self.result_data = None
        self.setWindowTitle("Eintrag entfernen")
        self.setModal(True)
        self.setMinimumWidth(380)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(16, 16, 16, 16)
        name  = f"{self._eintrag.get('nachname', '')} {self._eintrag.get('vorname', '')}".strip()
        code  = self._eintrag.get("schicht_code") or ""
        datum = _format_datum(self._eintrag.get("datum", ""))
        name_lbl = QLabel(f"✕  {name}  ({code})")
        name_lbl.setStyleSheet(f"font-size: 11pt; font-weight: bold; color: {CD.HELL_TEXT};")
        layout.addWidget(name_lbl)
        datum_lbl = QLabel(datum)
        datum_lbl.setStyleSheet(f"color: {CD.HELL_TEXT_MUTED}; font-size: 10pt;")
        layout.addWidget(datum_lbl)
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet(f"color: {CD.HELL_BORDER};")
        layout.addWidget(line)
        layout.addWidget(QLabel("Entfernt von: *"))
        self.edt_entfernt_von = QLineEdit()
        self.edt_entfernt_von.setPlaceholderText("Name des Bearbeiters eingeben ...")
        layout.addWidget(self.edt_entfernt_von)
        layout.addWidget(QLabel("Grund: *"))
        self.edt_grund = QLineEdit()
        self.edt_grund.setPlaceholderText("z. B. Ausfall, Tausch, Fehleingabe ...")
        layout.addWidget(self.edt_grund)
        btn_box = QHBoxLayout()
        btn_box.addStretch()
        btn_abbrechen = QPushButton("Abbrechen")
        btn_abbrechen.setProperty("secondary", "true")
        btn_abbrechen.clicked.connect(self.reject)
        btn_entfernen = QPushButton("✕ Entfernen")
        btn_entfernen.clicked.connect(self._bestaetigen)
        btn_box.addWidget(btn_abbrechen)
        btn_box.addWidget(btn_entfernen)
        layout.addLayout(btn_box)

    def _bestaetigen(self):
        entfernt_von = self.edt_entfernt_von.text().strip()
        grund        = self.edt_grund.text().strip()
        if not entfernt_von:
            QMessageBox.warning(self, "Pflichtfeld", "Bitte Entfernt von ausfullen.")
            self.edt_entfernt_von.setFocus()
            return
        if not grund:
            QMessageBox.warning(self, "Pflichtfeld", "Bitte einen Grund angeben.")
            self.edt_grund.setFocus()
            return
        self.result_data = {"entfernt_von": entfernt_von, "grund": grund}
        self.accept()

class HistorieDialog(QDialog):
    """Zeigt alle protokollierten Änderungen für einen Tagesplan-Eintrag."""

    def __init__(self, eintrag: dict, parent=None):
        super().__init__(parent)
        name = (
            f"{eintrag.get('nachname', '')} {eintrag.get('vorname', '')}".strip()
        )
        datum = eintrag.get("datum", "")
        self.setWindowTitle(f"Änderungshistorie – {name}  |  {_format_datum(datum)}")
        self.setMinimumSize(860, 500)
        self.resize(900, 540)
        self.setModal(True)
        self._eintrag_id = eintrag.get("id")
        self._name = name
        self._datum = datum
        self._build_ui()
        self._lade_daten()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 16, 20, 16)

        # Kopfzeile
        kopf = QHBoxLayout()
        lbl_titel = QLabel(f"Alle Änderungen für <b>{self._name}</b> am {_format_datum(self._datum)}")
        lbl_titel.setTextFormat(Qt.RichText)
        lbl_titel.setStyleSheet(f"font-size: {CD.FONT_SIZE_MD}pt; color: {CD.HELL_TEXT};")
        kopf.addWidget(lbl_titel)
        kopf.addStretch()
        self.lbl_anzahl = QLabel("")
        self.lbl_anzahl.setStyleSheet(f"color: {CD.HELL_TEXT_MUTED}; font-size: 10pt;")
        kopf.addWidget(self.lbl_anzahl)
        layout.addLayout(kopf)

        # Trennlinie
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet(f"color: {CD.HELL_BORDER};")
        layout.addWidget(line)

        # Tabelle
        self.tabelle = QTableWidget()
        self.tabelle.setColumnCount(5)
        self.tabelle.setHorizontalHeaderLabels(
            ["Zeitpunkt", "Benutzer", "Aktion", "Beschreibung", "Grund"]
        )
        hdr = self.tabelle.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.Stretch)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        hdr.setMinimumSectionSize(60)
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.verticalHeader().setDefaultSectionSize(30)
        self.tabelle.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabelle.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabelle.setAlternatingRowColors(True)
        self.tabelle.setWordWrap(True)
        self.tabelle.setShowGrid(True)
        layout.addWidget(self.tabelle)

        # Button-Zeile
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_close = QPushButton("Schließen")
        btn_close.setMinimumWidth(100)
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_close)
        layout.addLayout(btn_row)

    def _lade_daten(self):
        if not self._eintrag_id:
            return
        eintraege = db.get_changes_fuer_eintrag(self._eintrag_id)
        self.lbl_anzahl.setText(f"{len(eintraege)} Einträge")
        self.tabelle.setRowCount(len(eintraege))

        aktion_farben = {
            "EDIT":   ("#FF8C00", "#ffffff"),
            "REVERT": ("#1565a8", "#ffffff"),
            "ADD_EINTRAG": ("#27AE60", "#ffffff"),
            "DEL_EINTRAG": ("#8b0000", "#ffffff"),
        }

        for row, eintrag in enumerate(eintraege):
            zeitstempel  = (eintrag["zeitstempel"] or "")[:16].replace("T", " ")
            benutzer     = eintrag["benutzer"] or "–"
            aktion       = eintrag["aktion"] or "–"
            beschreibung = eintrag["beschreibung"] or "–"
            grund        = eintrag["grund"] or "–"

            farbe_bg, farbe_fg = aktion_farben.get(aktion, ("#f9f9f9", "#1a1a1a"))

            werte = [zeitstempel, benutzer, aktion, beschreibung, grund]
            for col, val in enumerate(werte):
                it = QTableWidgetItem(val)
                it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                # Aktion-Spalte (col 2) farbig markieren
                if col == 2:
                    it.setBackground(QColor(farbe_bg))
                    it.setForeground(QColor(farbe_fg))
                    it.setTextAlignment(Qt.AlignCenter)
                self.tabelle.setItem(row, col, it)

        self.tabelle.resizeRowsToContents()


# ── Dialog: Mitarbeiter zu einem Tagesplan hinzufügen ─────────────────────────

class MitarbeiterHinzufuegenDialog(QDialog):
    """
    Zeigt alle aktiven MA ohne Eintrag für 'datum'.
    Erlaubt Auswahl + Zuweisung von Dienst / Von / Bis.
    """

    def __init__(self, datum: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Mitarbeiter hinzufügen – {_format_datum(datum)}")
        self.setMinimumSize(540, 480)
        self.setModal(True)
        self._datum = datum
        self.result_data: dict | None = None   # {mitarbeiter_id, dienst, von, bis}
        self._alle_ma: list = []
        self._build_ui()
        self._lade_mitarbeiter()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 14, 16, 14)

        # Suche
        suche_zeile = QHBoxLayout()
        suche_zeile.addWidget(QLabel("Suchen:"))
        self.edt_suche = QLineEdit()
        self.edt_suche.setPlaceholderText("Name eingeben …")
        self.edt_suche.textChanged.connect(self._filter_ma)
        suche_zeile.addWidget(self.edt_suche, stretch=1)
        layout.addLayout(suche_zeile)

        # MA-Tabelle
        self.ma_tabelle = QTableWidget()
        self.ma_tabelle.setColumnCount(3)
        self.ma_tabelle.setHorizontalHeaderLabels(["Name", "Gruppe", "Beschäftigung"])
        self.ma_tabelle.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.ma_tabelle.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.ma_tabelle.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.ma_tabelle.verticalHeader().setVisible(False)
        self.ma_tabelle.verticalHeader().setDefaultSectionSize(24)
        self.ma_tabelle.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.ma_tabelle.setSelectionMode(QAbstractItemView.SingleSelection)
        self.ma_tabelle.setEditTriggers(QTableWidget.NoEditTriggers)
        self.ma_tabelle.setAlternatingRowColors(True)
        self.ma_tabelle.itemSelectionChanged.connect(self._auswahl_geaendert)
        self.ma_tabelle.itemDoubleClicked.connect(self._speichern)
        layout.addWidget(self.ma_tabelle, stretch=1)

        # Dienst / Von / Bis
        zeiten_frame = QFrame()
        zeiten_frame.setStyleSheet(
            f"background:{CD.HELL_BG_WIDGET}; border:1px solid {CD.HELL_BORDER}; border-radius:4px;"
        )
        zeiten_layout = QHBoxLayout(zeiten_frame)
        zeiten_layout.setContentsMargins(10, 6, 10, 6)
        zeiten_layout.setSpacing(12)

        zeiten_layout.addWidget(QLabel("Dienst:"))
        self.cmb_dienst = QComboBox()
        self.cmb_dienst.setEditable(True)
        self.cmb_dienst.addItems(_ALLE_DIENST_TYPEN)
        self.cmb_dienst.setCurrentText("T")
        self.cmb_dienst.setMinimumWidth(80)
        zeiten_layout.addWidget(self.cmb_dienst)

        zeiten_layout.addWidget(QLabel("Von:"))
        self.cmb_von = QComboBox()
        self.cmb_von.setEditable(True)
        self.cmb_von.addItems(_ALLE_ZEITEN)
        self.cmb_von.setCurrentText("07:00")
        self.cmb_von.setMinimumWidth(80)
        zeiten_layout.addWidget(self.cmb_von)

        zeiten_layout.addWidget(QLabel("Bis:"))
        self.cmb_bis = QComboBox()
        self.cmb_bis.setEditable(True)
        self.cmb_bis.addItems(_ALLE_ZEITEN)
        self.cmb_bis.setCurrentText("19:30")
        self.cmb_bis.setMinimumWidth(80)
        zeiten_layout.addWidget(self.cmb_bis)
        zeiten_layout.addStretch()
        layout.addWidget(zeiten_frame)

        # Buttons
        btn_box = QHBoxLayout()
        btn_box.addStretch()
        self.lbl_ausgewaehlt = QLabel("Kein Mitarbeiter ausgewählt")
        self.lbl_ausgewaehlt.setStyleSheet(f"color: {CD.HELL_TEXT_MUTED};")
        btn_box.addWidget(self.lbl_ausgewaehlt)
        btn_box.addSpacing(12)
        btn_abbrechen = QPushButton("Abbrechen")
        btn_abbrechen.setProperty("secondary", "true")
        btn_abbrechen.clicked.connect(self.reject)
        self.btn_ok = QPushButton("Hinzufügen")
        self.btn_ok.setEnabled(False)
        self.btn_ok.clicked.connect(self._speichern)
        btn_box.addWidget(btn_abbrechen)
        btn_box.addWidget(self.btn_ok)
        layout.addLayout(btn_box)

    def _lade_mitarbeiter(self):
        """Lädt MA ohne Eintrag für das Datum in die Tabelle."""
        try:
            self._alle_ma = list(db.get_mitarbeiter_ohne_tag_eintrag(self._datum))
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", f"Fehler beim Laden:\n{exc}")
            return
        self._befuelle_ma_tabelle(self._alle_ma)

    def _befuelle_ma_tabelle(self, ma_liste: list):
        self.ma_tabelle.setRowCount(len(ma_liste))
        for zeile, ma in enumerate(ma_liste):
            ma = dict(ma)
            name = f"{ma.get('nachname', '')} {ma.get('vorname', '')}"
            self.ma_tabelle.setItem(zeile, 0, QTableWidgetItem(name))
            self.ma_tabelle.setItem(zeile, 1, QTableWidgetItem(ma.get("gruppe", "") or ""))
            self.ma_tabelle.setItem(zeile, 2, QTableWidgetItem(ma.get("beschaeftigung", "") or ""))
            # MA-ID in erster Zelle als UserRole speichern
            self.ma_tabelle.item(zeile, 0).setData(Qt.UserRole, ma["id"])

    def _filter_ma(self, text: str):
        suche = text.strip().lower()
        gefiltert = [
            ma for ma in self._alle_ma
            if suche in f"{ma['nachname']} {ma['vorname']}".lower()
        ] if suche else self._alle_ma
        self._befuelle_ma_tabelle(gefiltert)

    def _auswahl_geaendert(self):
        selected = self.ma_tabelle.selectedItems()
        if selected:
            zeile = self.ma_tabelle.row(selected[0])
            item  = self.ma_tabelle.item(zeile, 0)
            if item:
                name = item.text()
                self.lbl_ausgewaehlt.setText(f"Ausgewählt: {name}")
                self.btn_ok.setEnabled(True)
                return
        self.lbl_ausgewaehlt.setText("Kein Mitarbeiter ausgewählt")
        self.btn_ok.setEnabled(False)

    def _get_selected_ma_id(self) -> int | None:
        selected = self.ma_tabelle.selectedItems()
        if not selected:
            return None
        zeile = self.ma_tabelle.row(selected[0])
        item  = self.ma_tabelle.item(zeile, 0)
        return item.data(Qt.UserRole) if item else None

    def _speichern(self, *_):
        ma_id = self._get_selected_ma_id()
        if not ma_id:
            QMessageBox.warning(self, "Kein Mitarbeiter", "Bitte wählen Sie einen Mitarbeiter aus.")
            return
        self.result_data = {
            "mitarbeiter_id": ma_id,
            "dienst":         self.cmb_dienst.currentText().strip().upper(),
            "von":            self.cmb_von.currentText().strip(),
            "bis":            self.cmb_bis.currentText().strip(),
        }
        self.accept()


# ── Zeitraum-Suche-Dialog ─────────────────────────────────────────────────────

class ZeitraumSucheDialog(QDialog):
    """Sucht alle Dienste eines Mitarbeiters in einem frei definierbaren Zeitraum."""

    def __init__(self, name_filter: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Zeitraum-Suche")
        self.setMinimumWidth(780)
        self.setMinimumHeight(520)
        self.setModal(True)
        self._build_ui(name_filter)

    def _build_ui(self, name_filter: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        # ── Filterzeile ──────────────────────────────────────────────────────
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Name:"))
        self.edt_name = QLineEdit(name_filter)
        self.edt_name.setPlaceholderText("Name eingeben …")
        self.edt_name.setMinimumWidth(150)
        self.edt_name.returnPressed.connect(self._suchen)
        filter_layout.addWidget(self.edt_name)

        filter_layout.addSpacing(12)
        filter_layout.addWidget(QLabel("Von:"))
        self.datum_von = QDateEdit()
        self.datum_von.setCalendarPopup(True)
        self.datum_von.setDisplayFormat("dd.MM.yyyy")
        self.datum_von.setDate(QDate.currentDate().addDays(-14))
        filter_layout.addWidget(self.datum_von)

        filter_layout.addWidget(QLabel("Bis:"))
        self.datum_bis = QDateEdit()
        self.datum_bis.setCalendarPopup(True)
        self.datum_bis.setDisplayFormat("dd.MM.yyyy")
        self.datum_bis.setDate(QDate.currentDate().addDays(14))
        filter_layout.addWidget(self.datum_bis)

        filter_layout.addSpacing(8)
        self.btn_suchen = QPushButton("Suchen")
        self.btn_suchen.clicked.connect(self._suchen)
        filter_layout.addWidget(self.btn_suchen)
        filter_layout.addStretch()
        layout.addLayout(filter_layout)

        # ── Ergebnis-Tabelle ─────────────────────────────────────────────────
        self.tabelle = QTableWidget()
        self.tabelle.setColumnCount(7)
        self.tabelle.setHorizontalHeaderLabels(
            ["Name", "Datum", "Dienst", "Von", "Bis", "Geändert", "Entfernt"]
        )
        hdr = self.tabelle.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.Fixed); hdr.resizeSection(2, 65)
        hdr.setSectionResizeMode(3, QHeaderView.Fixed); hdr.resizeSection(3, 65)
        hdr.setSectionResizeMode(4, QHeaderView.Fixed); hdr.resizeSection(4, 65)
        hdr.setSectionResizeMode(5, QHeaderView.Fixed); hdr.resizeSection(5, 72)
        hdr.setSectionResizeMode(6, QHeaderView.Fixed); hdr.resizeSection(6, 72)
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabelle.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabelle.setAlternatingRowColors(False)
        self.tabelle.setStyleSheet("""
            QTableWidget { font-size: 12px; gridline-color: #e8ecf0; }
            QHeaderView::section {
                background-color: #f0f4f8;
                color: #1a2b3c;
                border-bottom: 1px solid #c8d4e0;
                padding: 3px 6px;
                font-weight: bold;
            }
        """)
        layout.addWidget(self.tabelle)

        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet(
            f"color: {CD.HELL_TEXT_MUTED}; font-size: 10pt; padding: 2px 0;"
        )
        layout.addWidget(self.lbl_status)

        btn_box = QHBoxLayout()
        btn_box.addStretch()
        btn_schliessen = QPushButton("Schließen")
        btn_schliessen.setProperty("secondary", "true")
        btn_schliessen.clicked.connect(self.reject)
        btn_box.addWidget(btn_schliessen)
        layout.addLayout(btn_box)

        if name_filter.strip():
            self._suchen()

    def _suchen(self):
        name = self.edt_name.text().strip()
        von  = self.datum_von.date().toString("yyyy-MM-dd")
        bis  = self.datum_bis.date().toString("yyyy-MM-dd")
        try:
            eintraege = db.get_eintraege_zeitraum(von, bis, name)
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", f"Suche fehlgeschlagen:\n{exc}")
            return

        self.tabelle.setRowCount(len(eintraege))
        for zeile, row in enumerate(eintraege):
            e = dict(row)
            name_text = f"{e.get('nachname', '')} {e.get('vorname', '')}".strip()
            vals = [
                name_text,
                _format_datum(e.get("datum", "")),
                e.get("schicht_code", "") or "",
                e.get("beginn_zeit", "") or "",
                e.get("ende_zeit", "") or "",
                "✓" if e.get("ist_geaendert") else "",
                "✕" if e.get("ist_entfernt") else "",
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if col >= 2:
                    item.setTextAlignment(Qt.AlignCenter)
                if e.get("ist_entfernt"):
                    item.setBackground(QColor("#E0E0E0"))
                    item.setForeground(QColor("#888888"))
                elif e.get("ist_geaendert"):
                    item.setBackground(QColor("#FFF3CD"))
                    item.setForeground(QColor("#5c4200"))
                self.tabelle.setItem(zeile, col, item)

        self.lbl_status.setText(
            f"{len(eintraege)} Einträge  ·  "
            f"{_format_datum(von)} – {_format_datum(bis)}"
            + (f"  ·  Name: \"{name}\"" if name else "")
        )


# ── Tagesplan-Widget (Nesk3-Stil) ────────────────────────────────────────────

class TagesplanWidget(QWidget):
    """
    Zeigt einen Tagesplan als strukturierte Tabelle im Nesk3-Stil:
      Spalten: Kategorie | Name | Dienst | Von | Bis
      Abschnitte: Tagdienst / Nachtdienst / Sonstige / Krank-Tag / Krank-Nacht
    Aktionen: Hinzufügen / Entfernen / Krank melden / Rückgängig
    """

    undo_stack_changed = Signal()
    auswahl_changed    = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._zeile_zu_eintrag: list[dict | None] = []
        self._undo_stack: list[dict] = []
        self._aktuelles_datum: str = ""
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # ── Aktions-Toolbar ───────────────────────────────────────────────────
        aktions_layout = QHBoxLayout()
        aktions_layout.setSpacing(6)

        self.btn_hinzufuegen = QPushButton("+ Hinzufügen")
        self.btn_hinzufuegen.setToolTip("Mitarbeiter zu diesem Tagesplan hinzufügen")
        self.btn_hinzufuegen.clicked.connect(self.hinzufuegen)
        aktions_layout.addWidget(self.btn_hinzufuegen)

        self.btn_entfernen = QPushButton("✕ Entfernen")
        self.btn_entfernen.setProperty("secondary", "true")
        self.btn_entfernen.setToolTip("Ausgewählten Eintrag entfernen")
        self.btn_entfernen.setEnabled(False)
        self.btn_entfernen.clicked.connect(self.entfernen)
        aktions_layout.addWidget(self.btn_entfernen)

        self.btn_krank = QPushButton("Krank melden")
        self.btn_krank.setProperty("secondary", "true")
        self.btn_krank.setToolTip("Ausgewählten Mitarbeiter als krank markieren")
        self.btn_krank.setEnabled(False)
        self.btn_krank.clicked.connect(self.krank_melden)
        aktions_layout.addWidget(self.btn_krank)

        aktions_layout.addSpacing(12)

        self.btn_undo = QPushButton("⟲ Rückgängig")
        self.btn_undo.setProperty("secondary", "true")
        self.btn_undo.setToolTip("Letzte Änderung rückgängig machen")
        self.btn_undo.setEnabled(False)
        self.btn_undo.clicked.connect(self.undo)
        aktions_layout.addWidget(self.btn_undo)

        aktions_layout.addStretch()
        layout.addLayout(aktions_layout)

        # ── Tabelle ───────────────────────────────────────────────────────────
        self.tabelle = QTableWidget()
        self.tabelle.setColumnCount(5)
        self.tabelle.setHorizontalHeaderLabels(
            ["Kategorie", "Name", "Dienst", "Von", "Bis"]
        )
        hdr = self.tabelle.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.Fixed)
        hdr.resizeSection(0, 75)
        hdr.setSectionResizeMode(1, QHeaderView.Interactive)
        hdr.resizeSection(1, 155)
        hdr.setSectionResizeMode(2, QHeaderView.Fixed)
        hdr.resizeSection(2, 65)
        hdr.setSectionResizeMode(3, QHeaderView.Fixed)
        hdr.resizeSection(3, 70)
        hdr.setSectionResizeMode(4, QHeaderView.Fixed)
        hdr.resizeSection(4, 70)
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.verticalHeader().setDefaultSectionSize(20)
        self.tabelle.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabelle.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabelle.setAlternatingRowColors(False)
        self.tabelle.setStyleSheet("""
            QTableWidget {
                background-color: white;
                font-size: 13px;
                font-weight: bold;
                gridline-color: #e8ecf0;
            }
            QTableWidget::item { padding: 1px 6px; }
            QHeaderView::section {
                background-color: #f0f4f8;
                color: #1a2b3c;
                border: none;
                border-bottom: 1px solid #c8d4e0;
                padding: 3px 6px;
                font-size: 12px;
                font-weight: bold;
            }
        """)
        self.tabelle.itemDoubleClicked.connect(self._doppelklick)
        self.tabelle.itemSelectionChanged.connect(self._auswahl_aktualisieren)
        self.tabelle.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tabelle.customContextMenuRequested.connect(self._kontext_menu)
        layout.addWidget(self.tabelle)

        self.lbl_status = QLabel("Keine Daten.")
        self.lbl_status.setStyleSheet(
            f"color: {CD.HELL_TEXT_MUTED}; font-size: 10pt; padding: 2px 0;"
        )
        layout.addWidget(self.lbl_status)

    def lade_datum(self, datum: str):
        """Lädt alle Einträge für ein bestimmtes Datum (YYYY-MM-DD) und rendert die Tabelle."""
        self._aktuelles_datum = datum
        try:
            eintraege = db.get_dienstplan_tag(datum)
        except Exception as exc:
            QMessageBox.critical(
                self, "Fehler", f"Daten konnten nicht geladen werden:\n{exc}"
            )
            return
        self._render(eintraege, datum)

    def _render(self, eintraege: list, datum: str):
        """Baut die Tabelle mit Abschnitts-Headern auf."""
        tag_betr:    list[dict] = []
        tag_dispo:   list[dict] = []
        nacht_betr:  list[dict] = []
        nacht_dispo: list[dict] = []
        sonst:       list[dict] = []
        krank_tag:   list[dict] = []
        krank_nacht: list[dict] = []
        entfernt:    list[dict] = []

        for row in eintraege:
            e = dict(row)
            e["datum"] = datum
            code = (e.get("schicht_code") or "").strip().upper()
            kat  = _kategorie(code)

            # Entfernte Einträge kommen in eigene Sektion, nicht in normale Kategorien
            if e.get("ist_entfernt"):
                entfernt.append(e)
                continue

            if kat == "krank":
                beginn = e.get("beginn_zeit") or ""
                try:
                    stunde = int(beginn.split(":")[0]) if ":" in beginn else -1
                except Exception:
                    stunde = -1
                if 5 <= stunde < 15:
                    krank_tag.append(e)
                elif stunde >= 0:
                    krank_nacht.append(e)
                else:
                    krank_tag.append(e)
            elif kat == "tag_betr":
                tag_betr.append(e)
            elif kat == "tag_dispo":
                tag_dispo.append(e)
            elif kat == "nacht_betr":
                nacht_betr.append(e)
            elif kat == "nacht_dispo":
                nacht_dispo.append(e)
            else:
                sonst.append(e)

        # Abschnitte: (Titel, Header-BG, Header-FG, [(kat_label, eintrag)])
        abschnitte: list[tuple[str, str, str, list]] = []

        tag_alle = (
            [("Dispo",    e) for e in tag_dispo] +
            [("Betreuer", e) for e in tag_betr]
        )
        nacht_alle = (
            [("Dispo",    e) for e in nacht_dispo] +
            [("Betreuer", e) for e in nacht_betr]
        )
        krank_tag_alle   = [("Krank", e) for e in krank_tag]
        krank_nacht_alle = [("Krank", e) for e in krank_nacht]
        sonst_alle       = [("Sonstige", e) for e in sonst]

        entfernt_alle    = [("Entfernt",  e) for e in entfernt]

        if tag_alle:
            abschnitte.append(("Tagdienst",          "#1565a8", "#ffffff", tag_alle))
        if nacht_alle:
            abschnitte.append(("Nachtdienst",         "#0d2b4a", "#e8eeff", nacht_alle))
        if sonst_alle:
            abschnitte.append(("Sonstige Dienste",    "#555555", "#ffffff", sonst_alle))
        if krank_tag_alle:
            abschnitte.append(("Krank – Tagdienst",   "#8b0000", "#ffe8e8", krank_tag_alle))
        if krank_nacht_alle:
            abschnitte.append(("Krank – Nachtdienst", "#5a0000", "#f5d0d0", krank_nacht_alle))
        if entfernt_alle:
            abschnitte.append(("Entfernt",             "#777777", "#ffffff", entfernt_alle))

        gesamt_zeilen = sum(1 + len(pers) for _, _, _, pers in abschnitte)
        self.tabelle.clearSpans()
        self.tabelle.setRowCount(gesamt_zeilen)
        self._zeile_zu_eintrag = []

        row_idx  = 0
        sep_font = QFont(CD.FONT_FAMILY, CD.FONT_SIZE_MD, QFont.Weight.Bold)

        farben_bg = {
            "Dispo":    "#dce8f5",
            "Betreuer": "#ffffff",
            "Krank":    "#fce8e8",
            "Sonstige": "#f9f9f9",
            "Entfernt": "#CCCCCC",
        }
        farben_fg = {
            "Dispo":    "#0a5ba4",
            "Betreuer": "#1a1a1a",
            "Krank":    "#bb0000",
            "Sonstige": "#555555",
            "Entfernt": "#666666",
        }

        for label_text, hdr_bg, hdr_fg, personen in abschnitte:
            # Abschnitts-Header (volle Breite)
            self._zeile_zu_eintrag.append(None)
            self.tabelle.setSpan(row_idx, 0, 1, 5)
            sep_item = QTableWidgetItem(f"  {label_text}  ({len(personen)})")
            sep_item.setBackground(QColor(hdr_bg))
            sep_item.setForeground(QColor(hdr_fg))
            sep_item.setFont(sep_font)
            sep_item.setFlags(Qt.ItemIsEnabled)
            self.tabelle.setItem(row_idx, 0, sep_item)
            self.tabelle.verticalHeader().resizeSection(row_idx, 26)
            row_idx += 1

            for kat_label, eintrag in personen:
                self._zeile_zu_eintrag.append(eintrag)
                bg = QColor(farben_bg.get(kat_label, "#ffffff"))
                fg = QColor(farben_fg.get(kat_label, "#1a1a1a"))

                code     = eintrag.get("schicht_code") or ""
                nachname = eintrag.get("nachname") or ""
                vorname  = eintrag.get("vorname") or ""
                beginn   = eintrag.get("beginn_zeit") or ""
                ende     = eintrag.get("ende_zeit") or ""

                vals = [kat_label, f"{nachname} {vorname}".strip(), code, beginn, ende]
                for col, val in enumerate(vals):
                    item = QTableWidgetItem(val)
                    item.setBackground(bg)
                    item.setForeground(fg)
                    if col >= 2:
                        item.setTextAlignment(Qt.AlignCenter)
                    self.tabelle.setItem(row_idx, col, item)

                # Hubwagenfahrer: alle Spalten gelb hinterlegen
                if eintrag.get("ist_hubwagenfahrer"):
                    hwf_bg = QColor("#ffff99")
                    hwf_fg = QColor("#5c5c00")
                    for col in range(5):
                        it = self.tabelle.item(row_idx, col)
                        if it:
                            it.setBackground(hwf_bg)
                            it.setForeground(hwf_fg)

                # Inaktiver Mitarbeiter: ausgegraut
                if not eintrag.get("aktiv", 1):
                    inaktiv_bg = QColor("#E0E0E0")
                    inaktiv_fg = QColor("#888888")
                    for col in range(5):
                        it = self.tabelle.item(row_idx, col)
                        if it:
                            it.setBackground(inaktiv_bg)
                            it.setForeground(inaktiv_fg)

                # Geändert-Markierung (orange) überschreibt alle anderen Farben
                if eintrag.get("ist_geaendert"):
                    geaendert_bg = QColor("#FF8C00")
                    geaendert_fg = QColor("#ffffff")
                    for col in range(1, 5):
                        it = self.tabelle.item(row_idx, col)
                        if it:
                            it.setBackground(geaendert_bg)
                            it.setForeground(geaendert_fg)

                # Entfernt: ausgegraut (überschreibt alles)
                if eintrag.get("ist_entfernt"):
                    entfernt_bg = QColor("#BBBBBB")
                    entfernt_fg = QColor("#555555")
                    for col in range(5):
                        it = self.tabelle.item(row_idx, col)
                        if it:
                            it.setBackground(entfernt_bg)
                            it.setForeground(entfernt_fg)

                row_idx += 1

        # Statuszeile – inaktive und entfernte Mitarbeiter nicht mitzählen
        def _aktiv(eintraege_liste):
            return sum(1 for _, e in eintraege_liste
                       if e.get("aktiv", 1) and not e.get("ist_entfernt"))

        n_tag   = _aktiv(tag_alle)
        n_nacht = _aktiv(nacht_alle)
        n_krank = _aktiv(krank_tag_alle) + _aktiv(krank_nacht_alle)
        n_sonst = _aktiv(sonst_alle)
        n_tag_dispo  = sum(1 for e in tag_dispo  if e.get("aktiv", 1) and not e.get("ist_entfernt"))
        n_tag_betr   = sum(1 for e in tag_betr   if e.get("aktiv", 1) and not e.get("ist_entfernt"))
        n_nacht_dispo = sum(1 for e in nacht_dispo if e.get("aktiv", 1) and not e.get("ist_entfernt"))
        n_nacht_betr  = sum(1 for e in nacht_betr  if e.get("aktiv", 1) and not e.get("ist_entfernt"))
        parts   = []
        if n_tag:
            parts.append(f"Tag: {n_tag_dispo} Dispo / {n_tag_betr} Betreuer")
        if n_nacht:
            parts.append(f"Nacht: {n_nacht_dispo} Dispo / {n_nacht_betr} Betreuer")
        if n_krank:
            parts.append(f"Krank: {n_krank}")
        if n_sonst:
            parts.append(f"Sonstige: {n_sonst}")
        total = n_tag + n_nacht + n_krank + n_sonst
        if total == 0:
            self.lbl_status.setText(
                f"Keine Einträge für {_format_datum(datum)}.  "
                "Bitte zuerst einen Dienstplan importieren."
            )
        else:
            self.lbl_status.setText(
                f"{_format_datum(datum)}  ·  {total} Einträge  ·  "
                + "  |  ".join(parts)
            )

    def _doppelklick(self, item: QTableWidgetItem):
        zeile = self.tabelle.row(item)
        if zeile < 0 or zeile >= len(self._zeile_zu_eintrag):
            return
        eintrag = self._zeile_zu_eintrag[zeile]
        if eintrag is None:
            return  # Abschnitts-Header

        # Undo-Eintrag vorbereiten (vor der Änderung)
        alter_dienst = eintrag.get("schicht_code") or ""
        alte_beginn  = eintrag.get("beginn_zeit") or ""
        alte_ende    = eintrag.get("ende_zeit") or ""
        name = f"{eintrag.get('nachname', '')} {eintrag.get('vorname', '')}".strip()

        dlg = EditDienstDialog(eintrag=eintrag, parent=self)
        if dlg.exec() != QDialog.Accepted or dlg.result_data is None:
            return
        d = dlg.result_data
        try:
            db.update_tagesplan_eintrag(
                eintrag["id"], d["dienst"], d["von"], d["bis"],
                geaendert_von=d.get("geaendert_von", ""),
                grund=d.get("grund", ""),
            )
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", f"Speichern fehlgeschlagen:\n{exc}")
            return

        # Undo-Stack pushen
        self._push_undo({
            "typ":         "edit",
            "beschreibung": f"{name}: {alter_dienst} → {d['dienst']}",
            "eintrag_id":  eintrag["id"],
            "alter_dienst": alter_dienst,
            "alte_beginn":  alte_beginn,
            "alte_ende":    alte_ende,
        })

        # Ansicht neu laden – Mitarbeiter rutscht sofort in die richtige Sektion
        self.lade_datum(self._aktuelles_datum)

        mw = self.window()
        if mw and hasattr(mw, "set_status"):
            mw.set_status(
                f"Gespeichert: {name}  {eintrag.get('datum', '')}  "
                f"{d['dienst']} {d['von']}–{d['bis']}",
                4000,
            )

    # ── Kontextmenü ───────────────────────────────────────────────────────────

    def _kontext_menu(self, pos):
        """Zeigt ein Kontextmenü für geänderte oder entfernte Einträge."""
        zeile = self.tabelle.rowAt(pos.y())
        if zeile < 0 or zeile >= len(self._zeile_zu_eintrag):
            return
        eintrag = self._zeile_zu_eintrag[zeile]
        if eintrag is None:
            return

        name = f"{eintrag.get('nachname', '')} {eintrag.get('vorname', '')}".strip()
        menu = QMenu(self)

        if eintrag.get("ist_entfernt"):
            act_restore = menu.addAction(f"↩ Wiederherstellen – {name}")
            act_verlauf = None
            act_revert  = None
        elif eintrag.get("ist_geaendert"):
            act_verlauf = menu.addAction(f"📋 Verlauf anzeigen – {name}")
            menu.addSeparator()
            act_revert  = menu.addAction(f"↩ Änderung rückgängig machen – {name}")
            act_restore = None
        else:
            return

        chosen = menu.exec(self.tabelle.viewport().mapToGlobal(pos))
        if chosen is None:
            return
        if act_restore and chosen == act_restore:
            self._wiederherstellen_eintrag(eintrag)
        elif act_verlauf and chosen == act_verlauf:
            dlg = HistorieDialog(eintrag=eintrag, parent=self)
            dlg.exec()
        elif act_revert and chosen == act_revert:
            self._revert_eintrag_direkt(eintrag)

    def _wiederherstellen_eintrag(self, eintrag: dict):
        """Stellt einen als entfernt markierten Eintrag wieder her."""
        name = f"{eintrag.get('nachname', '')} {eintrag.get('vorname', '')}".strip()
        antwort = QMessageBox.question(
            self,
            "Eintrag wiederherstellen",
            f"{name} für {_format_datum(eintrag.get('datum', ''))} wiederherstellen?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if antwort != QMessageBox.Yes:
            return
        try:
            db.wiederherstellen_tagesplan_eintrag(eintrag["id"])
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", f"Wiederherstellen fehlgeschlagen:\n{exc}")
            return
        self.lade_datum(self._aktuelles_datum)
        mw = self.window()
        if mw and hasattr(mw, "set_status"):
            mw.set_status(f"Wiederhergestellt: {name}  {eintrag.get('datum', '')}", 4000)

    def _revert_eintrag_direkt(self, eintrag: dict):
        """Macht die Änderung eines einzelnen Eintrags direkt rückgängig (per Rechtsklick)."""
        name = f"{eintrag.get('nachname', '')} {eintrag.get('vorname', '')}".strip()
        original = db.get_original_fuer_eintrag(eintrag["id"])

        if not original:
            antwort = QMessageBox.question(
                self,
                "Originalzustand unbekannt",
                f"Für {name} ist kein Originalzustand gespeichert "
                f"(Änderung aus älterer Version).\n\n"
                f"Soll der Eintrag trotzdem als ‚unverändert' markiert werden?\n"
                f"Die aktuellen Werte ({eintrag.get('schicht_code', '')} "
                f"{eintrag.get('beginn_zeit', '')}–{eintrag.get('ende_zeit', '')}) "
                f"bleiben erhalten.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if antwort != QMessageBox.Yes:
                return
            # Aktuelle Werte behalten, aber ist_geaendert=0 setzen
            original = {
                "dienst": eintrag.get("schicht_code", ""),
                "beginn": eintrag.get("beginn_zeit", ""),
                "ende":   eintrag.get("ende_zeit", ""),
            }

        antwort = QMessageBox.question(
            self,
            "Änderung rückgängig machen",
            f"Eintrag für {name} am {_format_datum(eintrag.get('datum', ''))} zurücksetzen?\n\n"
            f"Aktuell:  {eintrag.get('schicht_code', '')}  "
            f"{eintrag.get('beginn_zeit', '')}–{eintrag.get('ende_zeit', '')}\n"
            f"Original: {original['dienst']}  {original['beginn']}–{original['ende']}",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if antwort != QMessageBox.Yes:
            return

        try:
            db.revert_tagesplan_eintrag(
                eintrag["id"], original["dienst"], original["beginn"], original["ende"]
            )
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", f"Rückgängig fehlgeschlagen:\n{exc}")
            return

        self.lade_datum(self._aktuelles_datum)
        mw = self.window()
        if mw and hasattr(mw, "set_status"):
            mw.set_status(f"Rückgängig: {name}  {eintrag.get('datum', '')}", 4000)

    # ── Auswahl-Handling ──────────────────────────────────────────────────────

    def _auswahl_aktualisieren(self):
        """Aktiviert/deaktiviert Aktions-Buttons je nach Auswahl."""
        eintrag = self._get_selected_eintrag()
        hat_eintrag = eintrag is not None
        self.btn_entfernen.setEnabled(hat_eintrag)
        self.btn_krank.setEnabled(hat_eintrag)
        self.auswahl_changed.emit(hat_eintrag)

    def _get_selected_eintrag(self) -> dict | None:
        """Gibt den Eintrag der ausgewählten Zeile zurück, oder None."""
        selected = self.tabelle.selectedItems()
        if not selected:
            return None
        zeile = self.tabelle.row(selected[0])
        if zeile < 0 or zeile >= len(self._zeile_zu_eintrag):
            return None
        return self._zeile_zu_eintrag[zeile]  # None = Abschnitts-Header

    # ── Undo-Stack ────────────────────────────────────────────────────────────

    def _push_undo(self, eintrag: dict):
        """Fügt eine Undo-Operation zum Stack hinzu (max. 30 Einträge)."""
        self._undo_stack.append(eintrag)
        if len(self._undo_stack) > 30:
            self._undo_stack.pop(0)
        self._aktualisiere_undo_btn()

    def _aktualisiere_undo_btn(self):
        if self._undo_stack:
            letzte = self._undo_stack[-1]
            self.btn_undo.setEnabled(True)
            self.btn_undo.setToolTip(f"Rückgängig: {letzte.get('beschreibung', '')}")
            self.btn_undo.setText(f"⟲ Rückgängig: {letzte.get('beschreibung', '')[:40]}")
        else:
            self.btn_undo.setEnabled(False)
            self.btn_undo.setToolTip("Keine Änderung zum Rückgängigmachen")
            self.btn_undo.setText("⟲ Rückgängig")
        self.undo_stack_changed.emit()

    # ── Aktionen ──────────────────────────────────────────────────────────────

    def hinzufuegen(self):
        """Öffnet Dialog zum Hinzufügen eines Mitarbeiters."""
        if not self._aktuelles_datum:
            QMessageBox.information(self, "Kein Datum", "Bitte zuerst ein Datum auswählen.")
            return
        dlg = MitarbeiterHinzufuegenDialog(datum=self._aktuelles_datum, parent=self)
        if dlg.exec() != QDialog.Accepted or dlg.result_data is None:
            return
        d = dlg.result_data
        try:
            neuer_id = db.erstelle_tagesplan_eintrag(
                d["mitarbeiter_id"],
                self._aktuelles_datum,
                d["dienst"],
                d["von"],
                d["bis"],
            )
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", f"Hinzufügen fehlgeschlagen:\n{exc}")
            return

        # MA-Name für Undo-Text ermitteln
        try:
            ma = db.get_mitarbeiter_by_id(d["mitarbeiter_id"])
            ma_name = f"{ma['nachname']} {ma['vorname']}" if ma else "Unbekannt"
        except Exception:
            ma_name = "Mitarbeiter"

        self._push_undo({
            "typ":          "add",
            "beschreibung": f"{ma_name} hinzugefügt ({d['dienst']})",
            "eintrag_id":   neuer_id,
        })

        # Tabelle neu laden
        self.lade_datum(self._aktuelles_datum)

        mw = self.window()
        if mw and hasattr(mw, "set_status"):
            mw.set_status(f"Hinzugefügt: {ma_name}  {self._aktuelles_datum}  {d['dienst']}", 4000)

    def entfernen(self):
        """Entfernt den ausgewählten Eintrag – Pflichtfelder: Wer + Grund."""
        eintrag = self._get_selected_eintrag()
        if not eintrag:
            return
        name = f"{eintrag.get('nachname', '')} {eintrag.get('vorname', '')}".strip()
        code = eintrag.get("schicht_code") or ""

        dlg = EntfernenDialog(eintrag=eintrag, parent=self)
        if dlg.exec() != QDialog.Accepted or dlg.result_data is None:
            return
        d = dlg.result_data

        try:
            alte_daten = db.loesche_tagesplan_eintrag(
                eintrag["id"],
                entfernt_von=d["entfernt_von"],
                grund=d["grund"],
            )
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", f"Entfernen fehlgeschlagen:\n{exc}")
            return

        if alte_daten:
            self._push_undo({
                "typ":          "delete",
                "beschreibung": f"{name} entfernt ({code})",
                "eintrag_id":   eintrag["id"],
            })

        self.lade_datum(self._aktuelles_datum)

        mw = self.window()
        if mw and hasattr(mw, "set_status"):
            mw.set_status(f"Entfernt: {name}  {self._aktuelles_datum}  {code}", 4000)

    def krank_melden(self):
        """Ändert den Dienst-Code des ausgewählten Eintrags auf 'K'."""
        eintrag = self._get_selected_eintrag()
        if not eintrag:
            return
        name        = f"{eintrag.get('nachname', '')} {eintrag.get('vorname', '')}".strip()
        alter_dienst = eintrag.get("schicht_code") or ""
        alte_beginn  = eintrag.get("beginn_zeit") or ""
        alte_ende    = eintrag.get("ende_zeit") or ""

        if alter_dienst.upper() in ("K", "KRANK"):
            QMessageBox.information(
                self, "Bereits krank", f"{name} ist für diesen Tag bereits als krank markiert."
            )
            return

        antwort = QMessageBox.question(
            self,
            "Krank melden",
            f"{name} für {_format_datum(self._aktuelles_datum)} als krank melden?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if antwort != QMessageBox.Yes:
            return

        try:
            db.update_tagesplan_eintrag(eintrag["id"], "K", alte_beginn, alte_ende)
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", f"Krank melden fehlgeschlagen:\n{exc}")
            return

        self._push_undo({
            "typ":          "krank",
            "beschreibung": f"{name} krank gemeldet (war {alter_dienst})",
            "eintrag_id":   eintrag["id"],
            "alter_dienst": alter_dienst,
            "alte_beginn":  alte_beginn,
            "alte_ende":    alte_ende,
        })

        self.lade_datum(self._aktuelles_datum)

        mw = self.window()
        if mw and hasattr(mw, "set_status"):
            mw.set_status(f"Krank gemeldet: {name}  {self._aktuelles_datum}", 4000)

    def undo(self):
        """Macht die letzte Aktion rückgängig."""
        if not self._undo_stack:
            return
        op = self._undo_stack.pop()
        self._aktualisiere_undo_btn()

        try:
            if op["typ"] in ("edit", "krank"):
                # Alten Zustand wiederherstellen – ist_geaendert zurücksetzen
                db.revert_tagesplan_eintrag(
                    op["eintrag_id"],
                    op["alter_dienst"],
                    op["alte_beginn"],
                    op["alte_ende"],
                )
            elif op["typ"] == "add":
                # Hinzugefügten Eintrag wieder löschen
                db.loesche_tagesplan_eintrag(op["eintrag_id"])
            elif op["typ"] == "delete":
                # Entfernten Eintrag wiederherstellen (Soft-Delete rückgängig)
                db.wiederherstellen_tagesplan_eintrag(op["eintrag_id"])
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", f"Rückgängig fehlgeschlagen:\n{exc}")
            return

        self.lade_datum(self._aktuelles_datum)

        mw = self.window()
        if mw and hasattr(mw, "set_status"):
            mw.set_status(f"Rückgängig: {op.get('beschreibung', '')}", 4000)

def _kurz_zeit(z: str) -> str:
    """Wandelt 'HH:MM' in Kurzform um: '07:00' → '7', '07:30' → '7:30'.
    Passt in schmale (54px) Monatsrasterspalten."""
    if not z:
        return ""
    h, _, m = z.partition(":")
    try:
        h_int = int(h)
        return str(h_int) if m == "00" else f"{h_int}:{m}"
    except ValueError:
        return z


class MonatsplanWidget(QWidget):
    """Kalender-Raster-Ansicht: Name | Gr. | Tag 1 … Tag 31."""

    NAME_COL   = 0
    GRUPPE_COL = 1
    TAG_START  = 2

    def __init__(self, parent=None):
        super().__init__(parent)
        self._schicht_codes: dict = {}
        self._eintrag_id_map: dict = {}
        self._ma_id_map: dict = {}
        self._aenderungszeilen: set = set()
        self._aktuelles_jahr  = 0
        self._aktueller_monat = 0
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.tabelle = QTableWidget()
        self.tabelle.setAlternatingRowColors(True)
        self.tabelle.setSelectionBehavior(QTableWidget.SelectItems)
        self.tabelle.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabelle.horizontalHeader().setDefaultSectionSize(54)
        self.tabelle.verticalHeader().setDefaultSectionSize(40)
        self.tabelle.horizontalHeader().setStretchLastSection(False)
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.setShowGrid(True)
        self.tabelle.setWordWrap(True)
        self.tabelle.itemDoubleClicked.connect(self._doppelklick)
        layout.addWidget(self.tabelle)

        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet(f"color: {CD.HELL_TEXT_MUTED}; font-size: 10pt;")
        layout.addWidget(self.lbl_status)

    def lade_monat(self, jahr: int, monat: int, schicht_codes: dict):
        """Lädt den Monat aus der DB und befüllt das Raster."""
        self._schicht_codes   = schicht_codes
        self._aktuelles_jahr  = jahr
        self._aktueller_monat = monat
        try:
            eintraege = db.get_dienstplan_monat(jahr, monat)
        except Exception as exc:
            QMessageBox.critical(
                self, "Fehler", f"Monat konnte nicht geladen werden:\n{exc}"
            )
            return
        self._render(eintraege, jahr, monat)

    def _render(self, eintraege: list, jahr: int, monat: int):
        tage       = calendar.monthrange(jahr, monat)[1]
        wochentage = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]

        # MA-Daten aufbauen
        ma_dict: dict[int, dict] = {}
        for e in eintraege:
            mid = e["mitarbeiter_id"]
            if mid not in ma_dict:
                e_keys = e.keys()
                ma_dict[mid] = {
                    "nachname":       e["nachname"],
                    "vorname":        e["vorname"],
                    "gruppe":         e["gruppe"] if "gruppe" in e_keys else "",
                    "beschaeftigung": e["beschaeftigung"] if "beschaeftigung" in e_keys else "",
                    "eintraege":      {},
                }
            ma_dict[mid]["eintraege"][e["datum"]] = dict(e)

        # Originalzustände geänderter Einträge laden
        try:
            originale = db.get_originale_aenderungen_monat(jahr, monat)
        except Exception:
            originale = {}

        # Prüfen welche MAs geänderte Einträge haben (für extra Zeile)
        def _hat_aenderungen(ma_info: dict) -> bool:
            return any(
                ma_info["eintraege"].get(
                    f"{jahr:04d}-{monat:02d}-{t:02d}", {}
                ).get("ist_geaendert")
                for t in range(1, tage + 1)
            )

        ma_liste = list(ma_dict.items())
        zeilen_gesamt = sum(2 if _hat_aenderungen(info) else 1 for _, info in ma_liste)

        self.tabelle.setColumnCount(2 + tage)
        self.tabelle.setRowCount(zeilen_gesamt)

        header = ["Mitarbeiter", "Gr."]
        for tag in range(1, tage + 1):
            wt = calendar.weekday(jahr, monat, tag)
            header.append(f"{tag}\n{wochentage[wt]}")
        self.tabelle.setHorizontalHeaderLabels(header)
        self.tabelle.setColumnWidth(self.NAME_COL, 180)
        self.tabelle.setColumnWidth(self.GRUPPE_COL, 50)

        self._eintrag_id_map  = {}
        self._ma_id_map       = {}
        self._aenderungszeilen = set()

        orig_font = QFont()
        orig_font.setItalic(True)
        orig_font.setPointSize(8)

        tabellen_zeile = 0
        for mid, ma_info in ma_liste:
            self._ma_id_map[tabellen_zeile] = mid

            name_item = QTableWidgetItem(
                f"{ma_info['nachname']} {ma_info['vorname']}"
            )
            name_item.setData(Qt.UserRole, mid)
            self.tabelle.setItem(tabellen_zeile, self.NAME_COL, name_item)

            gruppe_item = QTableWidgetItem(ma_info.get("gruppe", ""))
            gruppe_item.setTextAlignment(Qt.AlignCenter)
            self.tabelle.setItem(tabellen_zeile, self.GRUPPE_COL, gruppe_item)

            for tag in range(1, tage + 1):
                datum_str  = f"{jahr:04d}-{monat:02d}-{tag:02d}"
                eintrag    = ma_info["eintraege"].get(datum_str, {})
                code       = eintrag.get("schicht_code", "") or ""
                beginn     = eintrag.get("beginn_zeit", "") or ""
                ende       = eintrag.get("ende_zeit", "") or ""
                geaendert  = eintrag.get("ist_geaendert", 0)
                kommentar  = eintrag.get("kommentar", "") or ""
                eintrag_id = eintrag.get("id")

                # Zelltext: Code + Uhrzeiten (zweizeilig, gekürzt für schmale Spalten)
                if code and beginn:
                    z_von = _kurz_zeit(beginn)
                    z_bis = _kurz_zeit(ende) if ende else ""
                    zeiten = f"{z_von}–{z_bis}" if z_bis else z_von
                    cell_text = f"{code}\n{zeiten}"
                else:
                    cell_text = code

                item = QTableWidgetItem(cell_text)
                item.setTextAlignment(Qt.AlignCenter)
                item.setData(Qt.UserRole,     eintrag_id)
                item.setData(Qt.UserRole + 1, datum_str)
                item.setData(Qt.UserRole + 2, mid)
                if kommentar:
                    item.setToolTip(kommentar)

                if geaendert:
                    item.setBackground(QColor("#FFD700"))
                    item.setForeground(QColor("#333333"))
                else:
                    sc = self._schicht_codes.get(code)
                    if sc:
                        item.setBackground(QColor(sc["farbe_bg"]))
                        item.setForeground(QColor(sc["farbe_fg"]))

                wt = calendar.weekday(jahr, monat, tag)
                if wt >= 5 and not code:
                    item.setBackground(QColor("#F0E8E8"))

                self.tabelle.setItem(tabellen_zeile, self.TAG_START + tag - 1, item)
                if eintrag_id:
                    self._eintrag_id_map[(tabellen_zeile, tag)] = eintrag_id

            tabellen_zeile += 1

            # Änderungszeile: Originalzustände der geänderten Tage anzeigen
            if _hat_aenderungen(ma_info):
                self._aenderungszeilen.add(tabellen_zeile)
                self.tabelle.verticalHeader().resizeSection(tabellen_zeile, 24)

                orig_label = QTableWidgetItem("  ↕ Original")
                orig_label.setForeground(QColor("#888888"))
                orig_label.setFont(orig_font)
                orig_label.setFlags(Qt.ItemIsEnabled)
                self.tabelle.setItem(tabellen_zeile, self.NAME_COL, orig_label)

                gr_platz = QTableWidgetItem("")
                gr_platz.setFlags(Qt.ItemIsEnabled)
                self.tabelle.setItem(tabellen_zeile, self.GRUPPE_COL, gr_platz)

                for tag in range(1, tage + 1):
                    datum_str  = f"{jahr:04d}-{monat:02d}-{tag:02d}"
                    eintrag    = ma_info["eintraege"].get(datum_str, {})
                    eintrag_id = eintrag.get("id")
                    if eintrag_id and eintrag.get("ist_geaendert") and eintrag_id in originale:
                        orig       = originale[eintrag_id]
                        orig_code  = orig.get("alter_dienst", "")
                        orig_beg   = orig.get("alte_beginn", "")
                        orig_end   = orig.get("alte_ende", "")
                        if orig_code and orig_beg:
                            z = f"{_kurz_zeit(orig_beg)}–{_kurz_zeit(orig_end)}" if orig_end else _kurz_zeit(orig_beg)
                            orig_text = f"{orig_code}\n{z}"
                        else:
                            orig_text = orig_code
                        it = QTableWidgetItem(orig_text)
                        it.setTextAlignment(Qt.AlignCenter)
                        it.setBackground(QColor("#FFF3CD"))
                        it.setForeground(QColor("#856404"))
                        it.setFont(orig_font)
                        it.setFlags(Qt.ItemIsEnabled)
                        self.tabelle.setItem(
                            tabellen_zeile, self.TAG_START + tag - 1, it
                        )

                tabellen_zeile += 1

        # Zeilenhöhen anpassen: normale Zeilen nach Inhalt, Änderungszeilen fix
        for z in range(self.tabelle.rowCount()):
            if z not in self._aenderungszeilen:
                self.tabelle.resizeRowToContents(z)

        monate = [
            "Januar", "Februar", "März", "April", "Mai", "Juni",
            "Juli", "August", "September", "Oktober", "November", "Dezember",
        ]
        self.lbl_status.setText(
            f"{len(ma_dict)} Mitarbeiter  ·  {monate[monat-1]} {jahr}  ·  "
            f"{sum(len(ma['eintraege']) for ma in ma_dict.values())} Einträge"
        )

    def _doppelklick(self, item: QTableWidgetItem):
        zeile  = self.tabelle.row(item)
        spalte = self.tabelle.column(item)
        if spalte < self.TAG_START:
            return
        # Änderungszeilen (Originalzeile) sind nicht bearbeitbar
        if zeile in self._aenderungszeilen:
            return

        eintrag_id = item.data(Qt.UserRole)
        datum_str  = item.data(Qt.UserRole + 1) or ""
        if not eintrag_id:
            QMessageBox.information(
                self, "Kein Eintrag",
                "Für diesen Tag existiert noch kein Eintrag.\n"
                "Bitte importieren Sie zuerst einen Dienstplan.",
            )
            return

        name_item = self.tabelle.item(zeile, self.NAME_COL)
        ma_name   = name_item.text() if name_item else ""
        teile     = ma_name.split(" ", 1)
        eintrag_daten = {
            "id":           eintrag_id,
            "nachname":     teile[0] if teile else "",
            "vorname":      teile[1] if len(teile) > 1 else "",
            "datum":        datum_str,
            "schicht_code": item.text().split("\n")[0],
            "beginn_zeit":  "",
            "ende_zeit":    "",
        }

        dlg = EditDienstDialog(eintrag=eintrag_daten, parent=self)
        if dlg.exec() != QDialog.Accepted or dlg.result_data is None:
            return
        d = dlg.result_data
        try:
            db.update_tagesplan_eintrag(eintrag_id, d["dienst"], d["von"], d["bis"])
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", f"Speichern fehlgeschlagen:\n{exc}")
            return

        # Nach Änderung kompletten Monat neu laden (Änderungszeile aktualisieren)
        self.lade_monat(self._aktuelles_jahr, self._aktueller_monat, self._schicht_codes)

        mw = self.window()
        if mw and hasattr(mw, "set_status"):
            mw.set_status(
                f"Gespeichert: {ma_name}  {datum_str}  {d['dienst']}", 4000
            )



# ── Zeitraum-Suche-Widget (Inline-Ansicht) ───────────────────────────────────

class ZeitraumSucheWidget(QWidget):
    """Inline-Ansicht der Zeitraum-Suche – direkt im Haupt-StackedWidget."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(8)

        # ── Filterzeile ──────────────────────────────────────────────────────
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Name:"))
        self.edt_name = QLineEdit()
        self.edt_name.setPlaceholderText("Name eingeben …")
        self.edt_name.setMinimumWidth(150)
        self.edt_name.returnPressed.connect(self._suchen)
        filter_layout.addWidget(self.edt_name)

        filter_layout.addSpacing(12)
        filter_layout.addWidget(QLabel("Von:"))
        self.datum_von = QDateEdit()
        self.datum_von.setCalendarPopup(True)
        self.datum_von.setDisplayFormat("dd.MM.yyyy")
        self.datum_von.setDate(QDate.currentDate().addDays(-14))
        filter_layout.addWidget(self.datum_von)

        filter_layout.addWidget(QLabel("Bis:"))
        self.datum_bis = QDateEdit()
        self.datum_bis.setCalendarPopup(True)
        self.datum_bis.setDisplayFormat("dd.MM.yyyy")
        self.datum_bis.setDate(QDate.currentDate().addDays(14))
        filter_layout.addWidget(self.datum_bis)

        filter_layout.addSpacing(8)
        self.btn_suchen = QPushButton("Suchen")
        self.btn_suchen.clicked.connect(self._suchen)
        filter_layout.addWidget(self.btn_suchen)
        filter_layout.addStretch()
        layout.addLayout(filter_layout)

        # ── Ergebnis-Tabelle ─────────────────────────────────────────────────
        self.tabelle = QTableWidget()
        self.tabelle.setColumnCount(7)
        self.tabelle.setHorizontalHeaderLabels(
            ["Name", "Datum", "Dienst", "Von", "Bis", "Geändert", "Entfernt"]
        )
        hdr = self.tabelle.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.Fixed)
        hdr.resizeSection(2, 65)
        hdr.setSectionResizeMode(3, QHeaderView.Fixed)
        hdr.resizeSection(3, 65)
        hdr.setSectionResizeMode(4, QHeaderView.Fixed)
        hdr.resizeSection(4, 65)
        hdr.setSectionResizeMode(5, QHeaderView.Fixed)
        hdr.resizeSection(5, 72)
        hdr.setSectionResizeMode(6, QHeaderView.Fixed)
        hdr.resizeSection(6, 72)
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabelle.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabelle.setAlternatingRowColors(False)
        self.tabelle.setStyleSheet("""
            QTableWidget { font-size: 12px; gridline-color: #e8ecf0; }
            QHeaderView::section {
                background-color: #f0f4f8;
                color: #1a2b3c;
                border-bottom: 1px solid #c8d4e0;
                padding: 3px 6px;
                font-weight: bold;
            }
        """)
        layout.addWidget(self.tabelle)

        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet(
            f"color: {CD.HELL_TEXT_MUTED}; font-size: 10pt; padding: 2px 0;"
        )
        layout.addWidget(self.lbl_status)

    def lade(self, name_filter: str = ""):
        """Setzt den Namen-Filter und sucht automatisch wenn Name vorhanden."""
        self.edt_name.setText(name_filter)
        if name_filter.strip():
            self._suchen()
        else:
            self.lbl_status.setText("Namen eingeben und auf Suchen klicken.")

    def _suchen(self):
        name = self.edt_name.text().strip()
        von  = self.datum_von.date().toString("yyyy-MM-dd")
        bis  = self.datum_bis.date().toString("yyyy-MM-dd")
        try:
            eintraege = db.get_eintraege_zeitraum(von, bis, name)
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", f"Suche fehlgeschlagen:\n{exc}")
            return

        self.tabelle.setRowCount(len(eintraege))
        for zeile, row in enumerate(eintraege):
            e = dict(row)
            name_text = f"{e.get('nachname', '')} {e.get('vorname', '')}".strip()
            vals = [
                name_text,
                _format_datum(e.get("datum", "")),
                e.get("schicht_code", "") or "",
                e.get("beginn_zeit", "") or "",
                e.get("ende_zeit", "") or "",
                "✓" if e.get("ist_geaendert") else "",
                "✕" if e.get("ist_entfernt") else "",
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if col >= 2:
                    item.setTextAlignment(Qt.AlignCenter)
                if e.get("ist_entfernt"):
                    item.setBackground(QColor("#E0E0E0"))
                    item.setForeground(QColor("#888888"))
                elif e.get("ist_geaendert"):
                    item.setBackground(QColor("#FFF3CD"))
                    item.setForeground(QColor("#5c4200"))
                self.tabelle.setItem(zeile, col, item)

        self.lbl_status.setText(
            f"{len(eintraege)} Einträge  ·  "
            f"{_format_datum(von)} – {_format_datum(bis)}"
            + (f"  ·  Name: \"{name}\"" if name else "")
        )


# ── Mitarbeiter-Kalender-Widget ───────────────────────────────────────────────

class MitarbeiterKalenderWidget(QWidget):
    """Übersichtlicher Monatskalender für einen einzelnen Mitarbeiter.
    Zeigt alle Dienste eines Monats im klassischen Kalender-Raster (Mo–So)."""

    _MONATE = [
        "Januar", "Februar", "März", "April", "Mai", "Juni",
        "Juli", "August", "September", "Oktober", "November", "Dezember",
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mitarbeiter_id: int | None = None
        self._mitarbeiter_name: str = ""
        self._schicht_codes: dict = {}
        self._aktueller_monat = QDate.currentDate()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(6)

        # ── Header: Name + Monats-Navigation ────────────────────────────────
        header = QHBoxLayout()

        self.lbl_name = QLabel("")
        self.lbl_name.setStyleSheet(
            "font-size: 15pt; font-weight: bold; color: #1a2b3c; padding: 0 4px;"
        )
        header.addWidget(self.lbl_name)
        header.addStretch()

        self.btn_prev = QPushButton("◀")
        self.btn_prev.setProperty("flat", "true")
        self.btn_prev.setFixedWidth(34)
        self.btn_prev.setToolTip("Vorheriger Monat")
        self.btn_prev.clicked.connect(self._monat_zurueck)
        header.addWidget(self.btn_prev)

        self.lbl_monat = QLabel("")
        self.lbl_monat.setStyleSheet(
            "font-size: 13pt; font-weight: bold; color: #1a2b3c; padding: 0 14px;"
        )
        self.lbl_monat.setMinimumWidth(190)
        self.lbl_monat.setAlignment(Qt.AlignCenter)
        header.addWidget(self.lbl_monat)

        self.btn_next = QPushButton("▶")
        self.btn_next.setProperty("flat", "true")
        self.btn_next.setFixedWidth(34)
        self.btn_next.setToolTip("Nächster Monat")
        self.btn_next.clicked.connect(self._monat_vor)
        header.addWidget(self.btn_next)

        layout.addLayout(header)

        # ── Kalender-Raster ──────────────────────────────────────────────────
        self.tabelle = QTableWidget()
        self.tabelle.setColumnCount(7)
        self.tabelle.setHorizontalHeaderLabels(
            ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
        )
        hdr = self.tabelle.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.Stretch)
        hdr.setDefaultAlignment(Qt.AlignCenter)
        vhdr = self.tabelle.verticalHeader()
        vhdr.setDefaultSectionSize(96)
        vhdr.setSectionResizeMode(QHeaderView.Fixed)
        vhdr.setVisible(False)
        self.tabelle.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabelle.setSelectionMode(QTableWidget.NoSelection)
        self.tabelle.setShowGrid(True)
        self.tabelle.setStyleSheet("""
            QTableWidget {
                background-color: #ffffff;
                gridline-color: #d0d8e4;
            }
            QHeaderView::section {
                background-color: #1565a8;
                color: #ffffff;
                border: none;
                border-right: 1px solid #0d4a8a;
                padding: 5px 4px;
                font-size: 11px;
                font-weight: bold;
            }
        """)
        layout.addWidget(self.tabelle, stretch=1)

        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet(
            f"color: {CD.HELL_TEXT_MUTED}; font-size: 10pt; padding: 2px 0;"
        )
        layout.addWidget(self.lbl_status)

    # ── Öffentliche Schnittstelle ────────────────────────────────────────────

    def lade(self, mitarbeiter_id: int, name: str, schicht_codes: dict):
        """Lädt den Kalender für den angegebenen Mitarbeiter."""
        self._mitarbeiter_id = mitarbeiter_id
        self._mitarbeiter_name = name
        self._schicht_codes = schicht_codes
        self.lbl_name.setText(name)
        self._lade_monat()

    # ── Navigation ───────────────────────────────────────────────────────────

    def _monat_zurueck(self):
        self._aktueller_monat = self._aktueller_monat.addMonths(-1)
        self._lade_monat()

    def _monat_vor(self):
        self._aktueller_monat = self._aktueller_monat.addMonths(1)
        self._lade_monat()

    # ── Daten laden ──────────────────────────────────────────────────────────

    def _lade_monat(self):
        if self._mitarbeiter_id is None:
            return
        j = self._aktueller_monat.year()
        m = self._aktueller_monat.month()
        self.lbl_monat.setText(f"{self._MONATE[m - 1]} {j}")
        try:
            eintraege   = db.get_eintraege_mitarbeiter_monat(self._mitarbeiter_id, j, m)
            changes_map = db.get_changes_fuer_mitarbeiter_monat(self._mitarbeiter_id, j, m)
        except Exception as exc:
            QMessageBox.critical(
                self, "Fehler", f"Kalender konnte nicht geladen werden:\n{exc}"
            )
            return
        self._render(eintraege, j, m, changes_map)

    # ── Kalender aufbauen ────────────────────────────────────────────────────

    def _render(self, eintraege: list, jahr: int, monat: int,
                changes_map: dict | None = None):
        # Dienst-Lookup per Datum (entfernte Einträge überspringen)
        dienst_map: dict[str, dict] = {}
        for row in eintraege:
            e = dict(row)
            if not e.get("ist_entfernt"):
                dienst_map[e["datum"]] = e

        tage      = calendar.monthrange(jahr, monat)[1]
        erster_wt = calendar.weekday(jahr, monat, 1)   # 0=Mo … 6=So
        zeilen    = (tage + erster_wt + 6) // 7

        # Tabelle vollständig leeren und mit korrekter Zeilenanzahl neu aufbauen
        self.tabelle.setRowCount(0)
        self.tabelle.setRowCount(zeilen)

        heute_str = QDate.currentDate().toString("yyyy-MM-dd")
        n_dienste = 0

        for tag in range(1, tage + 1):
            datum_str = f"{jahr:04d}-{monat:02d}-{tag:02d}"
            slot   = erster_wt + tag - 1
            zeile  = slot // 7
            spalte = slot % 7

            e         = dienst_map.get(datum_str, {})
            code      = (e.get("schicht_code") or "").strip()
            beginn    = e.get("beginn_zeit") or ""
            ende      = e.get("ende_zeit") or ""
            geaendert = bool(e.get("ist_geaendert"))
            ist_heute = (datum_str == heute_str)

            # Farben bestimmen
            if geaendert and code:
                bg, fg = "#FFD700", "#333333"
            elif code:
                sc = self._schicht_codes.get(code)
                bg = sc["farbe_bg"] if sc else "#e8f0fe"
                fg = sc["farbe_fg"] if sc else "#1a2b3c"
            else:
                bg = "#f5ecec" if spalte >= 5 else "#ffffff"
                fg = "#999999"

            # Zeittext kürzen
            if beginn:
                z_von = _kurz_zeit(beginn)
                z_bis = _kurz_zeit(ende) if ende else ""
                zeiten_text = f"{z_von}–{z_bis}" if z_bis else z_von
            else:
                zeiten_text = ""

            # Änderungstext aus changes_map extrahieren
            aenderung_html = ""
            tooltip_text   = ""
            if geaendert and changes_map:
                bschr = changes_map.get(datum_str, "")
                if bschr:
                    tooltip_text = bschr
                    # Kompaktdarstellung: "Name am D: ALT → NEU" → "ALT → NEU"
                    if ": " in bschr:
                        kurzinfo = bschr.split(": ", 1)[-1]
                    else:
                        kurzinfo = bschr
                    # Schichtcodes extrahieren: "F 07:00–15:00 → S 13:00" → "F → S"
                    teile = kurzinfo.split(" → ")
                    if len(teile) == 2:
                        alt_k = teile[0].split()[0] if teile[0].split() else teile[0]
                        neu_k = teile[1].split()[0] if teile[1].split() else teile[1]
                        kurzinfo = f"{alt_k} → {neu_k}"
                    if len(kurzinfo) > 20:
                        kurzinfo = kurzinfo[:19] + "\u2026"
                    aenderung_html = (
                        f'<div style="font-size:8pt;color:#555555;'
                        f'text-align:center;line-height:1.2;">'
                        f'\u270e {kurzinfo}</div>'
                    )
                else:
                    aenderung_html = (
                        '<div style="font-size:8pt;color:#555555;'
                        'text-align:center;line-height:1.2;">\u270e ge\u00e4ndert</div>'
                    )

            # Heute-Rahmen
            rahmen_css = "border: 2px solid #e2001a;" if ist_heute else ""
            tag_farbe  = "#e2001a" if ist_heute else "#888888"

            # HTML-Inhalt der Zelle
            code_html  = (
                f'<div style="font-size:17pt;font-weight:bold;color:{fg};'
                f'text-align:center;line-height:1.15;margin-top:2px;">{code}</div>'
                if code else ""
            )
            zeiten_html = (
                f'<div style="font-size:9pt;color:{fg};text-align:center;">'
                f'{zeiten_text}</div>'
                if zeiten_text else ""
            )
            html = (
                f'<div style="padding:2px 4px;">'
                f'<div style="font-size:9pt;font-weight:bold;color:{tag_farbe};'
                f'text-align:right;line-height:1.2;">{tag}</div>'
                f'{code_html}{zeiten_html}{aenderung_html}'
                f'</div>'
            )

            lbl = QLabel(html)
            lbl.setAlignment(Qt.AlignTop)
            lbl.setStyleSheet(f"background:{bg}; {rahmen_css}")
            if tooltip_text:
                lbl.setToolTip(tooltip_text)
            self.tabelle.setCellWidget(zeile, spalte, lbl)

            if code:
                n_dienste += 1

        # Leere Zellen vor dem 1.
        for slot in range(erster_wt):
            lbl = QLabel()
            lbl.setStyleSheet("background:#f0f0f0;")
            self.tabelle.setCellWidget(slot // 7, slot % 7, lbl)

        # Leere Zellen nach dem letzten Tag
        for slot in range(erster_wt + tage, zeilen * 7):
            lbl = QLabel()
            lbl.setStyleSheet("background:#f0f0f0;")
            self.tabelle.setCellWidget(slot // 7, slot % 7, lbl)

        self.lbl_status.setText(
            f"{self._mitarbeiter_name}  ·  {self._MONATE[monat - 1]} {jahr}  ·  "
            f"{n_dienste} Dienst{'e' if n_dienste != 1 else ''}  ·  "
            f"Heute: {QDate.currentDate().toString('dd.MM.yyyy')}"
        )


# ── Hilfsfunktion ─────────────────────────────────────────────────────────────

def _format_datum(datum: str) -> str:
    """'2026-03-03' → '03.03.2026'"""
    try:
        t = datum.split("-")
        return f"{t[2]}.{t[1]}.{t[0]}"
    except Exception:
        return datum


# ── Haupt-Dienstplanansicht ───────────────────────────────────────────────────

class DienstplanView(QWidget):
    """
    Hauptansicht mit:
    - Toolbar: Datumspicker, ◀/▶-Navigation, Ansicht-Toggle, Import/Export
    - Tagesplan (Standard): Nesk3-Stil-Tabelle mit Abschnittstrennern
    - Monatsplan (umschaltbar): Kalender-Raster
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._schicht_codes: dict = {}
        self._schicht_codes_liste: list = []
        self._aktuelles_datum = QDate.currentDate()
        self._ansicht = "tagesplan"
        self._ansicht_vor_zeitraum = "tagesplan"
        self._ansicht_vor_ma_kalender = "tagesplan"
        self._build_ui()
        self._lade_schicht_codes()
        self._lade_daten()

    # ── UI-Aufbau ────────────────────────────────────────────────────────────

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)

        # ── Toolbar ──────────────────────────────────────────────────────────
        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)

        # Tages-Navigation
        self.btn_prev = QPushButton("◀")
        self.btn_prev.setProperty("flat", "true")
        self.btn_prev.setFixedWidth(34)
        self.btn_prev.setToolTip("Vorheriger Tag")
        self.btn_prev.clicked.connect(self._tag_zurueck)
        toolbar.addWidget(self.btn_prev)

        self.datum_edit = QDateEdit()
        self.datum_edit.setCalendarPopup(True)
        self.datum_edit.setDisplayFormat("dd.MM.yyyy")
        self.datum_edit.setDate(self._aktuelles_datum)
        self.datum_edit.setMinimumWidth(120)
        self.datum_edit.dateChanged.connect(self._datum_geaendert)
        toolbar.addWidget(self.datum_edit)

        self.btn_next = QPushButton("▶")
        self.btn_next.setProperty("flat", "true")
        self.btn_next.setFixedWidth(34)
        self.btn_next.setToolTip("Nächster Tag")
        self.btn_next.clicked.connect(self._tag_vor)
        toolbar.addWidget(self.btn_next)

        toolbar.addSpacing(12)

        # Monats-Navigation (nur im Monatsplan-Modus sichtbar)
        self.btn_monat_prev = QPushButton("◀ Monat")
        self.btn_monat_prev.setProperty("flat", "true")
        self.btn_monat_prev.setFixedWidth(80)
        self.btn_monat_prev.clicked.connect(self._monat_zurueck)
        self.btn_monat_prev.setVisible(False)
        toolbar.addWidget(self.btn_monat_prev)

        self.btn_monat_next = QPushButton("Monat ▶")
        self.btn_monat_next.setProperty("flat", "true")
        self.btn_monat_next.setFixedWidth(80)
        self.btn_monat_next.clicked.connect(self._monat_vor)
        self.btn_monat_next.setVisible(False)
        toolbar.addWidget(self.btn_monat_next)

        # Monatsname-Label + Direkt-Auswahl (nur Monatsplan sichtbar)
        self.lbl_monat_name = QLabel("")
        self.lbl_monat_name.setStyleSheet(
            "font-weight: bold; font-size: 13pt; color: #1a2b3c; padding: 0 8px;"
        )
        self.lbl_monat_name.setVisible(False)
        toolbar.addWidget(self.lbl_monat_name)

        self.cmb_monat = QComboBox()
        self.cmb_monat.addItems([
            "Januar", "Februar", "März", "April", "Mai", "Juni",
            "Juli", "August", "September", "Oktober", "November", "Dezember",
        ])
        self.cmb_monat.setMinimumWidth(105)
        self.cmb_monat.setVisible(False)
        self.cmb_monat.currentIndexChanged.connect(self._monat_auswaehlen)
        toolbar.addWidget(self.cmb_monat)

        self.spin_jahr = QSpinBox()
        self.spin_jahr.setRange(2020, 2040)
        self.spin_jahr.setValue(QDate.currentDate().year())
        self.spin_jahr.setFixedWidth(70)
        self.spin_jahr.setVisible(False)
        self.spin_jahr.valueChanged.connect(self._monat_auswaehlen)
        toolbar.addWidget(self.spin_jahr)

        toolbar.addStretch()

        # Zurück-Button (nur Zeitraum-Suche sichtbar)
        self.btn_zeitraum_zurueck = QPushButton("← Tagesansicht")
        self.btn_zeitraum_zurueck.setProperty("secondary", "true")
        self.btn_zeitraum_zurueck.setToolTip("Zurück zur Tagesplan-Ansicht")
        self.btn_zeitraum_zurueck.setVisible(False)
        self.btn_zeitraum_zurueck.clicked.connect(self._zeitraum_schliessen)
        toolbar.addWidget(self.btn_zeitraum_zurueck)

        # Name-Suche (nur Tagesplan sinnvoll)
        self.edt_suche = QLineEdit()
        self.edt_suche.setPlaceholderText("Name suchen …")
        self.edt_suche.setMinimumWidth(140)
        self.edt_suche.textChanged.connect(self._filter_tagesplan)
        toolbar.addWidget(self.edt_suche)

        self.btn_zeitraum_suche = QPushButton("🔍 Zeitraum")
        self.btn_zeitraum_suche.setProperty("secondary", "true")
        self.btn_zeitraum_suche.setToolTip("Dienste eines Mitarbeiters im Zeitraum anzeigen")
        self.btn_zeitraum_suche.clicked.connect(self._oeffne_zeitraum_suche)
        toolbar.addWidget(self.btn_zeitraum_suche)

        self.btn_ma_kalender = QPushButton("📅 MA-Kalender")
        self.btn_ma_kalender.setProperty("secondary", "true")
        self.btn_ma_kalender.setToolTip("Kalenderansicht für den gesuchten Mitarbeiter anzeigen")
        self.btn_ma_kalender.clicked.connect(self._oeffne_ma_kalender)
        toolbar.addWidget(self.btn_ma_kalender)

        self.btn_ma_kalender_zurueck = QPushButton("← Tagesansicht")
        self.btn_ma_kalender_zurueck.setProperty("secondary", "true")
        self.btn_ma_kalender_zurueck.setToolTip("Zurück zur vorherigen Ansicht")
        self.btn_ma_kalender_zurueck.setVisible(False)
        self.btn_ma_kalender_zurueck.clicked.connect(self._ma_kalender_schliessen)
        toolbar.addWidget(self.btn_ma_kalender_zurueck)

        toolbar.addSpacing(8)

        # Ansicht-Toggle
        self.btn_toggle = QPushButton("Monatsansicht")
        self.btn_toggle.setProperty("secondary", "true")
        self.btn_toggle.setToolTip("Zwischen Tages- und Monatsansicht wechseln")
        self.btn_toggle.clicked.connect(self._toggle_ansicht)
        toolbar.addWidget(self.btn_toggle)

        # Import / Sync / Export
        self.btn_import = QPushButton("Importieren")
        self.btn_import.clicked.connect(self._oeffne_import)
        toolbar.addWidget(self.btn_import)

        self.btn_sync = QPushButton("🔄 Excel synchronisieren")
        self.btn_sync.setProperty("secondary", "true")
        self.btn_sync.setToolTip(
            "Excel-Datei einlesen und Abweichungen zum DB-Stand anzeigen"
        )
        self.btn_sync.clicked.connect(self._oeffne_sync)
        toolbar.addWidget(self.btn_sync)

        self.btn_export = QPushButton("Exportieren")
        self.btn_export.setProperty("secondary", "true")
        self.btn_export.clicked.connect(self._oeffne_export)
        toolbar.addWidget(self.btn_export)

        layout.addLayout(toolbar)

        # ── Stacked-Bereich: Tagesplan / Monatsplan ───────────────────────────
        self.stacked = QStackedWidget()
        self.tagesplan_widget  = TagesplanWidget()
        self.monatsplan_widget = MonatsplanWidget()
        self.stacked.addWidget(self.tagesplan_widget)    # Index 0
        self.stacked.addWidget(self.monatsplan_widget)   # Index 1
        self.zeitraum_widget = ZeitraumSucheWidget()
        self.stacked.addWidget(self.zeitraum_widget)     # Index 2
        self.ma_kalender_widget = MitarbeiterKalenderWidget()
        self.stacked.addWidget(self.ma_kalender_widget)  # Index 3
        layout.addWidget(self.stacked, stretch=1)

    # ── Daten laden ──────────────────────────────────────────────────────────

    def _lade_schicht_codes(self):
        try:
            self._schicht_codes       = db.get_schicht_codes_dict()
            self._schicht_codes_liste = list(db.get_schicht_codes())
        except Exception as exc:
            QMessageBox.critical(
                self, "Fehler", f"Schichtcodes konnten nicht geladen werden:\n{exc}"
            )

    def _lade_daten(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            if self._ansicht == "tagesplan":
                datum_str = self._aktuelles_datum.toString("yyyy-MM-dd")
                self.tagesplan_widget.lade_datum(datum_str)
            elif self._ansicht == "monatsplan":
                j = self._aktuelles_datum.year()
                m = self._aktuelles_datum.month()
                self._aktualisiere_monat_label()
                self.monatsplan_widget.lade_monat(j, m, self._schicht_codes)
        finally:
            QApplication.restoreOverrideCursor()

    # ── Navigation ───────────────────────────────────────────────────────────

    def _tag_zurueck(self):
        self.datum_edit.setDate(self._aktuelles_datum.addDays(-1))

    def _tag_vor(self):
        self.datum_edit.setDate(self._aktuelles_datum.addDays(1))

    def _monat_zurueck(self):
        self.datum_edit.setDate(self._aktuelles_datum.addMonths(-1))

    def _monat_vor(self):
        self.datum_edit.setDate(self._aktuelles_datum.addMonths(1))

    def _datum_geaendert(self, datum: QDate):
        self._aktuelles_datum = datum
        self._lade_daten()

    # ── Ansicht-Toggle ───────────────────────────────────────────────────────

    def _toggle_ansicht(self):
        if self._ansicht == "tagesplan":
            self._ansicht = "monatsplan"
            self.stacked.setCurrentIndex(1)
            self.btn_toggle.setText("Tagesansicht")
            self.btn_prev.setVisible(False)
            self.btn_next.setVisible(False)
            self.datum_edit.setVisible(False)
            self.edt_suche.setVisible(False)
            self.btn_zeitraum_suche.setVisible(False)
            self.btn_ma_kalender.setVisible(False)
            self.btn_zeitraum_zurueck.setVisible(False)
            self.btn_ma_kalender_zurueck.setVisible(False)
            self.btn_monat_prev.setVisible(True)
            self.btn_monat_next.setVisible(True)
            self.lbl_monat_name.setVisible(True)
            self.cmb_monat.setVisible(True)
            self.spin_jahr.setVisible(True)
        else:
            self._ansicht = "tagesplan"
            self.stacked.setCurrentIndex(0)
            self.btn_toggle.setText("Monatsansicht")
            self.btn_prev.setVisible(True)
            self.btn_next.setVisible(True)
            self.datum_edit.setVisible(True)
            self.edt_suche.setVisible(True)
            self.btn_zeitraum_suche.setVisible(True)
            self.btn_ma_kalender.setVisible(True)
            self.btn_zeitraum_zurueck.setVisible(False)
            self.btn_ma_kalender_zurueck.setVisible(False)
            self.btn_monat_prev.setVisible(False)
            self.btn_monat_next.setVisible(False)
            self.lbl_monat_name.setVisible(False)
            self.cmb_monat.setVisible(False)
            self.spin_jahr.setVisible(False)
        self._lade_daten()

    # ── Filter (nur Tagesplan) ───────────────────────────────────────────────

    def _filter_tagesplan(self, suchtext: str):
        """Blendet Zeilen im Tagesplan aus, die den Namen nicht enthalten."""
        tabelle = self.tagesplan_widget.tabelle
        suche   = suchtext.strip().lower()
        zmi     = self.tagesplan_widget._zeile_zu_eintrag
        for zeile in range(tabelle.rowCount()):
            eintrag = zmi[zeile] if zeile < len(zmi) else None
            if eintrag is None:
                tabelle.setRowHidden(zeile, False)
                continue
            name_item = tabelle.item(zeile, 1)
            name = name_item.text().lower() if name_item else ""
            tabelle.setRowHidden(zeile, bool(suche and suche not in name))

    # ── Zeitraum-Suche ───────────────────────────────────────────────────────

    def _oeffne_zeitraum_suche(self):
        """Zeitraum-Suche inline anzeigen, Name-Filter vorbelegen."""
        name = self.edt_suche.text().strip()
        self._ansicht_vor_zeitraum = self._ansicht
        self._ansicht = "zeitraum"
        self.stacked.setCurrentIndex(2)
        self.zeitraum_widget.lade(name)
        self.btn_prev.setVisible(False)
        self.btn_next.setVisible(False)
        self.datum_edit.setVisible(False)
        self.edt_suche.setVisible(False)
        self.btn_zeitraum_suche.setVisible(False)
        self.btn_ma_kalender.setVisible(False)
        self.btn_zeitraum_zurueck.setVisible(True)
        self.btn_ma_kalender_zurueck.setVisible(False)
        self.btn_toggle.setVisible(False)
        self.btn_monat_prev.setVisible(False)
        self.btn_monat_next.setVisible(False)
        self.lbl_monat_name.setVisible(False)
        self.cmb_monat.setVisible(False)
        self.spin_jahr.setVisible(False)

    # ── Import / Export ──────────────────────────────────────────────────────

    def _oeffne_import(self):
        from import_dialog import ImportDialog
        dialog = ImportDialog(parent=self)
        if dialog.exec() == QDialog.Accepted:
            self._lade_schicht_codes()
            self._lade_daten()

    def _oeffne_sync(self):
        from excel_sync_dialog import ExcelSyncDialog
        dialog = ExcelSyncDialog(parent=self)
        if dialog.exec() == QDialog.Accepted:
            self._lade_schicht_codes()
            self._lade_daten()

    def _oeffne_export(self):
        from export_dialog import ExportDialog
        dialog = ExportDialog(
            parent=self,
            vorwahl_jahr=self._aktuelles_datum.year(),
            vorwahl_monat=self._aktuelles_datum.month(),
        )
        dialog.exec()

    # ── Öffentliche Schnittstelle ─────────────────────────────────────────────

    def _aktualisiere_monat_label(self):
        """Aktualisiert Monatsname-Label und Monat/Jahr-Widgets."""
        _monate = [
            "Januar", "Februar", "März", "April", "Mai", "Juni",
            "Juli", "August", "September", "Oktober", "November", "Dezember",
        ]
        j = self._aktuelles_datum.year()
        m = self._aktuelles_datum.month()
        self.lbl_monat_name.setText(f"{_monate[m - 1]} {j}")
        self.cmb_monat.blockSignals(True)
        self.spin_jahr.blockSignals(True)
        self.cmb_monat.setCurrentIndex(m - 1)
        self.spin_jahr.setValue(j)
        self.cmb_monat.blockSignals(False)
        self.spin_jahr.blockSignals(False)

    def _monat_auswaehlen(self):
        """Springt direkt zum gewählten Monat/Jahr (Monatsplan-Direkt-Navigation)."""
        m = self.cmb_monat.currentIndex() + 1
        j = self.spin_jahr.value()
        tage = calendar.monthrange(j, m)[1]
        tag = min(self._aktuelles_datum.day(), tage)
        neue_datum = QDate(j, m, tag)
        self._aktuelles_datum = neue_datum
        # datum_edit synchronisieren ohne Signal-Loop
        self.datum_edit.blockSignals(True)
        self.datum_edit.setDate(neue_datum)
        self.datum_edit.blockSignals(False)
        self._lade_daten()

    def _zeitraum_schliessen(self):
        """Kehrt von der Zeitraum-Suche zur vorherigen Ansicht zurück."""
        vorher = getattr(self, "_ansicht_vor_zeitraum", "tagesplan")
        self.btn_zeitraum_zurueck.setVisible(False)
        self.btn_toggle.setVisible(True)
        if vorher == "monatsplan":
            self._ansicht = "monatsplan"
            self.stacked.setCurrentIndex(1)
            self.btn_toggle.setText("Tagesansicht")
            self.btn_prev.setVisible(False)
            self.btn_next.setVisible(False)
            self.datum_edit.setVisible(False)
            self.edt_suche.setVisible(False)
            self.btn_zeitraum_suche.setVisible(False)
            self.btn_ma_kalender.setVisible(False)
            self.btn_ma_kalender_zurueck.setVisible(False)
            self.btn_monat_prev.setVisible(True)
            self.btn_monat_next.setVisible(True)
            self.lbl_monat_name.setVisible(True)
            self.cmb_monat.setVisible(True)
            self.spin_jahr.setVisible(True)
            self._aktualisiere_monat_label()
        else:
            self._ansicht = "tagesplan"
            self.stacked.setCurrentIndex(0)
            self.btn_toggle.setText("Monatsansicht")
            self.btn_prev.setVisible(True)
            self.btn_next.setVisible(True)
            self.datum_edit.setVisible(True)
            self.edt_suche.setVisible(True)
            self.btn_zeitraum_suche.setVisible(True)
            self.btn_ma_kalender.setVisible(True)
            self.btn_ma_kalender_zurueck.setVisible(False)
            self.btn_monat_prev.setVisible(False)
            self.btn_monat_next.setVisible(False)
            self.lbl_monat_name.setVisible(False)
            self.cmb_monat.setVisible(False)
            self.spin_jahr.setVisible(False)

    def _oeffne_ma_kalender(self):
        """Sucht Mitarbeiter nach dem Suchtext und öffnet die Kalenderansicht."""
        suchtext = self.edt_suche.text().strip()
        if not suchtext:
            QMessageBox.information(
                self, "Kein Name",
                "Bitte zuerst einen Namen in das Suchfeld eingeben."
            )
            return
        try:
            treffer = db.suche_mitarbeiter(suchtext)
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", f"Suche fehlgeschlagen:\n{exc}")
            return
        if not treffer:
            QMessageBox.information(
                self, "Nicht gefunden",
                f"Kein Mitarbeiter gefunden f\u00fcr: \u201e{suchtext}\u201c"
            )
            return

        if len(treffer) == 1:
            ma = dict(treffer[0])
        else:
            # Bei mehreren Treffern: Auswahl-Menü
            menu = QMenu(self)
            action_zu_ma: dict = {}
            for row in treffer:
                r = dict(row)
                name   = f"{r['nachname']} {r['vorname']}"
                gruppe = r.get("gruppe") or ""
                label  = f"{name}  ({gruppe})" if gruppe else name
                act    = menu.addAction(label)
                action_zu_ma[act] = r
            btn_pos = self.btn_ma_kalender.mapToGlobal(
                self.btn_ma_kalender.rect().bottomLeft()
            )
            chosen = menu.exec(btn_pos)
            if chosen is None:
                return
            ma = action_zu_ma[chosen]

        self._ansicht_vor_ma_kalender = self._ansicht
        self._ansicht = "ma_kalender"
        self.ma_kalender_widget.lade(
            ma["id"],
            f"{ma['nachname']} {ma['vorname']}",
            self._schicht_codes,
        )
        self.stacked.setCurrentIndex(3)
        # Toolbar anpassen
        self.btn_prev.setVisible(False)
        self.btn_next.setVisible(False)
        self.datum_edit.setVisible(False)
        self.edt_suche.setVisible(False)
        self.btn_zeitraum_suche.setVisible(False)
        self.btn_ma_kalender.setVisible(False)
        self.btn_zeitraum_zurueck.setVisible(False)
        self.btn_ma_kalender_zurueck.setVisible(True)
        self.btn_toggle.setVisible(False)
        self.btn_monat_prev.setVisible(False)
        self.btn_monat_next.setVisible(False)
        self.lbl_monat_name.setVisible(False)
        self.cmb_monat.setVisible(False)
        self.spin_jahr.setVisible(False)

    def _ma_kalender_schliessen(self):
        """Kehrt vom Mitarbeiter-Kalender zur vorherigen Ansicht zurück."""
        vorher = getattr(self, "_ansicht_vor_ma_kalender", "tagesplan")
        self.btn_ma_kalender_zurueck.setVisible(False)
        self.btn_toggle.setVisible(True)
        if vorher == "monatsplan":
            self._ansicht = "monatsplan"
            self.stacked.setCurrentIndex(1)
            self.btn_toggle.setText("Tagesansicht")
            self.btn_prev.setVisible(False)
            self.btn_next.setVisible(False)
            self.datum_edit.setVisible(False)
            self.edt_suche.setVisible(False)
            self.btn_zeitraum_suche.setVisible(False)
            self.btn_ma_kalender.setVisible(False)
            self.btn_zeitraum_zurueck.setVisible(False)
            self.btn_monat_prev.setVisible(True)
            self.btn_monat_next.setVisible(True)
            self.lbl_monat_name.setVisible(True)
            self.cmb_monat.setVisible(True)
            self.spin_jahr.setVisible(True)
            self._aktualisiere_monat_label()
        else:
            self._ansicht = "tagesplan"
            self.stacked.setCurrentIndex(0)
            self.btn_toggle.setText("Monatsansicht")
            self.btn_prev.setVisible(True)
            self.btn_next.setVisible(True)
            self.datum_edit.setVisible(True)
            self.edt_suche.setVisible(True)
            self.btn_zeitraum_suche.setVisible(True)
            self.btn_ma_kalender.setVisible(True)
            self.btn_zeitraum_zurueck.setVisible(False)
            self.btn_monat_prev.setVisible(False)
            self.btn_monat_next.setVisible(False)
            self.lbl_monat_name.setVisible(False)
            self.cmb_monat.setVisible(False)
            self.spin_jahr.setVisible(False)

    def aktualisieren(self):
        """Öffentliche Methode zum Neuladen (z.B. nach Import)."""
        self._lade_schicht_codes()
        self._lade_daten()
