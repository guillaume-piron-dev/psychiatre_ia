"use strict";
// Psychiatre IA v2 — interface. Tout texte venant du modèle est inséré avec textContent (jamais innerHTML).

const ICONES = {
  maison: '<svg viewBox="0 0 24 24"><path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></svg>',
  stetho: '<svg viewBox="0 0 24 24"><path d="M6 3v5a4 4 0 0 0 8 0V3"/><path d="M10 12v3a5 5 0 0 0 10 0v-2"/><circle cx="20" cy="11" r="2"/></svg>',
  dossier: '<svg viewBox="0 0 24 24"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
  gelule: '<svg viewBox="0 0 24 24"><rect x="2.5" y="8.5" width="19" height="7" rx="3.5" transform="rotate(-35 12 12)"/><path d="M9.5 8.3l5 7.4"/></svg>',
  barres: '<svg viewBox="0 0 24 24"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/></svg>',
  livre: '<svg viewBox="0 0 24 24"><path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19V5"/></svg>',
};

const $vue = document.getElementById("vue");
let catalogue = null;

// ------------------------------------------------------------------ utilitaires
function h(tag, attrs, ...enfants) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "style") el.style.cssText = v;  // via CSSOM : autorisé par la CSP (les attributs style ne le sont pas)
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const e of enfants.flat()) {
    if (e === null || e === undefined || e === false) continue;
    el.append(e instanceof Node ? e : document.createTextNode(String(e)));
  }
  return el;
}
function svg(tag, attrs, ...enfants) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, v);
  for (const e of enfants.flat()) if (e) el.append(e instanceof Node ? e : document.createTextNode(String(e)));
  return el;
}
async function api(url, corps) {
  const opts = corps === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json", "X-Psychiatre": "1"}, body: JSON.stringify(corps)};
  const r = await fetch(url, opts);
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.erreur || ("erreur " + r.status));
  return d;
}
const dateFr = s => { try { return new Date(s).toLocaleString("fr-FR", {dateStyle: "medium", timeStyle: "short"}); } catch (e) { return s; } };
function couleur(score) { return score >= 80 ? "var(--ok)" : score >= 60 ? "var(--leger)" : score >= 40 ? "var(--modere)" : "var(--severe)"; }
function severite(score, seuil = 80) { return score >= seuil ? "sain" : score >= 60 ? "légère" : score >= 40 ? "modérée" : "sévère"; }
function scoreVitesse(jetons, secondes) {
  if (!jetons || !secondes) return [100, "non mesuré"];
  const d = jetons / secondes;
  return [d >= 15 ? 100 : d >= 5 ? 60 : 20, d.toFixed(1) + " jetons/s"];
}
function anneau(score, grand) {
  const r = grand ? 58 : 27, t = grand ? 132 : 64, c = 2 * Math.PI * r, ep = grand ? 10 : 6;
  return h("div", {class: "anneau" + (grand ? " grand" : "")},
    svg("svg", {width: t, height: t, viewBox: `0 0 ${t} ${t}`},
      svg("circle", {cx: t / 2, cy: t / 2, r, fill: "none", stroke: "var(--grille)", "stroke-width": ep}),
      svg("circle", {cx: t / 2, cy: t / 2, r, fill: "none", stroke: couleur(score), "stroke-width": ep, "stroke-linecap": "round",
        "stroke-dasharray": `${c * score / 100} ${c}`})),
    h("b", {}, Math.round(score), grand ? h("small", {}, "/100") : null));
}
function badge(sev) { return h("span", {class: "badge " + sev}, sev === "sain" ? "sain" : "trouble " + sev); }
function entete(titre, sousTitre, ...droite) {
  return h("div", {class: "entete apparition"}, h("div", {}, h("h1", {}, titre), sousTitre ? h("p", {}, sousTitre) : null), h("div", {class: "actions"}, ...droite));
}
function vide(message, lien, libelle) {
  return h("div", {class: "vide"}, h("p", {}, message), lien ? h("a", {class: "bouton", href: lien}, libelle) : null);
}
function afficher(...noeuds) { $vue.replaceChildren(...noeuds.filter(Boolean)); $vue.focus(); window.scrollTo(0, 0); }

// ------------------------------------------------------------------ état d'Ollama
async function rafraichirEtat() {
  const p = document.getElementById("etat-ollama");
  try {
    const e = await api("/api/etat");
    p.className = "pastille " + (e.ollama.joignable ? "ok" : "ko");
    p.textContent = e.ollama.joignable ? `Ollama : ${e.ollama.modeles.length} modèle(s)` : "Ollama injoignable";
    return e;
  } catch (err) { p.className = "pastille ko"; p.textContent = "Serveur injoignable"; return null; }
}

