"""Tema SI-PANESA: 'Twilight Pine' (gelap) dan 'Sage Linen' (terang), mengikuti desain HTML.

- PALETTES : token warna (sama dengan variabel CSS pada desain HTML).
- set_theme(): ganti tema aktif; qc()/css() mengambil warna dari tema aktif.
- load_fonts(): memuat font Outfit, Plus Jakarta Sans, dan DM Mono dari assets/fonts (lisensi OFL).
- build_qss(): stylesheet seluruh aplikasi.
"""
from pathlib import Path
from string import Template

from PySide6.QtGui import QColor, QFont, QFontDatabase

FONT_DISPLAY = "Outfit"
FONT_SANS = "Plus Jakarta Sans"
FONT_MONO = "DM Mono"
_FALLBACK = '"Segoe UI Variable", "Segoe UI", "Inter", sans-serif'

PALETTES = {
    "dark": dict(
        name="dark", label_toggle="Sage Mist",
        bg="#071510", glass=(10, 29, 21, 186), glass_strong=(8, 24, 17, 214),
        soft=(255, 255, 255, 10), border=(220, 252, 231, 38), divider=(220, 252, 231, 22),
        text="#edf7f1", muted="#9ab9a8", mint="#6ee7a0", sage="#a7f3d0", gold="#e2b84f",
        silver="#cbd5e1", plate=(248, 252, 249, 242), row_hover=(110, 231, 160, 16),
        danger="#f87171", warn="#fbbf24",
        btn_grad=("#f0fdf4", "#99f6e4", "#6ee7a0", "#d9f99d"), btn_text="#062116",
        moss=(46, 125, 82, 80), moss_border=(167, 243, 208, 105), moss_text="#dcfce7",
        track_off=(0, 0, 0, 90), track_on="#2e7d52", thumb="#d1fae5",
        chrome=[(0.00, (241, 245, 249, 122)), (0.22, (153, 246, 228, 97)), (0.46, (110, 231, 160, 117)),
                (0.68, (212, 167, 61, 61)), (0.84, (217, 249, 157, 77)), (1.00, (226, 232, 240, 122))],
        grid_minor=(110, 231, 160, 11), grid_major=(153, 246, 228, 24),
        tick=(153, 246, 228, 84), coord=(226, 232, 240, 66),
        glow=[("#6ee7a0", 0.13, 0.14, 0.12), ("#99f6e4", 0.09, 0.86, 0.20), ("#143b2a", 0.48, 0.72, 0.82)],
        veil=(7, 21, 16, 40),
        c_in="#6ee7a0", c_fill_top=(110, 231, 160, 72), c_fill_bot=(110, 231, 160, 0), c_out="#cbd5e1",
        c_grid=(220, 252, 231, 22), c_tick="#9ab9a8", tip_bg=(8, 24, 17, 240), tip_text="#edf7f1",
        tip_border=(110, 231, 160, 90), video_bg="#061510",
    ),
    "light": dict(
        name="light", label_toggle="Twilight Pine",
        bg="#eef4ef", glass=(248, 251, 248, 204), glass_strong=(251, 253, 251, 232),
        soft=(19, 56, 39, 12), border=(19, 56, 39, 34), divider=(16, 42, 30, 22),
        text="#102a1e", muted="#456856", mint="#16653c", sage="#2f6d4f", gold="#a67c1f",
        silver="#526e62", plate=(255, 255, 255, 222), row_hover=(22, 101, 60, 16),
        danger="#dc2626", warn="#b45309",
        btn_grad=("#103324", "#16653c", "#16653c", "#0f766e"), btn_text="#ecfdf5",
        moss=(22, 101, 60, 36), moss_border=(22, 101, 60, 90), moss_text="#14532d",
        track_off=(16, 42, 30, 60), track_on="#2e7d52", thumb="#ffffff",
        chrome=[(0.00, (255, 255, 255, 245)), (0.34, (22, 101, 60, 77)), (0.58, (13, 148, 136, 56)),
                (0.78, (166, 124, 31, 56)), (1.00, (255, 255, 255, 235))],
        grid_minor=(22, 101, 60, 12), grid_major=(15, 118, 110, 23),
        tick=(22, 101, 60, 72), coord=(16, 42, 30, 72),
        glow=[("#6ee7a0", 0.22, 0.18, 0.12), ("#99f6e4", 0.18, 0.84, 0.24), ("#d9e8dc", 0.60, 0.72, 0.82)],
        veil=(238, 244, 239, 120),
        c_in="#16653c", c_fill_top=(22, 101, 60, 52), c_fill_bot=(22, 101, 60, 0), c_out="#526e62",
        c_grid=(16, 42, 30, 22), c_tick="#456856", tip_bg=(251, 253, 251, 245), tip_text="#102a1e",
        tip_border=(22, 101, 60, 72), video_bg="#0b1f17",
    ),
}

CUR = dict(PALETTES["dark"])


def set_theme(name: str):
    CUR.clear()
    CUR.update(PALETTES.get(name, PALETTES["dark"]))


