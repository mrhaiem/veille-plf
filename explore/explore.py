import sys, os, io, zipfile, json, re, csv
sys.path.insert(0, "scripts")
from build_amendements import fetch, AMDT_URLS, first, text, S, get, find_key
os.makedirs("explore/out", exist_ok=True)
# AN : tous les amendements sur le texte 3609 (nouvelle lecture), texte complet
data = first(*AMDT_URLS)
out = {}
with zipfile.ZipFile(io.BytesIO(data)) as z:
    for n in z.namelist():
        if "B3609" not in n or not n.endswith(".json"): continue
        a = json.loads(z.read(n)).get("amendement", {})
        ident = a.get("identification") or {}
        num = S(ident.get("numeroLong"))
        corps = get(a, "corps", "contenuAuteur") or {}
        div = get(a, "pointeurFragmentTexte", "division") or {}
        cv = a.get("cycleDeVie") or {}
        sig = a.get("signataires") or {}
        out[num] = {"uid": S(a.get("uid")), "pref": S(ident.get("prefixeOrganeExamen")),
            "art": S(div.get("articleDesignationCourte")) or S(div.get("titre")), "pos": S(div.get("avant_A_Apres")),
            "alinea": get(a, "pointeurFragmentTexte", "alinea"),
            "s": S(cv.get("sort")) or S(get(cv, "etatDesTraitements", "sousEtat", "libelle")) or S(get(cv, "etatDesTraitements", "etat", "libelle")),
            "aut": S(sig.get("libelle")), "e": corps.get("exposeSommaire") or "", "p": corps.get("dispositif") or ""}
json.dump(out, open("explore/out/an3609_full.json", "w"), ensure_ascii=False)
# Sénat : jeu complet, amendements adoptés, texte complet (HTML conservé)
raw = fetch("https://www.senat.fr/amendements/2026-2027/155/jeu_complet_2026-2027_155.csv")
t = raw.decode("cp1252", "replace")
if t.startswith("sep="): t = t.split("\n", 1)[1]
rows = []
for x in csv.DictReader(io.StringIO(t), delimiter="\t"):
    x = {(k or "").strip(): (v or "") for k, v in x.items()}
    if x.get("Sort", "").strip().lower().startswith("adopt"):
        rows.append(x)
json.dump(rows, open("explore/out/senat_adoptes_full.json", "w"), ensure_ascii=False)
print(len(out), len(rows))
