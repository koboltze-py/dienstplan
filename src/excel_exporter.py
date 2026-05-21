"""
Datei: src/excel_exporter.py
Zweck: Exportiert Dienstplandaten aus der DB als Excel-Datei im Original-Format.
"""

from __future__ import annotations
import calendar
from pathlib import Path

import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter


class DienstplanExporter:
    """
    Erzeugt Excel-Dienstplandateien aus DB-Daten.

    Verwendung:
        codes = get_schicht_codes_dict()  # aus database.py
        exporter = DienstplanExporter(schicht_codes=codes)
        exporter.export(
            eintraege=db_eintraege,   # list[sqlite3.Row]
            jahr=2026,
            monat=3,
            ausgabe_pfad=Path("output/03.03.2026.xlsx"),
            highlight_geaendert=True,
        )
    """

    HEADER_ROWS    = 3
    NAME_COL       = 1   # openpyxl: 1-basiert
    GRUPPE_COL     = 2
    DATA_START_COL = 3   # Tag 1 = Spalte 3

    COLOR_GEAENDERT = "FFD700AA"   # Violett für veränderte Zellen
    COLOR_HEADER_BG = "FFE2001A"   # DRK-Rot
    COLOR_HEADER_FG = "FFFFFFFF"
    COLOR_SUBHEADER = "FF444444"   # Dunkelgrau Tageszeile

    def __init__(self, schicht_codes: dict):
        """
        schicht_codes: dict mit code → {'farbe_bg': '#...', 'farbe_fg': '#...'}
        """
        self.schicht_codes = schicht_codes

    def export(
        self,
        eintraege: list,
        jahr: int,
        monat: int,
        ausgabe_pfad: Path,
        highlight_geaendert: bool = False,
    ) -> None:
        """Hauptmethode. Schreibt Excel-Datei."""
        wb = openpyxl.Workbook()
        ws = wb.active
        monat_name = self._monat_name(monat)
        ws.title = f"{monat_name} {jahr}"

        tage = calendar.monthrange(jahr, monat)[1]
        ma_daten = self._gruppiere_nach_ma(eintraege)

        # Kopfzeile schreiben
        self._schreibe_header(ws, jahr, monat, tage)

        # Datenzeilen schreiben
        for zeile_idx, (ma_id, ma_info) in enumerate(
            ma_daten.items(), start=self.HEADER_ROWS + 1
        ):
            name_cell = ws.cell(
                zeile_idx,
                self.NAME_COL,
                f"{ma_info['nachname']} {ma_info['vorname']}",
            )
            name_cell.font = Font(name="Segoe UI", size=10)
            name_cell.alignment = Alignment(vertical="center")

            gruppe_cell = ws.cell(zeile_idx, self.GRUPPE_COL, ma_info.get("gruppe", ""))
            gruppe_cell.font = Font(name="Segoe UI", size=10)
            gruppe_cell.alignment = Alignment(horizontal="center", vertical="center")

            for tag in range(1, tage + 1):
                datum_str = f"{jahr:04d}-{monat:02d}-{tag:02d}"
                eintrag = ma_info["eintraege"].get(datum_str, {})
                code = eintrag.get("schicht_code", "") or ""
                geaendert = eintrag.get("ist_geaendert", 0)

                col = self.DATA_START_COL + tag - 1
                cell = ws.cell(zeile_idx, col, code)
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.font = Font(name="Segoe UI", size=9)

                # Zellenfarbe
                if highlight_geaendert and geaendert:
                    cell.fill = PatternFill("solid", fgColor=self.COLOR_GEAENDERT)
                else:
                    farbe = self.schicht_codes.get(code, {}).get("farbe_bg", "#FFFFFF")
                    farbe_hex = "FF" + farbe.lstrip("#").upper()
                    if len(farbe_hex) == 8:
                        cell.fill = PatternFill("solid", fgColor=farbe_hex)

                # Dünne Rahmen
                thin = Side(style="thin", color="DDDDDD")
                cell.border = Border(
                    left=thin, right=thin, top=thin, bottom=thin
                )

        # Spaltenbreiten
        ws.column_dimensions[get_column_letter(self.NAME_COL)].width = 26
        ws.column_dimensions[get_column_letter(self.GRUPPE_COL)].width = 10
        for tag in range(1, tage + 1):
            col_letter = get_column_letter(self.DATA_START_COL + tag - 1)
            ws.column_dimensions[col_letter].width = 5

        # Zeilen fixieren (Kopf + Tageszeile)
        ws.freeze_panes = ws.cell(self.HEADER_ROWS + 1, self.DATA_START_COL)

        ausgabe_pfad = Path(ausgabe_pfad)
        ausgabe_pfad.parent.mkdir(parents=True, exist_ok=True)
        wb.save(str(ausgabe_pfad))

    def _schreibe_header(self, ws, jahr: int, monat: int, tage: int) -> None:
        """Schreibt die drei Kopfzeilen."""
        monat_name = self._monat_name(monat)

        # Zeile 1: Titel
        titel_cell = ws.cell(1, 1, f"Dienstplan {monat_name} {jahr}")
        titel_cell.font = Font(
            name="Segoe UI", bold=True, size=14, color="FFFFFFFF"
        )
        titel_cell.fill = PatternFill("solid", fgColor=self.COLOR_HEADER_BG)
        ws.row_dimensions[1].height = 28

        # Zeile 1 über alle Spalten zusammenführen
        letzte_col = get_column_letter(self.DATA_START_COL + tage - 1)
        ws.merge_cells(f"A1:{letzte_col}1")

        # Zeile 2: leer
        ws.row_dimensions[2].height = 6

        # Zeile 3: Spaltenüberschriften
        name_hdr = ws.cell(3, self.NAME_COL, "Mitarbeiter")
        name_hdr.font = Font(
            name="Segoe UI", bold=True, size=10, color="FFFFFFFF"
        )
        name_hdr.fill = PatternFill("solid", fgColor=self.COLOR_HEADER_BG)
        name_hdr.alignment = Alignment(horizontal="center", vertical="center")

        gruppe_hdr = ws.cell(3, self.GRUPPE_COL, "Gruppe")
        gruppe_hdr.font = Font(
            name="Segoe UI", bold=True, size=10, color="FFFFFFFF"
        )
        gruppe_hdr.fill = PatternFill("solid", fgColor=self.COLOR_HEADER_BG)
        gruppe_hdr.alignment = Alignment(horizontal="center", vertical="center")

        # Wochentags-Kürzel
        wochentage = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
        import calendar as cal_mod
        for tag in range(1, tage + 1):
            col = self.DATA_START_COL + tag - 1
            wt = cal_mod.weekday(jahr, monat, tag)  # 0=Mo, 6=So
            label = f"{tag}\n{wochentage[wt]}"
            cell = ws.cell(3, col, label)
            cell.alignment = Alignment(
                horizontal="center", vertical="center", wrap_text=True
            )
            cell.font = Font(name="Segoe UI", bold=True, size=8, color="FFFFFFFF")
            # Wochenende hervorheben
            if wt >= 5:
                cell.fill = PatternFill("solid", fgColor="FFAA0000")
            else:
                cell.fill = PatternFill("solid", fgColor=self.COLOR_HEADER_BG)

        ws.row_dimensions[3].height = 28

    def _gruppiere_nach_ma(self, eintraege: list) -> dict:
        """Gruppiert Einträge nach Mitarbeiter-ID."""
        result: dict = {}
        for e in eintraege:
            mid = e["mitarbeiter_id"]
            if mid not in result:
                result[mid] = {
                    "nachname": e["nachname"],
                    "vorname": e["vorname"],
                    "gruppe": e["gruppe"] if "gruppe" in e.keys() else "",
                    "eintraege": {},
                }
            result[mid]["eintraege"][e["datum"]] = dict(e)
        return result

    def _monat_name(self, monat: int) -> str:
        monate = [
            "Januar", "Februar", "März", "April", "Mai", "Juni",
            "Juli", "August", "September", "Oktober", "November", "Dezember",
        ]
        return monate[monat - 1]
