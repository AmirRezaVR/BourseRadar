"""
محاسبه سود خالص معاملات بورس؛ به‌صورت یک پنجره‌ی جداگانه از داخل BourseRadar باز می‌شود.
منطق محاسبه همان است که در برنامه‌ی مستقل بود: FIFO، کارمزد خرید و کارمزد و مالیات فروش.
"""
import re
from collections import deque

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from gui.theme import GREEN, NEUTRAL, RED
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

# ---- نرخ‌های ثابت بورس تهران ----
# خرید: ۰٫۳۷۱۲٪ = کارگزاری + بورس + سپرده‌گذاری + فناوری + حق نظارت
BUY_FEE_RATE = 0.003712
# فروش: ۰٫۸۸٪ = ۰٫۳۸٪ کارمزد + ۰٫۵٪ مالیات مقطوع
SELL_FEE_RATE = 0.0088

FA_TO_EN = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")

GUIDE_HTML = """
<div dir="rtl" style="font-size:10.5pt; line-height:1.9; color:#e5e7eb;">

<h2 style="color:#f8fafc; margin-bottom:4px;">راهنمای استفاده</h2>
<p style="color:#8b96ab;">این برنامه سود خالص را بر اساس معاملات <b>انجام‌شده</b> محاسبه می‌کند. کارمزد و مالیات را خودش حساب می‌کند.</p>

<h3 style="color:#93c5fd;">۱. فقط معاملات انجام‌شده را وارد کنید</h3>
<p>سفارش‌هایی که هنوز انجام نشده‌اند یا لغو شده‌اند را وارد نکنید. فقط ردیف‌هایی را وارد کنید که در جدول تراکنش‌ها ثبت شده‌اند.</p>

<h3 style="color:#93c5fd;">۲. قیمت را از ستون «قیمت» تراکنش‌ها بردارید</h3>
<p>قیمت سفارش با قیمت انجام‌شده فرق دارد. همیشه <b>قیمت انجام‌شده</b> را وارد کنید، نه قیمتی که در کارت سفارش نوشته شده است.</p>

<h3 style="color:#93c5fd;">۳. کجا قیمت‌ها را پیدا کنم؟</h3>
<p>در برنامه کارگزاری مفید، به بخش <b>«نمادهای فروخته‌شده»</b> بروید و نماد مورد نظر را باز کنید. جدول تراکنش‌های آن نماد را می‌بینید. ستون‌های <b>نوع</b>، <b>تعداد</b> و <b>قیمت</b> همان چیزی هستند که باید در این برنامه وارد کنید. قیمت را از ستون «قیمت» همین جدول بردارید.</p>

<h3 style="color:#93c5fd;">۴. تعداد را از ستون «تعداد» بردارید</h3>
<p>اگر یک سفارش در چند مرحله انجام شد، هر مرحله را جدا وارد کنید. برای مثال، ۱٬۰۰۰ سهم با یک قیمت و ۱٬۰۰۰ سهم با قیمت دیگر، دو ردیف جدا هستند.</p>

<h3 style="color:#93c5fd;">۵. معاملات را به ترتیب زمانی وارد کنید</h3>
<p>اول خرید، بعد فروش. برنامه نمی‌گذارد بیشتر از سهامی که خریده‌اید بفروشید.</p>

<h3 style="color:#93c5fd;">مثال واقعی: اهرم</h3>
<table cellspacing="0" cellpadding="7" style="border-collapse:collapse; width:100%;">
<tr style="background:#1c2435; color:#94a3b8;">
  <th align="center">نوع</th><th align="center">تعداد</th>
  <th align="center">قیمت وارد کنید</th>
</tr>
<tr>
  <td align="center" style="color:#22c55e;">خرید</td><td align="center">2000</td>
  <td align="center"><b>111897</b></td>
</tr>
<tr style="background:#111827;">
  <td align="center" style="color:#ef4444;">فروش</td><td align="center">2000</td>
  <td align="center"><b>116729</b></td>
</tr>
</table>

<p style="color:#fca5a5;">در کارت سفارش فروش، قیمت <b>116000</b> دیده می‌شود. این <b>قیمت ثبت سفارش</b> است، نه معامله انجام‌شده. کارت سفارش قیمت انجام‌شده را نشان نمی‌دهد و اطلاعات آن کامل نیست.</p>
<p style="color:#fca5a5;">قیمت انجام‌شده را از <b>جدول تراکنش‌ها</b> بردارید: قیمت <b>116729</b>. همین عدد را در برنامه وارد کنید.</p>

<h3 style="color:#93c5fd;">نکته درباره نتیجه</h3>
<p>سودی که در برنامه کارگزاری دیده می‌شود بدون کارمزد و مالیات است. سود «خالص» این برنامه بعد از کسر کارمزد و مالیات محاسبه می‌شود. سهامی که هنوز فروخته نشده، در سود محاسبه نمی‌شود.</p>

</div>
"""


