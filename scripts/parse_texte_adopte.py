#!/usr/bin/env python3
"""Découpe le texte adopté (PDF « texte adopté provisoire » de l'Assemblée nationale, texte définitif
du PLF 2027, T.A. n° 413) en une suite de blocs : intitulés, articles, alinéas et tableaux.

Le PDF de l'AN est un texte consolidé de navette :
- le texte barré (trait horizontal sur le mot) a été retiré au cours de la navette : ce n'est pas du
  droit en vigueur, on le garde balisé <del> ;
- chaque article porte en tête l'origine de sa dernière rédaction : (S1) = Sénat 1re lecture,
  (AN NL) = Assemblée nouvelle lecture ; même marque possible en début d'alinéa ;
- l'intitulé d'article donne le numéro définitif (non barré) puis le numéro de navette (barré) ;
- les numéros d'alinéas de la navette sont dessinés dans la marge avec une police « Numero ».

Usage : python scripts/parse_texte_adopte.py texte.pdf sortie.json
"""
import html, json, re, sys

import pdfplumber

NUMERO = "Numero"
BODY = 14.0


def numero_value(codes):
    """Glyphes de la police Numero : 0xf04c..0xf054 = 1..9 (un seul glyphe) ; au-delà, chiffres de tête
    en 0xf030+d et dernier chiffre en 0xf061+d."""
    if len(codes) == 1 and 0xF04C <= codes[0] <= 0xF054:
        return codes[0] - 0xF04B
    s = ""
    for c in codes:
        if 0xF030 <= c <= 0xF039:
            s += str(c - 0xF030)
        elif 0xF061 <= c <= 0xF06A:
            s += str(c - 0xF061)
        elif 0xF041 <= c <= 0xF04A:
            s += str(c - 0xF041)
        elif 0xF04C <= c <= 0xF054:
            s += str(c - 0xF04B)
    return int(s) if s else None


def style_of(c):
    f = c["fontname"]
    return ("i" if "Italic" in f else "") + ("b" if "Bold" in f else "")


def page_lines(page):
    H = page.height
    rects = [r for r in page.rects if (r["y1"] - r["y0"]) < 1.6 and (r["x1"] - r["x0"]) > 1.5]
    chars, nums = [], []
    for c in page.chars:
        base = c["matrix"][5]
        if NUMERO in c["fontname"]:
            nums.append((base, c["x0"], ord(c["text"])))
            continue
        if c["text"] in ("\n", "\r"):
            continue
        xm = (c["x0"] + c["x1"]) / 2
        sz = c["size"]
        struck = any(r["x0"] - 0.6 <= xm <= r["x1"] + 0.6 and base + 0.12 * sz <= (r["y0"] + r["y1"]) / 2 <= base + 0.6 * sz
                     for r in rects)
        chars.append({"t": c["text"].replace("İ", "I"), "x0": c["x0"], "x1": c["x1"], "base": base, "size": sz,
                      "st": style_of(c), "del": struck, "top": c["top"], "bottom": c["bottom"]})
    # lignes : on regroupe par bande verticale (les exposants « er » sont rattachés à leur ligne)
    chars.sort(key=lambda c: (-c["base"], c["x0"]))
    lines = []
    for c in sorted(chars, key=lambda c: -c["size"]):
        best = None
        for ln in lines:
            if ln["lo"] - 4 <= c["base"] <= ln["hi"] + (6 if c["size"] < ln["size"] * 0.8 else 2.5):
                best = ln
                break
        if best is None:
            lines.append({"lo": c["base"], "hi": c["base"], "size": c["size"], "chars": [c]})
        else:
            best["chars"].append(c)
            if c["size"] >= best["size"] * 0.8:
                best["lo"] = min(best["lo"], c["base"]); best["hi"] = max(best["hi"], c["base"])
    for ln in lines:
        ln["chars"].sort(key=lambda c: c["x0"])
        vis = [c for c in ln["chars"] if c["t"].strip()]
        ln["x0"] = min(c["x0"] for c in vis) if vis else 0
        ln["x1"] = max(c["x1"] for c in vis) if vis else 0
        ln["text"] = "".join(c["t"] for c in ln["chars"]).strip()
        ln["num"] = None
        ns = [c for c in ln["chars"] if c["t"].strip()]
        ln["gap"] = any(b["x0"] - a["x1"] > 22 and not (a["del"] and not b["del"]) for a, b in zip(ns, ns[1:]))
    lines = [ln for ln in lines if ln["text"]]
    lines.sort(key=lambda l: -l["hi"])
    # numéros d'alinéa : glyphes de marge regroupés par ligne de base
    groups = []
    for base, x, code in sorted(nums, key=lambda n: -n[0]):
        if groups and abs(groups[-1][0] - base) <= 1.5:
            groups[-1][1].append((x, code))
        else:
            groups.append((base, [(x, code)]))
    groups = [(b, [c for x, c in sorted({(round(x), c) for x, c in g})]) for b, g in groups]
    for k, codes in groups:
        v = numero_value(codes)
        if v is None or not lines:
            continue
        ln = min(lines, key=lambda l: abs(l["hi"] - k))
        if abs(ln["hi"] - k) < 12:
            ln["num"] = v
    return lines


