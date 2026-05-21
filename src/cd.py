"""
Datei: src/cd.py
Zweck: Zentrale Definitionen aller Farben, Schriften, StyleSheets.
       DRK Corporate Design – DienstplanEdit.
       Analog zu cd.py in Nesk3. NIE Farben außerhalb dieser Datei hardcoden.
"""
from pathlib import Path

# Pfad zur Pfeilgrafik (relativ zu diesem Modul → resources/arrow_down.svg)
_ARROW_DOWN = (
    Path(__file__).parent.parent / "resources" / "arrow_down.svg"
).as_posix()


class CD:
    """DRK Corporate Design – DienstplanEdit."""

    # ── Primärfarben ──────────────────────────────────────────────────────
    ROT         = "#E2001A"     # DRK-Rot (Primärfarbe)
    ROT_DUNKEL  = "#B0001A"     # Hover/Pressed
    ROT_HELL    = "#FF4040"     # Akzent

    # ── Hell-Theme ────────────────────────────────────────────────────────
    HELL_BG           = "#F4F4F4"
    HELL_BG_WIDGET    = "#FFFFFF"
    HELL_BG_SIDEBAR   = "#2C2C2C"
    HELL_TEXT         = "#1A1A1A"
    HELL_TEXT_MUTED   = "#666666"
    HELL_BORDER       = "#DDDDDD"
    HELL_HOVER        = "#E8E8E8"
    HELL_SELEKTION    = "#FFF0F0"   # Helle Rotmarkierung
    HELL_SELEKTION_BD = "#E2001A"

    # ── Dunkel-Theme ──────────────────────────────────────────────────────
    DUNKEL_BG           = "#1E1E1E"
    DUNKEL_BG_WIDGET    = "#2C2C2C"
    DUNKEL_BG_SIDEBAR   = "#161616"
    DUNKEL_TEXT         = "#EEEEEE"
    DUNKEL_TEXT_MUTED   = "#999999"
    DUNKEL_BORDER       = "#444444"
    DUNKEL_HOVER        = "#383838"
    DUNKEL_SELEKTION    = "#3A1A1A"
    DUNKEL_SELEKTION_BD = "#E2001A"

    # ── Schriften ─────────────────────────────────────────────────────────
    FONT_FAMILY   = "Segoe UI"
    FONT_SIZE_SM  = 10
    FONT_SIZE_MD  = 11
    FONT_SIZE_LG  = 13
    FONT_SIZE_XL  = 16
    FONT_SIZE_XXL = 22

    # ── Abstände ──────────────────────────────────────────────────────────
    PADDING_SM  = 4
    PADDING_MD  = 8
    PADDING_LG  = 14
    PADDING_XL  = 20
    RADIUS_SM   = 4
    RADIUS_MD   = 6
    RADIUS_LG   = 10

    # ── Statusfarben ──────────────────────────────────────────────────────
    GRUEN   = "#27AE60"
    GELB    = "#F39C12"
    ORANGE  = "#E67E22"
    BLAU    = "#2980B9"
    LILA    = "#8E44AD"

    @classmethod
    def get_stylesheet(cls, theme: str = "hell") -> str:
        """
        Gibt das komplette QApplication-Stylesheet zurück.
        theme: 'hell' oder 'dunkel'
        """
        if theme == "dunkel":
            bg     = cls.DUNKEL_BG
            bg_w   = cls.DUNKEL_BG_WIDGET
            text   = cls.DUNKEL_TEXT
            text_m = cls.DUNKEL_TEXT_MUTED
            border = cls.DUNKEL_BORDER
            hover  = cls.DUNKEL_HOVER
            sel    = cls.DUNKEL_SELEKTION
            sel_bd = cls.DUNKEL_SELEKTION_BD
        else:
            bg     = cls.HELL_BG
            bg_w   = cls.HELL_BG_WIDGET
            text   = cls.HELL_TEXT
            text_m = cls.HELL_TEXT_MUTED
            border = cls.HELL_BORDER
            hover  = cls.HELL_HOVER
            sel    = cls.HELL_SELEKTION
            sel_bd = cls.HELL_SELEKTION_BD

        return f"""
        QMainWindow, QDialog, QWidget {{
            background-color: {bg};
            color: {text};
            font-family: '{cls.FONT_FAMILY}';
            font-size: {cls.FONT_SIZE_MD}pt;
        }}

        /* ── Buttons ──────────────────────────── */
        QPushButton {{
            background-color: {cls.ROT};
            color: #FFFFFF;
            border: none;
            border-radius: {cls.RADIUS_MD}px;
            padding: {cls.PADDING_SM}px {cls.PADDING_LG}px;
            font-size: {cls.FONT_SIZE_MD}pt;
            font-weight: bold;
            min-height: 28px;
        }}
        QPushButton:hover  {{ background-color: {cls.ROT_DUNKEL}; }}
        QPushButton:pressed {{ background-color: {cls.ROT_DUNKEL}; }}
        QPushButton:disabled {{
            background-color: {border};
            color: {text_m};
        }}
        QPushButton[secondary="true"] {{
            background-color: transparent;
            color: {cls.ROT};
            border: 2px solid {cls.ROT};
        }}
        QPushButton[secondary="true"]:hover {{
            background-color: {sel};
        }}
        QPushButton[flat="true"] {{
            background-color: transparent;
            color: {text};
            border: 1px solid {border};
        }}
        QPushButton[flat="true"]:hover {{ background-color: {hover}; }}

        /* ── Eingabefelder ────────────────────── */
        QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDateEdit, QComboBox {{
            background-color: {bg_w};
            color: {text};
            border: 1px solid {border};
            border-radius: {cls.RADIUS_SM}px;
            padding: {cls.PADDING_SM}px {cls.PADDING_MD}px;
            font-size: {cls.FONT_SIZE_MD}pt;
        }}
        QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
        QSpinBox:focus, QDateEdit:focus, QComboBox:focus {{
            border: 2px solid {cls.ROT};
        }}
        QComboBox::drop-down {{
            subcontrol-origin: border;
            subcontrol-position: center right;
            width: 24px;
            border-left: 1px solid {border};
            border-top-right-radius: {cls.RADIUS_SM}px;
            border-bottom-right-radius: {cls.RADIUS_SM}px;
        }}
        QComboBox::down-arrow {{
            image: url("{_ARROW_DOWN}");
            width: 10px;
            height: 6px;
        }}
        QComboBox QAbstractItemView {{
            background-color: {bg_w};
            color: {text};
            border: 1px solid {border};
            selection-background-color: {sel};
            selection-color: {text};
            padding: 2px;
        }}

        /* ── Tabellen ─────────────────────────── */
        QTableWidget, QTableView {{
            background-color: {bg_w};
            color: {text};
            border: 1px solid {border};
            gridline-color: {border};
            selection-background-color: {sel};
            selection-color: {text};
            alternate-background-color: {hover};
        }}
        QTableWidget::item:selected, QTableView::item:selected {{
            background-color: {sel};
            border: 1px solid {sel_bd};
        }}
        QHeaderView::section {{
            background-color: {cls.ROT};
            color: #FFFFFF;
            font-weight: bold;
            padding: {cls.PADDING_SM}px {cls.PADDING_MD}px;
            border: none;
            border-right: 1px solid {cls.ROT_DUNKEL};
        }}
        QHeaderView::section:horizontal:first {{
            border-top-left-radius: {cls.RADIUS_SM}px;
        }}

        /* ── Scrollbars ───────────────────────── */
        QScrollBar:vertical {{
            background: {bg};
            width: 8px;
            border-radius: 4px;
        }}
        QScrollBar::handle:vertical {{
            background: {border};
            border-radius: 4px;
            min-height: 30px;
        }}
        QScrollBar::handle:vertical:hover {{ background: {cls.ROT}; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
        QScrollBar:horizontal {{
            background: {bg};
            height: 8px;
            border-radius: 4px;
        }}
        QScrollBar::handle:horizontal {{
            background: {border};
            border-radius: 4px;
            min-width: 30px;
        }}
        QScrollBar::handle:horizontal:hover {{ background: {cls.ROT}; }}

        /* ── GroupBox ─────────────────────────── */
        QGroupBox {{
            border: 1px solid {border};
            border-radius: {cls.RADIUS_MD}px;
            margin-top: 14px;
            padding: {cls.PADDING_MD}px;
            font-weight: bold;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 4px;
            color: {cls.ROT};
        }}

        /* ── Tabs ─────────────────────────────── */
        QTabWidget::pane {{
            border: 1px solid {border};
            border-radius: {cls.RADIUS_MD}px;
        }}
        QTabBar::tab {{
            background-color: {bg};
            color: {text_m};
            padding: {cls.PADDING_SM}px {cls.PADDING_LG}px;
            border-bottom: 2px solid transparent;
        }}
        QTabBar::tab:selected {{
            color: {cls.ROT};
            border-bottom: 2px solid {cls.ROT};
            font-weight: bold;
        }}
        QTabBar::tab:hover {{ color: {text}; }}

        /* ── Statusbar ────────────────────────── */
        QStatusBar {{
            background-color: {cls.ROT};
            color: #FFFFFF;
            font-size: {cls.FONT_SIZE_SM}pt;
        }}

        /* ── Labels ───────────────────────────── */
        QLabel[heading="true"] {{
            font-size: {cls.FONT_SIZE_XL}pt;
            font-weight: bold;
            color: {cls.ROT};
        }}
        QLabel[subheading="true"] {{
            font-size: {cls.FONT_SIZE_LG}pt;
            font-weight: bold;
        }}
        QLabel[muted="true"] {{ color: {text_m}; font-size: {cls.FONT_SIZE_SM}pt; }}

        /* ── Sidebar-Buttons (Navigation) ─────── */
        QPushButton[nav="true"] {{
            background-color: transparent;
            color: #CCCCCC;
            border: none;
            border-radius: {cls.RADIUS_MD}px;
            text-align: left;
            padding: {cls.PADDING_MD}px {cls.PADDING_LG}px;
            font-size: {cls.FONT_SIZE_MD}pt;
            font-weight: normal;
            min-height: 38px;
        }}
        QPushButton[nav="true"]:hover {{ background-color: #3A3A3A; color: #FFFFFF; }}
        QPushButton[nav="true"][active="true"] {{
            background-color: {cls.ROT};
            color: #FFFFFF;
            font-weight: bold;
        }}

        /* ── MessageBox / Dialoge ─────────────── */
        QMessageBox {{ background-color: {bg_w}; }}
        QDialog {{ background-color: {bg}; }}

        /* ── CheckBox ─────────────────────────── */
        QCheckBox {{
            spacing: 6px;
            color: {text};
        }}
        QCheckBox::indicator {{
            width: 16px;
            height: 16px;
            border: 1px solid {border};
            border-radius: 3px;
            background-color: {bg_w};
        }}
        QCheckBox::indicator:checked {{
            background-color: {cls.ROT};
            border-color: {cls.ROT};
        }}
        """
