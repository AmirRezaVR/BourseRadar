import sys
from dataclasses import dataclass, field

from PySide6.QtCore import QRect, Qt, QThread, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetrics
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFrame,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from src.analysis_service import analyze_symbol_core, parse_symbols
from src.signal_engine import MIN_HISTORY_DAYS, SignalEngine
from src.tsetmc_fetcher import TSETMCFetcher
from gui.action_hint import build_action_hint
from gui.settings import (
    DEFAULT_FONT,
    FONT_LABELS,
    FONT_SIZES,
    load_settings,
    save_settings,
)
from gui.theme import ERROR_COLOR, PENDING_COLOR, VERDICT_COLORS, build_stylesheet
from gui.help_text import HELP_TEXT
from gui.net_profit import NetProfitDialog

COLUMNS = [
    "نماد",
    "نتیجه",
    "قدرت سیگنال",
    "قیمت",
    "محدوده ورود",
    "حد ضرر",
    "هدف",
    "ریسک به پاداش",
    "راهنمای اقدام",
    "آخرین بروزرسانی بازار",
]
ACTION_HINT_COLUMN = COLUMNS.index("راهنمای اقدام")
RESULT_COLUMN = COLUMNS.index("نتیجه")
MARKET_COLUMN = COLUMNS.index("آخرین بروزرسانی بازار")
RESULT_COLUMN_WIDTH = 190
ACTION_HINT_COLUMN_WIDTH = 230

ERROR_TEXT = {
    "no_data": "داده‌ای دریافت نشد",
    "symbol_not_found": "نماد با این نام کوتاه پیدا نشد",
    "data_source_error": "خطا در دریافت داده از TSETMC",
    "insufficient_history": "داده تاریخی کافی نیست",
    "engine_error": "تحلیل انجام نشد",
}

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def to_fa(text: str) -> str:
    return text.translate(_FA_DIGITS).replace(",", "٬")


def fa_money(value) -> str:
    return "—" if value is None else to_fa(f"{value:,.0f}")


@dataclass
class ResultRow:
    cells: list
    state: str = "pending"
    verdict: str = None
    tooltips: dict = field(default_factory=dict)


def _pending_row(symbol: str) -> ResultRow:
    return ResultRow(cells=[symbol, "در انتظار"] + [""] * (len(COLUMNS) - 2))


def _failed_row(symbol: str, text: str, detail: str = "") -> ResultRow:
    tooltips = {1: detail} if detail else {}
    return ResultRow(
        cells=[symbol, text] + [""] * (len(COLUMNS) - 2),
        state="error",
        tooltips=tooltips,
    )


def build_row(symbol: str, result) -> ResultRow:
    if not result.success:
        if result.error == "insufficient_history":
            text = (
                "تاریخچه\u200cی کافی برای تحلیل ندارد؛ "
                f"حداقل {to_fa(str(MIN_HISTORY_DAYS))} جلسه لازم است."
            )
            return _failed_row(symbol, text)
        text = ERROR_TEXT.get(result.error, "خطا")
        return _failed_row(symbol, text, result.error_detail or "")

    rec = result.recommendation

    # Price levels are shown for every verdict; only invalid or hidden-entry cases display '—'.
    if rec.entry_low is None:
        entry_text = "—"
    else:
        entry_text = f"{fa_money(rec.entry_low)} تا {fa_money(rec.entry_high)}"

    ratio = rec.risk_reward_ratio
    ratio_text = "—" if ratio is None else "۱ به " + to_fa(f"{ratio:.1f}")

    warnings = result.warnings_fa or []
    tooltips = {}
    if warnings:
        tooltips[RESULT_COLUMN] = "\n".join(warnings)
    live_note = getattr(result, "live_note_fa", None)
    if live_note:
        tooltips[MARKET_COLUMN] = live_note

    cells = [
        symbol,
        rec.verdict_fa,
        to_fa(f"{rec.signal_strength:.0f}") + "٪",
        fa_money(rec.current_price),
        entry_text,
        fa_money(rec.stop_loss),
        fa_money(rec.target),
        ratio_text,
        build_action_hint(result),
        result.market_update_fa or "",
    ]
    return ResultRow(
        cells=cells,
        state="ok",
        verdict=rec.verdict,
        tooltips=tooltips,
    )


