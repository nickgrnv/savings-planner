"""Локальный интерфейс: python -m streamlit run app.py."""

from datetime import date
from decimal import Decimal

import streamlit as st

from calculations import (
    MAX_AMOUNT,
    MAX_MONTHS,
    SavingsPlan,
    calculate_required_monthly,
    calculate_time_to_goal,
    money,
)
from charts import build_chart


def format_money(value: Decimal) -> str:
    return f"{value:,.2f}".replace(",", " ").replace(".", ",") + " ₽"


def show_result(plan: SavingsPlan, mode: str) -> None:
    if plan.initial >= plan.target:
        st.success("Цель уже достигнута: текущих накоплений достаточно для покупки.")
    elif plan.status == "stalled":
        if plan.initial == 0:
            advice = "Укажите начальные накопления или добавьте ежемесячное пополнение."
        else:
            advice = (
                "Проценты за месяц составляют 0,00 ₽ после округления. "
                "Добавьте ежемесячное пополнение."
            )
        st.warning(
            f"При этих условиях цель недостижима, поскольку баланс не растёт. {advice}"
        )
    elif plan.status == "limit":
        st.warning(
            f"Цель не достигнута за {plan.months} месяцев. "
            "Это предел расчёта, а не доказательство недостижимости цели. "
            "Увеличьте пополнение или уменьшите стоимость покупки."
        )
    elif mode == "Когда получится накопить":
        st.success(
            f"Цель будет достигнута через {plan.months} мес. "
            f"Расчётная дата: {plan.rows[-1].date:%d.%m.%Y}."
        )
    else:
        st.success(
            f"Чтобы достичь цели за {plan.months} мес., пополняйте счёт "
            f"на {format_money(plan.monthly)} в конце каждого месяца."
        )

    first, second, third = st.columns(3)
    if mode == "Сколько нужно откладывать":
        first.metric("Пополнение в месяц", format_money(plan.monthly))
    else:
        first.metric(
            "Месяцев до цели", str(plan.months) if plan.status == "reached" else "—"
        )
    second.metric("Итоговая сумма", format_money(plan.balance))
    third.metric("Начисленные проценты", format_money(plan.total_interest))
    st.caption(
        f"На старте: {format_money(plan.initial)} · "
        f"Пополнения за период: {format_money(plan.total_contributions)}"
    )
    st.pyplot(build_chart(plan))
    st.caption(
        "Сплошная линия — накопления с процентами; штриховая — исходная сумма "
        "и пополнения; пунктирная — цель. Точные суммы приведены в таблице."
    )
    with st.expander("Помесячный расчёт"):
        st.dataframe(
            [
                {
                    "Месяц": row.month,
                    "Дата": row.date.strftime("%d.%m.%Y"),
                    "Пополнение": format_money(row.contribution),
                    "Проценты за месяц": format_money(row.interest),
                    "Баланс": format_money(row.balance),
                }
                for row in plan.rows
            ],
            hide_index=True,
        )


def main() -> None:
    st.set_page_config(page_title="Планировщик накоплений", page_icon="🪙")
    st.title("Планировщик накоплений")
    st.write(
        "Рассчитайте срок покупки или сумму, которую нужно откладывать каждый месяц."
    )
    mode = st.radio(
        "Что хотите узнать?",
        ["Когда получится накопить", "Сколько нужно откладывать"],
        key="mode",
    )
    # Streamlit удаляет состояние скрытого виджета. Сохраняем его при смене режима.
    hidden_field = "months" if mode == "Когда получится накопить" else "monthly"
    if hidden_field in st.session_state:
        st.session_state[hidden_field] = st.session_state[hidden_field]
    with st.form("plan_form"):
        left, right = st.columns(2)
        target = left.number_input(
            "Стоимость покупки, ₽",
            min_value=0.0,
            max_value=float(MAX_AMOUNT),
            value=100000.0,
            step=1000.0,
            format="%.2f",
            key="target",
        )
        initial = right.number_input(
            "Текущие накопления, ₽",
            min_value=0.0,
            max_value=float(MAX_AMOUNT),
            value=20000.0,
            step=1000.0,
            format="%.2f",
            key="initial",
        )
        annual_rate = left.number_input(
            "Годовая ставка, %",
            min_value=0.0,
            max_value=100.0,
            value=12.0,
            step=0.1,
            format="%.2f",
            key="annual_rate",
        )
        start = right.date_input(
            "Дата начала расчёта",
            value=date.today(),
            min_value=date(1900, 1, 1),
            max_value=date(2100, 12, 31),
            key="start",
        )
        if mode == "Когда получится накопить":
            monthly = st.number_input(
                "Ежемесячное пополнение, ₽",
                min_value=0.0,
                max_value=float(MAX_AMOUNT),
                value=10000.0,
                step=1000.0,
                format="%.2f",
                key="monthly",
            )
            months = None
        else:
            months = st.number_input(
                "Желаемый срок, месяцев",
                min_value=1,
                max_value=MAX_MONTHS,
                value=12,
                step=1,
                key="months",
            )
            monthly = None
        submitted = st.form_submit_button("Рассчитать", type="primary")

    with st.expander("Как считаем"):
        st.write(
            "Сначала начисляем проценты на остаток за месяц, округляем их до "
            "копеек, затем добавляем пополнение. Месячная ставка — годовая / 12. "
            "Пополнение начинает приносить проценты со следующего месяца. "
            "День каждого платежа совпадает с днём начала расчёта. Если в месяце "
            "нет такого дня, берём его последний день."
        )
        st.caption(
            "Модель использует постоянную ставку и стоимость покупки. "
            "Налоги, инфляция, комиссии и ежедневное начисление не учитываются. "
            f"Предел расчёта — {MAX_MONTHS} месяцев (100 лет)."
        )

    if not submitted:
        st.info("Введите условия и нажмите «Рассчитать».")
        return
    try:
        if mode == "Когда получится накопить":
            plan = calculate_time_to_goal(
                money(target),
                money(initial),
                money(monthly),
                Decimal(str(annual_rate)),
                start,
            )
        else:
            plan = calculate_required_monthly(
                money(target),
                money(initial),
                Decimal(str(annual_rate)),
                months,
                start,
            )
    except ValueError as error:
        st.error(str(error))
        return
    show_result(plan, mode)


if __name__ == "__main__":
    main()