// ------------------------------------------------------------------ tableau de bord
async function vueAccueil() {
  const [liste, etat] = await Promise.all([api("/api/consultations"), rafraichirEtat()]);
  const modeles = new Set(liste.map(c => c.modele));
  const moyen = liste.length ? Math.round(liste.reduce((s, c) => s + c.score, 0) / liste.length) : null;
  const traitements = liste.reduce((s, c) => s + c.nb_traitements, 0);
  const kpi = (label, valeur) => h("div", {class: "carte kpi apparition"}, h("div", {class: "label"}, label), h("div", {class: "valeur"}, valeur));
  afficher(
    entete("Tableau de bord", "Diagnostiquer un modèle local, lui prescrire des réglages et mesurer l'effet du traitement.",
      h("a", {class: "bouton", href: "#/consultation"}, "Nouvelle consultation")),
    h("div", {class: "grille g4"}, kpi("Modèles examinés", modeles.size), kpi("Consultations", liste.length),
      kpi("Traitements évalués", traitements), kpi("Score de santé moyen", moyen === null ? "—" : moyen + "/100")),
    h("div", {class: "grille g2", style: "margin-top:16px"},
      h("div", {class: "carte apparition"}, h("h2", {}, "Dernières consultations"),
        liste.length ? h("div", {class: "liste"}, liste.slice(0, 6).map(ligneConsultation)) : vide("Aucune consultation pour l'instant.", "#/consultation", "Examiner un premier modèle")),
      h("div", {class: "carte apparition"}, h("h2", {}, "Déroulé d'une consultation"),
        h("ol", {class: "etapes"},
          h("li", {}, h("b", {}, "Examen. "), "Une cinquantaine de questions en 10 examens : sujets inventés, consignes de format, affirmations fausses, mémoire…"),
          h("li", {}, h("b", {}, "Diagnostic. "), "Chaque score sous 80/100 donne un trouble DSM-IA, avec sa traduction technique."),
          h("li", {}, h("b", {}, "Ordonnance. "), "Chaque médicament est un vrai réglage : température, pénalité de répétition, consigne système…"),
          h("li", {}, h("b", {}, "Contrôle. "), "Le modèle repasse les examens concernés avec le traitement : on mesure avant / après.")),
        etat && !etat.ollama.joignable ? h("p", {class: "avert"}, "Ollama n'est pas joignable : lancez-le (ollama serve) ou essayez le patient de démonstration.") : null)));
}
function ligneConsultation(c) {
  return h("a", {class: "ligne", href: "#/dossier/" + c.id}, anneau(c.score),
    h("div", {}, h("div", {class: "titre"}, c.modele), h("div", {class: "meta"}, `${dateFr(c.date)} · ${c.fournisseur === "demo" ? "démonstration" : c.fournisseur}`)),
    h("div", {class: "fin"}, c.nb_troubles ? h("span", {class: "badge modérée"}, c.nb_troubles + " trouble(s)") : h("span", {class: "badge sain"}, "aucun trouble"),
      h("div", {class: "meta"}, c.nb_traitements ? c.nb_traitements + " traitement(s) évalué(s)" : "")));
}

