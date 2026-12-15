#!/usr/bin/env python3
"""Gera os ícones sépia da agenda (icones/*.svg). Rode: python3 icones/gerar.py
Nomes: ui (botões e marcas), arma-<tipo>, escudo-<tipo>, slot-<espaço> e item-<suprimento>."""
import math
import os
import re

COR, REF = "#e6c88a", "#b8955a"
AQUI = os.path.dirname(os.path.abspath(__file__))


# traço: itens do inventário são mais grossos que a interface; os de linhas finas ou miúdos, mais ainda
TRACO_DOS_ITENS = 1.9
TRACO_REFORCADO = 2.2
FINOS = {"arma-adaga", "arma-arremesso", "arma-arpao", "arma-bastao", "arma-bengala", "arma-cinzel", "arma-funda",
         "arma-gemeas", "arma-foicinha", "arma-arco", "arma-besta", "arma-mangual", "arma-mangual2", "arma-lanca",
         "arma-lanca2", "arma-haste", "arma-estoque", "arma-espada", "arma-cetro", "arma-picareta", "arma-noulith",
         "arma-chakram", "arma-fuso", "arma-pincel", "arma-serrote", "slot-cinto", "slot-bracelete", "slot-brincos",
         "slot-amuleto", "slot-anel", "item-corda", "item-chave", "item-bomba", "escudo-lanterna", "escudo-orbe"}


def svg(corpo, traco=1.7):
    corpo = re.sub(r"@([0-9.]+)@", lambda m: f"{traco / float(m.group(1)):.2f}", corpo)  # traço certo dentro de grupos escalados
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" '
            f'stroke="{COR}" stroke-width="{traco}" stroke-linecap="round" stroke-linejoin="round">{corpo}</svg>\n')


def miolo(d, extra=""):
    return f'<path d="{d}" fill="{REF}" fill-opacity="0.28" {extra}/>'


def ponto(x, y, r=1.1):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{COR}" stroke="none"/>'


def linha(d):
    return f'<path d="{d}"/>'


def circulo(x, y, r, cheio=True):
    return f'<circle cx="{x}" cy="{y}" r="{r}"' + (f' fill="{REF}" fill-opacity="0.28"/>' if cheio else "/>")


# ---- cabo e lâmina em diagonal, base de várias armas
def espada(comp=1.0, guarda=3.2, fina=False):
    x1, y1 = 18.5, 5.5
    x0, y0 = 18.5 - 9 * comp, 5.5 + 9 * comp
    gx, gy = x0 + 0.7, y0 - 0.7
    c = linha(f"M{x1} {y1}L{x0:.1f} {y0:.1f}")
    c += linha(f"M{gx - guarda * .7:.1f} {gy - guarda * .7:.1f}L{gx + guarda * .7:.1f} {gy + guarda * .7:.1f}")
    c += linha(f"M{x0 - .7:.1f} {y0 + .7:.1f}L5.5 18.5")
    return c + ponto(5, 19, 1.3)


