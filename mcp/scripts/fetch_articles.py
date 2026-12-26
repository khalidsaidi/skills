"""Fetch Sales Navigator help articles and save normalized text plus metadata.

Usage: python3 -I fetch_articles.py <source-index.txt> <out_dir> [extra_ids_file]
Writes <out_dir>/raw/<id>.txt and appends one JSON line per article to <out_dir>/meta.jsonl.
Already-fetched ids (present in meta.jsonl) are skipped, so it can resume.
"""
import csv, hashlib, html, json, os, re, sys, time, urllib.request, urllib.error

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
BASE = "https://www.linkedin.com/help/sales-navigator/answer/"


def text_of(fragment):
    fragment = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", fragment)
    fragment = re.sub(r"(?i)<br\s*/?>", "\n", fragment)
    fragment = re.sub(r"(?i)</(p|li|h[1-6]|div|tr|section)>", "\n", fragment)
    fragment = re.sub(r"(?i)<li\b[^>]*>", "\n- ", fragment)
    fragment = re.sub(r"<[^>]+>", " ", fragment)
    fragment = html.unescape(fragment)
    lines = [re.sub(r"[ \t\u00a0]+", " ", l).strip() for l in fragment.split("\n")]
    out, prev = [], None
    for l in lines:
        if l in ("-", "") or l == prev:
            prev = l
            continue
        if True:
            out.append(l)
        prev = l
    return "\n".join(out)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, r.geturl(), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, url, e.read().decode("utf-8", "replace")


def parse(page):
    title = re.search(r"<title>(.*?)</title>", page, re.S)
    title = html.unescape(title.group(1)).split("|")[0].strip() if title else ""
    updated = re.search(r"Last updated:\s*([^<]+)", page)
    updated = updated.group(1).strip() if updated else ""
    first = page.find('article-content')
    start = page.rfind('<h1', 0, first) if first >= 0 else -1
    if start < 0:
        start = first
    ends = [i for i in (page.find('class="related-articles'), page.find('Tagged in', max(first, 0)),
                        page.find('Contact Sales Navigator support', max(first, 0))) if i > 0]
    end = min(ends) if ends else -1
    body = text_of(page[start:end] if start >= 0 and end > start else page)
    body = re.sub(r"(?m)^Last updated:.*$", "", body).strip()
    links = sorted(set(re.findall(r"/help/sales-navigator/answer/(a\d+)", page)))
    return title, updated, body, links


def main():
    index, out = sys.argv[1], sys.argv[2]
    os.makedirs(os.path.join(out, "raw"), exist_ok=True)
    ids = [row["id"] for row in csv.DictReader(open(index, encoding="utf-8"))]
    if len(sys.argv) > 3:
        ids += [l.strip() for l in open(sys.argv[3]) if l.strip()]
    meta_path = os.path.join(out, "meta.jsonl")
    done = set()
    if os.path.exists(meta_path):
        done = {json.loads(l)["id"] for l in open(meta_path) if l.strip()}
    with open(meta_path, "a", encoding="utf-8") as meta:
        for i, aid in enumerate(dict.fromkeys(ids)):
            if aid in done or not re.fullmatch(r"a\d+", aid):
                continue
            status, final, page = fetch(BASE + aid)
            title, updated, body, links = parse(page)
            open(os.path.join(out, "raw", aid + ".txt"), "w", encoding="utf-8").write(body)
            rec = {"id": aid, "status": status, "final_url": final, "title": title, "updated": updated,
                   "sha256": hashlib.sha256(body.encode()).hexdigest(), "chars": len(body), "links": links}
            meta.write(json.dumps(rec) + "\n")
            meta.flush()
            print(i, aid, status, updated, title[:60], flush=True)
            time.sleep(1.5)


if __name__ == "__main__":
    main()
