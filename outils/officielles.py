"""Courses officielles des membres, lues dans le salon #Race-Results où RacePulseBot poste une carte (image) par course.

Le pilote est trouvé par le tag Discord du message (colonne « ID Discord » de TABLEAU_DE_BORD_MC) : seuls les membres comptent.
Chaque carte est lue par officielles_lecture.lire() et rangée dans data/officielles.json, que le site lit pour les stats de l'équipe.
Secrets : DISCORD_BOT_TOKEN (bot avec « Message Content Intent », droit de lire l'historique du salon). Salon : RACE_RESULTS_CHANNEL.
"""
import csv, io, json, os, re, sys, tempfile, time, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from officielles_lecture import lire, lire_texte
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
    """Membres du club : {ID Discord: nom}, {ID iRacing: nom}, [noms]."""
    url = f'https://docs.google.com/spreadsheets/d/{SHEET}/gviz/tq?tqx=out:csv&sheet=TABLEAU_DE_BORD_MC'
    rows = list(csv.reader(io.StringIO(http(url, False).decode('utf-8'))))
    tete = [c.lower() for c in rows[0]]
    cd = next((i for i, c in enumerate(tete) if 'discord' in c), 6); ci = next((i for i, c in enumerate(tete) if 'iracing' in c), 5)
    ok = [r for r in rows[1:] if r and r[0].strip()]
    return ({r[cd].strip(): r[0].strip() for r in ok if len(r) > cd and r[cd].strip().isdigit()},
            {r[ci].strip(): r[0].strip() for r in ok if len(r) > ci and r[ci].strip().isdigit()},
            [r[0].strip() for r in ok])

def cle(n):
    import unicodedata
    n = unicodedata.normalize('NFD', n or ''); n = ''.join(c for c in n if unicodedata.category(c) != 'Mn').lower()
    return ' '.join(sorted(re.findall(r'[a-z]+', n)))

def par_nom(texte, noms):
    t = cle(texte)
    for n in noms:
        if cle(n) and all(w in t.split() for w in cle(n).split()): return n
    return None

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
    # on laisse de côté les messages de moins de 3 minutes : une carte arrive en 6 messages, on attend qu'elle soit complète
    import time
    limite = (int(time.time() * 1000) - 180000 - 1420070400000) << 22
    return sorted((m for m in tout if int(m['id']) < limite), key=lambda m: int(m['id']))

def images_de(m):
    """Une image par pilote : [(nom du fichier, image)]."""
    out = []
    for a in m.get('attachments', []):
        if (a.get('content_type') or '').startswith('image') or a.get('filename', '').lower().endswith(('.png', '.jpg', '.jpeg', '.webp')):
            out.append((a.get('filename', ''), Image.open(io.BytesIO(http(a['url'], False))).convert('RGB')))
    for e in m.get('embeds', []):
        u = (e.get('image') or {}).get('url')
        if u: out.append((u.rsplit('/', 1)[-1], Image.open(io.BytesIO(http(u, False))).convert('RGB')))
    return out

