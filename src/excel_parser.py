"""
Datei: src/excel_parser.py
Zweck: Liest DRK-Dienstplan-Excel-Dateien und gibt strukturierte Daten zurück.

Unterstützte Formate:
  1. Tagesplan (Nesk3-Format): Spalten NAME, DIENST, BEGINN, ENDE –
     ein Eintrag pro Mitarbeiter für einen einzigen Tag.
  2. Monatsplan (Rasterformat): Spalte A=Name, B=Gruppe,
     Spalten C–AG=Tag 1 bis Tag 31 des Monats.

Das Parse-Ergebnis hat immer dieselbe Struktur:
    {
      'jahr': 2026,
      'monat': 3,
      'bezeichnung': 'März 2026',
      'format': 'tagesplan' | 'monatsplan',
      'datum': '03.03.2026',          # nur bei Tagesplan
      'quelle_datei': '03.03.2026.xlsx',
      'mitarbeiter': [
          {
              'name_roh': 'Mustermann, Max',
              'nachname': 'Mustermann',
              'vorname':  'Max',
              'gruppe':   'T',         # Dienst-Kürzel oder Gruppe
              'eintraege': {
                  '2026-03-03': {
                      'code': 'T', 'beginn': '06:00', 'ende': '18:00',
                      'kommentar': '', 'ist_dispo': False, 'ist_krank': False
                  },
                  ...
              }
          },
          ...
      ],
      'fehler': [],
      'statistik': {
          'mitarbeiter_erkannt': N,
          'tage_im_monat': T,
          'betreuer_count': X,   # nur Tagesplan
          'dispo_count':    Y,   # nur Tagesplan
          'kranke_count':   Z,   # nur Tagesplan
      }
    }
"""

from __future__ import annotations
import os
import re
import shutil
import tempfile
import calendar
from collections import Counter
from pathlib import Path
from datetime import date, datetime, time
from typing import Optional

import openpyxl


# ── Tagesplan: bekannte Dienst-Kürzel ────────────────────────────────────────

_BETREUER_KATEGORIEN = frozenset({'T', 'T10', 'T8', 'N', 'N10', 'NF', 'FB1', 'FB2', 'FB'})
_DISPO_KATEGORIEN    = frozenset({'DT', 'DT3', 'DN', 'DN3', 'D'})
_STILLE_DIENSTE      = frozenset({'R', 'B1', 'B2'})   # still ignorieren


def _runde_auf_volle_stunde(zeit_str: Optional[str]) -> Optional[str]:
    """Rundet HH:MM auf die volle Stunde ab (Minutenanteil wird :00)."""
    if not zeit_str:
        return zeit_str
    teile = zeit_str.split(":")
    if len(teile) != 2:
        return zeit_str
    return f"{int(teile[0]):02d}:00"


