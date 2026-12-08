import re

# ---- توکن‌های طراحی: منبع واحد رنگ، اندازه و فاصله برای کل برنامه ----
# مرجع طراحی: بخش «سود و زیان واقعی». تحلیل و سود و زیان هر دو از همین مقادیر استفاده می‌کنند.
TOKENS = {
    "BG": "#161a21",            # پس‌زمینه‌ی اصلی
    "PANEL": "#1c2129",         # پنل‌ها، کارت‌ها و جدول‌ها
    "PANEL_ALT": "#232932",     # ردیف متناوب جدول
    "BORDER": "#333b47",        # کادر پنل‌ها و خطوط جدول
    "INPUT": "#0f1217",         # ورودی‌ها و کادر راهنمای کوتاه
    "INPUT_BORDER": "#3d4756",
    "HEADER": "#2a313c",        # سربرگ جدول و دکمه‌های ثانویه
    "ACCENT": "#0d9488",        # دکمه‌ی اصلی
    "ACCENT_HOVER": "#14b8a6",
    "ACCENT_TEXT": "#2dd4bf",   # مقدارهای نرخ و خط سربرگ
    "TEXT": "#f5f7fa",
    "TEXT_STRONG": "#ffffff",   # عنوان‌ها و مقدارهای مهم
    "TEXT_MUTED": "#aab4c3",    # برچسب کارت‌ها و توضیح‌ها
    "TEXT_HINT": "#7d8898",     # راهنمای کم‌اهمیت
    "SECONDARY_TEXT": "#cbd5e1",
    "WARN": "#fbbf24",          # هشدار
    "SUCCESS": "#22c55e",       # سود
    "DANGER": "#ef4444",        # زیان
    "NEUTRAL": "#e5e7eb",       # صفر
    "DANGER_BG": "#7f1d1d",
    "DANGER_HOVER": "#991b1b",
    "DANGER_TEXT": "#fecaca",
    "RADIUS": "8px",
    "RADIUS_SM": "6px",
}

# این‌ها معنای وضعیت دارند (وضعیت پردازش، رتبه‌ی سیگنال) و جدا از توکن‌های بالا نگه داشته شده‌اند
PENDING_COLOR = "#7d8898"
ERROR_COLOR = "#f87171"

VERDICT_COLORS = {
    "STRONG_BUY": "#22d3a0",
    "BUY": "#4ade80",
    "NEUTRAL": "#fbbf24",
    "SELL": "#fb7185",
    "STRONG_SELL": "#ff4d4f",
}

# رنگ‌های سود و زیان در بخش سود و زیان واقعی (همان توکن‌ها)
GREEN = TOKENS["SUCCESS"]
RED = TOKENS["DANGER"]
NEUTRAL = TOKENS["NEUTRAL"]