ARMAS = {
    "adaga": lambda: espada(.65, 2.2),
    "espada": lambda: espada(1.0, 3.0),
    "montante": lambda: espada(1.15, 4.2),
    "estoque": lambda: espada(1.1, 2.2) + circulo(10.2, 13.8, 2.4, False),
    "gemeas": lambda: linha("M18 6L9 15M6 18l3-3M6 6l9 9M18 18l-3-3") + ponto(9, 15, 1.2) + ponto(15, 15, 1.2),
    "cutelo": lambda: miolo("M5 19l7-7 7-7v6l-6 6z") + linha("M5 19l-1 1"),
    "cutelo2": lambda: miolo("M6 18l9-9 4-4v7l-4 4z") + linha("M6 18l-2 2"),
    "maca": lambda: circulo(15.5, 8.5, 4.2) + linha("M12.5 11.5L5 19") + ponto(15.5, 8.5, 1),
    "clava": lambda: miolo("M18 5.5c1.5 2-.5 5-3 7.5l-2.5 2.5-3-3L12 12c2.5-2.5 4-5.5 6-6.5z") + linha("M9.5 14.5L5 19"),
    "martelo": lambda: miolo("M11 4h8v6h-8z") + linha("M15 10v3M15 13L6 19") ,
    "picareta": lambda: linha("M4 9c4-5 12-5 16 0") + linha("M12 5.5V20") + ponto(4, 9) + ponto(20, 9),
    "machado": lambda: miolo("M12 6c4-3 8 0 8 3-3 1-6 1-8-1z") + linha("M12 7L6 19"),
    "machadao": lambda: miolo("M12 5c-4-3-8 0-8 3 3 1 6 1 8-1zM12 5c4-3 8 0 8 3-3 1-6 1-8-1z") + linha("M12 6v14"),
    "lanca": lambda: miolo("M18 6l-2 5-4-3z") + linha("M13.5 9.5L5 19") ,
    "lanca2": lambda: miolo("M19 5l-1 5-4-4z") + linha("M15 9L5 19M8 13l3 3"),
    "haste": lambda: miolo("M12 4l2 3.5V11h-4V7.5z") + linha("M12 11v10M9 8H6l2 3M15 8h3l-2 3"),
    "mangual": lambda: linha("M5 19L11 13c1-1 2-1.5 3-1") + circulo(16.5, 8.5, 3.2) + ponto(16.5, 8.5, .9),
    "mangual2": lambda: linha("M5 19L10 14M10 14c1.5-2 2.5 1 4-1.5") + circulo(17, 8, 3.2) + linha("M17 3.6v1.2M20.9 8h-1.2M14.2 5.2l.8.8"),
    "arco": lambda: linha("M7 4c8 3 8 13 0 16") + linha("M7 4v16") + linha("M5 12h14M16.5 9.5L19 12l-2.5 2.5"),
    "besta": lambda: linha("M4 8c5 3 11 3 16 0") + linha("M12 7.5V20M9.5 18l2.5 2 2.5-2"),
    "funda": lambda: linha("M6 18c-2-5 2-11 8-9") + circulo(16.5, 8, 2.6) + linha("M6 18l2-2"),
    "arremesso": lambda: miolo("M19 5l-1 4-3-3z") + linha("M16.5 7.5L5 19M5 19l-1 1"),
    "punhos": lambda: miolo("M7 10h10v7a3 3 0 0 1-3 3h-4a3 3 0 0 1-3-3z") + linha("M7 10V8a2 2 0 0 1 4 0M11 8a2 2 0 0 1 4 0v2"),
    "bengala": lambda: linha("M16 4a3 3 0 0 0-6 0") + linha("M16 4v1.5M13 7v13") + linha("M10 4a3 3 0 0 1 3 3"),
    "cetro": lambda: circulo(16.5, 7.5, 3.4) + linha("M14 10L5 19M16.5 3v1.5M20.5 7.5H19"),
    "globo": lambda: circulo(12, 12, 8) + linha("M4 12h16M12 4c-4 4-4 12 0 16M12 4c4 4 4 12 0 16"),
    "cinzel": lambda: miolo("M13 5l6 6-3 3-6-6z") + linha("M10 14L5 19"),
    "pincel": lambda: miolo("M14 6c3-2 5-2 5 0-1 3-3 5-6 6z") + linha("M13 12c-2 0-3 2-3 4-1 1-3 1-5 2 3 2 8 1 8-2"),
    "almofariz": lambda: miolo("M4 11h16c0 5-3 8-8 8s-8-3-8-8z") + linha("M14 10L19 4"),
    "panela": lambda: miolo("M5 10h14v6a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3z") + linha("M3 10h2M19 10h2M9 7c0-2 2-2 2-4M14 7c0-2 2-2 2-4"),
    "serrote": lambda: miolo("M4 8h16v5l-2 2-2-2-2 2-2-2-2 2-2-2-2 2-2-2z") + linha("M20 8l1-3"),
    "foicinha": lambda: linha("M18 5c-6-1-12 3-12 9") + linha("M18 5c-1 3-4 5-8 6") + linha("M6 14l-1 6"),
    "fuso": lambda: linha("M12 3v18") + miolo("M8 10h8l-2 4h-4z") + linha("M6 20h12"),
    "balanca": lambda: linha("M12 4v16M6 20h12M5 7h14") + linha("M5 7l-2.5 6h5zM19 7l-2.5 6h5z"),
    "noulith": lambda: circulo(12, 12, 4.2) + linha("M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1"),
    "chakram": lambda: circulo(12, 12, 8, False) + circulo(12, 12, 4, False) + linha("M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22"),
    "bastao": lambda: linha("M18.5 5.5L5.5 18.5") + linha("M8 16l2.5 2.5M12 12l2 2M15 9l2 2") ,
    "arpao": lambda: linha("M5 19L17 7") + miolo("M17 7l3-3-1 5z") + linha("M15 5l2 2M17 9l2 2"),
    "fogo": lambda: miolo("M12 3c1 4 5 5 5 10a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 1-3 0-6 1-9z"),
    "maldito": lambda: miolo("M6 4h12v8a6 6 0 0 1-12 0z") + ponto(9.5, 10.5, 1.5) + ponto(14.5, 10.5, 1.5) + linha("M10 16h4M12 14v2"),
}

