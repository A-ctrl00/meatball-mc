"""Lecture d'une carte RacePulse (image) : texte par OCR (tesseract) et cases d'événements par couleur."""
import re, subprocess, tempfile, os
from PIL import Image

def _ocr_img(im):
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f: im.save(f.name)
    try: return subprocess.run(['tesseract', f.name, '-', '--psm', '6'], capture_output=True, text=True).stdout
    finally: os.unlink(f.name)

def _panneaux(im):
    """Découpe la carte en panneaux (bandes plus claires séparées par le fond sombre)."""
    g = im.convert('L'); w, h = g.size; px = g.load()
    fond = px[5, 5]; clair = []
    for y in range(h):
        n = sum(1 for x in range(w // 10, w - w // 10, 8) if abs(px[x, y] - fond) > 6)
        clair.append(n > (w * 0.8 / 8) * 0.5)
    blocs, y0 = [], None
    for y, c in enumerate(clair + [False]):
        if c and y0 is None: y0 = y
        if not c and y0 is not None:
            if y - y0 > 40: blocs.append((y0, y))
            y0 = None
    return [im.crop((0, a, w, b)) for a, b in blocs] or [im]

def _ocr(chemin):
    im = Image.open(chemin).convert('RGB')
    return '\n'.join(_ocr_img(p) for p in _panneaux(im))

def _temps(s):
    m = re.search(r'(\d+):(\d{2})[.,](\d{1,3})', s or '')
    if m: return int(m.group(1)) * 60 + int(m.group(2)) + int(m.group(3).ljust(3, '0')) / 1000
    m = re.search(r'(\d+)[.,](\d{1,3})\s*s', s or '')
    return float(m.group(1) + '.' + m.group(2)) if m else None

def _cases(im):
    """Compte les cases roses (contact) et jaunes (sortie de piste) de la 1re ligne « Events » (graphique des positions)."""
    im = im.convert('RGB'); w, h = im.size; px = im.load()
    def coul(c):
        r, g, b = c
        if r > 200 and 170 < g < 225 and b < 110: return 'j'   # jaune
        if r > 200 and 80 < g < 140 and 110 < b < 170: return 'r'  # rose
        return None
    vus = set(); blocs = []
    pas = 2
    for y in range(0, h, pas):
        for x in range(0, w, pas):
            if (x, y) in vus: continue
            k = coul(px[x, y])
            if not k: continue
            # remplissage sur une grille grossière
            pile = [(x, y)]; x0 = x1 = x; y0 = y1 = y; n = 0
            while pile:
                a, b = pile.pop()
                if (a, b) in vus or not (0 <= a < w and 0 <= b < h) or coul(px[a, b]) != k: continue
                vus.add((a, b)); n += 1
                x0, x1, y0, y1 = min(x0, a), max(x1, a), min(y0, b), max(y1, b)
                pile += [(a + pas, b), (a - pas, b), (a, b + pas), (a, b - pas)]
            bw, bh = x1 - x0 + pas, y1 - y0 + pas
            if n * pas * pas > 0.6 * bw * bh and bh >= 14 and bw / bh > 1.3:   # case pleine, plus large que haute
                blocs.append((y0, x0, k, bh))
    if not blocs: return 0, 0
    blocs.sort()
    ligne = [b for b in blocs if abs(b[0] - blocs[0][0]) < blocs[0][3]]
    return sum(1 for b in ligne if b[2] == 'r'), sum(1 for b in ligne if b[2] == 'j')

def _duree(s):
    if not s: return None
    s = s.lower()
    h = re.search(r'(\d+)\s*h', s); mi = re.search(r'(\d+)\s*m(?:in|\b|\s|$)', s); se = re.search(r'(\d+)\s*s', s)
    t = (int(h.group(1)) * 3600 if h else 0) + (int(mi.group(1)) * 60 if mi else 0) + (int(se.group(1)) if se else 0)
    return t or None

def _temps2(s):
    """« 2:06.462 », « 0:21,1 », « 22.519 » en secondes."""
    s = _chiffres(s or '')
    m = re.search(r'(\d+):(\d{2})[.,](\d+)', s)
    if m: return int(m.group(1)) * 60 + int(m.group(2)) + float('0.' + m.group(3))
    m = re.search(r'(?<![\d:])(\d{1,3})[.,](\d{2,4})(?!\d)', s)
    return float(m.group(1) + '.' + m.group(2)) if m else None

def _chiffres(s):
    """Corrige les confusions de l'OCR dans les nombres ($ -> 3, O -> 0, l/I/i -> 1, S -> 5)."""
    return re.sub(r'(?<=\d)[$OoIliS]|[$OoIliS](?=\d)', lambda m: {'$': '3', 'O': '0', 'o': '0', 'I': '1', 'l': '1', 'i': '1', 'S': '5'}[m.group(0)], s)

def _dans_le_tour(ecart):
    if not ecart: return None
    return not re.search(r'lap|tour', ecart, re.I)

def _jaunes(im, tours):
    """Tours sous drapeau jaune : repères jaunes de la bande « Events » sous le graphique des positions (un repère par tour)."""
    if not tours: return set()
    im = im.convert('RGB'); W, H = im.size; px = im.load()
    jaune = lambda p: p[0] > 200 and p[1] > 170 and p[2] < 140
    fond = lambda p: abs(p[0] - 34) < 8 and abs(p[1] - 28) < 8 and abs(p[2] - 39) < 8
    for y in range(H // 4, H - 20, 3):
        xs = [x for x in range(0, W, 2) if jaune(px[x, y])]
        # un repère : trait jaune vertical d'au moins 30 px, dans une ligne au fond sombre sur plus de la moitié de la largeur
        xs = [x for x in xs if all(jaune(px[x, yy]) for yy in range(y, y + 30, 5))]
        if not xs: continue
        cols = [x for x in range(W) if fond(px[x, y + 15]) or jaune(px[x, y + 15])]
        if len(cols) < W * .5: continue
        yy = y + 15; x0, x1 = cols[0], cols[-1] + 1
        larg = (x1 - x0) / tours; res = set(); x = x0
        while x < x1:
            if jaune(px[x, yy]):
                d = x
                while x < x1 and jaune(px[x, yy]): x += 1
                res.add(int(((d + x) / 2 - x0) / larg) + 1)
            x += 1
        return res
    return set()

def lire(chemin):
    t = _ocr(chemin)
    t = '\n'.join((l.split(':', 1)[0] + ':' + _chiffres(l.split(':', 1)[1])) if ':' in l and re.match(r'\s*(Split|Entries|Length|SoF|Laps|Result|Gap|Best|Pace|Avg|iRating|Incident)', l) else l for l in t.splitlines())
    g = lambda motif, f=str, txt=None: (lambda m: f(m.group(1)) if m else None)(re.search(motif, txt or t, re.I | re.M))
    d = {
        'arrivee': g(r'Finish\s*P(\d+)', int), 'depart': g(r'Quali(?:fying)?\s*P(\d+)', int),
        'date': g(r'(\d{4}-\d{2}-\d{2})'), 'heure': g(r'\d{4}-\d{2}-\d{2}\s+(\d{1,2}:\d{2})'),
        'partants': g(r'Entries:\s*(\d+)', int), 'sof': g(r'So[Ff]:\s*(\d+)', int), 'tours': g(r'^\s*Laps:\s*(\d+)', int),
        'mene': g(r'Laps led:\s*(\d+)', int),
        'voiture': g(r'Car:\s*(.+?)\s*(?:Q lap|Avg lap|Pace|Best lap|$)'), 'duree_s': _duree(g(r'Length:\s*([0-9HhMmSsinec ]+?)(?:\s+(?:Best|Laps|Pace|Gap)|$)')),
        'ecart': g(r'Gap:\s*([-+]?\S+(?:\s+laps?)?)'), 'meilleur': _temps2(g(r'Best lap:\s*(\S+)')), 'moyen': _temps2(g(r'Avg lap:\s*(\S+)')),
        'incidents': g(r'^\s*Incidents:\s*(\d+)', int), 'arrets': 0 if re.search(r'PIT STOPS[\s\S]{0,200}?\bNone\b', t) else None, 'perdu_incidents': None,
    }
    if d['incidents'] is None: d['incidents'] = g(r'Incident points:\s*(\d+)', int)
    res = re.search(r'Result:\s*P(\d+)\s*\S+\s*P(\d+)', t)
    if res:
        d['depart'] = d['depart'] or int(res.group(1)); d['arrivee'] = d['arrivee'] or int(res.group(2))
    m = re.search(r'LOST TO INCIDENTS[^\n]*\n\s*(.+)', t)
    if m:
        vals = re.findall(r'(\d+(?:[.,]\d+)?)\s*s\b', m.group(1))
        if len(vals) >= 3: d['perdu_incidents'] = float(vals[2].replace(',', '.'))
        arr = re.search(r'(\d+)\s*stops?', t[m.start():m.end() + 200], re.I)
        if d['arrets'] is None and arr: d['arrets'] = int(arr.group(1))
    # série et circuit : « Série · Circuit » sur une ligne, ou « Série @ » puis « Circuit » à la ligne suivante
    d['serie'] = d['circuit'] = None
    lignes = [l.strip() for l in t.splitlines() if l.strip()]
    for k, l in enumerate(lignes[:12]):
        if '@' in l:
            a, b = l.split('@', 1); b = b.strip() or (lignes[k + 1] if k + 1 < len(lignes) else '')
            d['serie'], d['circuit'] = a.strip(' -·'), b; break
        mm = re.match(r'(.+?(?:by|Series|Cup|Challenge|Fixed|Open|Trophy|Meister|League).*?)\s+[-·•]\s+(.+)$', l)
        if mm and not re.search(r'Finish|Quali', l): d['serie'], d['circuit'] = mm.group(1), mm.group(2); break
    if not d['circuit']:
        # en-tête mal découpé : on relit le haut de la carte seul
        im0 = Image.open(chemin).convert('RGB'); haut = _ocr_img(im0.crop((0, 0, im0.width, min(im0.height, 700))))
        hl = [l.strip() for l in haut.splitlines() if l.strip()]
        for k, l in enumerate(hl):
            if '@' in l:
                a, b = l.split('@', 1); b = b.strip() or (hl[k + 1] if k + 1 < len(hl) else '')
                d['serie'], d['circuit'] = a.strip(' -·'), b; break
        if d['arrivee'] is None: d['arrivee'] = g(r'Finish\s*P(\d+)', int, haut)
        if d['depart'] is None: d['depart'] = g(r'Quali(?:fying)?\s*P(\d+)', int, haut)
    if d['circuit']:
        c = re.sub(r'^(?:Fixed|Open|Americas|Legacy)\s*[:\-–—]\s*', '', d['circuit'].strip())
        c = re.split(r'\s*[—»\\|“”]', c)[0]
        d['circuit'] = c
        c = re.sub(r'\s+[^A-Za-z0-9()]*[a-z]{0,3}[^A-Za-z0-9()]*$', lambda x: '' if len(x.group(0).strip()) <= 4 else x.group(0), d['circuit'])
        c = re.sub(r'[^\w()\'.&-]+$', '', c).replace('Soeedway', 'Speedway').replace('Soeed', 'Speed')
        d['circuit'] = c.strip()
    # pénalités (bloc RACE INCIDENTS) : meatball = réparations obligatoires, Lucky Dog, renvoi en fond de peloton, drapeaux noirs
    # règles d'Alexis : Repairs needed = meatball ; Lucky Dog ; Passing on the inside = drapeau noir ;
    # excès de vitesse aux stands ou sortie des stands dangereuse = drapeau noir, ou renvoi en fond de peloton (EOL) si c'est sous drapeau jaune ;
    # Post-race (tours retirés après l'arrivée) : pas un drapeau
    pen = re.findall(r'Penalty:\s*(.+)', t)
    jaunes = _jaunes(Image.open(chemin), d.get('tours'))
    d['tours_jaunes'] = sorted(jaunes)
    d['meatball'] = d['lucky_dog'] = d['eol'] = d['noirs'] = 0
    for x in pen:
        if re.search(r'repair', x, re.I): d['meatball'] += 1
        elif re.search(r'lucky', x, re.I): d['lucky_dog'] += 1
        elif re.search(r'post.?race', x, re.I): continue
        elif re.search(r'end of|\beol\b|back of|tail|drop', x, re.I): d['eol'] += 1
        elif re.search(r'pit', x, re.I):
            tl = re.search(r'L\s?(\d+)', x)
            if tl and any(abs(int(tl.group(1)) - j) <= 2 for j in jaunes): d['eol'] += 1
            else: d['noirs'] += 1
        else: d['noirs'] += 1
    if d['tours'] and d['duree_s'] and d['tours'] > 20 and d['duree_s'] / d['tours'] < 8: d['tours'] = int(str(d['tours'])[:-1])
    from circuits_connus import normaliser
    d['circuit'] = normaliser(d['circuit'])
    d['dans_le_tour'] = _dans_le_tour(d['ecart'])
    d['contacts'], d['sorties'] = _cases(Image.open(chemin))
    # lignes du panneau RACE INCIDENTS, plus fiables que le comptage des cases quand elles sont lues
    def nb_l(motif):
        m = re.search(motif + r'\s*:?\s*(.+)', t, re.I)
        if not m: return None
        plus = re.search(r'\+\s?(\d+)\s*more', m.group(1))
        return len(re.findall(r'L\s?\d+', m.group(1))) + (int(plus.group(1)) if plus else 0)
    for cle, motif in (('contacts', r'Car Contact'), ('sorties', r'Off Track'), ('contacts_murs', r'(?:Wall|Contact)(?! *Car)')):
        v = nb_l(motif)
        if v is not None and cle in d: d[cle] = v
    bf = nb_l(r'Black Flag')
    if bf is not None: d['drapeaux_noirs'] = bf
    return d

def lire_texte(section, entete=''):
    """Ancien format texte de RacePulse : un bloc par pilote (« ## 🏁 Pilote — **P5** (Quali P4) »)."""
    t = section; tout = entete + '\n' + section
    g = lambda motif, f=str, txt=None: (lambda m: f(m.group(1)) if m else None)(re.search(motif, txt or t, re.I | re.M))
    d = {'arrivee': g(r'\*\*P(\d+)\*\*', int), 'depart': g(r'Quali\s*P(\d+)', int),
         'tours': g(r'Laps Completed:\s*(\d+)', int), 'mene': g(r'Laps Led:\s*(\d+)', int) or 0,
         'voiture': g(r'Car:\s*(.+)'), 'meilleur': _temps2(g(r'Best Lap:\s*(\S+)')), 'moyen': _temps2(g(r'Average Lap:\s*(\S+)')),
         'ecart': g(r'Gap to Leader:\s*(.+)'), 'incidents': g(r'Incident points:\s*(\d+)', int) or 0}
    pit = g(r'Pitted:\s*(.+)'); d['arrets'] = len([x for x in re.findall(r'L(\d+)', pit or '') if x != '0']) if pit else 0
    def nb(l):
        if not l: return 0
        tot = re.search(r'\[(\d+) total\]', l)
        return int(tot.group(1)) if tot else len(re.findall(r'L\d+', l)) + sum(int(x) for x in re.findall(r'\+(\d+) more', l))
    d['contacts'] = nb(g(r'Car Contact:\s*(.+)')); d['sorties'] = nb(g(r'Off Track:\s*(.+)'))
    lien = re.search(r'\[([^\]]+?)\s*@\s*([^\]]+)\]\((https?://[^)]*subsessionid=(\d+))', tout)
    if lien: d['serie'], d['circuit'], d['subsession'] = lien.group(1).strip(), lien.group(2).strip(), lien.group(4)
    else: d['serie'] = d['circuit'] = d['subsession'] = None
    ts = re.search(r'<t:(\d+)', tout)
    if ts:
        import datetime
        dt = datetime.datetime.fromtimestamp(int(ts.group(1)), datetime.timezone.utc); d['date'], d['heure'] = dt.strftime('%Y-%m-%d'), dt.strftime('%H:%M')
    d['duree_s'] = _duree(re.search(r'Race length:\s*(.+)', tout).group(1).replace('hour', 'h').replace('minute', 'min').replace('second', 's')) if re.search(r'Race length:', tout) else None
    d['partants'] = (lambda m: int(m.group(1)) if m else None)(re.search(r'Entries:\s*(\d+)', tout))
    d['sof'] = (lambda m: int(m.group(1)) if m else None)(re.search(r'SoF:\s*(\d+)', tout))
    d['dans_le_tour'] = _dans_le_tour(d['ecart']); d['perdu_incidents'] = None
    return d

if __name__ == '__main__':
    import sys, json
    print(json.dumps(lire(sys.argv[1]), ensure_ascii=False, indent=1))
