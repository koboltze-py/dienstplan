"""
Datei: src/database.py
Zweck: Datenbankinitialisierung, Verbindung und alle CRUD-Funktionen.
       SQLite via sqlite3 (stdlib). Kein ORM.
"""

from __future__ import annotations
import sqlite3
import json
import os
import shutil
import calendar as _cal
from pathlib import Path
from datetime import datetime

# Datenbankpfad (relativ zum src-Verzeichnis -> project root / data)
DB_PATH = Path(__file__).parent.parent / "data" / "dienstplan.db"
BACKUP_DIR = Path(__file__).parent.parent / "data" / "backups"

# ──────────────────────────────────────────────────────────────────────────────
# Verbindung
# ──────────────────────────────────────────────────────────────────────────────

def get_connection() -> sqlite3.Connection:
    """Gibt eine neue SQLite-Verbindung mit Row-Factory zurück."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


# ──────────────────────────────────────────────────────────────────────────────
# Initialisierung
# ──────────────────────────────────────────────────────────────────────────────

_SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS mitarbeiter (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    personalnummer      TEXT    UNIQUE,
    nachname            TEXT    NOT NULL,
    vorname             TEXT    NOT NULL,
    gruppe              TEXT,
    beschaeftigung      TEXT,
    eintritt            TEXT,
    aktiv               INTEGER NOT NULL DEFAULT 1,
    notiz               TEXT,
    ist_hubwagenfahrer  INTEGER NOT NULL DEFAULT 0,
    created_at          TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at          TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS schicht_codes (
    code            TEXT    PRIMARY KEY,
    bezeichnung     TEXT    NOT NULL,
    farbe_bg        TEXT    NOT NULL DEFAULT '#FFFFFF',
    farbe_fg        TEXT    NOT NULL DEFAULT '#000000',
    ist_dienst      INTEGER NOT NULL DEFAULT 1,
    sort_order      INTEGER NOT NULL DEFAULT 0
);

INSERT OR IGNORE INTO schicht_codes
    (code, bezeichnung, farbe_bg, farbe_fg, ist_dienst, sort_order) VALUES
    ('F',   'Frühschicht',          '#DDEEFF', '#003366', 1,  1),
    ('S',   'Spätschicht',          '#FFEEDD', '#663300', 1,  2),
    ('N',   'Nachtschicht',         '#2C2C2C', '#FFFFFF', 1,  3),
    ('FN',  'Früh/Nacht',           '#CCE5FF', '#003366', 1,  4),
    ('SN',  'Spät/Nacht',           '#FFE5CC', '#663300', 1,  5),
    ('U',   'Urlaub',               '#CCFFCC', '#006600', 0,  6),
    ('K',   'Krank',                '#FFCCCC', '#660000', 0,  7),
    ('FE',  'Feiertag',             '#FFFFCC', '#666600', 0,  8),
    ('AZ',  'Ausgleichszeit',       '#E5CCFF', '#330066', 0,  9),
    ('FB',  'Fortbildung',          '#FFE5FF', '#660066', 0, 10),
    ('–',   'Frei/kein Dienst',     '#F5F5F5', '#999999', 0, 11),
    ('',    'Leer',                 '#FFFFFF', '#000000', 0, 99),
    ('T',   'Tagdienst Betreuer',   '#DDEEFF', '#003366', 1, 20),
    ('T10', 'Tagdienst 10h',        '#CCE8FF', '#003366', 1, 21),
    ('T8',  'Tagdienst 8h',         '#BFE0FF', '#003366', 1, 22),
    ('NF',  'Nachtdienst Früh',     '#3A3A5C', '#FFFFFF', 1, 23),
    ('N10', 'Nachtdienst 10h',      '#2A2A4A', '#FFFFFF', 1, 24),
    ('DT',  'Dispo Tag',            '#FFF0CC', '#664400', 1, 25),
    ('DT3', 'Dispo Tag (3. Kraft)', '#FFE8B3', '#664400', 1, 26),
    ('DN',  'Dispo Nacht',          '#3A3A2A', '#FFD700', 1, 27),
    ('DN3', 'Dispo Nacht (3. Kraft)','#2A2A1A', '#FFD700', 1, 28),
    ('D',   'Dispo allgemein',      '#FFF5E0', '#664400', 1, 29),
    ('FB1', 'Fortbildung 1',        '#FFE5FF', '#660066', 0, 30),
    ('FB2', 'Fortbildung 2',        '#FFD5FF', '#660066', 0, 31);

CREATE TABLE IF NOT EXISTS dienstplan_monate (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    jahr            INTEGER NOT NULL,
    monat           INTEGER NOT NULL,
    bezeichnung     TEXT,
    quelle_datei    TEXT,
    importiert_am   TEXT    NOT NULL DEFAULT (datetime('now')),
    importiert_von  TEXT,
    status          TEXT    NOT NULL DEFAULT 'aktiv',
    notiz           TEXT,
    UNIQUE(jahr, monat)
);

CREATE TABLE IF NOT EXISTS dienstplan_eintraege (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    monat_id        INTEGER NOT NULL REFERENCES dienstplan_monate(id) ON DELETE CASCADE,
    mitarbeiter_id  INTEGER NOT NULL REFERENCES mitarbeiter(id),
    datum           TEXT    NOT NULL,
    schicht_code    TEXT    NOT NULL DEFAULT '',
    beginn_zeit     TEXT,
    ende_zeit       TEXT,
    stunden         REAL,
    kommentar       TEXT,
    ist_geaendert   INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(monat_id, mitarbeiter_id, datum)
);

CREATE INDEX IF NOT EXISTS idx_eintraege_monat
    ON dienstplan_eintraege(monat_id, datum);

CREATE INDEX IF NOT EXISTS idx_eintraege_mitarbeiter
    ON dienstplan_eintraege(mitarbeiter_id);

CREATE TABLE IF NOT EXISTS changes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    zeitstempel     TEXT    NOT NULL DEFAULT (datetime('now')),
    benutzer        TEXT    NOT NULL,
    aktion          TEXT    NOT NULL,
    tabelle         TEXT,
    datensatz_id    INTEGER,
    feld            TEXT,
    alter_wert      TEXT,
    neuer_wert      TEXT,
    kontext         TEXT,
    beschreibung    TEXT
);

CREATE INDEX IF NOT EXISTS idx_changes_zeitstempel
    ON changes(zeitstempel DESC);

CREATE INDEX IF NOT EXISTS idx_changes_aktion
    ON changes(aktion);

CREATE TABLE IF NOT EXISTS settings (
    schluessel      TEXT    PRIMARY KEY,
    wert            TEXT,
    beschreibung    TEXT,
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

INSERT OR IGNORE INTO settings (schluessel, wert, beschreibung) VALUES
    ('import_pfad',  '', 'Standard-Importpfad für Excel-Dateien'),
    ('export_pfad',  '', 'Standard-Exportpfad für Excel-Dateien'),
    ('theme',        'hell', 'UI-Theme: hell oder dunkel'),
    ('db_version',   '1', 'Datenbankschema-Version');
"""


