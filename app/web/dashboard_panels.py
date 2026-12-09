"""Presentation data and geometry for the dashboard's account overview."""

from datetime import date
from decimal import Decimal
from math import ceil, floor

from sqlalchemy import extract, func, select, or_

from app.models.accounting import Account, JournalEntry, JournalLine
from app.web.common import format_fa

PERIODS = (("12", "۱۲ ماه اخیر"), ("6", "۶ ماه اخیر"), ("3", "۳ ماه اخیر"))
MONTHS = (
    "ژانویه",
    "فوریه",
    "مارس",
    "آوریل",
    "مه",
    "ژوئن",
    "ژوئیه",
    "اوت",
    "سپتامبر",
    "اکتبر",
    "نوامبر",
    "دسامبر",
)
STATUSES = (
    ("posted", "قطعی‌شده", "green"),
    ("pending", "در انتظار تأیید", "peach"),
    ("draft", "پیش‌نویس", "violet"),
    ("void", "لغوشده", "neutral"),
)


def period_from(request):
    value = request.query_params.get("period", "12")
    return value if value in dict(PERIODS) else "12"


def initials(description):
    return next(iter(description.strip()), "س")


def status_panel(counts):
    pending = counts.get("pending_approval", 0) + counts.get("approved", 0)
    statuses = {
        "posted": counts.get("posted", 0),
        "draft": counts.get("draft", 0),
        "pending": pending,
        "void": counts.get("void", 0),
    }
    tracked = sum(statuses.values())
    total = sum(counts.values())
    items = [(label, statuses[key], tone) for key, label, tone in STATUSES]
    if total > tracked:
        items.append(("سایر", total - tracked, "neutral"))
    cumulative = 0
    stops = []
    for _, count, tone in items:
        if count:
            start = cumulative / total * 100
            cumulative += count
            end = cumulative / total * 100
            stops.append(f"var(--status-{tone}) {start:.3f}% {end:.3f}%")
    return {
        "items": items,
        "pending": pending,
        "total": total,
        "background": f"conic-gradient({', '.join(stops)})"
        if len(stops) > 1
        else stops[0].split()[0]
        if stops
        else "var(--status-neutral)",
    }


def company_trend(ctx, months, today):
    first_index = today.year * 12 + today.month - months
    dates = [
        date(index // 12, index % 12 + 1, 1)
        for index in range(first_index, first_index + months)
    ]
    year = extract("year", JournalEntry.entry_date)
    month = extract("month", JournalEntry.entry_date)
    result = ctx.db.execute(
        select(
            year,
            month,
            Account.account_type,
            func.sum(JournalLine.credit - JournalLine.debit),
        )
        .select_from(JournalEntry)
        .join(
            JournalLine,
            (JournalLine.company_id == JournalEntry.company_id)
            & (JournalLine.journal_entry_id == JournalEntry.id),
        )
        .join(
            Account,
            (Account.company_id == JournalLine.company_id)
            & (Account.id == JournalLine.account_id),
        )
        .where(
            JournalEntry.company_id == ctx.id,
            JournalEntry.status == "posted",
            JournalEntry.entry_date >= dates[0],
            JournalEntry.entry_date <= today,
            Account.account_type.in_(("revenue", "expense")),
            or_(
                JournalEntry.source_type.is_(None),
                JournalEntry.source_type.not_in(("closing", "closing_reversal")),
            ),
        )
        .group_by(year, month, Account.account_type)
    ).all()
    values = {(int(y), int(m), kind): total for y, m, kind, total in result}
    rows = [
        {
            "month": MONTHS[day.month - 1],
            "income": ctx.form_money(values.get((day.year, day.month, "revenue"), 0)),
            "expense": ctx.form_money(-values.get((day.year, day.month, "expense"), 0)),
        }
        for day in dates
    ]
    return rows, bool(result)


def axis_value(value):
    value = Decimal(value)
    for scale, unit in (
        (10**9, "میلیارد"),
        (10**6, "میلیون"),
        (10**3, "هزار"),
        (1, ""),
    ):
        if abs(value) >= scale or scale == 1:
            scaled = (value / scale).quantize(Decimal("0.01"))
            display = (
                int(scaled)
                if scaled == scaled.to_integral_value()
                else scaled.normalize()
            )
            return f"{format_fa(display)} {unit}".rstrip()


def trend_geometry(rows, *, has_records=True):
    low = min(0, *(row[key] for row in rows for key in ("income", "expense")))
    high = max(0, *(row[key] for row in rows for key in ("income", "expense")))
    if low == high:
        high = 1
    span = Decimal(high - low)
    magnitude = Decimal(10) ** (span / 4).adjusted()
    step = next(
        magnitude * multiple
        for multiple in (1, 2, 5, 10)
        if magnitude * multiple >= span / 4
    )
    start, end = floor(Decimal(low) / step) * step, ceil(Decimal(high) / step) * step
    left, right, top, bottom = 88, 625, 14, 183

    def y(value):
        return round(
            bottom - float((Decimal(value) - start) / (end - start)) * (bottom - top), 2
        )

    points = []
    for index, row in enumerate(rows):
        x = round(left + (right - left) * index / max(1, len(rows) - 1), 2)
        points.append({**row, "x": x, "iy": y(row["income"]), "ey": y(row["expense"])})
    paths = {}
    for key, coordinate in (("income", "iy"), ("expense", "ey")):
        line = " ".join(
            f"{'M' if index == 0 else 'L'} {pt['x']} {pt[coordinate]}"
            for index, pt in enumerate(points)
        )
        paths[key] = (
            line,
            f"{line} L {points[-1]['x']} {y(0)} L {points[0]['x']} {y(0)} Z",
        )
    ticks = [
        (y(start + index * step), axis_value(start + index * step))
        for index in range(int((end - start) / step) + 1)
    ]
    return {
        "points": points,
        "paths": paths,
        "ticks": ticks,
        "has_records": has_records,
    }
