# Datenbankschema: DienstplanEdit

Datenbank: SQLite, Datei: `data/dienstplan.db`
Zeichensatz: UTF-8 (SQLite-Standard)
WAL-Modus: `PRAGMA journal_mode=WAL;`

---

## Übersicht aller Tabellen

```
mitarbeiter          ← Stammdaten aller Mitarbeiter
schicht_codes        ← Konfiguration der Schichttypen (F, S, N, U, ...)
dienstplan_monate    ← Metadaten je importiertem Monat
dienstplan_eintraege ← Ein Eintrag = ein Mitarbeiter an einem Tag
changes              ← Vollständiger Audit-Log aller Änderungen
settings             ← Key-Value-Store für App-Einstellungen
```

---

## CREATE TABLE Statements

```sql
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

-- ──────────────────────────────────────────────
-- Mitarbeiter-Stammdaten
-- ──────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS mitarbeiter (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    personalnummer  TEXT    UNIQUE,          -- z.B. "MA-042"
    nachname        TEXT    NOT NULL,
    vorname         TEXT    NOT NULL,
    gruppe          TEXT,                    -- z.B. "PRM", "EHS", "Dispatch"
    beschaeftigung  TEXT,                    -- "Vollzeit", "Teilzeit", "Minijob", "Ehrenamt"
    eintritt        TEXT,                    -- ISO-Datum "YYYY-MM-DD"
    aktiv           INTEGER NOT NULL DEFAULT 1,  -- 1=aktiv, 0=deaktiviert
    notiz           TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ──────────────────────────────────────────────
-- Schichttypen-Konfiguration
-- ──────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS schicht_codes (
    code            TEXT    PRIMARY KEY,     -- "F", "S", "N", "U", "K", "–", "X"
    bezeichnung     TEXT    NOT NULL,        -- "Frühschicht", "Spätschicht", ...
    farbe_bg        TEXT    NOT NULL DEFAULT '#FFFFFF',  -- Hex-Farbe Hintergrund
    farbe_fg        TEXT    NOT NULL DEFAULT '#000000',  -- Hex-Farbe Schrift
    ist_dienst      INTEGER NOT NULL DEFAULT 1,  -- 1=Arbeitstag, 0=Abwesenheit/Frei
    sort_order      INTEGER NOT NULL DEFAULT 0
);

-- Standard-Schichtcodes einfügen (nur wenn noch nicht vorhanden)
INSERT OR IGNORE INTO schicht_codes (code, bezeichnung, farbe_bg, farbe_fg, ist_dienst, sort_order) VALUES
    ('F',  'Frühschicht',    '#DDEEFF', '#003366', 1, 1),
    ('S',  'Spätschicht',    '#FFEEDD', '#663300', 1, 2),
    ('N',  'Nachtschicht',   '#2C2C2C', '#FFFFFF', 1, 3),
    ('FN', 'Früh/Nacht',     '#CCE5FF', '#003366', 1, 4),
    ('SN', 'Spät/Nacht',     '#FFE5CC', '#663300', 1, 5),
    ('U',  'Urlaub',         '#CCFFCC', '#006600', 0, 6),
    ('K',  'Krank',          '#FFCCCC', '#660000', 0, 7),
    ('FE', 'Feiertag',       '#FFFFCC', '#666600', 0, 8),
    ('AZ', 'Ausgleichszeit', '#E5CCFF', '#330066', 0, 9),
    ('FB', 'Fortbildung',    '#FFE5FF', '#660066', 0, 10),
    ('–',  'Frei/kein Dienst','#F5F5F5','#999999', 0, 11),
    ('',   'Leer',           '#FFFFFF', '#000000', 0, 99);

-- ──────────────────────────────────────────────
-- Dienstplan-Monate (Metadaten je Import)
-- ──────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS dienstplan_monate (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    jahr            INTEGER NOT NULL,
    monat           INTEGER NOT NULL,        -- 1–12
    bezeichnung     TEXT,                    -- z.B. "März 2026"
    quelle_datei    TEXT,                    -- Original-Excel-Dateiname
    importiert_am   TEXT    NOT NULL DEFAULT (datetime('now')),
    importiert_von  TEXT,                    -- Windows-Username
    status          TEXT    NOT NULL DEFAULT 'aktiv',  -- 'aktiv', 'archiviert'
    notiz           TEXT,
    UNIQUE(jahr, monat)
);

-- ──────────────────────────────────────────────
-- Dienstplan-Einträge (ein Eintrag = MA + Tag)
-- ──────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS dienstplan_eintraege (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    monat_id        INTEGER NOT NULL REFERENCES dienstplan_monate(id) ON DELETE CASCADE,
    mitarbeiter_id  INTEGER NOT NULL REFERENCES mitarbeiter(id),
    datum           TEXT    NOT NULL,        -- ISO-Datum "YYYY-MM-DD"
    schicht_code    TEXT    NOT NULL DEFAULT '',
    beginn_zeit     TEXT,                    -- "06:00" – optional, aus Excel
    ende_zeit       TEXT,                    -- "14:00" – optional, aus Excel
    stunden         REAL,                    -- berechnete Stunden – optional
    kommentar       TEXT,                    -- freie Bemerkung
    ist_geaendert   INTEGER NOT NULL DEFAULT 0,  -- 1 = nach Import verändert
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(monat_id, mitarbeiter_id, datum)
);

-- Index für schnelle Monatsabfragen
CREATE INDEX IF NOT EXISTS idx_eintraege_monat
    ON dienstplan_eintraege(monat_id, datum);

CREATE INDEX IF NOT EXISTS idx_eintraege_mitarbeiter
    ON dienstplan_eintraege(mitarbeiter_id);

-- ──────────────────────────────────────────────
-- Audit-Log / Änderungshistorie
-- ──────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS changes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    zeitstempel     TEXT    NOT NULL DEFAULT (datetime('now')),
    benutzer        TEXT    NOT NULL,        -- os.getlogin()
    aktion          TEXT    NOT NULL,        -- 'IMPORT', 'EDIT', 'ADD_MA',
                                             -- 'REMOVE_MA', 'DEACTIVATE_MA',
                                             -- 'DELETE', 'EXPORT', 'SETTINGS'
    tabelle         TEXT,                    -- betroffene Tabelle
    datensatz_id    INTEGER,                 -- PK des betroffenen Datensatzes
    feld            TEXT,                    -- betroffenes Feld (bei EDIT)
    alter_wert      TEXT,                    -- Wert vor der Änderung
    neuer_wert      TEXT,                    -- Wert nach der Änderung
    kontext         TEXT,                    -- JSON mit Zusatzinfos (MA-Name, Datum, ...)
    beschreibung    TEXT                     -- menschenlesbare Zusammenfassung
);

-- Index für Audit-Abfragen
CREATE INDEX IF NOT EXISTS idx_changes_zeitstempel
    ON changes(zeitstempel DESC);

CREATE INDEX IF NOT EXISTS idx_changes_aktion
    ON changes(aktion);

-- ──────────────────────────────────────────────
-- App-Einstellungen (Key-Value)
-- ──────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS settings (
    schluessel      TEXT    PRIMARY KEY,
    wert            TEXT,
    beschreibung    TEXT,
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

INSERT OR IGNORE INTO settings (schluessel, wert, beschreibung) VALUES
    ('import_pfad',  '',    'Standard-Importpfad für Excel-Dateien'),
    ('export_pfad',  '',    'Standard-Exportpfad für Excel-Dateien'),
    ('theme',        'hell','UI-Theme: hell oder dunkel'),
    ('db_version',   '1',   'Datenbankschema-Version');
```

