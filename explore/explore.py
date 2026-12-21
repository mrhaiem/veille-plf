import urllib.request, os, io, zipfile, json, re, subprocess
UA={"User-Agent":"Mozilla/5.0 (veille-plf-2027)"}
os.makedirs("explore/out",exist_ok=True)
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=300) as r:
            return r.geturl(), r.read()
    except Exception as e:
        return str(e), b""
B="https://www.assemblee-nationale.fr"
urls={
 "ta413.html":B+"/dyn/17/textes/l17t0413_texte-adopte-seance",
 "ta413prov.html":B+"/dyn/17/textes/l17t0413_texte-adopte-provisoire",
 "ta410.html":B+"/dyn/17/textes/l17t0410_texte-adopte-seance",
 "ta410prov.html":B+"/dyn/17/textes/l17t0410_texte-adopte-provisoire",
 "b3663n0.html":B+"/dyn/17/textes/l17b3663-n0_rapport-fond",
 "b3663.html":B+"/dyn/17/textes/l17b3663_projet-loi",
 "b3609n0.html":B+"/dyn/17/textes/l17b3609-n0_rapport-fond",
 "b3609n1.html":B+"/dyn/17/textes/l17b3609-n1_rapport-fond",
 "b3609.html":B+"/dyn/17/textes/l17b3609_projet-loi",
 "retenus_p1.pdf":B+"/dyn/contenu/visualisation/1141598/file/PLF%202027%20P1%20nvelle%20lect%20liste%20des%20amendements%20retenus.pdf",
 "retenus_p2.pdf":B+"/dyn/contenu/visualisation/1141853/file/202612%20-%20PLF2027%20P2%20-nouvelle%20lecture%2049-3.pdf",
 "dossier.html":B+"/dyn/17/dossiers/PLF_2027",
}
log=[]
for k,u in urls.items():
    fu,d=get(u); log.append(f"{k}\t{len(d)}\t{fu}")
    if d: open("explore/out/"+k,"wb").write(d)
    if k.endswith(".pdf") and d:
        subprocess.run(["pdftotext","-layout","explore/out/"+k,"explore/out/"+k+".txt"])
fu,d=get("https://data.assemblee-nationale.fr/static/openData/repository/17/loi/dossiers_legislatifs/Dossiers_Legislatifs.json.zip")
log.append(f"DL zip {len(d)} {fu}")
if d:
    z=zipfile.ZipFile(io.BytesIO(d)); names=z.namelist(); log.append("names "+str(len(names))+" "+str(names[:5]))
    hits=[]
    for n in names:
        raw=z.read(n)
        if b"DLR5L17N54629" in raw and len(raw)<3_000_000:
            hits.append(n); open("explore/out/od_"+n.replace("/","_"),"wb").write(raw)
    log.append("od hits "+str(hits))
open("explore/out/log.txt","w").write("\n".join(log))
