#!/usr/bin/env python3
"""Read-only Apple discovery metadata; no subscription, metadata, or release mutation."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

APP_ID = "6804499285"
NAMES = {
    "CPP-Compare-8-AIs": ("compare", "c0b0c176-cbad-4b07-aa0c-fabcd619cee3"),
    "CPP-38-Languages": ("multilingual", "849a5885-2ea0-4170-b353-fbd4e562ab97"),
    "CPP-AI-Templates": ("templates", "5dd9ad9a-ea82-4702-8b7b-1fe19f2bf188"),
    "CPP-iPhone-Duo": ("duo", "25d29807-1f2a-4548-81c3-fbbb72ccaa26"),
}
ROOT = Path(__file__).resolve().parents[1]
UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.I)

def rows(api_get, url, params=None):
    seen = set()
    while url:
        loc = urlparse(url)
        if loc.scheme != "https" or loc.netloc != "api.appstoreconnect.apple.com" or url in seen:
            raise ValueError("Invalid Apple inventory pagination")
        seen.add(url)
        result = api_get(url, params)
        if not isinstance(result.get("data"), list):
            raise ValueError("Invalid Apple inventory")
        yield from result["data"]
        url = result.get("links", {}).get("next")
        params = None

def approved_pages(api_get, checked_at):
    pages = {}
    found = set()
    for row in rows(api_get, f"https://api.appstoreconnect.apple.com/v1/apps/{APP_ID}/appCustomProductPages",
                    {"limit":200,"fields[appCustomProductPages]":"name,url,visible"}):
        a = row.get("attributes",{})
        expected = NAMES.get(a.get("name"))
        if not expected:
            continue
        intent, identity = expected
        if row.get("id") != identity or intent in found:
            raise ValueError("Unexpected product-page identity")
        found.add(intent)
        if a.get("visible") is not True:
            continue
        # A new draft may coexist with a published approved version.
        versions = list(rows(api_get, f"https://api.appstoreconnect.apple.com/v1/appCustomProductPages/{identity}/appCustomProductPageVersions",
                             {"limit":200,"fields[appCustomProductPageVersions]":"state,version"}))
        if not any(v.get("attributes",{}).get("state") == "APPROVED" for v in versions):
            continue
        url = urlparse(a.get("url") or "")
        ppid = parse_qs(url.query).get("ppid", [])
        if (url.scheme != "https" or url.netloc != "apps.apple.com" or
            not re.search(r"/id"+APP_ID+r"$",url.path) or ppid != [identity] or not UUID.fullmatch(identity)):
            raise ValueError("Apple returned an unexpected public product-page URL")
        pages[intent] = {"id":identity, "approved":True}
    return {"schema":1,"source":"app_store_connect","appStoreId":APP_ID,
            "checked_at":checked_at,"approvedProductPages":pages}

def main():
    import sys
    sys.path.insert(0,str(ROOT))
    from fetch_analytics import api_get, APP_ID as configured_app_id
    from refresh_release_status import write_snapshot
    if str(configured_app_id) != APP_ID:
        raise ValueError("Unexpected configured App Store app")
    data = approved_pages(api_get,datetime.now(timezone.utc).isoformat())
    write_snapshot(ROOT/"data/public-product-pages.json",data)
    print("Approved public product pages:",sorted(data["approvedProductPages"]))

if __name__ == "__main__":
    main()
