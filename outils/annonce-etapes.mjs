// Annonce Discord des étapes du voyage de l'équipe (onglet Stats équipe du site) :
// dès que les km de toute l'équipe (courses de ligue + sessions Optima Hub) dépassent une nouvelle étape
// (ISS, tour de la Terre, Lune, planètes…), on poste la fiche de l'étape avec le nom du pilote
// dont la course a fait franchir le cap. Webhook : secret DISCORD_WEBHOOK_COURSES.
// Les étapes déjà annoncées sont notées dans le fichier passé en argument (etapes.json).
// Au tout premier passage, les étapes déjà franchies sont seulement notées, rien n'est posté.
import { chromium } from 'playwright';
import fs from 'node:fs';

const SITE = process.env.SITE_URL || 'https://meatball-mc.fr/';
const WEBHOOK = process.env.DISCORD_WEBHOOK_COURSES;
const ETAT = process.argv[2] || 'etapes.json';
const ESSAI = process.env.ESSAI === 'oui'; // poste la dernière étape franchie, sans rien noter
const APERCU = process.env.ESSAI === 'apercu'; // simule la prochaine étape et enregistre seulement l'image (rien n'est posté)

async function photographier(page, f) {
  await page.evaluate(i => {
    let boite = document.getElementById('mcCapAnnonce');
    if (!boite) { boite = document.createElement('div'); boite.id = 'mcCapAnnonce'; boite.style.cssText = 'position:absolute;left:0;top:0;z-index:99999;width:540px'; document.body.prepend(boite); }
    boite.innerHTML = mcAfficheCap(i);
  }, f.i);
  await page.waitForFunction(() => { const b = document.getElementById('mcCapAnnonce'); if (!b) return true;
    const urls = [...b.querySelectorAll('img')].map(i => i.src);
    const ph = b.querySelector('.mc-cap-photo'); const u = ph && (getComputedStyle(ph).backgroundImage.match(/url\("?(.*?)"?\)/) || [])[1]; if (u) urls.push(u);
    return Promise.all(urls.map(src => new Promise(r => { const im = new Image(); im.onload = im.onerror = () => r(true); im.src = src; }))).then(() => [...b.querySelectorAll('img')].every(i => i.complete)); }, null, { timeout: 20000 }).catch(() => {});
  await page.waitForTimeout(900);
}
const CADRE = '#mcCapAnnonce .mc-cap';
// ID Discord du pilote (colonne « ID Discord » de TABLEAU_DE_BORD_MC), pour le taguer dans l'annonce
async function idDiscord(page, pilote) {
  return page.evaluate(async nom => {
    try {
      const rows = await mcTableau(), tete = rows.find(r => r[0] === 'Membre') || [];
      const col = tete.findIndex(c => /discord/i.test(String(c))), c = col >= 0 ? col : 6;
      const r = rows.find(x => x[0] && mcCleNom(x[0]) === mcCleNom(nom));
      const id = r && String(r[c] || '').trim();
      return /^\d{15,21}$/.test(id) ? id : null;
    } catch (e) { return null; }
  }, pilote);
}
function texteDe(f, id) {
  const kmTxt = f.km.toLocaleString('fr-FR').replace(/\u202f|\u00a0/g, ' ');
  return `${f.ico} **Nouvelle étape du voyage : ${f.nom} (${kmTxt} km) !**\n`
    + `🏁 C'est ${id ? `<@${id}>` : `**${f.pilote}**`} qui fait franchir le cap à l'équipe${f.tour ? ` au tour ${f.tour}` : ''}, le ${f.date}${f.circuit ? ' à ' + f.circuit : ''} (${f.ligue}).\n<${SITE.replace(/\/?$/, '/')}#stats>`;
}

async function main() {
  if (!WEBHOOK && !APERCU) { console.log('Secret DISCORD_WEBHOOK_COURSES absent : aucune annonce.'); return; }
  let vus = null;
  try { vus = JSON.parse(fs.readFileSync(ETAT, 'utf8')); } catch (e) {}

  const navigateur = await chromium.launch();
  const page = await navigateur.newPage({ viewport: { width: 900, height: 1100 }, deviceScaleFactor: 2 });
  await page.goto(SITE, { waitUntil: 'load', timeout: 90000 });
  await page.waitForLoadState('networkidle', { timeout: 30000 }).catch(() => {});
  await page.waitForFunction(() => window._ligueRows && window._ligueRows.length && typeof mcEtapesPourBot === 'function', null, { timeout: 60000 });
  const { km, franchis } = await page.evaluate(() => mcEtapesPourBot());
  console.log(`${Math.round(km)} km, ${franchis.length} étapes franchies.`);
  if (!franchis.length) { await navigateur.close(); return; }

  if (APERCU) {
    const f = await page.evaluate(() => {
      const ls = mcStatsLignes(), der = [...ls].sort((a, b) => b.date - a.date)[0];
      const i = MC_ETAPES.findIndex(e => window._mcVoyKm < e[2]); if (i < 0 || !der) return null;
      window._mcVoyKm = MC_ETAPES[i][2] + 180; window._mcFranchis[i] = { ...der, cum: window._mcVoyKm };
      return { i, nom: MC_ETAPES[i][1], ico: MC_ETAPES[i][0], km: MC_ETAPES[i][2], pilote: der.pilote, date: der.date.toLocaleDateString('fr-FR'), circuit: der.circuit, ligue: mcNomLigue(der.ligue) };
    });
    if (f) { await photographier(page, f); fs.writeFileSync('apercu-etape.png', await page.locator(CADRE).screenshot()); fs.writeFileSync('apercu-etape.txt', texteDe(f)); console.log(texteDe(f)); }
    await navigateur.close(); return;
  }
  let aPoster;
  if (ESSAI) aPoster = franchis.slice(-1);
  else if (!Array.isArray(vus)) {
    fs.writeFileSync(ETAT, JSON.stringify(franchis.map(f => f.nom), null, 1) + '\n');
    console.log('Premier passage : étapes déjà franchies notées, rien n\'est posté.');
    if (process.env.GITHUB_OUTPUT) fs.appendFileSync(process.env.GITHUB_OUTPUT, 'etat_change=1\n');
    await navigateur.close(); return;
  } else aPoster = franchis.filter(f => !vus.includes(f.nom));

  for (const f of aPoster) {
    await photographier(page, f);
    const image = await page.locator(CADRE).screenshot();
    const id = await idDiscord(page, f.pilote);
    const texte = texteDe(f, id);
    const form = new FormData();
    form.append('payload_json', JSON.stringify({ content: texte, allowed_mentions: { parse: [], users: id ? [id] : [] }, attachments: [{ id: 0, filename: 'etape.png' }] }));
    form.append('files[0]', new Blob([image], { type: 'image/png' }), 'etape.png');
    const r = await fetch(WEBHOOK, { method: 'POST', body: form });
    if (!r.ok) throw new Error(`Discord a refusé l'annonce (${r.status}) : ${await r.text()}`);
    console.log('Annonce postée :', texte.replace(/\n/g, ' '));
    if (!ESSAI) { vus.push(f.nom); fs.writeFileSync(ETAT, JSON.stringify(vus, null, 1) + '\n'); }
  }
  if (aPoster.length && !ESSAI && process.env.GITHUB_OUTPUT) fs.appendFileSync(process.env.GITHUB_OUTPUT, 'etat_change=1\n');
  await navigateur.close();
}
main().catch(e => { console.error(e); process.exit(1); });