class DienstplanParser:
    """
    Universeller Parser für DRK-Dienstplan-Excel-Dateien.
    Erkennt das Format automatisch anhand der Spaltenstruktur.
    """

    # Monatsplan: Zeilen, die keine Mitarbeiterdaten enthalten
    _SKIP_KEYWORDS = frozenset(
        {"summe", "gesamt", "dienstplan", "monat", "gruppe", "name"}
    )

    def parse(self, path: Path) -> dict:
        """Hauptmethode – gibt strukturiertes Ergebnis-Dict zurück."""
        path = Path(path)

        # Datei via temporäre Kopie öffnen (umgeht OneDrive-/Excel-Sperren)
        tmp_file = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tf:
                tmp_file = tf.name
            shutil.copy2(path, tmp_file)
            wb = openpyxl.load_workbook(tmp_file, data_only=True)
        except PermissionError:
            return self._fehler_result(
                path, f"Datei gesperrt (Excel geöffnet oder OneDrive synchronisiert): {path.name}"
            )
        except Exception as exc:
            return self._fehler_result(
                path, f"Excel-Datei konnte nicht geöffnet werden: {exc}"
            )
        finally:
            if tmp_file and os.path.exists(tmp_file):
                try:
                    os.remove(tmp_file)
                except OSError:
                    pass

        try:
            ws = wb.active
            fmt = self._detect_format(ws)
            if fmt == "tagesplan":
                return self._parse_tagesplan(ws, path)
            else:
                return self._parse_monatsplan(ws, path)
        finally:
            wb.close()

    # ── Format-Erkennung ─────────────────────────────────────────────────────

    def _detect_format(self, ws) -> str:
        """
        Sucht in den ersten 20 Zeilen nach einem Tagesplan-Header
        (mind. NAME + DIENST). Findet er keinen → Monatsplan.
        """
        for row_idx in range(1, min(21, ws.max_row + 1)):
            row_vals = [
                str(c.value).strip().upper() if c.value else ""
                for c in ws[row_idx]
            ]
            if "NAME" in row_vals and "DIENST" in row_vals:
                return "tagesplan"
        return "monatsplan"

    # ─────────────────────────────────────────────────────────────────────────
    # Tagesplan-Parser  (Nesk3-Format: NAME | DIENST | BEGINN | ENDE)
    # ─────────────────────────────────────────────────────────────────────────

    def _parse_tagesplan(self, ws, path: Path) -> dict:
        """Parst Tagesplan-Dateien im Nesk3-Format."""
        column_map = self._tp_find_columns(ws)
        if not column_map:
            return self._fehler_result(
                path, "Tagesplan: Header-Zeile nicht gefunden (NAME, DIENST)."
            )

        # Datum aus Dateiname oder Zellinhalten
        datum_str = self._tp_find_datum(ws, column_map)
        jahr, monat, tag = self._extract_ymd_from_date_str(datum_str, path.name)
        einzel_datum = f"{jahr:04d}-{monat:02d}-{tag:02d}"

        betreuer_liste: list[dict] = []
        dispo_liste:    list[dict] = []
        kranke_liste:   list[dict] = []
        aktueller_abschnitt = "betreuer"

        for row in ws.iter_rows(min_row=1, values_only=False):
            row_list = list(row)
            neuer_abschnitt = self._tp_detect_abschnitt(row_list, column_map)
            if neuer_abschnitt is not None:
                aktueller_abschnitt = neuer_abschnitt
                continue

            person = self._tp_parse_row(row_list, column_map)
            if not person:
                continue

            if aktueller_abschnitt == "dispo":
                person["ist_dispo"] = True

            if person["ist_krank"]:
                kranke_liste.append(person)
            elif person["ist_dispo"]:
                dispo_liste.append(person)
            else:
                betreuer_liste.append(person)

        # Doppelte Nachnamen → Initial anhängen
        alle_nachnamen = [
            p["nachname"] for p in betreuer_liste + dispo_liste + kranke_liste
        ]
        nachname_counts = Counter(alle_nachnamen)
        doppelte = {n for n, c in nachname_counts.items() if c > 1}
        for gruppe in (betreuer_liste, dispo_liste, kranke_liste):
            self._tp_generate_anzeigenamen(gruppe, doppelte)

        # In einheitliche mitarbeiter-Liste umwandeln
        mitarbeiter = []
        for person in betreuer_liste + dispo_liste + kranke_liste:
            code = "K" if person["ist_krank"] else (person.get("dienst_kategorie") or "")
            mitarbeiter.append({
                "name_roh":           person["vollname"],
                "nachname":           person["nachname"],
                "vorname":            person["vorname"],
                "gruppe":             code,
                "ist_hubwagenfahrer": person.get("ist_hubwagenfahrer", False),
                "eintraege": {
                    einzel_datum: {
                        "code":      code,
                        "beginn":    person.get("start_zeit") or "",
                        "ende":      person.get("end_zeit") or "",
                        "kommentar": "",
                        "ist_dispo": person.get("ist_dispo", False),
                        "ist_krank": person.get("ist_krank", False),
                    }
                },
            })

        bezeichnung = (
            f"{self._monat_name(monat, jahr)}"
            + (f" – {tag:02d}.{monat:02d}." if datum_str else "")
        )

        return {
            "jahr":         jahr,
            "monat":        monat,
            "bezeichnung":  bezeichnung,
            "format":       "tagesplan",
            "datum":        datum_str or f"{tag:02d}.{monat:02d}.{jahr:04d}",
            "quelle_datei": path.name,
            "mitarbeiter":  mitarbeiter,
            "fehler":       [],
            "statistik": {
                "mitarbeiter_erkannt": len(mitarbeiter),
                "tage_im_monat":       1,
                "betreuer_count":      len(betreuer_liste),
                "dispo_count":         len(dispo_liste),
                "kranke_count":        len(kranke_liste),
            },
        }

    def _tp_find_columns(self, ws) -> Optional[dict]:
        """Sucht die Header-Zeile mit NAME, DIENST, BEGINN, ENDE."""
        for row_idx in range(1, min(21, ws.max_row + 1)):
            row = list(ws[row_idx])
            name_idx = dienst_idx = beginn_idx = ende_idx = None
            for col_idx, cell in enumerate(row):
                v = str(cell.value or "").strip().upper()
                if v == "NAME":
                    name_idx = col_idx
                elif v == "DIENST":
                    dienst_idx = col_idx
                elif v == "BEGINN":
                    beginn_idx = col_idx
                elif v == "ENDE":
                    ende_idx = col_idx
            if name_idx is not None and dienst_idx is not None:
                return {
                    "name":       name_idx,
                    "dienst":     dienst_idx,
                    "beginn":     beginn_idx,
                    "ende":       ende_idx,
                    "header_row": row_idx,
                }
        return None

    def _tp_find_datum(self, ws, column_map: dict) -> Optional[str]:
        """Sucht in den Zeilen vor dem Header nach einem Datumswert."""
        header_row = column_map.get("header_row", 20)
        for row_idx in range(1, header_row):
            for cell in ws[row_idx]:
                val = cell.value
                if isinstance(val, datetime):
                    return val.strftime("%d.%m.%Y")
                if isinstance(val, str):
                    m = re.search(r"(\d{1,2}\.\d{1,2}\.\d{2,4})", val)
                    if m:
                        return m.group(1)
        return None

    def _tp_detect_abschnitt(self, row_list: list, column_map: dict) -> Optional[str]:
        """Erkennt Abschnitts-Trennzeilen (Betreuer / Dispo)."""
        cells = [c.value if hasattr(c, "value") else c for c in row_list]
        texte = [
            str(c).strip().lower()
            for c in cells
            if c is not None and isinstance(c, str) and str(c).strip()
        ]
        if not texte:
            return None

        # Wenn in der NAME-Spalte ein echter Name steht → keine Trennzeile
        name_idx = column_map.get("name")
        if name_idx is not None and name_idx < len(cells):
            v = cells[name_idx]
            if v and isinstance(v, str) and v.strip():
                return None

        for t in texte:
            if t.startswith("dispo"):
                return "dispo"
            if "stamm" in t or "betreuer" in t or "[stamm" in t:
                return "betreuer"
        return None

    def _tp_parse_row(self, row_list: list, column_map: dict) -> Optional[dict]:
        """Parst eine Datenzeile und gibt ein Person-Dict zurück."""
        cells = [c.value if hasattr(c, "value") else c for c in row_list]
        max_col = max(
            column_map["name"],
            column_map["dienst"],
            column_map.get("beginn") or 0,
            column_map.get("ende") or 0,
        )
        if len(cells) <= max_col:
            return None

        name_cell = cells[column_map["name"]]
        if not name_cell or not isinstance(name_cell, str):
            return None
        parsed_name = self._parse_name(name_cell)
        if not parsed_name:
            return None

        # Dienst-Kürzel
        raw_dienst = cells[column_map["dienst"]]
        dienst_text = str(raw_dienst).strip().upper() if raw_dienst else ""
        if dienst_text in _STILLE_DIENSTE:
            return None

        ist_krank = dienst_text in ("KRANK", "K")
        ist_dispo = dienst_text in _DISPO_KATEGORIEN
        dienst_kategorie = None if ist_krank else (dienst_text or None)

        # Zeiten
        start_zeit = end_zeit = None
        if column_map.get("beginn") is not None and len(cells) > column_map["beginn"]:
            start_zeit = self._tp_parse_time(cells[column_map["beginn"]])
        if column_map.get("ende") is not None and len(cells) > column_map["ende"]:
            end_zeit = self._tp_parse_time(cells[column_map["ende"]])
        # Dispo-Zeiten auf volle Stunde abrunden (wie Nesk3)
        if ist_dispo:
            start_zeit = _runde_auf_volle_stunde(start_zeit)
            end_zeit   = _runde_auf_volle_stunde(end_zeit)

        vorname  = parsed_name["vorname"]
        nachname = parsed_name["nachname"]

        # Zellfarbe prüfen: gelber Hintergrund auf Name- ODER Dienst-Zelle = Hubwagenfahrer
        name_cell_obj   = row_list[column_map["name"]]
        dienst_cell_obj = row_list[column_map["dienst"]]
        ist_hubwagenfahrer = (
            self._tp_check_cell_yellow(name_cell_obj)
            or self._tp_check_cell_yellow(dienst_cell_obj)
        )

        return {
            "vorname":            vorname,
            "nachname":           nachname,
            "vollname":           f"{vorname} {nachname}",
            "anzeigename":        nachname,
            "dienst_kategorie":   dienst_kategorie,
            "start_zeit":         start_zeit,
            "end_zeit":           end_zeit,
            "ist_dispo":          ist_dispo,
            "ist_krank":          ist_krank,
            "ist_hubwagenfahrer": ist_hubwagenfahrer,
        }

    def _tp_check_cell_yellow(self, cell_obj) -> bool:
        """
        Prüft ob eine Zelle einen gelben Hintergrund hat
        (Hubwagenfahrer-Kennzeichnung in Nesk3-Excel-Dateien).
        Gelb: RRGGBB-Wert mit R≥F0, G≥F0, B♉20x4F
        (z.B. FFFF00, FFFF2B, FFFFA0 gilt NICHT als gelb).
        """
        try:
            if not hasattr(cell_obj, "fill") or cell_obj.fill is None:
                return False
            fill = cell_obj.fill
            if fill.patternType not in ("solid", "solidFill"):
                return False
            fg = fill.fgColor
            if not hasattr(fg, "rgb") or not fg.rgb:
                return False
            color_hex = str(fg.rgb).upper()
            # Transparenz / weiß ignorieren
            if color_hex in ("00000000", "FFFFFFFF", "FF000000"):
                return False
            # Gelb: AARRGGBB (8 Stellen) oder RRGGBB (6 Stellen)
            if len(color_hex) == 8:
                rr_gg = color_hex[2:6]
                bb    = color_hex[6:8]
            elif len(color_hex) == 6:
                rr_gg = color_hex[0:4]
                bb    = color_hex[4:6]
            else:
                return False
            # Beide R- und G-Kanäle >= 0xF0, B-Kanal <= 0x4F
            return rr_gg == "FFFF" and int(bb, 16) <= 0x4F
        except Exception:
            return False

    def _tp_parse_time(self, value) -> Optional[str]:
        """Wandelt einen Excel-Zeitwert in einen 'HH:MM'-String um."""
        try:
            if isinstance(value, datetime):
                t = value.time()
            elif isinstance(value, time):
                t = value
            elif isinstance(value, (int, float)):
                from openpyxl.utils.datetime import from_excel
                converted = from_excel(value)
                t = converted if isinstance(converted, time) else None
                if t is None:
                    return None
            elif isinstance(value, str):
                value = value.strip()
                m = re.match(r"(\d{1,2}):(\d{2})", value)
                if m:
                    t = time(int(m.group(1)), int(m.group(2)))
                else:
                    return None
            else:
                return None
            return f"{t.hour:02d}:{t.minute:02d}"
        except Exception:
            return None

    def _tp_generate_anzeigenamen(self, personen: list, doppelte: set):
        """Hängt bei doppelten Nachnamen die ersten zwei Vorname-Buchstaben an."""
        for p in personen:
            nn = p["nachname"]
            vn = p["vorname"]
            if nn in doppelte or "-" in nn:
                kurz = (vn[0].upper() + vn[1].lower()) if len(vn) >= 2 else vn[:1].upper()
                p["anzeigename"] = f"{nn} {kurz}".strip()
            else:
                p["anzeigename"] = nn

    # ─────────────────────────────────────────────────────────────────────────
    # Monatsplan-Parser  (Raster-Format: Spalte A=Name, Spalten C–AG=Tage)
    # ─────────────────────────────────────────────────────────────────────────

    NAME_COL_IDX   = 0
    GRUPPE_COL_IDX = 1
    DATA_START_COL = 2

    def _parse_monatsplan(self, ws, path: Path) -> dict:
        """Parst Monatsplan-Dateien im Rasterformat."""
        jahr, monat = self._extract_ym_from_filename(path.name)
        tage_im_monat = calendar.monthrange(jahr, monat)[1]

        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return self._fehler_result(path, "Excel-Datei enthält keine Daten.")

        data_start_row = self._mp_find_data_start_row(rows)
        mitarbeiter = []

        for row in rows[data_start_row:]:
            if not row:
                continue
            name_roh = str(row[self.NAME_COL_IDX] or "").strip()
            if not name_roh or self._mp_is_skip_row(name_roh):
                continue

            parsed = self._parse_name(name_roh)
            nachname = parsed["nachname"] if parsed else name_roh
            vorname  = parsed["vorname"]  if parsed else ""
            gruppe = ""
            if len(row) > self.GRUPPE_COL_IDX:
                gruppe = str(row[self.GRUPPE_COL_IDX] or "").strip()

            eintraege: dict[str, dict] = {}
            for tag in range(1, tage_im_monat + 1):
                col_idx = self.DATA_START_COL + tag - 1
                cell_val = row[col_idx] if col_idx < len(row) else None
                code, beginn, ende = self._mp_parse_cell(cell_val)
                datum_str = f"{jahr:04d}-{monat:02d}-{tag:02d}"
                eintraege[datum_str] = {
                    "code": code, "beginn": beginn, "ende": ende, "kommentar": ""
                }

            if eintraege:
                mitarbeiter.append({
                    "name_roh": name_roh,
                    "nachname": nachname,
                    "vorname":  vorname,
                    "gruppe":   gruppe,
                    "eintraege": eintraege,
                })

        return {
            "jahr":         jahr,
            "monat":        monat,
            "bezeichnung":  self._monat_name(monat, jahr),
            "format":       "monatsplan",
            "datum":        None,
            "quelle_datei": path.name,
            "mitarbeiter":  mitarbeiter,
            "fehler":       [],
            "statistik": {
                "zeilen_gesamt":       len(rows),
                "mitarbeiter_erkannt": len(mitarbeiter),
                "tage_im_monat":       tage_im_monat,
            },
        }

    def _mp_find_data_start_row(self, rows: list) -> int:
        for i, row in enumerate(rows):
            if not row:
                continue
            cell0 = str(row[0] or "").strip().lower()
            if cell0 and not any(kw in cell0 for kw in self._SKIP_KEYWORDS):
                if i >= 1:
                    return i
        return 3

    def _mp_is_skip_row(self, name: str) -> bool:
        return any(kw in name.lower() for kw in self._SKIP_KEYWORDS)

    def _mp_parse_cell(self, cell_val) -> tuple[str, str, str]:
        if cell_val is None:
            return "", "", ""
        raw = str(cell_val).strip()
        if not raw or raw in ("–", "-"):
            return "–", "", ""

        lines = raw.split("\n")
        code = lines[0].strip().upper()
        beginn, ende = "", ""
        for line in lines[1:]:
            m = re.search(r"(\d{1,2}:\d{2})\s*[-–]\s*(\d{1,2}:\d{2})", line)
            if m:
                beginn, ende = m.group(1), m.group(2)
                break

        if re.match(r"^\d{1,2}:\d{2}", code):
            m = re.search(r"(\d{1,2}:\d{2})\s*[-–]\s*(\d{1,2}:\d{2})", code)
            if m:
                beginn, ende = m.group(1), m.group(2)
            return "", beginn, ende
        return code, beginn, ende

    # ── Gemeinsame Hilfsmethoden ─────────────────────────────────────────────

    def _parse_name(self, name_text: str) -> Optional[dict]:
        """Parst 'Nachname, Vorname' oder 'Vorname Nachname'."""
        name_text = name_text.strip()
        name_text = re.sub(r"[^\w\säöüÄÖÜß\-,]", "", name_text)
        if "," in name_text:
            parts = name_text.split(",", 1)
            nachname = parts[0].strip()
            vorname  = parts[1].strip().split()[0] if parts[1].strip() else ""
            if not vorname:
                return None
            return {"vorname": vorname, "nachname": nachname}
        parts = name_text.split()
        if len(parts) >= 2:
            return {"vorname": parts[0], "nachname": " ".join(parts[1:])}
        return None

    def _extract_ym_from_filename(self, filename: str) -> tuple[int, int]:
        """Extrahiert Jahr und Monat aus Dateinamen wie '03.03.2026.xlsx'."""
        m = re.search(r"\d{2}\.(\d{2})\.(\d{4})", filename)
        if m:
            return int(m.group(2)), int(m.group(1))
        today = date.today()
        return today.year, today.month

    def _extract_ymd_from_date_str(
        self, datum_str: Optional[str], filename: str
    ) -> tuple[int, int, int]:
        """Gibt (Jahr, Monat, Tag) aus 'DD.MM.YYYY' oder Dateinamen zurück."""
        if datum_str:
            m = re.match(r"(\d{1,2})\.(\d{1,2})\.(\d{2,4})", datum_str)
            if m:
                tag   = int(m.group(1))
                monat = int(m.group(2))
                jahr  = int(m.group(3))
                if jahr < 100:
                    jahr += 2000
                return jahr, monat, tag
        # Fallback: Dateiname wie '03.03.2026.xlsx'
        m2 = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", filename)
        if m2:
            return int(m2.group(3)), int(m2.group(2)), int(m2.group(1))
        today = date.today()
        return today.year, today.month, today.day

    def _monat_name(self, monat: int, jahr: int) -> str:
        monate = [
            "Januar", "Februar", "März", "April", "Mai", "Juni",
            "Juli", "August", "September", "Oktober", "November", "Dezember",
        ]
        return f"{monate[monat - 1]} {jahr}"

    def _fehler_result(self, path: Path, fehler: str) -> dict:
        today = date.today()
        return {
            "jahr": today.year, "monat": today.month,
            "bezeichnung": "", "format": "unbekannt",
            "datum": None, "quelle_datei": path.name,
            "mitarbeiter": [],
            "fehler": [fehler],
            "statistik": {},
        }