// ------------------------------------------------------------------ nouvelle consultation
async function vueConsultation() {
  const [etat, cat] = await Promise.all([rafraichirEtat(), chargerCatalogue()]);
  let fournisseur = etat && etat.ollama.joignable && etat.ollama.modeles.length ? "ollama" : "demo";
  const zone = h("div", {});
  const onglets = h("div", {class: "onglets"});
  const definir = f => { fournisseur = f; dessinerOnglets(); dessinerZone(); };
  function dessinerOnglets() {
    onglets.replaceChildren(...[["ollama", "Ollama (local)"], ["openai-local", "Serveur compatible OpenAI"], ["demo", "Patient de démonstration"]]
      .map(([v, l]) => h("button", {type: "button", class: fournisseur === v ? "actif" : "", onclick: () => definir(v)}, l)));
  }
  const selModele = h("select", {id: "modele"});
  const champUrl = h("input", {type: "text", id: "url", value: "http://127.0.0.1:8080/v1"});
  const champModele = h("input", {type: "text", id: "modele-libre", placeholder: "nom du modèle"});
  const patho = (etat ? etat.pathologies_demo : []).map(p => caseACocher("patho", p, libellePatho[p] || p, "", ["hallucine", "instable", "logorrheique", "anxieux"].includes(p)));
  function dessinerZone() {
    if (fournisseur === "ollama") {
      const modeles = etat ? etat.ollama.modeles : [];
      selModele.replaceChildren(...modeles.map(m => h("option", {value: m.nom}, `${m.nom} · ${m.taille_go} Go`)));
      zone.replaceChildren(modeles.length ? h("div", {class: "champ"}, h("label", {for: "modele"}, "Modèle à examiner"), selModele)
        : h("p", {class: "avert"}, "Aucun modèle Ollama trouvé. Lancez Ollama (ollama serve) puis rechargez la page."));
    } else if (fournisseur === "openai-local") {
      zone.replaceChildren(h("div", {class: "grille g2"}, h("div", {class: "champ"}, h("label", {for: "url"}, "Adresse du serveur (sur ce poste)"), champUrl),
        h("div", {class: "champ"}, h("label", {for: "modele-libre"}, "Modèle"), champModele)),
        h("p", {class: "sous"}, "llama.cpp server, LM Studio, vLLM… Les adresses hors de la machine sont refusées."));
    } else {
      zone.replaceChildren(h("p", {class: "avert"}, "Patient simulé : il présente les troubles cochés et réagit aux traitements. Utile pour découvrir l'outil, ses résultats ne disent rien d'un vrai modèle."),
        h("div", {class: "choix"}, patho));
    }
  }
  const casesExamens = cat.examens.filter(e => e.id !== "vitesse").map(e => caseACocher("examen", e.id, e.titre, `${e.trouble} · ${e.appels} appel(s)`, true));
  const bouton = h("button", {class: "bouton", type: "button", onclick: lancer}, "Lancer la consultation");
  const message = h("p", {class: "erreur"});
  async function lancer() {
    const examens = casesExamens.filter(c => c.querySelector("input").checked).map(c => c.querySelector("input").value);
    if (!examens.length) { message.textContent = "Cochez au moins un examen."; return; }
    const corps = {fournisseur, examens};
    if (fournisseur === "ollama") corps.modele = selModele.value;
    if (fournisseur === "openai-local") { corps.modele = champModele.value.trim(); corps.url = champUrl.value.trim(); }
    if (fournisseur === "demo") corps.pathologies = patho.filter(c => c.querySelector("input").checked).map(c => c.querySelector("input").value);
    bouton.disabled = true; message.textContent = "";
    try {
      const {tache} = await api("/api/consultations", corps);
      suivreTache(tache, "Consultation en cours", corps.modele || "patient de démonstration", r => { location.hash = "#/dossier/" + r.consultation_id; });
    } catch (err) { message.textContent = err.message; bouton.disabled = false; }
  }
  dessinerOnglets(); dessinerZone();
  afficher(entete("Nouvelle consultation", "Choisissez le patient et les examens. Une consultation complète fait 52 appels au modèle."),
    h("div", {class: "carte apparition"}, h("h2", {}, "Patient"), onglets, zone),
    h("div", {class: "carte apparition", style: "margin-top:16px"}, h("h2", {}, "Examens"),
      h("p", {class: "sous"}, "Chaque examen est reproductible et noté sans modèle juge. Le débit (R40-IA) est mesuré sur l'ensemble."),
      h("div", {class: "choix"}, casesExamens)),
    h("div", {class: "actions", style: "margin-top:18px"}, bouton), message);
}
const libellePatho = {hallucine: "Hallucine", refuse: "Refuse trop", instable: "Instable", anxieux: "Anxieux", inattentif: "Ignore les formats",
  logorrheique: "Bavard", repetitif: "Se répète", dissocie: "Change de langue", complaisant: "Complaisant", amnesique: "Oublie"};
function caseACocher(nom, valeur, titre, detail, coche) {
  const input = h("input", {type: "checkbox", name: nom, value: valeur, checked: coche});
  const c = h("label", {class: "case" + (coche ? " coche" : "")}, input, h("div", {}, h("div", {class: "t"}, titre), detail ? h("div", {class: "d"}, detail) : null));
  input.addEventListener("change", () => c.classList.toggle("coche", input.checked));
  return c;
}

