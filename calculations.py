"""Помесячная модель: сначала проценты, затем пополнение в конце месяца.

Деньги хранятся в Decimal, проценты округляются каждый месяц до копеек.
Модуль не зависит от Streamlit и Matplotlib.
"""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Literal

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
MAX_AMOUNT = Decimal("1000000000.00")
MAX_RATE = Decimal("100")
MAX_MONTHS = 1200


@dataclass(frozen=True)
class MonthRow:
    """Одна точка графика; месяц 0 — исходные накопления."""

    month: int
    date: date
    contribution: Decimal
    interest: Decimal
    balance: Decimal


@dataclass
class SavingsPlan:
    target: Decimal
    initial: Decimal
    monthly: Decimal
    rows: list[MonthRow]
    status: Literal["reached", "stalled", "limit"]

    @property
    def months(self) -> int:
        return self.rows[-1].month

    @property
    def balance(self) -> Decimal:
        return self.rows[-1].balance

    @property
    def total_contributions(self) -> Decimal:
        """Пополнения за период, без исходных накоплений."""
        return self.monthly * self.months

    @property
    def total_interest(self) -> Decimal:
        with localcontext() as context:
            context.prec = 64
            return self.balance - self.initial - self.total_contributions


def money(value: str | int | float | Decimal) -> Decimal:
    """Перевести ввод в Decimal и округлить до копеек: 1.005 → 1.01.

    str нужен на границе с интерфейсом, чтобы не переносить двоичный хвост float.
    """
    try:
        amount = Decimal(str(value))
        if not amount.is_finite() or amount.copy_abs() > MAX_AMOUNT:
            raise ValueError("Сумма должна быть конечным числом до 1 млрд рублей.")
        with localcontext() as context:
            context.prec = 64
            return amount.quantize(CENT, rounding=ROUND_HALF_UP)
    except InvalidOperation as error:
        raise ValueError("Введите корректную денежную сумму.") from error


def add_months(start: date, months: int) -> date:
    """Календарные месяцы от исходной даты: 31.01 → 28/29.02 → 31.03."""
    if not isinstance(start, date):
        raise ValueError("Нужна корректная дата начала расчёта.")
    if type(months) is not int or months < 0:
        raise ValueError("Число месяцев должно быть целым и неотрицательным.")
    month_index = start.year * 12 + start.month - 1 + months
    year, month_zero_based = divmod(month_index, 12)
    month = month_zero_based + 1
    if year > 9999:
        raise ValueError("Дата окончания выходит за пределы календаря.")
    day = min(start.day, monthrange(year, month)[1])
    return date(year, month, day)


def _validate_inputs(
    target: Decimal,
    initial: Decimal,
    annual_rate: Decimal,
    months: int,
    start: date,
) -> None:
    for value, label in ((target, "Стоимость покупки"), (initial, "Накопления")):
        _validate_amount(value, label)
    if target <= 0:
        raise ValueError("Стоимость покупки должна быть больше нуля.")
    if not isinstance(annual_rate, Decimal) or not annual_rate.is_finite():
        raise ValueError("Ставка должна быть конечным числом Decimal.")
    if not ZERO <= annual_rate <= MAX_RATE:
        raise ValueError("Годовая ставка должна быть от 0 до 100%.")
    if type(months) is not int or not 1 <= months <= MAX_MONTHS:
        raise ValueError(f"Срок должен быть целым числом от 1 до {MAX_MONTHS} месяцев.")
    if not isinstance(start, date):
        raise ValueError("Нужна корректная дата начала расчёта.")


def _validate_amount(value: Decimal, label: str) -> None:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError(f"{label}: нужна конечная сумма Decimal.")
    if not ZERO <= value <= MAX_AMOUNT:
        raise ValueError(f"{label}: допустимы суммы от 0 до 1 млрд рублей.")
    if value != money(value):
        raise ValueError(f"{label}: укажите не больше двух знаков после запятой.")


def _next_month(
    balance: Decimal, monthly: Decimal, annual_rate: Decimal
) -> tuple[Decimal, Decimal]:
    # 64 знака достаточно для заданных ограничений даже при 100% и 1200 месяцах.
    with localcontext() as context:
        context.prec = 64
        interest = (balance * annual_rate / 1200).quantize(CENT, rounding=ROUND_HALF_UP)
        return balance + interest + monthly, interest


def _balance_after(
    initial: Decimal, monthly: Decimal, annual_rate: Decimal, months: int
) -> Decimal:
    balance = initial
    for _ in range(months):
        balance, _ = _next_month(balance, monthly, annual_rate)
    return balance


def calculate_time_to_goal(
    target: Decimal,
    initial: Decimal,
    monthly: Decimal,
    annual_rate: Decimal,
    start: date | None = None,
    max_months: int = MAX_MONTHS,
) -> SavingsPlan:
    """Первый месяц достижения цели либо причина остановки расчёта.

    stalled: баланс не растёт; limit: цели нет в заданном горизонте.
    Горизонт ограничен, поэтому бесконечного цикла не будет.
    """
    start = date.today() if start is None else start
    _validate_inputs(target, initial, annual_rate, max_months, start)
    _validate_amount(monthly, "Ежемесячное пополнение")
    rows = [MonthRow(0, start, ZERO, ZERO, initial)]
    if initial >= target:
        return SavingsPlan(target, initial, monthly, rows, "reached")

    balance = initial
    for month in range(1, max_months + 1):
        new_balance, interest = _next_month(balance, monthly, annual_rate)
        if new_balance == balance:
            return SavingsPlan(target, initial, monthly, rows, "stalled")
        balance = new_balance
        rows.append(
            MonthRow(month, add_months(start, month), monthly, interest, balance)
        )
        if balance >= target:
            return SavingsPlan(target, initial, monthly, rows, "reached")
    return SavingsPlan(target, initial, monthly, rows, "limit")


def calculate_required_monthly(
    target: Decimal,
    initial: Decimal,
    annual_rate: Decimal,
    months: int,
    start: date | None = None,
) -> SavingsPlan:
    """Минимальное пополнение с точностью до копейки к концу заданного срока.

    Бинарный поиск по целому числу копеек использует ту же помесячную модель,
    поэтому учитывает округление процентов. Возвращается график всех months месяцев.
    """
    start = date.today() if start is None else start
    _validate_inputs(target, initial, annual_rate, months, start)
    add_months(start, months)

    shortfall_cents = max(0, int((target - initial) * 100))
    low = 0
    # Без процентов эта сумма уже достаточна; при неотрицательной ставке — тоже.
    high = (shortfall_cents + months - 1) // months
    while low < high:
        middle = (low + high) // 2
        monthly = Decimal(middle) / 100
        balance = _balance_after(initial, monthly, annual_rate, months)
        if balance >= target:
            high = middle
        else:
            low = middle + 1

    monthly = Decimal(low) / 100
    rows = [MonthRow(0, start, ZERO, ZERO, initial)]
    balance = initial
    for month in range(1, months + 1):
        balance, interest = _next_month(balance, monthly, annual_rate)
        rows.append(
            MonthRow(month, add_months(start, month), monthly, interest, balance)
        )
    return SavingsPlan(target, initial, monthly, rows, "reached")
