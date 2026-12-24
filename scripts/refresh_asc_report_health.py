#!/usr/bin/env python3
"""Publish only aggregate recent-window evidence; don't change cumulative Apple data."""
import concurrent.futures
import json
import os
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def build_status(downloads,engagement,history_ready,checked_at):
    def period(value):
        if not value["first_event_date"] or not value["latest_event_date"] or value["rows"]<=0:
            raise RuntimeError("No actual Apple report rows; preserve the previous health result")
        return {"start":value["first_event_date"],"end":value["latest_event_date"]}
    return {"schema":1,"checked_at":checked_at,"access":"verified",
            "history_status":"ready" if history_ready else "snapshot_pending",
            "downloads":{"period":period(downloads),
                         "first_time":int(downloads["counts"].get("First-time download",0)),
                         "redownloads":int(downloads["counts"].get("Redownload",0))},
            "engagement":{"period":period(engagement),
                          "impression_events":int(engagement["counts"].get("Impression",0)),
                          "page_view_events":int(engagement["counts"].get("Page view",0)),
                          "tap_events":int(engagement["counts"].get("Tap",0))},
            "scope":"Recent available ongoing reports only; not cumulative totals or unique-user conversion rates."}

def main():
    import fetch_analytics as f
    from asc_reporting_guard import preflight,ReportPending
    history=True
    try:
        preflight(f.api_get,f.APP_ID,f.REQ_ONGOING,f.REQ_HISTORICAL,f.REPORT_CACHE)
    except ReportPending:
        history=False
    def fetch(name):
        rid=f.find_report_id(f.REQ_ONGOING,name)
        if not rid:raise RuntimeError("Missing ongoing report")
        rows=f.dedupe_latest(f.filter_app_rows(f.get_report_rows(rid)))
        dates=[r.get("Date") for r in rows if r.get("Date")]
        c=Counter()
        for r in rows:
            label=r.get("Download Type") if name.startswith("App Downloads") else r.get("Event")
            c[label]+=int(r.get("Counts","0") or "0")
        return {"rows":len(rows),"first_event_date":min(dates,default=None),
                "latest_event_date":max(dates,default=None),"counts":dict(c)}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        downloads,engagement=pool.map(fetch,("App Downloads Standard","App Store Discovery and Engagement Standard"))
    result=build_status(downloads,engagement,history,datetime.now(timezone.utc).isoformat())
    target=ROOT/"data/asc-report-health.json"
    fd,temp=tempfile.mkstemp(dir=target.parent,prefix=".asc-health-")
    try:
        with os.fdopen(fd,"w") as file:json.dump(result,file,indent=2);file.write("\n")
        os.replace(temp,target)
    finally:
        if os.path.exists(temp):os.unlink(temp)
    print("Verified current Apple reporting access; historical status:",result["history_status"])
if __name__=="__main__":main()