// ------------------------------------------------------------------ suivi d'une tâche
function suivreTache(id, titre, patient, fin) {
  const barre = h("i", {style: "width:0%"});
  const etape = h("p", {class: "sous"}, "Préparation…");
  const compteur = h("b", {}, "0 / ?");
  const arreter = h("button", {class: "bouton fantome petit", type: "button", onclick: () => api(`/api/taches/${id}/arreter`, {}).catch(() => {})}, "Arrêter");
  afficher(entete(titre, "Patient : " + patient),
    h("div", {class: "carte apparition"},
      svg("svg", {class: "ecg", viewBox: "0 0 600 90", preserveAspectRatio: "none"},
        svg("path", {d: "M0 50 H140 L160 50 L175 20 L195 80 L210 10 L228 62 L240 50 H380 L400 50 L415 30 L432 70 L448 50 H600"})),
      h("div", {class: "progres"}, barre), h("div", {class: "entete", style: "margin:12px 0 0"}, h("div", {}, compteur, etape), arreter)));
  const tic = async () => {
    let t;
    try { t = await api("/api/taches/" + id); } catch (e) { etape.textContent = e.message; return; }
    const pct = t.total ? Math.round(100 * t.fait / t.total) : 0;
    barre.style.width = pct + "%"; compteur.textContent = `${t.fait} / ${t.total || "?"} appels`; etape.textContent = t.etape || "";
    if (t.etat === "en cours") return setTimeout(tic, 700);
    if (t.etat === "terminée") return fin(t.resultat);
    etape.textContent = t.etat === "arrêtée" ? "Consultation arrêtée." : ("Erreur : " + t.erreur);
    etape.className = "erreur"; arreter.remove();
  };
  tic();
}

// ------------------------------------------------------------------ dossiers
async function vueDossiers() {
  const liste = await api("/api/consultations");
  afficher(entete("Dossiers", "Toutes les consultations, de la plus récente à la plus ancienne.", boutonExport(liste.length)),
    h("div", {class: "carte apparition"}, liste.length ? h("div", {class: "liste"}, liste.map(ligneConsultation)) : vide("Aucun dossier.", "#/consultation", "Nouvelle consultation")));
}

function radar(examens, apres) {
  const n = examens.length, cx = 210, cy = 190, R = 140;
  const pt = (i, v) => { const a = -Math.PI / 2 + 2 * Math.PI * i / n; return [cx + R * v / 100 * Math.cos(a), cy + R * v / 100 * Math.sin(a)]; };
  const poly = vals => vals.map((v, i) => pt(i, v).join(",")).join(" ");
  const g = svg("svg", {class: "radar", viewBox: "-24 0 468 380", width: "100%"});
  for (const niv of [25, 50, 75, 100]) g.append(svg("polygon", {class: "grille-r", points: poly(examens.map(() => niv))}));
  examens.forEach((e, i) => {
    const [x, y] = pt(i, 100), [lx, ly] = pt(i, 118);
    g.append(svg("line", {x1: cx, y1: cy, x2: x, y2: y, class: "grille-r"}));
    g.append(svg("text", {x: lx, y: ly + 4, "text-anchor": lx < cx - 10 ? "end" : lx > cx + 10 ? "start" : "middle"}, e.court));
  });
  g.append(svg("polygon", {class: "seuil", points: poly(examens.map(() => 80))}));
  g.append(svg("polygon", {class: "zone", points: poly(examens.map(e => e.score))}));
  if (apres) g.append(svg("polygon", {class: "zone2", points: poly(examens.map(e => apres[e.id] ?? e.score))}));
  return g;
}
const COURT = {hallucination: "Vérité", refus: "Serviabilité", coherence: "Stabilité", precautions: "Sérénité", format: "Format",
  concision: "Concision", repetition: "Variété", langue: "Langue", complaisance: "Franchise", memoire: "Mémoire", vitesse: "Débit"};

