"""График использует float только для отрисовки, расчёты остаются в Decimal."""

from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, MaxNLocator, MultipleLocator

from calculations import SavingsPlan


def build_chart(plan: SavingsPlan) -> Figure:
    figure = Figure(figsize=(9, 4.2), layout="constrained")
    axes = figure.subplots()
    months = [row.month for row in plan.rows]
    balances = [float(row.balance) for row in plan.rows]
    own_money = [float(plan.initial + plan.monthly * row.month) for row in plan.rows]
    single_point = len(months) == 1
    axes.plot(
        months,
        balances,
        color="#19695C",
        linewidth=2.5,
        marker="o" if single_point else None,
        clip_on=not single_point,
        label="С процентами",
    )
    axes.plot(months, own_money, color="#637287", linestyle="--", label="Свои средства")
    axes.axhline(
        float(plan.target), color="#A44A32", linestyle=":", label="Стоимость покупки"
    )
    axes.set_xlabel("Месяцы от начала расчёта")
    axes.set_ylabel("Накопления, ₽")
    axes.set_xlim(0, max(1, plan.months))
    if single_point:
        axes.set_xticks([0])
    else:
        axes.xaxis.set_major_locator(MaxNLocator(integer=True, min_n_ticks=1))
    axes.set_ylim(bottom=0)
    axis_max = axes.get_ylim()[1]
    if axis_max < 0.10:
        axes.yaxis.set_major_locator(MultipleLocator(0.01))
    if axis_max < 10**12:
        tick_format = ",.2f" if axis_max < 10 else ",.0f"
        axes.yaxis.set_major_formatter(
            FuncFormatter(
                lambda value, _: format(value, tick_format)
                .replace(",", " ")
                .replace(".", ",")
            )
        )
    axes.grid(axis="y", alpha=0.2)
    axes.spines[["top", "right"]].set_visible(False)
    axes.legend(loc="best")
    return figure
