"""
App Store listing for Menare (منارە): new version, keywords, languages, submit.

  python3 appstore/listing.py plan   1.1.1 AuthKey.p8   # show what would change, change nothing
  python3 appstore/listing.py apply  1.1.1 AuthKey.p8   # create version 1.1.1 if needed + write the texts
  python3 appstore/listing.py submit 1.1.1 AuthKey.p8   # attach the newest 1.1.1 build + submit for App Review

Needs ASC_KEY_ID and ASC_ISSUER_ID in the environment (the GitHub secrets).

The texts are in appstore/metadata/<locale>/:
  name.txt, subtitle.txt, privacy_url.txt                 → app information (one per language)
  keywords.txt, description.txt, promotional_text.txt,
  release_notes.txt, support_url.txt, marketing_url.txt   → this version
Only the files that exist are written. A language the app does not have yet gets
everything it lacks copied from the live en-US page (name, subtitle, description, links).
Iraq's App Store searches the English (U.K.) and Arabic pages, so en-GB and ar-SA matter most.
Design & Development Hemn A.Muhammad
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import jwt  # PyJWT

API = "https://api.appstoreconnect.apple.com"
BUNDLE_ID = "com.mandacafe.menare"
BASE = "en-US"
META = Path(__file__).resolve().parent / "metadata"

VERSION_FILES = {"description.txt": "description", "keywords.txt": "keywords",
                 "promotional_text.txt": "promotionalText", "release_notes.txt": "whatsNew",
                 "support_url.txt": "supportUrl", "marketing_url.txt": "marketingUrl"}
INFO_FILES = {"name.txt": "name", "subtitle.txt": "subtitle", "privacy_url.txt": "privacyPolicyUrl"}
COPY_VERSION = ("description", "keywords", "promotionalText", "supportUrl", "marketingUrl")
COPY_INFO = ("name", "subtitle", "privacyPolicyUrl")
LIMITS = {"name": 30, "subtitle": 30, "keywords": 100, "promotionalText": 170,
          "description": 4000, "whatsNew": 4000}
LIVE = {"READY_FOR_SALE", "READY_FOR_DISTRIBUTION"}
EDITABLE = {"PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED",
            "INVALID_BINARY", "READY_FOR_REVIEW"}

mode, version, key_path = sys.argv[1], sys.argv[2], sys.argv[3]
if mode not in ("plan", "apply", "submit"):
    sys.exit("mode must be plan, apply or submit")
write = mode != "plan"
_now = int(time.time())
TOKEN = jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": _now, "exp": _now + 1150,
                    "aud": "appstoreconnect-v1"}, open(key_path).read(), algorithm="ES256",
                   headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})


def call(method, path, body=None, params=None):
    url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        print(f"::error::{method} {path} → HTTP {e.code}\n{e.read().decode(errors='replace')}")
        sys.exit(1)


def try_call(method, path, body=None, params=None):
    """Like call(), but a failure is only a warning (for optional steps)."""
    try:
        return call(method, path, body, params)
    except SystemExit:
        print(f"::warning::{method} {path} failed — going on")
        return None


def state(item):
    a = item["attributes"]
    return a.get("appVersionState") or a.get("state") or a.get("appStoreState") or ""


def short(v):
    return v if v is None or len(v) <= 70 else v[:67] + "…"


def read_texts(locale, files):
    out = {}
    for name, field in files.items():
        p = META / locale / name
        if p.exists():
            text = p.read_text(encoding="utf-8").strip()
            if field in LIMITS and len(text) > LIMITS[field]:
                sys.exit(f"{locale}/{name} is {len(text)} characters, the limit is {LIMITS[field]}")
            out[field] = text
    return out


def sync(kind, parent_kind, parent_id, existing, base, files, copy_fields):
    """Create or update one localization per folder in appstore/metadata."""
    for locale in sorted(p.name for p in META.iterdir() if p.is_dir()):
        wanted = read_texts(locale, files)
        have = existing.get(locale)
        if have is None:
            attrs = {k: base[k] for k in copy_fields if base.get(k)}
            attrs.update(wanted)
            if not attrs:
                continue
            print(f"  + {locale}: new language")
            for k, v in attrs.items():
                print(f"      {k}: {short(v)!r}")
            if write:
                call("POST", f"/v1/{kind}", {"data": {
                    "type": kind, "attributes": {"locale": locale, **attrs},
                    "relationships": {parent_kind: {"data": {
                        "type": parent_kind + "s", "id": parent_id}}}}})
        else:
            cur = have["attributes"]
            if locale == BASE or kind == "appStoreVersionLocalizations":
                # a fresh version can come with empty texts; fill them from the live page
                for k in copy_fields:
                    if not cur.get(k) and base.get(k) and k not in wanted:
                        wanted[k] = base[k]
            changes = {k: v for k, v in wanted.items() if (cur.get(k) or "") != v}
            if not changes:
                print(f"  = {locale}: no change")
                continue
            print(f"  ~ {locale}:")
            for k, v in changes.items():
                print(f"      {k}: {short(cur.get(k))!r}\n        → {short(v)!r}")
            if write:
                call("PATCH", f"/v1/{kind}/{have['id']}", {"data": {
                    "type": kind, "id": have["id"], "attributes": changes}})


def by_locale(items):
    return {i["attributes"]["locale"]: i for i in items}


# ---------------------------------------------------------------- app + versions
app = call("GET", "/v1/apps", params={"filter[bundleId]": BUNDLE_ID})["data"][0]
app_id = app["id"]
print(f"App {app['attributes']['name']} ({app_id}) — {mode} {version}")

versions = call("GET", f"/v1/apps/{app_id}/appStoreVersions",
                params={"filter[platform]": "IOS", "limit": 50})["data"]
live = next((v for v in versions if state(v) in LIVE), None)
target = next((v for v in versions if v["attributes"]["versionString"] == version), None)
if live is None:
    sys.exit("No live version found to copy texts from")
print(f"Live version: {live['attributes']['versionString']} ({state(live)})")

if mode == "submit":
    if target is None:
        sys.exit(f"Version {version} does not exist yet — run with step apply first")
else:
    if target is None:
        other = [v for v in versions if state(v) not in LIVE and state(v) in EDITABLE]
        if other:
            sys.exit(f"Version {other[0]['attributes']['versionString']} is still being prepared "
                     f"({state(other[0])}); finish or delete it first")
        print(f"+ create version {version} (release automatically after approval)")
        if write:
            target = call("POST", "/v1/appStoreVersions", {"data": {
                "type": "appStoreVersions",
                "attributes": {"platform": "IOS", "versionString": version,
                               "releaseType": "AFTER_APPROVAL"},
                "relationships": {"app": {"data": {"type": "apps", "id": app_id}}}}})["data"]
            time.sleep(3)
    elif state(target) not in EDITABLE:
        sys.exit(f"Version {version} is {state(target)} and cannot be changed")
    else:
        print(f"= version {version} exists ({state(target)})")

    if target and write and not target["attributes"].get("copyright") \
            and live["attributes"].get("copyright"):
        call("PATCH", f"/v1/appStoreVersions/{target['id']}", {"data": {
            "type": "appStoreVersions", "id": target["id"],
            "attributes": {"copyright": live["attributes"]["copyright"]}}})
        print(f"  copyright: {live['attributes']['copyright']!r}")

    # ------------------------------------------------------------ version texts
    print("\nVersion texts (keywords, description, What's New):")
    base_v = by_locale(call("GET", f"/v1/appStoreVersions/{live['id']}/appStoreVersionLocalizations",
                            params={"limit": 50})["data"])[BASE]["attributes"]
    # plan without the version yet: compare with the live page (a new version starts as a copy of it)
    have_v = by_locale(call("GET", f"/v1/appStoreVersions/{(target or live)['id']}/appStoreVersionLocalizations",
                            params={"limit": 50})["data"])
    sync("appStoreVersionLocalizations", "appStoreVersion", target["id"] if target else "",
         have_v, base_v, VERSION_FILES, COPY_VERSION)

    # ------------------------------------------------------------ app information
    print("\nApp information (name, subtitle):")
    for attempt in range(6):  # the editable app information appears shortly after a new version
        infos = call("GET", f"/v1/apps/{app_id}/appInfos")["data"]
        live_info = next((i for i in infos if state(i) in LIVE), infos[0])
        edit_info = next((i for i in infos if state(i) not in LIVE
                          and state(i) != "REPLACED_WITH_NEW_INFO"), None)
        if edit_info or not write:
            break
        time.sleep(5)
    base_i = by_locale(call("GET", f"/v1/appInfos/{live_info['id']}/appInfoLocalizations",
                            params={"limit": 50})["data"])[BASE]["attributes"]
    if edit_info is None and write:
        sys.exit("No editable app information yet (it appears once the new version exists)")
    info_for_diff = edit_info or live_info
    have_i = by_locale(call("GET", f"/v1/appInfos/{info_for_diff['id']}/appInfoLocalizations",
                            params={"limit": 50})["data"])
    sync("appInfoLocalizations", "appInfo", info_for_diff["id"], have_i, base_i,
         INFO_FILES, COPY_INFO)

    if write:
        print("\nNow on App Store Connect:")
        for loc, item in sorted(by_locale(call(
                "GET", f"/v1/appStoreVersions/{target['id']}/appStoreVersionLocalizations",
                params={"limit": 50})["data"]).items()):
            a = item["attributes"]
            print(f"  {loc}: keywords={a.get('keywords')!r}")
        for loc, item in sorted(by_locale(call(
                "GET", f"/v1/appInfos/{edit_info['id']}/appInfoLocalizations",
                params={"limit": 50})["data"]).items()):
            a = item["attributes"]
            print(f"  {loc}: name={a.get('name')!r} subtitle={a.get('subtitle')!r}")
    sys.exit(0)

# ---------------------------------------------------------------- submit
if state(target) not in EDITABLE:
    sys.exit(f"Version {version} is {state(target)} — nothing to submit")
builds = call("GET", "/v1/builds", params={
    "filter[app]": app_id, "filter[preReleaseVersion.version]": version,
    "sort": "-uploadedDate", "limit": 10})["data"]
if builds and builds[0]["attributes"].get("processingState") == "PROCESSING":
    sys.exit(f"Newest build {version} ({builds[0]['attributes']['version']}) is still processing at Apple "
             "— run again in a few minutes so the newest build is the one submitted")
ready = [b for b in builds if b["attributes"].get("processingState") == "VALID"
         and not b["attributes"].get("expired")]
if not ready:
    sys.exit(f"No processed build for {version} yet "
             f"({[(b['attributes']['version'], b['attributes'].get('processingState')) for b in builds]}) "
             "— wait until Apple finishes processing, then run again")
build = ready[0]
print(f"Build {version} ({build['attributes']['version']}) uploaded {build['attributes'].get('uploadedDate')}")
if build["attributes"].get("usesNonExemptEncryption") is None:
    # Info.plist says ITSAppUsesNonExemptEncryption = false
    call("PATCH", f"/v1/builds/{build['id']}", {"data": {
        "type": "builds", "id": build["id"], "attributes": {"usesNonExemptEncryption": False}}})
call("PATCH", f"/v1/appStoreVersions/{target['id']}/relationships/build",
     {"data": {"type": "builds", "id": build["id"]}})
print("  attached to the version")

# notes for the reviewer (appstore/review_notes.txt), e.g. what a resubmission fixes
notes_file = Path(__file__).resolve().parent / "review_notes.txt"
if notes_file.exists():
    notes = notes_file.read_text(encoding="utf-8").strip()[:4000]
    detail = try_call("GET", f"/v1/appStoreVersions/{target['id']}/appStoreReviewDetail")
    detail = (detail or {}).get("data")
    if detail:
        ok = try_call("PATCH", f"/v1/appStoreReviewDetails/{detail['id']}", {"data": {
            "type": "appStoreReviewDetails", "id": detail["id"], "attributes": {"notes": notes}}})
    else:
        ok = try_call("POST", "/v1/appStoreReviewDetails", {"data": {
            "type": "appStoreReviewDetails", "attributes": {"notes": notes},
            "relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": target["id"]}}}}})
    print("  review notes written" if ok else "  review notes NOT written")

open_subs = call("GET", "/v1/reviewSubmissions", params={
    "filter[app]": app_id, "filter[platform]": "IOS",
    "filter[state]": "READY_FOR_REVIEW,UNRESOLVED_ISSUES"})["data"]
if open_subs:
    sub = open_subs[0]
    print(f"Using open review submission {sub['id']} ({sub['attributes'].get('state')})")
else:
    sub = call("POST", "/v1/reviewSubmissions", {"data": {
        "type": "reviewSubmissions", "attributes": {"platform": "IOS"},
        "relationships": {"app": {"data": {"type": "apps", "id": app_id}}}}})["data"]
    print(f"New review submission {sub['id']}")
items = call("GET", f"/v1/reviewSubmissions/{sub['id']}/items",
             params={"include": "appStoreVersion"})["data"]
if not any((i.get("relationships", {}).get("appStoreVersion", {}).get("data") or {}).get("id")
           == target["id"] for i in items):
    call("POST", "/v1/reviewSubmissionItems", {"data": {
        "type": "reviewSubmissionItems", "relationships": {
            "reviewSubmission": {"data": {"type": "reviewSubmissions", "id": sub["id"]}},
            "appStoreVersion": {"data": {"type": "appStoreVersions", "id": target["id"]}}}}})
# after a rejection the version item must be marked as fixed before sending it again
for i in items:
    if (i.get("attributes") or {}).get("state") in ("REJECTED", "UNRESOLVED_ISSUES"):
        if try_call("PATCH", f"/v1/reviewSubmissionItems/{i['id']}", {"data": {
                "type": "reviewSubmissionItems", "id": i["id"], "attributes": {"resolved": True}}}):
            print(f"  item {i['id']} marked as resolved")
done = call("PATCH", f"/v1/reviewSubmissions/{sub['id']}", {"data": {
    "type": "reviewSubmissions", "id": sub["id"], "attributes": {"submitted": True}}})["data"]
print(f"Submitted {version} for App Review — {done['attributes'].get('state')}")
