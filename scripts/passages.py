"""Repérage du passage précis modifié par chaque amendement dans le texte définitif, et balisage HTML.

Pour chaque amendement, on extrait de son dispositif les mots qu'il insère ou substitue (« nouveaux »),
ceux qu'il supprime, et ceux qui servent de repère (« après le mot : … »), puis on les cherche dans le
texte de l'article. Le passage trouvé est balisé <span class="chg" data-a="…"> dans le HTML du bloc ;
la page relie ensuite la carte de l'amendement à ce passage.
"""
import html as H
import re

SP = "\xa0\u202f\u2009\u2007\t\n\r "
TAG_PREFIX = re.compile(r"^\s*\((?:S1|AN NL)\)\s*")


def _nc(c):
    c = c.lower()
    if c in "’‘ʼ`":
        return "'"
    if c in SP:
        return " "
    if c in "‑‐":
        return "-"
    if c == "œ":
        return "oe"
    return c


def normalize(s):
    out = []
    for c in s:
        n = _nc(c)
        if n == " " and (not out or out[-1] == " "):
            continue
        out.append(n)
    return "".join(out).strip()


class Seg:
    """Texte d'un fragment HTML (alinéa ou cellule) : caractères visibles, état barré, correspondance
    avec la version normalisée utilisée pour la recherche."""

    def __init__(self, h):
        self.h = h
        self.toks = re.split(r"(<[^>]+>)", h)
        self.chars = []   # (token, début, fin, caractère, barré)
        depth = 0
        for ti, t in enumerate(self.toks):
            if ti % 2:   # balise
                tl = t.lower()
                if tl.startswith("<del"):
                    depth += 1
                elif tl.startswith("</del"):
                    depth = max(0, depth - 1)
                continue
            for m in re.finditer(r"&#?\w+;|.", t, re.S):
                ch = H.unescape(m.group(0))
                self.chars.append((ti, m.start(), m.end(), ch, depth > 0))
        self.plain = "".join(c[3] for c in self.chars)
        # normalisation avec table de correspondance
        norm, idx = [], []
        for i, c in enumerate(self.chars):
            for n in _nc(c[3]):
                if n == " " and (not norm or norm[-1] == " "):
                    continue
                norm.append(n); idx.append(i)
        self.norm = "".join(norm)
        self.idx = idx
        m = TAG_PREFIX.match(self.plain)
        self.skip = len(m.group(0)) if m else 0

    def find(self, needle, prefer_live=True):
        """Toutes les occurrences (début, fin en indices de caractères visibles), les non barrées d'abord."""
        res = []
        if not needle:
            return res
        start = 0
        while True:
            p = self.norm.find(needle, start)
            if p < 0:
                break
            a, b = self.idx[p], self.idx[p + len(needle) - 1] + 1
            # le mot doit commencer et finir sur une frontière de mot
            okl = p == 0 or not self.norm[p - 1].isalnum() or not needle[0].isalnum()
            okr = p + len(needle) >= len(self.norm) or not self.norm[p + len(needle)].isalnum() or not needle[-1].isalnum()
            if okl and okr:
                live = sum(1 for c in self.chars[a:b] if not c[4]) / max(1, b - a)
                res.append((max(a, self.skip), b, live))
            start = p + 1
        res.sort(key=lambda r: -r[2] if prefer_live else r[2])
        return [(a, b) for a, b, _ in res if b > a]

    def mark(self, spans):
        """spans : [(début, fin, ids, nature)] -> HTML balisé (une balise par morceau de texte, sans
        chevaucher les balises existantes)."""
        if not spans:
            return self.h
        cover = [None] * len(self.chars)
        for a, b, ids, kind in spans:
            for i in range(a, min(b, len(cover))):
                if cover[i] is None:
                    cover[i] = (set(ids), kind)
                else:
                    cover[i] = (cover[i][0] | set(ids), cover[i][1] if cover[i][1] == "new" else kind)
        by_tok = {}
        for i, c in enumerate(self.chars):
            by_tok.setdefault(c[0], []).append(i)
        out = []
        for ti, t in enumerate(self.toks):
            if ti % 2 or ti not in by_tok:
                out.append(t)
                continue
            cur, buf = None, ""
            for i in by_tok[ti]:
                key = (" ".join(sorted(cover[i][0], key=int)), cover[i][1]) if cover[i] else None
                piece = t[self.chars[i][1]:self.chars[i][2]]
                if key != cur:
                    if cur is not None:
                        buf += "</span>"
                    if key is not None:
                        buf += f'<span class="chg {key[1]}" data-a="{key[0]}">'
                    cur = key
                buf += piece
            if cur is not None:
                buf += "</span>"
            out.append(buf)
        return "".join(out)