ESCUDOS = {
    "broquel": lambda: circulo(12, 12, 8) + circulo(12, 12, 2.5) ,
    "escudo": lambda: miolo("M5 4h14v8c0 4-3 7-7 9-4-2-7-5-7-9z") + linha("M12 4v17M5 10h14"),
    "paves": lambda: miolo("M7 3h10v13c0 2-2.5 4-5 5-2.5-1-5-3-5-5z") + linha("M7 9h10"),
    "grimorio": lambda: miolo("M5 4h12a2 2 0 0 1 2 2v14H7a2 2 0 0 1-2-2z") + linha("M9 4v16M12 9h4M12 12h4"),
    "lanterna": lambda: miolo("M8 7h8l1 12H7z") + linha("M10 7V5h4v2M12 5V3") + miolo("M12 11c1 1.5 2 2 0 4-2-2-1-2.500 0-4z"),
    "orbe": lambda: circulo(12, 12, 7.5) + linha("M8.5 9.5c.5-1.500 1.500-2.500 3-3") + linha("M7 20h10"),
}

SLOTS = {
    "cabeca": lambda: miolo("M5 15a7 7 0 0 1 14 0v3H5z") + linha("M5 15h14M9 11h6"),
    "amuleto": lambda: linha("M6 4c0 8 3 11 6 11s6-3 6-11") + circulo(12, 17.5, 3.2) + ponto(12, 17.5, .9),
    "capa": lambda: miolo("M8 4h8l4 16H4z") + linha("M8 4c1 2 7 2 8 0M12 8v12"),
    "arma": lambda: espada(1.0, 3.0),
    "corpo": lambda: miolo("M8 4l-5 3 2 4 3-1v10h8V10l3 1 2-4-5-3c-1 2-5 2-6 0z"),
    "escudo": lambda: ESCUDOS["escudo"](),
    "luvas": lambda: miolo("M7 20v-6L5 9a1.400 1.400 0 0 1 2.600-1l1.400 3V5a1.400 1.400 0 0 1 2.800 0v5-6a1.400 1.400 0 0 1 2.800 0v6-4a1.400 1.400 0 0 1 2.800 0v8c0 3-2 6-5 6z"),
    "cinto": lambda: miolo("M3 9h18v6H3z") + miolo("M9.500 7h5v10h-5z") + linha("M12 10.500v3"),
    "anel": lambda: circulo(12, 14, 6, False) + miolo("M9 6l1.500-2h3L15 6l-3 3z"),
    "pes": lambda: miolo("M8 4h6v9l6 3v4H4v-5l4-2z") + linha("M4 17h16"),
    "pernas": lambda: miolo("M7 3h10l1 18h-5l-1-9-1 9H6z"),
    "brincos": lambda: linha("M12 3v3") + circulo(12, 8.5, 2.5) + linha("M12 11v3") + miolo("M12 14l3 3-3 4-3-4z"),
    "bracelete": lambda: miolo("M5 10h14v4H5z") + circulo(12, 12, 1.200, False) + linha("M7 10V8M17 10V8M7 14v2M17 14v2"),
}

