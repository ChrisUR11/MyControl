"""Motor de análisis de tendencias y predicciones financieras en colones (₡).

Principio clave de las predicciones:
- Separamos los **gastos fijos** (alquiler, recibos, mensualidades) de los
  **gastos variables diarios** (supermercado, salidas, compras).
- Así, pagar el alquiler el día 2 del mes NO distorsiona el promedio diario
  como si fueras a pagar alquiler todos los días.
- Todos los textos generados usan lenguaje cotidiano, claro y motivador.
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from app.services.fixed_expense_service import (
    FixedExpense,
    build_fixed_month_report,
)
from app.services.transaction_service import Transaction, summarize_month
from app.utils.dates import (
    format_month_label,
    format_short_month_label,
    shift_month_key,
)
from app.utils.formatting import format_crc


@dataclass(slots=True)
class CategorySlice:
    """Participación de una categoría dentro del total del mes."""

    category: str
    amount: float
    count: int
    share_pct: float


@dataclass(slots=True)
class MonthPoint:
    """Totales de un mes dentro de una serie histórica."""

    month_key: str
    short_label: str
    full_label: str
    income: float
    expense: float
    balance: float


@dataclass(slots=True)
class TrendsReport:
    """Datos listos para dibujar la pantalla de Tendencias."""

    selected_month: str
    history: list[MonthPoint]
    expense_by_category: list[CategorySlice]
    expense_by_method: list[CategorySlice]
    daily_days: list[str]
    daily_expenses: list[float]
    current_income: float
    current_expense: float
    current_balance: float
    savings_rate_pct: Optional[float]
    vs_prev_expense_diff: Optional[float]
    vs_prev_message: str
    top_category_message: str


@dataclass(slots=True)
class FutureMonthForecast:
    """Estimación mensual para los próximos meses."""

    month_key: str
    short_label: str
    full_label: str
    expected_income: float
    fixed_commitment: float
    estimated_variable: float

    @property
    def expected_expense(self) -> float:
        return self.fixed_commitment + self.estimated_variable

    @property
    def expected_savings(self) -> float:
        return self.expected_income - self.expected_expense


@dataclass(slots=True)
class PredictionReport:
    """Proyección inteligente de cierre del mes actual y próximos 3 meses."""

    month_key: str
    days_in_month: int
    days_elapsed: int
    days_remaining: int
    income_so_far: float
    projected_income: float
    using_historical_income: bool
    spent_so_far: float
    fixed_paid_so_far: float
    variable_spent_so_far: float
    pending_fixed_amount: float
    pending_fixed_count: int
    daily_variable_pace: float
    projected_remaining_variable: float
    projected_total_expense: float
    projected_end_balance: float
    safe_daily_allowance: float
    status_tone: str  # 'positive' | 'warning' | 'negative'
    headline: str
    tips: list[str] = field(default_factory=list)
    next_months: list[FutureMonthForecast] = field(default_factory=list)


def _build_slices(pairs: dict[str, tuple[float, int]]) -> list[CategorySlice]:
    total = sum(amt for amt, _ in pairs.values())
    if total <= 0:
        return []
    slices = [
        CategorySlice(
            category=name,
            amount=round(amt, 2),
            count=cnt,
            share_pct=round((amt / total) * 100.0, 1),
        )
        for name, (amt, cnt) in pairs.items()
        if amt > 0
    ]
    slices.sort(key=lambda s: s.amount, reverse=True)
    return slices


def build_trends_report(
    grouped_txs: dict[str, list[Transaction]],
    ordered_months: list[str],
    selected_month: str,
) -> TrendsReport:
    """Calcula series mensuales, distribución por categorías y curva diaria."""
    history: list[MonthPoint] = []
    for mk in ordered_months:
        txs = grouped_txs.get(mk, [])
        s = summarize_month(txs)
        history.append(
            MonthPoint(
                month_key=mk,
                short_label=format_short_month_label(mk),
                full_label=format_month_label(mk),
                income=round(s.total_income, 2),
                expense=round(s.total_expense, 2),
                balance=round(s.balance, 2),
            )
        )

    cur_txs = grouped_txs.get(selected_month, [])
    cur_summary = summarize_month(cur_txs)

    cat_acc: dict[str, tuple[float, int]] = defaultdict(lambda: (0.0, 0))
    method_acc: dict[str, tuple[float, int]] = defaultdict(lambda: (0.0, 0))

    year_s, month_s = selected_month.split("-")
    year_num, month_num = int(year_s), int(month_s)
    last_day = calendar.monthrange(year_num, month_num)[1]
    daily_totals = [0.0] * last_day

    for tx in cur_txs:
        if tx.kind == "expense":
            prev_amt, prev_cnt = cat_acc[tx.category]
            cat_acc[tx.category] = (prev_amt + tx.amount, prev_cnt + 1)

            m_amt, m_cnt = method_acc[tx.payment_method]
            method_acc[tx.payment_method] = (m_amt + tx.amount, m_cnt + 1)

            try:
                day_idx = int(tx.tx_date.split("-")[2]) - 1
                if 0 <= day_idx < last_day:
                    daily_totals[day_idx] += tx.amount
            except (IndexError, ValueError):
                pass

    cat_slices = _build_slices(cat_acc)
    method_slices = _build_slices(method_acc)

    savings_rate: Optional[float] = None
    if cur_summary.total_income > 0:
        savings_rate = round(
            (cur_summary.balance / cur_summary.total_income) * 100.0, 1
        )

    prev_mk = shift_month_key(selected_month, -1)
    prev_txs = grouped_txs.get(prev_mk, [])
    prev_summary = summarize_month(prev_txs)

    vs_prev_diff: Optional[float] = None
    if prev_summary.total_expense > 0:
        vs_prev_diff = cur_summary.total_expense - prev_summary.total_expense
        if abs(vs_prev_diff) < 1:
            vs_msg = f"Llevas prácticamente el mismo gasto que en {format_month_label(prev_mk)}."
        elif vs_prev_diff < 0:
            vs_msg = (
                f"Llevas {format_crc(abs(vs_prev_diff))} menos en gastos que en "
                f"{format_month_label(prev_mk)}."
            )
        else:
            vs_msg = (
                f"Tus gastos van {format_crc(vs_prev_diff)} por encima de "
                f"{format_month_label(prev_mk)}."
            )
    else:
        vs_msg = "Aún no hay gastos en el mes anterior para comparar."

    if cat_slices:
        top = cat_slices[0]
        top_msg = (
            f"Tu mayor gasto del mes es «{top.category}» con "
            f"{format_crc(top.amount)} ({top.share_pct:.0f}% del total)."
        )
    else:
        top_msg = "Registra gastos en este mes para ver en qué categorías se concentra tu dinero."

    return TrendsReport(
        selected_month=selected_month,
        history=history,
        expense_by_category=cat_slices,
        expense_by_method=method_slices,
        daily_days=[str(d) for d in range(1, last_day + 1)],
        daily_expenses=[round(v, 2) for v in daily_totals],
        current_income=round(cur_summary.total_income, 2),
        current_expense=round(cur_summary.total_expense, 2),
        current_balance=round(cur_summary.balance, 2),
        savings_rate_pct=savings_rate,
        vs_prev_expense_diff=vs_prev_diff,
        vs_prev_message=vs_msg,
        top_category_message=top_msg,
    )


def build_prediction_report(
    grouped_txs: dict[str, list[Transaction]],
    fixed_items: list[FixedExpense],
    reference_today: Optional[date] = None,
    usd_sell_rate: Optional[float] = None,
) -> PredictionReport:
    """Proyecta el cierre del mes actual y los próximos 3 meses."""
    today = reference_today or date.today()
    month_key = f"{today.year:04d}-{today.month:02d}"
    days_in_month = calendar.monthrange(today.year, today.month)[1]
    days_elapsed = max(1, today.day)
    days_remaining = max(0, days_in_month - today.day)

    cur_txs = grouped_txs.get(month_key, [])
    cur_summary = summarize_month(cur_txs)

    _, fixed_overview = build_fixed_month_report(
        fixed_items,
        cur_txs,
        month_key,
        reference_today=today,
        usd_sell_rate=usd_sell_rate,
    )

    fixed_paid_so_far = sum(
        tx.amount for tx in cur_txs if tx.kind == "expense" and tx.fixed_expense_id
    )
    variable_spent_so_far = max(0.0, cur_summary.total_expense - fixed_paid_so_far)

    # Analizar hasta 3 meses anteriores con actividad para afinar ritmo diario e ingresos
    prev_keys = [shift_month_key(month_key, -i) for i in (1, 2, 3)]
    hist_daily_var_rates: list[float] = []
    hist_monthly_vars: list[float] = []
    hist_incomes: list[float] = []

    for pmk in prev_keys:
        ptxs = grouped_txs.get(pmk, [])
        if not ptxs:
            continue
        ps = summarize_month(ptxs)
        if ps.total_income > 0:
            hist_incomes.append(ps.total_income)

        p_var = sum(
            tx.amount for tx in ptxs if tx.kind == "expense" and not tx.fixed_expense_id
        )
        if p_var > 0:
            py, pm = int(pmk.split("-")[0]), int(pmk.split("-")[1])
            p_days = calendar.monthrange(py, pm)[1]
            hist_daily_var_rates.append(p_var / p_days)
            hist_monthly_vars.append(p_var)

    current_daily_var = variable_spent_so_far / days_elapsed
    if hist_daily_var_rates:
        avg_hist_daily = sum(hist_daily_var_rates) / len(hist_daily_var_rates)
        # Al inicio del mes pesa más el historial; conforme avanza el mes pesa más el ritmo real actual
        cur_weight = min(0.85, days_elapsed / days_in_month + 0.15)
        daily_pace = (
            current_daily_var * cur_weight + avg_hist_daily * (1.0 - cur_weight)
            if variable_spent_so_far > 0
            else avg_hist_daily
        )
    else:
        daily_pace = current_daily_var

    projected_remaining_variable = round(daily_pace * days_remaining, 2)
    pending_fixed = round(fixed_overview.total_pending, 2)
    projected_total_expense = round(
        cur_summary.total_expense + pending_fixed + projected_remaining_variable,
        2,
    )

    avg_hist_income = (
        sum(hist_incomes) / len(hist_incomes) if hist_incomes else 0.0
    )
    using_hist_income = False
    if cur_summary.total_income >= avg_hist_income and cur_summary.total_income > 0:
        projected_income = round(cur_summary.total_income, 2)
    elif avg_hist_income > 0:
        projected_income = round(avg_hist_income, 2)
        using_hist_income = True
    else:
        projected_income = round(cur_summary.total_income, 2)

    projected_end_balance = round(projected_income - projected_total_expense, 2)

    # Cuánto queda disponible por día para gastos variables sin sobregirarse
    free_after_fixed = projected_income - cur_summary.total_expense - pending_fixed
    if days_remaining > 0:
        safe_daily = round(max(0.0, free_after_fixed / days_remaining), 2)
    else:
        safe_daily = round(max(0.0, free_after_fixed), 2)

    # Tono y titular claro para la persona usuaria
    tips: list[str] = []
    if projected_income <= 0 and cur_summary.total_expense <= 0 and fixed_overview.active_count == 0:
        status_tone = "warning"
        headline = "Registra tus entradas, gastos y pagos fijos para activar tu pronóstico personalizado."
        tips.append(
            "Entre más movimientos registres, más precisa será la estimación de cierre de mes."
        )
    elif projected_end_balance >= 0:
        if projected_income > 0 and (projected_end_balance / projected_income) >= 0.15:
            status_tone = "positive"
            headline = (
                f"¡Vas por excelente camino! Podrías cerrar {format_month_label(month_key)} "
                f"con {format_crc(projected_end_balance)} libres."
            )
        else:
            status_tone = "warning"
            headline = (
                f"Vas cerrando el mes en positivo ({format_crc(projected_end_balance)}), "
                "pero con un margen ajustado."
            )
    else:
        status_tone = "negative"
        headline = (
            f"Atención: a este ritmo tus gastos superarían tus entradas por "
            f"{format_crc(abs(projected_end_balance))} al cerrar el mes."
        )

    if fixed_overview.pending_count > 0:
        p_word = (
            "pago fijo pendiente"
            if fixed_overview.pending_count == 1
            else "pagos fijos pendientes"
        )
        tips.append(
            f"Ya reservamos en el cálculo {format_crc(pending_fixed)} de {fixed_overview.pending_count} {p_word} que aún faltan este mes."
        )

    if days_remaining > 0 and projected_income > 0:
        tips.append(
            f"Para terminar el mes sin sobregiro, procura que tus gastos diarios no fijos no pasen de {format_crc(safe_daily)} por día."
        )

    if using_hist_income:
        tips.append(
            f"Como este mes llevas menos entradas registradas que de costumbre, estimamos tus ingresos usando tu promedio reciente ({format_crc(projected_income)})."
        )

    # Pronóstico de próximos 3 meses
    active_fixed_monthly = round(
        sum(f.effective_crc(usd_sell_rate) for f in fixed_items if f.active), 2
    )
    if hist_monthly_vars:
        est_monthly_var = round(
            (sum(hist_monthly_vars) / len(hist_monthly_vars) + daily_pace * 30.0) / 2.0,
            2,
        )
    else:
        est_monthly_var = round(daily_pace * 30.0, 2)

    base_future_income = projected_income
    next_months: list[FutureMonthForecast] = []
    for offset in (1, 2, 3):
        fmk = shift_month_key(month_key, offset)
        next_months.append(
            FutureMonthForecast(
                month_key=fmk,
                short_label=format_short_month_label(fmk),
                full_label=format_month_label(fmk),
                expected_income=base_future_income,
                fixed_commitment=active_fixed_monthly,
                estimated_variable=est_monthly_var,
            )
        )

    return PredictionReport(
        month_key=month_key,
        days_in_month=days_in_month,
        days_elapsed=days_elapsed,
        days_remaining=days_remaining,
        income_so_far=round(cur_summary.total_income, 2),
        projected_income=projected_income,
        using_historical_income=using_hist_income,
        spent_so_far=round(cur_summary.total_expense, 2),
        fixed_paid_so_far=round(fixed_paid_so_far, 2),
        variable_spent_so_far=round(variable_spent_so_far, 2),
        pending_fixed_amount=pending_fixed,
        pending_fixed_count=fixed_overview.pending_count,
        daily_variable_pace=round(daily_pace, 2),
        projected_remaining_variable=projected_remaining_variable,
        projected_total_expense=projected_total_expense,
        projected_end_balance=projected_end_balance,
        safe_daily_allowance=safe_daily,
        status_tone=status_tone,
        headline=headline,
        tips=tips,
        next_months=next_months,
    )
