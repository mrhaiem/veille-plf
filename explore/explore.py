import urllib.request, json, os, time
UA = {"User-Agent": "Mozilla/5.0 (veille-plf-2027)"}
miss = "1492 1607 1841 1843".split()
out = {}
for n in miss:
    for url in (f"https://www.assemblee-nationale.fr/dyn/opendata/AMANR5L17PO838901B3609P0D1N00{n}.xml",
                f"https://www.assemblee-nationale.fr/dyn/17/amendements/3609/AN/{n}"):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                out.setdefault(n, {})[url.rsplit("/", 1)[-1][:12]] = r.read().decode("utf-8", "replace")
        except Exception as e:
            out.setdefault(n, {})["err_" + url[-30:]] = str(e)
        time.sleep(0.3)
json.dump(out, open("explore/out/an_missing2.json", "w"), ensure_ascii=False)
