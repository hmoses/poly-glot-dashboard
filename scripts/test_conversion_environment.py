import sys, tempfile, json
from pathlib import Path
from datetime import datetime, timezone
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conversion_environment import classify, refresh_evidence

seed=[{"platform":"ios","build":1106,"version":"1.1.20","first_verified_at":"2026-12-14T00:46:54Z","last_verified_at":"2026-12-16T19:40:00Z"}]
when="2026-12-16T14:21:21Z"
assert classify("ios",1158,"false",when,when,seed)=="unpublished_build"
assert classify("ios",1158,"true",when,when,seed)=="sandbox"
assert classify("ios",1106,"false",when,when,seed)=="public_build_reported"
assert classify("ios",1106,"unknown",when,when,seed)=="public_build_unknown_environment"
assert classify("ios","missing","false",when,when,seed)=="unverified_build"
assert classify("ios",1106,"false",None,None,seed)=="unverified_build"
assert classify("ios",1106,"false","2026-12-13T00:00:00Z",when,seed)=="unverified_build"
future=seed+[{"platform":"ios","build":1162,"version":"1.1.21","first_verified_at":"2026-12-17T00:00:00Z","last_verified_at":"2026-12-17T02:00:00Z"}]
assert classify("ios",1162,"false",when,when,future)=="unpublished_build"
assert classify("ios",1162,"false","2026-12-17T01:00:00Z","2026-12-17T01:15:00Z",future)=="public_build_reported"
legacy = seed + [{"platform":"ios","build":1104,"version":"1.1.19","first_verified_at":"2026-12-16T23:09:00Z","last_verified_at":"2026-12-16T23:09:00Z","latest_observation":False}]
assert classify("ios",1104,"false","2026-12-17T01:00:00Z","2026-12-17T01:00:00Z",legacy)=="public_build_reported"
assert classify("ios",1106,"false",when,when,legacy)=="public_build_reported"
assert classify("ios",1104,"false",when,when,legacy)=="unverified_build"
assert classify("ios",1104,"true",when,when,legacy)=="sandbox"
def mock_api(url,params):
    platform=params["filter[platform]"]
    return {"data":[{"attributes":{"platform":platform,"appStoreState":"READY_FOR_SALE","versionString":"9.1"},"relationships":{"build":{"data":{"id":platform}}}}],
            "included":[{"id":platform,"type":"builds","attributes":{"version":"1200","processingState":"VALID"}}]}
with tempfile.TemporaryDirectory() as temp:
    path=Path(temp)/"evidence.json"
    path.write_text(json.dumps(seed))
    rows=refresh_evidence(mock_api,"6804499285",path)
    assert len(rows)==3
    before=next(r for r in rows if r["platform"]=="ios" and r["build"]==1200)["first_verified_at"]
    rows=refresh_evidence(mock_api,"6804499285",path)
    assert next(r for r in rows if r["platform"]=="ios" and r["build"]==1200)["first_verified_at"]==before
    def fail(*args): raise RuntimeError("unavailable")
    assert refresh_evidence(fail,"6804499285",path)==rows
print("PASS conservative historical/after-release, sandbox, unknown, missing evidence, immutable observation, API failure")
