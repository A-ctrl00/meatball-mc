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

def lire(chemin):
    t = _ocr(chemin)
    g = lambda motif, f=str: (lambda m: f(m.group(1)) if m else None)(re.search(motif, t, re.I | re.M))
    num = lambda s: int(re.sub(r'\D', '', s)) if s and re.sub(r'\D', '', s) else None
    d = {
        'arrivee': g(r'Finish\s*P(\d+)', int), 'depart': g(r'Qualifying\s*P(\d+)', int),
        'serie_circuit': g(r'^(.*?(?:by|Series|Cup|Challenge|Fixed|Open|Trophy).*?)\s*$'),
        'date': g(r'(\d{4}-\d{2}-\d{2})'), 'heure': g(r'\d{4}-\d{2}-\d{2}\s+(\d{1,2}:\d{2})'),
        'partants': g(r'Entries:\s*(\d+)', int), 'sof': g(r'SoF:\s*(\d+)', int), 'tours': g(r'Laps:\s*(\d+)', int),
        'voiture': g(r'Car:\s*(.+?)\s*(?:Q lap|$)'), 'duree': g(r'Length:\s*([0-9hms ]+)'),
        'ecart': g(r'Gap:\s*(\S+(?:\s+laps?)?)'), 'meilleur': _temps(g(r'Best lap:\s*(\S+)')), 'moyen': _temps(g(r'Avg lap:\s*(\S+)')),
        'incidents': g(r'Incidents:\s*(\d+)', int) if g(r'Incidents:\s*(\d+)', int) is not None else g(r'Incident points:\s*(\d+)', int),
        'arrets': 0 if re.search(r'PIT STOPS[\s\S]{0,200}?\bNone\b', t) else None,
        'perdu_incidents': None,
    }
    m = re.search(r'LOST TO INCIDENTS[^\n]*\n\s*(.+)', t)
    if m:
        vals = re.findall(r'(\d+(?:[.,]\d+)?)\s*s\b', m.group(1))
        if len(vals) >= 3: d['perdu_incidents'] = float(vals[2].replace(',', '.'))
        arr = re.search(r'(\d+)\s*(?:stops?|arr)', m.group(1) + ' ' + t[m.end():m.end() + 80], re.I)
        if d['arrets'] is None and arr: d['arrets'] = int(arr.group(1))
    if d['serie_circuit'] and ' - ' in d['serie_circuit'].replace('·', '-'):
        s, c = d['serie_circuit'].replace('·', '-').rsplit(' - ', 1); d['serie'], d['circuit'] = s.strip(), re.sub(r'\s+\S$', '', c.strip())
    else:
        d['serie'] = d['circuit'] = None
    del d['serie_circuit']
    if d['duree']:
        h = re.search(r'(\d+)\s*h', d['duree']); mi = re.search(r'(\d+)\s*m', d['duree']); s = re.search(r'(\d+)\s*s', d['duree'])
        d['duree_s'] = (int(h.group(1)) * 3600 if h else 0) + (int(mi.group(1)) * 60 if mi else 0) + (int(s.group(1)) if s else 0)
    d['dans_le_tour'] = bool(d['ecart'] and not re.search(r'lap|tour|L\b', d['ecart'], re.I))
    d['contacts'], d['sorties'] = _cases(Image.open(chemin))
    return d

if __name__ == '__main__':
    import sys, json
    print(json.dumps(lire(sys.argv[1]), ensure_ascii=False, indent=1))
