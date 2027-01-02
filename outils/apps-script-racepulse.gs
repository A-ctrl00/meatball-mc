/**
 * Onglet RACEPULSE du Sheet de l'équipe : toutes les courses des membres lues dans #Race-Results (RacePulseBot).
 * Les courses sont lues par le bot GitHub du site et publiées sur https://meatball-mc.fr/data/officielles.json ;
 * ce script recopie ce fichier dans l'onglet, toutes les heures.
 *
 * Installation (une seule fois) :
 * 1. Dans le Sheet de l'équipe : Extensions > Apps Script, coller ce fichier, enregistrer.
 * 2. Choisir la fonction « installer » dans la liste en haut, cliquer sur Exécuter, accepter les autorisations.
 * C'est tout : l'onglet se remplit tout de suite, puis se met à jour toutes les heures.
 */
const RP_URL = 'https://meatball-mc.fr/data/officielles.json';
const RP_ONGLET = 'RACEPULSE';
const RP_COLONNES = [
  ['Date', c => c.date], ['Heure (GMT)', c => c.heure], ['Pilote', c => c.pilote], ['Série', c => c.serie], ['Circuit', c => c.circuit],
  ['Voiture', c => c.voiture], ['Départ', c => c.depart], ['Arrivée', c => c.arrivee], ['Partants', c => c.partants], ['SoF', c => c.sof],
  ['Tours', c => c.tours], ['Tours menés', c => c.mene], ['Dans le tour du leader', c => c.dans_le_tour === true ? 'Oui' : c.dans_le_tour === false ? 'Non' : ''],
  ['Écart', c => c.ecart], ['Incidents (x)', c => c.incidents], ['Contacts', c => c.contacts], ['Sorties de piste', c => c.sorties],
  ['Arrêts aux stands', c => c.arrets], ['Temps perdu en incidents (s)', c => c.perdu_incidents], ['Durée (min)', c => c.duree_s ? Math.round(c.duree_s / 60) : ''],
  ['Meilleur tour (s)', c => c.meilleur], ['Tour moyen (s)', c => c.moyen], ['Subsession', c => c.subsession], ['Message Discord', c => c.message]
];

function installer() {
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'majRacePulse').forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('majRacePulse').timeBased().everyHours(1).create();
  majRacePulse();
}

function majRacePulse() {
  const rep = UrlFetchApp.fetch(RP_URL + '?t=' + Date.now(), { muteHttpExceptions: true });
  if (rep.getResponseCode() !== 200) return;
  const courses = (JSON.parse(rep.getContentText()).courses || []).slice()
    .sort((a, b) => ((b.date || '') + (b.heure || '')).localeCompare((a.date || '') + (a.heure || '')));
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const f = ss.getSheetByName(RP_ONGLET) || ss.insertSheet(RP_ONGLET);
  const lignes = [RP_COLONNES.map(c => c[0])].concat(courses.map(c => RP_COLONNES.map(col => { const v = col[1](c); return v === null || v === undefined ? '' : v; })));
  f.clearContents();
  f.getRange(1, 1, lignes.length, RP_COLONNES.length).setValues(lignes);
  f.getRange(1, 1, 1, RP_COLONNES.length).setFontWeight('bold').setBackground('#FF6D1A').setFontColor('#FFFFFF');
  f.setFrozenRows(1);
}
