"""Fabrique les versions détourées (fond transparent) des rendus de voitures.

    python3 outils/detourer.py            -> assets/detoure/voiture-….webp pour chaque assets/voiture-….jpg

Le cadre « Résultats » les utilise pour que les initiales et le numéro restent visibles
tout autour de la voiture. Relancer après chaque nouvelle voiture (Pillow, numpy, scipy).
Le fond est estimé autour de la voiture (dégradés et vignettage compris) ; sur les images
normalisées 1024×572, le sol est fixé au bas des pneus (y = 435) pour ne pas garder l'ombre.
"""
import glob
import os

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as nd

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fond(a, m):
    """Fond lisse : moyenne des pixels hors voiture, élargie jusqu'à couvrir la voiture."""
    H, W, _ = a.shape; k = 4
    sa = np.asarray(Image.fromarray(a.astype(np.uint8)).resize((W // k, H // k), Image.BILINEAR)).astype(float)
    sw = np.asarray(Image.fromarray(((~m) * 255).astype(np.uint8)).resize((W // k, H // k), Image.BILINEAR)).astype(float) / 255
    sw = (sw > 0.99).astype(float)
    out = np.zeros_like(sa); fait = np.zeros(sw.shape, bool)
    for sig in (3, 6, 12, 24, 48):
        num = np.dstack([nd.gaussian_filter(sa[..., c] * sw, sig, mode='nearest') for c in range(3)])
        den = nd.gaussian_filter(sw, sig, mode='nearest')
        ok = (den > 0.25) & ~fait
        out[ok] = num[ok] / den[ok, None]; fait |= ok
    out[~fait] = sa[~fait]
    return np.asarray(Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)).astype(float)

def detourer(chemin):
    a = np.asarray(Image.open(chemin).convert('RGB')).astype(float)
    H, W, _ = a.shape
    L = np.median(a[:, :24], axis=1); R = np.median(a[:, -24:], axis=1)
    t = np.linspace(0, 1, W)[None, :, None]
    bg = L[:, None, :] * (1 - t) + R[:, None, :] * t
    # sol : bas des pneus (435 sur les images normalisées 1024×572)
    sol = 437 if (W, H) == (1024, 572) else None
    for it in range(3):
        diff = np.abs(a - bg).max(2)
        if sol is None:
            cnt = (diff > 25).sum(1); top = int(np.argmax(cnt > 100)); y = top + 20
            while y < H - 1 and cnt[y] >= 30: y += 1
            sol = y
        m = diff > 16
        m[sol + 2:] = False
        m = nd.binary_closing(m, np.ones((9, 9)), iterations=2)
        m = nd.binary_fill_holes(m)
        lab, n = nd.label(m)
        if n > 1: m = lab == (np.argmax(nd.sum(m, lab, range(1, n + 1))) + 1)
        zone = nd.binary_dilation(m, np.ones((25, 25)))
        # le reflet sous la voiture ne sert pas à estimer le fond
        x = np.where(m.any(0))[0]
        if len(x): zone[sol - 4:min(H, sol + 90), max(0, x[0] - 10):x[-1] + 10] = True
        bg = fond(a, zone)
    diff = np.abs(a - bg).max(2)
    m = diff > 16
    m[sol + 2:] = False
    # carrosserie sombre proche du fond (arrière d'une voiture noire) : seuil plus bas, seulement près de la voiture
    pres = nd.binary_dilation(nd.binary_fill_holes(nd.binary_closing(m, np.ones((9, 9)), iterations=2)), np.ones((41, 41)))
    m |= (diff > 9) & pres
    m[sol + 2:] = False
    m = nd.binary_closing(m, np.ones((9, 9)), iterations=2)
    m = nd.binary_fill_holes(m)
    lab, n = nd.label(m)
    if n > 1:
        m = lab == (np.argmax(nd.sum(m, lab, range(1, n + 1))) + 1)
        m = nd.binary_fill_holes(m)
    corps = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))).astype(float) / 255
    reflet = np.clip((diff - 8) / 40, 0, 1)
    fondu = np.clip(1 - (np.arange(H) - sol) / 70, 0, 1)[:, None]; fondu[:sol] = 0
    x = np.where(m.any(0))[0]; lim = np.zeros(W); lim[x[0]:x[-1] + 1] = 1
    al = np.maximum(corps, reflet * fondu * 0.45 * lim[None, :])
    A = al[..., None]
    fg = np.where(A > 0.05, (a - bg * (1 - A)) / np.maximum(A, 1e-3), a)
    fg = np.where(corps[..., None] > 0.5, a, fg)
    return Image.fromarray(np.dstack([np.clip(fg, 0, 255), al * 255]).astype(np.uint8), 'RGBA')


if __name__ == '__main__':
    os.makedirs(os.path.join(RACINE, 'assets', 'detoure'), exist_ok=True)
    for f in sorted(glob.glob(os.path.join(RACINE, 'assets', 'voiture-*.jpg'))):
        o = os.path.join(RACINE, 'assets', 'detoure', os.path.basename(f)[:-4] + '.webp')
        detourer(f).save(o, 'WEBP', quality=86, method=6)
        print('détourée :', os.path.basename(o))
