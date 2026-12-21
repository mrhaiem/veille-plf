import urllib.request, json, os, time
UA = {"User-Agent": "Mozilla/5.0 (veille-plf-2027)"}
miss = "1901 1902 1903 1904 1905 1906 1907 1908 1909 1910 1911 1912 1914 1915 1916 1917 1918 1919 1920 1921 1922 1923 1924 1925 1926 1927 1928 1929 1930 1931 1932 1933 1934 1935 1936 1938 1939 1940 1941 1942 1943 1944 1945 1946 1948 1949 1950 1951 1896 1897 1898 1899 1900 1913 1937 1947".split()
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
json.dump(out, open("explore/out/an_missing.json", "w"), ensure_ascii=False)
