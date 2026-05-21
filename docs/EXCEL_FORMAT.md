# Excel-Format: DRK-Dienstplandateien

Referenzdatei: `C:\Daten\Nesk3 21.05\bei excel\03.03.2026.xlsx`

Der Excel-Parser (`excel_parser.py`) muss dieses Format lesen und in
Python-Datenstrukturen umwandeln. Der Exporter (`excel_exporter.py`)
erzeugt Dateien im identischen Format.

---

## Dateiname-Konvention

```
DD.MM.YYYY.xlsx
Beispiel: 03.03.2026.xlsx  →  Datum im Dateinamen = erster Tag des Dienstplanmonats
                               (immer der 1. des Monats, hier also 01.03.2026)
```

Beim Import: Monat und Jahr aus dem Dateinamen extrahieren (Fallback: aus Zellinhalt).

---

## Tabellenaufbau (typisches Layout)

### Zeile 1–3: Kopfbereich
```
Zeile 1: Titel / Monatsbezeichnung, z.B. "Dienstplan März 2026"
Zeile 2: (leer oder Untertitel / Abteilungsname)
Zeile 3: Spaltenüberschriften – Tag 1 bis Tag 31 (+ ggf. Summen-Spalte)
```

### Spalten
```
Spalte A (Index 0): Mitarbeiter-Name (Nachname Vorname oder Nachname, Vorname)
Spalte B (Index 1): ggf. Gruppe / Kürzel (optional – kann fehlen)
Spalten C bis AG (Index 2–32): Tag 1 bis Tag 31 des Monats
                                (Monate mit weniger Tagen: Rest leer lassen)
Letzte Spalte(n): Summen (Arbeitstage, Stunden) – beim Import ignorieren
```

### Zellinhalt (Schichtzeilen)
```
Jede Zelle in der Datenspalten enthält:
  - Einen Schichtcode als String: "F", "S", "N", "U", "K", "FN", "SN", "AZ", "FB"
  - Leer ("") oder "–" = kein Dienst / frei
  - Mehrzeilige Zellen: erste Zeile = Schichtcode, zweite Zeile = Zeitangabe z.B. "06:00-14:00"
  - Hintergrundfarbe der Zelle codiert oft zusätzlich den Schichttyp
```

---

## Parser-Implementierung (`excel_parser.py`)