def centered_guess(ln, W):
    return abs((ln["x0"] + ln["x1"]) / 2 - W / 2) < 30 and ln["x0"] > 120 and not ln["gap"]


def esc(t):
    return html.escape(t, quote=False)


def runs_html(chars, body_size):
    """Texte HTML d'une suite de caractères : <del> pour le barré, <i>/<b>, <sup> pour les exposants."""
    out, cur, buf = [], None, ""
    prev = None
    for c in chars:
        t = c["t"]
        if prev is not None and c["x0"] - prev["x1"] > 1.8 and t != " " and not buf.endswith(" ") and prev["t"] != " ":
            t = " " + t
        sup = c["size"] < body_size * 0.8
        key = (c["del"], c["st"], sup)
        if key != cur and buf:
            out.append((cur, buf)); buf = ""
        cur = key
        buf += t
        prev = c
    if buf:
        out.append((cur, buf))
    h = ""
    for (dl, st, sup), t in out:
        s = esc(t)
        if sup:
            s = f"<sup>{s.strip()}</sup>"
        if "i" in st:
            s = f"<i>{s}</i>"
        if "b" in st:
            s = f"<b>{s}</b>"
        if dl and t.strip():
            s = f"<del>{s}</del>"
        h += s
    h = re.sub(r"</del>(\s*)<del>", r"\1", h)
    h = re.sub(r"</i>(\s*)<i>", r"\1", h)
    return re.sub(r"\s+", " ", h).strip()


def cells(line, body_size):
    """Découpe une ligne de tableau en cellules (écarts horizontaux importants ou points de conduite)."""
    cs, cur = [], []
    prev = None
    for c in line["chars"]:
        if not c["t"].strip():
            if cur:
                cur.append(c)
            continue
        if prev is not None and (c["x0"] - prev["x1"] > 9) and cur:
            cs.append(cur); cur = []
        cur.append(c)
        prev = c
    if cur:
        cs.append(cur)
    res = []
    for cc in cs:
        h = runs_html(cc, body_size)
        h = re.sub(r"\s*\.{4,}\s*", "", h).strip()
        if h:
            res.append({"x": round(cc[0]["x0"]), "h": h})
    return res


TAG_RE = re.compile(r"^\((S1|AN NL|AN1|CMP|S NL|AN LD|S2|AN2)\)\s*")


def plain(h):
    return html.unescape(re.sub(r"<[^>]+>", "", h))


def visible(h):
    """Texte non barré seulement."""
    return html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<del>.*?</del>", "", h)))


def parse(pdf_path):
    pdf = pdfplumber.open(pdf_path)
    blocks = []
    cur = None   # bloc alinéa en cours
    started = False
    for pi, page in enumerate(pdf.pages):
        W = page.width
        for ln in page_lines(page):
            txt = ln["text"]
            if re.fullmatch(r"–\s*\d+\s*–", txt):
                continue   # folio
            if not started:
                if re.search(r"Article liminaire", txt):
                    started = True
                else:
                    continue
            size = ln["size"]
            mid = (ln["x0"] + ln["x1"]) / 2
            centered = abs(mid - W / 2) < 30 and ln["x0"] > 120 and size >= 13
            h = runs_html(ln["chars"], BODY if size >= 13 else size)
            if size < 12.5 or (ln["gap"] and not centered_guess(ln, W)):
                # tableau : rattaché à l'alinéa en cours (ou nouvel alinéa numéroté)
                row = cells(ln, size)
                if not row:
                    continue
                if cur is None or cur.get("t") != "al" or ln["num"] is not None:
                    cur = {"t": "al", "n": ln["num"], "h": "", "rows": []}
                    blocks.append(cur)
                cur.setdefault("rows", []).append(row)
                continue
            if centered and ln["num"] is None:
                p = plain(h).strip()
                m = re.match(r"^(?:\(([^)]+)\)\s*)?Articles?\b", p)
                if m and ("<b>" in h or "Article" in p[:20]):
                    blocks.append({"t": "art", "h": h, "tag": m.group(1) or ""})
                    cur = None
                    continue
                # suite d'un intitulé (ligne centrée qui suit un intitulé : on fusionne)
                if blocks and blocks[-1]["t"] in ("h", "art") and blocks[-1].get("_open") and blocks[-1].get("_pi") == pi:
                    blocks[-1]["h"] += " " + h
                    continue
                if blocks and blocks[-1]["t"] == "art" and re.fullmatch(r"\(?(Supprimés?|Conforme)\)?", visible(h).strip() or plain(h).strip()):
                    blocks[-1]["h"] += " " + h
                    continue
                blocks.append({"t": "h", "h": h, "_open": True, "_pi": pi})
                cur = None
                continue
            # corps de texte
            if blocks and blocks[-1].get("_open"):
                blocks[-1].pop("_open", None)
            indent = ln["x0"] > 100
            if ln["num"] is not None or cur is None or (indent and not cur.get("rows")) or (indent and cur.get("rows")):
                if ln["num"] is None and cur is not None and not indent:
                    cur["h"] += " " + h
                    continue
                cur = {"t": "al", "n": ln["num"], "h": h}
                blocks.append(cur)
            else:
                cur["h"] += " " + h
    for b in blocks:
        b.pop("_open", None); b.pop("_pi", None)
        b["h"] = re.sub(r"\s+", " ", b["h"]).strip()
        b["h"] = re.sub(r"</del>(\s*)<del>", r"\1", b["h"])
        m = TAG_RE.match(plain(b["h"]))
        if m and b["t"] == "al":
            b["tag"] = m.group(1)
    return blocks