# ------------------------------------------------------------------ candidats tirés du dispositif
NEW_AFTER = re.compile(
    r"(?:par|insérer|insérés?|ajouter|ajoutés?|rétablir)\s+(?:les?|la|l['’]|un|une|des|du)?\s*"
    r"(?:mots?|montants?|taux|références?|années?|dates?|nombres?|pourcentages?|chiffres?|phrases?|mentions?|lignes?|signes?|sigles?|alinéas?\s+suivants?)"
    r"\s*(?:ainsi rédigée?s?)?\s*:\s*", re.I)
OLD_BEFORE = re.compile(r"(?:substituer|remplacer)\s+(?:aux?|à\s+la|à\s+l['’]|les?|la|l['’])?\s*(?:\w+\s*)?:\s*$", re.I)
DEL_BEFORE = re.compile(r"supprimer\s+(?:les?|la|l['’])\s*\w*(?:\s+\w+)?\s*:\s*$", re.I)
ANCHOR_BEFORE = re.compile(r"(?:après|avant)\s+(?:les?|la|l['’]|la\s+(?:première|dernière)\s+occurrence\s+d[eu]s?)\s*\w*\s*:\s*$", re.I)
REDIGE = re.compile(r"(?:ainsi\s+rédigée?s?|rédiger\s+ainsi\s+[^:]{0,60}|dans\s+la\s+rédaction\s+suivante|ainsi\s+rétablie?s?)\s*:\s*", re.I)
INSTR = re.compile(r"^(?:[IVX]+\.\s*[–-]\s*)?(?:à|au|aux|après|avant|alinéa|alinéas|compléter|supprimer|rédiger|substituer|remplacer|insérer|en conséquence|rétablir|pour compenser|la perte|amendement n°|ii\.|iii\.)", re.I)
GAGE = re.compile(r"perte de recettes|due concurrence|taxe additionnelle|pour compenser", re.I)


def _clean_cand(s):
    s = s.strip().strip("«»\"“” ").strip()
    s = re.sub(r"^(?:[.…]+|[IVX]+(?:\s*(?:bis|ter|[A-Z]))?\.)\s*[–-]\s*", "", s)
    s = re.sub(r"^(?:[A-Z]|\d+°|[a-z]\))\.?\s*[–-]?\s*(?=[A-ZÀ-Ý«])", "", s)
    s = re.sub(r"[\s;,.]+$", "", s).strip("«» ").strip()
    return s