def init_db() -> None:
    """Erstellt die Datenbank und alle Tabellen, falls noch nicht vorhanden."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.executescript(_SCHEMA_SQL)
        run_migrations(conn)
        conn.commit()


def run_migrations(conn: sqlite3.Connection) -> None:
    """Führt ausstehende DB-Migrationen aus."""
    # Migration: ist_hubwagenfahrer-Spalte ergänzen (falls DB älter)
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(mitarbeiter)").fetchall()]
        if "ist_hubwagenfahrer" not in cols:
            conn.execute(
                "ALTER TABLE mitarbeiter ADD COLUMN "
                "ist_hubwagenfahrer INTEGER NOT NULL DEFAULT 0"
            )
    except Exception:
        pass

    # Migration: geaendert_von-Spalte in dienstplan_eintraege
    try:
        cols_e = [r[1] for r in conn.execute("PRAGMA table_info(dienstplan_eintraege)").fetchall()]
        if "geaendert_von" not in cols_e:
            conn.execute(
                "ALTER TABLE dienstplan_eintraege ADD COLUMN geaendert_von TEXT"
            )
    except Exception:
        pass

    # Migration: grund-Spalte in changes
    try:
        cols_c = [r[1] for r in conn.execute("PRAGMA table_info(changes)").fetchall()]
        if "grund" not in cols_c:
            conn.execute("ALTER TABLE changes ADD COLUMN grund TEXT")
    except Exception:
        pass

    # Migration: ist_entfernt-Spalte in dienstplan_eintraege
    try:
        cols_e2 = [r[1] for r in conn.execute("PRAGMA table_info(dienstplan_eintraege)").fetchall()]
        if "ist_entfernt" not in cols_e2:
            conn.execute(
                "ALTER TABLE dienstplan_eintraege ADD COLUMN ist_entfernt INTEGER NOT NULL DEFAULT 0"
            )
    except Exception:
        pass

    try:
        row = conn.execute(
            "SELECT wert FROM settings WHERE schluessel='db_version'"
        ).fetchone()
        version = int(row["wert"]) if row else 1
        _ = version
    except Exception:
        pass


def backup_db() -> Path:
    """Erstellt ein Backup der Datenbank vor einem Import. Gibt Backup-Pfad zurück."""
    if not DB_PATH.exists():
        return None
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"dienstplan_backup_{ts}.db"
    shutil.copy2(str(DB_PATH), str(backup_path))
    return backup_path


# ──────────────────────────────────────────────────────────────────────────────
# Audit-Log
# ──────────────────────────────────────────────────────────────────────────────

def log_change(
    conn: sqlite3.Connection,
    aktion: str,
    tabelle: str = None,
    datensatz_id: int = None,
    feld: str = None,
    alter_wert: str = None,
    neuer_wert: str = None,
    kontext: dict = None,
    beschreibung: str = None,
    grund: str = None,
) -> None:
    """Schreibt einen Eintrag in den Audit-Log. Immer aufrufen bei Datenänderungen."""
    try:
        benutzer = os.getlogin()
    except Exception:
        benutzer = os.environ.get("USERNAME", "unbekannt")
    kontext_str = json.dumps(kontext, ensure_ascii=False) if kontext else None
    conn.execute(
        """
        INSERT INTO changes
            (benutzer, aktion, tabelle, datensatz_id, feld,
             alter_wert, neuer_wert, kontext, beschreibung, grund)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (benutzer, aktion, tabelle, datensatz_id, feld,
         alter_wert, neuer_wert, kontext_str, beschreibung, grund or None),
    )


# ──────────────────────────────────────────────────────────────────────────────
# Schicht-Codes
# ──────────────────────────────────────────────────────────────────────────────

def get_schicht_codes() -> list[sqlite3.Row]:
    """Gibt alle Schichttypen geordnet zurück."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM schicht_codes ORDER BY sort_order, code"
        ).fetchall()


def get_schicht_codes_dict() -> dict:
    """Gibt Schichtcodes als dict {code: {'farbe_bg':..., 'farbe_fg':..., ...}} zurück."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM schicht_codes ORDER BY sort_order"
        ).fetchall()
    return {r["code"]: dict(r) for r in rows}


# ──────────────────────────────────────────────────────────────────────────────
# Mitarbeiter
# ──────────────────────────────────────────────────────────────────────────────

def get_mitarbeiter_alle(nur_aktive: bool = True) -> list[sqlite3.Row]:
    """Gibt alle (aktiven) Mitarbeiter zurück."""
    with get_connection() as conn:
        if nur_aktive:
            return conn.execute(
                "SELECT * FROM mitarbeiter WHERE aktiv=1 ORDER BY nachname, vorname"
            ).fetchall()
        return conn.execute(
            "SELECT * FROM mitarbeiter ORDER BY nachname, vorname"
        ).fetchall()


