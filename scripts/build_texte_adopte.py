#!/usr/bin/env python3
"""Construit texte_adopte.json : texte définitif du PLF 2027 (T.A. n° 413, lecture définitive à l'AN,
18 décembre 2026) découpé en blocs, et tous les amendements adoptés qui l'ont construit, rattachés
chacun à l'endroit du texte qu'ils ont modifié.

Amendements retenus :
- Sénat, 1re lecture (texte n° 155) : tous les amendements et sous-amendements au sort « Adopté » ;
- Assemblée, nouvelle lecture (texte n° 3609) : les amendements retenus par le Gouvernement dans les
  deux engagements de responsabilité (art. 49, al. 3) des 11 et 14 décembre (listes publiées par l'AN).
Le texte de 1re lecture de l'AN ayant été rejeté (1re partie rejetée le 4 novembre), aucun amendement
de cette lecture ne subsiste dans le texte.

Rattachement :
1. article : numéro de navette (« ART. 2 TER », « Article 13 ») ; pour un article additionnel
   (« après l'article 13 »), l'article de la navette qu'il a créé est retrouvé par la similitude de
   son dispositif avec le texte des articles « 13 bis », « 13 ter »… ; à défaut (article supprimé
   depuis), par l'ordre d'adoption ;
2. alinéa : les mots du dispositif (fenêtres de 6 mots) retrouvés dans le texte de l'article ;
   à défaut, pour l'AN, le numéro d'alinéa cité (les numéros d'alinéas du texte définitif sont ceux
   du texte n° 3609) ; à défaut, l'intitulé de l'article.

Usage : python scripts/build_texte_adopte.py --sources [sortie.json]   (tout refaire depuis sources/)
        python scripts/build_texte_adopte.py blocs.json senat_adoptes.json an3609.json [complements.json …] sortie.json
"""
import html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import defaultdict

# Listes des amendements retenus par le Gouvernement en nouvelle lecture (49.3)
# 1re partie : lettre du 11 décembre 2026 ; 2de partie et ensemble : lettre du 14 décembre 2026.
RETENUS_P1 = """1876 1837 438 1871 1847 1872 1256 1261 1638 1639 1688 1829 1869 1870 1692 1853 1695 1845 1868 1703
1824 1854 1710 1834 1713 1822 1721 1772 1776 1777 1778 1814 1812 1779 1832 1835 1833 1855 1780 1781 1782 1783 1816
1785 1817 1786 1818 1819 1820 1856 1857 1858 1859 1821 1788 1789 1790 1346 1860 1791 1873 1842 1810 1823 1792 1793
1794 1795 1840 1796 1797 1798 1861 1851 1862 1843 1826 1825 1852 1846 1863 1811 1864 1799 1800 1865 1802 1803 1849
1804 1838 1844 1828 1827 1830 1805 1806 1831 1841 1839 1808 1809 819 1836 1490 1607 1815 139 1489 1784 1491 119 1813
1807 1848 1866 133 1364 153 1371 1875 1850""".split()
RETENUS_P2 = """1938 1951 1939 1910 1920 1940 1909 1921 1902 1941 1929 1911 1942 1933 1904 1917 1901 1903 1912 1930 1914 1915
1916 1906 1936 1945 1919 1923 1492 1922 1925 1926 1905 1924 1927 1928 1944 1918 1883 1948 1949 1884 1895 1879 1880
1898 1885 1943 1931 1932 1893 1894 1882 1881 1877 1887 1878 1896 1950 1934 1891 1892 1907 1946 1908 1899 1888 1900
1935 1889 1890 1886 1897""".split()

# Retenus dans les listes mais déclarés irrecevables après publication (art. 45 de la Constitution,
# « entonnoir ») : ils ne figurent pas dans le texte.
EXCLUS = {"1607", "1841", "1843"}

ORD = ["", "bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "nonies", "decies", "undecies",
       "duodecies", "terdecies", "quaterdecies", "quindecies", "sexdecies", "septdecies", "octodecies", "novodecies",
       "vicies", "unvicies", "duovicies", "tervicies", "quatervicies", "quinvicies", "sexvicies", "septvicies"]
ETATS = {"57": "état a", "58": "état b", "59": "état c", "60": "état d", "62": "état e", "61": "état g"}


def clean(h):
    """HTML -> texte, paragraphes séparés par \n."""
    h = h or ""
    h = re.sub(r"(?i)<\s*(br|/p|/div|/li|/tr|/h\d)\s*/?>", "\n", h)
    h = re.sub(r"(?i)</t[dh]>", " ", h)
    t = html.unescape(re.sub(r"<[^>]+>", "", h)).replace("\xa0", " ").replace("\u202f", " ")
    t = "\n".join(re.sub(r"[ \t]+", " ", x).strip() for x in t.split("\n"))
    return re.sub(r"\n{2,}", "\n", t).strip()


