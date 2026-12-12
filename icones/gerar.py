#!/usr/bin/env python3
"""Gera os ícones sépia da agenda (icones/*.svg). Rode: python3 icones/gerar.py
Nomes: ui (botões e marcas), arma-<tipo>, escudo-<tipo>, slot-<espaço> e item-<suprimento>."""
import os

COR, REF = "#e6c88a", "#b8955a"
AQUI = os.path.dirname(os.path.abspath(__file__))


# traço: itens do inventário são mais grossos que a interface; os de linhas finas ou miúdos, mais ainda
TRACO_DOS_ITENS = 2.1
TRACO_REFORCADO = 2.6
FINOS = {"arma-adaga", "arma-arremesso", "arma-arpao", "arma-bastao", "arma-bengala", "arma-cinzel", "arma-funda",
         "arma-gemeas", "arma-foicinha", "arma-arco", "arma-besta", "arma-mangual", "arma-mangual2", "arma-lanca",
         "arma-lanca2", "arma-haste", "arma-estoque", "arma-espada", "arma-cetro", "arma-picareta", "arma-noulith",
         "arma-chakram", "arma-fuso", "arma-pincel", "arma-serrote", "slot-cinto", "slot-bracelete", "slot-brincos",
         "slot-amuleto", "slot-anel", "item-corda", "item-chave", "item-bomba", "escudo-lanterna", "escudo-orbe"}


def svg(corpo, traco=1.7):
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
    "sono": lambda: miolo("M20.500 14.500A8.500 8.500 0 1 1 9.500 3.500a7 7 0 0 0 11 11z") + linha("M16 4.500v3M14.500 6h3"),
    "hoje": lambda: miolo("M6.500 5h11A3 3 0 0 1 20.500 8v9.500a3 3 0 0 1-3 3h-11a3 3 0 0 1-3-3V8a3 3 0 0 1 3-3z") + linha("M3.500 10h17M8 3v4M16 3v4") + ponto(12, 15, 1.600),
    "ficha": lambda: circulo(12, 8, 4) + linha("M4.500 21c0-4.200 3.300-7 7.500-7s7.500 2.800 7.500 7"),
    "expedicao": lambda: miolo("M2.500 20l6.500-11 4 6.500 3-4.500 5.500 9z") + circulo(17.500, 6, 2, False),
    "habitos": lambda: circulo(12, 12, 9) + linha("M7.800 12.400l3 3 5.400-5.800"),
    "pessoas": lambda: miolo("M12 20.500s-7.500-4.600-7.500-10.300A4.200 4.200 0 0 1 12 7.700a4.200 4.200 0 0 1 7.500 2.500c0 5.700-7.500 10.300-7.500 10.300z"),
    "energia": lambda: miolo("M13 2L5 13.500h6L10 22l9-12.500h-6z"),
    "cristal": lambda: miolo("M7 4h10l4 5-9 11L3 9z") + linha("M3 9h18M9 4l-2 5 5 11M15 4l2 5-5 11"),
    "chefe": lambda: linha("M5 5l14 14M19 5L5 19") + linha("M4 8l4-4M16 20l4-4M20 8l-4-4M8 20l-4-4"),
    "aviso": lambda: miolo("M12 3.500l10 17.500H2z") + linha("M12 10v5") + ponto(12, 18, 1),
    "coracao": lambda: miolo("M12 20.500s-7.500-4.600-7.500-10.300A4.200 4.200 0 0 1 12 7.700a4.200 4.200 0 0 1 7.500 2.500c0 5.700-7.500 10.300-7.500 10.300z"),
    "coracao-vazio": lambda: linha("M12 20.500s-7.500-4.600-7.500-10.300A4.200 4.200 0 0 1 12 7.700a4.200 4.200 0 0 1 7.500 2.500c0 5.700-7.500 10.300-7.500 10.300z"),
    "estrela": lambda: miolo("M12 3l2.700 5.600 6.100.8-4.500 4.300 1.100 6.100L12 16.800 6.600 19.800l1.100-6.100L3.200 9.400l6.100-.8z"),
    "estrela-vazia": lambda: linha("M12 3l2.700 5.600 6.100.8-4.500 4.300 1.100 6.100L12 16.800 6.600 19.800l1.100-6.100L3.200 9.400l6.100-.8z"),
    "bandeira": lambda: linha("M6 21V4") + miolo("M6 5h12l-3 4 3 4H6z"),
    "reliquia": lambda: miolo("M12 2.500c.8 5 2.500 6.700 7.500 7.500-5 .8-6.700 2.500-7.500 7.500-.8-5-2.500-6.700-7.500-7.500 5-.8 6.700-2.500 7.500-7.500z") + ponto(19, 18, 1.100),
    "maldicao": lambda: miolo("M5 11a7 7 0 0 1 14 0c0 2.500-1 4-2.500 5V19h-9v-3C6 15 5 13.500 5 11z") + ponto(9.500, 11, 1.600) + ponto(14.500, 11, 1.600) + linha("M10.500 16v3M13.500 16v3"),
    "mochila": lambda: miolo("M7 8a5 5 0 0 1 10 0v11a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2z") + linha("M9 8h6M9.500 13h5v4h-5z M10 3V2h4v1"),
    "check": lambda: linha("M5 12.500l4.500 4.500L19 7"),
    "moeda": lambda: circulo(12, 12, 8.500) + linha("M12 7.500v9M9.500 10c0-1.200 1-2 2.500-2s2.500.8 2.500 2-1 1.800-2.500 2-2.500 1-2.500 2.200 1 2 2.500 2 2.500-.8 2.500-2"),
}

GRUPOS = {"": UI, "arma-": ARMAS, "escudo-": ESCUDOS, "slot-": SLOTS, "item-": ITENS}


def gerar():
    n = 0
    for prefixo, grupo in GRUPOS.items():
        for nome, desenho in grupo.items():
            completo = f"{prefixo}{nome}"
            traco = TRACO_REFORCADO if completo in FINOS else TRACO_DOS_ITENS if prefixo else 1.7
            with open(os.path.join(AQUI, f"{completo}.svg"), "w", encoding="utf-8") as f:
                f.write(svg(desenho(), traco))
            n += 1
    return n


if __name__ == "__main__":
    print(gerar(), "ícones")
