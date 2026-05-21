"""
Datei: src/excel_sync_dialog.py
Zweck: Excel-Synchronisations-Dialog.
       Liest eine Excel-Dienstplandatei ein, vergleicht sie mit dem aktuellen
       DB-Stand und zeigt Abweichungen an.  Der Benutzer kann einzelne Änderungen
       auswählen und selektiv in die Datenbank übernehmen.

Unterstützte Änderungstypen:
  - 🆕 Neu      – Mitarbeiter oder Einzeleintrag in Excel, noch nicht in DB
  - ✏️ Geändert  – Dienst-Code, Beginn- oder Ende-Zeit weichen ab
  - ❌ Entfernt  – Eintrag in DB vorhanden, fehlt in Excel (Soft-Delete vorschlagen)
"""

from __future__ import annotations
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QFileDialog, QMessageBox,
    QLineEdit, QHeaderView, QApplication, QGroupBox,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from cd import CD
import database as db
from excel_parser import DienstplanParser


# ── Typ-Farben & Bezeichnungen ────────────────────────────────────────────────

_FARBEN: dict[str, tuple[str, str]] = {
    "neu":       ("#d4edda", "#155724"),  # grün
    "geaendert": ("#fff3cd", "#856404"),  # gelb
    "entfernt":  ("#f8d7da", "#721c24"),  # rot
}
_LABELS: dict[str, str] = {
    "neu":       "🆕 Neu",
    "geaendert": "✏️ Geändert",
    "entfernt":  "❌ Entfernt",
}


def _format_datum(datum: str) -> str:
    """Wandelt YYYY-MM-DD in DD.MM.YYYY um."""
    try:
        t = datum.split("-")
        return f"{t[2]}.{t[1]}.{t[0]}"
    except Exception:
        return datum


def _format_wert(code: str, beginn: str, ende: str) -> str:
    """Lesbare Kurzdarstellung eines Diensteintrags."""
    if not code:
        return "–"
    if beginn:
        return f"{code}  {beginn}–{ende}" if ende else f"{code}  {beginn}"
    return code


# ──────────────────────────────────────────────────────────────────────────────
# Excel-Sync-Dialog
# ──────────────────────────────────────────────────────────────────────────────