def get_mitarbeiter_by_id(ma_id: int) -> sqlite3.Row | None:
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM mitarbeiter WHERE id=?", (ma_id,)
        ).fetchone()


def get_mitarbeiter_by_name(nachname: str, vorname: str) -> sqlite3.Row | None:
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM mitarbeiter WHERE nachname=? AND vorname=?",
            (nachname, vorname),
        ).fetchone()


def suche_mitarbeiter(suchtext: str) -> list[sqlite3.Row]:
    """Sucht aktive Mitarbeiter nach Vor- oder Nachname (LIKE-Suche)."""
    with get_connection() as conn:
        t = f"%{suchtext.strip()}%"
        return conn.execute(
            """
            SELECT * FROM mitarbeiter
            WHERE aktiv = 1
              AND (nachname LIKE ? OR vorname LIKE ?
                   OR (nachname || ' ' || vorname) LIKE ?
                   OR (vorname  || ' ' || nachname) LIKE ?)
            ORDER BY nachname, vorname
            """,
            (t, t, t, t),
        ).fetchall()


def insert_mitarbeiter(
    nachname: str,
    vorname: str,
    personalnummer: str = None,
    gruppe: str = None,
    beschaeftigung: str = None,
    eintritt: str = None,
    notiz: str = None,
) -> int:
    """Legt einen neuen Mitarbeiter an. Gibt neue ID zurück."""
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO mitarbeiter
                (personalnummer, nachname, vorname, gruppe, beschaeftigung, eintritt, notiz)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (personalnummer, nachname, vorname, gruppe, beschaeftigung, eintritt, notiz),
        )
        new_id = cur.lastrowid
        log_change(
            conn, "ADD_MA", "mitarbeiter", new_id,
            beschreibung=f"Neuer Mitarbeiter: {nachname} {vorname}",
        )
        conn.commit()
    return new_id


def update_mitarbeiter(
    ma_id: int,
    nachname: str,
    vorname: str,
    personalnummer: str = None,
    gruppe: str = None,
    beschaeftigung: str = None,
    eintritt: str = None,
    notiz: str = None,
) -> None:
    with get_connection() as conn:
        alt = conn.execute(
            "SELECT * FROM mitarbeiter WHERE id=?", (ma_id,)
        ).fetchone()
        conn.execute(
            """
            UPDATE mitarbeiter SET
                personalnummer=?, nachname=?, vorname=?,
                gruppe=?, beschaeftigung=?, eintritt=?, notiz=?,
                updated_at=datetime('now')
            WHERE id=?
            """,
            (personalnummer, nachname, vorname, gruppe, beschaeftigung, eintritt, notiz, ma_id),
        )
        log_change(
            conn, "EDIT", "mitarbeiter", ma_id,
            beschreibung=f"Mitarbeiter geändert: {nachname} {vorname}",
            kontext={"alt": dict(alt) if alt else None},
        )
        conn.commit()


def deactivate_mitarbeiter(ma_id: int) -> None:
    """Soft-Delete: Mitarbeiter deaktivieren (nicht löschen)."""
    with get_connection() as conn:
        ma = conn.execute(
            "SELECT nachname, vorname FROM mitarbeiter WHERE id=?", (ma_id,)
        ).fetchone()
        conn.execute(
            "UPDATE mitarbeiter SET aktiv=0, updated_at=datetime('now') WHERE id=?",
            (ma_id,),
        )
        name = f"{ma['nachname']} {ma['vorname']}" if ma else str(ma_id)
        log_change(
            conn, "DEACTIVATE_MA", "mitarbeiter", ma_id,
            beschreibung=f"Mitarbeiter deaktiviert: {name}",
        )
        conn.commit()


def reactivate_mitarbeiter(ma_id: int) -> None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE mitarbeiter SET aktiv=1, updated_at=datetime('now') WHERE id=?",
            (ma_id,),
        )
        conn.commit()


def set_hubwagenfahrer(ma_id: int, wert: bool) -> None:
    """Setzt das Hubwagenfahrer-Flag eines Mitarbeiters (True = Hubwagenfahrer)."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE mitarbeiter SET ist_hubwagenfahrer=?, updated_at=datetime('now') WHERE id=?",
            (1 if wert else 0, ma_id),
        )
        conn.commit()


# ──────────────────────────────────────────────────────────────────────────────
# Dienstplan-Monate
# ──────────────────────────────────────────────────────────────────────────────

def get_alle_monate() -> list[sqlite3.Row]:
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM dienstplan_monate ORDER BY jahr DESC, monat DESC"
        ).fetchall()


def get_monat(jahr: int, monat: int) -> sqlite3.Row | None:
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM dienstplan_monate WHERE jahr=? AND monat=?",
            (jahr, monat),
        ).fetchone()


def get_oder_erstelle_monat(
    jahr: int,
    monat: int,
    bezeichnung: str = None,
    quelle_datei: str = None,
) -> int:
    """Gibt monat_id zurück (existierend oder neu angelegt)."""
    try:
        benutzer = os.getlogin()
    except Exception:
        benutzer = os.environ.get("USERNAME", "unbekannt")
    monate_de = [
        "Januar","Februar","März","April","Mai","Juni",
        "Juli","August","September","Oktober","November","Dezember",
    ]
    bez = bezeichnung or f"{monate_de[monat - 1]} {jahr}"
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id FROM dienstplan_monate WHERE jahr=? AND monat=?",
            (jahr, monat),
        ).fetchone()
        if row:
            return row["id"]
        cur = conn.execute(
            """
            INSERT INTO dienstplan_monate
                (jahr, monat, bezeichnung, quelle_datei, importiert_von)
            VALUES (?, ?, ?, ?, ?)
            """,
            (jahr, monat, bez, quelle_datei, benutzer),
        )
        conn.commit()
        return cur.lastrowid


def update_monat_quelle(monat_id: int, quelle_datei: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE dienstplan_monate SET quelle_datei=? WHERE id=?",
            (quelle_datei, monat_id),
        )
        conn.commit()


# ──────────────────────────────────────────────────────────────────────────────
# Dienstplan-Einträge
# ──────────────────────────────────────────────────────────────────────────────

def get_dienstplan_monat(jahr: int, monat: int) -> list[sqlite3.Row]:
    """Alle Einträge eines Monats mit Mitarbeiterdaten als JOIN."""
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT
                de.*,
                m.nachname, m.vorname, m.personalnummer,
                m.gruppe, m.beschaeftigung,
                dm.bezeichnung AS monat_bezeichnung
            FROM dienstplan_eintraege de
            JOIN mitarbeiter m ON de.mitarbeiter_id = m.id
            JOIN dienstplan_monate dm ON de.monat_id = dm.id
            WHERE dm.jahr = ? AND dm.monat = ?
            ORDER BY m.nachname, m.vorname, de.datum
            """,
            (jahr, monat),
        ).fetchall()


