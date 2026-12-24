#!/usr/bin/env python3
"""Offline negative fixtures for report permissions, archive and coverage."""
import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asc_reporting_guard import (CORE_REPORTS,ReportPending,preflight,validate_requests,
    combine_archive,write_archive,load_archive,preserve_observed_dates,iter_segments)

def fixture(ready=True, ongoing_type="ONGOING", stopped=False):
    def get(url,params=None):
        if "/apps/" in url:
            return {"data":[{"id":"ongoing","attributes":{"accessType":ongoing_type,"stoppedDueToInactivity":stopped}},
                            {"id":"history","attributes":{"accessType":"ONE_TIME_SNAPSHOT","stoppedDueToInactivity":False}}]}
        if url.endswith("/reports"):
            return {"data":[{"id":str(i),"attributes":{"name":name}} for i,name in enumerate(CORE_REPORTS)]}
        if url.endswith("/instances"):
            return {"data":[{"id":"daily"}] if ready else []}
        raise AssertionError(url)
    return get

class ReportingGuardTests(unittest.TestCase):
    def test_authorized_complete(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertTrue(preflight(fixture(),"app","ongoing","history",t)["history_ready"])
    def test_permission_denied(self):
        def denied(*a): raise PermissionError("HTTP 403")
        with tempfile.TemporaryDirectory() as t, self.assertRaises(PermissionError):
            preflight(denied,"app","ongoing","history",t)
    def test_wrong_or_inactive_request(self):
        for fn in (fixture(ongoing_type="ONE_TIME_SNAPSHOT"),fixture(stopped=True)):
            with self.assertRaises(RuntimeError):
                validate_requests(fn,"app","ongoing")
    def test_pending_snapshot_no_archive(self):
        with tempfile.TemporaryDirectory() as t, self.assertRaises(ReportPending):
            preflight(fixture(False),"app","ongoing","history",t)
    def test_seed_archive_and_retention(self):
        name=CORE_REPORTS[0]
        with self.assertRaises(ReportPending):
            combine_archive({},[],[{"day":"later"}],["2026-12-20"],"history",name,list)
        obj=combine_archive({},[{"day":"earlier"}],[{"day":"later"}],["2026-12-20"],"history",name,list)
        with tempfile.TemporaryDirectory() as t:
            write_archive(t,"app",name,obj)
            read=load_archive(t,"app",name)
            self.assertEqual(read["rows"],obj["rows"])
            self.assertTrue(read["seeded"])
            self.assertEqual((next(Path(t).iterdir()).stat().st_mode & 0o777),0o600)
            result=combine_archive(read,[],[{"day":"new"}],["2026-12-21"],"history",name,list)
            self.assertEqual(len(result["rows"]),3)
            with self.assertRaises(ReportPending):
                combine_archive(read,[],[{"day":"new"}],["2026-12-23"],"history",name,list)
    def test_lost_dates_block(self):
        with self.assertRaises(ReportPending):
            preserve_observed_dates({"downloads_by_date":{"2026-09-18":1}},{"downloads_by_date":{"2026-12-22":4}})
        preserve_observed_dates({"downloads_by_date":{"2026-09-18":1}},{"downloads_by_date":{"2026-09-18":1,"2026-12-22":4}})
    def test_segment_pagination(self):
        pages={"one":{"data":[{"id":"1"}],"links":{"next":"two"}},
               "two":{"data":[{"id":"2"}]}}
        self.assertEqual([x["id"] for x in iter_segments(pages.__getitem__,"one")],["1","2"])
        pages["two"]["links"]={"next":"one"}
        with self.assertRaises(RuntimeError):
            list(iter_segments(pages.__getitem__,"one"))
    def test_recent_scope(self):
        from refresh_asc_report_health import build_status
        d={"rows":1,"first_event_date":"2026-12-01","latest_event_date":"2026-12-22","counts":{"First-time download":3,"Redownload":1,"Auto-update":50}}
        e={"rows":1,"first_event_date":"2026-12-01","latest_event_date":"2026-12-22","counts":{"Impression":99}}
        r=build_status(d,e,False,"2026-12-23T00:00:00Z")
        self.assertEqual(r["downloads"]["first_time"],3)
        self.assertEqual(r["history_status"],"snapshot_pending")
        self.assertNotIn("Auto-update",r["downloads"])
        self.assertNotIn("total_downloads",r)
        with self.assertRaises(RuntimeError):
            build_status({**d,"rows":0},e,False,"2026-12-23T00:00:00Z")
if __name__=="__main__":unittest.main()
