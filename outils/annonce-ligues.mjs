// Affiches Discord des ligues partenaires (WCNL et GTA), lancé avec les autres annonces
// (.github/workflows/annonce-course.yml). Pour chaque ligue dont le webhook est enregistré dans les secrets GitHub
// (DISCORD_WEBHOOK_WCNL, DISCORD_WEBHOOK_GTA) :
//   - podium de chaque manche dès la fin de la course (résultats envoyés, manche « Courue » ou plus) ;
//   - top 3 du championnat après chaque manche officielle ;
//   - annonce de chaque nouvelle news de la ligue (articles du site marqués data-ligue) avec son lien ;
//   - affiche « jour de course » 3 heures avant le départ de chaque manche (heure de Paris du CALENDRIER,
//     18h sans heure), avec la voiture de profil d'un pilote de la ligue tirée au hasard (mcAfficheJourCourse).
// Version anglaise : si le webhook anglais de la ligue est enregistré (DISCORD_WEBHOOK_GTA_EN, DISCORD_WEBHOOK_WCNL_EN),
// chaque affiche et chaque annonce part aussi en anglais dans ce salon (affiche rendue avec window.MC_AFF_EN = true).
// Clés « en|… » dans l'état. Au premier passage du webhook anglais, l'existant est noté sans rien poster, sauf l'affiche
// du jour de course encore dans sa fenêtre (avant le départ).
// Les affiches sont rendues par le site (mcAffichePodium, mcAfficheClassement) puis photographiées.
// Au premier passage d'une ligue, tout ce qui existe déjà est noté sans rien poster.
// Courses test : jamais publiées automatiquement. Lancement à la main (input « affiches_tests ») pour publier
// une fois chacune les affiches des courses test d'une ligue, après validation des aperçus par Alexis.
import { chromium } from 'playwright';
import fs from 'node:fs';

const SITE = process.env.SITE_URL || 'https://meatball-mc.fr/';
const ETAT = process.argv[2] || 'ligues.json';
const TESTS = ['wcnl', 'gta'].includes(process.env.AFFICHES_TESTS) ? process.env.AFFICHES_TESTS : '';
const LIGUES = [
  { lg: 'wcnl', nom: 'WCNL', webhook: process.env.DISCORD_WEBHOOK_WCNL, webhookEn: process.env.DISCORD_WEBHOOK_WCNL_EN,
    csv: 'https://docs.google.com/spreadsheets/d/e/2PACX-1vTE32l-uN703CE_goz-p-3EDiVTf7qqoL9dLbtCFYagBPPvuDSP2aAhP8T8xL6nEYCxoYn3_U1Pwdoe/pub?gid=900100&single=true&output=csv' },
  { lg: 'gta', nom: 'GTA', webhook: process.env.DISCORD_WEBHOOK_GTA, webhookEn: process.env.DISCORD_WEBHOOK_GTA_EN,
    csv: 'https://docs.google.com/spreadsheets/d/e/2PACX-1vR8tVpGFti6TRshf4TQP98JAz6koL5BGEPBgCia0qXzlVoYuYfHSs4IIUsfFKnIUwh-se3f7T-F7z32/pub?gid=900100&single=true&output=csv' },
];