STYLESHEET_TEMPLATE = """
QWidget {
    background-color: __BG__;
    color: __TEXT__;
    font-size: __FONT__pt;
}
QFrame#panel, QFrame#card {
    background-color: __PANEL__;
    border: 1px solid __BORDER__;
    border-radius: __RADIUS__;
}
QFrame#panel QTableWidget {
    border: none;
    border-radius: 0px;
}
QLabel {
    background-color: transparent;
}
QLabel#title {
    color: __TEXT_STRONG__;
    font-size: __TITLE__pt;
    font-weight: bold;
}
QLabel#sectionTitle {
    color: __TEXT_STRONG__;
    font-weight: bold;
}
QLabel#cardTitle {
    color: __TEXT_MUTED__;
}
QLabel#cardValue {
    color: __TEXT_STRONG__;
    font-size: __VALUE__pt;
    font-weight: bold;
}
QLabel#rateValue {
    color: __ACCENT_TEXT__;
    font-weight: bold;
}
QLabel#status {
    color: __TEXT_MUTED__;
}
QLabel#hint {
    color: __TEXT_HINT__;
}
QLabel#footer {
    color: __TEXT_MUTED__;
}
QLabel#tip {
    color: __TEXT_MUTED__;
    background-color: __INPUT__;
    border-radius: __RADIUS_SM__;
    padding: 8px;
}
QLabel#disclaimer {
    color: __WARN__;
    padding: 6px 0;
}
QLineEdit {
    background-color: __INPUT__;
    border: 1px solid __INPUT_BORDER__;
    border-radius: __RADIUS_SM__;
    padding: 8px 10px;
    color: __TEXT_STRONG__;
    selection-background-color: __ACCENT_HOVER__;
}
QLineEdit:focus {
    border: 1px solid __ACCENT_TEXT__;
}
QPushButton {
    background-color: __ACCENT__;
    color: __TEXT_STRONG__;
    border: none;
    border-radius: __RADIUS_SM__;
    padding: 8px 22px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: __ACCENT_HOVER__;
}
QPushButton:disabled {
    background-color: #3a4450;
    color: #9aa4b2;
}
QPushButton#buy, QPushButton#sell {
    background-color: __HEADER__;
    color: __SECONDARY_TEXT__;
}
QPushButton#buy:checked {
    background-color: __SUCCESS__;
    color: __TEXT_STRONG__;
}
QPushButton#sell:checked {
    background-color: __DANGER__;
    color: __TEXT_STRONG__;
}
QPushButton#danger {
    background-color: __DANGER_BG__;
    color: __DANGER_TEXT__;
}
QPushButton#danger:hover {
    background-color: __DANGER_HOVER__;
}
QComboBox {
    background-color: __INPUT__;
    border: 1px solid __INPUT_BORDER__;
    border-radius: __RADIUS_SM__;
    padding: 6px 10px;
    color: __TEXT_STRONG__;
    min-width: 120px;
}
QComboBox QAbstractItemView {
    background-color: __INPUT__;
    color: __TEXT_STRONG__;
    selection-background-color: __ACCENT__;
}
QScrollBar:horizontal, QScrollBar:vertical {
    background-color: __PANEL__;
    border: none;
    border-radius: 4px;
}
QScrollBar:horizontal {
    height: 10px;
    margin: 0px;
}
QScrollBar:vertical {
    width: 10px;
    margin: 0px;
}
QScrollBar::handle:horizontal, QScrollBar::handle:vertical {
    background-color: __BORDER__;
    border-radius: 4px;
    min-width: 24px;
    min-height: 24px;
}
QScrollBar::add-line, QScrollBar::sub-line {
    width: 0px;
    height: 0px;
    background: none;
    border: none;
}
QScrollBar::add-page, QScrollBar::sub-page {
    background: none;
}
QTableWidget {
    background-color: __PANEL__;
    alternate-background-color: __PANEL_ALT__;
    gridline-color: __BORDER__;
    border: 1px solid __BORDER__;
    border-radius: __RADIUS_SM__;
    color: __TEXT__;
    font-size: __FONT__pt;
}
QTableWidget::item {
    padding: 8px 12px;
}
QTableWidget::item:selected {
    background-color: #0f766e;
    color: __TEXT_STRONG__;
}
QHeaderView::section {
    background-color: __HEADER__;
    color: __TEXT_STRONG__;
    padding: 10px 12px;
    border: none;
    border-bottom: 2px solid __ACCENT_HOVER__;
    font-weight: bold;
    font-size: __FONT__pt;
}
"""


def build_stylesheet(point_size: int) -> str:
    """یک استایل کامل از روی توکن‌ها می‌سازد؛ هیچ رنگ یا اندازه‌ی دیگری در کد پخش نیست."""
    values = dict(TOKENS)
    values["FONT"] = str(point_size)
    values["TITLE"] = str(point_size + 4)
    values["VALUE"] = str(point_size + 5)
    text = STYLESHEET_TEMPLATE
    for key, value in values.items():
        text = text.replace(f"__{key}__", str(value))
    if re.search(r"__[A-Z_]+__", text):
        raise AssertionError("unreplaced theme token left in stylesheet")
    return text
