"""Reject inconsistent connected conversion snapshots before Pages deployment."""
import json
from pathlib import Path
from collections import defaultdict
p=Path(__file__).resolve().parents[1]/"data"/"posthog.json"
data=json.loads(p.read_text())
if not data.get("connected"):
    print("PostHog disconnected; data must be unavailable, not zero.")
    assert not data.get("events")
else:
    assert data.get("conversion_environment_schema")==2, "Missing release-aware schema"
    totals=defaultdict(int)
    for row in data["conversion"]:
        assert row["environment"] in {"sandbox","unpublished_build","public_build_reported","public_build_unknown_environment","unverified_build"}
        assert row["install_cohort"] in {"legacy_existing","new_or_unknown","unattributed"}
        assert isinstance(row["count"],int) and row["count"]>=0
        if data.get("production_event_schema")==1:
            assert set(row)=={"event","platform","build","plan","environment","install_cohort","provider","count"}
            assert row["platform"] in {"ios","macos","unknown"}
            assert row["build"]=="Unattributed build" or (row["build"].isdigit() and int(row["build"])>0)
            assert row["plan"] in {"monthly","annual","unknown"}
            assert row["provider"] in {"chatgpt","claude","gemini","grok","perplexity","mistral","duckduckgo","huggingchat","unknown"}
        totals[row["event"]]+=row["count"]
    assert set(totals)<=set(data["events"])
    assert all(totals[event]==count for event,count in data["events"].items()), "Conversion source totals do not reconcile"
    print("PASS conversion source totals and release-aware environment/cohort schema")
