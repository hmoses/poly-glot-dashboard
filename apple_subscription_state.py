"""Conservative aggregation for dated Apple Analytics Standard state rows.

https://developer.apple.com/documentation/analytics-reports/subscription-state
No inference from legacy labels, missing rows, or historical event totals.
"""
from datetime import date
from collections import defaultdict
import re
from apple_subscription_events import STATE_ALIAS, canonical

PAID = {"paid offers", "full price", "preserved price", "contingent price"}
TRIAL = "free trials"
RECOGNIZED = PAID | {TRIAL, "grace period", "billing retry", "suspended",
                     "voluntarily churned", "involuntarily churned"}

def _day(row):
    value = row.get("Date") or row.get("Event Date") or row.get("State Date")
    if not isinstance(value, str):
        return None
    try:
        parsed = date.fromisoformat(value)
        return value if parsed.isoformat() == value else None
    except ValueError:
        return None

def _metric(row):
    value = row.get("State Metric") or ""
    return canonical(value, STATE_ALIAS)

def _count(row):
    count = row.get("Counts")
    if isinstance(count, bool):
        return None
    if isinstance(count, int) and count >= 0:
        return count
    if isinstance(count, str) and re.fullmatch(r"[0-9]+", count):
        return int(count)
    return None

def summarize_subscription_state(rows):
    """Rows already filtered to this app, daily report and de-duplicated."""
    result = {"state_report_date": None, "state_report_available": False,
              "reported_state_metrics": {"schema": 1, "paid": None, "freeTrial": None},
              "active_by_plan": {}, "total_active": 0}
    dates = [_day(row) for row in rows if isinstance(row, dict)]
    latest = max((d for d in dates if d), default=None)
    result["state_report_date"] = latest
    if not latest or any(not isinstance(row, dict) or not _day(row) for row in rows):
        return result
    latest_rows = [r for r in rows if _day(r) == latest]
    totals = defaultdict(int)
    active_by_plan = defaultdict(int)
    for row in latest_rows:
        metric = _metric(row)
        count = _count(row)
        # Fail closed on an unknown or malformed current state. Never turn an
        # unparsed/damaged report into a verified zero or a partial total.
        if metric not in RECOGNIZED or count is None:
            return result
        totals[metric] += count
        if metric in PAID or metric == TRIAL:
            plan = row.get("Subscription Name") or row.get("Product") or "Unknown"
            active_by_plan[plan] += count
    if not totals:
        return result
    paid_present = PAID.intersection(totals)
    paid = sum(totals[k] for k in paid_present) if paid_present else None
    trial = totals.get(TRIAL)
    # A missing category cannot establish zero. Legacy compatibility fields
    # retain counts, but rendering uses explicit typed state metrics.
    result.update(state_report_available=True,
                  reported_state_metrics={"schema": 1, "paid": paid, "freeTrial": trial},
                  active_by_plan=dict(active_by_plan),
                  total_active=sum(active_by_plan.values()))
    return result
