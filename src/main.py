"""
Datei: src/main.py
Zweck: Einstiegspunkt der Anwendung. QApplication starten, DB initialisieren,
       Hauptfenster zeigen.
"""

import sys
from pathlib import Path

# Projektpfad sicherstellen
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont, QIcon

from cd import CD
from database import init_db, get_setting
from main_window import MainWindow
from dienstplan_view import DienstplanView
from mitarbeiter_dialog import MitarbeiterView
from audit_view import AuditView
from settings import SettingsView


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("DienstplanEdit")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("DRK Kreisverband Köln e.V.")
    app.setOrganizationDomain("drk-koeln.de")

    # Datenbank initialisieren (erstellt DB + Tabellen beim ersten Start)
    try:
        init_db()
    except Exception as exc:
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.critical(
            None,
            "Datenbankfehler",
            f"Die Datenbank konnte nicht initialisiert werden:\n\n{exc}",
        )
        sys.exit(1)

    # Theme aus DB laden
    theme = get_setting("theme", "hell")

    # Stylesheet anwenden
    app.setStyleSheet(CD.get_stylesheet(theme))

    # Standardschrift
    font = QFont(CD.FONT_FAMILY, CD.FONT_SIZE_MD)
    app.setFont(font)

    # Hauptfenster erstellen und Views hinzufügen
    win = MainWindow()

    dienstplan_view = DienstplanView()
    mitarbeiter_view = MitarbeiterView()
    audit_view = AuditView()
    settings_view = SettingsView(app=app, main_window=win)

    win.add_view(dienstplan_view)
    win.add_view(mitarbeiter_view)
    win.add_view(audit_view)
    win.add_view(settings_view)

    # Standardansicht: Dienstplan
    win._nav_to(0)
    win.show()

    # Auto-Import nach kurzem Delay (Fenster muss erst gezeichnet sein)
    win.auto_import_beim_start()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