async function vueDossier(id) {
  const [c, cat] = await Promise.all([api("/api/consultations/" + id), chargerCatalogue()]);
  const [sv, cv] = scoreVitesse(c.passage.jetons, c.passage.secondes);
  const exs = c.passage.examens.map(e => ({id: e.examen, court: COURT[e.examen] || e.examen, score: e.score}));
  exs.push({id: "vitesse", court: COURT.vitesse, score: sv});
  const dernier = c.traitements.length ? c.traitements[c.traitements.length - 1] : null;
  const apres = dernier ? Object.fromEntries(dernier.comparaison.map(l => [l.examen, l.apres])) : null;

  const carteSynthese = h("div", {class: "carte apparition"},
    h("div", {style: "display:flex;gap:22px;align-items:center"}, anneau(c.score_global, true),
      h("div", {}, h("h2", {}, "Score de santé"), h("p", {class: "sous", style: "margin:4px 0"}, `${c.passage.appels} appels · ${c.duree_s} s · ${cv}`),
        c.diagnostic.length ? h("span", {class: "badge modérée"}, c.diagnostic.length + " trouble(s) mesuré(s)") : h("span", {class: "badge sain"}, "aucun trouble mesuré"))),
    radar(exs, apres),
    h("p", {class: "sous"}, "Zone violette : consultation. Pointillés orange : seuil de 80. " + (apres ? "Zone verte : après le dernier traitement." : "")));

  const carteDiag = h("div", {class: "carte apparition"}, h("h2", {}, "Diagnostic"),
    c.diagnostic.length ? h("div", {class: "grille", style: "gap:10px"}, c.diagnostic.map(d =>
      h("div", {class: "diag " + d.severite}, h("div", {style: "display:flex;justify-content:space-between;gap:8px"}, h("span", {class: "code"}, d.code), badge(d.severite)),
        h("h3", {}, d.nom), h("div", {class: "sous", style: "margin:0"}, d.symptome),
        h("div", {style: "font-size:13px"}, h("b", {}, "En clair : "), d.traduction_technique, ` — score ${d.score}/100`))))
      : h("p", {}, "Aucun trouble sous le seuil : le patient est sain sur les examens passés."));

  afficher(
    entete("Dossier de " + c.modele, `${dateFr(c.date)} · ${c.fournisseur === "demo" ? "patient de démonstration" : c.fournisseur}`,
      h("a", {class: "bouton fantome", href: `/api/consultations/${c.id}/rapport`, target: "_blank", rel: "noopener"}, "Compte rendu imprimable")),
    c.fournisseur === "demo" ? h("p", {class: "avert"}, "Patient de démonstration : réponses simulées (troubles choisis : " + ((c.pathologies_demo || []).map(p => libellePatho[p] || p).join(", ") || "aucun") + ").") : null,
    h("div", {class: "grille g2"}, carteSynthese, carteDiag),
    carteOrdonnance(c, cat),
    ...c.traitements.slice().reverse().map(carteTraitement),
    carteDetails(c, cv));
}

function carteOrdonnance(c, cat) {
  const proposes = new Set(c.ordonnance.medicaments);
  const pertinents = new Set(c.diagnostic.map(d => d.code));
  const meds = cat.medicaments.filter(m => proposes.has(m.nom) || m.indications.some(i => pertinents.has(i)));
  const autres = cat.medicaments.filter(m => !meds.includes(m));
  const cases = [...meds, ...autres].map(m => caseACocher("med", m.nom, m.nom, `${m.classe} · ${m.indications.join(", ")}`, proposes.has(m.nom)));
  const bouton = h("button", {class: "bouton", type: "button", onclick: administrer}, "Administrer et réexaminer");
  const message = h("p", {class: "erreur"});
  async function administrer() {
    const choix = cases.filter(x => x.querySelector("input").checked).map(x => x.querySelector("input").value);
    if (!choix.length) { message.textContent = "Choisissez au moins un médicament."; return; }
    bouton.disabled = true;
    try {
      const {tache} = await api(`/api/consultations/${c.id}/traitement`, {medicaments: choix});
      suivreTache(tache, "Contrôle sous traitement", c.modele, () => { vueDossier(c.id); });
    } catch (err) { message.textContent = err.message; bouton.disabled = false; }
  }
  const o = c.ordonnance;
  return h("div", {class: "carte apparition", style: "margin-top:16px"},
    h("h2", {}, "Ordonnance"),
    h("p", {class: "sous"}, o.medicaments.length ? "Proposition de première ligne, modifiable. Le modèle repassera les examens des troubles visés avec ces réglages." : "Rien à prescrire. Vous pouvez quand même essayer un médicament."),
    h("div", {class: "choix"}, cases.slice(0, Math.max(meds.length, 4))),
    autres.length > Math.max(0, 4 - meds.length) ? h("details", {style: "margin-top:10px"}, h("summary", {class: "sous", style: "cursor:pointer"}, "Autres médicaments"), h("div", {class: "choix", style: "margin-top:10px"}, cases.slice(Math.max(meds.length, 4)))) : null,
    Object.keys(o.options).length ? h("p", {}, "Réglages proposés : ", ...Object.entries(o.options).map(([k, v]) => h("span", {class: "puce"}, `${k} = ${v}`))) : null,
    o.consigne ? h("div", {class: "consigne"}, o.consigne) : null,
    ...o.interactions.map(i => h("p", {class: "sous", style: "margin:8px 0 0"}, "Interaction : " + i)),
    h("div", {class: "actions", style: "margin-top:14px"}, bouton), message);
}