def candidates(disp):
    """[(texte, nature)] ; nature : new (inséré ou substitué), del (supprimé), pos (repère), old (remplacé)."""
    out = []
    d = "\n".join(x for x in (disp or "").split("\n") if not GAGE.search(x))
    # 1. passages entre guillemets français
    d = re.sub(r":\s*\n\s*(?!«)", " : ", d)   # « par les mots :\n xxx » -> même ligne
    for m in re.finditer(r"«\s*([^«»\n]+?)\s*»", d):
        before = d[max(0, m.start() - 70):m.start()]
        after = d[m.end():m.end() + 40]
        kind = "new"
        if re.match(r"\s*,?\s*(?:est|sont)\s+supprimée?s?", after):
            kind = "del"
        elif re.match(r"\s*,?\s*(?:est|sont)\s+remplacée?s?", after):
            kind = "old"
        elif DEL_BEFORE.search(before):
            kind = "del"
        elif OLD_BEFORE.search(before):
            kind = "old"
        elif ANCHOR_BEFORE.search(before):
            kind = "pos"
        out.append((_clean_cand(m.group(1)), kind))
    # 2. sans guillemets (Sénat) : « par les mots : xxx », « le montant : xxx »
    for line in d.split("\n"):
        for m in NEW_AFTER.finditer(line):
            rest = line[m.end():]
            rest = re.split(r"\s+par\s+(?:les?|la|l['’])\s+(?:mots?|montant|taux|référence|année|nombre)\s*:", rest)[0]
            out.append((_clean_cand(rest), "new"))
        m = re.match(r"(?i)^\s*(?:[IVX]+\.\s*[–-]\s*)?(?:remplacer|substituer)\s+(?:les?|la|l['’])\s*\w+\s*:\s*(.+?)\s+par\s+(?:les?|la|l['’])\s*\w+\s*:\s*(.+)$", line)
        if m:
            out.append((_clean_cand(m.group(1)), "old"))
            out.append((_clean_cand(m.group(2)), "new"))
        m = re.match(r"(?i)^\s*(?:[IVX]+\.\s*[–-]\s*)?supprimer\s+(?:les?|la|l['’])\s*mots?\s*:\s*(.+)$", line)
        if m:
            out.append((_clean_cand(m.group(1)), "del"))
    # 3. rédactions nouvelles : lignes qui suivent « ainsi rédigé : »
    lines = d.split("\n")
    for k, line in enumerate(lines):
        m = REDIGE.search(line)
        if not m:
            continue
        nxt = [line[m.end():]] if line[m.end():].strip() else []
        for l2 in lines[k + 1:k + 8]:
            if INSTR.match(l2.strip()) and not l2.strip().startswith("«"):
                break
            nxt.append(l2)
        for l2 in nxt:
            c = _clean_cand(l2)
            if len(c) >= 20:
                out.append((c, "new"))
    seen, res = set(), []
    for c, k in out:
        if len(c) < 2 or (c, k) in seen:
            continue
        seen.add((c, k))
        res.append((c, k))
    return res


CREDITS = re.compile(r"(?i)modifier ainsi les crédits|modifier ainsi les autorisations")
CRED_SKIP = re.compile(r"(?i)^(\(?en euros\)?|programmes?|autorisations d.engagement|crédits de paiement|[+−-]|total|solde|dont titre 2|mission .*|modifier ainsi.*)$")


def credit_candidates(disp):
    out = []
    for line in (disp or "").split("\n"):
        line = re.sub(r"\s*:\s*AE\s.*$", "", line).strip()   # format « Programme : AE … ; CP … »
        if not line or re.fullmatch(r"[-−+\d\s,.€]+", line) or CRED_SKIP.match(line) or len(line) < 6:
            continue
        out.append((_clean_cand(line), "new"))
    return out


RANK = {"new": 0, "del": 1, "part": 2, "pos": 3, "old": 4}


