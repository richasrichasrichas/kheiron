"""Rotas da aba Números (Estatísticas, gráficos e insights) da página web. Veja web/CONTRATO.md.

GET /api/numeros  ->  {"hoje", "categorias": [{"nome", "numeros": [[rótulo, valor]], "leituras": [texto],
                       "graficos": [{"titulo", "tipo", "pontos": [[rótulo, valor]], "maximo", "minimo"}]}]}
A ordem e o conteúdo são os da tela de estatísticas do app (JanelaAvulsa.pagina_estatisticas): as categorias de
estatisticas(...) e graficos(...), mais os insights(...) e o Comparativo (elo e populações de referência).
O que é de classe GTK (a montagem da página e o desenho do Grafico) foi copiado em função pura aqui: _montar() e _grafico().
Só leitura: nada daqui grava dado nenhum (medidas do corpo não rendem recompensa)."""
import os
import time

_cache = {"assinatura": None, "quando": 0.0, "dados": None}
TEMPO_DO_CACHE = 4.0  # s: aguenta quem muda de aba várias vezes; o arquivo mudando derruba o cache na hora


def _assinatura(k, hoje):
    """Dia + (nome, mtime, tamanho) de cada arquivo da pasta de dados: se algo mudou, recalcula."""
    pasta = os.path.dirname(k.SONO)
    itens = []
    try:
        for nome in sorted(os.listdir(pasta)):
            try:
                st = os.stat(os.path.join(pasta, nome))
                itens.append((nome, st.st_mtime_ns, st.st_size))
            except OSError:
                pass
    except OSError:
        pass
    return (hoje.isoformat(), tuple(itens))


def _pares(linhas):
    return [[str(n), v if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)] for n, v in linhas]


def _grafico(g):
    """Cópia da leitura que a classe Grafico faz de (título, tipo, pontos, máximo, mínimo)."""
    titulo, tipo, pontos, maximo, *resto = g
    minimo = resto[0] if resto else 0
    pontos = [[str(n), float(v)] for n, v in pontos]
    if not maximo:
        maximo = max((v for _, v in pontos), default=1) or 1
    return {"titulo": titulo, "tipo": tipo, "pontos": pontos, "maximo": float(maximo), "minimo": float(minimo or 0)}


def _montar(k, hoje):
    """Cópia da montagem de JanelaAvulsa.pagina_estatisticas, sem GTK."""
    eventos, loja = k.carregar(), k.carregar_loja()
    historico, pessoas = k.carregar_historico(), k.carregar_pessoas()
    sono, treino, dieta = k.ler_json(k.SONO, {}), k.ler_json(k.TREINO, {}), k.ler_json(k.DIETA, {})
    progresso, corpo = k.carregar_progresso(), k.carregar_corpo()
    j = k.jogo(eventos, hoje, loja, historico)
    dados = k.estatisticas(j, historico, eventos, pessoas, sono, k.carregar_diario(), progresso, hoje, treino, dieta, corpo)
    desenhos = k.graficos(j, historico, pessoas, sono, progresso, hoje, treino, dieta, corpo)
    todos = k.insights(j, historico, eventos, pessoas, sono, progresso, hoje)
    comparativo = k.comparativo(sono, treino, hoje)
    deitar = k.carregar_estudo()["deitar"]
    linhas_elo, _ = k.resumo_do_elo(sono, treino, hoje, deitar)
    comparativo["leituras"] = linhas_elo + comparativo["leituras"]
    todos["Comparativo"] = comparativo
    anki = k.estatisticas_do_anki()
    if anki:
        todos["Anki"] = anki
    ordem = [*dados.items(), *todos.items()]
    prioridades = next((p for p in ordem if p[0] == "Prioridades"), None)
    if prioridades:  # logo depois do panorama geral, como no app
        ordem.remove(prioridades)
        ordem.insert(1, prioridades)
    categorias = []
    for nome, linhas in ordem:
        leituras, graficos = [], desenhos.get(nome, [])
        if isinstance(linhas, dict):
            leituras = [str(t) for t in linhas["leituras"]]
            graficos = [g for g in linhas["graficos"] if any(v for _, v in g[2])]
            linhas = linhas["numeros"]
        categorias.append({"nome": nome, "numeros": _pares(linhas), "leituras": leituras,
                           "graficos": [_grafico(g) for g in graficos]})
    return {"hoje": hoje.isoformat(), "categorias": categorias}


def registrar(k, rota):
    @rota("GET", "/api/numeros")
    def numeros(pedido):
        hoje = pedido.hoje
        assinatura = _assinatura(k, hoje)
        agora = time.monotonic()
        if (_cache["assinatura"] == assinatura and agora - _cache["quando"] < TEMPO_DO_CACHE and _cache["dados"] is not None):
            return _cache["dados"], 200
        dados = _montar(k, hoje)
        _cache.update(assinatura=assinatura, quando=agora, dados=dados)
        return dados, 200