def get_dienstplan_tag(datum: str) -> list[sqlite3.Row]:
    """
    Alle Einträge eines bestimmten Tages (YYYY-MM-DD) mit Mitarbeiterdaten.
    Sortierung: schicht_code, nachname.
    """
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT
                de.id, de.monat_id, de.mitarbeiter_id, de.datum,
                de.schicht_code, de.beginn_zeit, de.ende_zeit,
                de.stunden, de.kommentar, de.ist_geaendert, de.geaendert_von,
                de.ist_entfernt,
                m.nachname, m.vorname, m.gruppe, m.beschaeftigung,
                m.ist_hubwagenfahrer, m.aktiv
            FROM dienstplan_eintraege de
            JOIN mitarbeiter m ON de.mitarbeiter_id = m.id
            WHERE de.datum = ?
            ORDER BY de.schicht_code, m.nachname, m.vorname
            """,
            (datum,),
        ).fetchall()


def get_alle_dienstplan_daten() -> list[str]:
    """Gibt alle Daten zurück, für die Einträge in der DB existieren (YYYY-MM-DD)."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT datum FROM dienstplan_eintraege ORDER BY datum"
        ).fetchall()
    return [r["datum"] for r in rows]


def update_tagesplan_eintrag(
    eintrag_id: int,
    neuer_dienst: str,
    neue_beginn: str,
    neue_ende: str,
    geaendert_von: str = "",
    grund: str = "",
) -> None:
    """Ändert Dienst-Code, Beginn- und Ende-Zeit eines Tagesplan-Eintrags + Audit-Log."""
    try:
        sys_benutzer = os.getlogin()
    except Exception:
        sys_benutzer = os.environ.get("USERNAME", "unbekannt")
    benutzer = geaendert_von.strip() or sys_benutzer
    with get_connection() as conn:
        alt = conn.execute(
            """
            SELECT de.*, m.nachname, m.vorname
            FROM dienstplan_eintraege de
            JOIN mitarbeiter m ON de.mitarbeiter_id = m.id
            WHERE de.id = ?
            """,
            (eintrag_id,),
        ).fetchone()

        conn.execute(
            """
            UPDATE dienstplan_eintraege SET
                schicht_code  = ?,
                beginn_zeit   = ?,
                ende_zeit     = ?,
                ist_geaendert = 1,
                geaendert_von = ?,
                updated_at    = datetime('now')
            WHERE id = ?
            """,
            (neuer_dienst, neue_beginn, neue_ende, benutzer, eintrag_id),
        )

        if alt:
            kontext = {
                "mitarbeiter": f"{alt['nachname']} {alt['vorname']}",
                "datum": alt["datum"],
            }
            beschreibung = (
                f"{alt['nachname']} {alt['vorname']} am {alt['datum']}: "
                f"{alt['schicht_code']} {alt['beginn_zeit'] or ''}–{alt['ende_zeit'] or ''}"
                f" → {neuer_dienst} {neue_beginn}–{neue_ende}"
            )
            _log_change_with_user(
                conn, benutzer, "EDIT", "dienstplan_eintraege", eintrag_id,
                kontext=kontext,
                beschreibung=beschreibung,
                grund=grund.strip() or None,
            )
        conn.commit()


def revert_tagesplan_eintrag(
    eintrag_id: int,
    alter_dienst: str,
    alte_beginn: str,
    alte_ende: str,
) -> None:
    """Setzt einen Tagesplan-Eintrag auf den Originalzustand zurück (Undo).
    Löscht ist_geaendert und geaendert_von wieder."""
    with get_connection() as conn:
        alt = conn.execute(
            """
            SELECT de.*, m.nachname, m.vorname
            FROM dienstplan_eintraege de
            JOIN mitarbeiter m ON de.mitarbeiter_id = m.id
            WHERE de.id = ?
            """,
            (eintrag_id,),
        ).fetchone()
        conn.execute(
            """
            UPDATE dienstplan_eintraege SET
                schicht_code  = ?,
                beginn_zeit   = ?,
                ende_zeit     = ?,
                ist_geaendert = 0,
                geaendert_von = NULL,
                updated_at    = datetime('now')
            WHERE id = ?
            """,
            (alter_dienst, alte_beginn, alte_ende, eintrag_id),
        )
        if alt:
            beschreibung = (
                f"Rückgängig: {alt['nachname']} {alt['vorname']} am {alt['datum']}: "
                f"{alt['schicht_code']} → {alter_dienst}"
            )
            log_change(
                conn, "REVERT", "dienstplan_eintraege", eintrag_id,
                beschreibung=beschreibung,
            )
        conn.commit()