def find_passages(segs, prefer_key, disp, max_spans=6):
    """segs : {clé: Seg} des blocs de l'article ; prefer_key : bloc déjà repéré (alinéa cité).
    Renvoie [(clé, début, fin, nature)]."""
    found = []
    if CREDITS.search(disp or ""):
        cands = credit_candidates(disp)
        max_spans = 8
    else:
        cands = sorted(candidates(disp), key=lambda c: (RANK[c[1]], -len(c[0])))
    keys = list(segs)
    if prefer_key in segs:
        keys.remove(prefer_key); keys.insert(0, prefer_key)
    def near(k):
        return prefer_key is not None and (k == prefer_key or (isinstance(k, tuple) and k[0] == prefer_key))

    def search(v, kind, short):
        if not short:
            for k in keys:
                occ = segs[k].find(v, prefer_live=(kind != "del"))
                if occ:
                    return k, occ[0][0], occ[0][1]
            return None
        # mots courts (« 22 % », « 2031 ») : dans l'alinéa cité, sinon seulement s'ils sont uniques dans l'article
        for k in keys:
            if near(k):
                occ = segs[k].find(v, prefer_live=(kind != "del"))
                if occ:
                    return k, occ[0][0], occ[0][1]
        allocc = [(k, o) for k in keys for o in segs[k].find(v, prefer_live=(kind != "del"))]
        if len(allocc) == 1 and len(v) >= 4:
            k, o = allocc[0]
            return k, o[0], o[1]
        return None

    def add(hit):
        k, a, b, kind = hit
        for i, h in enumerate(found):
            if h[0] == k and a <= h[2] + 3 and h[1] <= b + 3:   # chevauche ou touche : on fusionne
                found[i] = (k, min(a, h[1]), max(b, h[2]), h[3] if RANK[h[3]] <= RANK[kind] else kind)
                return
        found.append(hit)

    for text, kind in cands:
        n = normalize(text)
        short = len(n) < 14 or re.fullmatch(r"[\d\s,.%€]+", n) is not None
        if short and not re.search(r"\d", n) and (len(n) < 6 or len(n.split()) < 2):
            continue   # « le g », « ter » : trop vague pour être repéré
        if len(n) <= 120:
            h = search(n, kind, short)
            if h:
                add((h[0], h[1], h[2], kind))
        else:
            # passage long : chaque phrase (ou son début) est cherchée séparément
            for sent in re.split(r"(?<=[.;:])\s+(?=[«A-ZÀ-Ý0-9])", n):
                sent = sent.strip(" «")
                if len(sent) < 25:
                    continue
                v = sent if len(sent) <= 120 else sent[:100].rsplit(" ", 1)[0]
                h = search(v, kind, False)
                if h:
                    k, a, b = h
                    if v is not sent:
                        b = min(len(segs[k].chars), a + len(sent))
                    add((k, a, b, kind))
        if len([f for f in found if f[3] in ("new", "del")]) >= max_spans:
            break
    # rien trouvé tel quel (texte réécrit depuis) : plus long fragment commun, s'il est assez parlant
    if not [f for f in found if f[3] in ("new", "del")]:
        from difflib import SequenceMatcher
        best = None
        for text, kind in cands:
            if kind != "new":
                continue
            n = normalize(text)
            if len(n) < 45:
                continue
            for k in keys:
                sg = segs[k]
                if not sg.norm:
                    continue
                m = SequenceMatcher(None, n, sg.norm, autojunk=False).find_longest_match(0, len(n), 0, len(sg.norm))
                if m.size >= 45 and (best is None or m.size > best[0]):
                    best = (m.size, k, m.b, m.size)
        if best:
            size, k, p0, ln = best
            sg = segs[k]
            # on recale sur des mots entiers
            while p0 > 0 and sg.norm[p0 - 1].isalnum():
                p0 += 1; ln -= 1
            e = p0 + ln
            while e < len(sg.norm) and e > p0 and sg.norm[e - 1].isalnum() and sg.norm[e].isalnum():
                e -= 1
            if e - p0 >= 30:
                a, b = sg.idx[p0], sg.idx[e - 1] + 1
                found.append((k, max(a, sg.skip), b, "part"))
    # on ne garde les repères / anciens mots que si rien de plus parlant n'a été trouvé
    strong = [f for f in found if f[3] in ("new", "del", "part")]
    return strong or found[:1]


# ------------------------------------------------------------------ rédactions longues (articles ou alinéas réécrits)
# find_passages repère quelques mots ; ici on aligne mot à mot chaque ligne du dispositif avec chaque alinéa
# du texte définitif, pour que TOUT ce qu'un amendement a écrit soit surligné et relié à sa carte.
WORD = re.compile(r"[^\W_]+", re.U)
LONG_REDAC = re.compile(r"(?i)r[ée]diger ainsi|ainsi r[ée]dig|ainsi r[ée]tabli|r[ée]tablir|ins[ée]rer|compl[ée]ter|remplacer|substituer|article additionnel")


def _words(norm, idx=None):
    return [(m.group(0), m.start(), m.end()) for m in WORD.finditer(norm)]


