"""
Datei: src/auto_import.py
Zweck: Automatischer Import neuer Excel-Tagesdienstpläne.
       Scannt den konfigurierten Ordner (04_Tagesdienstpläne) nach noch nicht
       importierten Tagesplandateien und schreibt sie in die Datenbank.
"""

from __future__ import annotations
import re
from pathlib import Path

from PySide6.QtCore import QThread, Signal

import database as db
from excel_parser import DienstplanParser


# ── Konfiguration ─────────────────────────────────────────────────────────────

# Ordner, deren Name nur aus einer Jahreszahl besteht, gelten als Archiv
_ARCHIV_MUSTER = re.compile(r"^\d{4}$")

# Dateinamens-Format: DD.MM.YYYY.xlsx
_DATEI_MUSTER = re.compile(r"^(\d{2})\.(\d{2})\.(\d{4})\.xlsx$", re.IGNORECASE)

_STANDARD_SCAN_PFAD = (
    r"C:\Users\DRKairport\OneDrive - Deutsches Rotes Kreuz - Kreisverband Köln e.V"
    r"\Dateien von Erste-Hilfe-Station-Flughafen - DRK Köln e.V_ - !Gemeinsam.26"
    r"\04_Tagesdienstpläne"
)


# ── Öffentliche Hilfsfunktionen ───────────────────────────────────────────────

def get_scan_pfad() -> Path:
    """Liest den Scan-Pfad aus den App-Einstellungen (DB)."""
    gespeichert = db.get_setting("auto_import_pfad", _STANDARD_SCAN_PFAD)
    return Path(gespeichert)


def scan_neue_dateien() -> list[Path]:
    """
    Findet alle .xlsx-Dateien im Scan-Pfad, die noch nicht in der DB sind.
    Archivordner (Name = reine Jahreszahl, z.B. '2025') werden übersprungen.
    Gibt die Dateipfade sortiert nach Datum zurück.
    """
    scan_pfad = get_scan_pfad()
    if not scan_pfad.exists():
        return []

    importierte_daten: set[str] = set(db.get_alle_dienstplan_daten())
    neue_dateien: list[Path] = []

    for ordner in sorted(scan_pfad.iterdir()):
        if not ordner.is_dir():
            continue
        if _ARCHIV_MUSTER.match(ordner.name):
            continue  # z.B. "2025" = Archivordner

        for datei in sorted(ordner.glob("*.xlsx")):
            m = _DATEI_MUSTER.match(datei.name)
            if not m:
                continue
            tag, monat, jahr = m.group(1), m.group(2), m.group(3)
            datum_iso = f"{jahr}-{monat}-{tag}"
            if datum_iso not in importierte_daten:
                neue_dateien.append(datei)

    return neue_dateien


# ── Worker-Thread ─────────────────────────────────────────────────────────────

class AutoImportWorker(QThread):
    """Importiert neue Excel-Dateien sequenziell im Hintergrund-Thread."""

    fortschritt  = Signal(int, str)   # (prozent, statusmeldung)
    datei_fertig = Signal(str, int)   # (dateiname, eintraege_count)
    fertig       = Signal(int, int)   # (dateien_count, eintraege_count)
    fehler       = Signal(str, str)   # (dateiname, fehlermeldung)

    def __init__(self, dateien: list[Path]):
        super().__init__()
        self._dateien = dateien

    def run(self):
        parser = DienstplanParser()
        gesamt = len(self._dateien)
        gesamt_eintraege = 0
        importierte = 0

        for i, datei in enumerate(self._dateien):
            self.fortschritt.emit(
                int(i / gesamt * 100),
                f"Importiere {datei.name} …",
            )
            try:
                ergebnis = parser.parse(datei)
                parse_fehler = ergebnis.get("fehler", [])
                if parse_fehler and not ergebnis.get("mitarbeiter"):
                    self.fehler.emit(datei.name, parse_fehler[0])
                    continue

                count = self._importiere(ergebnis)
                gesamt_eintraege += count
                importierte += 1
                self.datei_fertig.emit(datei.name, count)

            except Exception as exc:
                self.fehler.emit(datei.name, str(exc))

        self.fortschritt.emit(100, "Fertig.")
        self.fertig.emit(importierte, gesamt_eintraege)

    # ── private ──────────────────────────────────────────────────────────────

    def _importiere(self, ergebnis: dict) -> int:
        """Schreibt ein Parse-Ergebnis in die DB (ohne Überschreiben bestehender Einträge)."""
        monat_id = db.get_oder_erstelle_monat(
            ergebnis["jahr"],
            ergebnis["monat"],
            bezeichnung=ergebnis.get("bezeichnung"),
            quelle_datei=ergebnis.get("quelle_datei", ""),
        )

        gesamt = 0
        for ma in ergebnis["mitarbeiter"]:
            row = db.get_mitarbeiter_by_name(ma["nachname"], ma["vorname"])
            if row:
                ma_id = row["id"]
            else:
                ma_id = db.insert_mitarbeiter(
                    nachname=ma["nachname"],
                    vorname=ma["vorname"],
                    gruppe=ma.get("gruppe", ""),
                )

            if ma.get("ist_hubwagenfahrer"):
                db.set_hubwagenfahrer(ma_id, True)

            batch = [
                {
                    "mitarbeiter_id": ma_id,
                    "datum": datum,
                    "code": e.get("code", ""),
                    "beginn": e.get("beginn", ""),
                    "ende": e.get("ende", ""),
                    "kommentar": e.get("kommentar", ""),
                }
                for datum, e in ma["eintraege"].items()
            ]
            gesamt += db.import_eintraege_batch(monat_id, batch, ueberschreiben=False)

        db.update_monat_quelle(monat_id, ergebnis.get("quelle_datei", ""))
        return gesamt
