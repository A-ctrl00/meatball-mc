"""Courses officielles des membres, lues dans le salon #Race-Results où RacePulseBot poste une carte (image) par course.

Le pilote est trouvé par le tag Discord du message (colonne « ID Discord » de TABLEAU_DE_BORD_MC) : seuls les membres comptent.
Chaque carte est lue par officielles_lecture.lire() et rangée dans data/officielles.json, que le site lit pour les stats de l'équipe.
Secrets : DISCORD_BOT_TOKEN (bot avec « Message Content Intent », droit de lire l'historique du salon). Salon : RACE_RESULTS_CHANNEL.
"""
import csv, io, json, os, sys, tempfile, time, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from officielles_lecture import lire
from PIL import Image

TOKEN = os.environ.get('DISCORD_BOT_TOKEN', '').strip()
SALON = os.environ.get('RACE_RESULTS_CHANNEL', '').strip()
FICHIER = os.environ.get('FICHIER', 'data/officielles.json')
SHEET = '1xyAVmXsdmOs_8q6jFZkJLd9prrofzAQJ_YlI-Ssf84E'

def http(url, discord=True):
    req = urllib.request.Request(url, headers={'User-Agent': 'MeatballMC (meatball-mc.fr, 1.0)', **({'Authorization': 'Bot ' + TOKEN} if discord else {})})
    for essai in range(5):
        try:
            with urllib.request.urlopen(req, timeout=30) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(float(json.loads(e.read() or b'{}').get('retry_after', 2)) + .5); continue
            if discord and e.code in (401, 403):
                raise SystemExit(f'Discord refuse l\'accès ({e.code} : {e.read()[:200]!r}). 401 = token invalide ; 403 = le bot n\'est pas sur le serveur ou ne voit pas le salon.')
            raise
    raise RuntimeError('Discord ne répond pas')

def membres():
    url = f'https://docs.google.com/spreadsheets/d/{SHEET}/gviz/tq?tqx=out:csv&sheet=TABLEAU_DE_BORD_MC'
    rows = list(csv.reader(io.StringIO(http(url, False).decode('utf-8'))))
    tete = rows[0]; col = next((i for i, c in enumerate(tete) if 'discord' in c.lower()), 6)
    return {r[col].strip(): r[0].strip() for r in rows[1:] if len(r) > col and r[0].strip() and r[col].strip().isdigit()}

def messages(apres):
    """Tous les messages du salon plus récents que « apres » (ou tout l'historique), du plus ancien au plus récent."""
    tout, avant = [], None
    while True:
        q = f'https://discord.com/api/v10/channels/{SALON}/messages?limit=100' + (f'&after={apres}' if apres else '') + (f'&before={avant}' if avant and not apres else '')
        lot = json.loads(http(q))
        if not lot: break
        tout += lot
        if apres: apres = max((m['id'] for m in lot), key=int)
        else: avant = min((m['id'] for m in lot), key=int)
        if len(lot) < 100: break
    return sorted(tout, key=lambda m: int(m['id']))

def image_de(m):
    ims = []
    for a in m.get('attachments', []):
        if (a.get('content_type') or '').startswith('image') or a.get('filename', '').lower().endswith(('.png', '.jpg', '.jpeg', '.webp')):
            ims.append(Image.open(io.BytesIO(http(a['url'], False))).convert('RGB'))
    for e in m.get('embeds', []):
        u = (e.get('image') or {}).get('url')
        if u: ims.append(Image.open(io.BytesIO(http(u, False))).convert('RGB'))
    if not ims: return None
    w = max(i.width for i in ims); h = sum(i.height for i in ims)
    c = Image.new('RGB', (w, h), ims[0].getpixel((2, 2))); y = 0
    for i in ims: c.paste(i, (0, y)); y += i.height
    return c

def main():
    if not TOKEN or not SALON:
        print('DISCORD_BOT_TOKEN ou RACE_RESULTS_CHANNEL absent : rien à faire.'); return
    try: etat = json.load(open(FICHIER, encoding='utf-8'))
    except Exception: etat = {'dernier': None, 'courses': []}
    qui = membres(); vus = {c['message'] for c in etat['courses']}
    DEBUG = os.environ.get('DEBUG') == 'oui'; dbg = {'sans_image': [], 'entete': [], 'auteurs': {}}
    if DEBUG: etat = {'dernier': None, 'courses': []}; vus = set()
    nouveaux = 0
    for m in messages(etat.get('dernier')):
        etat['dernier'] = m['id']
        auteur = m.get('author', {}); nom = ((auteur.get('username') or '') + ' ' + (auteur.get('global_name') or '')).lower()
        if DEBUG: dbg['auteurs'][nom] = dbg['auteurs'].get(nom, 0) + 1
        if not auteur.get('bot') or 'racepulse' not in nom: continue
        if m['id'] in vus: continue
        ids = [u['id'] for u in m.get('mentions', [])] + [t.strip('<@!>') for t in (m.get('content') or '').split() if t.startswith('<@')]
        pilote = next((qui[i] for i in ids if i in qui), None)
        if not pilote: continue
        im = image_de(m)
        if im is None:
            txt = (m.get('content') or '') + json.dumps(m.get('embeds') or [], ensure_ascii=False)
            if DEBUG and len(dbg['sans_image']) < 8 and any(k in txt for k in ('Finish', 'Result', 'Laps', 'iRating', 'Incidents')): dbg['sans_image'].append(m)
            continue
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f: im.save(f.name)
        try:
            d = lire(f.name)
            if DEBUG and not d.get('circuit') and len(dbg['entete']) < 6:
                from officielles_lecture import _ocr
                from officielles_lecture import _ocr_img
                im2 = Image.open(f.name); dbg['entete'].append({'id': m['id'], 'taille': im2.size, 'haut': _ocr_img(im2.crop((0, 0, im2.width, min(im2.height, 700)))), 'pj': [a.get('filename') for a in m.get('attachments', [])]})
        finally: os.unlink(f.name)
        if not d.get('tours') or not d.get('arrivee') or not d.get('date'):
            print('Carte illisible, ignorée :', m['id'], pilote); continue
        d.update({'message': m['id'], 'pilote': pilote, 'posté': m['timestamp'][:19]})
        etat['courses'].append(d); vus.add(m['id']); nouveaux += 1
        print('Course ajoutée :', pilote, d['date'], d.get('serie'), d.get('circuit'), 'P' + str(d['arrivee']))
    if DEBUG: json.dump(dbg, open('debug.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.makedirs(os.path.dirname(FICHIER), exist_ok=True)
    json.dump(etat, open(FICHIER, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(nouveaux, 'nouvelle(s) course(s).')

if __name__ == '__main__':
    main()