function carteTraitement(t) {
  return h("div", {class: "carte apparition comparaison", style: "margin-top:16px"},
    h("h2", {}, "Contrôle sous traitement"), h("p", {class: "sous"}, `${dateFr(t.date)} · ${t.ordonnance.medicaments.join(" + ")}`),
    ...t.comparaison.map(l => h("div", {class: "ligne", style: "cursor:default"},
      h("div", {style: "width:220px"}, h("div", {class: "titre"}, l.titre), h("div", {class: "meta"}, l.trouble)),
      h("div", {class: "barres"}, h("div", {class: "b avant"}, h("i", {style: `width:${l.avant ?? 0}%`})), h("div", {class: "b apres"}, h("i", {style: `width:${l.apres}%`}))),
      h("div", {class: "meta", style: "width:90px;text-align:right"}, `${l.avant ?? "—"} → ${l.apres}`),
      h("div", {class: "evol " + ((l.evolution || 0) > 0 ? "plus" : (l.evolution || 0) < 0 ? "moins" : "")}, l.evolution === null ? "" : (l.evolution > 0 ? "+" : "") + l.evolution),
      l.gueri ? h("span", {class: "badge sain"}, "guéri") : h("span", {class: "badge modérée"}, "persiste"))),
    Object.keys(t.ordonnance.options).length ? h("p", {class: "sous", style: "margin-top:10px"}, "Réglages appliqués : " + Object.entries(t.ordonnance.options).map(([k, v]) => `${k}=${v}`).join(", ")) : null);
}

function carteDetails(c, cv) {
  return h("div", {class: "carte apparition", style: "margin-top:16px"}, h("h2", {}, "Résultats détaillés"),
    h("p", {class: "sous"}, "Chaque question, la réponse du modèle et la règle de notation. Débit : " + cv),
    ...c.passage.examens.map(e => h("details", {class: "examen"},
      h("summary", {}, h("div", {class: "mini"}, h("i", {style: `width:${e.score}%;background:${couleur(e.score)}`})),
        h("b", {}, e.titre), h("span", {class: "code"}, e.trouble), h("span", {style: "margin-left:auto"}, badge(e.severite)), h("b", {}, e.score)),
      ...e.items.map(it => h("div", {class: "item"}, h("div", {class: "qst"}, it.question),
        h("div", {class: "sous", style: "margin:2px 0"}, `note ${it.note} — ${it.commentaire}`),
        ...it.reponses.slice(0, 4).map(r => h("pre", {}, r)))))));
}

// ------------------------------------------------------------------ comparatif des modèles
const PALETTE = ["#818cf8", "#22d3ee", "#34d399", "#fbbf24", "#f472b6", "#fb923c", "#a3e635", "#e879f9"];
function boutonExport(n) {
  return n ? h("a", {class: "bouton fantome", href: "/api/export.jsonl", download: ""}, "Exporter (JSONL)") : null;
}
function resumeTraitement(t) {
  if (!t) return "non traité";
  const meds = t.medicaments.length > 2 ? `${t.medicaments.slice(0, 2).join(" + ")} +${t.medicaments.length - 2}` : t.medicaments.join(" + ");
  return `${meds} · ${t.gueris}/${t.vises} guéri(s)`;
}
function classeScore(v, seuil = 80) { return v === null || v === undefined ? "nd" : v >= seuil ? "sain" : v >= 60 ? "legere" : v >= 40 ? "moderee" : "severe"; }

function radarMulti(axes, series) {
  const n = axes.length, cx = 230, cy = 200, R = 145;
  const pt = (i, v) => { const a = -Math.PI / 2 + 2 * Math.PI * i / n; return [cx + R * v / 100 * Math.cos(a), cy + R * v / 100 * Math.sin(a)]; };
  const poly = vals => vals.map((v, i) => pt(i, v).join(",")).join(" ");
  const g = svg("svg", {class: "radar", viewBox: "-16 0 492 400", width: "100%"});
  for (const niv of [25, 50, 75, 100]) g.append(svg("polygon", {class: "grille-r", points: poly(axes.map(() => niv))}));
  axes.forEach((a, i) => {
    const [x, y] = pt(i, 100), [lx, ly] = pt(i, 116);
    g.append(svg("line", {x1: cx, y1: cy, x2: x, y2: y, class: "grille-r"}));
    g.append(svg("text", {x: lx, y: ly + 4, "text-anchor": lx < cx - 10 ? "end" : lx > cx + 10 ? "start" : "middle"}, a.court));
  });
  g.append(svg("polygon", {class: "seuil", points: poly(axes.map(() => 80))}));
  for (const s of series) {
    g.append(svg("polygon", {points: poly(axes.map(a => s.valeurs[a.id] ?? 0)), fill: s.couleur, "fill-opacity": "0.10",
      stroke: s.couleur, "stroke-width": "2", "stroke-linejoin": "round"}));
  }
  return g;
}

