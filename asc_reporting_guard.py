"""Read-only ASC permission/coverage gate and private report archive."""
import hashlib
import json
import os
import tempfile
from datetime import date, timedelta
from pathlib import Path

BASE = "https://api.appstoreconnect.apple.com/v1"
CORE_REPORTS = (
    "App Store Discovery and Engagement Standard",
    "App Downloads Standard",
)

class ReportPending(RuntimeError):
    """Historical reports are not yet complete; preserve prior published data."""

def listed_items(payload):
    if payload.get("links", {}).get("next"):
        raise RuntimeError("Unexpected report-list pagination; refusing incomplete access check")
    return payload["data"]

def iter_segments(api_get, url):
    seen=set()
    while url:
        if url in seen:
            raise RuntimeError("Apple analytics segment pagination repeated a URL")
        seen.add(url)
        page=api_get(url)
        yield from page["data"]
        url=page.get("links",{}).get("next")

def validate_requests(api_get, app_id, ongoing_id):
    """A listing permission is required in addition to normal app/release access."""
    items = listed_items(api_get(f"{BASE}/apps/{app_id}/analyticsReportRequests", {"limit": 200}))
    by_id = {row["id"]:row["attributes"] for row in items}
    ongoing = by_id.get(ongoing_id)
    if not ongoing or ongoing.get("accessType") != "ONGOING" or ongoing.get("stoppedDueToInactivity") is not False:
        raise RuntimeError("Configured ASC ongoing reporting request is missing, inactive or not ONGOING")
    return by_id

def preflight(api_get, app_id, ongoing_id, snapshot_id, cache_dir):
    requests = validate_requests(api_get, app_id, ongoing_id)
    ongoing = listed_items(api_get(f"{BASE}/analyticsReportRequests/{ongoing_id}/reports", {"limit":200}))
    ongoing_reports = {r["attributes"]["name"]:r["id"] for r in ongoing}
    if not all(name in ongoing_reports for name in CORE_REPORTS):
        raise RuntimeError("Required ongoing Apple reports are not available")
    missing = [name for name in CORE_REPORTS
               if not load_archive(cache_dir, app_id, name).get("seeded")]
    if missing:
        req = requests.get(snapshot_id, {})
        if req.get("accessType") != "ONE_TIME_SNAPSHOT" or req.get("stoppedDueToInactivity") is not False:
            raise ReportPending("No active historical snapshot or verified private historical archive")
        reports = listed_items(api_get(f"{BASE}/analyticsReportRequests/{snapshot_id}/reports", {"limit":200}))
        ids = {r["attributes"]["name"]:r["id"] for r in reports}
        for name in missing:
            if name not in ids:
                raise ReportPending("Apple historical snapshot reports are generating")
            p = api_get(f"{BASE}/analyticsReports/{ids[name]}/instances",
                        {"limit":200,"filter[granularity]":"DAILY"})
            if not p["data"]:
                raise ReportPending("Apple historical snapshot report files are still generating")
    return {"reporting_access":"verified", "history_ready":True,
            "snapshot_listed": snapshot_id in requests}

def archive_path(cache_dir, app_id, name):
    root = Path(cache_dir).expanduser().resolve()
    repo = Path(__file__).resolve().parent
    if root == repo or repo in root.parents:
        raise RuntimeError("ASC raw report archive must remain outside the public repository")
    key = hashlib.sha256((str(app_id)+"|"+name).encode()).hexdigest()
    return root / (key+".json")

def load_archive(cache_dir, app_id, name):
    path=archive_path(cache_dir, app_id, name)
    if not path.exists():
        return {}
    obj=json.loads(path.read_text())
    if obj.get("schema")!=1 or obj.get("app_id")!=str(app_id) or obj.get("report")!=name or not isinstance(obj.get("rows"),list):
        raise RuntimeError("Wrong or corrupt private ASC archive")
    return obj

def write_archive(cache_dir, app_id, name, obj):
    path=archive_path(cache_dir, app_id, name)
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    os.chmod(path.parent,0o700)
    data={"schema":1,"app_id":str(app_id),"report":name,**obj}
    fd,temp=tempfile.mkstemp(dir=path.parent,prefix=".archive-")
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as file:
            json.dump(data,file,ensure_ascii=False,separators=(",",":"))
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp,path)
        os.chmod(path,0o600)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)

def combine_archive(existing, snapshot_rows, ongoing_rows, processing_dates,
                    snapshot_id, name, dedupe):
    """Seed historical coverage with Apple snapshot, then retain expired daily instances."""
    old_seed=existing.get("seeded",False)
    new_seed=bool(snapshot_rows)
    if name in CORE_REPORTS and not (old_seed or new_seed):
        raise ReportPending("Refusing to replace lifetime report with only recent rolling data")
    dates=sorted(set(processing_dates))
    if name in CORE_REPORTS and not dates:
        raise ReportPending("No current ongoing processing dates")
    if old_seed and not new_seed and dates:
        previous=existing.get("last_processing_date")
        if not previous or date.fromisoformat(dates[0])>date.fromisoformat(previous)+timedelta(days=1):
            raise ReportPending("Archived and available processing windows have a gap; request a new historical snapshot")
    return {"rows":dedupe(existing.get("rows",[])+snapshot_rows+ongoing_rows),
            "seeded":bool(old_seed or new_seed),
            "snapshot_id":snapshot_id if new_seed else existing.get("snapshot_id"),
            "last_processing_date":max(dates+[existing.get("last_processing_date") or ""],default="")}

def preserve_observed_dates(previous, current):
    """Reject incomplete rebuilds that lose formerly observed event days."""
    for key in ("impressions_by_date","page_views_by_date","taps_by_date","downloads_by_date"):
        missing={d for d,n in previous.get(key,{}).items() if n and d not in current.get(key,{})}
        if missing:
            raise ReportPending(f"Historical coverage regression in {key}: {len(missing)} previously observed days missing")