def update_schicht_eintrag(
    eintrag_id: int,
    neuer_code: str,
    neuer_kommentar: str = None,
) -> None:
    """Ändert einen Schichteintrag und schreibt Audit-Log."""
    with get_connection() as conn:
        alt = conn.execute(
            """
            SELECT de.*, m.nachname, m.vorname, de.datum
            FROM dienstplan_eintraege de
            JOIN mitarbeiter m ON de.mitarbeiter_id = m.id
            WHERE de.id=?
            """,
            (eintrag_id,),
        ).fetchone()

        if alt:
            alter_code = alt["schicht_code"]
            alter_kommentar = alt["kommentar"] or ""
        else:
            alter_code = ""
            alter_kommentar = ""

        conn.execute(
            """
            UPDATE dienstplan_eintraege SET
                schicht_code=?, kommentar=?,
                ist_geaendert=1,
                updated_at=datetime('now')
            WHERE id=?
            """,
            (neuer_code, neuer_kommentar, eintrag_id),
        )

        if alt:
            kontext = {
                "mitarbeiter": f"{alt['nachname']} {alt['vorname']}",
                "datum": alt["datum"],
            }
            if alter_code != neuer_code:
                log_change(
                    conn, "EDIT", "dienstplan_eintraege", eintrag_id,
                    feld="schicht_code",
                    alter_wert=alter_code,
                    neuer_wert=neuer_code,
                    kontext=kontext,
                    beschreibung=(
                        f"{alt['nachname']} {alt['vorname']} am {alt['datum']}: "
                        f"{alter_code} → {neuer_code}"
                    ),
                )
            if alter_kommentar != (neuer_kommentar or ""):
                log_change(
                    conn, "EDIT", "dienstplan_eintraege", eintrag_id,
                    feld="kommentar",
                    alter_wert=alter_kommentar,
                    neuer_wert=neuer_kommentar or "",
                    kontext=kontext,
                    beschreibung=(
                        f"{alt['nachname']} {alt['vorname']} am {alt['datum']}: "
                        "Kommentar geändert"
                    ),
                )

        conn.commit()


def import_eintraege(
    monat_id: int,
    mitarbeiter_id: int,
    datum: str,
    schicht_code: str,
    beginn_zeit: str = None,
    ende_zeit: str = None,
    stunden: float = None,
    kommentar: str = None,
    ueberschreiben: bool = True,
) -> None:
    """Importiert einen einzelnen Eintrag. Wird im Batch beim Excel-Import verwendet."""
    with get_connection() as conn:
        if ueberschreiben:
            conn.execute(
                """
                INSERT OR REPLACE INTO dienstplan_eintraege
                    (monat_id, mitarbeiter_id, datum, schicht_code,
                     beginn_zeit, ende_zeit, stunden, kommentar, ist_geaendert)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (monat_id, mitarbeiter_id, datum, schicht_code,
                 beginn_zeit, ende_zeit, stunden, kommentar),
            )
        else:
            conn.execute(
                """
                INSERT OR IGNORE INTO dienstplan_eintraege
                    (monat_id, mitarbeiter_id, datum, schicht_code,
                     beginn_zeit, ende_zeit, stunden, kommentar, ist_geaendert)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (monat_id, mitarbeiter_id, datum, schicht_code,
                 beginn_zeit, ende_zeit, stunden, kommentar),
            )
        conn.commit()


def import_eintraege_batch(
    monat_id: int,
    ma_daten_liste: list[dict],
    ueberschreiben: bool = True,
) -> int:
    """
    Importiert alle Einträge eines Monats in einem Batch.
    ma_daten_liste: [{'mitarbeiter_id':..., 'datum':..., 'code':..., ...}]
    Gibt Anzahl importierter Einträge zurück.
    """
    try:
        benutzer = os.getlogin()
    except Exception:
        benutzer = os.environ.get("USERNAME", "unbekannt")

    count = 0
    with get_connection() as conn:
        for entry in ma_daten_liste:
            if ueberschreiben:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO dienstplan_eintraege
                        (monat_id, mitarbeiter_id, datum, schicht_code,
                         beginn_zeit, ende_zeit, kommentar, ist_geaendert)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                    """,
                    (
                        monat_id,
                        entry["mitarbeiter_id"],
                        entry["datum"],
                        entry.get("code", ""),
                        entry.get("beginn", ""),
                        entry.get("ende", ""),
                        entry.get("kommentar", ""),
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO dienstplan_eintraege
                        (monat_id, mitarbeiter_id, datum, schicht_code,
                         beginn_zeit, ende_zeit, kommentar, ist_geaendert)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                    """,
                    (
                        monat_id,
                        entry["mitarbeiter_id"],
                        entry["datum"],
                        entry.get("code", ""),
                        entry.get("beginn", ""),
                        entry.get("ende", ""),
                        entry.get("kommentar", ""),
                    ),
                )
            count += 1

        log_change(
            conn, "IMPORT", "dienstplan_eintraege", monat_id,
            beschreibung=f"Import: {count} Einträge für Monat-ID {monat_id}",
        )
        conn.commit()
    return count


# ──────────────────────────────────────────────────────────────────────────────
# Tagesplan: Manuelle Einträge erstellen / löschen
# ──────────────────────────────────────────────────────────────────────────────

