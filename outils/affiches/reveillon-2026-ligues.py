#!/usr/bin/env python3
"""Affiches « Bon réveillon 2027 » pour les Discord de la GTA et de la WCNL (FR et EN), 1080 × 1350,
dans le thème propre de chaque ligue (fond figé du fond animé du site, cadres néon). Rendu par Playwright."""
import asyncio, pathlib
from playwright.async_api import async_playwright

SITE = pathlib.Path('/home/claude/meatball-mc')
F = '/home/claude/fnt/node_modules/@fontsource/'
SORTIE = SITE / 'assets/affiches'

LIGUES = {
  'gta': dict(fond='#070208', image='fond-affiche-gta.jpg', neon='#FF1F8E', bord='rgba(255,31,142,.85)', lueur='rgba(255,31,142,.3)',
              trait='#FF1F8E', a1='#FF1F8E', a2='#FF7A1A', k='#FF4FD8', cadre='rgba(7,2,8,.8)', logo='gta-logo.jpg', rond=True,
              feux=['#FF1F8E', '#FF7A1A', '#FF4FD8'], lien='MEATBALL-MC.FR/#GTA', nom='Gen6 Thunder Association'),
  'wcnl': dict(fond='#02060e', image='fond-affiche-wcnl.jpg', neon='#1EA8FF', bord='rgba(30,168,255,.85)', lueur='rgba(30,168,255,.3)',
               trait='#FF7A00', a1='#FF7A00', a2='#FFB020', k='#5CC8FF', cadre='rgba(2,6,14,.8)', logo='wcnl-logo.jpg', rond=False,
               feux=['#1EA8FF', '#FF7A00', '#FFB020'], lien='MEATBALL-MC.FR/#WCNL', nom='WCNL'),
}
TEXTES = {
  ('gta', 'fr'): dict(t1='Bon', t2='réveillon', h="Merci pour ce début de saison, les pilotes\u00a0!",
                      p="Toute la Gen6 Thunder Association vous souhaite un bon réveillon et une belle année 2027. On se retrouve <b>lundi 4 janvier à Charlotte</b> pour la manche 3.",
                      date='31 DÉCEMBRE 2026'),
  ('gta', 'en'): dict(t1='Happy', t2='New Year', h="Thanks for a great start to the season, drivers!",
                      p="The whole Gen6 Thunder Association wishes you a happy New Year's Eve and a great 2027. See you on <b>Monday, January 4 at Charlotte</b> for round 3.",
                      date='DECEMBER 31, 2026'),
  ('wcnl', 'fr'): dict(t1='Bon', t2='réveillon', h="Merci d'être de l'aventure, les pilotes\u00a0!",
                       p="Toute la WCNL vous souhaite un bon réveillon et une belle année 2027. Rendez-vous <b>vendredi 8 janvier à Chicagoland</b> pour la première manche.",
                       date='31 DÉCEMBRE 2026'),
  ('wcnl', 'en'): dict(t1='Happy', t2='New Year', h="Thanks for being part of the ride, drivers!",
                       p="The whole WCNL wishes you a happy New Year's Eve and a great 2027. See you on <b>Friday, January 8 at Chicagoland</b> for round 1.",
                       date='DECEMBER 31, 2026'),
}

def feu(x, y, r, c, n=14):
    """Feu d'artifice : rayons en pointillés autour d'un centre, avec quelques étincelles."""
    import math
    s = f'<g transform="translate({x} {y})" stroke="{c}" stroke-linecap="round" fill="{c}" style="filter:drop-shadow(0 0 6px {c})">'
    for i in range(n):
        a = 2 * math.pi * i / n
        x1, y1, x2, y2 = math.cos(a) * r * .32, math.sin(a) * r * .32, math.cos(a) * r, math.sin(a) * r
        s += f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke-width="{r*.05:.1f}" stroke-dasharray="{r*.14:.1f} {r*.08:.1f}"/>'
        s += f'<circle cx="{math.cos(a + .2) * r * 1.12:.1f}" cy="{math.sin(a + .2) * r * 1.12:.1f}" r="{r*.03:.1f}"/>'
    return s + f'<circle r="{r*.07:.1f}"/></g>'

