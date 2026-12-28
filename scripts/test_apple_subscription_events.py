#!/usr/bin/env python3
import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from apple_subscription_events import canonical_subscription_row, summarize_subscription_events
from scripts.refresh_asc_report_health import subscription_status

def event(name="Free trial start activation",count="1",day="2026-12-27",**kwargs):
    return {"Event Date":day,"Event Group":"Offer start","Event Name":name,
            "Subscription Name":"Pro Monthly","Offer Pricing":"Free trial","Counts":count,**kwargs}

class AppleEvents(unittest.TestCase):
    def test_actual_column_shape_and_legacy_alias(self):
        current=event()
        documented={"Event Date":"2026-12-27","Event Grouping":"Offer Starts",
                    "Event Sub Type":"Free Trial Starts","Subscription Name":"Pro Monthly",
                    "Offer Pricing":"Free trial","Counts":"1"}
        self.assertEqual(canonical_subscription_row(current),canonical_subscription_row(documented))
        for source in (current,documented):
            result=summarize_subscription_events([source])
            self.assertEqual(result["total_events"],1)
            self.assertEqual(result["events_by_type"],{"free trial starts":1})
            self.assertEqual(result["events_by_date"],{"2026-12-27":1})
    def test_current_names_and_documented_paid_are_separate(self):
        r=summarize_subscription_events([event(),{"Event Date":"2026-12-30","Event Sub Type":"Full Price from Free Trial","Event Grouping":"Paid Subscriptions from Offers","Counts":"2"}])
        self.assertEqual(r["total_events"],3)
        self.assertEqual(r["events_by_type"],{"full price from free trial":2,"free trial starts":1})
    def test_conflicts_or_invalid_fail_closed(self):
        for row in [event(**{"Event Sub Type":"Full Price from Free Trial"}),event(count=True),event(count="-1"),event(count="NaN"),event(day="2026-02-30")]:
            self.assertIsNone(summarize_subscription_events([row])["total_events"])
    def test_unknown_does_not_become_paid_or_trial(self):
        r=summarize_subscription_events([event(name="Unreviewed future event")])
        self.assertEqual(r["events_by_type"],{"unreviewed future event":1})
        self.assertIsNone(summarize_subscription_events([])["total_events"])
    def test_live_shape_recent_aggregate_never_exports_raw_rows_or_country(self):
        state={"Date":"2026-12-27","State Metric":"Free trial","Subscription Name":"Pro Monthly","Counts":"1","Territory":"XX"}
        r=subscription_status([event(Territory="XX")],[state],"2026-12-28T14:00:00Z")
        self.assertEqual(r["reported_state_metrics"],{"schema":1,"paid":None,"freeTrial":1})
        self.assertEqual(r["total_events"],1)
        self.assertEqual(r["events_by_type"],{"free trial starts":1})
        self.assertNotIn("XX",str(r))
        self.assertFalse(any("raw" in k or "country" in k for k in r))
    def test_unknown_future_state_not_zero(self):
        r=subscription_status([event()],[{"Date":"2026-12-27","State Metric":"Future state","Counts":"1"}],"2026-12-28T14:00:00Z")
        self.assertFalse(r["state_report_available"])
        self.assertIsNone(r["reported_state_metrics"]["paid"])
        self.assertIsNone(r["reported_state_metrics"]["freeTrial"])

if __name__=="__main__":unittest.main()