def erstelle_tagesplan_eintrag(
    mitarbeiter_id: int,
    datum: str,
    schicht_code: str,
    beginn_zeit: str = "",
    ende_zeit: str = "",
) -> int:
    """
    Legt einen neuen Dienstplan-Eintrag für einen Mitarbeiter an
    (z.B. manuell hinzugefügt).  Gibt die neue Eintrag-ID zurück.
    datum: 'YYYY-MM-DD'
    """
    teile = datum.split("-")
    jahr  = int(teile[0])
    monat = int(teile[1])
    monat_id = get_oder_erstelle_monat(jahr, monat)

    with get_connection() as conn:
        # Prüfen ob bereits ein Eintrag existiert
        existiert = conn.execute(
            "SELECT id FROM dienstplan_eintraege WHERE monat_id=? AND mitarbeiter_id=? AND datum=?",
            (monat_id, mitarbeiter_id, datum),
        ).fetchone()
        if existiert:
            # Eintrag aktualisieren statt neu anlegen
            conn.execute(
                """
                UPDATE dienstplan_eintraege SET
                    schicht_code=?, beginn_zeit=?, ende_zeit=?,
                    ist_geaendert=1, updated_at=datetime('now')
                WHERE id=?
                """,
                (schicht_code, beginn_zeit, ende_zeit, existiert["id"]),
            )
            ma = conn.execute(
                "SELECT nachname, vorname FROM mitarbeiter WHERE id=?",
                (mitarbeiter_id,),
            ).fetchone()
            log_change(
                conn, "ADD_EINTRAG", "dienstplan_eintraege", existiert["id"],
                kontext={"datum": datum, "mitarbeiter_id": mitarbeiter_id},
                beschreibung=(
                    f"{ma['nachname']} {ma['vorname']} am {datum}: "
                    f"Eintrag gesetzt auf {schicht_code}"
                    if ma else f"Eintrag {existiert['id']} gesetzt auf {schicht_code}"
                ),
            )
            conn.commit()
            return existiert["id"]

        cur = conn.execute(
            """
            INSERT INTO dienstplan_eintraege
                (monat_id, mitarbeiter_id, datum, schicht_code,
                 beginn_zeit, ende_zeit, ist_geaendert)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            """,
            (monat_id, mitarbeiter_id, datum, schicht_code, beginn_zeit, ende_zeit),
        )
        new_id = cur.lastrowid
        ma = conn.execute(
            "SELECT nachname, vorname FROM mitarbeiter WHERE id=?",
            (mitarbeiter_id,),
        ).fetchone()
        log_change(
            conn, "ADD_EINTRAG", "dienstplan_eintraege", new_id,
            kontext={"datum": datum, "mitarbeiter_id": mitarbeiter_id},
            beschreibung=(
                f"{ma['nachname']} {ma['vorname']} am {datum}: "
                f"Manuell hinzugefügt ({schicht_code})"
                if ma else f"Neuer Eintrag {new_id} für MA {mitarbeiter_id}"
            ),
        )
        conn.commit()
    return new_id


def loesche_tagesplan_eintrag(
    eintrag_id: int,
    entfernt_von: str = "",
    grund: str = "",
) -> dict | None:
    """
    Markiert einen Dienstplan-Eintrag als entfernt (Soft-Delete).
    Gibt die Eintrag-Daten zurück (für Undo).
    """
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT de.*, m.nachname, m.vorname
            FROM dienstplan_eintraege de
            JOIN mitarbeiter m ON de.mitarbeiter_id = m.id
            WHERE de.id = ?
            """,
            (eintrag_id,),
        ).fetchone()
        if not row:
            return None

        daten = dict(row)
        try:
            sys_benutzer = os.getlogin()
        except Exception:
            sys_benutzer = os.environ.get("USERNAME", "unbekannt")
        benutzer = entfernt_von.strip() or sys_benutzer
        _log_change_with_user(
            conn, benutzer, "DEL_EINTRAG", "dienstplan_eintraege", eintrag_id,
            kontext={"datum": daten["datum"], "schicht_code": daten["schicht_code"]},
            beschreibung=(
                f"{daten['nachname']} {daten['vorname']} am {daten['datum']}: "
                f"Eintrag entfernt ({daten['schicht_code']})"
            ),
            grund=grund or None,
        )
        conn.execute(
            "UPDATE dienstplan_eintraege SET ist_entfernt=1, updated_at=datetime('now') WHERE id=?",
            (eintrag_id,),
        )
        conn.commit()
    return daten


def wiederherstellen_tagesplan_eintrag(eintrag_id: int) -> None:
    """Stellt einen als entfernt markierten Tagesplan-Eintrag wieder her."""
    with get_connection() as conn:
        alt = conn.execute(
            """
            SELECT de.*, m.nachname, m.vorname
            FROM dienstplan_eintraege de
            JOIN mitarbeiter m ON de.mitarbeiter_id = m.id
            WHERE de.id = ?
            """,
            (eintrag_id,),
        ).fetchone()
        conn.execute(
            "UPDATE dienstplan_eintraege SET ist_entfernt=0, updated_at=datetime('now') WHERE id=?",
            (eintrag_id,),
        )
        if alt:
            log_change(
                conn, "RESTORE", "dienstplan_eintraege", eintrag_id,
                beschreibung=(
                    f"Wiederhergestellt: {alt['nachname']} {alt['vorname']} am {alt['datum']}"
                ),
            )
        conn.commit()


def get_mitarbeiter_ohne_tag_eintrag(datum: str) -> list[sqlite3.Row]:
    """
    Gibt alle aktiven Mitarbeiter zurück, die für 'datum' (YYYY-MM-DD)
    noch KEINEN Eintrag haben – für den 'Hinzufügen'-Dialog.
    """
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT m.*
            FROM mitarbeiter m
            WHERE m.aktiv = 1
              AND m.id NOT IN (
                  SELECT mitarbeiter_id
                  FROM dienstplan_eintraege
                  WHERE datum = ?
              )
            ORDER BY m.nachname, m.vorname
            """,
            (datum,),
        ).fetchall()