function lireCsv(texte) {
  const lignes = []; let ligne = [], champ = '', guil = false;
  for (let i = 0; i < texte.length; i++) {
    const c = texte[i];
    if (guil) { if (c === '"' && texte[i + 1] === '"') { champ += '"'; i++; } else if (c === '"') guil = false; else champ += c; }
    else if (c === '"') guil = true;
    else if (c === ',') { ligne.push(champ); champ = ''; }
    else if (c === '\n') { ligne.push(champ); lignes.push(ligne); ligne = []; champ = ''; }
    else if (c !== '\r') champ += c;
  }
  if (champ || ligne.length) { ligne.push(champ); lignes.push(ligne); }
  return lignes;
}
// mêmes blocs que le site (gtaBlocs) : titre en ligne 1, en-têtes en ligne 2
function blocs(rows) {
  const t = rows[0] || [], h = rows[1] || [], out = {};
  t.forEach((nom, i) => {
    nom = String(nom || '').trim(); if (!nom) return;
    let j = i; const cols = [];
    while (j < h.length && String(h[j] || '').trim()) { cols.push([String(h[j]).trim(), j]); j++; }
    out[nom] = rows.slice(2).map(r => Object.fromEntries(cols.map(([k, c]) => [k, String(r[c] || '').trim()]))).filter(o => Object.values(o).some(v => v));
  });
  return out;
}
const AVANCE_JOUR = 3 * 60; // affiche du jour de course : 3 heures avant le départ
const HEURE_DEFAUT = '18:00'; // sans heure de départ dans le CALENDRIER
function maintenantParis() {
  const p = Object.fromEntries(new Intl.DateTimeFormat('fr-FR', { timeZone: 'Europe/Paris', year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date()).map(x => [x.type, x.value]));
  return { jour: `${p.day}/${p.month}/${p.year}`, minutes: +p.hour * 60 + +p.minute };
}
const enMinutes = h => { const m = String(h || '').trim().match(/^(\d{1,2})[:h](\d{2})/); return m ? +m[1] * 60 + +m[2] : null; };
// « 21:20 » au format américain (« 9:20 PM »), en complément dans les messages anglais
function heureUS(heure) {
  const h = String(heure || '').match(/^(\d{1,2})[:h](\d{2})/);
  if (!h) return '';
  const n = +h[1] % 24;
  return `${n % 12 || 12}:${h[2]} ${n < 12 ? 'AM' : 'PM'}`;
}
// heure de Paris d'un jour (« 11/12/2026 », « 21:20 ») en UTC (« 20h20 »)
function heureUTC(dateTxt, heure) {
  const d = String(dateTxt || '').match(/^(\d{2})\/(\d{2})\/(\d{4})$/), h = String(heure || '').match(/^(\d{1,2})[:h](\d{2})/);
  if (!d || !h) return '';
  const naif = Date.UTC(+d[3], +d[2] - 1, +d[1], +h[1], +h[2]);
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Paris', hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit' }).formatToParts(new Date(naif)).map(x => [x.type, x.value]));
  const u = new Date(naif - (Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute) - naif));
  return String(u.getUTCHours()).padStart(2, '0') + 'h' + String(u.getUTCMinutes()).padStart(2, '0');
}
const slug = t => String(t || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 80);
const decoder = t => t.replace(/<[^>]+>/g, '').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/&#(\d+);/g, (m, d) => String.fromCodePoint(+d)).replace(/\s+/g, ' ').trim();

