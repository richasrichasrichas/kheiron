"""Rotas da área 'leituras' da página web: fila de livros e artigos, metas por período e sessões de leitura. Veja web/CONTRATO.md.

GET  /api/leituras  ->  {"hoje", "itens": [...], "metas": [progresso], "sessoes": [as 30 últimas], "resumo", "nota", "tipos", "periodos", "unidades"}
POST /api/leituras/texto        {tipo, titulo, autor?, url?, paginas?}   cadastra na fila
POST /api/leituras/estado       {id, estado: fila|lendo|lido}            lido conta 1 texto nas metas; reabrir tira
POST /api/leituras/mover        {id, passo: -1|1}                        sobe ou desce na fila
POST /api/leituras/apagar       {id}                                     remove o texto e as sessões dele
POST /api/leituras/sessao       {item, dia?, paginas?, minutos?, ate?, concluiu?}
POST /api/leituras/sessao/apagar {id}
POST /api/leituras/meta         {periodo: dia|semana|mes, unidade: paginas|minutos|textos, alvo}
POST /api/leituras/meta/apagar  {id}
As regras (validação, página atual, períodos das metas, integração com a fila da nota) são as funções do app, chamadas por `k`.
Os dados ficam em biblioteca.json; a nota do Obsidian só é lida (aparece aqui só como contagem e os próximos títulos)."""

TEXTOS = ("dia", "tipo", "titulo", "autor", "url", "id", "item", "periodo", "unidade", "estado")


def registrar(k, rota):
    def campo(corpo, nome, padrao=""):
        valor = corpo.get(nome, padrao)
        if nome in TEXTOS and not isinstance(valor, str):
            raise ValueError(f"O campo {nome} precisa ser texto.")
        return valor

    def numero(corpo, nome):
        valor = corpo.get(nome, "")
        return valor if isinstance(valor, (str, int)) else "x"

    def estado(hoje):
        b = k.carregar_biblioteca()
        titulos = {i["id"]: i["titulo"] for i in b["itens"]}
        itens = [{"id": i["id"], "tipo": i["tipo"], "tipo_nome": k.TIPOS_DE_TEXTO[i["tipo"]], "titulo": i["titulo"],
                  "autor": i.get("autor", ""), "url": i.get("url", ""), "paginas": i.get("paginas"),
                  "pagina_atual": i.get("pagina_atual") or 0, "estado": i["estado"], "lido_em": i.get("lido_em"),
                  "da_tarefa": bool(i.get("lido_por")), "comentarios": k.ultimos_comentarios(i)} for i in b["itens"]]
        recentes = [s for _, s in sorted(enumerate(b["sessoes"]), key=lambda n_s: (n_s[1]["dia"], n_s[0]), reverse=True)[:30]]
        guardado = k.ler_json(k.LEITURAS, {})
        usados = set(guardado.get("tarefas", {}).values()) if isinstance(guardado, dict) and isinstance(guardado.get("tarefas"), dict) else set()
        da_nota = [i for i in k.fila_de_leitura() if not i.get("cadastrado") and not i["lido"] and i["id"] not in usados]
        return {"hoje": hoje.isoformat(), "itens": itens, "metas": k.progresso_das_metas(b, hoje),
                "sessoes": [{"id": s["id"], "dia": s["dia"], "item": s["item"], "titulo": titulos.get(s["item"], ""),
                             "paginas": s.get("paginas") or 0, "minutos": s.get("minutos") or 0} for s in recentes],
                "resumo": k.resumo_das_leituras(hoje),
                "nota": {"restam": len(da_nota), "proximos": [i["titulo"] for i in da_nota[:5]]},
                "tipos": [[c, n] for c, n in k.TIPOS_DE_TEXTO.items()],
                "periodos": [[c, n] for c, n in k.PERIODOS_DE_META.items()],
                "unidades": [[c, n] for c, n in k.UNIDADES_DE_META.items()]}

    def gravar(b, pedido):
        k.gravar_biblioteca(b)
        return estado(pedido.hoje), 200

    @rota("GET", "/api/leituras")
    def ver(pedido):
        return estado(pedido.hoje), 200

    @rota("POST", "/api/leituras/texto")
    def cadastrar(pedido):
        c, b = pedido.corpo, k.carregar_biblioteca()
        k.adicionar_texto(b, campo(c, "tipo"), campo(c, "titulo"), campo(c, "autor"), campo(c, "url"), numero(c, "paginas"))
        return gravar(b, pedido)

    @rota("POST", "/api/leituras/estado")
    def mudar(pedido):
        c, b = pedido.corpo, k.carregar_biblioteca()
        if not k.mudar_estado_do_texto(b, campo(c, "id"), campo(c, "estado"), pedido.hoje):
            return {"erro": "Texto não encontrado."}, 404
        return gravar(b, pedido)

    @rota("POST", "/api/leituras/mover")
    def mover(pedido):
        c, b = pedido.corpo, k.carregar_biblioteca()
        if not k.achar_texto(b, campo(c, "id")):
            return {"erro": "Texto não encontrado."}, 404
        if k.mover_texto(b, c["id"], c.get("passo")):
            k.gravar_biblioteca(b)
        return estado(pedido.hoje), 200

    @rota("POST", "/api/leituras/apagar")
    def apagar(pedido):
        b = k.carregar_biblioteca()
        if not k.apagar_texto(b, campo(pedido.corpo, "id")):
            return {"erro": "Texto não encontrado."}, 404
        return gravar(b, pedido)

    @rota("POST", "/api/leituras/sessao")
    def sessao(pedido):
        c, b = pedido.corpo, k.carregar_biblioteca()
        dia = pedido.dia("dia") if campo(c, "dia") else pedido.hoje
        k.registrar_sessao(b, campo(c, "item"), dia, numero(c, "paginas"), numero(c, "minutos"), numero(c, "ate"),
                           c.get("concluiu") is True, hoje=pedido.hoje)
        return gravar(b, pedido)

    @rota("POST", "/api/leituras/sessao/apagar")
    def apagar_sessao(pedido):
        b = k.carregar_biblioteca()
        if not k.apagar_sessao(b, campo(pedido.corpo, "id")):
            return {"erro": "Sessão não encontrada."}, 404
        return gravar(b, pedido)

    @rota("POST", "/api/leituras/meta")
    def meta(pedido):
        c, b = pedido.corpo, k.carregar_biblioteca()
        k.adicionar_meta(b, campo(c, "periodo"), campo(c, "unidade"), numero(c, "alvo"))
        return gravar(b, pedido)

    @rota("POST", "/api/leituras/meta/apagar")
    def apagar_meta(pedido):
        b = k.carregar_biblioteca()
        if not k.apagar_meta(b, campo(pedido.corpo, "id")):
            return {"erro": "Meta não encontrada."}, 404
        return gravar(b, pedido)