ITENS = {
    "pocao": lambda: miolo("M10 3h4v5l4 8a3 3 0 0 1-2.700 4.300H8.700A3 3 0 0 1 6 16l4-8z") + linha("M9 3h6M8 14h8"),
    "bomba": lambda: circulo(11, 14, 6.500) + linha("M15 9l2.500-2.500M17.500 6.500l1-2.500M19 7.500l2-1M17 4.500l-.5-2") ,
    "fumaca": lambda: miolo("M7 17a4 4 0 0 1 .5-7.900A5 5 0 0 1 17 8.500a4 4 0 0 1 0 8.500z") + linha("M7 20h10"),
    "corda": lambda: linha("M6 18a4 4 0 0 1 0-6l5-5a4 4 0 0 1 6 0M18 6a4 4 0 0 1 0 6l-5 5a4 4 0 0 1-6 0") + linha("M9 15l6-6"),
    "chave": lambda: circulo(8, 8, 4) + linha("M11 11l9 9M16 16l2-2M13.500 13.500l2-2") ,
    "antidoto": lambda: linha("M12 21V9") + miolo("M12 14c-5 0-7-4-7-8 5 0 7 3 7 8zM12 11c5 0 7-3 7-7-5 0-7 3-7 7z"),
    "pedra": lambda: miolo("M4 15l3-7 6-3 6 4 1 6-5 4H8z") + linha("M7 8l4 4 8 0M11 12l-3 7"),
}

UI = {
    "sugerir": lambda: miolo("M7.500 4h9A3.500 3.500 0 0 1 20 7.500v9a3.500 3.500 0 0 1-3.500 3.500h-9A3.500 3.500 0 0 1 4 16.500v-9A3.500 3.500 0 0 1 7.500 4z")
        + ponto(9, 9, 1.2) + ponto(15, 9, 1.2) + ponto(12, 12, 1.2) + ponto(9, 15, 1.2) + ponto(15, 15, 1.2),
    "do-dia": lambda: circulo(12, 12, 9, False) + circulo(12, 12, 5) + ponto(12, 12, 1.300) + linha("M12 12l7-7M16.500 3.500l-.5 4.500 4.500-.5"),
    "ciclo": lambda: linha("M20 12a8 8 0 0 0-13.700-5.600L4 8.500M4 4v4.500h4.500M4 12a8 8 0 0 0 13.700 5.600l2.300-2.100M20 20v-4.500h-4.500"),
    "leituras": lambda: miolo("M12 6.500C10 5 7 4.500 3.500 5v13c3.500-.5 6.500 0 8.500 1.500z")
        + miolo("M12 6.500c2-1.500 5-2 8.500-1.500v13c-3.500-.5-6.500 0-8.500 1.500z") + linha("M12 6.500v13"),
    "sono": lambda: miolo("M20.500 14.500A8.500 8.500 0 1 1 9.500 3.500a7 7 0 0 0 11 11z") + linha("M16 4.500v3M14.500 6h3"),
    "hoje": lambda: miolo("M6.500 5h11A3 3 0 0 1 20.500 8v9.500a3 3 0 0 1-3 3h-11a3 3 0 0 1-3-3V8a3 3 0 0 1 3-3z") + linha("M3.500 10h17M8 3v4M16 3v4") + ponto(12, 15, 1.600),
    "ficha": lambda: circulo(12, 8, 4) + linha("M4.500 21c0-4.200 3.300-7 7.500-7s7.500 2.800 7.500 7"),
    "expedicao": lambda: miolo("M2.500 20l6.500-11 4 6.500 3-4.500 5.500 9z") + circulo(17.500, 6, 2, False),
    "habitos": lambda: circulo(12, 12, 9) + linha("M7.800 12.400l3 3 5.400-5.800"),
    "pessoas": lambda: miolo("M12 21.200C5.600 16.800 3 13.400 3 9.600A4.800 4.800 0 0 1 12 7.300 4.800 4.800 0 0 1 21 9.600c0 3.800-2.600 7.200-9 11.600z"),
    "estatisticas": lambda: miolo("M4.500 12h4v8h-4zM10 5h4v15h-4zM15.500 9h4v11h-4z") + linha("M3 20.500h18"),
    "chama": lambda: miolo("M12 21c-4 0-6.500-2.800-6.500-6.200 0-3 2-4.800 3.200-7C9.500 6.200 10 4.500 9.800 3c3.200 1.500 5.700 4.300 6 7.500.900-.600 1.500-1.600 1.700-2.800 1.200 1.800 1.500 3.500 1.500 5.500 0 3.600-2.700 5.800-7 5.800z") + linha("M12 21c-1.800 0-3-1.200-3-2.900 0-1.600 1.500-2.400 2-3.800 1.500.800 4 2.200 4 4.200 0 1.400-1 2.500-3 2.500z"),
    "treino": lambda: miolo("M5 7h2.500v10H5zM16.500 7H19v10h-2.500z") + linha("M7.500 12h9M2.500 10v4M21.500 10v4"),
    "dieta": lambda: miolo("M12 8.500c-2-1.500-6.500-1-6.500 4 0 4 2.500 8 4.500 8 1 0 1.500-.600 2-.600s1 .600 2 .600c2 0 4.500-4 4.500-8 0-5-4.500-5.500-6.500-4z") + linha("M12 8.500c0-2.300 1-3.800 3-4.800"),
    "energia": lambda: miolo("M13 2L5 13.500h6L10 22l9-12.500h-6z"),
    "cristal": lambda: miolo("M7 4h10l4 5-9 11L3 9z") + linha("M3 9h18M9 4l-2 5 5 11M15 4l2 5-5 11"),
    "chefe": lambda: linha("M5 5l14 14M19 5L5 19") + linha("M4 8l4-4M16 20l4-4M20 8l-4-4M8 20l-4-4"),
    "aviso": lambda: miolo("M12 3.500l10 17.500H2z") + linha("M12 10v5") + ponto(12, 18, 1),
    "coracao": lambda: miolo("M12 21.200C5.600 16.800 3 13.400 3 9.600A4.800 4.800 0 0 1 12 7.300 4.800 4.800 0 0 1 21 9.600c0 3.800-2.600 7.200-9 11.600z") + linha("M6.600 10.200a2.600 2.600 0 0 1 2.200-2.700"),
    "coracao-vazio": lambda: linha("M12 21.200C5.600 16.800 3 13.400 3 9.600A4.800 4.800 0 0 1 12 7.300 4.800 4.800 0 0 1 21 9.600c0 3.800-2.600 7.200-9 11.600z"),
    "estrela": lambda: miolo("M12 3l2.700 5.600 6.100.8-4.500 4.300 1.100 6.100L12 16.800 6.600 19.800l1.100-6.100L3.200 9.400l6.100-.8z"),
    "estrela-vazia": lambda: linha("M12 3l2.700 5.600 6.100.8-4.500 4.300 1.100 6.100L12 16.800 6.600 19.800l1.100-6.100L3.200 9.400l6.100-.8z"),
    "bandeira": lambda: linha("M6 21V4") + miolo("M6 5h12l-3 4 3 4H6z"),
    "reliquia": lambda: miolo("M12 2.500c.8 5 2.500 6.700 7.500 7.500-5 .8-6.700 2.500-7.500 7.500-.8-5-2.500-6.700-7.500-7.500 5-.8 6.700-2.500 7.500-7.500z") + ponto(19, 18, 1.100),
    "maldicao": lambda: miolo("M5 11a7 7 0 0 1 14 0c0 2.500-1 4-2.500 5V19h-9v-3C6 15 5 13.500 5 11z") + ponto(9.500, 11, 1.600) + ponto(14.500, 11, 1.600) + linha("M10.500 16v3M13.500 16v3"),
    "mochila": lambda: miolo("M7 8a5 5 0 0 1 10 0v11a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2z") + linha("M9 8h6M9.500 13h5v4h-5z M10 3V2h4v1"),
    "check": lambda: linha("M5 12.500l4.500 4.500L19 7"),
    "moeda": lambda: circulo(12, 12, 8.500) + linha("M12 7.500v9M9.500 10c0-1.200 1-2 2.500-2s2.500.8 2.500 2-1 1.800-2.500 2-2.500 1-2.500 2.200 1 2 2.500 2 2.500-.8 2.500-2"),
}

