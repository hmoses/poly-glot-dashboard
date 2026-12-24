#!/usr/bin/env python3
"""Read-only ASC version/build inventory, independent of analytics-report coverage."""
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parents[1]
PLATFORMS={"IOS":"ios","MAC_OS":"macos"}
PUBLIC={"READY_FOR_SALE","READY_FOR_DISTRIBUTION"}
PENDING={"WAITING_FOR_REVIEW","IN_REVIEW","PREPARE_FOR_SUBMISSION","PENDING_DEVELOPER_RELEASE",
         "PENDING_APPLE_RELEASE","PROCESSING_FOR_APP_STORE","WAITING_FOR_EXPORT_COMPLIANCE",
         "REJECTED","DEVELOPER_REJECTED","METADATA_REJECTED","INVALID_BINARY","ACCEPTED","APPROVED"}

def instant(value):
    return datetime.fromisoformat(value.replace("Z","+00:00")).astimezone(timezone.utc)

def collect(api_get, app_id, evidence, checked_at):
    result={}
    for apple, platform in PLATFORMS.items():
        url=f"https://api.appstoreconnect.apple.com/v1/apps/{app_id}/appStoreVersions"
        params={"filter[platform]":apple,"include":"build",
                "fields[appStoreVersions]":"versionString,appStoreState,platform,createdDate,build",
                "fields[builds]":"version,processingState","limit":100}
        seen=set(); inventory=[]
        while url:
            if url in seen or urlparse(url).scheme!="https" or urlparse(url).netloc!="api.appstoreconnect.apple.com":
                raise ValueError("Invalid ASC version pagination")
            seen.add(url)
            response=api_get(url,params)
            if not isinstance(response.get("data"),list):
                raise ValueError("Incomplete ASC version inventory")
            builds={r["id"]:r.get("attributes",{}) for r in response.get("included",[]) if r.get("type")=="builds"}
            for row in response["data"]:
                a=row.get("attributes",{})
                if a.get("platform")!=apple: raise ValueError("Wrong ASC platform")
                state=a.get("appStoreState")
                if state not in PUBLIC|PENDING: continue
                version=a.get("versionString","")
                if not re.fullmatch(r"\d+(?:\.\d+){0,3}",version): raise ValueError("Invalid version")
                created=instant(a["createdDate"])
                build=builds.get((row.get("relationships",{}).get("build",{}).get("data") or {}).get("id"),{})
                number=build.get("version","")
                number=int(number) if str(number).isdigit() and int(number)>0 else None
                if state in PUBLIC and (not number or build.get("processingState")!="VALID"):
                    raise ValueError("Public version missing a valid attached build")
                inventory.append((created,{"version":version,"build":number,"state":state}))
            url=response.get("links",{}).get("next")
            params=None
        public=sorted((r for r in inventory if r[1]["state"] in PUBLIC),key=lambda r:(r[0],r[1]["build"]),reverse=True)
        if not public: raise ValueError("No verified public version for "+platform)
        prior=max((int(r["build"]) for r in evidence if r.get("platform")==platform and str(r.get("build","")).isdigit()),default=0)
        if public[0][1]["build"]<prior: raise ValueError("Release inventory regressed for "+platform)
        pending=sorted((r for r in inventory if r[1]["state"] in PENDING and r[0]>=public[0][0] and r[1]["version"]!=public[0][1]["version"]),key=lambda r:r[0],reverse=True)
        result[platform]={"public":public[0][1],"pending":pending[0][1] if pending else None}
    return {"schema":1,"source":"app_store_connect","checked_at":checked_at,"platforms":result}

def write_snapshot(path,data):
    path=Path(path)
    with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,delete=False,encoding="utf8") as f:
        tmp=f.name
        json.dump(data,f,indent=2);f.write("\n")
    try: os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def main():
    import sys
    sys.path.insert(0,str(ROOT))
    from fetch_analytics import api_get,APP_ID
    from conversion_environment import load_evidence
    evidence=load_evidence(ROOT/"data/public_build_evidence.json")
    snapshot=collect(api_get,APP_ID,evidence,datetime.now(timezone.utc).isoformat())
    write_snapshot(ROOT/"data/release-status.json",snapshot)
    print("Release status verified for both platforms:",[(p,v["public"]["version"],v["public"]["build"]) for p,v in snapshot["platforms"].items()])

if __name__=="__main__":
    main()
