/**
 * Onglet RACEPULSE du Sheet de l'équipe : toutes les courses officielles des membres.
 * Les cartes de RacePulseBot (#Race-Results) sont lues par le robot GitHub du site et publiées sur
 * https://meatball-mc.fr/data/officielles.json (+ officielles-manuelles.json pour les courses ajoutées à la main).
 *
 * Toutes les 15 minutes, ce script :
 * 1. recopie les courses dans l'onglet RACEPULSE ;
 * 2. demande au robot GitHub de relire #Race-Results (GitHub ne lance pas ses tâches programmées de façon fiable).
 * Un nouveau résultat est donc sur le site et dans l'onglet en 15 à 30 minutes.
 *
 * Installation (une seule fois) :
 * 1. Extensions > Apps Script : remplacer tout le fichier racepulse.gs par celui-ci, enregistrer.
 * 2. Roue dentée « Paramètres du projet » > Propriétés du script > Ajouter une propriété :
 *    nom GITHUB_TOKEN_ROBOT, valeur = la clé GitHub (à ne donner à personne, ni dans un message).
 * 3. Choisir la fonction « installer » dans la liste en haut, cliquer sur Exécuter, accepter les autorisations.
 */
const RP_URLS = ['https://meatball-mc.fr/data/officielles.json', 'https://meatball-mc.fr/data/officielles-manuelles.json'];
const RP_ONGLET = 'RACEPULSE';
const RP_DEPOT = 'A-ctrl00/meatball-mc';
const RP_ROBOT = 'officielles.yml';
const RP_COLONNES = [
  ['Date', c => c.date], ['Heure (GMT)', c => c.heure], ['Pilote', c => c.pilote], ['Série', c => c.serie], ['Circuit', c => c.circuit],
  ['Voiture', c => c.voiture], ['Départ', c => c.depart], ['Arrivée', c => c.arrivee], ['Partants', c => c.partants], ['SoF', c => c.sof],
  ['Tours', c => c.tours], ['Tours menés', c => c.mene], ['Dans le tour du leader', c => c.dans_le_tour === true ? 'Oui' : c.dans_le_tour === false ? 'Non' : ''],
  ['Écart', c => c.ecart], ['Incidents (x)', c => c.incidents], ['Contacts', c => c.contacts], ['Sorties de piste', c => c.sorties],
  ['Drapeaux meatball', c => c.meatball], ['Drapeaux noirs', c => c.noirs], ['Renvois en fond de peloton (EOL)', c => c.eol], ['Lucky Dog', c => c.lucky_dog],
  ['Arrêts aux stands', c => c.arrets], ['Temps perdu en incidents (s)', c => c.perdu_incidents], ['Durée (min)', c => c.duree_s ? Math.round(c.duree_s / 60) : ''],
  ['Meilleur tour (s)', c => c.meilleur], ['Tour moyen (s)', c => c.moyen], ['Subsession', c => c.subsession], ['Source', c => c.message ? 'RacePulse' : 'Ajout manuel'],
  ['Message Discord', c => c.message]
];

function installer() {
  ScriptApp.getProjectTriggers().filter(t => ['majRacePulse', 'toutesLes15Minutes'].includes(t.getHandlerFunction())).forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('toutesLes15Minutes').timeBased().everyMinutes(15).create();
  toutesLes15Minutes();
}

function toutesLes15Minutes() {
  majRacePulse();
  lancerRobot();
}

// Demande au robot GitHub de relire #Race-Results (il faut la propriété du script GITHUB_TOKEN_ROBOT)
function lancerRobot() {
  const jeton = PropertiesService.getScriptProperties().getProperty('GITHUB_TOKEN_ROBOT');
  if (!jeton) { console.log('GITHUB_TOKEN_ROBOT absent : le robot GitHub n\'est pas lancé.'); return; }
  const rep = UrlFetchApp.fetch(`https://api.github.com/repos/${RP_DEPOT}/actions/workflows/${RP_ROBOT}/dispatches`, {
    method: 'post', muteHttpExceptions: true, contentType: 'application/json',
    headers: { Authorization: 'Bearer ' + jeton, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' },
    payload: JSON.stringify({ ref: 'main', inputs: { apercu: 'non' } })
  });
  console.log('Robot GitHub : réponse ' + rep.getResponseCode() + (rep.getResponseCode() === 204 ? ' (lancé)' : ' ' + rep.getContentText()));
}

function majRacePulse() {
  let courses = [];
  const vus = new Set();
  RP_URLS.forEach(url => {
    const rep = UrlFetchApp.fetch(url + '?t=' + Date.now(), { muteHttpExceptions: true });
    if (rep.getResponseCode() !== 200) return;
    (JSON.parse(rep.getContentText()).courses || []).forEach(c => {
      const cle = c.subsession ? c.subsession + '|' + c.pilote : null;
      if (cle && vus.has(cle)) return;
      if (cle) vus.add(cle);
      courses.push(c);
    });
  });
  if (!courses.length) return;
  courses.sort((a, b) => ((b.date || '') + (b.heure || '')).localeCompare((a.date || '') + (a.heure || '')));
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const f = ss.getSheetByName(RP_ONGLET) || ss.insertSheet(RP_ONGLET);
  const lignes = [RP_COLONNES.map(c => c[0])].concat(courses.map(c => RP_COLONNES.map(col => { const v = col[1](c); return v === null || v === undefined ? '' : v; })));
  f.clearContents();
  f.getRange(1, 1, lignes.length, RP_COLONNES.length).setValues(lignes);
  f.getRange(1, 1, 1, RP_COLONNES.length).setFontWeight('bold').setBackground('#FF6D1A').setFontColor('#FFFFFF');
  f.setFrozenRows(1);
}
