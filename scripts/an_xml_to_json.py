#!/usr/bin/env python3
"""Convertit des fiches XML d'amendements de l'AN (dyn/opendata/<uid>.xml) au format réduit utilisé
par build_texte_adopte.py : {numéro: {art, aut, e, p}}. Les amendements de crédits (pas de dispositif
rédigé) reçoivent un dispositif textuel construit à partir des mouvements par programme.

Usage : python scripts/an_xml_to_json.py entree.json sortie.json
(entree.json : {numéro: {"AMANR…": "<xml…>"}})"""
import html, json, re, sys
import xml.etree.ElementTree as ET

NS = "{http://schemas.assemblee-nationale.fr/referentiel}"


def t(el, path):
    x = el.find("/".join(NS + p for p in path.split("/")))
    return (x.text or "").strip() if x is not None and x.text else ""


def euros(v):
    try:
        n = int(float(v))
    except Exception:
        return v
    s = f"{abs(n):,}".replace(",", " ")
    return ("+" if n > 0 else "−" if n < 0 else "") + s + " €"


def convert(xml):
    root = ET.fromstring(xml.encode("utf-8"))
    art = t(root, "pointeurFragmentTexte/division/articleDesignationCourte")
    pos = t(root, "pointeurFragmentTexte/division/avant_A_Apres")
    if pos and pos.lower().startswith(("apr", "av")) and not art.lower().startswith(("apr", "av")):
        art = ("APRÈS " if pos.lower().startswith("apr") else "AVANT ") + art
    aut = t(root, "signataires/libelle") or t(root, "signataires/auteur/typeAuteur")
    expo = t(root, "corps/contenuAuteur/exposeSommaire")
    disp = t(root, "corps/contenuAuteur/dispositif")
    mission = t(root, "pointeurFragmentTexte/missionVisee/libelleMission")
    cred = root.find(f"{NS}corps/{NS}contenuAuteur/{NS}dispositifAmdtCreditPLF")
    if not disp and cred is not None:
        lines = [f"Mission « {mission} » : modifier ainsi les crédits des programmes." if mission else "Modifier ainsi les crédits des programmes."]
        for p in cred.iter(NS + "programme"):
            lib = (p.findtext(NS + "libelle") or "").strip()
            ae = p.findtext(NS + "autorisationEngagement") or "0"
            cp = p.findtext(NS + "creditPaiement") or "0"
            if lib:
                lines.append(f"{lib} : AE {euros(ae)} ; CP {euros(cp)}")
        disp = "<p>" + "</p><p>".join(html.escape(x) for x in lines) + "</p>"
    return {"art": art, "aut": aut, "e": expo, "p": disp, "mission": mission}


def main(src, out):
    d = json.load(open(src, encoding="utf-8"))
    res = {}
    for n, v in d.items():
        xml = next((x for k, x in v.items() if k.startswith("AMANR") and x.lstrip().startswith("<?xml")), None)
        if xml:
            try:
                res[n] = convert(xml)
            except Exception as e:
                print("!!", n, e)
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    print(len(res), "amendements convertis")


if __name__ == "__main__":
    main(*sys.argv[1:])