def norm(t):
    t = html.unescape(t).lower().replace("\xa0", " ").replace("\u202f", " ")
    t = t.replace("’", "'").replace("‘", "'").replace("‑", "-").replace("–", "-").replace("œ", "oe")
    return re.findall(r"[0-9a-zà-ÿ]+", t)


def block_text(b):
    t = re.sub(r"<[^>]+>", " ", b.get("h", ""))
    for r in b.get("rows") or []:
        t += " " + " ".join(re.sub(r"<[^>]+>", " ", c["h"]) for c in r)
    return t


def nav_key(s):
    """« ART. 2 TER » / « Article 13 » / « Article 82 octies A » -> « 2 ter » ; « liminaire »."""
    s = re.sub(r"\s+", " ", s or "").strip()
    # suffixes du plus long au plus court, en mot entier : « 19 TERDECIES » ne doit pas être lu « 19 ter »
    suf = "|".join(sorted((o for o in ORD if o), key=len, reverse=True))
    m = re.search(r"(liminaire|premier|1er|\d+)((?:\s+(?:%s)\b)?)((?:\s+[A-Z]\b)?)" % suf, s, re.I)
    if not m:
        return ""
    n = m.group(1).lower()
    n = "1" if n in ("premier", "1er") else n
    return " ".join(x for x in (n, m.group(2).strip().lower(), m.group(3).strip().upper()) if x)


def windows(words, k=6):
    return {" ".join(words[i:i + k]) for i in range(0, max(0, len(words) - k + 1))}