# ----------------------- محاسبه -----------------------
def calculate(trades):
    """
    trades: لیست دیکشنری با کلیدهای side ('buy'/'sell')، qty، price، time
    خروجی: (لیست فروش‌ها، خلاصه)
    """
    lots = deque()  # خریدهای باز: [تعداد باقی‌مانده، قیمت خرید]
    sales = []
    summary = {"gross": 0.0, "fees": 0.0, "net": 0.0, "open_qty": 0}

    for i, t in enumerate(trades, start=1):
        qty, price = t["qty"], t["price"]
        if t["side"] == "buy":
            lots.append([qty, price])
            continue

        available = sum(lot[0] for lot in lots)
        if qty > available:
            raise ValueError(
                f"ردیف {i}: فروش {qty:,} سهم بیشتر از سهام باز ({available:,}) است.\n"
                "ابتدا خرید همان سهام را ثبت کنید."
            )

        value = qty * price
        remaining, buy_value, buy_fee = qty, 0.0, 0.0
        while remaining:  # FIFO: اول خریدهای قدیمی‌تر فروخته می‌شوند
            lot = lots[0]
            take = min(lot[0], remaining)
            buy_value += take * lot[1]
            buy_fee += take * lot[1] * BUY_FEE_RATE
            lot[0] -= take
            remaining -= take
            if lot[0] == 0:
                lots.popleft()

        sell_fee = value * SELL_FEE_RATE
        gross = value - buy_value
        fees = buy_fee + sell_fee
        net = gross - fees
        sales.append(
            {
                "qty": qty,
                "price": price,
                "gross": gross,
                "fees": fees,
                "net": net,
            }
        )
        summary["gross"] += gross
        summary["fees"] += fees
        summary["net"] += net

    summary["open_qty"] = sum(lot[0] for lot in lots)
    return sales, summary


def real_profit_report(trades):
    """
    گزارش سود/زیان واقعی یک نماد. calculate را تغییر نمی‌دهد؛ هزینه هر فروش
    از خروجی همان تابع بازسازی می‌شود:
      ارزش فروش = تعداد × قیمت
      کارمزد فروش = ارزش فروش × SELL_FEE_RATE
      کارمزد خرید = کارمزد کل − کارمزد فروش
      هزینه تمام‌شده = (ارزش فروش − سود ناخالص) + کارمزد خرید
    خروجی: دیکشنری با فروش‌ها، جمع‌ها و سهام باز. اگر معاملات نامعتبر باشد ValueError می‌دهد.
    """
    sales, s = calculate(trades)

    rows = []
    total_cost = 0.0
    for sale in sales:
        value = sale["qty"] * sale["price"]
        sell_fee = value * SELL_FEE_RATE
        buy_fee = sale["fees"] - sell_fee
        buy_value = value - sale["gross"]
        cost = buy_value + buy_fee
        total_cost += cost
        rows.append(
            {
                "qty": sale["qty"],
                "price": sale["price"],
                "cost": cost,
                "buy_fee": buy_fee,
                "sell_fee": sell_fee,
                "net": sale["net"],
            }
        )

    # هزینه کل خریدها (شامل کارمزد خرید) منهای هزینه فروخته‌شده = هزینه سهام باز
    buy_total = sum(
        t["qty"] * t["price"] * (1 + BUY_FEE_RATE) for t in trades if t["side"] == "buy"
    )
    open_qty = s["open_qty"]
    open_cost = buy_total - total_cost if open_qty else 0.0

    return {
        "sales": rows,
        "net": s["net"],
        "gross": s["gross"],
        "fees": s["fees"],
        "cost": total_cost,
        "pct": s["net"] / total_cost * 100 if total_cost else None,
        "open_qty": open_qty,
        "open_cost": open_cost,
        "open_avg": open_cost / open_qty if open_qty else 0.0,
    }