def page(lg, langue):
    L, T = LIGUES[lg], TEXTES[(lg, langue)]
    a = f'file://{SITE}/assets/'
    feux = feu(880, 430, 80, L['feux'][0]) + feu(150, 640, 70, L['feux'][1], 12) + feu(960, 760, 55, L['feux'][2], 10) + feu(700, 120, 40, L['feux'][1], 10)
    confettis = ''.join(f'<rect x="{x}" y="{y}" width="14" height="7" rx="2" fill="{c}" transform="rotate({r} {x} {y})"/>'
                        for x, y, r, c in [(420, 210, 30, L['a2']), (980, 520, -20, L['a1']), (90, 470, 60, L['k']), (560, 560, -40, L['a2']),
                                           (330, 820, 15, L['a1']), (1010, 980, 50, L['k']), (60, 900, -30, L['a2'])])
    if lg == 'gta':
        heros = f'<img class="perso" src="{a}gta-pub/images/spots/gta_perso.webp">'
    else:
        heros = f'<img class="grandlogo" src="{a}wcnl-logo.jpg">'
    coin = f"linear-gradient(113deg, transparent calc(50% - 2px), {L['trait']} calc(50% - 2px), {L['trait']} calc(50% + 2px), transparent calc(50% + 2px))"
    # police propre à chaque ligue pour les titres : GTA = style GTA (Passion One Black, proche de Pricedown, licence libre OFL) ;
    # WCNL = Racing Sans One (italique « course » des années 90, licence libre OFL), le corps du texte reste en Inter
    pol = {'gta': ('Style GTA', 'passion-one/files/passion-one-latin-900-normal.woff2', 900, 'normal'),
           'wcnl': ('Style WCNL', 'racing-sans-one/files/racing-sans-one-latin-400-normal.woff2', 400, 'normal')}[lg]
    nom, fichier, poids, styl = pol
    tailles = {'gta': (168, 160 if langue == 'fr' else 150, 190, 52), 'wcnl': (150, 140 if langue == 'fr' else 128, 170, 46)}[lg]
    style_gta = (
        "@font-face{font-family:'%s';font-weight:%d;src:url(file://%s%s)}\n" % (nom, poids, F, fichier)
        + ".titre{font-family:'%s',sans-serif;font-style:%s;font-weight:%d;line-height:.92;letter-spacing:.01em}\n" % (nom, styl, poids)
        + ".titre .l1{font-size:%dpx}\n.titre .l2{font-size:%dpx}\n" % (tailles[0], tailles[1])
        + ".an{font-family:'%s',sans-serif;font-style:%s;font-weight:%d;font-size:%dpx}\n" % (nom, styl, poids, tailles[2])
        + ".carte h2{font-family:'%s',sans-serif;font-style:%s;font-weight:%d;font-size:%dpx;letter-spacing:.01em}\n" % (nom, styl, poids, tailles[3])
        + ".tete .n,.tete .s,.pied{font-family:'%s',sans-serif;font-weight:%d;letter-spacing:.08em}\n" % (nom, poids)
        + {'gta': "@font-face{font-family:'Corps GTA';font-weight:500;src:url(file://%soswald/files/oswald-latin-500-normal.woff2)}\n"
                  ".carte p{font-family:'Corps GTA',sans-serif;font-weight:500;font-size:36px;line-height:1.32;letter-spacing:.01em;color:#fff}\n" % F,
           'wcnl': "@font-face{font-family:'Corps WCNL';font-weight:700;font-style:italic;src:url(file://%sbarlow-condensed/files/barlow-condensed-latin-700-italic.woff2)}\n"
                   ".carte p{font-family:'Corps WCNL',sans-serif;font-weight:700;font-style:italic;font-size:38px;line-height:1.25;color:#fff}\n" % F}[lg]
        + ".carte p b{font-weight:inherit}\n")
    return f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:'Outfit';font-weight:600;src:url(file://{F}outfit/files/outfit-latin-600-normal.woff2)}}
@font-face{{font-family:'Outfit';font-weight:800;src:url(file://{F}outfit/files/outfit-latin-800-normal.woff2)}}
@font-face{{font-family:'Outfit';font-weight:900;src:url(file://{F}outfit/files/outfit-latin-900-normal.woff2)}}
@font-face{{font-family:'Inter';font-weight:500;src:url(file://{F}inter/files/inter-latin-500-normal.woff2)}}
@font-face{{font-family:'Inter';font-weight:600;src:url(file://{F}inter/files/inter-latin-600-normal.woff2)}}
@font-face{{font-family:'Saira Condensed';font-weight:700;src:url(file://{F}saira-condensed/files/saira-condensed-latin-700-normal.woff2)}}
*{{margin:0;box-sizing:border-box}}
body{{width:1080px;height:1350px;overflow:hidden;background:{L['fond']} url({a}{L['image']}) center/cover;color:#fff;font-family:'Outfit',sans-serif;position:relative}}
svg.deco{{position:absolute;inset:0;width:1080px;height:1350px}}
.tete{{position:absolute;left:64px;top:60px;display:flex;align-items:center;gap:22px}}
.tete img{{width:116px;height:116px;object-fit:cover;border-radius:{'50%' if L['rond'] else '22px'};box-shadow:0 0 0 2px {L['bord']},0 0 22px {L['lueur']}}}
.tete .n{{font:700 30px 'Saira Condensed',sans-serif;letter-spacing:.16em;text-transform:uppercase;color:{L['k']}}}
.tete .s{{font:700 22px 'Saira Condensed',sans-serif;letter-spacing:.2em;color:#e3dbe9;margin-top:2px}}
.titre{{position:absolute;left:58px;top:225px;font-weight:900;font-style:italic;line-height:.95}}
.titre .l1{{font-size:150px;filter:drop-shadow(0 6px 18px rgba(0,0,0,.5))}}
.titre .l2{{font-size:{'150px' if langue == 'fr' else '138px'};background:linear-gradient(90deg,{L['a1']},{L['a2']});-webkit-background-clip:text;background-clip:text;color:transparent;padding-right:.12em;filter:drop-shadow(0 0 18px {L['lueur']})}}
.an{{position:absolute;right:70px;top:150px;font:italic 900 170px 'Outfit',sans-serif;color:transparent;-webkit-text-stroke:5px {L['a2']};filter:drop-shadow(0 0 14px {L['a2']});transform:rotate(-6deg)}}
.perso{{position:absolute;right:10px;bottom:250px;height:560px;filter:drop-shadow(0 18px 24px rgba(0,0,0,.6))}}
.grandlogo{{position:absolute;right:90px;bottom:470px;width:350px;height:350px;object-fit:cover;border-radius:44px;box-shadow:0 0 0 3px {L['bord']},0 0 60px {L['lueur']},0 24px 40px rgba(0,0,0,.6);transform:rotate(4deg)}}
.carte{{position:absolute;left:52px;right:52px;bottom:130px;padding:40px 44px 40px;border-radius:22px;border:2px solid {L['bord']};box-shadow:0 0 26px {L['lueur']};
  background:{coin} right 30px top 0/16px 36px no-repeat,{coin} right 52px top 0/12px 26px no-repeat,{L['cadre']}}}
.carte h2{{font:italic 900 46px/1.1 'Outfit',sans-serif;margin-bottom:16px}}
.carte p{{font:500 30px/1.45 'Inter',sans-serif;color:#eee}}
.carte p b{{font-weight:600;color:{L['a2']}}}
.pied{{position:absolute;left:64px;right:64px;bottom:54px;display:flex;justify-content:space-between;font:700 26px 'Saira Condensed',sans-serif;letter-spacing:.22em;color:#d6dbe6}}
.pied .d{{color:{L['a2']}}}
{style_gta}</style></head><body>
<svg class="deco" viewBox="0 0 1080 1350">{feux}{confettis}</svg>
<div class="tete"><img src="{a}{L['logo']}"><div><div class="n">{L['nom']}</div><div class="s">{'SAISON 1' if langue == 'fr' else 'SEASON 1'}</div></div></div>
<div class="an">2027</div>
{heros}
<div class="titre"><div class="l1">{T['t1']}</div><div class="l2">{T['t2']}</div></div>
<div class="carte"><h2>{T['h']}</h2><p>{T['p']}</p></div>
<div class="pied"><span>{L['lien']}</span><span class="d">{T['date']}</span></div>
</body></html>'''

async def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={'width': 1080, 'height': 1350})
        for lg in LIGUES:
            for langue in ('fr', 'en'):
                f = pathlib.Path(f'/home/claude/rev/{lg}-{langue}.html'); f.write_text(page(lg, langue), encoding='utf-8')
                await pg.goto(f'file://{f}'); await pg.wait_for_timeout(700)
                await pg.screenshot(path=str(SORTIE / f'reveillon-2026-{lg}-{langue}.png'))
        await b.close()

asyncio.run(main())