// Image de couverture d'un article (balise <img class="article-img" src="…"> de sa carte) : lue dans le dépôt,
// sinon téléchargée sur le site. Renvoie { image, fichier } ou null.
const TYPES_IMAGE = { jpg: 'image/jpeg', jpeg: 'image/jpeg', png: 'image/png', webp: 'image/webp', gif: 'image/gif' };
async function couverture(src) {
  if (!src || /^data:/.test(src)) return null;
  const chemin = src.split(/[?#]/)[0], ext = (chemin.match(/\.([a-z0-9]+)$/i) || [])[1]?.toLowerCase();
  if (!TYPES_IMAGE[ext]) return null;
  let image = null;
  try { if (!/^https?:/.test(chemin)) image = fs.readFileSync(new URL('../' + chemin.replace(/^\.?\//, ''), import.meta.url)); } catch (e) {}
  if (!image) { try { const r = await fetch(new URL(src, SITE)); if (r.ok) image = Buffer.from(await r.arrayBuffer()); } catch (e) {} }
  return image ? { image, fichier: 'couverture.' + (ext === 'jpeg' ? 'jpg' : ext), type: TYPES_IMAGE[ext] } : null;
}
const srcCouverture = carte => (carte.match(/<img[^>]*class="article-img"[^>]*src="([^"]+)"/) || carte.match(/<img[^>]*src="([^"]+)"[^>]*class="article-img"/) || [])[1] || '';
// Titre anglais d'un article (traductions du site, i18n/en.json) pour l'annonce du salon anglais
let EN_TXT = null;
function titreEn(titre) {
  if (!EN_TXT) { try { EN_TXT = JSON.parse(fs.readFileSync(new URL('../i18n/en.json', import.meta.url), 'utf8')).txt || {}; } catch (e) { EN_TXT = {}; } }
  return EN_TXT[String(titre).replace(/\s+/g, ' ').trim()] || titre;
}

// News d'une ligue : cartes d'article marquées data-ligue="<lg>" dans la page
function newsDuSite(html, lg) {
  return [...html.matchAll(/<div class="article-card"[^>]*data-ligue="([a-z]+)"[^>]*>[\s\S]*?class="article-title"[^>]*>([\s\S]*?)<\/div>/g)]
    .filter(m => m[1] === lg).map(m => ({ titre: decoder(m[2]), img: srcCouverture(m[0]) })).filter(n => n.titre).map(n => ({ ...n, id: slug(n.titre) }));
}

async function main() {
  const actives = LIGUES.filter(l => l.webhook);
  if (!actives.length) { console.log('Aucun webhook de ligue enregistré : aucune affiche.'); return; }
  let etat = {};
  try { etat = JSON.parse(fs.readFileSync(ETAT, 'utf8')); } catch (e) {}
  let html = '';
  try { html = await (await fetch(SITE + '?v=' + Date.now(), { headers: { 'Cache-Control': 'no-cache' } })).text(); } catch (e) {}

  const travail = []; // { l, type, cle, manche, test, texte }
  let change = false;
  const { jour, minutes: mtn } = maintenantParis();
  for (const l of actives) {
    let b;
    try { b = blocs(lireCsv(await (await fetch(l.csv + '&v=' + Date.now())).text())); }
    catch (e) { console.log(`${l.nom} : lecture du Sheet impossible`, e.message); continue; }
    const cal = b.CALENDRIER || [], res = b.RESULTATS || [], tests = b['COURSES TEST'] || [];
    // podium : dès que la course est finie (résultats envoyés par Optima Control, manche « Courue » ou plus)
    const courues = cal.filter(c => ['Courue', 'Provisoire', 'En commission', 'Officiel'].includes(c.Statut) && res.some(r => r.Manche === c.Manche && r.Pilote));
    const officielles = cal.filter(c => c.Statut === 'Officiel' && res.some(r => r.Manche === c.Manche && r.Pilote));
    const items = [];
    courues.forEach(c => items.push({ type: 'podium', cle: `podium|${c.Manche}|${c.Date}`, manche: c.Manche,
      texte: `🏁 **${l.nom} : podium ${Number(c.Manche) <= 0 ? `de la course test du ${String(c.Date).slice(0, 5)}` : `de la manche ${c.Manche}`}**${c.Circuit ? `, ${c.Circuit.replace(/\s*\(.*\)\s*$/, '')}` : ''}\n<${SITE}#${l.lg}-stats>`,
      texteEn: `🏁 **${l.nom}: ${Number(c.Manche) <= 0 ? `test race podium (${String(c.Date).slice(0, 5)})` : `round ${c.Manche} podium`}**${c.Circuit ? `, ${c.Circuit.replace(/\s*\(.*\)\s*$/, '')}` : ''}\n<${SITE}#${l.lg}-stats>` }));
    const derniere = officielles[officielles.length - 1];
    if (derniere) items.push({ type: 'classement', cle: `classement|${derniere.Manche}|${derniere.Date}`,
      texte: `🏆 **${l.nom} : le top 3 du championnat après ${Number(derniere.Manche) <= 0 ? 'la course test' : `la manche ${derniere.Manche}`}**\n<${SITE}#${l.lg}-stats>`,
      texteEn: `🏆 **${l.nom}: championship top 3 after ${Number(derniere.Manche) <= 0 ? 'the test race' : `round ${derniere.Manche}`}**\n<${SITE}#${l.lg}-stats>` });
    // jour de course : fenêtre de 3 h avant le départ (jamais après le départ)
    cal.filter(c => c.Date === jour && c.Manche && !['Courue', 'Provisoire', 'En commission', 'Officiel', 'Annulée', 'Reportée'].includes(c.Statut))
      .forEach(c => {
        const dep = enMinutes(c.Heure), envoi = dep != null ? dep - AVANCE_JOUR : enMinutes(HEURE_DEFAUT), limite = dep != null ? dep : 24 * 60;
        if (mtn < envoi || mtn >= limite) return;
        const circuit = String(c.Circuit || '').replace(/\s*\(.*\)\s*$/, '');
        items.push({ type: 'jour', cle: `jour|${c.Manche}|${c.Date}`, manche: c.Manche,
          texte: `🏁 **${l.nom} : c'est jour de course !** ${Number(c.Manche) <= 0 ? 'Course test' : `Manche ${c.Manche}`}${circuit ? `, ${circuit}` : ''}`
            + (c.Heure ? `, départ à ${String(c.Heure).replace(':', 'h')} heure de Paris${heureUTC(c.Date, c.Heure) ? ` (${heureUTC(c.Date, c.Heure)} UTC)` : ''}` : '') + `\n<${SITE}#${l.lg}>`,
          texteEn: `🏁 **${l.nom}: it's race day!** ${Number(c.Manche) <= 0 ? 'Test race' : `Round ${c.Manche}`}${circuit ? `, ${circuit}` : ''}`
            + (c.Heure ? `, green flag at ${heureUTC(c.Date, c.Heure) ? `${heureUTC(c.Date, c.Heure).replace('h', ':')} UTC (${String(c.Heure).replace('h', ':')} Paris${heureUS(c.Heure) ? `, ${heureUS(c.Heure)}` : ''})` : `${String(c.Heure).replace('h', ':')} Paris time${heureUS(c.Heure) ? ` (${heureUS(c.Heure)})` : ''}`}` : '') + `\n<${SITE}#${l.lg}>` });
      });
    newsDuSite(html, l.lg).forEach(n => items.push({ type: 'news', cle: `news|${n.id}`,
      texte: `📰 **Nouvelle news ${l.nom} : ${n.titre}**\n<${SITE}#${l.lg}-news>`, img: n.img,
      texteEn: `📰 **New ${l.nom} news: ${titreEn(n.titre)}**\n<${SITE}#${l.lg}-news>` }));
    let e = etat[l.lg];
    if (!e) {
      // premier passage : on note l'existant sans rien poster (les courses test restent à la demande)
      e = etat[l.lg] = { vus: items.map(x => x.cle), tests: [] }; change = true;
      console.log(`${l.nom} : premier passage, ${items.length} élément(s) noté(s) sans annonce.`);
    } else items.filter(x => !e.vus.includes(x.cle)).forEach(x => travail.push({ l, ...x }));
    // version anglaise (webhook anglais enregistré) : mêmes éléments, clés « en|… »
    if (l.webhookEn) {
      if (!e.en) {
        e.en = true; change = true;
        items.filter(x => x.type !== 'jour').forEach(x => { if (!e.vus.includes('en|' + x.cle)) e.vus.push('en|' + x.cle); });
        console.log(`${l.nom} : premier passage en anglais, l'existant est noté sans annonce.`);
      }
      items.filter(x => !e.vus.includes('en|' + x.cle)).forEach(x => travail.push({ l, ...x, en: true, cle: 'en|' + x.cle, texte: x.texteEn || x.texte }));
    }
    if (TESTS === l.lg) {
      [...new Set(tests.map(r => r.Manche))].filter(m => m && !(e.tests || []).includes(`${m}|${(tests.find(r => r.Manche === m) || {}).Date}`))
        .forEach(m => travail.push({ l, type: 'test', test: true, manche: m, cle: `${m}|${(tests.find(r => r.Manche === m) || {}).Date}`,
          texte: `🧪 **${l.nom} : podium de la course test ${m}**${(tests.find(r => r.Manche === m) || {}).Circuit ? `, ${(tests.find(r => r.Manche === m) || {}).Circuit.replace(/\s*\(.*\)\s*$/, '')}` : ''}` }));
      if (l.webhookEn) [...new Set(tests.map(r => r.Manche))].filter(m => m && !(e.tests || []).includes(`en|${m}|${(tests.find(r => r.Manche === m) || {}).Date}`))
        .forEach(m => travail.push({ l, type: 'test', test: true, en: true, manche: m, cle: `en|${m}|${(tests.find(r => r.Manche === m) || {}).Date}`,
          texte: `🧪 **${l.nom}: test race ${m} podium**${(tests.find(r => r.Manche === m) || {}).Circuit ? `, ${(tests.find(r => r.Manche === m) || {}).Circuit.replace(/\s*\(.*\)\s*$/, '')}` : ''}` }));
    }
  }
  console.log(`${travail.length} affiche(s) ou annonce(s) de ligue à poster`);
  if (change && process.env.GITHUB_OUTPUT) fs.appendFileSync(process.env.GITHUB_OUTPUT, 'etat_change=1\n');
  if (change) fs.writeFileSync(ETAT, JSON.stringify(etat, null, 1) + '\n');
  if (!travail.length) return;
  if (process.env.VERIF_SEUL === '1') { if (process.env.GITHUB_OUTPUT) fs.appendFileSync(process.env.GITHUB_OUTPUT, 'a_faire=1\n'); return; }

  const poster = async (webhook, texte, image, fichier) => {
    const form = new FormData();
    form.append('payload_json', JSON.stringify(image ? { content: texte, attachments: [{ id: 0, filename: fichier }] } : { content: texte }));
    if (image) form.append('files[0]', new Blob([image], { type: TYPES_IMAGE[(fichier.match(/\.([a-z]+)$/) || [])[1]] || 'image/png' }), fichier);
    const r = await fetch(webhook, { method: 'POST', body: form });
    if (!r.ok) throw new Error(`Discord a refusé l'annonce (${r.status}) : ${await r.text()}`);
    console.log('Posté :', texte.replace(/\n/g, ' '));
  };

  const navigateur = await chromium.launch();
  const page = await navigateur.newPage({ viewport: { width: 700, height: 900 }, deviceScaleFactor: 2 });
  await page.goto(SITE, { waitUntil: 'load', timeout: 90000 });
  await page.waitForLoadState('networkidle', { timeout: 30000 }).catch(() => {});
  const ouverte = {};
  for (const t of travail) {
    const e = etat[t.l.lg];
    let image = null;
    if (t.type !== 'news') {
      if (!ouverte[t.l.lg]) {
        // ouvrir l'onglet de la ligue : charge ses données et ses couleurs
        await page.evaluate(lg => { const b = document.querySelector(`[data-tab="${lg}"]`); if (b) b.click(); }, t.l.lg);
        await page.waitForFunction(lg => lg === 'gta' ? (typeof GTA !== 'undefined' && GTA.ok) : (typeof WCNL !== 'undefined' && WCNL.ok), t.l.lg, { timeout: 60000 }).catch(() => {});
        await page.waitForTimeout(1500); ouverte[t.l.lg] = true;
      }
      const ok = await page.evaluate(({ lg, type, manche, test, en }) => {
        window.MC_AFF_EN = !!en;
        const h = type === 'classement' ? mcAfficheClassement(lg) : type === 'jour' ? mcAfficheJourCourse(lg, manche) : mcAffichePodium(lg, manche, test);
        if (!h) return false;
        let x = document.getElementById('mcAfficheLigue');
        if (!x) { x = document.createElement('div'); x.id = 'mcAfficheLigue'; x.style.cssText = 'position:absolute;left:0;top:0;z-index:99999'; document.body.prepend(x); }
        x.innerHTML = h; return true;
      }, { lg: t.l.lg, type: t.type, manche: t.manche, test: !!t.test, en: !!t.en });
      if (!ok) { console.log('Affiche impossible (moins de 3 pilotes ou manche absente du site ?) :', t.cle); if (!t.test) e.vus.push(t.cle); continue; }
      await page.waitForFunction(() => [...document.querySelectorAll('#mcAfficheLigue img')].every(i => i.complete), null, { timeout: 20000 }).catch(() => {});
      await page.waitForTimeout(800);
      image = await page.locator('#mcAfficheLigue .mc-aff').screenshot();
    }
    let fichier = `${t.l.lg}-${t.type}${t.en ? '-en' : ''}.png`;
    if (t.type === 'news') { const couv = await couverture(t.img); if (couv) { image = couv.image; fichier = couv.fichier; } }   // news : image de couverture de l'article
    await poster(t.en ? t.l.webhookEn : t.l.webhook, t.texte, image, fichier);
    if (t.test) (e.tests = e.tests || []).push(t.cle); else e.vus.push(t.cle);
    fs.writeFileSync(ETAT, JSON.stringify(etat, null, 1) + '\n');
  }
  await navigateur.close();
}

main().catch(e => { console.error(e); process.exit(1); });