def theme_name() -> str:
    return CUR["name"]


def qc(key_or_value) -> QColor:
    """Kunci palet / '#hex' / tuple (r,g,b,a) -> QColor."""
    v = CUR.get(key_or_value, key_or_value) if isinstance(key_or_value, str) else key_or_value
    if isinstance(v, tuple):
        return QColor(*v)
    return QColor(v)


def css(key_or_value) -> str:
    v = CUR.get(key_or_value, key_or_value) if isinstance(key_or_value, str) else key_or_value
    if isinstance(v, tuple):
        r, g, b, a = v
        return f"rgba({r}, {g}, {b}, {a})"
    return str(v)


def load_fonts(assets_dir: Path):
    """Muat semua .ttf/.otf di assets/fonts agar tampilan sama di semua komputer."""
    d = Path(assets_dir) / "fonts"
    if d.is_dir():
        for f in sorted(list(d.glob("*.ttf")) + list(d.glob("*.otf"))):
            QFontDatabase.addApplicationFont(str(f))


def base_font() -> QFont:
    f = QFont(FONT_SANS)
    f.setPointSizeF(10.0)
    f.setStyleStrategy(QFont.PreferAntialias)
    return f


_QSS = Template(r"""
* { font-family: "$sans", $fallback; font-size: 10pt; outline: none; }
QWidget#root { background: transparent; }
QWidget#pageBody, QStackedWidget, QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QWidget { color: $text; }
QToolTip { background: $tip_bg; color: $text; border: 1px solid $mint; padding: 6px 8px; border-radius: 8px; }

QLabel { background: transparent; color: $text; }
QLabel#muted { color: $muted; }
QLabel#small { color: $muted; font-size: 8.5pt; }
QLabel#display { font-family: "$display"; font-weight: 700; }
QLabel#h1 { font-family: "$display"; font-weight: 800; font-size: 26pt; }
QLabel#h2 { font-family: "$display"; font-weight: 700; font-size: 15pt; }
QLabel#h3 { font-family: "$display"; font-weight: 700; font-size: 12.5pt; }
QLabel#brand { font-family: "$display"; font-weight: 700; font-size: 11.5pt; }
QLabel#mono { font-family: "$mono"; color: $muted; font-size: 8pt; letter-spacing: 1px; }
QLabel#monoMint { font-family: "$mono"; color: $mint; font-size: 8pt; letter-spacing: 1.6px; }
QLabel#monoGold { font-family: "$mono"; color: $gold; font-size: 9pt; }
QLabel#kpi { font-family: "$display"; font-weight: 700; font-size: 26pt; }
QLabel#kpiMint { font-family: "$display"; font-weight: 700; font-size: 26pt; color: $mint; }
QLabel#kpiStatus { font-family: "$display"; font-weight: 700; font-size: 20pt; color: $mint; }
QLabel#clock { font-family: "$mono"; color: $muted; font-size: 9pt; }
QLabel#chip { font-weight: 600; font-size: 9pt; }
QLabel#chip[state="run"] { color: $mint; }
QLabel#chip[state="idle"] { color: $muted; }
QLabel#chip[state="err"] { color: $danger; }
QLabel#chip[state="warn"] { color: $warn; }
QLabel#statNum { font-family: "$mono"; font-size: 10pt; color: $text; }

QFrame#pill { background: $soft; border: 1px solid $border; border-radius: 18px; }
QFrame#pill[h="sm"] { border-radius: 15px; }
QFrame#iconBox { background: rgba(110, 231, 160, 36); border: 1px solid rgba(110, 231, 160, 76); border-radius: 15px; }
QFrame#iconBoxSoft { background: $soft; border: 1px solid $border; border-radius: 15px; }
QFrame#badge { background: rgba(110, 231, 160, 26); border: 1px solid rgba(110, 231, 160, 76); border-radius: 12px; }
QFrame#rowLine { background: $divider; border: none; max-height: 1px; min-height: 1px; }
QFrame#plate { background: $plate; border: 1px solid rgba(212, 167, 61, 120); border-radius: 14px; }
QFrame#segTrack { background: $soft; border: 1px solid $border; border-radius: 19px; }

QPushButton { background: $soft; color: $text; border: 1px solid $border; border-radius: 18px;
              padding: 0 18px; min-height: 36px; max-height: 36px; font-weight: 600; }
QPushButton:hover { border: 1px solid rgba(110, 231, 160, 122); color: $mint; }
QPushButton:disabled { color: $muted; background: transparent; border: 1px solid $divider; }
QPushButton[size="sm"] { border-radius: 15px; min-height: 30px; max-height: 30px; padding: 0 14px; font-size: 9pt; }
QPushButton[size="lg"] { border-radius: 19px; min-height: 38px; max-height: 38px; }
QPushButton[size="xl"] { border-radius: 20px; min-height: 40px; max-height: 40px; }

QPushButton#mint { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 $g0, stop:0.28 $g1, stop:0.62 $g2, stop:1 $g3);
                   color: $btn_text; border: none; font-weight: 700; }
QPushButton#mint:hover { color: $btn_text; background: qlineargradient(x1:1, y1:0, x2:0, y2:1, stop:0 $g0, stop:0.28 $g1, stop:0.62 $g2, stop:1 $g3); border: none; }
QPushButton#mint:disabled { background: $soft; color: $muted; border: 1px solid $divider; }
QPushButton#mint[stop="true"] { background: $danger; color: #ffffff; }

QPushButton#moss { background: $moss; border: 1px solid $moss_border; color: $moss_text; font-weight: 700; }
QPushButton#moss:hover { border: 1px solid $mint; color: $moss_text; }
QPushButton#moss:disabled { color: $muted; background: transparent; border: 1px solid $divider; }

QPushButton#tab { background: transparent; border: none; color: $muted; font-weight: 600; padding: 0 16px;
                  min-height: 30px; max-height: 30px; border-radius: 15px; font-size: 9.5pt; }
QPushButton#tab:hover { color: $mint; border: none; }
QPushButton#tab:checked { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 $g0, stop:0.28 $g1, stop:0.62 $g2, stop:1 $g3);
                          color: $btn_text; font-weight: 700; }
QPushButton#seg { background: $soft; border: 1px solid $border; color: $muted; font-weight: 600;
                  border-radius: 17px; min-height: 34px; max-height: 34px; padding: 0 10px; }
QPushButton#seg:hover { color: $mint; }
QPushButton#seg:checked { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 $g0, stop:0.28 $g1, stop:0.62 $g2, stop:1 $g3);
                          color: $btn_text; border: none; font-weight: 700; }
QPushButton#range { background: transparent; border: none; color: $muted; font-weight: 600; padding: 0 14px;
                    min-height: 28px; max-height: 28px; border-radius: 14px; font-size: 9pt; }
QPushButton#range:hover { color: $mint; border: none; }
QPushButton#range:checked { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 $g0, stop:0.28 $g1, stop:0.62 $g2, stop:1 $g3);
                            color: $btn_text; font-weight: 700; }

QLineEdit, QSpinBox, QDateEdit, QComboBox { background: $soft; color: $text; border: 1px solid $border;
        border-radius: 18px; padding: 0 14px; min-height: 36px; max-height: 36px; selection-background-color: $mint;
        selection-color: $btn_text; }
QLineEdit:focus, QSpinBox:focus, QDateEdit:focus, QComboBox:focus { border: 1px solid $mint; }
QLineEdit:read-only { color: $muted; }
QDateEdit { padding-right: 6px; }
QDateEdit::drop-down, QComboBox::drop-down { border: none; width: 26px; }
QSpinBox::up-button, QSpinBox::down-button { width: 0; border: none; }
QDateEdit#bare { background: transparent; border: none; min-height: 28px; max-height: 28px; padding: 0 4px; font-weight: 600; }
QCheckBox, QRadioButton { background: transparent; spacing: 8px; color: $text; }
QComboBox QAbstractItemView { background: $tip_bg; color: $text; selection-background-color: $mint; selection-color: $btn_text; border: 1px solid $border; }
QDialog, QMessageBox { background: $dialog_bg; }
QCalendarWidget QWidget { background: $dialog_bg; color: $text; }
QCalendarWidget QAbstractItemView { background: $dialog_bg; color: $text; selection-background-color: $mint; selection-color: $btn_text; }

QTableWidget { background: transparent; color: $text; border: none; gridline-color: transparent;
               selection-background-color: $row_hover; selection-color: $text; alternate-background-color: transparent; }
QTableWidget::item { padding: 6px 12px; border-bottom: 1px solid $divider; }
QTableWidget::item:hover { background: $row_hover; }
QTableCornerButton::section { background: transparent; border: none; }
QHeaderView { background: transparent; }
QHeaderView::section { background: $header_bg; color: $muted; border: none; border-bottom: 1px solid $divider;
                       padding: 10px 12px; font-weight: 600; font-size: 9pt; }

QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical { background: rgba(110, 231, 160, 90); border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: rgba(110, 231, 160, 150); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 8px; margin: 2px; }
QScrollBar::handle:horizontal { background: rgba(110, 231, 160, 90); border-radius: 4px; min-width: 30px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
""")


def build_qss() -> str:
    c = CUR
    g = c["btn_grad"]
    m = {k: css(k) for k in ("text", "muted", "mint", "gold", "soft", "border", "divider", "danger", "warn",
                             "btn_text", "moss", "moss_border", "moss_text", "plate", "row_hover", "tip_bg")}
    m.update(sans=FONT_SANS, display=FONT_DISPLAY, mono=FONT_MONO, fallback=_FALLBACK,
             g0=g[0], g1=g[1], g2=g[2], g3=g[3],
             dialog_bg="#0a1d15" if c["name"] == "dark" else "#f4f8f4",
             header_bg="transparent")
    return _QSS.substitute(m)
