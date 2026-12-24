import unittest, tempfile, json
from pathlib import Path
from refresh_release_status import collect, write_snapshot

def version(platform, version, build, state, date, processing="VALID"):
    ident=platform+"-"+version
    row={"id":ident,"attributes":{"platform":platform,"versionString":version,"appStoreState":state,"createdDate":date},"relationships":{"build":{"data":{"id":ident}}}}
    included={"type":"builds","id":ident,"attributes":{"version":str(build),"processingState":processing}}
    return row,included

def fixture(fail=False,regressed=False):
    def api(url,params):
        platform=params["filter[platform]"] if params else "IOS"
        if fail and platform=="MAC_OS": raise RuntimeError("not available")
        if "page=2" in url:
            rows=[version("IOS","1.1.23",1230,"READY_FOR_DISTRIBUTION","2026-12-23T12:00:00Z")]
        elif platform=="IOS":
            rows=[version("IOS","1.1.24",1231,"WAITING_FOR_REVIEW","2026-12-24T12:00:00Z"),
                  version("IOS","1.1.21",1199,"READY_FOR_SALE","2026-12-20T00:00:00Z")]
        else:
            rows=[version("MAC_OS","3.15",999 if regressed else 1105,"READY_FOR_SALE","2026-12-14T00:00:00Z"),
                  version("MAC_OS","3.14",1103,"PREPARE_FOR_SUBMISSION","2026-12-10T00:00:00Z")]
        return {"data":[r[0] for r in rows],"included":[r[1] for r in rows],"links":{"next":"https://api.appstoreconnect.apple.com/v1/apps/6804499285/appStoreVersions?page=2" if platform=="IOS" and "page=2" not in url else None}}
    return api

class ReleaseTests(unittest.TestCase):
    def test_paginated_release_and_pending(self):
        result=collect(fixture(),"6804499285",[],"2026-12-24T13:00:00Z")
        self.assertEqual(result["platforms"]["ios"]["public"]["build"],1230)
        self.assertEqual(result["platforms"]["ios"]["pending"]["build"],1231)
        self.assertIsNone(result["platforms"]["macos"]["pending"])
    def test_failure_preserves_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"release-status.json";path.write_text('{"old":true}')
            with self.assertRaises(RuntimeError):
                write_snapshot(path,collect(fixture(fail=True),"6804499285",[],"2026-12-24T13:00:00Z"))
            self.assertEqual(json.loads(path.read_text()),{"old":True})
    def test_regressed_build_rejected(self):
        with self.assertRaises(ValueError):
            collect(fixture(regressed=True),"6804499285",[{"platform":"macos","build":1105}],"2026-12-24T13:00:00Z")

if __name__=="__main__": unittest.main()