# ----------------------- قالب‌بندی -----------------------
def fmt(number):
    """عدد با جداکننده هزارگان و ارقام انگلیسی، مثلاً 12,345."""
    return f"{round(number):,}"


# ----------------------- ابزارهای کمکی -----------------------
class NumberInput(QLineEdit):
    """فیلد عدد: فقط رقم می‌پذیرد و هنگام تایپ سه‌رقم‌سه‌رقم جدا می‌کند."""

    def __init__(self, placeholder):
        super().__init__()
        self.setPlaceholderText(placeholder)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(36)
        self.textEdited.connect(self._format)

    def _format(self, text):
        digits = re.sub(r"\D", "", text.translate(FA_TO_EN))
        self.setText(fmt(int(digits)) if digits else "")

    def value(self):
        digits = re.sub(r"\D", "", self.text().translate(FA_TO_EN))
        return int(digits) if digits else 0


def make_table(headers, min_height=100):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    table.horizontalHeader().setHighlightSections(False)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    table.setMinimumHeight(min_height)
    return table


def centered(text, color=None):
    item = QTableWidgetItem(text)
    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
    if color:
        item.setForeground(QColor(color))
    return item


class Panel(QFrame):
    """کادر بخش با عنوان داخل خودش؛ جای عنوان بریده نمی‌شود."""

    def __init__(self, title, content):
        super().__init__()
        self.setObjectName("panel")
        head = QLabel(title)
        head.setObjectName("sectionTitle")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 14, 18, 16)
        outer.setSpacing(10)
        outer.addWidget(head)
        outer.addLayout(content)


def make_card(title):
    frame = QFrame()
    frame.setObjectName("card")
    title_label = QLabel(title)
    title_label.setObjectName("cardTitle")
    value_label = QLabel("0")
    value_label.setObjectName("cardValue")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(12, 12, 12, 12)
    layout.addWidget(title_label, alignment=Qt.AlignmentFlag.AlignCenter)
    layout.addWidget(value_label, alignment=Qt.AlignmentFlag.AlignCenter)
    return frame, value_label


