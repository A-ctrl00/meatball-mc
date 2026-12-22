/**
 * Equipe.gs : copie des résultats de la ligue vers le Sheet de l'équipe Meatball MC.
 * Fichier à part, indépendant de Code.gs (OptimaLigue) : on peut mettre Code.gs à jour sans y toucher.
 *
 * Quand une manche (numéro 1 ou plus) passe en « Officiel » dans le Calendrier, les lignes des membres
 * Meatball MC sont ajoutées à l'onglet RESULTATS LIGUE du Sheet de l'équipe :
 *   Date | Nom du pilote | Division (code de la ligue) | Résultat | Qualif (place de départ) |
 *   Dans le tour ? | Briefing (vide) | X (incidents) | Conclusion (vide) | Circuit
 * Le nom écrit est celui de l'onglet Pilotes de la ligue (retrouvé par l'ID iRacing), pas le nom iRacing.
 * Une manche n'est copiée qu'une fois (mémorisé dans les propriétés du script), et une ligne déjà
 * présente dans RESULTATS LIGUE (même date, même pilote, même ligue) n'est jamais ajoutée en double.
 *
 * Installation, une seule fois par ligue : Extensions > Apps Script > + > Script, nommer « Equipe »,
 * coller ce fichier, enregistrer, puis lancer la fonction equipeInstaller (bouton Exécuter) et accepter
 * l'autorisation. Elle crée une vérification automatique toutes les heures et copie tout de suite
 * les manches officielles pas encore copiées.
 */
var EQUIPE_SHEET = '1xyAVmXsdmOs_8q6jFZkJLd9prrofzAQJ_YlI-Ssf84E';
var EQUIPE_GID_RESULTATS = 1015066806;   // RESULTATS LIGUE
var EQUIPE_GID_MEMBRES = 1538331265;     // TABLEAU_DE_BORD_MC : colonne A = membres
var EQUIPE_VERSION = '1.0.0';

// Code de la ligue dans le Sheet de l'équipe (onglet LIGUES), d'après le nom du classeur
function equipeCodeLigue_() {
  var n = SpreadsheetApp.getActive().getName();
  if (/wcnl/i.test(n)) return 'WCNL';
  if (/gen6|thunder|gta/i.test(n)) return 'GTA';
  return n;
}

function equipeInstaller() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'equipeCopier') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('equipeCopier').timeBased().everyHours(1).create();
  var r = equipeCopier();
  Logger.log('Installé (' + equipeCodeLigue_() + '). ' + r);
  return r;
}

// Recopier une manche même si elle a déjà été copiée (par ex. après une correction des résultats) :
// lancer equipeOublierManche après avoir mis son numéro ci-dessous, puis equipeCopier.
function equipeOublierManche() {
  var MANCHE = '1';
  PropertiesService.getScriptProperties().deleteProperty('EQUIPE_COPIEE_' + MANCHE);
}

function equipeNorm_(s) {
  return String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
    .replace(/[^a-z ]+/g, ' ').trim().split(/\s+/).sort().join(' ');
}
function equipeCol_(entetes, re) {
  for (var i = 0; i < entetes.length; i++) if (re.test(String(entetes[i]).trim())) return i;
  return -1;
}
function equipeDate_(v) {
  if (v instanceof Date) return Utilities.formatDate(v, 'Europe/Paris', 'dd/MM/yy');
  var m = String(v || '').trim().match(/^(\d{1,2})\/(\d{1,2})\/(\d{2,4})$/);
  return m ? ('0' + m[1]).slice(-2) + '/' + ('0' + m[2]).slice(-2) + '/' + m[3].slice(-2) : '';
}
function equipeOnglet_(ss, gid) {
  var f = ss.getSheets().filter(function (s) { return s.getSheetId() === gid; });
  return f.length ? f[0] : null;
}