ORD = "bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies|undecies|duodecies|terdecies|quaterdecies|quindecies|sexdecies|septdecies|octodecies|novodecies|vicies|unvicies|duovicies|tervicies|quatervicies|quinvicies|sexvicies|septvicies|octovicies|novovicies|tricies"
ARTNUM = re.compile(rf"(liminaire|premier|1er|\d+)(?:\s+({ORD})\b)?(?:\s+([A-Z])\b)?", re.I)
ORDS = ["", *ORD.split("|")]


def norm_num(n, suf="", let=""):
    n = n.lower()
    n = "1" if n in ("premier", "1er") else n
    return " ".join(x for x in (n, suf.lower(), let.upper()) if x)


def expand(a, b):
    """« 2 ter à 2 sexies » -> [2 ter, 2 quater, 2 quinquies, 2 sexies]."""
    pa, pb = a.split(), b.split()
    if pa[0] != pb[0] or len(pa) > 2 or len(pb) > 2:
        return [a, b]
    ia = ORDS.index(pa[1]) if len(pa) > 1 and pa[1] in ORDS else 0
    ib = ORDS.index(pb[1]) if len(pb) > 1 and pb[1] in ORDS else 0
    return [(pa[0] + (" " + ORDS[i] if i else "")) for i in range(ia, ib + 1)]


def article_numbers(h):
    """(numéros définitifs, numéros de navette, supprimé ?) d'après l'intitulé HTML."""
    vis = re.sub(r"^\s*\([^)]*\)\s*", "", visible(h)).strip()
    dl = plain(" ".join(re.findall(r"<del>(.*?)</del>", h)))
    dl = re.sub(r"^\s*\([^)]*\)\s*", "", dl)
    dl = re.sub(r"\(Supprim[ée]s?\)", "", dl)
    def nums(t):
        t = re.sub(r"Articles?", "", t)
        out = [norm_num(*m) for m in ARTNUM.findall(t)]
        if re.search(r"\s+à\s+", t) and len(out) == 2:
            out = expand(*out)
        return out
    return nums(vis), nums(dl)


ETAT = re.compile(r"ÉTAT\s+([A-G])\b")


def main(pdf_path, out):
    blocks = parse(pdf_path)
    # articles : numéros définitif / navette
    arts = 0
    for b in blocks:
        if b["t"] == "h":
            m = ETAT.search(plain(b["h"]))
            if m and plain(b["h"]).lstrip().startswith(("(", "ÉTAT")):
                b["t"] = "art"; b["etat"] = m.group(1)
                b["fin"] = "État " + m.group(1); b["nav"] = ["état " + m.group(1).lower()]; b["supp"] = False
                t = TAG_RE.match(plain(b["h"]).strip())
                b["tag"] = t.group(1) if t else ""
                arts += 1
                continue
        if b["t"] == "art" and "etat" not in b:
            fin, nav = article_numbers(b["h"])
            b["fin"] = fin[0] if fin else ""
            b["nav"] = nav or fin
            b["supp"] = not fin
            arts += 1
    with open(out, "w", encoding="utf-8") as f:
        json.dump(blocks, f, ensure_ascii=False, separators=(",", ":"))
    print("blocs :", len(blocks), "| articles :", arts, "| alinéas :", sum(1 for b in blocks if b["t"] == "al"))


if __name__ == "__main__":
    main(*sys.argv[1:])
