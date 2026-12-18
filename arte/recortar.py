#!/usr/bin/env python3
"""Tira o fundo liso de uma ilustração gerada (arte/brutos/<nome>.png) e salva o recorte em arte/<nome>.png.

O fundo é a cor do canto (com tolerância): o que toca a borda e as manchas fechadas grandes. Do resto ficam os
pedaços grandes (personagem, auréola): faíscas soltas em volta somem, porque em ~70 px viram ruído. A borda ganha meia transparência
para não serrilhar. Uso: python3 arte/recortar.py kitsu [kaien selene ...] [--efeitos]
(--efeitos também salva os pedaços soltos em arte/efeitos/)
"""
import os
import sys

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf  # noqa: E402

PASTA = os.path.dirname(os.path.abspath(__file__))
TOLERANCIA = 38  # distância de cor até onde ainda é fundo
MARGEM = 8
FECHADA_MINIMA = 300  # pixels de uma mancha fechada para contar como fundo
TOLERANCIA_FECHADA = 8  # média da distância ao fundo na mancha fechada (o brilho perto da borda sobe o máximo)
EFEITO_MINIMO = 40  # pixels de um pedaço solto para virar efeito
PEDACO_MINIMO = 0.012  # fração do maior pedaço abaixo da qual o pedaço é faísca solta