---

## Python-Hilfsfunktionen (database.py)

```python
# Muster für alle DB-Funktionen in database.py
# Immer context-manager verwenden, nie Verbindung offen lassen

import sqlite3
import os
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "dienstplan.db"

def get_connection() -> sqlite3.Connection:
    """Gibt eine neue SQLite-Verbindung mit Row-Factory zurück."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def log_change(conn: sqlite3.Connection, aktion: str, tabelle: str = None,
               datensatz_id: int = None, feld: str = None,
               alter_wert: str = None, neuer_wert: str = None,
               kontext: str = None, beschreibung: str = None) -> None:
    """Schreibt einen Eintrag in den Audit-Log. Immer aufrufen bei Datenänderungen."""
    import os, json
    benutzer = os.getlogin()
    conn.execute("""
        INSERT INTO changes
            (benutzer, aktion, tabelle, datensatz_id, feld,
             alter_wert, neuer_wert, kontext, beschreibung)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (benutzer, aktion, tabelle, datensatz_id, feld,
          alter_wert, neuer_wert, kontext, beschreibung))

# Beispiel-CRUD-Funktion
def get_mitarbeiter_alle(nur_aktive: bool = True) -> list[sqlite3.Row]:
    with get_connection() as conn:
        if nur_aktive:
            return conn.execute(
                "SELECT * FROM mitarbeiter WHERE aktiv=1 ORDER BY nachname, vorname"
            ).fetchall()
        return conn.execute(
            "SELECT * FROM mitarbeiter ORDER BY nachname, vorname"
        ).fetchall()

def get_dienstplan_monat(jahr: int, monat: int) -> list[sqlite3.Row]:
    """Alle Einträge eines Monats mit Mitarbeiterdaten als JOIN."""
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                de.*,
                m.nachname, m.vorname, m.personalnummer, m.gruppe,
                dm.bezeichnung AS monat_bezeichnung
            FROM dienstplan_eintraege de
            JOIN mitarbeiter m ON de.mitarbeiter_id = m.id
            JOIN dienstplan_monate dm ON de.monat_id = dm.id
            WHERE dm.jahr = ? AND dm.monat = ?
            ORDER BY m.nachname, m.vorname, de.datum
        """, (jahr, monat)).fetchall()
```

---

## Datenbankversionen / Migrationen

Bei zukünftigen Schema-Änderungen: `db_version` in `settings` hochzählen
und Migrationscode in `database.py → run_migrations()` ergänzen.

```python
def run_migrations(conn: sqlite3.Connection) -> None:
    """Führt ausstehende DB-Migrationen aus."""
    row = conn.execute("SELECT wert FROM settings WHERE schluessel='db_version'").fetchone()
    version = int(row['wert']) if row else 1

    if version < 2:
        # Zukünftige Migration hier
        conn.execute("UPDATE settings SET wert='2' WHERE schluessel='db_version'")
    conn.commit()
```