def main(blocks_path, senat_path, an_path, *rest):
    out_path = rest[-1]
    blocks = json.load(open(blocks_path, encoding="utf-8"))
    senat = json.load(open(senat_path, encoding="utf-8"))
    an = json.load(open(an_path, encoding="utf-8"))
    for cp in rest[:-1]:
        an.update(json.load(open(cp, encoding="utf-8")))

    # grands tableaux (états A à G) : un bloc par mission / rubrique, pour placer les amendements de crédits
    split = []
    for b in blocks:
        rows = b.get("rows") or []
        if b["t"] == "al" and len(rows) > 30:
            groups, cur = [], []
            for r in rows:
                first = r[0]["h"] if r else ""
                bold = first.startswith("<b>") and len(r) >= 2 and re.search(r"\d", " ".join(c["h"] for c in r[1:]))
                if bold and cur and any(len(x) >= 2 for x in cur):
                    groups.append(cur); cur = []
                cur.append(r)
            if cur:
                groups.append(cur)
            for k, g in enumerate(groups):
                nb = {"t": "al", "n": b.get("n") if k == 0 else None, "h": b["h"] if k == 0 else "", "rows": g}
                if b.get("tag") and k == 0:
                    nb["tag"] = b["tag"]
                if k:
                    nb["cont"] = 1
                split.append(nb)
        else:
            split.append(b)
    blocks = split

    # articles de la navette -> indice du bloc d'intitulé et blocs de l'article
    art_of_nav, art_blocks, order = {}, defaultdict(list), []
    cur = None
    for i, b in enumerate(blocks):
        if b["t"] == "art":
            cur = i
            order.append(i)
            for nv in b.get("nav") or []:
                art_of_nav.setdefault(nv, i)
        elif cur is not None and b["t"] == "al":
            art_blocks[cur].append(i)
    words = {i: norm(block_text(blocks[i])) for i in range(len(blocks))}
    wins = {i: windows(w) for i, w in words.items()}
    art_words = {a: set(w for j in art_blocks[a] for w in words[j]) for a in order}

    def base_of(nv):
        return nv.split()[0] if nv else ""

    def additional_candidates(after):
        """Articles de la navette placés après l'article « after » et portant le même numéro de base
        (« 13 bis », « 13 ter »…, « 82 nonies A »…)."""
        base = after.split()[0] if after else ""
        start = art_of_nav.get(after)
        res = []
        if start is None:
            return res
        k = order.index(start) + 1
        while k < len(order):
            i = order[k]
            nav = blocks[i].get("nav") or []
            if not nav or nav[0].split()[0] != base:
                break
            res.append((nav[0], i))
            k += 1
        return res

    _aw = {}

    def art_wins(a):
        if a not in _aw:
            _aw[a] = set().union(*[wins[j] for j in art_blocks[a]]) if art_blocks[a] else set()
        return _aw[a]

    def similarity(disp_words, a):
        s = set(w for w in disp_words if len(w) > 3)
        if not s or not art_words.get(a):
            return 0.0
        return len(s & art_words[a]) / len(s)

    def locate(a, disp, ch):
        """Bloc précis dans l'article a (indice de bloc) et précision."""
        if a is None:
            return None, ""
        # le gage (« La perte de recettes… est compensée… ») est commun à des centaines d'amendements
        dn = "\n".join(x for x in disp.split("\n") if not re.search(r"perte de recettes|due concurrence|taxe additionnelle|Pour compenser", x, re.I))
        w = norm(dn)
        dw = windows(w)
        best, score = None, 0
        for j in art_blocks[a]:
            hits = len(dw & wins[j])
            if hits > score:
                best, score = j, hits
        if best is not None and score >= 2:
            return best, "texte"
        if ch == "AN":
            m = re.search(r"alin[ée]as?\s+(\d+)", dn)
            if m:
                n = int(m.group(1))
                cand = [j for j in art_blocks[a] if blocks[j].get("n") and blocks[j]["n"] <= n]
                if cand:
                    j = max(cand, key=lambda j: blocks[j]["n"])
                    return j, "alinea" if blocks[j]["n"] == n else "alinea~"
        return a, "article"

    amdts = []

    # ---------------------------------------------------------------- Sénat
    pending_add = defaultdict(list)
    for x in senat:
        sub = x.get("Subdivision", "")
        disp = clean(x.get("Dispositif", ""))
        num = x.get("Numéro", "").strip()
        rec = {"ch": "S", "num": num, "sa": x.get("Nature", "").strip().startswith("S/"),
               "aut": re.sub(r"\s+", " ", x.get("Auteur", "")).strip(), "nom": x.get("Au nom de", "").strip(),
               "d": x.get("Date de saisie du sort", "")[:16], "u": ("https:" + x["Url amendement"]) if x.get("Url amendement", "").startswith("//") else x.get("Url amendement", ""),
               "x": clean(x.get("Objet", "")), "p": disp, "sub": sub}
        m_etat = re.search(r"\(État ([A-G])", sub)
        m_add = re.search(r"(?:art\. add\.|Article additionnel)\s+(après|avant)\s+(?:l['’])?article\s+(.+)$", sub, re.I)
        if m_etat:
            a = art_of_nav.get("état " + m_etat.group(1).lower())
        elif m_add:
            pending_add[(m_add.group(1).lower(), nav_key(m_add.group(2)))].append(rec)
            continue
        else:
            a = art_of_nav.get(nav_key(sub))
        rec["a"] = a
        amdts.append(rec)

    # ---------------------------------------------------------------- AN nouvelle lecture
    pending_an_add = defaultdict(list)
    retenus = [(n, 1) for n in RETENUS_P1] + [(n, 2) for n in RETENUS_P2]
    seen = set()
    for n, part in retenus:
        if n in seen or n in EXCLUS:
            continue
        seen.add(n)
        v = an.get(n)
        if not v:
            print("!! amendement AN absent des données :", n)
            continue
        art = v.get("art", "")
        aut = html.unescape(v.get("aut", "")).replace("\xa0", " ")
        rec = {"ch": "AN", "num": n, "aut": re.sub(r"\s+", " ", aut).strip(), "nom": "",
               "d": "2026-12-11" if part == 1 else "2026-12-14",
               "u": f"https://www.assemblee-nationale.fr/dyn/17/amendements/3609/AN/{n}",
               "x": clean(v.get("e", "")), "p": clean(v.get("p", "")), "sub": art}
        k = nav_key(art)
        if re.match(r"(?i)^(après|avant)", art):
            pending_an_add[(art.split()[0].lower().replace("è", "e"), k)].append(rec)
            continue
        a = art_of_nav.get(ETATS[k]) if k in ETATS and re.search(r"(?i)mission|programme|crédits|autorisations d.engagement|ligne", rec["p"][:400]) else art_of_nav.get(k)
        if a is None:
            a = art_of_nav.get(k)
        rec["a"] = a
        amdts.append(rec)

    # ---------------------------------------------------------------- articles additionnels
    def place_additional(groups, ch):
        for (pos, after), recs in groups.items():
            cands = additional_candidates(after)
            taken = defaultdict(int)
            unplaced = []
            for r in sorted(recs, key=lambda r: r["d"]):
                dw = windows(norm(r["p"]))
                scored = sorted(((len(dw & art_wins(c[1])), similarity(norm(r["p"]), c[1]), c) for c in cands), key=lambda t: (t[0], t[1]), reverse=True)
                if scored and (scored[0][0] >= 3 or (scored[0][0] >= 1 and scored[0][1] >= 0.6)):
                    best = scored[0][2]
                    r["a"] = best[1]; taken[best[1]] += 1
                else:
                    unplaced.append(r)
            # articles créés puis supprimés : pas de texte, on suit l'ordre d'adoption
            free = [c for c in cands if blocks[c[1]].get("supp") and not taken[c[1]]] if ch == "S" else []
            free.sort(key=lambda c: ORD.index(c[0].split()[1]) if len(c[0].split()) > 1 and c[0].split()[1] in ORD else 99)
            groups_txt = []
            for r in unplaced:
                key = " ".join(norm(r["p"])[:40])
                same = next((g for g in groups_txt if g[0] == key), None)
                if same:
                    same[1].append(r)
                else:
                    groups_txt.append((key, [r]))
            for key, rs in groups_txt:
                if free:
                    nv, i = free.pop(0)
                    for r in rs:
                        r["a"] = i; r["approx"] = 1
                else:
                    i = art_of_nav.get(after)
                    for r in rs:
                        r["a"] = i; r["approx"] = 1
            for r in recs:
                r["add"] = 1
                amdts.append(r)

    place_additional(pending_add, "S")
    place_additional(pending_an_add, "AN")

    # ---------------------------------------------------------------- alinéa précis
    for r in amdts:
        a = r.get("a")
        if a is None:
            r["b"] = None; r["prec"] = ""
            continue
        if re.match(r"(?i)^\s*(I\.\s*–\s*)?supprimer cet article", r["p"]) or r.get("add") and blocks[a].get("supp"):
            r["b"], r["prec"] = a, "article"
            continue
        if r.get("add") and not r.get("approx"):
            r["b"], r["prec"] = a, "creation"   # l'amendement a créé l'article entier
            continue
        b, prec = locate(a, r["p"], r["ch"])
        r["b"], r["prec"] = b, prec

    # sous-amendements : placés au même endroit que l'amendement qu'ils modifient, s'il a été adopté
    by_num = {}
    for r in amdts:
        if not r.get("sa"):
            by_num.setdefault((r["ch"], re.sub(r"\s*rect.*$", "", r["num"]).strip()), r)
    for r in amdts:
        if r.get("sa"):
            m = re.search(r"amendement\s+n°\s*([IA]{1,2}-\d+|\d+)", r["p"] + " " + r["x"], re.I)
            par = by_num.get((r["ch"], m.group(1).upper())) if m else None
            if par and par.get("b") is not None:
                r["b"], r["a"], r["prec"] = par["b"], par.get("a"), par.get("prec", "")
                r["par"] = par["num"]
                r.pop("approx", None)

    # passage précis : mots insérés, substitués ou supprimés, retrouvés dans le texte de l'article
    from passages import Seg, align_passages, find_passages, merge_spans
    REECRIT = re.compile(r"(?i)^\s*(?:I\.\s*–\s*)?(?:rédiger ainsi cet article|rétablir (?:ainsi )?cet article)")
    seg_cache = {}

    def segs_of(a):
        if a not in seg_cache:
            d = {}
            for j in art_blocks[a]:
                if blocks[j].get("h"):
                    d[j] = Seg(blocks[j]["h"])
                for ri, row in enumerate(blocks[j].get("rows") or []):
                    for ci, c in enumerate(row):
                        d[(j, ri, ci)] = Seg(c["h"])
            seg_cache[a] = d
        return seg_cache[a]

    from passages import normalize as _norm
    # articles créés par le Sénat : part du dispositif (groupes de 5 mots) retrouvée telle quelle
    GAGE = re.compile(r"perte de recettes|due concurrence|taxe additionnelle|Pour compenser|Insérer un article additionnel"
                      r"|Après l.article|ne s.appliquen?t? qu.aux sommes venant", re.I)

    def _w(t):
        return re.findall(r"\w+", _norm(t))

    def _sh(w):
        return {tuple(w[i:i + 5]) for i in range(len(w) - 4)}
    def _live(h):   # texte en vigueur : sans les passages barrés
        return re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<del\b.*?</del>", " ", h or ""))
    art_sh = {c: _sh(_w(" ".join(html.unescape(_live(blocks[j].get("h"))) for j in art_blocks[c])))
              for c in order if not blocks[c].get("supp")}

    def new_ratio(c, disp):
        # mots que l'amendement introduit (entre guillemets, ou après « ainsi rédigé : ») retrouvés tels quels
        q = re.findall(r"«\s*(.+?)\s*»", disp, re.S)
        m = re.split(r"ainsi rédigée?s?\s*:", disp, maxsplit=1)
        sh = _sh(_w(" ".join(q) if q else (m[1] if len(m) > 1 else disp)))
        return len(sh & art_sh.get(c, set())) / len(sh) if sh else 0

    def crea_ratio(c, disp):
        sh = _sh(_w(" ".join(x for x in disp.split("\n") if not GAGE.search(x))))
        return len(sh & art_sh.get(c, set())) / max(1, len(sh))

    SUPPR = re.compile(r"(?i)^\s*(I\.\s*–\s*)?supprimer cet article")
    marks = defaultdict(list)
    for k, r in enumerate(amdts):
        a = r.get("a")
        if a is not None and r.get("prec") == "creation" and r["ch"] == "S":
            # article créé par le Sénat : survit si au moins 40 % de son dispositif se retrouve tel quel dans
            # l'article définitif ; sinon on le cherche dans les autres articles (rattachement par l'ordre
            # parfois erroné), où il en faut 60 %
            r["_crea_ok"] = crea_ratio(a, r["p"]) >= 0.4
            if not r["_crea_ok"]:
                best = max(((crea_ratio(c, r["p"]), c) for c in art_sh if c != a), default=(0, None))
                if best[0] >= 0.6:
                    r["a"] = r["b"] = best[1]
                    r["_crea_ok"] = True
        if a is None or r.get("prec") == "creation" or SUPPR.match(r["p"]):
            continue
        prefer = r.get("b") if r.get("b") not in (None, a) else None
        sp = find_passages(segs_of(a), prefer, r["p"])
        if not sp and r["ch"] == "AN":
            # « Supprimer l'alinéa 42 » / « Supprimer les alinéas 9 à 27 » : alinéas barrés du texte
            m = re.match(r"(?i)^\s*(?:I\.\s*–\s*)?supprimer\s+(?:l['’]alinéa|les\s+alinéas)\s+(\d+)(?:\s+(?:à|et)\s+(\d+))?", r["p"])
            if m:
                lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
                sg = segs_of(a)
                sp = [(j, sg[j].skip, len(sg[j].chars), "del") for j in art_blocks[a]
                      if j in sg and blocks[j].get("n") and lo <= blocks[j]["n"] <= hi]
        if not sp:
            continue
        r["sp"] = [[x[0] if isinstance(x[0], int) else list(x[0]), x[1], x[2], x[3]] for x in sp]
        first = sp[0][0]
        r["b"] = first if isinstance(first, int) else first[0]
        r["prec"] = "passage"
        sg0 = segs_of(a)[sp[0][0]]
        r["pt"] = re.sub(r"\s+", " ", sg0.plain[sp[0][1]:sp[0][2]]).strip()[:220]
        r["pk"] = sp[0][3]

    # ---------------------------------------------------------------- amendements encore « en vie »
    # On ne garde que les amendements dont l'effet figure encore dans le texte définitif. Ceux de l'AN
    # (nouvelle lecture, 49.3) sont dans le texte par construction. Ceux du Sénat (1re lecture) n'y
    # survivent que si leurs mots s'y retrouvent tels quels (passage « new » ou « del »), si l'article
    # qu'ils ont créé reprend leur dispositif, ou si l'article qu'ils supprimaient est resté supprimé.
    def vivant(r):
        a = r.get("a")
        if a is None:
            return False
        if SUPPR.match(r["p"]):
            return bool(blocks[a].get("supp"))
        if r["ch"] == "AN":
            return True
        if r.get("prec") == "creation":
            return bool(r.get("_crea_ok"))
        if r.get("prec") == "passage" and r.get("pk") == "part":
            # passage seulement approché : vivant si ses mots nouveaux figurent encore, pour l'essentiel
            # (au moins 60 %), dans le texte définitif (simples retouches de forme)
            return new_ratio(a, r["p"]) >= 0.6
        return r.get("prec") == "passage" and r.get("pk") in ("new", "del")
    par_of = {}
    for r in amdts:
        if not r.get("sa"):
            par_of.setdefault((r["ch"], re.sub(r"\s*rect.*$", "", r["num"]).strip()), r)
    for r in amdts:
        r["_vivant"] = vivant(r)
    for r in amdts:
        if r.get("sa") and r.get("par"):
            # un sous-amendement vit avec l'amendement qu'il modifie
            parent = par_of.get((r["ch"], re.sub(r"\s*rect.*$", "", r["par"]).strip()))
            r["_vivant"] = bool(parent and parent["_vivant"]) and r["_vivant"] if r.get("prec") == "passage" else bool(parent and parent["_vivant"])
    from collections import Counter as _C
    print("écartés (effet disparu du texte définitif) :", _C((r["ch"], r.get("prec", ""), r.get("pk", "")) for r in amdts if not r["_vivant"]))
    tous = list(amdts)   # tous les amendements adoptés, avant tri : sert au parcours de chaque article
    amdts = [r for r in amdts if r["_vivant"]]
    # tout ce que chaque amendement conservé a écrit : rédactions longues alignées mot à mot sur le texte
    for r in amdts:
        a = r.get("a")
        if a is None or blocks[a].get("supp") or SUPPR.match(r["p"]):
            continue
        entier = r.get("prec") == "creation" or bool(REECRIT.match(r["p"]))
        al = align_passages(segs_of(a), r["p"], whole=entier, strict=r["ch"] == "S" and not entier)
        if entier:
            r["ent"] = 1
        if not al:
            continue
        deja = [(tuple(x[0]) if isinstance(x[0], list) else x[0], x[1], x[2], x[3]) for x in r.get("sp") or []]
        # un repère approximatif (« part », « pos », « old ») ne sert plus dès qu'on a mieux
        sp = merge_spans([x for x in deja if x[3] in ("new", "del")] or [], al)
        cle = lambda k: (k, -1, -1) if isinstance(k, int) else k
        sp.sort(key=lambda x: (cle(x[0]), x[1]))
        r["sp"] = [[x[0] if isinstance(x[0], int) else list(x[0]), x[1], x[2], x[3]] for x in sp]
        if entier:
            r["b"] = a                       # carte en tête d'article : elle porte sur l'ensemble
            r["pt"], r["pk"] = "", "new"
            r["prec"] = "creation" if r.get("prec") == "creation" else "reecrit"
        elif not deja or not r.get("pt") or r.get("pk") not in ("new", "del"):
            k0, s0, s1, kd = sp[0]
            r["b"] = k0 if isinstance(k0, int) else k0[0]
            r["prec"], r["pk"] = "passage", kd
            r["pt"] = re.sub(r"\s+", " ", segs_of(a)[k0].plain[s0:s1]).strip()[:220]
    # Articles réécrits en entier par l'Assemblée (« Rédiger ainsi cet article ») : l'amendement reprend
    # l'essentiel du texte du Sénat. Les mots qui reprennent la rédaction d'un amendement du Sénat sont
    # rendus au Sénat ; l'amendement de l'Assemblée ne garde que le reste.
    RETABLIR = re.compile(r"(?i)^\s*(?:I\.\s*–\s*)?rétablir (?:ainsi )?cet article")
    vivants = {id(r) for r in amdts}
    for a in sorted({r.get("a") for r in amdts if r["ch"] == "AN" and r.get("ent") and r.get("a") is not None}):
        ans = [r for r in amdts if r.get("a") == a and r["ch"] == "AN" and r.get("ent")]
        if any(RETABLIR.match(r["p"]) for r in ans):
            continue   # article supprimé par le Sénat puis rétabli : rien du Sénat à y retrouver
        couvert = defaultdict(list)
        for r in [r for r in tous if r["ch"] == "S" and r.get("a") == a and not SUPPR.match(r["p"])]:
            al = align_passages(segs_of(a), r["p"], whole=r.get("prec") == "creation", strict=False)
            if not al:
                continue
            deja = [(tuple(x[0]) if isinstance(x[0], list) else x[0], x[1], x[2], x[3]) for x in r.get("sp") or []]
            sp = merge_spans([x for x in deja if x[3] in ("new", "del")], al)
            cle = lambda k: (k, -1, -1) if isinstance(k, int) else k
            sp.sort(key=lambda x: (cle(x[0]), x[1]))
            r["sp"] = [[x[0] if isinstance(x[0], int) else list(x[0]), x[1], x[2], x[3]] for x in sp]
            k0, s0, s1, kd = sp[0]
            if r.get("prec") != "creation":
                r["b"] = k0 if isinstance(k0, int) else k0[0]
                r["prec"], r["pk"] = "passage", kd
                r["pt"] = re.sub(r"\s+", " ", segs_of(a)[k0].plain[s0:s1]).strip()[:220]
            else:
                r["b"], r["pt"], r["pk"], r["ent"] = a, "", "new", 1
            r["repris"] = 1   # texte du Sénat repris par l'Assemblée dans sa réécriture
            for k, x0, x1, kd in sp:
                couvert[k].append((x0, x1))
            if id(r) not in vivants:
                amdts.append(r); vivants.add(id(r))
        if not couvert:
            continue
        for r in ans:
            reste = []
            for k, x0, x1, kd in r.get("sp") or []:
                kk = k if isinstance(k, int) else tuple(k)
                parts = [(x0, x1)]
                for c0, c1 in sorted(couvert.get(kk, [])):
                    parts = [q for p0, p1 in parts for q in ((p0, min(p1, c0)), (max(p0, c1), p1)) if q[1] - q[0] > 0]
                txt = segs_of(a)[kk].plain
                for p0, p1 in parts:
                    if len(re.findall(r"\w{2,}", txt[p0:p1])) >= 1:   # pas de reliquat fait de ponctuation seule
                        reste.append([k, p0, p1, kd])
            r["sp"] = reste
            r["reprise"] = 1   # réécriture qui reprend en partie le texte du Sénat
    # d'où vient la rédaction de chaque article (mentions S1 / AN NL du document officiel + amendements)
    par_art = defaultdict(list)
    for r in amdts:
        par_art[r.get("a")].append(r)
    for i in order:
        b = blocks[i]
        if b.get("supp") or b.get("etat"):
            continue
        L, tag = par_art[i], b.get("tag")
        suffixe = bool(re.search(r"[a-zA-Z]", (b.get("nav") or [""])[0])) and b.get("fin") != "liminaire"
        an_cree = any(r["ch"] == "AN" and r.get("prec") == "creation" for r in L)
        s_cree = suffixe and (tag == "S1" or any(r["ch"] == "S" for r in L))
        if tag == "S1":
            b["prov"] = "S+" if s_cree else "S"
        elif tag == "AN NL":
            b["prov"] = ("AN+" if an_cree else "R" if any(r["ch"] == "AN" and re.match(r"(?i)\s*(?:I\.\s*–\s*)?rétablir (?:ainsi )?cet article", r["p"]) for r in L)
                         else "ANr" if any(r["ch"] == "AN" and r.get("ent") for r in L) else "S+AN" if s_cree else "SAN")
    # Parcours de chaque article dans la navette, en quelques étapes : projet du Gouvernement ou article
    # créé, ce qu'en a fait le Sénat (1re lecture), puis l'Assemblée (nouvelle lecture, 49.3). Calculé sur
    # tous les amendements adoptés, y compris ceux dont l'effet a disparu depuis.
    REECR = re.compile(r"(?i)^\s*(?:I\.\s*–\s*)?rédiger ainsi cet article")
    tous_art = defaultdict(list)
    for r in tous:
        tous_art[r.get("a")].append(r)
    for i in order:
        b = blocks[i]
        if b.get("etat"):
            continue
        navs = b.get("nav") or [""]
        pl = len(navs) > 1
        e = (lambda sg, pr: pr if pl else sg)
        initial = all(re.fullmatch(r"\d+|liminaire", n or "") for n in navs)
        L = tous_art[i]
        S = [r for r in L if r["ch"] == "S"]
        A = [r for r in L if r["ch"] == "AN"]
        s_sup = any(SUPPR.match(r["p"]) for r in S)
        s_mod = any(not SUPPR.match(r["p"]) and not r.get("add") for r in S)
        s_cre = any(r.get("add") for r in S)
        a_sup = any(SUPPR.match(r["p"]) for r in A)
        a_ret = any(RETABLIR.match(r["p"]) for r in A)
        a_rew = any(REECR.match(r["p"]) for r in A)
        a_cre = any(r.get("prec") == "creation" for r in A)
        a_mod = any(not (SUPPR.match(r["p"]) or RETABLIR.match(r["p"]) or REECR.match(r["p"])) for r in A)
        tag = b.get("tag")
        if initial:
            st = ["projet du Gouvernement"]
            if s_sup:
                st.append(e("supprimé par le Sénat", "supprimés par le Sénat"))
            elif s_mod:
                st.append(e("modifié par le Sénat", "modifiés par le Sénat"))
        elif a_cre and not s_cre and tag != "S1":
            st = [e("créé par l'Assemblée", "créés par l'Assemblée")]
        else:
            st = [e("créé par le Sénat", "créés par le Sénat")]
        if b.get("supp"):
            if not (initial and s_sup and not a_sup):
                st.append(e("supprimé par l'Assemblée", "supprimés par l'Assemblée"))
            else:
                st.append("suppression maintenue par l'Assemblée")
        elif not (a_cre and len(st) == 1 and st[0].startswith("créé par l'Assemblée")):
            if initial and s_sup:
                st.append("rétabli par l'Assemblée")
            elif a_ret:
                st.append("rétabli par l'Assemblée")
            elif a_rew:
                st.append("réécrit par l'Assemblée")
            elif a_mod or tag == "AN NL":
                st.append("modifié par l'Assemblée")
            elif len(st) == 1 and initial:
                st = ["projet du Gouvernement, adopté sans modification"]
            else:
                st.append("conservé tel quel par l'Assemblée")
        b["parc"] = st
    for k, r in enumerate(amdts):
        for key, s0, s1, kind in r.get("sp") or []:
            key = key if isinstance(key, int) else tuple(key)
            marks[key].append((s0, s1, [str(k)], kind))
    for key, spans in marks.items():
        if isinstance(key, int):
            blocks[key]["h"] = seg_cache_lookup(seg_cache, key).mark(spans)
        else:
            j, ri, ci = key
            blocks[j]["rows"][ri][ci]["h"] = seg_cache_lookup(seg_cache, key).mark(spans)

    # sortie compacte
    out_amdts = []
    for r in amdts:
        o = {k: r[k] for k in ("ch", "num", "aut", "nom", "d", "u", "x", "p", "sub") if r.get(k)}
        o["b"] = r.get("b")
        o["a"] = r.get("a")
        if r.get("prec"):
            o["prec"] = r["prec"]
        if r.get("sa"):
            o["sa"] = 1
        if r.get("approx"):
            o["approx"] = 1
        if r.get("add"):
            o["add"] = 1
        if r.get("par"):
            o["par"] = r["par"]
        if r.get("sp"):
            o["sp"] = r["sp"]; o["pt"] = r["pt"]; o["pk"] = r["pk"]
        if r.get("ent"):
            o["ent"] = 1
        for k in ("repris", "reprise"):
            if r.get(k):
                o[k] = 1
        out_amdts.append(o)
    # intitulés courts des articles (rédigés à partir du texte, sources/intitules_articles.json)
    try:
        labs = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sources", "intitules_articles.json"), encoding="utf-8"))
    except Exception:
        labs = {}
    court, long_ = labs.get("court", {}), labs.get("long", labs)
    for b in blocks:
        if b["t"] == "art" and b.get("nav"):
            k = b["nav"][0]
            if long_.get(k):
                b["lab"] = long_[k]
            if court.get(k):
                b["lc"] = court[k]
    # Liens de chaque article vers le projet de loi initial (texte et exposé des motifs) et vers les
    # commentaires d'article des rapports (sources/liens_articles.json : pages des sommaires, ancres du Sénat)
    try:
        L = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sources", "liens_articles.json"), encoding="utf-8"))
    except Exception:
        L = {}
    def pg(doc, k):
        d = L.get(doc) or {}
        n = (d.get("pages") or {}).get(k)
        return (f"{d['url']}#page={n}", n) if n else (None, None)
    for b in blocks:
        if b["t"] != "art" or not b.get("nav"):
            continue
        liens = []
        for k in b["nav"]:
            suf = f" (art. {k})" if len(b["nav"]) > 1 else ""
            u, n = pg("plf", k)
            if u:
                liens.append({"g": "Projet de loi initial", "t": f"Texte et exposé des motifs{suf}", "p": n, "u": u})
            u, n = pg("an1", k)
            if u:
                liens.append({"g": "Assemblée, 1re lecture", "t": f"Commentaire du rapporteur général{suf}", "p": n, "u": u})
            u = (L.get("sen1") or {}).get("liens", {}).get(k)
            if u:
                liens.append({"g": "Sénat, 1re lecture", "t": f"Commentaire de la rapporteure générale{suf}", "u": u})
            u, n = pg("annl1", k)
            if not u:
                u, n = pg("annl2", k)
            if u:
                liens.append({"g": "Assemblée, nouvelle lecture", "t": f"Commentaire du rapporteur général{suf}", "p": n, "u": u})
        if liens:
            b["liens"] = liens
    # résumé d'une phrase de chaque amendement (resumes_texte_adopte.json, clé « S:I-9 » / « AN:1845 »), pour le PDF
    try:
        RS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "resumes_texte_adopte.json"), encoding="utf-8"))
    except Exception:
        RS = {}
    for o in out_amdts:
        v = RS.get(f"{o['ch']}:{o['num']}")
        if v:
            o["rs"] = v
    for b in blocks:
        for k in ("tag",):
            if not b.get(k):
                b.pop(k, None)
    meta = {"titre": "Loi de finances pour 2027 — texte définitif",
            "source": "Assemblée nationale, texte adopté n° 413 (lecture définitive, 18 décembre 2026), version provisoire",
            "url": "https://www.assemblee-nationale.fr/dyn/17/textes/l17t0413_texte-adopte-seance",
            "pdf": "https://www.assemblee-nationale.fr/dyn/17/textes/l17t0413_texte-adopte-provisoire.pdf"}
    json.dump({"meta": meta, "blocks": blocks, "amdts": out_amdts}, open(out_path, "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    from collections import Counter
    print("amendements :", len(out_amdts), Counter(r["ch"] for r in out_amdts))
    print("précision :", Counter((r["ch"], r.get("prec", "")) for r in out_amdts))
    print("non rattachés :", [r["num"] for r in out_amdts if r.get("b") is None][:40])


def seg_cache_lookup(cache, key):
    for d in cache.values():
        if key in d:
            return d[key]
    raise KeyError(key)


def regen(out="texte_adopte.json"):
    """Tout refaire à partir du dossier sources/ (PDF du texte adopté et amendements archivés)."""
    import gzip, os, tempfile
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import parse_texte_adopte
    d = json.load(gzip.open("sources/amendements_texte_adopte.json.gz", "rt", encoding="utf-8"))
    tmp = tempfile.mkdtemp()
    paths = {}
    for k in ("an3609_retenus", "an_fiches_xml", "senat_adoptes"):
        paths[k] = os.path.join(tmp, k + ".json")
        json.dump(d[k], open(paths[k], "w", encoding="utf-8"), ensure_ascii=False)
    blocs = os.path.join(tmp, "blocs.json")
    parse_texte_adopte.main("sources/ta413_provisoire.pdf", blocs)
    main(blocs, paths["senat_adoptes"], paths["an3609_retenus"], paths["an_fiches_xml"], out)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--sources"]:
        regen(*sys.argv[2:])
    else:
        main(*sys.argv[1:])