class ExcelSyncDialog(QDialog):
    """
    Dialog zum Synchronisieren eines Excel-Dienstplans mit der Datenbank.

    Ablauf:
      1. Excel-Datei auswählen → Parsen
      2. Differenz DB ↔ Excel berechnen
      3. Änderungen in Tabelle anzeigen (Checkbox pro Zeile)
      4. «Ausgewählte übernehmen» → Audit-sicheres Schreiben
    """

    SPALTEN = ["", "Status", "Mitarbeiter", "Datum", "Aktuell (DB)", "Neu (Excel)"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Excel synchronisieren")
        self.setMinimumSize(1020, 680)
        self.setModal(True)
        self._parse_ergebnis: dict | None = None
        self._aenderungen: list[dict] = []
        self._datei_pfad: str = ""
        self._build_ui()

    # ── UI-Aufbau ─────────────────────────────────────────────────────────────

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 14)
        layout.setSpacing(10)

        # Titel
        titel = QLabel("Excel-Dienstplan synchronisieren")
        titel.setProperty("heading", "true")
        layout.addWidget(titel)

        info = QLabel(
            "Wählen Sie eine Excel-Datei aus und klicken Sie auf «Analysieren»."
            "  Abweichungen zum DB-Stand werden angezeigt und können selektiv übernommen werden."
        )
        info.setWordWrap(True)
        info.setStyleSheet(f"color: {CD.HELL_TEXT_MUTED};")
        layout.addWidget(info)

        # ── Dateiauswahl ──────────────────────────────────────────────────────
        datei_box = QGroupBox("Excel-Datei")
        datei_layout = QHBoxLayout(datei_box)

        self.lbl_datei = QLabel("Keine Datei ausgewählt.")
        self.lbl_datei.setStyleSheet(f"color: {CD.HELL_TEXT_MUTED};")
        datei_layout.addWidget(self.lbl_datei, stretch=1)

        self.btn_datei = QPushButton("Datei auswählen …")
        self.btn_datei.clicked.connect(self._datei_waehlen)
        datei_layout.addWidget(self.btn_datei)

        self.btn_analysieren = QPushButton("Analysieren")
        self.btn_analysieren.setEnabled(False)
        self.btn_analysieren.clicked.connect(self._analysieren)
        datei_layout.addWidget(self.btn_analysieren)

        layout.addWidget(datei_box)

        # ── Diff-Tabelle ──────────────────────────────────────────────────────
        diff_box = QGroupBox("Abweichungen")
        diff_layout = QVBoxLayout(diff_box)

        # Schnellauswahl-Buttons
        auswahl_row = QHBoxLayout()
        for label, fn in [
            ("Alle auswählen",    lambda: self._alle_waehlen(True)),
            ("Keine auswählen",   lambda: self._alle_waehlen(False)),
            ("Nur Geänderte",     lambda: self._filter_waehlen("geaendert")),
            ("Nur Neue",          lambda: self._filter_waehlen("neu")),
            ("Nur Entfernte",     lambda: self._filter_waehlen("entfernt")),
        ]:
            btn = QPushButton(label)
            btn.setProperty("secondary", "true")
            btn.clicked.connect(fn)
            auswahl_row.addWidget(btn)

        auswahl_row.addStretch()

        self.lbl_diff_info = QLabel("Noch keine Datei analysiert.")
        self.lbl_diff_info.setStyleSheet(f"color: {CD.HELL_TEXT_MUTED};")
        auswahl_row.addWidget(self.lbl_diff_info)
        diff_layout.addLayout(auswahl_row)

        self.tabelle = QTableWidget()
        self.tabelle.setColumnCount(len(self.SPALTEN))
        self.tabelle.setHorizontalHeaderLabels(self.SPALTEN)

        hdr = self.tabelle.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.Fixed);   hdr.resizeSection(0, 32)
        hdr.setSectionResizeMode(1, QHeaderView.Fixed);   hdr.resizeSection(1, 105)
        hdr.setSectionResizeMode(2, QHeaderView.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.Fixed);   hdr.resizeSection(3, 92)
        hdr.setSectionResizeMode(4, QHeaderView.Fixed);   hdr.resizeSection(4, 160)
        hdr.setSectionResizeMode(5, QHeaderView.Fixed);   hdr.resizeSection(5, 160)

        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabelle.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabelle.setAlternatingRowColors(False)
        self.tabelle.setStyleSheet("""
            QTableWidget {
                font-size: 12px;
                gridline-color: #e8ecf0;
            }
            QHeaderView::section {
                background-color: #f0f4f8;
                color: #1a2b3c;
                border-bottom: 1px solid #c8d4e0;
                padding: 3px 6px;
                font-weight: bold;
            }
        """)
        diff_layout.addWidget(self.tabelle)
        layout.addWidget(diff_box, stretch=1)

        # ── Geändert-von + Schaltflächen ──────────────────────────────────────
        unten_layout = QHBoxLayout()
        unten_layout.addWidget(QLabel("Geändert von: *"))

        self.edt_benutzer = QLineEdit()
        self.edt_benutzer.setPlaceholderText("Name des Bearbeiters …")
        self.edt_benutzer.setMinimumWidth(220)
        # Vorbelegen mit letztem Wert
        self.edt_benutzer.setText(db.get_setting("letzter_benutzer", ""))
        unten_layout.addWidget(self.edt_benutzer)

        unten_layout.addStretch()

        self.btn_abbrechen = QPushButton("Abbrechen")
        self.btn_abbrechen.setProperty("secondary", "true")
        self.btn_abbrechen.clicked.connect(self.reject)
        unten_layout.addWidget(self.btn_abbrechen)

        self.btn_uebernehmen = QPushButton("Ausgewählte übernehmen")
        self.btn_uebernehmen.setEnabled(False)
        self.btn_uebernehmen.clicked.connect(self._uebernehmen)
        unten_layout.addWidget(self.btn_uebernehmen)

        layout.addLayout(unten_layout)

    # ── Datei auswählen & analysieren ────────────────────────────────────────

    def _datei_waehlen(self):
        standard_pfad = db.get_setting("import_pfad", "")
        pfad, _ = QFileDialog.getOpenFileName(
            self,
            "Excel-Dienstplan auswählen",
            standard_pfad,
            "Excel-Dateien (*.xlsx *.xls)",
        )
        if not pfad:
            return
        self._datei_pfad = pfad
        self.lbl_datei.setText(Path(pfad).name)
        self.lbl_datei.setStyleSheet("")
        self.btn_analysieren.setEnabled(True)
        db.set_setting("import_pfad", str(Path(pfad).parent))

    def _analysieren(self):
        """Parst die Excel-Datei und berechnet den Diff."""
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            parser = DienstplanParser()
            self._parse_ergebnis = parser.parse(Path(self._datei_pfad))
        finally:
            QApplication.restoreOverrideCursor()

        if self._parse_ergebnis.get("fehler"):
            QMessageBox.warning(
                self, "Parsing-Fehler",
                "Excel-Datei wurde mit Warnungen gelesen:\n"
                + "\n".join(self._parse_ergebnis["fehler"]),
            )

        if not self._parse_ergebnis.get("mitarbeiter"):
            QMessageBox.critical(
                self, "Keine Daten",
                "In der Excel-Datei wurden keine Mitarbeiter erkannt.\n"
                "Bitte prüfen Sie das Dateiformat.",
            )
            return

        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self._aenderungen = self._berechne_diff(self._parse_ergebnis)
        finally:
            QApplication.restoreOverrideCursor()

        self._tabelle_befuellen()
        self.btn_uebernehmen.setEnabled(bool(self._aenderungen))

    # ── Diff-Berechnung ───────────────────────────────────────────────────────

    def _berechne_diff(self, parse_ergebnis: dict) -> list[dict]:
        """
        Vergleicht Excel-Daten mit aktuellem DB-Stand des gleichen Monats.
        Gibt eine sortierte Liste von Änderungs-Dicts zurück.
        """
        jahr  = parse_ergebnis["jahr"]
        monat = parse_ergebnis["monat"]

        # DB-Daten laden
        db_zeilen = db.get_dienstplan_monat(jahr, monat)

        # DB-Map: {(nachname_l, vorname_l): {datum: row}}
        db_ma_map: dict[tuple, dict[str, dict]] = {}
        db_ma_ids: dict[tuple, int] = {}
        for row in db_zeilen:
            key = (row["nachname"].strip().lower(), row["vorname"].strip().lower())
            if key not in db_ma_map:
                db_ma_map[key] = {}
                db_ma_ids[key] = row["mitarbeiter_id"]
            db_ma_map[key][row["datum"]] = dict(row)

        aenderungen: list[dict] = []
        excel_ma_keys: set[tuple] = set()

        for ma in parse_ergebnis["mitarbeiter"]:
            key = (ma["nachname"].strip().lower(), ma["vorname"].strip().lower())
            excel_ma_keys.add(key)
            ist_neuer_ma = key not in db_ma_map

            for datum, entry in ma["eintraege"].items():
                excel_code = (entry.get("code",   "") or "").strip()
                excel_beg  = (entry.get("beginn", "") or "").strip()
                excel_end  = (entry.get("ende",   "") or "").strip()

                if ist_neuer_ma:
                    # Komplett neuer Mitarbeiter
                    aenderungen.append({
                        "typ":            "neu",
                        "nachname":       ma["nachname"],
                        "vorname":        ma["vorname"],
                        "mitarbeiter_id": None,
                        "ist_neuer_ma":   True,
                        "eintrag_id":     None,
                        "datum":          datum,
                        "db_code":        "",
                        "db_beginn":      "",
                        "db_ende":        "",
                        "excel_code":     excel_code,
                        "excel_beginn":   excel_beg,
                        "excel_ende":     excel_end,
                        "ma_data":        ma,
                    })
                else:
                    ma_id = db_ma_ids[key]
                    db_eintraege = db_ma_map[key]

                    if datum not in db_eintraege:
                        # Bekannter MA, Datum noch nicht in DB
                        aenderungen.append({
                            "typ":            "neu",
                            "nachname":       ma["nachname"],
                            "vorname":        ma["vorname"],
                            "mitarbeiter_id": ma_id,
                            "ist_neuer_ma":   False,
                            "eintrag_id":     None,
                            "datum":          datum,
                            "db_code":        "",
                            "db_beginn":      "",
                            "db_ende":        "",
                            "excel_code":     excel_code,
                            "excel_beginn":   excel_beg,
                            "excel_ende":     excel_end,
                            "ma_data":        ma,
                        })
                    else:
                        db_e = db_eintraege[datum]
                        db_code = (db_e.get("schicht_code", "") or "").strip()
                        db_beg  = (db_e.get("beginn_zeit",  "") or "").strip()
                        db_end  = (db_e.get("ende_zeit",    "") or "").strip()

                        # Nur Unterschiede, die noch nicht manuell soft-deleted sind
                        if not db_e.get("ist_entfernt") and (
                            excel_code != db_code
                            or excel_beg != db_beg
                            or excel_end != db_end
                        ):
                            aenderungen.append({
                                "typ":            "geaendert",
                                "nachname":       ma["nachname"],
                                "vorname":        ma["vorname"],
                                "mitarbeiter_id": ma_id,
                                "ist_neuer_ma":   False,
                                "eintrag_id":     db_e["id"],
                                "datum":          datum,
                                "db_code":        db_code,
                                "db_beginn":      db_beg,
                                "db_ende":        db_end,
                                "excel_code":     excel_code,
                                "excel_beginn":   excel_beg,
                                "excel_ende":     excel_end,
                                "ma_data":        ma,
                            })

        # MA in DB, die nicht in Excel sind → Entfernen vorschlagen
        for key, db_eintraege in db_ma_map.items():
            if key not in excel_ma_keys:
                ma_id = db_ma_ids[key]
                for datum, db_e in db_eintraege.items():
                    code = (db_e.get("schicht_code", "") or "").strip()
                    if code and not db_e.get("ist_entfernt"):
                        aenderungen.append({
                            "typ":            "entfernt",
                            "nachname":       db_e["nachname"],
                            "vorname":        db_e["vorname"],
                            "mitarbeiter_id": ma_id,
                            "ist_neuer_ma":   False,
                            "eintrag_id":     db_e["id"],
                            "datum":          datum,
                            "db_code":        (db_e.get("schicht_code", "") or "").strip(),
                            "db_beginn":      (db_e.get("beginn_zeit",  "") or "").strip(),
                            "db_ende":        (db_e.get("ende_zeit",    "") or "").strip(),
                            "excel_code":     "",
                            "excel_beginn":   "",
                            "excel_ende":     "",
                            "ma_data":        None,
                        })

        aenderungen.sort(key=lambda a: (
            a["datum"], a["nachname"].lower(), a["vorname"].lower()
        ))
        return aenderungen

    # ── Tabelle befüllen ──────────────────────────────────────────────────────

    def _tabelle_befuellen(self):
        self.tabelle.setRowCount(len(self._aenderungen))

        n_neu = n_geaendert = n_entfernt = 0
        for zeile, a in enumerate(self._aenderungen):
            typ = a["typ"]
            if   typ == "neu":       n_neu       += 1
            elif typ == "geaendert": n_geaendert += 1
            elif typ == "entfernt":  n_entfernt  += 1

            bg, fg = _FARBEN.get(typ, ("#ffffff", "#000000"))

            # Spalte 0: Checkbox
            chk = QTableWidgetItem()
            # Entfernte standardmäßig NICHT angehakt (bewusste Entscheidung nötig)
            chk.setCheckState(Qt.Checked if typ != "entfernt" else Qt.Unchecked)
            self.tabelle.setItem(zeile, 0, chk)

            werte = [
                _LABELS.get(typ, typ),
                f"{a['nachname']}, {a['vorname']}",
                _format_datum(a["datum"]),
                _format_wert(a["db_code"],    a["db_beginn"],    a["db_ende"]),
                _format_wert(a["excel_code"], a["excel_beginn"], a["excel_ende"]),
            ]
            for col, val in enumerate(werte, start=1):
                item = QTableWidgetItem(val)
                item.setBackground(QColor(bg))
                item.setForeground(QColor(fg))
                if col in (3, 4, 5):
                    item.setTextAlignment(Qt.AlignCenter)
                self.tabelle.setItem(zeile, col, item)

        # Info-Zeile
        teile: list[str] = []
        if n_neu:       teile.append(f"🆕 {n_neu} neu")
        if n_geaendert: teile.append(f"✏️ {n_geaendert} geändert")
        if n_entfernt:  teile.append(f"❌ {n_entfernt} entfernt (nicht ausgewählt)")
        if teile:
            self.lbl_diff_info.setText("  ·  ".join(teile))
            self.lbl_diff_info.setStyleSheet("")
        else:
            self.lbl_diff_info.setText("✓ Keine Abweichungen – Datenbank ist aktuell.")
            self.lbl_diff_info.setStyleSheet(f"color: {CD.GRUEN};")
            self.btn_uebernehmen.setEnabled(False)

    # ── Auswahlhelfer ─────────────────────────────────────────────────────────

    def _alle_waehlen(self, wert: bool):
        for zeile in range(self.tabelle.rowCount()):
            chk = self.tabelle.item(zeile, 0)
            if chk:
                chk.setCheckState(Qt.Checked if wert else Qt.Unchecked)

    def _filter_waehlen(self, typ: str):
        """Wählt nur Änderungen des angegebenen Typs aus."""
        for zeile, a in enumerate(self._aenderungen):
            chk = self.tabelle.item(zeile, 0)
            if chk:
                chk.setCheckState(
                    Qt.Checked if a["typ"] == typ else Qt.Unchecked
                )

    # ── Übernehmen ────────────────────────────────────────────────────────────

    def _uebernehmen(self):
        benutzer = self.edt_benutzer.text().strip()
        if not benutzer:
            QMessageBox.warning(self, "Pflichtfeld", "Bitte «Geändert von» ausfüllen.")
            self.edt_benutzer.setFocus()
            return

        # Ausgewählte Zeilen sammeln
        ausgewaehlte = [
            a
            for zeile, a in enumerate(self._aenderungen)
            if (item := self.tabelle.item(zeile, 0)) and item.checkState() == Qt.Checked
        ]
        if not ausgewaehlte:
            QMessageBox.information(
                self, "Nichts ausgewählt",
                "Bitte mindestens eine Änderung auswählen.",
            )
            return

        # Bestätigung
        n = len(ausgewaehlte)
        n_entf = sum(1 for a in ausgewaehlte if a["typ"] == "entfernt")
        hinweis = (
            f"\n\nDavon werden {n_entf} Eintrag/Einträge als entfernt markiert."
            if n_entf else ""
        )
        antwort = QMessageBox.question(
            self,
            "Änderungen übernehmen",
            f"{n} Änderung(en) in die Datenbank übernehmen?{hinweis}",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if antwort != QMessageBox.Yes:
            return

        QApplication.setOverrideCursor(Qt.WaitCursor)
        fehler_liste: list[str] = []
        try:
            db.backup_db()

            pr       = self._parse_ergebnis
            monat_id = db.get_oder_erstelle_monat(
                pr["jahr"], pr["monat"],
                bezeichnung=pr.get("bezeichnung"),
                quelle_datei=pr.get("quelle_datei", ""),
            )

            # IDs für neu angelegte Mitarbeiter zwischenspeichern,
            # damit bei mehreren Einträgen desselben neuen MA nicht
            # mehrfach insert_mitarbeiter gerufen wird.
            neue_mas: dict[tuple, int] = {}

            for a in ausgewaehlte:
                try:
                    typ = a["typ"]
                    name_key = (
                        a["nachname"].strip().lower(),
                        a["vorname"].strip().lower(),
                    )

                    if typ == "neu":
                        ma_id = a.get("mitarbeiter_id")
                        if ma_id is None:
                            # Neuen Mitarbeiter anlegen (nur einmal pro Name)
                            if name_key in neue_mas:
                                ma_id = neue_mas[name_key]
                            else:
                                ma_data = a.get("ma_data") or {}
                                ma_id = db.insert_mitarbeiter(
                                    nachname=a["nachname"],
                                    vorname=a["vorname"],
                                    gruppe=ma_data.get("gruppe", ""),
                                )
                                neue_mas[name_key] = ma_id
                        db.erstelle_oder_aktualisiere_sync_eintrag(
                            monat_id=monat_id,
                            mitarbeiter_id=ma_id,
                            datum=a["datum"],
                            code=a["excel_code"],
                            beginn=a["excel_beginn"],
                            ende=a["excel_ende"],
                            benutzer=benutzer,
                        )

                    elif typ == "geaendert":
                        db.update_tagesplan_eintrag(
                            a["eintrag_id"],
                            a["excel_code"],
                            a["excel_beginn"],
                            a["excel_ende"],
                            geaendert_von=benutzer,
                            grund="Excel-Synchronisation",
                        )

                    elif typ == "entfernt":
                        db.loesche_tagesplan_eintrag(
                            a["eintrag_id"],
                            entfernt_von=benutzer,
                            grund="Excel-Synchronisation: nicht mehr in Excel",
                        )

                except Exception as exc:
                    fehler_liste.append(
                        f"{a['nachname']} {a['vorname']} {a['datum']}: {exc}"
                    )

        finally:
            QApplication.restoreOverrideCursor()

        # Benutzer merken
        db.set_setting("letzter_benutzer", benutzer)

        if fehler_liste:
            QMessageBox.warning(
                self,
                "Teilweise Fehler",
                f"{len(fehler_liste)} Fehler beim Übernehmen:\n"
                + "\n".join(fehler_liste[:10]),
            )
        else:
            QMessageBox.information(
                self,
                "Fertig",
                f"{len(ausgewaehlte)} Änderung(en) erfolgreich übernommen.",
            )
        self.accept()