def _new_lines(disp):
    out = []
    for line in (disp or "").split("\n"):
        if GAGE.search(line) or not line.strip():
            continue
        # mots anciens ou repères cités dans une instruction : « supprimer les mots : « … » », « après le mot : … »
        line = re.sub(r"(?i)(supprimer|après|avant|remplacer|substituer aux?)\s+(les?|la|l['’])?\s*(mots?|références?|montants?|taux|années?|dates?)\s*:\s*«[^»]*»", " ", line)
        w = [x[0] for x in _words(normalize(line))]
        if len(w) >= 6:
            out.append(w)
    return out


def _shingles(w, n=5):
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def align_passages(segs, disp, whole=False, strict=False):
    """[(clé, début, fin, "new")] : portions d'alinéas en vigueur écrites par l'amendement.
    whole : l'amendement a écrit tout l'article (création, « Rédiger ainsi cet article »).
    strict : amendement de 1re lecture, dont l'alinéa a pu être réécrit ensuite : on exige davantage."""
    from difflib import SequenceMatcher
    if not LONG_REDAC.search(disp or "") or CREDITS.search(disp or ""):
        return []
    lines = [(w, _shingles(w)) for w in _new_lines(disp)]
    courts = {tuple(x[0] for x in _words(normalize(l))) for l in (disp or "").split("\n")} if whole else set()
    if not lines:
        return []
    out = []
    for key, sg in segs.items():
        # mots en vigueur seulement (hors passages barrés et hors marque d'origine)
        ws = [(t, a, b) for t, a, b in _words(sg.norm) if sg.idx[a] >= sg.skip and not sg.chars[sg.idx[a]][4]]
        toks = [w[0] for w in ws]
        if len(ws) < 6:
            # article entièrement écrit par l'amendement : ses alinéas très courts (« – le f est ainsi rédigé : ») comptent aussi
            if whole and len(ws) >= 3 and tuple(toks) in courts:
                out.append((key, sg.idx[ws[0][1]], sg.idx[ws[-1][2] - 1] + 1, "new"))
            continue
        # « L'article … est ainsi modifié : » : formule commune à tous les amendements, elle ne prouve rien
        if not whole and len(toks) < 14 and re.search(r"ainsi (modifié|rédigé|rétabli)e?s?$", " ".join(toks)):
            continue
        sh = _shingles(toks)
        best = None
        for w, lsh in lines:
            if not (sh & lsh) and w != toks:
                continue
            bl = [m for m in SequenceMatcher(None, w, toks, autojunk=False).get_matching_blocks() if m.size]
            strong = [m for m in bl if m.size >= 4]
            n = sum(m.size for m in strong)
            if not strong or max(m.size for m in strong) < min(8, len(toks), len(w)):
                continue
            tot = sum(m.size for m in bl)
            if best is None or n > best[0]:
                best = (n, tot / len(toks), tot / len(w), strong)
        if not best:
            continue
        n, cov, cov_line, strong = best
        if strict and cov_line < .6:
            continue
        if not strict and not whole and max(cov, cov_line) < .5:
            continue
        # au-delà de 60 % de l'alinéa, les écarts sont des retouches de forme : on relie l'alinéa d'un seul tenant
        gap = 10 ** 6 if cov >= .6 else 3
        runs = []
        for m in strong:
            if runs and m.b - runs[-1][1] <= gap:
                runs[-1][1] = m.b + m.size
            else:
                runs.append([m.b, m.b + m.size])
        for a, b in runs:
            out.append((key, sg.idx[ws[a][1]], sg.idx[ws[b - 1][2] - 1] + 1, "new"))
    return out


def merge_spans(*lists):
    """Réunit des passages en fusionnant ceux qui se chevauchent dans un même alinéa."""
    by = {}
    for L in lists:
        for k, a, b, kind in L:
            by.setdefault(k, []).append((a, b, kind))
    out = []
    for k, L in by.items():
        L.sort()
        cur = None
        for a, b, kind in L:
            if cur and kind != "del" and cur[2] != "del" and a <= cur[1] + 3:
                cur = (cur[0], max(cur[1], b), cur[2] if RANK[cur[2]] <= RANK[kind] else kind)
            else:
                if cur:
                    out.append((k, *cur))
                cur = (a, b, kind)
        out.append((k, *cur))
    return out