def girado(corpo, ang=45, esc=1.05, cx=12, cy=12):
    """Desenha-se a arma em pé (ponta para cima) e ela é girada para a diagonal, com o traço compensado."""
    return (f'<g transform="translate({cx} {cy}) rotate({ang}) scale({esc}) translate({-cx} {-cy})" '
            f'stroke-width="@{esc}@">{corpo}</g>')


def lamina(topo, base, meia=2.0):
    return miolo(f"M12 {topo}l{meia} 3V{base}h{-2 * meia}V{topo + 3}z")


def punho(de, ate, pomo=True):
    return linha(f"M12 {de}V{ate}") + (circulo(12, ate + 1.3, 1.2) if pomo else "")


def estrela(pontas, r_ext, r_int, cx=12, cy=12):
    pts = []
    for k in range(pontas * 2):
        r = r_ext if k % 2 == 0 else r_int
        a = math.pi * k / pontas - math.pi / 2
        pts.append(f"{cx + r * math.cos(a):.1f} {cy + r * math.sin(a):.1f}")
    return "M" + "L".join(pts) + "z"


def adaga_em_pe():
    return lamina(5, 13, 1.6) + linha("M9 13.5h6") + punho(13.5, 17.5)


ARMAS.update({
    "espada": lambda: girado(lamina(1.5, 15) + linha("M7 15.5h10") + punho(15.5, 19.5)),
    "adaga": lambda: girado(adaga_em_pe(), esc=1.3),
    "montante": lambda: girado(lamina(1, 16, 2.4) + linha("M6 16.5h12") + punho(16.5, 20)),
    "estoque": lambda: girado(linha("M12 1.5V15") + circulo(12, 17, 3, False) + linha("M12 20v2.5")),
    "gemeas": lambda: (girado(adaga_em_pe(), ang=-35, esc=1.05, cy=13) + girado(adaga_em_pe(), ang=35, esc=1.05, cy=13)),
    "cutelo": lambda: girado(miolo("M8 3h8v9a2 2 0 0 1-2 2H8z") + circulo(10.2, 5.6, 1, False) + linha("M12 14v8")),
    "cutelo2": lambda: girado(miolo("M9 2.5c6 0 8 5 6 12H9z") + linha("M12 14.5v7.500")),
    "clava": lambda: girado(miolo("M10 2h4l1.200 8-1.700 12h-3L8.800 10z")),
    "maca": lambda: girado(circulo(12, 6.500, 4) + linha("M12 2.500V1M8 6.500H6.500M16 6.500h1.500M12 10.500v11.500") + ponto(12, 6.500, 1)),
    "martelo": lambda: girado(miolo("M6 3h12v6H6z") + linha("M12 9v13"), esc=0.88),
    "mangual": lambda: girado(linha("M12 22V13c0-3 3-4 3-6") + circulo(15, 5, 3) + ponto(15, 5, .9), esc=0.88),
    "mangual2": lambda: girado(linha("M12 22V13c0-3 3-4 3-6") + circulo(15, 5, 2.500) + linha("M15 1v1.500M15 8.500V10M11 5h1.500M17.500 5H19M12.200 2.200l1 1M16.800 6.800l1 1"), esc=0.88),
    "picareta": lambda: girado(miolo("M2.500 11C5 4 19 4 21.500 11 17 8 7 8 2.500 11z") + linha("M12 7.500V22"), esc=0.88),
    "machado": lambda: girado(miolo("M12 3.500c3-2 7-1.500 8.500 1.500-1 4.500-4.500 6.500-8.500 7z") + linha("M12 2v20"), esc=0.88),
    "machadao": lambda: girado(miolo("M12 4c3-2 7-1.500 8.500 1.500C19.500 10 16 12 12 12zM12 4C9 2 5 2.500 3.500 5.500 4.500 10 8 12 12 12z") + linha("M12 2v20"), esc=0.88),
    "lanca": lambda: girado(miolo("M12 1.500c3 2.500 3 5.500 0 8-3-2.500-3-5.500 0-8z") + linha("M12 9.500V22")),
    "lanca2": lambda: girado(miolo("M12 1.500l2.500 4.500h2.500L14 10H10L7 6h2.500z") + linha("M12 10v12M9 12.500h6"), esc=0.88),
    "haste": lambda: girado(linha("M12 1.500V6") + miolo("M12 5c5 0 7.500 2.500 7.500 5.500-3-.5-5-.5-7.500 0z") + linha("M12 4v18M12 11.500H9"), esc=0.88),
    "arpao": lambda: girado(miolo("M12 1.500L15 7H9z") + linha("M9 7l-2.500 3.500M15 7l2.500 3.500M12 7v15")),
    "arremesso": lambda: girado(miolo("M12 1.500l2 4h-4z") + linha("M12 5.500V21M12 18l-2.500 3M12 18l2.500 3M12 14.500l-2 2.500M12 14.500l2 2.500")),
    "besta": lambda: miolo("M10.500 8h3v13h-3z") + linha("M3 6c3 5 15 5 18 0") + linha("M3 6l9 3 9-3") + linha("M12 9V3"),
    "funda": lambda: circulo(8, 16, 4, False) + linha("M8 12C8 5 17 3 19 8") + circulo(19, 8.500, 2.300) + linha("M12 16h3"),
    "punhos": lambda: "".join(circulo(x, 11.500, 2.800, False) for x in (6, 10.700, 15.400, 20)) + linha("M3.500 16.500h18M4 8h17"),
    "bengala": lambda: linha("M12 22V10C8 10 7 5 11 3.500 14 2.500 17 4.500 16 7.500"),
    "cetro": lambda: circulo(12, 7, 3.800) + linha("M12 10.800V22M12 1.500V3M6.500 7H5M19 7h-1.500M8 3l1 1M16 3l-1 1"),
    "bastao": lambda: girado(linha("M12 1.500v21") + miolo("M9.500 4h5v2.500h-5zM9.500 17.500h5V20h-5z")),
    "cinzel": lambda: girado(miolo("M10.500 1.500h3l.5 10-2 2-2-2z") + miolo("M9.500 14h5v8h-5z")),
    "pincel": lambda: girado(miolo("M12 1.500c2.500 3 3.500 6 3.500 9h-7c0-3 1-6 3.500-9z") + miolo("M9.500 10.500h5v3h-5z") + linha("M12 13.500V22")),
    "foicinha": lambda: miolo("M18.500 4C10 2.500 4.500 8 5.500 15.500l2.500-1C8 10 11 6.500 18.500 6.500z") + linha("M5.500 15.500L4 21"),
    "fuso": lambda: linha("M12 1.500v21") + miolo("M6.500 15c0-3.500 11-3.500 11 0s-11 3.500-11 0z") + linha("M9.800 5h4.400M10.200 8h3.600M10.800 11h2.400"),
    "chakram": lambda: miolo(estrela(8, 10, 7)) + circulo(12, 12, 3, False),
    "fogo": lambda: miolo("M3 7h17v4.500h-9L9.500 17H5.500l1.500-5.500H3z") + linha("M20 7v4.500") + ponto(7.500, 9.200, .9),
})