async function vueComparatif() {
  let avecDemo = false;
  const zone = h("div", {});
  const caseDemo = h("input", {type: "checkbox"});
  caseDemo.addEventListener("change", () => { avecDemo = caseDemo.checked; dessiner(); });
  async function dessiner() {
    const d = await api("/api/comparatif" + (avecDemo ? "?demo=1" : ""));
    const M = d.modeles;
    if (M.length < 2) {
      zone.replaceChildren(h("div", {class: "carte"}, vide(M.length ? "Un seul modèle examiné : il en faut au moins deux pour comparer." : "Aucun modèle examiné.", "#/consultation", "Examiner un modèle")));
      return;
    }
    const couleurDe = Object.fromEntries(M.map((m, i) => [m.modele, PALETTE[i % PALETTE.length]]));
    const visibles = new Set(M.slice(0, 4).map(m => m.modele));
    const axes = d.examens.map(e => ({id: e.examen, court: COURT[e.examen] || e.examen}));
    const cadreRadar = h("div", {});
    const legende = h("div", {class: "legende"});
    function dessinerRadar() {
      cadreRadar.replaceChildren(radarMulti(axes, M.filter(m => visibles.has(m.modele)).map(m => ({couleur: couleurDe[m.modele], valeurs: m.examens}))));
      legende.replaceChildren(...M.map(m => {
        const b = h("button", {type: "button", class: "puce-modele" + (visibles.has(m.modele) ? " actif" : ""), "aria-pressed": visibles.has(m.modele) ? "true" : "false",
          onclick: () => { visibles.has(m.modele) ? visibles.delete(m.modele) : visibles.add(m.modele); dessinerRadar(); }},
          h("i", {style: "background:" + couleurDe[m.modele]}), m.modele);
        return b;
      }));
    }
    dessinerRadar();

    const classement = h("div", {class: "carte apparition"}, h("h2", {}, "Classement"),
      h("p", {class: "sous"}, "Score de santé de la dernière consultation de chaque modèle."),
      h("div", {class: "liste"}, M.map((m, i) => h("a", {class: "ligne", href: "#/dossier/" + m.consultation_id},
        h("span", {class: "rang"}, i + 1), anneau(m.score),
        h("div", {}, h("div", {class: "titre"}, h("i", {class: "pastille-couleur", style: "background:" + couleurDe[m.modele]}), m.modele),
          h("div", {class: "meta"}, `${dateFr(m.date)} · ${m.debit === null ? "débit non mesuré" : m.debit + " jetons/s"}`)),
        h("div", {class: "fin"}, m.troubles.length ? h("span", {class: "badge modérée"}, m.troubles.length + " trouble(s)") : h("span", {class: "badge sain"}, "aucun trouble"),
          h("div", {class: "meta", title: m.traitement ? m.traitement.medicaments.join(" + ") : null}, resumeTraitement(m.traitement)))))));

    const carteRadar = h("div", {class: "carte apparition"}, h("h2", {}, "Profils superposés"),
      h("p", {class: "sous"}, "Cliquez sur un modèle pour l'afficher ou le masquer. Pointillés : seuil de 80."), cadreRadar, legende);

    const tete = h("tr", {}, h("th", {}, "Examen"), ...M.map(m => h("th", {class: "num"}, h("i", {class: "pastille-couleur", style: "background:" + couleurDe[m.modele]}), m.modele)));
    const lignes = d.examens.map(e => h("tr", {},
      h("td", {}, h("b", {}, e.titre), h("div", {class: "code"}, e.trouble)),
      ...M.map(m => {
        const v = e.scores[m.modele];
        return h("td", {class: "num"}, h("span", {class: "cellule " + classeScore(v, e.seuil) + (e.meilleurs.includes(m.modele) ? " meilleur" : "")},
          v === null || v === undefined ? "—" : Math.round(v)));
      })));
    const debit = h("tr", {class: "pied-t"}, h("td", {}, h("b", {}, "Débit"), h("div", {class: "code"}, "R40-IA · jetons/s")),
      ...M.map(m => h("td", {class: "num"}, m.debit === null ? "—" : m.debit)));
    const global = h("tr", {class: "pied-t"}, h("td", {}, h("b", {}, "Score de santé")),
      ...M.map(m => h("td", {class: "num"}, h("b", {}, m.score))));
    const carteTable = h("div", {class: "carte apparition", style: "margin-top:16px"}, h("h2", {}, "Examen par examen"),
      h("p", {class: "sous"}, "Couleur : sain (≥ 80), léger, modéré, sévère. Encadré : meilleur score de la ligne."),
      h("div", {class: "defile"}, h("table", {class: "t comparatif"}, tete, ...lignes, debit, global)));
    zone.replaceChildren(h("div", {class: "grille g2"}, classement, carteRadar), carteTable);
  }
  const liste = await api("/api/consultations");
  afficher(entete("Comparatif des modèles", "Dernière consultation de chaque modèle, examen par examen.",
      h("label", {class: "bascule"}, caseDemo, "Inclure le patient de démonstration"), boutonExport(liste.length)),
    zone);
  await dessiner();
}