class AnalysisWorker(QThread):
    row_ready = Signal(int, object)
    progress = Signal(int, int)
    finished_all = Signal(int, int)

    def __init__(self, symbols: list):
        super().__init__()
        self.symbols = symbols

    def run(self):
        total = len(self.symbols)
        try:
            fetcher = TSETMCFetcher()
            engine = SignalEngine()
        except Exception as error:
            for index, symbol in enumerate(self.symbols):
                self.row_ready.emit(
                    index, _failed_row(symbol, "خطا در شروع تحلیل", str(error))
                )
            self.finished_all.emit(0, total)
            return

        succeeded = failed = 0
        for index, symbol in enumerate(self.symbols):
            if self.isInterruptionRequested():
                break
            try:
                row = build_row(symbol, analyze_symbol_core(symbol, fetcher, engine))
            except Exception as error:
                row = _failed_row(symbol, "خطای غیرمنتظره", str(error))

            if row.state == "ok":
                succeeded += 1
            else:
                failed += 1
            self.row_ready.emit(index, row)
            self.progress.emit(index + 1, total)

        self.finished_all.emit(succeeded, failed)


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BourseRadar")
        self.worker = None
        self.settings = load_settings()

        self.input = QLineEdit()
        self.input.setPlaceholderText("نماد کوتاه را وارد کنید، مثال: فملی فولاد خودرو")
        self.input.returnPressed.connect(self.start_analysis)

        self.button = QPushButton("تحلیل")
        self.button.clicked.connect(self.start_analysis)

        self.profit_button = QPushButton("سود/زیان واقعی")
        self.profit_button.setToolTip("محاسبه سود یا زیان خالص معاملات واقعی")
        self.profit_button.clicked.connect(self.show_net_profit)

        input_row = QHBoxLayout()
        input_row.setSpacing(10)
        input_row.addWidget(self.input, 1)
        input_row.addWidget(self.button)
        input_row.addWidget(self.profit_button)

        # همان قاب پنل بخش سود و زیان واقعی؛ ورودی و جدول داخل پنل قرار می‌گیرند
        input_panel = QFrame()
        input_panel.setObjectName("panel")
        input_panel_layout = QVBoxLayout(input_panel)
        input_panel_layout.setContentsMargins(12, 12, 12, 12)
        input_panel_layout.addLayout(input_row)

        self.font_box = QComboBox()
        for key in FONT_SIZES:
            self.font_box.addItem(FONT_LABELS[key], key)
        current = self.settings.get("font_size", DEFAULT_FONT)
        if current not in FONT_SIZES:
            current = DEFAULT_FONT
        self.font_box.setCurrentIndex(list(FONT_SIZES).index(current))
        self.font_box.currentIndexChanged.connect(self.change_font)

        self.help_button = QToolButton()
        self.help_button.setText("؟")
        self.help_button.setToolTip("راهنما")
        self.help_button.setFixedHeight(self.font_box.sizeHint().height())
        self.help_button.clicked.connect(self.show_help)

        hint = QLabel(
            "نمادهای کوتاه را با فاصله جدا کنید. نام کامل شرکت پشتیبانی نمی‌شود."
        )
        hint.setObjectName("hint")

        options_row = QHBoxLayout()
        options_row.addWidget(QLabel("اندازه فونت:"))
        options_row.addWidget(self.font_box)
        options_row.addWidget(self.help_button)
        options_row.addStretch(1)
        options_row.addWidget(hint)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(True)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        # راهنمای اقدام هم عرض ثابت دارد؛ اگر جدول از پنجره بزرگ‌تر شد، افقی اسکرول می‌خورد
        header.setSectionResizeMode(ACTION_HINT_COLUMN, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(ACTION_HINT_COLUMN, ACTION_HINT_COLUMN_WIDTH)
        # ستون نتیجه ثابت است و متن بلند در چند خط می‌شکند، تا ستون بیش از حد کشیده نشود
        header.setSectionResizeMode(RESULT_COLUMN, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(RESULT_COLUMN, RESULT_COLUMN_WIDTH)

        self.status = QLabel("")
        self.status.setObjectName("status")

        disclaimer = QLabel(
            "هشدار: این برنامه فقط برای اطلاع‌رسانی است و توصیه‌ی سرمایه‌گذاری نیست. "
            "مسئولیت تصمیم‌های معاملاتی با شماست."
        )
        disclaimer.setObjectName("disclaimer")
        disclaimer.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)
        layout.addWidget(input_panel)
        layout.addLayout(options_row)
        table_panel = QFrame()
        table_panel.setObjectName("panel")
        table_panel_layout = QVBoxLayout(table_panel)
        table_panel_layout.setContentsMargins(6, 6, 6, 6)
        table_panel_layout.addWidget(self.table)
        layout.addWidget(table_panel, 1)
        layout.addWidget(self.status)
        layout.addWidget(disclaimer)

    def change_font(self, index: int):
        key = self.font_box.itemData(index)
        self.settings["font_size"] = key
        save_settings(self.settings)
        apply_font(key)
        for row in range(self.table.rowCount()):
            self._fit_row(row)

    def show_net_profit(self):
        NetProfitDialog(self).exec()

    def show_help(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("راهنمای BourseRadar")
        dialog.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        dialog.setModal(True)

        layout = QVBoxLayout(dialog)
        text = QTextEdit(dialog)
        text.setObjectName("helpText")
        text.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        text.setReadOnly(True)
        text.setPlainText(HELP_TEXT)
        layout.addWidget(text)

        close_button = QPushButton("بستن", dialog)
        close_button.setObjectName("helpCloseButton")
        close_button.clicked.connect(dialog.accept)
        layout.addWidget(close_button)

        dialog.resize(720, 580)
        dialog.exec()

    def start_analysis(self):
        if self.worker and self.worker.isRunning():
            return

        symbols = parse_symbols(self.input.text())
        if not symbols:
            return

        self.table.setRowCount(len(symbols))
        for row, symbol in enumerate(symbols):
            self._set_row(row, _pending_row(symbol))

        self.button.setEnabled(False)
        self.status.setText(f"در حال تحلیل ... ۰ از {to_fa(str(len(symbols)))}")

        self.worker = AnalysisWorker(symbols)
        self.worker.row_ready.connect(self._set_row)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished_all.connect(self._on_done)
        self.worker.start()

    def _fit_row(self, row: int) -> None:
        """ارتفاع ردیف را به اندازه‌ی متن‌های شکسته‌شده‌ی همان ردیف می‌دهد."""
        self.table.resizeRowToContents(row)
        needed = 0
        for col in range(self.table.columnCount()):
            item = self.table.item(row, col)
            if item is None or not item.text():
                continue
            width = max(self.table.columnWidth(col) - 40, 20)
            rect = QFontMetrics(item.font()).boundingRect(
                QRect(0, 0, width, 0),
                int(Qt.TextFlag.TextWordWrap),
                item.text(),
            )
            needed = max(needed, rect.height())
        if needed:
            self.table.setRowHeight(row, max(self.table.rowHeight(row), needed + 28))

    def _set_row(self, row: int, data: ResultRow):
        for col, text in enumerate(data.cells):
            item = QTableWidgetItem(text)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            tip = data.tooltips.get(col)
            if tip:
                item.setToolTip(tip)

            if data.state == "pending":
                item.setForeground(QBrush(QColor(PENDING_COLOR)))
            elif data.state == "error" and col == 1:
                item.setForeground(QBrush(QColor(ERROR_COLOR)))
            elif data.state == "ok" and col == 1 and data.verdict in VERDICT_COLORS:
                item.setForeground(QBrush(QColor(VERDICT_COLORS[data.verdict])))
                font = item.font()
                font.setBold(True)
                item.setFont(font)

            self.table.setItem(row, col, item)
        self._fit_row(row)

    def _on_progress(self, done: int, total: int):
        self.status.setText(
            f"در حال تحلیل ... {to_fa(str(done))} از {to_fa(str(total))}"
        )

    def _on_done(self, succeeded: int, failed: int):
        self.button.setEnabled(True)
        self.status.setText(
            f"تحلیل کامل شد: {to_fa(str(succeeded))} موفق، "
            f"{to_fa(str(failed))} ناموفق."
        )

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()
            self.worker.wait()
        event.accept()


def apply_font(key: str) -> None:
    size = FONT_SIZES.get(key, FONT_SIZES[DEFAULT_FONT])
    app = QApplication.instance()
    if isinstance(app, QApplication):
        app.setStyleSheet(build_stylesheet(size))


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    apply_font(load_settings().get("font_size", DEFAULT_FONT))

    window = MainWindow()
    window.resize(1100, 620)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
