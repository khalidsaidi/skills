"""Re-fetch the topic indexes recorded in coverage.json and compare their article lists.

Usage: python3 -I fetch_topics.py <coverage.json> <out.json>
"""
import json, re, sys, time, urllib.request, urllib.error

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, r.geturl(), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, url, ""


cov = json.load(open(sys.argv[1], encoding="utf-8"))
known = {p["id"] for p in cov["reviewed_pages"]}
result = []
for t in cov["topic_indexes_verified"]:
    status, final, page = fetch(t["url"])
    # Article links inside the topic's main list; drop the site-wide nav/footer by
    # keeping only ids that appear inside an answer link.
    now = sorted(set(re.findall(r"/help/sales-navigator/answer/(a\d+)", page)))
    subtopics = sorted(set(re.findall(r"/help/sales-navigator/topic/(a\d+)", page)))
    before = set(t["article_ids"])
    result.append({
        "id": t["id"], "status": status, "final_url": final,
        "added": sorted(set(now) - before), "removed": sorted(before - set(now)),
        "new_unknown": sorted(set(now) - known), "count_now": len(now), "count_before": len(before),
        "subtopics": subtopics,
    })
    print(t["id"], status, len(before), "->", len(now), "new:", sorted(set(now) - known), flush=True)
    time.sleep(1.5)
json.dump(result, open(sys.argv[2], "w"), indent=1)