def main():
    if not TOKEN or not SALON:
        print('DISCORD_BOT_TOKEN ou RACE_RESULTS_CHANNEL absent : rien à faire.'); return
    try: etat = json.load(open(FICHIER, encoding='utf-8'))
    except Exception: etat = {'dernier': None, 'courses': []}
    qui, par_ir, noms = membres(); vus = {c['cle'] for c in etat['courses'] if 'cle' in c} | {c['message'] for c in etat['courses'] if 'cle' not in c}
    DEBUG = os.environ.get('DEBUG') == 'oui'; dbg = {'illisibles': [], 'auteurs': {}}
    if DEBUG or os.environ.get('RELIRE') == 'oui': etat = {'dernier': None, 'courses': []}; vus = set()
    nouveaux = 0
    def ajouter(d, m, pilote):
        nonlocal nouveaux
        k = (d.get('subsession') or m['id']) + '|' + pilote
        if k in vus: return
        if not d.get('date'): d['date'], d['heure'] = m['timestamp'][:10], m['timestamp'][11:16]
        if not d.get('tours') or not d.get('arrivee'):
            if DEBUG and len(dbg['illisibles']) < 10: dbg['illisibles'].append({'id': m['id'], 'pilote': pilote, 'lu': d})
            return
        d.update({'message': m['id'], 'cle': k, 'pilote': pilote}); etat['courses'].append(d); vus.add(k); nouveaux += 1
    IDS_DEBUG = set(filter(None, os.environ.get('IDS_DEBUG', '').split(',')))
    from concurrent.futures import ThreadPoolExecutor
    pool = ThreadPoolExecutor(max_workers=os.cpu_count() or 4); a_lire = []; en_cours = {}
    def terminer(r):
        if not r['pilote']: return
        parts = [r['parts'][k] for k in sorted(r['parts'])]
        w = max(p.width for p in parts); h = sum(p.height for p in parts)
        im = Image.new('RGB', (w, h), parts[0].getpixel((2, 2))); y = 0
        for p in parts: im.paste(p, (0, y)); y += p.height
        m = r['m']
        if m['id'] in IDS_DEBUG:
            from officielles_lecture import _ocr
            os.makedirs('debug_img', exist_ok=True); im.save(f"debug_img/{m['id']}.png")
            for k, part in r['parts'].items(): part.save(f"debug_img/{m['id']}_p{k}.png")
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f: im.save(f.name)
        if m['id'] in IDS_DEBUG: open(f"debug_img/{m['id']}.txt", 'w').write(_ocr(f.name))
        a_lire.append((pool.submit(lire, f.name), f.name, m, r['pilote']))
    liste = []
    for i in IDS_DEBUG:
        if i.startswith('apres'): liste += sorted(json.loads(http(f'https://discord.com/api/v10/channels/{SALON}/messages?after={i[5:]}&limit=8')), key=lambda m: int(m['id']))
        else: liste.append(json.loads(http(f'https://discord.com/api/v10/channels/{SALON}/messages/{i}')))
    if not IDS_DEBUG: liste = messages(etat.get('dernier'))
    if IDS_DEBUG:
        etat = {'dernier': etat.get('dernier'), 'courses': []}; vus = set()
        os.makedirs('debug_img', exist_ok=True)
        json.dump([{k: m.get(k) for k in ('id', 'content', 'attachments', 'embeds', 'components', 'flags', 'author', 'thread', 'message_reference')} for m in liste], open('debug_img/messages.json', 'w'), ensure_ascii=False, indent=1)
    for m in liste:
        if not IDS_DEBUG: etat['dernier'] = m['id']
        auteur = m.get('author', {}); nom = ((auteur.get('username') or '') + ' ' + (auteur.get('global_name') or '')).lower()
        if not auteur.get('bot') or 'racepulse' not in nom: continue
        mentions = [u['id'] for u in m.get('mentions', [])]
        contenu = m.get('content') or ''
        # ancien format texte : un bloc par pilote
        blocs = re.split(r'(?=^## 🏁)', contenu, flags=re.M)
        entete = contenu[:800]
        for b in blocs:
            if not b.startswith('## 🏁'): continue
            tete = b.split('\n', 1)[0]
            ids = re.findall(r'<@!?(\d+)>', tete)
            pilote = next((qui[i] for i in ids if i in qui), None) or par_nom(re.sub(r'<@!?\d+>', '', tete), noms)
            if pilote: ajouter(lire_texte(b, entete), m, pilote)
        # format image : une carte par pilote, en plusieurs messages à la suite (race_report_1.png … race_report_6.png),
        # ou race_report_<ID iRacing>_<partie>.png quand plusieurs pilotes sont dans le même message
        ims = images_de(m) if m.get('attachments') or any((e.get('image') or {}).get('url') for e in m.get('embeds', [])) else []
        for fichier, im in ims:
            f_ = re.search(r'race_report_(?:(\d{3,})_)?(\d+)', fichier)
            cid, partie = (f_.group(1), int(f_.group(2))) if f_ else (None, 1)
            cle_r = cid or 'seul'
            if partie == 1 or cle_r not in en_cours:
                if cle_r in en_cours: terminer(en_cours.pop(cle_r))
                pilote = par_ir.get(cid) if cid else None
                if not pilote:
                    membres_tag = [qui[i] for i in mentions if i in qui]
                    pilote = membres_tag[0] if len(membres_tag) == 1 else None
                if not pilote and partie == 1:
                    from officielles_lecture import _ocr_img
                    pilote = par_nom(_ocr_img(im.crop((0, 0, im.width, min(im.height, 400)))), noms)
                en_cours[cle_r] = {'m': m, 'pilote': pilote, 'parts': {partie: im}, 't': m['timestamp']}
            else:
                en_cours[cle_r]['parts'][partie] = im
    for r in list(en_cours.values()): terminer(r)
    for fut, nomf, m, pilote in a_lire:
        try: ajouter(fut.result(), m, pilote)
        except Exception as e: print('Erreur de lecture', m['id'], e)
        finally: os.unlink(nomf)
    print(nouveaux, 'nouvelle(s) course(s) au total.')
    if DEBUG: json.dump(dbg, open('debug.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.makedirs(os.path.dirname(FICHIER), exist_ok=True)
    json.dump(etat, open(FICHIER, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(nouveaux, 'nouvelle(s) course(s).')

if __name__ == '__main__':
    main()