SLOTS_NOVOS = {
    "cabeca": lambda: miolo("M5 21v-8a7 7 0 0 1 14 0v8h-4v-4H9v4z") + linha("M9 12.500h6"),
    "capa": lambda: miolo("M8 3h8l4.500 18-8.500-3-8.500 3z") + circulo(12, 4.500, 1.400),
    "bracelete": lambda: miolo("M3.500 12c0-3.500 3.800-5.500 8.500-5.500s8.500 2 8.500 5.500-3.800 5.500-8.500 5.500-8.500-2-8.500-5.500z") + linha("M6.500 12c0-1.800 2.500-3 5.500-3s5.500 1.200 5.500 3") + circulo(12, 17.800, 1.600),
    "brincos": lambda: linha("M12 2.500c-2 0-3 1.200-3 2.500s1 2.500 3 2.500") + circulo(12, 10, 1.500, False) + miolo("M12 12l3 4-3 5-3-5z"),
}
ITENS_NOVOS = {
    "corda": lambda: miolo("M4 12a8 4.500 0 1 0 16 0a8 4.500 0 1 0-16 0") + linha("M7.500 12a4.500 2.500 0 1 0 9 0a4.500 2.500 0 1 0-9 0") + linha("M20 12c1.500 0 2.500 1.500 2 4"),
}
UI["novo-evento"] = lambda: miolo("M6.500 5h11A3 3 0 0 1 20.500 8v9.500a3 3 0 0 1-3 3h-11a3 3 0 0 1-3-3V8a3 3 0 0 1 3-3z") + linha("M3.500 10h17M8 3v4M16 3v4M12 12.500v5M9.500 15h5")
UI["loja"] = lambda: miolo("M3.500 9.500L5 4h14l1.500 5.500z") + linha("M3.500 9.500c0 2.200 2.200 2.200 2.800 0 .6 2.200 2.600 2.200 2.800 0 .2 2.200 2.600 2.200 2.800 0 .2 2.200 2.200 2.200 2.800 0 .6 2.200 2.800 2.200 2.800 0M5 12.500V20h14v-7.500") + miolo("M10 20v-4.500h4V20z")
UI["corpo"] = lambda: circulo(12, 5.500, 2.600, False) + miolo("M8.500 10 L15.500 10 L14.500 16 L9.500 16 Z") + linha("M12 9.500 L12 16") + linha("M7 11 L12 9.500 L17 11") + linha("M12 16 L8.500 21") + linha("M12 16 L15.500 21")
UI["fechar"] = lambda: linha("M6.500 6.500 L17.500 17.500 M17.500 6.500 L6.500 17.500")
UI["passe"] = lambda: miolo(estrela(5, 9.500, 4.200)) + circulo(12, 12, 1.200)
UI["financas"] = lambda: (miolo("M4 7.5h15.5v12H4z") + linha("M4 7.5V6.2a1.7 1.7 0 0 1 1.700-1.700H16v3M19.500 11h-4.200a2.500 2.500 0 0 0 0 5h4.200"))  # carteira
UI["configuracoes"] = lambda: miolo(estrela(8, 10.500, 8)) + circulo(12, 12, 3.200, False)
UI["skills"] = lambda: (linha("M11.200 11.200L17.200 7M11.200 15.800L16.400 18.400") + miolo(estrela(4, 6.800, 2, 8.500, 13.500))
                          + miolo(estrela(4, 3, 1, 19, 5.500)) + miolo(estrela(4, 2.600, .900, 18.500, 19)))  # constelação: a grande e duas menores