def recortar(nome, efeitos=False):
    pb = GdkPixbuf.Pixbuf.new_from_file(os.path.join(PASTA, "brutos", nome + ".png")).add_alpha(False, 0, 0, 0)
    w, h, passo = pb.get_width(), pb.get_height(), pb.get_rowstride()
    px = bytearray(pb.get_pixels())
    bruto = bytes(px)
    fundo = px[0:3]

    def dist(i):
        return max(abs(px[i] - fundo[0]), abs(px[i + 1] - fundo[1]), abs(px[i + 2] - fundo[2]))

    def dist_bruto(i):
        return max(abs(bruto[i] - fundo[0]), abs(bruto[i + 1] - fundo[1]), abs(bruto[i + 2] - fundo[2]))

    # 1. o fundo: manchas da cor do fundo. As que tocam a borda são fundo; as fechadas (miolo de auréola, vão entre
    #    braço e cabelo) também, se forem grandes e bem rentes à cor do fundo, para não comer roupa clara.
    eh_fundo = bytearray(w * h)
    visto = bytearray(w * h)
    for inicio in range(w * h):
        if visto[inicio] or dist((inicio // w) * passo + (inicio % w) * 4) > TOLERANCIA:
            continue
        mancha, pilha, borda, soma = [], [inicio], False, 0
        visto[inicio] = 1
        while pilha:
            k = pilha.pop()
            mancha.append(k)
            x, y = k % w, k // w
            borda = borda or x in (0, w - 1) or y in (0, h - 1)
            soma += dist(y * passo + x * 4)
            for nk in ((k + 1) if x + 1 < w else -1, (k - 1) if x else -1, k + w if y + 1 < h else -1, k - w if y else -1):
                if nk >= 0 and not visto[nk] and dist((nk // w) * passo + (nk % w) * 4) <= TOLERANCIA:
                    visto[nk] = 1
                    pilha.append(nk)
        if borda or (len(mancha) >= FECHADA_MINIMA and soma / len(mancha) <= TOLERANCIA_FECHADA):
            for k in mancha:
                eh_fundo[k] = 1

    # 2. os pedaços que não são fundo: fica o personagem e o que for grande perto dele (auréola, chama solta);
    #    faíscas e flocos pequenos somem
    rotulo, tamanhos = [0] * (w * h), [0]
    for inicio in range(w * h):
        if eh_fundo[inicio] or rotulo[inicio]:
            continue
        atual = len(tamanhos)
        rotulo[inicio], pilha, n = atual, [inicio], 0
        while pilha:
            k = pilha.pop()
            n += 1
            x, y = k % w, k // w
            for nk in ((k + 1) if x + 1 < w else -1, (k - 1) if x else -1, k + w if y + 1 < h else -1, k - w if y else -1):
                if nk >= 0 and not eh_fundo[nk] and not rotulo[nk]:
                    rotulo[nk] = atual
                    pilha.append(nk)
        tamanhos.append(n)
    minimo = max(tamanhos) * PEDACO_MINIMO
    fica = {i for i, n in enumerate(tamanhos) if i and n >= minimo}

    # 3. transparência: fora dos pedaços que ficam some; na borda, meia transparência pela distância ao fundo
    x0, y0, x1, y1 = w, h, 0, 0
    for k in range(w * h):
        i = (k // w) * passo + (k % w) * 4
        if rotulo[k] not in fica:
            px[i + 3] = 0
            continue
        x, y = k % w, k // w
        x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
        vizinho_fundo = any(0 <= nx < w and 0 <= ny < h and eh_fundo[ny * w + nx]
                            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
        if vizinho_fundo:
            px[i + 3] = min(255, int(255 * dist(i) / 90))

    limpo = GdkPixbuf.Pixbuf.new_from_bytes(__import__("gi.repository.GLib", fromlist=["GLib"]).Bytes.new(bytes(px)),
                                            GdkPixbuf.Colorspace.RGB, True, 8, w, h, passo)
    x0, y0 = max(0, x0 - MARGEM), max(0, y0 - MARGEM)
    x1, y1 = min(w - 1, x1 + MARGEM), min(h - 1, y1 + MARGEM)
    recorte = limpo.new_subpixbuf(x0, y0, x1 - x0 + 1, y1 - y0 + 1).copy()
    destino = os.path.join(PASTA, nome + ".png")
    recorte.savev(destino, "png", [], [])
    print(f"{nome}: {recorte.get_width()}x{recorte.get_height()} -> {destino}")

    # 4. os pedaços soltos que saíram (faíscas, brasas, flocos) viram efeitos à parte: arte/efeitos/<nome>-<n>.png
    if not efeitos:
        return
    caixas = {}
    for k in range(w * h):
        r = rotulo[k]
        if r and r not in fica and tamanhos[r] >= EFEITO_MINIMO:
            x, y = k % w, k // w
            c = caixas.setdefault(r, [x, y, x, y])
            c[0], c[1], c[2], c[3] = min(c[0], x), min(c[1], y), max(c[2], x), max(c[3], y)
    os.makedirs(os.path.join(PASTA, "efeitos"), exist_ok=True)
    for n, (r, (ex0, ey0, ex1, ey1)) in enumerate(sorted(caixas.items(), key=lambda par: (par[1][1], par[1][0])), 1):
        ex0, ey0, ex1, ey1 = max(0, ex0 - 2), max(0, ey0 - 2), min(w - 1, ex1 + 2), min(h - 1, ey1 + 2)
        ew, eh = ex1 - ex0 + 1, ey1 - ey0 + 1
        pedaco = bytearray(ew * eh * 4)
        for y in range(ey0, ey1 + 1):
            for x in range(ex0, ex1 + 1):
                k, i, o = y * w + x, y * passo + x * 4, ((y - ey0) * ew + (x - ex0)) * 4
                pedaco[o:o + 3] = bruto[i:i + 3]
                if rotulo[k] == r:
                    pedaco[o + 3] = 255
                elif eh_fundo[k] and any(0 <= nx < w and 0 <= ny < h and rotulo[ny * w + nx] == r
                                         for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))):
                    pedaco[o + 3] = min(255, int(255 * dist_bruto(i) / 90))  # borda suave
        GLib = __import__("gi.repository.GLib", fromlist=["GLib"])
        efeito = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(pedaco)), GdkPixbuf.Colorspace.RGB, True, 8,
                                                 ew, eh, ew * 4)
        destino = os.path.join(PASTA, "efeitos", f"{nome}-{n}.png")
        efeito.savev(destino, "png", [], [])
        print(f"  efeito {destino} ({ew}x{eh})")


if __name__ == "__main__":
    nomes = [a for a in sys.argv[1:] if not a.startswith("-")]
    for n in nomes:
        recortar(n, efeitos="--efeitos" in sys.argv)
