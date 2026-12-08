"""Schedule impact of a stamp (ARCHITECTURE §4.10). Pure date arithmetic; nothing predicted.

Public API:
    schedule_impact(stamp: Stamp, project: ProjectContext) -> ScheduleImpact
    resubmittal_cycles(stamp: Stamp) -> int        0 for A/B, 1 for C and D

    approval   = submittal_date + review_cycle_days + cycles x (resubmittal_prep_days + review)
    delivery   = approval + quoted_lead_time_weeks x 7 + shipping_days
    float_days = need_on_site_date - delivery
    at_risk    = float_days < 0 or approval > order_by_date
Every input and default used goes into `assumptions`; missing inputs leave fields null
(at_risk is then False and the assumptions say risk could not be assessed).
"""

from __future__ import annotations

from datetime import timedelta

from specproof.contracts import STAMP_LABELS, ProjectContext, ScheduleImpact, Stamp


def resubmittal_cycles(stamp: Stamp) -> int:
    """Expected resubmittal cycles for a stamp."""
    return 1 if stamp in (Stamp.C, Stamp.D) else 0


def schedule_impact(stamp: Stamp, project: ProjectContext) -> ScheduleImpact:
    """Projected approval/delivery dates and float from the stamp and project dates."""
    p = project
    cycles = resubmittal_cycles(stamp)
    notes = [
        f"Stamp {stamp.value} ({STAMP_LABELS[stamp]}) -> {cycles} expected resubmittal cycle(s).",
        f"Review cycle {p.review_cycle_days} days; resubmittal prep {p.resubmittal_prep_days} "
        f"days; shipping {p.shipping_days} days (project context or defaults).",
    ]
    if stamp == Stamp.D:
        notes.append("Rejected submittals often need more than one cycle; 1 is a lower bound.")
    approval = None
    if p.submittal_date is None:
        notes.append("No submittal date given: approval and delivery not projected.")
    else:
        notes.append(f"Submitted {p.submittal_date.isoformat()} (project context).")
        days = p.review_cycle_days + cycles * (p.resubmittal_prep_days + p.review_cycle_days)
        approval = p.submittal_date + timedelta(days=days)
        notes.append(
            f"Approval = submittal + {p.review_cycle_days} + {cycles} x "
            f"({p.resubmittal_prep_days} + {p.review_cycle_days}) days = {approval.isoformat()}; "
            "release for fabrication at approval."
        )
    delivery = None
    if p.quoted_lead_time_weeks is None:
        notes.append("No quoted lead time given: delivery not projected (never estimated).")
    elif approval is not None:
        lead_days = round(p.quoted_lead_time_weeks * 7)
        delivery = approval + timedelta(days=lead_days + p.shipping_days)
        notes.append(
            f"Quoted lead time {p.quoted_lead_time_weeks:g} weeks ({lead_days} days) after "
            f"approval plus {p.shipping_days} days shipping -> delivery {delivery.isoformat()}."
        )
    float_days = None
    if p.need_on_site_date is None:
        notes.append("No need-on-site date given: float not computed.")
    elif delivery is not None:
        float_days = (p.need_on_site_date - delivery).days
        notes.append(f"Need on site {p.need_on_site_date.isoformat()} -> float {float_days} days.")
    misses = None
    if p.order_by_date is None:
        notes.append("No order-by date given.")
    elif approval is not None:
        misses = approval > p.order_by_date
        notes.append(
            f"Order-by {p.order_by_date.isoformat()}: approval "
            f"{'misses' if misses else 'meets'} it."
        )
    at_risk = bool((float_days is not None and float_days < 0) or misses)
    if float_days is None and misses is None:
        notes.append("Not enough dates to assess schedule risk; at_risk reported as false.")
    return ScheduleImpact(
        expected_resubmittal_cycles=cycles,
        projected_approval_date=approval,
        projected_delivery_date=delivery,
        float_days=float_days,
        misses_order_by=misses,
        at_risk=at_risk,
        assumptions=notes,
    )