# ----------------------- تب هر نماد -----------------------
class SymbolTab(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        self.trades = []

        # ---- دکمه‌های خرید و فروش ----
        self.buy_btn = QPushButton("خرید")
        self.buy_btn.setObjectName("buy")
        self.buy_btn.setCheckable(True)
        self.buy_btn.setChecked(True)
        self.buy_btn.setFixedHeight(38)
        self.sell_btn = QPushButton("فروش")
        self.sell_btn.setObjectName("sell")
        self.sell_btn.setCheckable(True)
        self.sell_btn.setFixedHeight(38)
        self.side_group = QButtonGroup(self)
        self.side_group.addButton(self.buy_btn)
        self.side_group.addButton(self.sell_btn)
        side_row = QHBoxLayout()
        side_row.setSpacing(8)
        side_row.addWidget(self.buy_btn)
        side_row.addWidget(self.sell_btn)

        # ---- فیلدهای ورود ----
        self.qty = NumberInput("مثلاً 2000")
        self.price = NumberInput("مثلاً 116729")
        for field in (self.qty, self.price):
            field.returnPressed.connect(self.add_trade)

        add_btn = QPushButton("افزودن معامله")
        add_btn.setObjectName("primary")
        add_btn.setFixedHeight(40)
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.clicked.connect(self.add_trade)

        tip = QLabel(
            "قیمت را از ستون «قیمت» جدول تراکنش‌ها وارد کنید، نه قیمت سفارش. "
            "برای جزئیات، دکمه «راهنما» را بزنید."
        )
        tip.setObjectName("tip")
        tip.setWordWrap(True)
        tip.setMinimumHeight(44)

        form = QGridLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(8)
        form.addWidget(QLabel("نوع معامله"), 0, 0)
        form.addLayout(side_row, 0, 1)
        form.addWidget(QLabel("تعداد سهم"), 1, 0)
        form.addWidget(self.qty, 1, 1)
        form.addWidget(QLabel("قیمت انجام‌شده"), 2, 0)
        form.addWidget(self.price, 2, 1)
        form.addWidget(tip, 3, 0, 1, 2)
        form.addWidget(add_btn, 4, 0, 1, 2)
        input_panel = Panel("1. ثبت معامله", form)

        # ---- لیست معاملات ----
        self.trades_table = make_table(
            ["ردیف", "نوع", "تعداد", "قیمت"], min_height=110
        )
        delete_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Delete), self.trades_table)
        delete_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        delete_shortcut.activated.connect(self.delete_selected)

        del_btn = QPushButton("حذف ردیف انتخابی  (Delete)")
        del_btn.setObjectName("danger")
        del_btn.setFixedHeight(38)
        del_btn.clicked.connect(self.delete_selected)
        clear_btn = QPushButton("پاک کردن همه")
        clear_btn.setFixedHeight(38)
        clear_btn.clicked.connect(self.clear_all)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addWidget(del_btn)
        btn_row.addWidget(clear_btn)

        list_layout = QVBoxLayout()
        list_layout.setSpacing(8)
        list_layout.addWidget(self.trades_table, 1)
        list_layout.addLayout(btn_row)
        list_panel = Panel("2. لیست معاملات", list_layout)

        # ---- نتیجه ----
        self.net_card, self.net_value = make_card("سود خالص کل")
        self.gross_card, self.gross_value = make_card("سود ناخالص")
        self.fees_card, self.fees_value = make_card("کارمزد و مالیات")
        self.open_card, self.open_value = make_card("سهام هنوز باز")

        cards = QGridLayout()
        cards.setSpacing(12)
        cards.addWidget(self.net_card, 0, 0)
        cards.addWidget(self.gross_card, 0, 1)
        cards.addWidget(self.fees_card, 1, 0)
        cards.addWidget(self.open_card, 1, 1)

        self.no_sales = QLabel(
            "هنوز فروشی ثبت نشده است.\nسود هر فروش بعد از ثبت آن نشان داده می‌شود."
        )
        self.no_sales.setObjectName("hint")
        self.no_sales.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.sales = make_table(
            [
                "تعداد",
                "قیمت فروش",
                "سود ناخالص",
                "کارمزد و مالیات",
                "سود خالص",
            ],
            min_height=160,
        )

        result_layout = QVBoxLayout()
        result_layout.setSpacing(12)
        result_layout.addLayout(cards)
        result_layout.addWidget(self.no_sales, 1)
        result_layout.addWidget(self.sales, 1)
        result_panel = Panel("3. نتیجه", result_layout)

        # ---- چیدمان: ورودی و لیست سمت راست، نتیجه سمت چپ ----
        right = QVBoxLayout()
        right.setSpacing(14)
        right.addWidget(input_panel)
        right.addWidget(list_panel, 1)

        main = QHBoxLayout(self)
        main.setContentsMargins(14, 14, 14, 14)
        main.setSpacing(14)
        main.addLayout(right, 4)
        main.addWidget(result_panel, 6)

        self.refresh()

    def warn(self, message):
        QMessageBox.warning(self, "خطا", message)

    # ---- عملیات ----
    def add_trade(self):
        qty, price = self.qty.value(), self.price.value()
        if qty <= 0 or price <= 0:
            self.warn("لطفاً تعداد و قیمت انجام‌شده را وارد کنید.")
            return

        trade = {
            "side": "buy" if self.buy_btn.isChecked() else "sell",
            "qty": qty,
            "price": price,
        }
        candidate = self.trades + [trade]
        try:
            calculate(candidate)
        except ValueError as e:
            self.warn(str(e))
            return

        self.trades = candidate
        self.qty.clear()
        self.price.clear()
        self.qty.setFocus()
        self.refresh()

    def delete_selected(self):
        rows = {i.row() for i in self.trades_table.selectedIndexes()}
        if not rows:
            return
        candidate = [t for i, t in enumerate(self.trades) if i not in rows]
        try:
            calculate(candidate)
        except ValueError as e:
            self.warn("حذف این ردیف باعث نامعتبر شدن معاملات بعدی می‌شود:\n" + str(e))
            return
        self.trades = candidate
        self.refresh()

    def clear_all(self):
        if not self.trades:
            return
        answer = QMessageBox.question(
            self,
            "تأیید",
            "همه معاملات این نماد پاک شود؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.trades = []
            self.refresh()

    # ---- به‌روزرسانی نمایش ----
    def refresh(self):
        self.refresh_trades_table()
        self.refresh_results()

    def refresh_trades_table(self):
        self.trades_table.setRowCount(len(self.trades))
        for r, t in enumerate(self.trades):
            is_buy = t["side"] == "buy"
            self.trades_table.setItem(r, 0, centered(str(r + 1)))
            self.trades_table.setItem(
                r, 1, centered("خرید" if is_buy else "فروش", GREEN if is_buy else RED)
            )
            self.trades_table.setItem(r, 2, centered(fmt(t["qty"])))
            self.trades_table.setItem(r, 3, centered(fmt(t["price"])))

    def refresh_results(self):
        sales, s = calculate(self.trades)
        net = s["net"]

        # سود صفر یا بدون معامله رنگ خنثی دارد
        if not self.trades or round(net) == 0:
            color = NEUTRAL
        else:
            color = GREEN if net > 0 else RED
        self.net_value.setText(fmt(net))
        self.net_value.setStyleSheet(f"color: {color};")
        self.gross_value.setText(fmt(s["gross"]))
        self.fees_value.setText(fmt(s["fees"]))
        self.open_value.setText(f"{s['open_qty']:,} سهم")

        self.sales.setRowCount(len(sales))
        for r, sale in enumerate(sales):
            net_color = GREEN if sale["net"] >= 0 else RED
            self.sales.setItem(r, 0, centered(fmt(sale["qty"])))
            self.sales.setItem(r, 1, centered(fmt(sale["price"])))
            self.sales.setItem(r, 2, centered(fmt(sale["gross"])))
            self.sales.setItem(r, 3, centered(fmt(sale["fees"])))
            self.sales.setItem(r, 4, centered(fmt(sale["net"]), net_color))

        self.no_sales.setVisible(not sales)
        self.sales.setVisible(bool(sales))


# ----------------------- راهنما -----------------------
class GuideDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("راهنمای استفاده")
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(660, min(720, screen.height() - 80))

        browser = QTextBrowser()
        browser.setOpenExternalLinks(False)
        browser.setHtml(GUIDE_HTML)

        close_btn = QPushButton("بستن")
        close_btn.setObjectName("primary")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        layout.addWidget(browser, 1)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignLeft)


