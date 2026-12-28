#!/usr/bin/env python3
import unittest, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from apple_subscription_state import summarize_subscription_state

def row(metric, count, date="2026-12-22", plan="Monthly"):
    return {"Date":date,"State Metric":metric,"Counts":count,"Subscription Name":plan}

class TestAppleState(unittest.TestCase):
    def test_dated_current_explicit_states(self):
        x=summarize_subscription_state([row("Full price","3"),row("Paid offers","2"),row("Free trials","4"),row("Preserved price",1),row("Contingent price",1),row("Grace period",2),row("Billing retry",5),row("Voluntarily churned",9),row("Full price",99,"2026-12-21")])
        self.assertTrue(x["state_report_available"])
        self.assertEqual(x["state_report_date"],"2026-12-22")
        self.assertEqual(x["reported_state_metrics"],{"schema":1,"paid":7,"freeTrial":4})
        self.assertEqual(x["total_active"],11)
        self.assertEqual(x["active_by_plan"],{"Monthly":11})
    def test_no_data_and_absent_category_not_zero(self):
        x=summarize_subscription_state([]);self.assertFalse(x["state_report_available"]);self.assertIsNone(x["reported_state_metrics"]["paid"])
        x=summarize_subscription_state([row("Free trials","0")]);self.assertTrue(x["state_report_available"]);self.assertEqual(x["reported_state_metrics"]["freeTrial"],0);self.assertIsNone(x["reported_state_metrics"]["paid"])
        x=summarize_subscription_state([row("Involuntarily churned","5")]);self.assertIsNone(x["reported_state_metrics"]["paid"]);self.assertIsNone(x["reported_state_metrics"]["freeTrial"])
    def test_observed_singular_state_label(self):
        x=summarize_subscription_state([row("Free trial","1")])
        self.assertTrue(x["state_report_available"])
        self.assertEqual(x["reported_state_metrics"],{"schema":1,"paid":None,"freeTrial":1})
        p=summarize_subscription_state([row("Paid offer","1"),row("Free trial","2")])
        self.assertEqual(p["reported_state_metrics"],{"schema":1,"paid":1,"freeTrial":2})
    def test_invalid_or_legacy_dont_become_paid_zero(self):
        legacy={"Date":"2026-12-22","State":"Active","Counts":"42"}
        for bad in [legacy,row("Future metric",2),row("Full price",-1),row("Full price","NaN"),row("Full price",4,"2026-99-99"),row("Full price",True)]:
            x=summarize_subscription_state([row("Full price",2),bad]);self.assertFalse(x["state_report_available"]);self.assertIsNone(x["reported_state_metrics"]["paid"])
    def test_new_date_without_paid_does_not_reuse_old_count(self):
        x=summarize_subscription_state([row("Full price",20,"2026-12-21"),row("Free trials",4)])
        self.assertEqual(x["reported_state_metrics"],{"schema":1,"paid":None,"freeTrial":4})

if __name__=="__main__":unittest.main()