SLOTS.update(SLOTS_NOVOS)
ITENS.update(ITENS_NOVOS)
SLOTS["arma"] = lambda: ARMAS["espada"]()


GRUPOS = {"": UI, "arma-": ARMAS, "escudo-": ESCUDOS, "slot-": SLOTS, "item-": ITENS}

# ---- Caderno: desenhos próprios em caderno/, já a tinta (o app os prefere aos sépia recoloridos quando o tema é claro).
# Moeda, cristal e chama viram carimbos de caneta: contorno a tinta, hachura no lugar do miolo; a chama é o destaque (lacre).
TINTA, LACRE = "#2e2118", "#8f2227"


def a_tinta(corpo, cor=TINTA, traco=1.7):
    return svg(corpo, traco).replace(f'stroke="{COR}"', f'stroke="{cor}"', 1)


def hachura(d):
    return f'<path d="{d}" stroke-width="1"/>'


CADERNO = {
    "moeda": lambda: a_tinta('<circle cx="12" cy="12" r="8.8"/><circle cx="12" cy="12" r="6.9" stroke-width="0.9" '
                             'stroke-dasharray="1.1 1.4"/>' + linha("M14.300 9.600c-.3-.9-1.200-1.400-2.300-1.400-1.300 0-2.300.700-2.300 "
                                                                   "1.800 0 2.400 4.700 1.300 4.700 3.800 0 1.100-1 1.900-2.400 1.900-1.200 "
                                                                   "0-2.100-.6-2.400-1.500")),
    "cristal": lambda: a_tinta(linha("M7 4h10l4 5-9 11L3 9z") + linha("M3 9h18M9 4l-2 5 5 11M15 4l2 5-5 11")
                               + hachura("M5.4 11.2l2.3 2.8M6.6 10.1l3 3.7M14.6 10.6l-1.4 2.6")),
    "chama": lambda: a_tinta(linha("M12 21c-4 0-6.500-2.800-6.500-6.200 0-3 2-4.800 3.200-7C9.500 6.200 10 4.500 9.800 3c3.200 1.500 "
                                   "5.700 4.300 6 7.500.900-.600 1.500-1.600 1.700-2.800 1.200 1.800 1.500 3.500 1.500 5.500 0 3.600-2.700 "
                                   "5.800-7 5.800z")
                             + f'<path d="M12 21c-1.800 0-3-1.200-3-2.900 0-1.600 1.500-2.400 2-3.800 1.500.800 4 2.200 4 4.200 0 1.400-1 '
                               f'2.500-3 2.500z" fill="{LACRE}"/>', LACRE),
}


def gerar():
    n = 0
    for prefixo, grupo in GRUPOS.items():
        for nome, desenho in grupo.items():
            completo = f"{prefixo}{nome}"
            traco = TRACO_REFORCADO if completo in FINOS else TRACO_DOS_ITENS if prefixo else 1.7
            with open(os.path.join(AQUI, f"{completo}.svg"), "w", encoding="utf-8") as f:
                f.write(svg(desenho(), traco))
            n += 1
    os.makedirs(os.path.join(AQUI, "caderno"), exist_ok=True)
    for nome, desenho in CADERNO.items():
        with open(os.path.join(AQUI, "caderno", f"{nome}.svg"), "w", encoding="utf-8") as f:
            f.write(desenho())
        n += 1
    return n


if __name__ == "__main__":
    print(gerar(), "ícones")