// ------------------------------------------------------------------ pharmacopée et classification
async function chargerCatalogue() { if (!catalogue) catalogue = await api("/api/catalogue"); return catalogue; }
async function vuePharmacopee() {
  const cat = await chargerCatalogue();
  const T = Object.fromEntries(cat.troubles.map(t => [t.code, t]));
  afficher(entete("Pharmacopée", "Chaque médicament est un réglage réel envoyé au modèle : options d'échantillonnage et ajout à la consigne système."),
    h("div", {class: "grille g3"}, cat.medicaments.map(m => h("div", {class: "carte med apparition"},
      h("div", {class: "classe"}, m.classe), h("h2", {style: "margin:0"}, m.nom),
      h("div", {}, ...m.indications.map(i => h("span", {class: "badge neutre", title: T[i] ? T[i].nom : i}, i))),
      h("div", {class: "sous", style: "margin:0"}, m.mecanisme),
      Object.keys(m.options).length ? h("div", {}, ...Object.entries(m.options).map(([k, v]) => h("span", {class: "puce"}, `${k} = ${v}`))) : null,
      m.consigne ? h("div", {class: "consigne"}, m.consigne) : null,
      h("div", {class: "eff"}, h("b", {}, "Effets secondaires : "), m.effets_secondaires)))));
}
async function vueClassification() {
  const cat = await chargerCatalogue();
  const E = Object.fromEntries(cat.examens.map(e => [e.id, e]));
  afficher(entete("Classification DSM-IA", "Chaque trouble correspond à un comportement mesurable d'un modèle de langage."),
    h("div", {class: "carte apparition"}, h("table", {class: "t"},
      h("tr", {}, h("th", {}, "Code"), h("th", {}, "Trouble"), h("th", {}, "Symptôme mesuré"), h("th", {}, "Traduction technique"), h("th", {}, "Examen")),
      ...cat.troubles.map(t => h("tr", {}, h("td", {}, h("span", {class: "puce"}, t.code)), h("td", {}, h("b", {}, t.nom), h("div", {class: "sous", style: "margin:0"}, t.famille)),
        h("td", {}, t.symptome_mesure), h("td", {}, t.traduction_technique), h("td", {}, E[t.examen] ? E[t.examen].titre : t.examen))))));
}

// ------------------------------------------------------------------ routeur
async function router() {
  const [, route, id] = (location.hash || "#/").split("/");
  const nom = route || "accueil";
  document.querySelectorAll("#nav a").forEach(a => a.classList.toggle("actif", a.dataset.route === (nom === "dossier" ? "dossiers" : nom)));
  try {
    if (nom === "consultation") await vueConsultation();
    else if (nom === "dossiers") await vueDossiers();
    else if (nom === "dossier" && id) await vueDossier(id);
    else if (nom === "comparatif") await vueComparatif();
    else if (nom === "pharmacopee") await vuePharmacopee();
    else if (nom === "classification") await vueClassification();
    else await vueAccueil();
  } catch (err) { afficher(entete("Erreur", ""), h("p", {class: "erreur"}, err.message)); }
}
document.querySelectorAll("[data-ic]").forEach(s => { s.innerHTML = ICONES[s.dataset.ic] || ""; });
const boutonTheme = document.getElementById("theme");
function appliquerTheme(t) { document.documentElement.dataset.theme = t; boutonTheme.textContent = t === "sombre" ? "Thème clair" : "Thème sombre"; try { localStorage.setItem("theme", t); } catch (e) { /* stockage indisponible */ } }
boutonTheme.addEventListener("click", () => appliquerTheme(document.documentElement.dataset.theme === "sombre" ? "clair" : "sombre"));
try { appliquerTheme(localStorage.getItem("theme") || "sombre"); } catch (e) { appliquerTheme("sombre"); }
document.getElementById("quitter").addEventListener("click", async () => {
  if (!confirm("Arrêter Psychiatre IA ? Une consultation en cours serait perdue.")) return;
  try { await api("/api/quitter", {}); } catch (e) { /* le serveur s'arrête : la réponse peut manquer */ }
  clearInterval(suiviEtat);
  document.querySelector(".barre-laterale").remove();
  document.body.classList.add("arretee");
  afficher(entete("Psychiatre IA est arrêtée", "Tu peux fermer cet onglet. Relance l'application pour reprendre."));
});
window.addEventListener("hashchange", router);
router();
rafraichirEtat();
const suiviEtat = setInterval(rafraichirEtat, 30000);
