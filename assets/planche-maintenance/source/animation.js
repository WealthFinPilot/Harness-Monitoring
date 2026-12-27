/* Animation de la planche. Une seule horloge : l'image à l'instant t ne dépend que de t, on peut donc
   mettre en pause, sauter à un chapitre ou extraire une image précise. Deux tours enchaînés :
   le tour A suit le chemin court, le tour B les chemins où l'humain tranche.
   Pour changer l'histoire : les fonctions projet(), cerveau() et maintenance(), plus bas. */
(() => {
const NS = "http://www.w3.org/2000/svg", svg = document.querySelector("svg.p");
const BLEU = "var(--bleu,#0F6CBD)", OR = "var(--or,#B87A00)", VERT = "var(--vert,#0E7A3B)", ROUGE = "var(--rouge,#C4262E)", ENCRE = "var(--encre,#1B1F27)", CLAUDE = "var(--argile,#C75B39)", VIOLET = "var(--violet,#6C31E3)";
/* Les deux réglages du rythme : vitesse de lecture générale, et vitesse des jetons (pixels par seconde) */
const RYTHME = 1.22, VITESSE = 640;
const $ = (s, i = 0) => { const e = svg.querySelectorAll(s)[i]; if (!e) throw Error("repère introuvable : " + s); return e; };
const cree = (nom, attrs, parent) => { const e = document.createElementNS(NS, nom); for (const k in attrs) e.setAttribute(k, attrs[k]); parent.appendChild(e); return e; };
const doux = p => (1 - Math.cos(Math.PI * p)) / 2, sortie = p => 1 - (1 - p) ** 4, borne = (x, a, b) => Math.min(b, Math.max(a, x));

/* --- Pièces mobiles : chaque effet ajoute sa part, puis la pièce est écrite une fois par image */
const pieces = new Map();
function piece(el, { centre = false, o = 1 } = {}) {
  if (!pieces.has(el)) {
    const b = el.getBBox();
    pieces.set(el, { el, cx: b.x + b.width / 2, cy: b.y + b.height / 2, ay: centre ? b.y + b.height / 2 : b.y + b.height, o0: o, avant: "" });
    raz(pieces.get(el));
  }
  return pieces.get(el);
}
function raz(p) { p.x = p.y = p.r = 0; p.sx = p.sy = 1; p.o = p.o0; }
function ecrire(p) {
  const s = `${p.x.toFixed(2)} ${p.y.toFixed(2)} ${p.r.toFixed(2)} ${p.sx.toFixed(3)} ${p.sy.toFixed(3)} ${p.o.toFixed(3)}`;
  if (s === p.avant) return;
  p.avant = s;
  if (!p.x && !p.y && !p.r && p.sx === 1 && p.sy === 1) p.el.removeAttribute("transform");
  else p.el.setAttribute("transform", `translate(${p.cx + p.x} ${p.ay + p.y}) scale(${p.sx} ${p.sy}) translate(0 ${p.cy - p.ay}) rotate(${p.r}) translate(${-p.cx} ${-p.cy})`);
  p.el.style.opacity = p.o === 1 ? "" : p.o;
}
/* Position d'un élément dans le repère de la planche (la boucle 3 est dessinée dans un groupe décalé) */
const versPlanche = el => svg.getScreenCTM().inverse().multiply(el.getScreenCTM());
function cadre(el) {
  const b = el.getBBox(), m = versPlanche(el);
  return { x: (b.x + b.width / 2) * m.a + m.e, haut: b.y * m.d + m.f, y: (b.y + b.height / 2) * m.d + m.f };
}

/* --- La ligne de temps */
const clips = [];
let c = 0;                                             // curseur d'écriture, en secondes
const pose = (t, d, f) => { clips.push({ a: t, b: t + d, d, f }); return d; };
const calque = cree("g", { "pointer-events": "none" }, svg);

/* Trajets : points relevés une fois sur la flèche dessinée */
const trajets = {};
function trajet(f) {
  if (trajets[f]) return trajets[f];
  const e = f[0] === "M" ? cree("path", { d: f, fill: "none" }, calque) : $(`[data-f="${f}"]`);
  const L = e.getTotalLength(), m = versPlanche(e), pts = [];
  for (let i = 0; i <= 80; i++) { const q = e.getPointAtLength(L * i / 80); pts.push([q.x * m.a + m.e, q.y * m.d + m.f]); }
  if (f[0] === "M") e.remove();
  return trajets[f] = { L, pts };
}
const lieu = (tr, p) => { const u = borne(p, 0, 1) * 80, i = Math.min(79, u | 0), k = u - i, [a, b] = [tr.pts[i], tr.pts[i + 1]]; return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k]; };

/* Un jeton parcourt une flèche, avec une traînée ; il naît et disparaît dans les étapes qu'elle relie */
function voyage(t, f, icone, coul, { vite = 1, de = 0, a = 1 } = {}) {
  const tr = trajet(f), d = borne(tr.L * (a - de) / VITESSE, .42, 1.35) / vite;
  const G = cree("g", { display: "none" }, calque), traine = [];
  if (icone) for (let i = 4; i; i--) traine.push([i, cree("circle", { r: 7 - i, fill: coul, opacity: .5 - i * .09 }, G)]);
  const J = cree("g", {}, G);
  if (icone) {
    cree("circle", { r: 19, cy: 2.5, fill: "var(--ombre,#1b1f27)", opacity: .12 }, J);
    cree("circle", { r: 18, fill: "var(--pastille,#fff)", stroke: coul, "stroke-width": 2.6 }, J);
    cree("use", { href: "#j-" + icone }, J);
  } else cree("rect", { x: -8, y: -8, width: 16, height: 16, rx: 4, fill: "#1E9BEA", stroke: "var(--fond,#fff)", "stroke-width": 2 }, J);
  clips.push({ a: t, b: t + d, d, G, f: p => {
    const u = de + (a - de) * doux(p), [x, y] = lieu(tr, u), s = (icone ? 1.25 : 1.1) * Math.min(1, .35 + 5 * p, .35 + 5 * (1 - p));
    J.setAttribute("transform", `translate(${x} ${y}) scale(${s})`);
    for (const [i, e] of traine) { const [m, n] = lieu(tr, Math.max(de, de + (a - de) * doux(Math.max(0, p - i * .035 / d * 1.4)))); e.setAttribute("cx", m); e.setAttribute("cy", n); }
  } });
  return d;
}
const va = (f, icone, coul, o) => { c += voyage(c, f, icone, coul, o); };

/* Gestes */
const saut = (t, el, h = 14, d = .55) => { const e = piece(el); return pose(t, d, p => { const s = Math.sin(Math.PI * p); e.y -= h * s; const k = p < .15 ? 1 - p / .15 : p > .85 ? (p - .85) / .15 : 0; e.sy *= 1 - .14 * k + .06 * s; e.sx *= 1 + .12 * k - .04 * s; }); };
const tourne = (t, el, tours, d) => { const e = piece(el); return pose(t, d, p => { e.r += 360 * tours * doux(p); }); };
const balance = (t, el, angle, d, n = 3) => { const e = piece(el); return pose(t, d, p => { e.r += angle * Math.sin(2 * Math.PI * n * p) * (1 - p); }); };
const gonfle = (t, el, k = .18, d = .6) => { const e = piece(el); return pose(t, d, p => { const s = k * Math.sin(Math.PI * sortie(p)); e.sx *= 1 + s; e.sy *= 1 + s; }); };
const secoue = (t, el, x, d, n = 3) => { const e = piece(el); return pose(t, d, p => { e.x += x * Math.sin(2 * Math.PI * n * p) * (1 - p); }); };
const oui = (t, el, d = .7) => { const e = piece(el.querySelector(".tete")); return pose(t, d, p => { e.y += 4 * Math.abs(Math.sin(2 * Math.PI * p)); }); };
const non = (t, el, d = .7) => { const e = piece(el.querySelector(".tete")); return pose(t, d, p => { e.x += 4.5 * Math.sin(4 * Math.PI * p); }); };
const regarde = (t, el, d = 1) => { const e = piece(el.querySelector(".yeux"), { centre: true }); return pose(t, d, p => { e.x += 1.5 * Math.sin(2 * Math.PI * p); }); };
const cache = (t, el, d) => { const e = piece(el); return pose(t, d, (p, s) => { e.o *= Math.max(1 - s / .12, 1 - (d - s) / .3, 0); }); };

/* Contour qui s'allume autour de l'étape active */
const contours = new Map();
function allume(t, tuile, coul, d) {
  const cle = tuile.dataset.k + coul;
  if (!contours.has(cle)) {
    const r = tuile.querySelector("rect").cloneNode();
    r.setAttribute("fill", "none"); r.setAttribute("stroke", coul); r.setAttribute("stroke-width", 3);
    tuile.insertBefore(r, tuile.querySelector("rect").nextSibling);
    contours.set(cle, piece(r, { o: 0 }));
  }
  const e = contours.get(cle);
  pose(t, d, (p, s) => { e.o = Math.max(e.o, Math.min(1, s / .15, (d - s) / .3)); });
}
/* Verdict : coche verte ou croix rouge */
function verdict(t, x, y, bon, { d = .9, R = 15, tombe = false } = {}) {
  const G = cree("g", { display: "none" }, calque), J = cree("g", {}, G), k = R / 15;
  cree("circle", { r: R + 3, fill: "var(--fond,#fff)" }, J); cree("circle", { r: R, fill: bon ? VERT : ROUGE }, J);
  cree("path", { d: bon ? "M-6.5 .5L-2 5L7 -4.5" : "M-5 -5L5 5M5 -5L-5 5", fill: "none", stroke: "var(--sur,#fff)", "stroke-width": 3.2, "stroke-linecap": "round", "stroke-linejoin": "round", transform: `scale(${k})` }, J);
  clips.push({ a: t, b: t + d, d, G, f: (p, s) => {
    const e = sortie(Math.min(1, s / .3)), fin = borne((d - s) / .2, 0, 1), q = tombe ? Math.max(0, s - .35) : 0;
    J.setAttribute("transform", `translate(${x + 40 * q} ${y + 300 * q * q}) rotate(${200 * q}) scale(${e * (tombe ? 1 : fin)})`); G.setAttribute("opacity", fin);
  } });
}
/* Onde circulaire et confettis */
function onde(t, x, y, r0, r1, coul, d = .9) {
  const e = cree("circle", { cx: x, cy: y, fill: "none", stroke: coul, "stroke-width": 3, display: "none" }, calque);
  clips.push({ a: t, b: t + d, d, G: e, f: p => { e.setAttribute("r", r0 + (r1 - r0) * sortie(p)); e.setAttribute("opacity", .8 * (1 - p)); } });
}
function confettis(t, x, y) {
  const G = cree("g", { display: "none" }, calque), D = 1.7, coul = [BLEU, "#E8A317", VERT, "#D6338A", VIOLET, "#D97757"];
  const bouts = Array.from({ length: 34 }, (_, i) => { const a = i * 2.39996, v = 150 + (i * 53) % 170; return { e: cree("rect", { x: -5, y: -3, width: 10, height: 6, rx: 1.5, fill: coul[i % 6] }, G), vx: Math.cos(a) * v, vy: Math.sin(a) * v * .7 - 170, w: 200 + (i * 97) % 500 }; });
  clips.push({ a: t, b: t + D, d: D, G, f: (p, s) => { for (const b of bouts) b.e.setAttribute("transform", `translate(${x + b.vx * s} ${y + b.vy * s + 230 * s * s}) rotate(${b.w * s}) scale(1 ${Math.cos(b.w * s / 40)})`); G.setAttribute("opacity", Math.min(1, (1 - p) * 3)); } });
}

/* --- Le titre répond à l'action : « L'IA propose. » puis « Je décide. » */
const titre = $(".titre text"), [ia, moi] = titre.textContent.split(/(?<=\.) /);
titre.textContent = "";
const tIA = cree("tspan", {}, titre); tIA.textContent = ia; titre.append(" ");
const tMoi = cree("tspan", {}, titre); tMoi.textContent = moi;
const teintes = new Map([[tIA, ""], [tMoi, ""]]), ecrites = new Map();
const accent = (t, qui, d = 1.4) => pose(t, d, () => { teintes.set(qui, qui === tIA ? CLAUDE : OR); });

/* --- Les personnages */
const tuile = k => $(`.tuile[data-k="${k}"]`), acteur = (k, i = 0) => $(`.acteur[data-k="${k}"]`, i), icone = e => e.querySelector(".ic"), libre = k => $(`.ic[data-k="${k}"]`), porte = k => $(`.porte[data-k="${k}"]`);
const claude = libre("claude"), losange = $(".losange"), biblio = libre("bibliothecaire"), cerveauIc = libre("cerveau"), obsidian = libre("obsidian");
const [jalon, contrat, travail, controle, cote, journaux, kpi, moniteur, declencheur, rapport, revue, reco, maint] =
  ["Jalon", "Contrat", "Travail", "Contrôle", "Cote de risque", "Journaux", "KPI", "Moniteur Power BI", "Déclencheur", "Rapport", "Revue", "Recommandations", "Maintenance"].map(tuile);
const evaluateur = acteur("Évaluateur"), bloque = acteur("Je tranche", 0), garde = acteur("Je tranche", 1), wikeeper = acteur("Wikeeper"), veille = acteur("Agent de veille"), decide = acteur("Je décide");
const outillage = ["Instructions", "Outils", "Skills", "Hooks"].map(tuile), equipe = [...svg.querySelectorAll(".robot")].slice(0, 6);
const surTete = (e, bon, t, o) => { const b = cadre(icone(e)); verdict(t, b.x, b.haut - 16, bon, o); };
const engrenage = (t, e, d = 1) => tourne(t, e.querySelector(".bg"), 1, d);

/* Notes ajoutées au réseau : une par tour, elles restent jusqu'à la fin */
const reseau = $(".arete").parentNode, ajouts = [[765, 695, 832, 694], [943, 626, 903, 652]].map(([x, y, x2, y2]) => {
  const l = cree("path", { d: `M${x} ${y}L${x2} ${y2}`, stroke: "var(--violet-trait,#BBA6F2)", "stroke-width": 2.2 }, reseau), n = cree("g", {}, reseau);
  reseau.insertBefore(l, $(".arete")); reseau.insertBefore(n, calque);
  cree("circle", { cx: x, cy: y, r: 15, fill: "var(--violet-fond,#FBFAFF)" }, n); cree("use", { href: "#j-document-text", x, y }, n);
  return [piece(l, { o: 0 }), piece(n, { o: 0, centre: true })];
});
const aretes = [...svg.querySelectorAll(".arete")].map(e => piece(e));

/* --- Chapitre 1 : le projet */
function consulter() {                                 // Travail -> bibliothécaire -> Obsidian, et retour
  let t = c;
  t += voyage(t, "M1030 336V462", "search-sparkle", BLEU); saut(t, biblio); regarde(t, biblio, .7); t += .45;
  t += voyage(t, "M1030 516V604", "search-sparkle", BLEU); gonfle(t, obsidian, .14); vague(t); t += .6;
  t += voyage(t, "M1030 604V516", "document-text", VIOLET); saut(t, biblio); t += .35;
  t += voyage(t, "M1030 462V336", "document-text", VIOLET);
  return t - c;
}
const vague = t => aretes.forEach((e, i) => pose(t + i * .035, .5, p => { e.o *= 1 - .75 * Math.sin(Math.PI * p); }));
function essai(bon, vite = 1) {                        // un passage : travail, évaluation, verdict
  va("travail-evaluateur", "document-text", BLEU, { vite });
  regarde(c, evaluateur, .85 / vite); saut(c, icone(evaluateur), 8, .4); c += .85 / vite;
  va("evaluateur-criteres", "document-text", BLEU, { vite });
  verdict(c, 1500, 266, bon, { R: 27, d: 1.1 / vite }); losange.querySelectorAll("text").forEach(e => cache(c, e, 1.15 / vite));
  if (bon) { gonfle(c, losange, .12); confettis(c + .1, 1500, 266); onde(c, 1500, 266, 40, 110, VERT); } else secoue(c, losange, 9, .6);
  c += (bon ? .9 : .75) / vite;
}
function contrat_() {
  va("jalon-contrat", "flag", BLEU); signer();
}
function signer() {
  allume(c, contrat, OR, 1.1); saut(c, icone(contrat)); accent(c, tMoi);
  const b = contrat.querySelector(".bg"); saut(c + .25, b, 12, .5); oui(c + .25, b); c += .9;
  va("contrat-travail", "clipboard-text-edit", OR);
}
function travailler(d) { allume(c, travail, CLAUDE, d); tourne(c, icone(travail), Math.max(1, Math.round(d / 1.3)), d); c += d; }
function projet(B) {
  accent(c + .15, tIA, 1.5); tourne(c, claude, 1, 1.2);
  outillage.forEach((e, i) => saut(c + .1 * i, icone(e)));
  ["document-text", "toolbox", "puzzle-piece", "lock-shield"].forEach((i, k) => voyage(c + .3 + .2 * k, "harnais-jalon", i, BLEU));
  c += 1.35;
  allume(c, jalon, BLEU, .9); balance(c, icone(jalon), 14, .9, 2); saut(c, icone(jalon)); c += .7;
  contrat_();
  travailler(B ? 1.1 : consulter() + .2);
  essai(false);
  va("fail", "document-text", ROUGE); travailler(.8);
  if (B) {
    essai(false, 1.5); va("fail", "document-text", ROUGE, { vite: 1.5 }); travailler(.7);
    essai(false, 1.5); va("criteres-humain", "document-text", OR);
    saut(c, icone(bloque), 12); accent(c, tMoi, 1.9); non(c + .4, bloque); oui(c + 1.1, bloque); c += 1.7;
    va("direction", "clipboard-text-edit", OR); signer(); travailler(1);
  }
  essai(true);
  va("pass", "flag", VERT); balance(c, icone(jalon), 16, 1, 2); saut(c, icone(jalon), 18); allume(c, jalon, VERT, 1); c += .9;
}

/* --- Chapitre 2 : le second cerveau */
function cerveau(B) {
  const debut = c, note = "document-edit";
  gonfle(c, porte("candidate"), .3, .5); c += .5;
  const cand = c; let caches = [];
  const verifier = bon => { allume(c, controle, bon ? VERT : ROUGE, .9); engrenage(c, controle); saut(c, icone(controle), 10); const b = cadre(icone(controle)); verdict(c + .25, b.x - 62, b.y, bon); c += .95; };
  va("note-controle", note, ENCRE, { de: .13 });
  if (B) {
    verifier(false); secoue(c - .7, icone(controle), 6, .5);
    va("a-corriger", note, ROUGE); va("note-controle", note, ENCRE, { de: .78 });
  }
  verifier(true);
  va("controle-wikeeper", note, ENCRE); saut(c, icone(wikeeper), 10); regarde(c, wikeeper, .9); c += .9;
  va("wikeeper-cote", note, ENCRE); allume(c, cote, B ? OR : VERT, 1); engrenage(c, cote); balance(c, icone(cote), 22, .9, 2); c += .95;
  const route = B ? "validee" : "faible", dep = c;
  if (B) {
    va("cote-humain", note, OR); saut(c, icone(garde), 12); accent(c, tMoi, 1.6); oui(c + .3, garde, .9); surTete(garde, true, c + .5); c += 1.4;
    va("note-validee", note, OR);
  } else va("risque-faible", note, VERT);
  cache(dep, porte(route), c - dep + .6);
  onde(c, 1030, 686, 76, 122, VIOLET); gonfle(c, obsidian, .16, .7); gonfle(c, cerveauIc, .45, .8); vague(c);
  const [l, n] = ajouts[B ? 1 : 0], t0 = c + .35;
  clips.push({ a: t0, get b() { return fin; }, d: 1, f: (p, s) => { const e = sortie(borne(s / .5, 0, 1)) * borne((fin - t0 - s) / .4, 0, 1); l.o = n.o = e; n.sx = n.sy = .3 + .7 * e; } });
  c += 1.5;
  cache(cand, porte("candidate"), c - cand);
}

/* --- Chapitre 3 : la maintenance mensuelle */
function maintenance(B) {
  const t0 = c;
  for (let i = 0; i < 6; i++) voyage(c + .15 * i, "projet-journaux", null, BLEU);
  gonfle(c + .55, libre("base"), .2); c += 1.35;
  // Mesure : la chaîne de données, puis les KPI
  allume(c, journaux, BLEU, .8); engrenage(c, journaux); tourne(c, icone(journaux), -1, .8); c += .5;
  const m = c; let t = m + voyage(m, "journaux-kpi", null, BLEU);
  voyage(m + .15, "journaux-kpi", null, BLEU); saut(t, icone(kpi)); allume(t, kpi, BLEU, .9); engrenage(t, kpi);
  va("journaux-python", null, BLEU); balance(c, libre("Python"), 14, .6, 2); c += .35;
  va("python-duckdb", null, BLEU); saut(c, libre("DuckDB"), 16); c += .35;
  va("duckdb-dbt", null, BLEU); tourne(c, libre("dbt"), 1, .7); c += .35;
  va("dbt-moniteur", null, BLEU); allume(c, moniteur, "#E8A317", 1.2);
  const bi = piece(icone(moniteur)); pose(c, .9, p => { bi.sy *= .35 + .65 * sortie(p) + .12 * Math.sin(Math.PI * p); });
  const finMesure = c + .7;
  // Veille : en parallèle de la mesure
  c = m; allume(c, declencheur, BLEU, .8); saut(c, icone(declencheur)); engrenage(c, declencheur); c += .4;
  va("declencheur-veille", "calendar-sync", BLEU); saut(c, icone(veille), 8, .4);
  gonfle(c, libre("sites"), .2); for (let i = 0; i < 3; i++) voyage(c + .3 * i, "sites-veille", "globe", BLEU); regarde(c + .3, veille, 1.4); c += 1.6;
  va("veille-rapport", "news", BLEU); saut(c, icone(rapport)); allume(c, rapport, BLEU, .8);
  c = Math.max(c + .5, finMesure);
  // Revue, recommandations, décision
  voyage(c, "kpi-revue", "chart-multiple", BLEU); va("rapport-revue", "news", BLEU);
  allume(c, revue, CLAUDE, 1.6); const lo = piece(icone(revue)); pose(c, 1.4, p => { const a = 4 * Math.PI * p, k = Math.sin(Math.PI * p); lo.x += 20 * Math.sin(a) * k; lo.y += 12 * (1 - Math.cos(a)) * -.5 * k; lo.r += 10 * Math.sin(a) * k; }); c += 1.4;
  va("revue-reco", "lightbulb", CLAUDE); accent(c, tIA, 1.8); allume(c, reco, CLAUDE, 1.2); gonfle(c, icone(reco), .25, .8);
  const b = cadre(icone(reco)); onde(c, b.x, b.y, 26, 62, "#E8A317"); onde(c + .25, b.x, b.y, 26, 62, "#E8A317"); c += 1;
  const d = cadre(icone(decide));
  accent(c + .3, tMoi, 3.4);
  for (const bon of B ? [false, true, true] : [true, false, true]) {
    va("reco-humain", "lightbulb", OR);
    (bon ? oui : non)(c, decide, .6);
    verdict(c + .1, d.x, d.haut - 16, bon, { d: bon ? .7 : 1, tombe: !bon }); c += .55;
    if (bon) voyage(c, "humain-maintenance", "lightbulb", VERT); else c += .15;
  }
  c += .6; allume(c, maint, VERT, 1.3); engrenage(c, maint, 1.2); balance(c, icone(maint), 24, 1.2, 3); c += 1.1;
  // Le harnais amélioré : toute l'équipe réagit
  va("ameliore", "wrench-screwdriver", VERT, { vite: .7 });
  equipe.slice().reverse().forEach((e, i) => saut(c + .09 * i, e, 9, .45));
  outillage.slice().reverse().forEach((e, i) => { saut(c + .55 + .09 * i, icone(e), 14); allume(c + .55 + .09 * i, e, VERT, .9); });
  tourne(c + .9, claude, 1, 1.1); c += 1.6;
  va("effet", "chart-multiple", BLEU); saut(c, icone(revue), 12); allume(c, revue, BLEU, .8); c += 1.2;
}

/* --- Montage : deux tours de trois chapitres */
const chapitres = [];
let fin = 0;
for (const B of [false, true]) [projet, cerveau, maintenance].forEach((f, k) => { const a = c; f(B); chapitres.push({ a, b: c, k }); });
fin = c;

/* Vie de fond : clignements d'yeux, données en transit, bordure de la boucle active */
const yeux = [...svg.querySelectorAll(".yeux")].map(e => piece(e, { centre: true }));
const flux = [...svg.querySelectorAll(".flux")].sort((a, b) => a.y.baseVal.value - b.y.baseVal.value);
const zones = ["Projet", "Second cerveau", "Maintenance mensuelle"].map(k => $(`.zone[data-k="${k}"]`));

/* --- Rendu de l'instant t */
const clics = [];
function rendre(t, reel = 0) {
  pieces.forEach(raz); teintes.forEach((_, k) => teintes.set(k, ""));
  yeux.forEach((e, i) => { if ((t + i * 1.37) % 4.3 < .15) e.sy *= .12; });
  flux.forEach((e, i) => e.setAttribute("opacity", (.3 + .65 * Math.max(0, Math.cos(t * 4 - i * 1.05))).toFixed(2)));
  for (const k of clips) {
    const actif = t >= k.a && t < k.b;
    if (k.G && k.vu !== actif) { k.G.setAttribute("display", actif ? "" : "none"); k.vu = actif; }
    if (actif) k.f(Math.min(1, (t - k.a) / k.d), t - k.a);
  }
  for (let i = clics.length; i--;) { const p = (reel - clics[i].t) / 550; if (p >= 1) clics.splice(i, 1); else clics[i].e.y -= 16 * Math.sin(Math.PI * Math.max(0, p)); }
  pieces.forEach(ecrire);
  teintes.forEach((v, e) => { if (ecrites.get(e) !== v) { e.style.fill = v; ecrites.set(e, v); } });
  const ch = chapitres.find(x => t >= x.a && t < x.b) || chapitres[0];
  zones.forEach((z, k) => { z.style.strokeDashoffset = k === ch.k ? (-t * 22) % 12 : ""; });
  boutons.forEach((b, k) => { b.setAttribute("aria-current", k === ch.k); b.querySelector("i").style.transform = `scaleX(${k === ch.k ? (t - ch.a) / (ch.b - ch.a) : 0})`; });
}

/* --- Barre de lecture */
const barre = document.createElement("div"); barre.className = "barre";
const lecture = document.createElement("button"); lecture.className = "lecture"; barre.append(lecture);
const boutons = ["c1", "c2", "c3"].map((k, i) => { const b = document.createElement("button"); b.innerHTML = `<b>${i + 1}</b>${LIBELLES[k]}<i></i>`; b.onclick = () => { t = chapitres[(t >= chapitres[3].a ? 3 : 0) + i].a; jouer(true); }; barre.append(b); return b; });
/* Mode sombre : bouton de la barre, ou adresse terminée par #sombre (ou #dark) */
const theme = document.createElement("button"); theme.className = "lecture theme"; barre.append(theme);
function habiller(sombre) {
  document.documentElement.classList.toggle("sombre", sombre);
  theme.title = sombre ? LIBELLES.clair : LIBELLES.sombre; theme.setAttribute("aria-label", theme.title);
  theme.innerHTML = `<svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${sombre ? '<circle cx="10" cy="10" r="3.6"/><path d="M10 1.8v1.8M10 16.4v1.8M1.8 10h1.8M16.4 10h1.8M4.2 4.2l1.3 1.3M14.5 14.5l1.3 1.3M4.2 15.8l1.3-1.3M14.5 5.5l1.3-1.3"/>' : '<path d="M16.8 12.2A7.2 7.2 0 0 1 7.8 3.2a7.2 7.2 0 1 0 9 9z"/>'}</svg>`;
}
theme.onclick = () => habiller(!document.documentElement.classList.contains("sombre"));
const selonAdresse = () => habiller(/^#(sombre|dark)$/.test(location.hash));
addEventListener("hashchange", selonAdresse); selonAdresse();
document.body.append(barre);
let t = 0, joue = false, avant = 0;
function jouer(v) {
  joue = v; lecture.setAttribute("aria-label", v ? LIBELLES.pause : LIBELLES.lire); lecture.title = lecture.getAttribute("aria-label");
  lecture.innerHTML = `<svg width="20" height="20" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">${v ? '<rect x="4" y="3" width="4" height="14" rx="1.2"/><rect x="12" y="3" width="4" height="14" rx="1.2"/>' : '<path d="M5 3.8c0-.8.9-1.3 1.6-.9l9.6 6.2c.6.4.6 1.3 0 1.7l-9.6 6.2c-.7.5-1.6 0-1.6-.8z"/>'}</svg>`;
}
lecture.onclick = () => jouer(!joue);
addEventListener("keydown", e => { if (e.code === "Space" && !e.target.closest("button")) { e.preventDefault(); jouer(!joue); } });
svg.addEventListener("click", e => { const x = e.target.closest(".tuile,.acteur,.robot"); if (x) clics.push({ e: piece(x.classList.contains("robot") ? x : icone(x)), t: performance.now() }); });
function boucle(n) {
  const dt = Math.min(.1, (n - avant) / 1000); avant = n;
  if (joue) t = (t + dt * RYTHME) % fin;
  if (joue || clics.length || sale) { sale = clics.length > 0; rendre(t, n); }
  requestAnimationFrame(boucle);
}
let sale = true;
window.planche = { fin, rythme: RYTHME, chapitres, voir(x) { jouer(false); t = x; rendre(x); } };
/* Mouvement réduit demandé au système : la planche reste fixe, la lecture se lance à la demande */
jouer(!matchMedia("(prefers-reduced-motion: reduce)").matches);
rendre(0);
requestAnimationFrame(boucle);
})();