# Hilfsfunktion für log_change mit eigenem benutzer-Parameter (Überlastung intern)
def _log_change_with_user(conn, benutzer, aktion, tabelle=None, datensatz_id=None,
                           feld=None, alter_wert=None, neuer_wert=None,
                           kontext=None, beschreibung=None, grund=None):
    kontext_str = json.dumps(kontext, ensure_ascii=False) if kontext else None
    conn.execute(
        """
        INSERT INTO changes
            (benutzer, aktion, tabelle, datensatz_id, feld,
             alter_wert, neuer_wert, kontext, beschreibung, grund)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (benutzer, aktion, tabelle, datensatz_id, feld,
         alter_wert, neuer_wert, kontext_str, beschreibung, grund or None),
    )


# ──────────────────────────────────────────────────────────────────────────────
# Audit-Log lesen
# ──────────────────────────────────────────────────────────────────────────────

def get_changes(
    von_datum: str = None,
    bis_datum: str = None,
    aktion: str = None,
    benutzer: str = None,
    limit: int = 500,
) -> list[sqlite3.Row]:
    """Gibt gefilterte Änderungen zurück (neueste zuerst)."""
    bedingungen = []
    parameter = []

    if von_datum:
        bedingungen.append("zeitstempel >= ?")
        parameter.append(von_datum + " 00:00:00")
    if bis_datum:
        bedingungen.append("zeitstempel <= ?")
        parameter.append(bis_datum + " 23:59:59")
    if aktion and aktion != "Alle":
        bedingungen.append("aktion = ?")
        parameter.append(aktion)
    if benutzer:
        bedingungen.append("benutzer LIKE ?")
        parameter.append(f"%{benutzer}%")

    where = ("WHERE " + " AND ".join(bedingungen)) if bedingungen else ""
    parameter.append(limit)

    with get_connection() as conn:
        return conn.execute(
            f"SELECT * FROM changes {where} ORDER BY zeitstempel DESC LIMIT ?",
            parameter,
        ).fetchall()


def get_changes_fuer_eintrag(eintrag_id: int) -> list[sqlite3.Row]:
    """Gibt alle Änderungen für einen bestimmten Tagesplan-Eintrag zurück (neueste zuerst)."""
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT * FROM changes
            WHERE tabelle = 'dienstplan_eintraege' AND datensatz_id = ?
            ORDER BY zeitstempel DESC
            """,
            (eintrag_id,),
        ).fetchall()


def get_original_fuer_eintrag(eintrag_id: int) -> dict | None:
    """Gibt den Originalzustand (vor der ersten EDIT-Änderung) zurück, oder None."""
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT kontext FROM changes
            WHERE tabelle = 'dienstplan_eintraege' AND datensatz_id = ? AND aktion = 'EDIT'
            ORDER BY zeitstempel ASC LIMIT 1
            """,
            (eintrag_id,),
        ).fetchone()
    if not row or not row["kontext"]:
        return None
    try:
        k = json.loads(row["kontext"])
        if "alter_dienst" not in k:
            return None
        return {
            "dienst": k.get("alter_dienst", ""),
            "beginn": k.get("alte_beginn", ""),
            "ende":   k.get("alte_ende", ""),
        }
    except Exception:
        return None


def get_eintraege_zeitraum(
    von_datum: str, bis_datum: str, name_suche: str = ""
) -> list[sqlite3.Row]:
    """Alle Einträge im Zeitraum [von_datum, bis_datum], optional nach Name gefiltert.
    Sortierung: Nachname, Vorname, Datum."""
    with get_connection() as conn:
        sql = """
            SELECT
                de.id, de.datum, de.schicht_code, de.beginn_zeit, de.ende_zeit,
                de.ist_geaendert, de.geaendert_von, de.ist_entfernt,
                m.id AS mitarbeiter_id, m.nachname, m.vorname, m.gruppe
            FROM dienstplan_eintraege de
            JOIN mitarbeiter m ON m.id = de.mitarbeiter_id
            WHERE de.datum BETWEEN ? AND ?
        """
        params: list = [von_datum, bis_datum]
        if name_suche.strip():
            sql += " AND (m.nachname LIKE ? OR m.vorname LIKE ?)"
            params += [f"%{name_suche.strip()}%", f"%{name_suche.strip()}%"]
        sql += " ORDER BY m.nachname, m.vorname, de.datum"
        return conn.execute(sql, params).fetchall()


def get_eintraege_mitarbeiter_monat(
    mitarbeiter_id: int, jahr: int, monat: int
) -> list[sqlite3.Row]:
    """Alle Einträge eines Mitarbeiters in einem bestimmten Monat, sortiert nach Datum."""
    von_datum = f"{jahr:04d}-{monat:02d}-01"
    bis_datum = f"{jahr:04d}-{monat:02d}-{_cal.monthrange(jahr, monat)[1]:02d}"
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT de.id, de.datum, de.schicht_code, de.beginn_zeit, de.ende_zeit,
                   de.ist_geaendert, de.ist_entfernt, de.kommentar,
                   m.id AS mitarbeiter_id, m.nachname, m.vorname, m.gruppe
            FROM dienstplan_eintraege de
            JOIN mitarbeiter m ON m.id = de.mitarbeiter_id
            WHERE de.mitarbeiter_id = ? AND de.datum BETWEEN ? AND ?
            ORDER BY de.datum
            """,
            (mitarbeiter_id, von_datum, bis_datum),
        ).fetchall()


