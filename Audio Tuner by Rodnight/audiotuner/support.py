#!/usr/bin/env python3
# Support screen for Display Tuner by Rtecno3D: draws the donation QR codes straight on the framebuffer.
import os

QRS = [('Buy Me a Coffee', 'https://www.buymeacoffee.com/rtecno3d', ['11111110010001100110001111111', '10000010101100101000001000001', '10111010110100000001101011101', '10111010101000100100101011101', '10111010001111000011101011101', '10000010001101101000001000001', '11111110101010101010101111111', '00000000101001011001100000000', '10000010100110100110011001110', '10111100101000110111000110110', '00101111010010010100110000000', '10010100111110111011101101000', '00101011001001101000101100001', '00010001010011111011111010011', '10111110001101111110100101100', '00101100001101111001111110101', '10101011010100110100000101100', '10101100011000011111111110111', '11110110111111110001010001001', '10010100000110101000010110000', '10101011011000010100111110111', '00000000101011010110100011000', '11111110011111110001101011100', '10000010001101001001100010010', '10111010001101010011111111001', '10111010011111011111010101101', '10111010001100010101011111110', '10000010011001011000010101101', '11111110110111111101000111100']), ('LivePix (Pix)', 'https://livepix.gg/remixeddreams', ['11111110001001110111101111111', '10000010000001111010101000001', '10111010110101010000101011101', '10111010111000110101001011101', '10111010100000011101101011101', '10000010111100000010101000001', '11111110101010101010101111111', '00000000110110101010100000000', '10111110010110001100001111100', '10011101000101110011101110001', '11011011100111111000010110000', '11100001100111010001010111010', '10110111010100110100100001100', '11100101001000011011111110001', '01100111001110000000111001100', '10101001110000101011100110010', '10110111001100000101000101100', '11100101001011110011001110101', '10000110010001111000111110100', '10111000100111000011110000010', '10100110000000111100111110111', '00000000101110001000100011111', '11111110011100011111101011100', '10000010101010111011100010010', '10111010100000000100111110110', '10111010110111101011110001111', '10111010101101011001011111110', '10000010001101110000101011010', '11111110111110010101011100100'])]

def _ler(p, padrao):
    try:
        return open(p).read().strip()
    except OSError:
        return padrao

def geometria():
    base = "/sys/class/graphics/fb0/"
    w, h = (int(v) for v in _ler(base + "virtual_size", "640,480").split(","))
    bpp = int(_ler(base + "bits_per_pixel", "32"))
    stride = int(_ler(base + "stride", str(w * bpp // 8)))
    px, py = (int(v) for v in _ler(base + "pan", "0,0").split(","))
    return w, h, bpp, stride, px, py

def _cor(bpp, branco):
    if bpp == 16:
        return b"\xff\xff" if branco else b"\x00\x00"
    if bpp == 24:
        return b"\xff\xff\xff" if branco else b"\x00\x00\x00"
    return b"\xff\xff\xff\xff" if branco else b"\x00\x00\x00\xff"

def desenhar(fb, geo, x0, y0, linhas, esc, borda=4):
    w, h, bpp, stride, px, py = geo
    n = len(linhas) + 2 * borda
    for r in range(n):
        lr = r - borda
        linha = b"".join((_cor(bpp, not (0 <= lr < len(linhas) and 0 <= c - borda < len(linhas) and linhas[lr][c - borda] == "1")) * esc)
                         for c in range(n))
        for k in range(esc):
            y = y0 + r * esc + k
            if 0 <= y < h:
                fb.seek((py + y) * stride + (px + x0) * (bpp // 8))
                fb.write(linha[: max(0, (w - x0)) * (bpp // 8)])

def mostrar(top_px):
    """Draw both QR codes side by side below top_px. Returns (x_centers, bottom_px) or None."""
    try:
        geo = geometria()
        w, h = geo[0], geo[1]
        n = max(len(q[2]) for q in QRS) + 8
        esc = max(2, min((w // 2 - 20) // n, (h - top_px - 50) // n))
        lado = n * esc
        gap = (w - 2 * lado) // 3
        xs = [gap, 2 * gap + lado]
        with open("/dev/fb0", "r+b", buffering=0) as fb:
            for x, (_, _, linhas) in zip(xs, QRS):
                desenhar(fb, geo, x, top_px, linhas, esc)
        return [x + lado // 2 for x in xs], top_px + lado, geo
    except Exception:
        return None