```python
"""
Datei: src/excel_parser.py
Zweck: Liest DRK-Dienstplan-Excel-Dateien und gibt strukturierte Daten zurück.
"""

from __future__ import annotations
import re
from pathlib import Path
from datetime import date, datetime
import openpyxl
from openpyxl.utils import get_column_letter


class DienstplanParser:
    """
    Parst eine DRK-Dienstplan-Excel-Datei.

    Verwendung:
        parser = DienstplanParser()
        result = parser.parse(Path("03.03.2026.xlsx"))
        # result = {
        #   'jahr': 2026,
        #   'monat': 3,
        #   'bezeichnung': 'März 2026',
        #   'quelle_datei': '03.03.2026.xlsx',
        #   'mitarbeiter': [
        #       {
        #           'name_roh': 'Mustermann Max',
        #           'nachname': 'Mustermann',
        #           'vorname': 'Max',
        #           'gruppe': 'PRM',
        #           'eintraege': {
        #               '2026-03-01': {'code': 'F', 'beginn': '06:00', 'ende': '14:00', 'kommentar': ''},
        #               '2026-03-02': {'code': 'S', 'beginn': '14:00', 'ende': '22:00', 'kommentar': ''},
        #               ...
        #           }
        #       },
        #       ...
        #   ],
        #   'fehler': [],       # Warnungen/Fehler beim Parsen
        #   'statistik': {...}  # Anzahl Zeilen, Tage, etc.
        # }
    """

    # Zeilen überspringen (leer, Überschrift, Summen-Zeilen)
    SKIP_ROW_KEYWORDS = ['summe', 'gesamt', 'dienstplan', 'monat', 'gruppe']

    # Spalte A = Mitarbeiter-Name, Datenspalten ab Spalte 3 (Index 2)
    NAME_COL_IDX   = 0   # 0-basiert (openpyxl: col 1 = idx 0)
    GRUPPE_COL_IDX = 1   # 0-basiert – optional
    DATA_START_COL = 2   # 0-basiert – Tag 1

    # Kopfzeilen: normalerweise Zeile 1–3
    HEADER_ROWS = 3

    def parse(self, path: Path) -> dict:
        """Hauptmethode. Gibt strukturiertes Ergebnis-Dict zurück."""
        path = Path(path)
        wb = openpyxl.load_workbook(str(path), data_only=True)
        ws = wb.active

        jahr, monat = self._extract_date_from_filename(path.name)
        tage_im_monat = self._days_in_month(jahr, monat)

        result = {
            'jahr': jahr,
            'monat': monat,
            'bezeichnung': self._monat_name(monat, jahr),
            'quelle_datei': path.name,
            'mitarbeiter': [],
            'fehler': [],
            'statistik': {},
        }

        rows = list(ws.iter_rows(values_only=True))

        # Kopfzeilen ermitteln (dynamisch, falls nötig)
        data_start_row = self._find_data_start_row(rows)

        for row_idx, row in enumerate(rows[data_start_row:], start=data_start_row):
            name_roh = str(row[self.NAME_COL_IDX] or '').strip()
            if not name_roh or self._is_skip_row(name_roh):
                continue

            nachname, vorname = self._parse_name(name_roh)
            gruppe = str(row[self.GRUPPE_COL_IDX] or '').strip() if len(row) > 1 else ''

            eintraege = {}
            for tag in range(1, tage_im_monat + 1):
                col_idx = self.DATA_START_COL + tag - 1
                if col_idx >= len(row):
                    break
                cell_val = row[col_idx]
                code, beginn, ende = self._parse_cell(cell_val)
                datum_str = f"{jahr:04d}-{monat:02d}-{tag:02d}"
                eintraege[datum_str] = {
                    'code': code,
                    'beginn': beginn,
                    'ende': ende,
                    'kommentar': '',
                }

            if eintraege:
                result['mitarbeiter'].append({
                    'name_roh': name_roh,
                    'nachname': nachname,
                    'vorname': vorname,
                    'gruppe': gruppe,
                    'eintraege': eintraege,
                })

        result['statistik'] = {
            'zeilen_gesamt': len(rows),
            'mitarbeiter_erkannt': len(result['mitarbeiter']),
            'tage_im_monat': tage_im_monat,
        }
        return result

    # ── Hilfsmethoden ──────────────────────────────────────────────────────

    def _extract_date_from_filename(self, filename: str) -> tuple[int, int]:
        """Extrahiert Jahr und Monat aus Dateinamen wie '03.03.2026.xlsx'."""
        m = re.search(r'(\d{2})\.(\d{2})\.(\d{4})', filename)
        if m:
            return int(m.group(3)), int(m.group(2))
        # Fallback: aktueller Monat
        today = date.today()
        return today.year, today.month

    def _days_in_month(self, jahr: int, monat: int) -> int:
        import calendar
        return calendar.monthrange(jahr, monat)[1]

    def _monat_name(self, monat: int, jahr: int) -> str:
        monate = ['Januar','Februar','März','April','Mai','Juni',
                  'Juli','August','September','Oktober','November','Dezember']
        return f"{monate[monat-1]} {jahr}"

    def _find_data_start_row(self, rows: list) -> int:
        """Findet die erste Daten-Zeile (nach den Überschriften)."""
        for i, row in enumerate(rows):
            cell0 = str(row[0] or '').strip().lower()
            if cell0 and not any(kw in cell0 for kw in self.SKIP_ROW_KEYWORDS):
                if i >= 1:  # mindestens eine Überschriftszeile überspringen
                    return i
        return self.HEADER_ROWS

    def _is_skip_row(self, name: str) -> bool:
        name_lower = name.lower()
        return any(kw in name_lower for kw in self.SKIP_ROW_KEYWORDS)

    def _parse_name(self, name_roh: str) -> tuple[str, str]:
        """Trennt 'Nachname Vorname' oder 'Nachname, Vorname'."""
        if ',' in name_roh:
            parts = [p.strip() for p in name_roh.split(',', 1)]
            return parts[0], parts[1] if len(parts) > 1 else ''
        parts = name_roh.split(None, 1)
        return parts[0], parts[1] if len(parts) > 1 else ''

    def _parse_cell(self, cell_val) -> tuple[str, str, str]:
        """
        Gibt (schicht_code, beginn_zeit, ende_zeit) zurück.
        Zellinhalte können sein:
          - None / leer → ('', '', '')
          - 'F' → ('F', '', '')
          - 'F\n06:00-14:00' → ('F', '06:00', '14:00')
          - '06:00-14:00' ohne Code → ('', '06:00', '14:00')
        """
        if cell_val is None:
            return '', '', ''
        raw = str(cell_val).strip()
        if not raw or raw == '–' or raw == '-':
            return '–', '', ''

        lines = raw.split('\n')
        code = lines[0].strip().upper()

        beginn, ende = '', ''
        for line in lines[1:]:
            time_match = re.search(r'(\d{1,2}:\d{2})\s*[-–]\s*(\d{1,2}:\d{2})', line)
            if time_match:
                beginn = time_match.group(1)
                ende   = time_match.group(2)
                break

        # Nur Zeitangabe, kein Code?
        if re.match(r'^\d{1,2}:\d{2}', code):
            time_match = re.search(r'(\d{1,2}:\d{2})\s*[-–]\s*(\d{1,2}:\d{2})', code)
            if time_match:
                beginn, ende = time_match.group(1), time_match.group(2)
            return '', beginn, ende

        return code, beginn, ende
```