def get_changes_fuer_mitarbeiter_monat(
    mitarbeiter_id: int, jahr: int, monat: int
) -> dict[str, str]:
    """Aktuellste EDIT-Änderungsbeschreibung je Datum für einen Mitarbeiter im Monat.
    Rückgabe: {datum_str: beschreibung}"""
    von_datum = f"{jahr:04d}-{monat:02d}-01"
    bis_datum = f"{jahr:04d}-{monat:02d}-{_cal.monthrange(jahr, monat)[1]:02d}"
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT e.datum, c.beschreibung
            FROM changes c
            JOIN dienstplan_eintraege e ON e.id = c.datensatz_id
            WHERE e.mitarbeiter_id = ?
              AND e.datum BETWEEN ? AND ?
              AND c.tabelle = 'dienstplan_eintraege'
              AND c.aktion = 'EDIT'
            ORDER BY e.datum, c.zeitstempel DESC
            """,
            (mitarbeiter_id, von_datum, bis_datum),
        ).fetchall()
    result: dict[str, str] = {}
    for row in rows:
        datum = row["datum"]
        if datum not in result:          # nur aktuellsten Eintrag pro Tag
            result[datum] = row["beschreibung"] or ""
    return result


def get_originale_aenderungen_monat(
    jahr: int, monat: int
) -> dict[int, dict]:
    """Gibt pro geändertem Eintrag den ältesten bekannten Originalzustand zurück.
    Rückgabe: {eintrag_id: {"alter_dienst": ..., "alte_beginn": ..., "alte_ende": ...}}"""
    monat_prefix = f"{jahr:04d}-{monat:02d}-%"
    with get_connection() as conn:
        eintrag_ids = [
            r[0] for r in conn.execute(
                "SELECT id FROM dienstplan_eintraege WHERE datum LIKE ? AND ist_geaendert = 1",
                (monat_prefix,),
            ).fetchall()
        ]
        if not eintrag_ids:
            return {}
        placeholder = ",".join("?" * len(eintrag_ids))
        rows = conn.execute(
            f"""
            SELECT datensatz_id, kontext FROM changes
            WHERE tabelle = 'dienstplan_eintraege'
              AND aktion = 'EDIT'
              AND datensatz_id IN ({placeholder})
            ORDER BY datensatz_id, zeitstempel ASC
            """,
            eintrag_ids,
        ).fetchall()
    result: dict[int, dict] = {}
    for row in rows:
        eid = row["datensatz_id"]
        if eid in result:
            continue  # nur den ältesten Eintrag behalten
        try:
            k = json.loads(row["kontext"] or "{}")
            result[eid] = {
                "alter_dienst": k.get("alter_dienst", ""),
                "alte_beginn":  k.get("alte_beginn", ""),
                "alte_ende":    k.get("alte_ende", ""),
            }
        except Exception:
            pass
    return result


# ──────────────────────────────────────────────────────────────────────────────
# Excel-Synchronisation: Eintrag anlegen / aktualisieren
# ──────────────────────────────────────────────────────────────────────────────

def erstelle_oder_aktualisiere_sync_eintrag(
    monat_id: int,
    mitarbeiter_id: int,
    datum: str,
    code: str,
    beginn: str = "",
    ende: str = "",
    benutzer: str = "",
) -> int:
    """
    Erstellt oder aktualisiert einen Dienstplan-Eintrag im Rahmen der
    Excel-Synchronisation. Reaktiviert ggf. soft-gelöschte Einträge.
    Gibt die Eintrag-ID zurück. Schreibt Audit-Log.
    """
    try:
        sys_user = os.getlogin()
    except Exception:
        sys_user = os.environ.get("USERNAME", "unbekannt")
    benutzer = benutzer.strip() or sys_user

    with get_connection() as conn:
        existiert = conn.execute(
            """
            SELECT id, ist_entfernt FROM dienstplan_eintraege
            WHERE monat_id=? AND mitarbeiter_id=? AND datum=?
            """,
            (monat_id, mitarbeiter_id, datum),
        ).fetchone()

        ma = conn.execute(
            "SELECT nachname, vorname FROM mitarbeiter WHERE id=?",
            (mitarbeiter_id,),
        ).fetchone()
        ma_name = f"{ma['nachname']} {ma['vorname']}" if ma else f"MA-ID {mitarbeiter_id}"

        if existiert:
            conn.execute(
                """
                UPDATE dienstplan_eintraege SET
                    schicht_code=?, beginn_zeit=?, ende_zeit=?,
                    ist_geaendert=1, geaendert_von=?,
                    ist_entfernt=0,
                    updated_at=datetime('now')
                WHERE id=?
                """,
                (code, beginn, ende, benutzer, existiert["id"]),
            )
            _log_change_with_user(
                conn, benutzer, "SYNC", "dienstplan_eintraege", existiert["id"],
                beschreibung=(
                    f"Excel-Sync: {ma_name} am {datum}: "
                    f"Eintrag gesetzt auf {code} {beginn}–{ende}"
                ),
                grund="Excel-Synchronisation",
            )
            conn.commit()
            return existiert["id"]
        else:
            cur = conn.execute(
                """
                INSERT INTO dienstplan_eintraege
                    (monat_id, mitarbeiter_id, datum, schicht_code,
                     beginn_zeit, ende_zeit, ist_geaendert, geaendert_von)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (monat_id, mitarbeiter_id, datum, code, beginn, ende, benutzer),
            )
            new_id = cur.lastrowid
            _log_change_with_user(
                conn, benutzer, "SYNC", "dienstplan_eintraege", new_id,
                beschreibung=(
                    f"Excel-Sync: {ma_name} am {datum}: "
                    f"Eintrag neu angelegt ({code} {beginn}–{ende})"
                ),
                grund="Excel-Synchronisation",
            )
            conn.commit()
            return new_id


# ──────────────────────────────────────────────────────────────────────────────
# Einstellungen
# ──────────────────────────────────────────────────────────────────────────────

def get_setting(schluessel: str, standard: str = "") -> str:
    """Liest einen Einstellungswert aus der DB."""
    try:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT wert FROM settings WHERE schluessel=?", (schluessel,)
            ).fetchone()
            return row["wert"] if row and row["wert"] is not None else standard
    except Exception:
        return standard


def set_setting(schluessel: str, wert: str) -> None:
    """Speichert einen Einstellungswert in der DB."""
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO settings (schluessel, wert, updated_at)
            VALUES (?, ?, datetime('now'))
            ON CONFLICT(schluessel) DO UPDATE SET
                wert=excluded.wert,
                updated_at=excluded.updated_at
            """,
            (schluessel, wert),
        )
        log_change(
            conn, "SETTINGS", "settings",
            feld=schluessel, neuer_wert=wert,
            beschreibung=f"Einstellung geändert: {schluessel} = {wert}",
        )
        conn.commit()


def get_alle_settings() -> dict:
    """Gibt alle Einstellungen als dict zurück."""
    with get_connection() as conn:
        rows = conn.execute("SELECT schluessel, wert FROM settings").fetchall()
    return {r["schluessel"]: r["wert"] for r in rows}
