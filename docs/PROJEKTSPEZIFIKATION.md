# Projektspezifikation: DienstplanEdit

## 1. Zweck der Anwendung

DienstplanEdit ist eine eigenständige Desktop-Anwendung (PySide6) für das
DRK Kreisverband Köln e.V., Standort Flughafen Köln/Bonn (PRM-Dienst).

Sie ersetzt die manuelle Pflege von Excel-Dienstplänen durch:
- Strukturierten Import bestehender Excel-Dienstpläne
- Datenbankgestützte Speicherung aller Dienstplandaten
- Vollständige, nachvollziehbare Änderungshistorie (Audit-Log)
- Komfortables Bearbeiten von Diensten und Mitarbeiterdaten in der GUI
- Export der bearbeiteten Dienstpläne als Excel-Dateien im Originalformat

---

## 2. Fachliche Anforderungen

### 2.1 Dienstplan-Import (Excel → DB)

- Benutzer wählt eine oder mehrere `.xlsx`-Dateien über einen Dateidialog aus
- Der Parser liest alle relevanten Felder (Datum, Mitarbeiter, Schichten, Kommentare)
- Vor dem Import: Vorschau der erkannten Daten in einer Tabelle
- Bei Konflikten (Datum bereits importiert) → Dialog: Überschreiben / Abbrechen / Zusammenführen
- Nach erfolgreichem Import: Erfolgsmeldung mit Anzahl importierter Datensätze

### 2.2 Dienstplan-Ansicht und Bearbeitung

- Monatsauswahl (Dropdown oder Pfeiltasten, analog Nesk3)
- Tabellarische Ansicht: Spalten = Tage des Monats, Zeilen = Mitarbeiter
- Zellen zeigen Schichtcode (z.B. `F`, `S`, `N`, `U`, `K`, `–`)
- Doppelklick auf Zelle → Inline-Bearbeitungsdialog
  - Schichtcode ändern
  - Kommentar/Bemerkung eintragen
  - Änderung speichern → sofort in DB + Audit-Eintrag
- Farbcodierung der Schichten (konfigurierbar in `cd.py`)
- Filterbar nach: Mitarbeiter-Gruppe, Beschäftigungsart, Suchbegriff

### 2.3 Mitarbeiterverwaltung

- Liste aller Mitarbeiter mit: Name, Vorname, Personalnummer, Gruppe, Beschäftigungsart, Aktiv/Inaktiv
- Aktionen: Neu anlegen / Bearbeiten / Deaktivieren (kein Löschen, nur soft-delete)
- Beim Deaktivieren: Mitarbeiter bleibt in historischen Dienstplänen sichtbar
- Zuordnung von Mitarbeitern zu Dienstplanmonaten: automatisch beim Import, manuell über Dialog

### 2.4 Audit-Log / Änderungshistorie

- **Jede** Änderung an Dienstplandaten wird protokolliert:
  - Zeitstempel (UTC)
  - Benutzer (Windows-Username via `os.getlogin()`)
  - Betroffener Datensatz (Mitarbeiter, Datum, Feld)
  - Alter Wert
  - Neuer Wert
  - Aktion (`IMPORT`, `EDIT`, `ADD_MA`, `REMOVE_MA`, `DELETE`)
- Audit-Ansicht: filterbar nach Zeitraum, Mitarbeiter, Aktion
- Export der Audit-Daten als CSV oder Excel

### 2.5 Dienstplan-Export (DB → Excel)

- Benutzer wählt Monat und Ausgabepfad
- Export erzeugt `.xlsx`-Datei im Format der Original-Dienstplandatei
- Zellenformatierung (Farben, Schriften) wird übernommen
- Optionaler Vergleichsmodus: Änderungen seit Import werden farblich hervorgehoben

### 2.6 Einstellungen

- Standard-Import-Pfad konfigurierbar
- Standard-Export-Pfad konfigurierbar
- DB-Pfad anzeigen (nicht änderbar in v1)
- Theme: Hell / Dunkel (analog Nesk3)

---

## 3. Technische Anforderungen

| Anforderung | Lösung |
|---|---|
| GUI-Framework | PySide6 |
| Datenbank | SQLite (sqlite3, stdlib) |
| Excel lesen | openpyxl |
| Excel schreiben | openpyxl |
| Python-Version | 3.11+ |
| Betriebssystem | Windows 10/11 |
| Deployment | Standalone-Ordner, kein Installer nötig |

### 3.1 Abhängigkeiten (`requirements.txt`)
```
PySide6>=6.6.0
openpyxl>=3.1.0
```

### 3.2 Datenbankpfad
```
data/dienstplan.db
```
(relativ zum Anwendungsverzeichnis, wird beim ersten Start automatisch erstellt)

### 3.3 Einstellungsdatei
```
data/settings.json
```
Gespeichert via `QSettings` oder als plain JSON.

---

## 4. Nicht-funktionale Anforderungen

- **Performance:** Laden eines Monats (30 MA × 31 Tage = ~930 Zellen) < 1 Sekunde
- **Fehlerbehandlung:** Alle Datenbankoperationen in try/except, Fehlermeldungen als QMessageBox
- **Datensicherheit:** SQLite-WAL-Modus für Robustheit gegen Absturz
- **Wiederherstellbarkeit:** Vor jedem Import wird ein DB-Backup unter `data/backups/` erstellt

---

## 5. Abgrenzung (nicht in v1)

- Keine Netzwerk-Synchronisation (kein Turso in v1 – kann später ergänzt werden)
- Keine Benutzerverwaltung / Login (Windows-Username reicht für Audit)
- Keine automatische Urlaubsberechnung
- Keine Integration mit Zeiterfassung (Nesk3 ZeitApp)