---

## Exporter-Implementierung (`excel_exporter.py`)

```python
"""
Datei: src/excel_exporter.py
Zweck: Exportiert Dienstplandaten aus der DB als Excel-Datei im Original-Format.
"""

import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from pathlib import Path
from datetime import date
import calendar


class DienstplanExporter:
    """
    Erzeugt Excel-Dienstplandateien aus DB-Daten.

    Verwendung:
        exporter = DienstplanExporter(schicht_codes=codes_dict)
        exporter.export(
            eintraege=db_eintraege,   # list[sqlite3.Row]
            jahr=2026,
            monat=3,
            ausgabe_pfad=Path("output/03.03.2026.xlsx"),
            highlight_geaendert=True,
        )
    """

    # Layout-Konstanten (analog Nesk3-Original)
    HEADER_ROWS   = 3
    NAME_COL      = 1    # openpyxl: 1-basiert
    GRUPPE_COL    = 2
    DATA_START_COL = 3   # Tag 1 = Spalte 3

    # Farben
    COLOR_GEAENDERT = 'FFFF00AA'  # Hellviolett für veränderte Zellen
    COLOR_HEADER_BG = 'FFE2001A'  # DRK-Rot für Überschrift
    COLOR_HEADER_FG = 'FFFFFFFF'

    def __init__(self, schicht_codes: dict):
        """
        schicht_codes: dict mit code → {'farbe_bg': '#...', 'farbe_fg': '#...'}
        Aus DB: SELECT code, farbe_bg, farbe_fg FROM schicht_codes
        """
        self.schicht_codes = schicht_codes

    def export(self, eintraege: list, jahr: int, monat: int,
               ausgabe_pfad: Path, highlight_geaendert: bool = False) -> None:
        """Hauptmethode. Schreibt Excel-Datei."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = f"{self._monat_name(monat)} {jahr}"

        tage = calendar.monthrange(jahr, monat)[1]

        # Daten nach Mitarbeiter gruppieren
        ma_daten = self._gruppiere_nach_ma(eintraege)

        # Kopfzeile schreiben
        self._schreibe_header(ws, jahr, monat, tage)

        # Datenzeilen schreiben
        for zeile_idx, (ma_id, ma_info) in enumerate(ma_daten.items(), start=self.HEADER_ROWS + 1):
            ws.cell(zeile_idx, self.NAME_COL, f"{ma_info['nachname']} {ma_info['vorname']}")
            ws.cell(zeile_idx, self.GRUPPE_COL, ma_info.get('gruppe', ''))
            for tag in range(1, tage + 1):
                datum_str = f"{jahr:04d}-{monat:02d}-{tag:02d}"
                eintrag = ma_info['eintraege'].get(datum_str, {})
                code = eintrag.get('schicht_code', '')
                geaendert = eintrag.get('ist_geaendert', 0)

                cell = ws.cell(zeile_idx, self.DATA_START_COL + tag - 1, code)
                cell.alignment = Alignment(horizontal='center', vertical='center')

                # Zellenfarbe aus schicht_codes
                farbe = self.schicht_codes.get(code, {}).get('farbe_bg', '#FFFFFF')
                farbe_hex = farbe.replace('#', 'FF')  # openpyxl: AARRGGBB
                cell.fill = PatternFill('solid', fgColor=farbe_hex)

                if highlight_geaendert and geaendert:
                    cell.fill = PatternFill('solid', fgColor=self.COLOR_GEAENDERT)

        # Spaltenbreiten anpassen
        ws.column_dimensions[openpyxl.utils.get_column_letter(self.NAME_COL)].width = 25
        for tag in range(1, tage + 1):
            col_letter = openpyxl.utils.get_column_letter(self.DATA_START_COL + tag - 1)
            ws.column_dimensions[col_letter].width = 5

        wb.save(str(ausgabe_pfad))

    def _schreibe_header(self, ws, jahr, monat, tage):
        ws.cell(1, 1, f"Dienstplan {self._monat_name(monat)} {jahr}")
        ws.cell(3, self.NAME_COL, "Mitarbeiter")
        ws.cell(3, self.GRUPPE_COL, "Gruppe")
        for tag in range(1, tage + 1):
            cell = ws.cell(3, self.DATA_START_COL + tag - 1, str(tag))
            cell.alignment = Alignment(horizontal='center')

    def _gruppiere_nach_ma(self, eintraege: list) -> dict:
        result = {}
        for e in eintraege:
            mid = e['mitarbeiter_id']
            if mid not in result:
                result[mid] = {
                    'nachname': e['nachname'],
                    'vorname':  e['vorname'],
                    'gruppe':   e['gruppe'] if 'gruppe' in e.keys() else '',
                    'eintraege': {},
                }
            result[mid]['eintraege'][e['datum']] = dict(e)
        return result

    def _monat_name(self, monat: int) -> str:
        monate = ['Januar','Februar','März','April','Mai','Juni',
                  'Juli','August','September','Oktober','November','Dezember']
        return monate[monat - 1]
```

---

## Anpassung des Parsers

Falls die reale Excel-Datei ein abweichendes Layout hat, müssen folgende
Konstanten in `DienstplanParser` angepasst werden:

| Konstante | Bedeutung | Standard |
|---|---|---|
| `NAME_COL_IDX` | Spaltenindex des Namens (0-basiert) | `0` |
| `GRUPPE_COL_IDX` | Spaltenindex der Gruppe | `1` |
| `DATA_START_COL` | Spaltenindex von Tag 1 | `2` |
| `HEADER_ROWS` | Anzahl Kopfzeilen zum Überspringen | `3` |
| `SKIP_ROW_KEYWORDS` | Schlüsselwörter für Nicht-Daten-Zeilen | siehe Code |

Diese Anpassung erfolgt **ohne Codeänderung** über Einstellungs-Dialog oder
direkt als Klassenkonstanten je nach Anforderung.
