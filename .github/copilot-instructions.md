# GitHub Copilot – Workspace Instructions: DienstplanEdit

Diese Datei wird von GitHub Copilot in VS Code automatisch als Kontext geladen.
Lies sie vollständig, bevor du Code generierst.

---

## Projektname
**DienstplanEdit** – Standalone PySide6-Anwendung zur Verwaltung, Bearbeitung und
Versionierung von DRK-Dienstplänen (Excel-Import / SQLite-Datenbank / Excel-Export).

## Vorbildprojekt
Das Projekt orientiert sich **vollständig** an Stil, Architektur und Designsprache von
**Nesk3** (PySide6-Desktop-App, DRK Kreisverband Köln e.V.).
Referenzpfad auf dem Entwicklungsrechner:
```
C:\Daten\Nesk3 21.05\Nesk3
```
Excel-Beispieldatei:
```
C:\Daten\Nesk3 21.05\bei excel\03.03.2026.xlsx
```

---

## Pflichtregeln für jede Codegenerierung

1. **Sprache:** UI-Texte immer auf **Deutsch**. Code-Kommentare auf Deutsch.
   Variablen/Funktionen auf Englisch (snake_case).
2. **Framework:** ausschließlich **PySide6** – kein PyQt5, kein Tkinter.
3. **Datenbank:** **SQLite** via `sqlite3` (stdlib). Kein ORM.
4. **Excel:** ausschließlich **openpyxl** – kein pandas, kein xlrd.
5. **Stil:** Nesk3 Corporate Design – siehe `docs/UI_KOMPONENTEN.md`.
6. **Audit:** jede Änderung an Dienstplandaten **muss** in `changes`-Tabelle protokolliert werden.
7. **Kein globaler State** – Daten immer über Datenbankabfragen laden, nie in Modulvariablen cachen.
8. **Modulstruktur:** eine Datei = ein Funktionsbereich (siehe Architektur unten).

---

## Verzeichnisstruktur

```
DienstplanEdit/
├── .github/
│   └── copilot-instructions.md      ← diese Datei
├── docs/
│   ├── PROJEKTSPEZIFIKATION.md
│   ├── DATENBANKSCHEMA.md
│   ├── EXCEL_FORMAT.md
│   └── UI_KOMPONENTEN.md
├── src/
│   ├── main.py                      ← Einstiegspunkt, QApplication
│   ├── main_window.py               ← QMainWindow, Sidebar-Navigation
│   ├── cd.py                        ← Corporate Design (Farben, Fonts, StyleSheets)
│   ├── database.py                  ← DB-Initialisierung, alle SQL-Hilfsfunktionen
│   ├── excel_parser.py              ← Excel → Python-Datenstrukturen
│   ├── excel_exporter.py            ← Python-Datenstrukturen → Excel
│   ├── dienstplan_view.py           ← Haupt-GUI: Tabelle, Filter, Monatsauswahl
│   ├── mitarbeiter_dialog.py        ← Dialog: MA anlegen / bearbeiten / löschen
│   ├── import_dialog.py             ← Dialog: Excel importieren
│   ├── export_dialog.py             ← Dialog: Excel exportieren
│   ├── audit_view.py                ← Änderungshistorie anzeigen
│   └── settings.py                  ← App-Einstellungen (Pfade, DB-Pfad)
├── resources/
│   └── drk_logo.png
├── data/
│   └── dienstplan.db                ← SQLite-Datenbankdatei (wird erzeugt)
└── requirements.txt
```

---

## Schnellreferenz: Wichtigste Klassen

| Datei | Hauptklasse | Zweck |
|---|---|---|
| `main.py` | – | QApplication starten, DB init, MainWindow zeigen |
| `main_window.py` | `MainWindow(QMainWindow)` | Sidebar + StackedWidget |
| `cd.py` | `CD` | Alle Farben, StyleSheets als Klassenvariablen |
| `database.py` | `Database` | `get_connection()`, alle CRUD-Funktionen |
| `excel_parser.py` | `DienstplanParser` | `parse(path) → dict` |
| `excel_exporter.py` | `DienstplanExporter` | `export(data, path)` |
| `dienstplan_view.py` | `DienstplanView(QWidget)` | Hauptansicht |
| `mitarbeiter_dialog.py` | `MitarbeiterDialog(QDialog)` | CRUD-Dialog |
| `audit_view.py` | `AuditView(QWidget)` | Änderungslog-Tabelle |

---

## Weitere Spezifikationen
- `docs/PROJEKTSPEZIFIKATION.md` – fachliche Anforderungen
- `docs/DATENBANKSCHEMA.md` – vollständiges DB-Schema mit CREATE TABLE
- `docs/EXCEL_FORMAT.md` – Aufbau der Excel-Dienstplandateien
- `docs/UI_KOMPONENTEN.md` – Farben, StyleSheets, Widget-Muster aus Nesk3
