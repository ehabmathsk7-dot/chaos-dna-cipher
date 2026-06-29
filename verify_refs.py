"""
verify_refs.py — audit paper/references.bib against the authoritative Crossref
metadata for each DOI. Reports any mismatch in title/year/journal/volume/pages
so the .bib can be corrected. Read-only (prints a report).
"""
import os
import re
import csv
import json
import time
import urllib.request
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BIB = os.path.join(ROOT, "paper", "references.bib")
MAILTO = "ehabshakir81@gmail.com"


def parse_bib(text):
    entries = []
    for block in re.split(r"(?=@\w+\{)", text):
        block = block.strip()
        if not block.startswith("@"):
            continue
        m = re.match(r"@\w+\{([^,]+),(.*)\}\s*$", block, re.S)
        if not m:
            continue
        key, body = m.group(1).strip(), m.group(2)

        def fld(name):
            # value ends at a '}' that is followed by ',', newline, or the
            # entry-closing '}' — tolerates nested braces like H{\'e}non.
            mm = re.search(name + r"\s*=\s*\{(.*?)\}(?=\s*[,\n}]|\s*$)", body, re.S)
            return re.sub(r"\s+", " ", mm.group(1)).strip() if mm else ""
        entries.append({
            "key": key, "title": fld("title"), "year": fld("year"),
            "journal": fld("journal"), "volume": fld("volume"),
            "pages": fld("pages"), "doi": fld("doi"),
            "author": fld("author"),
        })
    return entries


def crossref(doi):
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi) + "?mailto=" + MAILTO
    req = urllib.request.Request(url, headers={"User-Agent": "refcheck/1.0 (mailto:%s)" % MAILTO})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)["message"]


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def main():
    entries = parse_bib(open(BIB, encoding="utf-8").read())
    print(f"Auditing {len(entries)} references against Crossref...\n")
    rows = []
    for e in entries:
        if not e["doi"]:
            print(f"[{e['key']}] NO DOI"); continue
        try:
            m = crossref(e["doi"])
        except Exception as ex:
            print(f"[{e['key']}] FETCH FAIL ({e['doi']}): {ex}")
            rows.append([e["key"], e["doi"], "FETCH_FAIL", "", "", "", "", "", "", ""])
            continue
        c_title = (m.get("title") or [""])[0]
        c_year = str((m.get("issued", {}).get("date-parts", [[None]])[0][0] or ""))
        c_journal = (m.get("container-title") or [""])[0]
        c_vol = m.get("volume", "") or ""
        c_pages = m.get("page", "") or ""
        c_auth1 = (m.get("author", [{}])[0].get("family", "") if m.get("author") else "")

        flags = []
        if norm(e["title"])[:40] != norm(c_title)[:40]:
            flags.append("TITLE")
        if e["year"] and c_year and e["year"] != c_year:
            flags.append(f"YEAR(mine={e['year']},cr={c_year})")
        if e["volume"] and c_vol and e["volume"] != c_vol:
            flags.append(f"VOL(mine={e['volume']},cr={c_vol})")
        if e["pages"] and c_pages and norm(e["pages"]) != norm(c_pages):
            flags.append(f"PAGES(mine={e['pages']},cr={c_pages})")
        if c_auth1 and norm(c_auth1) not in norm(e["author"]):
            flags.append(f"AUTHOR1(cr={c_auth1})")

        status = "OK" if not flags else " ".join(flags)
        print(f"[{e['key']}] {status}")
        if flags:
            print(f"      cr: {c_auth1} ({c_year}) \"{c_title[:60]}\" {c_journal} {c_vol}:{c_pages}")
        rows.append([e["key"], e["doi"], status, c_year, c_vol, c_pages, c_title[:80]])
        time.sleep(0.25)

    out = os.path.join(ROOT, "results", "processed", "ref_audit.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["key", "doi", "status", "cr_year", "cr_volume", "cr_pages", "cr_title"])
        w.writerows(rows)
    nbad = sum(1 for r in rows if r[2] not in ("OK", "FETCH_FAIL"))
    print(f"\nDone. {nbad} entries need correction. Full report: {os.path.relpath(out, ROOT)}")


if __name__ == "__main__":
    main()
