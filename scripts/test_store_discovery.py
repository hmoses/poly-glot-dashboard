import unittest
from refresh_store_discovery import approved_pages, NAMES, APP_ID

class Discovery(unittest.TestCase):
    def get(self, state="APPROVED", visible=True, invalid=False):
        name="CPP-Compare-8-AIs"; _, ident=NAMES[name]
        def api(url,params=None):
            if "appCustomProductPageVersions" in url:
                return {"data":[{"attributes":{"state":state,"version":"1"}}]}
            return {"data":[{"id":ident,"attributes":{"name":name,"visible":visible,
              "url":f"https://{'example.com' if invalid else 'apps.apple.com'}/us/app/id{APP_ID}?ppid={ident}"}}]}
        return api
    def test_approved(self):
        self.assertIn("compare",approved_pages(self.get(),"2026-12-24T12:00:00Z")["approvedProductPages"])
    def test_waiting(self):
        self.assertEqual({},approved_pages(self.get("WAITING_FOR_REVIEW"),"t")["approvedProductPages"])
    def test_hidden(self):
        self.assertEqual({},approved_pages(self.get(visible=False),"t")["approvedProductPages"])
    def test_wrong_url(self):
        with self.assertRaises(ValueError):approved_pages(self.get(invalid=True),"t")
if __name__=="__main__":unittest.main()
