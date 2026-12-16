"""Conservative release-aware classification for consented checkout event aggregates."""
import json
from datetime import datetime, timezone
from pathlib import Path

PUBLIC_STATES = {"READY_FOR_SALE", "READY_FOR_DISTRIBUTION"}
PLATFORMS = {"IOS": "ios", "MAC_OS": "macos"}


def instant(value):
    try:
        value = str(value).replace(" UTC", "+00:00").replace("Z", "+00:00")
        parsed = datetime.fromisoformat(value)
        return (parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
    except (ValueError, TypeError, OverflowError):
        return None


def classify(platform, build, sandbox, earliest, latest, evidence):
    """Unknown is deliberately not promoted to production; user identity/payment never inferred."""
    if str(sandbox).lower() in ("true", "1"):
        return "sandbox"
    try:
        build = int(build)
    except (ValueError, TypeError):
        return "unverified_build"
    lo, hi = instant(earliest), instant(latest)
    if not lo or not hi or lo > hi:
        return "unverified_build"
    platform_rows = [r for r in evidence if r.get("platform") == platform]
    for r in platform_rows:
        verified = instant(r.get("last_verified_at"))
        if r.get("latest_observation", True) and verified and int(r["build"]) < build and verified >= hi:
            return "unpublished_build"
    for r in platform_rows:
        first = instant(r.get("first_verified_at"))
        if int(r["build"]) == build and first and first <= lo:
            return "public_build_reported" if str(sandbox).lower() in ("false", "0") else "public_build_unknown_environment"
    return "unverified_build"


def load_evidence(path):
    try:
        rows = json.loads(Path(path).read_text(encoding="utf8"))
        if not isinstance(rows, list):
            return []
        return [r for r in rows if isinstance(r, dict) and r.get("platform") in PLATFORMS.values()
                and str(r.get("build", "")).isdigit() and instant(r.get("first_verified_at"))
                and instant(r.get("last_verified_at")) and instant(r["first_verified_at"]) <= instant(r["last_verified_at"])]
    except (OSError, ValueError, TypeError):
        return []


def refresh_evidence(api_get, app_id, path):
    """Record only validated public app versions and their exact valid attached build."""
    previous = load_evidence(path)
    current = {}
    try:
        for apple_platform, platform in PLATFORMS.items():
            response = api_get(f"https://api.appstoreconnect.apple.com/v1/apps/{app_id}/appStoreVersions",
                {"filter[platform]": apple_platform, "filter[appStoreState]": "READY_FOR_SALE",
                 "include": "build", "fields[appStoreVersions]": "versionString,appStoreState,platform,build",
                 "fields[builds]": "version,processingState", "limit": 100})
            if response.get("links", {}).get("next"):
                raise ValueError("Incomplete public build inventory")
            included = {r["id"]: r["attributes"] for r in response.get("included", [])
                        if r.get("type") == "builds" and r.get("attributes", {}).get("processingState") == "VALID"}
            candidates = []
            for v in response.get("data", []):
                attrs = v.get("attributes", {})
                if attrs.get("platform") != apple_platform or attrs.get("appStoreState") not in PUBLIC_STATES:
                    continue
                b = included.get((v.get("relationships", {}).get("build", {}).get("data") or {}).get("id"), {})
                if str(b.get("version", "")).isdigit():
                    candidates.append((int(b["version"]), attrs["versionString"]))
            if not candidates:
                raise ValueError("No verified public build")
            build, version = max(candidates)
            if any(int(r["build"]) > build for r in previous if r["platform"] == platform):
                raise ValueError("Public build evidence regressed")
            current[platform] = candidates
    except Exception as exc:
        print("Public build evidence refresh unavailable:", type(exc).__name__, "(retaining previous verification)")
        return previous
    now = datetime.now(timezone.utc).isoformat()
    for platform, candidates in current.items():
        latest = max(build for build, _ in candidates)
        for build, version in candidates:
            row = next((r for r in previous if r["platform"] == platform and int(r["build"]) == build), None)
            if row and build == latest:
                row["last_verified_at"] = max(instant(row["last_verified_at"]), instant(now)).isoformat()
                row["latest_observation"] = True
            elif not row:
                previous.append({"platform": platform, "build": build, "version": version,
                                 "first_verified_at": now, "last_verified_at": now,
                                 "latest_observation": build == latest})
    Path(path).write_text(json.dumps(previous, indent=2) + "\n", encoding="utf8")
    return previous