def value_color(value):
    """سبز برای سود، قرمز برای زیان و خاکستری برای صفر (هم‌راستا با بقیه برنامه)."""
    if round(value) == 0:
        return NEUTRAL
    return GREEN if value > 0 else RED


# ----------------------- پنجره‌ی سود خالص -----------------------
class NetProfitDialog(QDialog):
    """پنجره‌ی اصلی محاسبه سود خالص؛ هر نماد در یک تب جداگانه."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("محاسبه سود خالص معاملات بورس")

        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1300, screen.width() - 40), min(820, screen.height() - 60))

        title = QLabel("محاسبه سود خالص معاملات بورس")
        title.setObjectName("title")
        subtitle = QLabel("هر نماد را در تب جداگانه ثبت کنید؛ نتیجه با هر تغییر به‌روز می‌شود.")
        subtitle.setObjectName("hint")
        title_block = QVBoxLayout()
        title_block.setSpacing(4)
        title_block.addWidget(title)
        title_block.addWidget(subtitle)

        guide_btn = QPushButton("؟  راهنما")
        guide_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        guide_btn.clicked.connect(self.show_guide)

        new_btn = QPushButton("＋  نماد جدید")
        new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        new_btn.clicked.connect(self.new_symbol)

        header = QHBoxLayout()
        header.setSpacing(18)
        header.addLayout(title_block)
        header.addWidget(self._rates_card())
        header.addStretch()
        header.addWidget(guide_btn)
        header.addWidget(new_btn)

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.remove_symbol)

        self.empty = QLabel("هنوز نمادی ثبت نشده است.\nبرای شروع روی «نماد جدید» بزنید.")
        self.empty.setObjectName("hint")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)

        footer = QLabel(
            "اعداد بر اساس واحد قیمت برنامه کارگزاری است (معمولاً ریال). "
            "سهام باز تا زمان فروش در سود محاسبه نمی‌شود. "
            "این بخش فعلاً برای سهام بورس تهران است."
        )
        footer.setObjectName("hint")
        footer.setWordWrap(True)

        root = QVBoxLayout()
        root.setContentsMargins(20, 14, 20, 10)
        root.setSpacing(10)
        root.addLayout(header)
        root.addWidget(self.tabs, 1)
        root.addWidget(self.empty, 1)
        root.addWidget(footer)

        central = QWidget()
        central.setLayout(root)

        # اگر محتوا در ارتفاع پنجره جا نشد، داخل پنجره اسکرول می‌خورد
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(central)

        close_btn = QPushButton("بستن")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 8, 16, 12)
        outer.addWidget(scroll, 1)
        outer.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignLeft)

        self._update_empty()

    def _rates_card(self):
        card = QFrame()
        card.setObjectName("card")
        grid = QGridLayout(card)
        grid.setContentsMargins(16, 10, 16, 10)
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(4)

        head = QLabel("نرخ کارمزد (ثابت، بورس تهران)")
        head.setObjectName("cardTitle")
        grid.addWidget(head, 0, 0, 1, 2)
        grid.addWidget(QLabel("کارمزد خرید"), 1, 0)
        grid.addWidget(self._rate_value(f"{BUY_FEE_RATE * 100:.4f}%"), 1, 1)
        grid.addWidget(QLabel("کارمزد فروش + مالیات"), 2, 0)
        grid.addWidget(self._rate_value(f"{SELL_FEE_RATE * 100:.2f}%"), 2, 1)

        note = QLabel("مالیات مقطوع فروش 0.5% است")
        note.setObjectName("hint")
        grid.addWidget(note, 3, 0, 1, 2)
        return card

    @staticmethod
    def _rate_value(text):
        label = QLabel(text)
        label.setObjectName("rateValue")
        return label

    def show_guide(self):
        GuideDialog(self).exec()

    def new_symbol(self):
        name, ok = QInputDialog.getText(self, "نماد جدید", "نام نماد (مثلاً اهرم):")
        name = name.strip()
        if not ok or not name:
            return
        tab = SymbolTab()
        index = self.tabs.addTab(tab, name)
        self.tabs.setCurrentIndex(index)
        self._update_empty()

    def remove_symbol(self, index):
        tab = self.tabs.widget(index)
        if tab.trades:
            answer = QMessageBox.question(
                self,
                "تأیید",
                f"نماد «{self.tabs.tabText(index)}» با {len(tab.trades)} معامله حذف شود؟",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.tabs.removeTab(index)
        tab.deleteLater()
        self._update_empty()

    def _update_empty(self):
        has_tabs = self.tabs.count() > 0
        self.tabs.setVisible(has_tabs)
        self.empty.setVisible(not has_tabs)
