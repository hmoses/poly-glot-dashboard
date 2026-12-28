"""Normalize only known Apple subscription-report labels and aggregate dated counts.

The Standard report observed 2026-12-28 used Event Name/Event Group with
'Free trial start activation'/'Offer start', while Apple's glossary currently
documents Event Sub Type/Event Grouping and 'Free Trial Starts'.
Unknown labels stay unclassified for paid/trial metrics.
"""
from collections import defaultdict
from datetime import date
import re

EVENT_ALIAS = {"free trial start activation": "free trial starts"}
GROUP_ALIAS = {"offer start": "offer starts"}
STATE_ALIAS = {"free trial": "free trials", "paid offer": "paid offers"}

def normalize(value):
    return " ".join(str(value or "").split()).lower()

def canonical(value, aliases):
    key = normalize(value)
    return aliases.get(key, key)

def resolve(row, keys, aliases):
    values = {canonical(row.get(key), aliases) for key in keys if normalize(row.get(key))}
    return next(iter(values)) if len(values) == 1 else None

def canonical_subscription_row(row):
    """Unify equivalent report aliases before dedupe, preserving other dimensions."""
    out = dict(row)
    if "State Metric" in out:
        out["State Metric"] = canonical(out["State Metric"], STATE_ALIAS)
    elif any(k in out for k in ("Event Sub Type", "Event Name")) and (
            "Subscription Name" in out or "Subscription Identifier" in out):
        label = resolve(out, ("Event Sub Type", "Event Name"), EVENT_ALIAS)
        group = resolve(out, ("Event Grouping", "Event Group"), GROUP_ALIAS)
        if label:
            out["Event Sub Type"] = label
            out.pop("Event Name", None)
        if group:
            out["Event Grouping"] = group
            out.pop("Event Group", None)
    return out

def valid_day(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False

def count_value(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value >= 0:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        return int(value)
    return None

def summarize_subscription_events(rows):
    unavailable = {"total_events": None, "events_by_type": {}, "events_by_date": {},
                   "events_by_country": {}, "churn": {"available": False}}
    if not rows:
        return unavailable
    by_type, by_date, by_country = defaultdict(int), defaultdict(int), defaultdict(int)
    churn_type, churn_date, churn_plan, churn_country, churn_reason = (defaultdict(int) for _ in range(5))
    churn_valid = True
    for row in rows:
        if not isinstance(row, dict):
            return unavailable
        day = row.get("Event Date") or row.get("Date")
        count = count_value(row.get("Counts"))
        if not valid_day(day) or count is None:
            return unavailable
        label = resolve(row, ("Event Sub Type", "Event Name"), EVENT_ALIAS)
        group = resolve(row, ("Event Grouping", "Event Group"), GROUP_ALIAS)
        # Legacy generic Event may be counted but never treated as a paid/trial subtype.
        if not label:
            if any(normalize(row.get(k)) for k in ("Event Sub Type", "Event Name")):
                return unavailable
            label = "unclassified event"
            churn_valid = False
        # Keep display strings HTML-safe and retain the real category when possible.
        if not re.fullmatch(r"[a-z0-9][a-z0-9 /()&'\-]*", label):
            label = "unclassified event"
        by_type[label] += count
        by_date[day] += count
        by_country[row.get("Territory", "")] += count
        category = None
        if label.startswith("voluntary churn from free trial"):
            category = "trial_cancellations"
        elif label.startswith("voluntary churn") or group == "voluntary churn":
            category = "other_voluntary_churn"
        elif label.startswith("involuntary churn") or group == "involuntary churn":
            category = "billing_churn"
        if category:
            churn_type[category] += count
            churn_date[day] += count
            churn_plan[row.get("Subscription Name") or "Unknown"] += count
            churn_country[row.get("Territory") or "Unknown"] += count
            churn_reason[row.get("Cancellation Reason") or row.get("Cancel Reason") or "Unavailable"] += count
        if not group:
            churn_valid = False
    return {"total_events": sum(by_type.values()),
            "events_by_type": dict(sorted(by_type.items(), key=lambda x: -x[1])),
            "events_by_date": dict(sorted(by_date.items())),
            "events_by_country": dict(sorted(by_country.items())),
            "churn": {"available": churn_valid,
                      "by_type": dict(churn_type), "by_date": dict(sorted(churn_date.items())),
                      "by_plan": dict(churn_plan), "by_country": dict(churn_country),
                      "by_reason": dict(churn_reason), "latest_event_date": max(by_date)}}