function equipeCopier() {
  var verrou = LockService.getScriptLock();
  if (!verrou.tryLock(20000)) return 'occupé';
  try {
    var ss = SpreadsheetApp.getActive(), props = PropertiesService.getScriptProperties();
    var code = equipeCodeLigue_();
    var cal = ss.getSheetByName('Calendrier'), res = ss.getSheetByName('Résultats'), pil = ss.getSheetByName('Pilotes');
    if (!cal || !res) return 'onglet Calendrier ou Résultats introuvable';

    // manches officielles pas encore copiées
    var c = cal.getDataRange().getValues(), ce = c[0];
    var cM = equipeCol_(ce, /^manche/i), cD = equipeCol_(ce, /^date/i), cC = equipeCol_(ce, /^circuit/i), cS = equipeCol_(ce, /^statut/i);
    var manches = [];
    for (var i = 1; i < c.length; i++) {
      var m = String(c[i][cM]).trim();
      if (!m || !(parseInt(m, 10) >= 1)) continue;                       // pas les courses test
      if (!/^officiel/i.test(String(c[i][cS]).trim())) continue;
      if (props.getProperty('EQUIPE_COPIEE_' + m)) continue;
      manches.push({ m: m, date: equipeDate_(c[i][cD]), circuit: String(c[i][cC] || '').trim() });
    }
    if (!manches.length) return 'rien à copier';

    // noms officiels des pilotes de la ligue, par ID iRacing
    var nomParId = {};
    if (pil) {
      var p = pil.getDataRange().getValues(), pe = p[0];
      var pId = equipeCol_(pe, /id/i), pN = equipeCol_(pe, /^pilote|^nom/i);
      for (var k = 1; k < p.length; k++) if (pId >= 0 && pN >= 0 && p[k][pId] !== '') nomParId[String(p[k][pId]).trim()] = String(p[k][pN]).trim();
    }

    // membres de l'équipe et lignes déjà présentes dans RESULTATS LIGUE
    var eq = SpreadsheetApp.openById(EQUIPE_SHEET);
    var membres = {}, ongletM = equipeOnglet_(eq, EQUIPE_GID_MEMBRES);
    if (ongletM) ongletM.getRange('A2:A').getValues().forEach(function (r) { if (r[0]) membres[equipeNorm_(r[0])] = String(r[0]).trim(); });
    var ongletR = equipeOnglet_(eq, EQUIPE_GID_RESULTATS);
    if (!ongletR) return 'RESULTATS LIGUE introuvable';
    var dejaLa = {};
    var nb = ongletR.getLastRow();
    if (nb > 1) ongletR.getRange(2, 1, nb - 1, 3).getDisplayValues().forEach(function (r) {
      dejaLa[equipeDate_(r[0]) + '|' + equipeNorm_(r[1]) + '|' + String(r[2]).trim()] = true;
    });

    // résultats
    var r = res.getDataRange().getValues(), re = r[0];
    var rM = equipeCol_(re, /^manche/i), rP = equipeCol_(re, /^position/i), rId = equipeCol_(re, /^id/i), rN = equipeCol_(re, /^pilote/i),
        rT = equipeCol_(re, /^tours$/i), rX = equipeCol_(re, /^incidents/i), rDep = equipeCol_(re, /^d[ée]part/i);
    var ajout = [], copiees = [];
    manches.forEach(function (mm) {
      var lignes = r.slice(1).filter(function (x) { return String(x[rM]).trim() === mm.m && x[rP] !== ''; });
      if (!lignes.length) return;                                        // officielle mais pas de résultats : on réessaiera
      var toursMax = Math.max.apply(null, lignes.map(function (x) { return parseInt(x[rT], 10) || 0; }));
      lignes.sort(function (a, b) { return a[rP] - b[rP]; }).forEach(function (x) {
        var nom = nomParId[String(x[rId]).trim()] || String(x[rN]).trim();
        var membre = membres[equipeNorm_(nom)] || membres[equipeNorm_(x[rN])];
        if (!membre) return;                                             // pas un membre Meatball MC
        var cle = mm.date + '|' + equipeNorm_(membre) + '|' + code;
        if (dejaLa[cle]) return;
        dejaLa[cle] = true;
        ajout.push(["'" + mm.date, membre, code, x[rP], rDep >= 0 ? x[rDep] : '',
          (parseInt(x[rT], 10) || 0) >= toursMax ? 'Oui' : 'Non', '', rX >= 0 ? x[rX] : '', '', mm.circuit]);
      });
      copiees.push(mm.m);
    });
    if (ajout.length) {
      // première ligne vide après les données (colonne A), sans toucher aux formules des autres colonnes
      var colA = ongletR.getRange('A1:A' + Math.max(ongletR.getLastRow(), 1)).getValues();
      var dern = colA.length; while (dern > 1 && colA[dern - 1][0] === '') dern--;
      ongletR.getRange(dern + 1, 1, ajout.length, 10).setValues(ajout);
    }
    copiees.forEach(function (m) { props.setProperty('EQUIPE_COPIEE_' + m, new Date().toISOString()); });
    return ajout.length + ' ligne(s) copiée(s) pour la manche ' + (copiees.join(', ') || '-');
  } finally {
    verrou.releaseLock();
  }
}
