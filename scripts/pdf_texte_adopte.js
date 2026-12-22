// Génère texte_adopte.pdf (texte définitif + amendements dépliés, chacun réduit à son résumé d'une phrase :
// les règles @media print de index.html masquent exposés et passages cités) à partir de index.html.
// Usage : (depuis la racine du site, servi en local)  python3 -m http.server 8790 &
//         node scripts/pdf_texte_adopte.js http://localhost:8790/ texte_adopte.pdf <dossier node_modules avec @fontsource/source-serif-4 et @fontsource/inter>
const fs = require("fs"), path = require("path");
const { chromium } = require("playwright");

(async () => {
  const [url, out, nm] = process.argv.slice(2);
  const font = (pkg, file, fam, w, st) => {
    const b64 = fs.readFileSync(path.join(nm, "@fontsource", pkg, "files", file)).toString("base64");
    return `@font-face{font-family:"${fam}";font-weight:${w};font-style:${st};src:url(data:font/woff2;base64,${b64}) format("woff2")}`;
  };
  const css = [
    font("source-serif-4", "source-serif-4-latin-400-normal.woff2", "Source Serif 4", 400, "normal"),
    font("source-serif-4", "source-serif-4-latin-400-italic.woff2", "Source Serif 4", 400, "italic"),
    font("source-serif-4", "source-serif-4-latin-600-normal.woff2", "Source Serif 4", 600, "normal"),
    font("source-serif-4", "source-serif-4-latin-600-italic.woff2", "Source Serif 4", 600, "italic"),
    font("inter", "inter-latin-400-normal.woff2", "Inter", 400, "normal"),
    font("inter", "inter-latin-500-normal.woff2", "Inter", 500, "normal"),
    font("inter", "inter-latin-600-normal.woff2", "Inter", 600, "normal"),
    font("inter", "inter-latin-700-normal.woff2", "Inter", 700, "normal"),
    font("inter", "inter-latin-400-italic.woff2", "Inter", 400, "italic"),
    font("inter", "inter-latin-600-italic.woff2", "Inter", 600, "italic"),
  ].join("\n");
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.route(/fonts\.(googleapis|gstatic)\.com/, r => r.abort());
  await p.goto(url, { waitUntil: "load" });
  await p.waitForFunction(() => document.querySelectorAll(".art").length > 100, null, { timeout: 120000 });
  await p.addStyleTag({ content: css });
  // tous les amendements dépliés, exposés complets
  await p.evaluate(() => {
    document.querySelectorAll("[data-rest]").forEach(btn => btn.click());
    document.querySelectorAll(".am .x.cl").forEach(x => x.classList.remove("cl"));
  });
  await p.evaluate(() => document.fonts.ready);
  await p.pdf({
    path: out, format: "A4", printBackground: true, displayHeaderFooter: true,
    headerTemplate: `<div style="font:8px Inter,sans-serif;color:#888;width:100%;padding:0 14mm;text-align:right">Loi de finances pour 2027 — texte définitif (T.A. n° 413, version provisoire) et amendements adoptés</div>`,
    footerTemplate: `<div style="font:8px Inter,sans-serif;color:#888;width:100%;padding:0 14mm;text-align:right"><span class="pageNumber"></span> / <span class="totalPages"></span></div>`,
    margin: { top: "16mm", bottom: "16mm", left: "14mm", right: "14mm" },
  });
  await b.close();
})();
