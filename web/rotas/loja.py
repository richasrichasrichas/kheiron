"""Rotas da área 'loja' da página web: Gacha, Mercador (suprimentos e itens mágicos), Recompensas e Passe. Veja web/CONTRATO.md.

Tudo aqui é moeda do jogo, ganha com quests: nada compra, vende nem aposta dinheiro de verdade.
As regras são as do app (invocar, invocar_ficha, guardar_na_bolsa, comprar_*, resgatar_*...); este arquivo só lê, valida,
chama a mesma função que o app GTK chama e grava. O servidor roda uma rota por vez e cada pedido relê os arquivos, então um
duplo clique paga uma vez só: o segundo pedido já vê o saldo novo (ou o degrau resgatado) e é recusado pela própria regra.
O Modo sem travas nunca é ligado daqui: só se lê travas() para mostrar o que o app mostraria.
"""

AVISO = "Tudo aqui é moeda do jogo, ganha com quests. Não existe dinheiro de verdade no app e as chances são as publicadas."
MAX_TITULO = 80


def registrar(k, rota):
    # ---------------------------------------------------------------- ajuda comum
    def estado(hoje):
        """(eventos, loja, j) relidos do disco agora."""
        eventos, loja = k.carregar(), k.carregar_loja()
        return eventos, loja, k.jogo(eventos, hoje, loja)

    def saldo(j, loja):
        return {"moedas": j["moedas"], "cristais": j["cristais"], "fichas": k.extras_da(loja)["fichas"]}

    def saldo_novo(hoje):
        _, loja, j = estado(hoje)
        return saldo(j, loja)

    def texto(corpo, chave, maximo=MAX_TITULO):
        valor = corpo.get(chave)
        if not isinstance(valor, str):
            raise ValueError("Pedido inválido.")
        return " ".join(valor.split())[:maximo]

    def inteiro(corpo, chave, minimo, maximo, erro):
        valor = corpo.get(chave)
        if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor != int(valor):
            raise ValueError(erro)
        valor = int(valor)
        if not minimo <= valor <= maximo:
            raise ValueError(erro)
        return valor

    def raridade(r):
        return {"id": r, "nome": k.RARIDADES.get(r, r)}

    # ---------------------------------------------------------------- Gacha
    def info_da_gacha(hoje, loja, j):
        tier = k.tier_liberado(k.carregar_progresso())
        sorte = loja.get("sorte", {})
        limite = k.limite_de_invocacoes()
        feitas = k.invocacoes_de_hoje(loja, hoje)
        travas = k.travas()
        donos = loja.get("personagens", {})
        return {
            "saldo": saldo(j, loja), "aviso": AVISO,
            "custo": {"um": k.CUSTO_DA_INVOCACAO, "dez": k.pagamento_de_dez(k.extras_da(loja)["fichas"])[1],
                      "dez_fichas": k.pagamento_de_dez(k.extras_da(loja)["fichas"])[0]},
            "tier": tier, "tiers": k.TIERS,
            "pesos": [{**raridade(r), "peso": p} for r, p in k.PESOS_DO_GIRO.items()],
            "destaque": [{"ident": i, "nome": k.EQUIPAMENTOS[i][1], "espaco": k.ESPACOS[k.EQUIPAMENTOS[i][0]],
                          "raridade": raridade(k.raridade_de(i))} for i in k.ofertas_do_dia(hoje, tier)],
            "peso_destaque": k.PESO_DO_DESTAQUE,
            "limite": limite, "feitas_hoje": feitas,
            "restantes": None if limite is None else max(0, limite - feitas),
            "sem_teto": limite is None, "gasto_gacha": k.extras_da(loja).get("gasto_gacha", 0),
            "garantia_azul_em": max(1, k.GARANTIA_DE_AZUL - sorte.get("sem_azul", 0)),
            "giros": sorte.get("giros", 0),
            "personagens": {
                "chance5": k.CHANCE_5 * 100, "chance4": k.CHANCE_4 * 100,
                "garantia5_em": max(1, k.GARANTIA_5 - sorte.get("sem_5", 0)),
                "tem": len(donos), "total": len(k.PERSONAGENS),
                "lista": [{"id": i, "nome": p[0], "estrelas": p[8]["estrelas"], "genero": p[8]["genero"],
                           "tem": i in donos, "copias": donos.get(i, 0)} for i, p in k.PERSONAGENS.items()],
            },
            "quase": travas["quase"],
        }

    @rota("GET", "/api/loja/gacha")
    def gacha(pedido):
        _, loja, j = estado(pedido.hoje)
        return info_da_gacha(pedido.hoje, loja, j), 200

    def resultado_para_web(r, falso, vestida):
        if r.get("personagem"):
            nome, *_, ficha = k.PERSONAGENS[r["personagem"]]
            return {"tipo": "personagem", "nome": nome, "estrelas": r["estrelas"], "raridade": raridade(r["raridade"]),
                    "repetida": r["repetida"], "cristais": r["cristais"], "extra": bool(r.get("extra")),
                    "detalhe": (f"Repetida: virou {r['cristais']} cristais e uma constelação." if r["repetida"]
                                else f"{ficha['genero'].capitalize()} nova! Já é o seu companheiro no placar."), "quase": None}
        if r["repetida"]:
            return {"tipo": "repetida", "nome": f"{k.RARIDADES[r['raridade']]} repetida", "raridade": raridade(r["raridade"]),
                    "cristais": r["cristais"], "extra": bool(r.get("extra")), "detalhe": f"Virou {r['cristais']} cristais.",
                    "quase": falso and raridade(falso)}
        ident = r["ident"]
        return {"tipo": "peca", "nome": k.EQUIPAMENTOS[ident][1], "raridade": raridade(r["raridade"]),
                "espaco": k.ESPACOS[k.EQUIPAMENTOS[ident][0]], "destaque": bool(r["destaque"]), "extra": bool(r.get("extra")),
                "detalhe": f"{k.tier_do_item(ident)} · {k.efeitos(ident)}", "vestida": vestida, "cristais": 0,
                "quase": falso and raridade(falso)}

    @rota("POST", "/api/loja/invocar")
    def invocar(pedido):
        modo = pedido.corpo.get("modo")
        if modo not in ("um", "dez", "ficha"):
            return {"erro": "Escolha invocar ×1, ×10 ou usar uma ficha."}, 400
        hoje = pedido.hoje
        _, loja, j = estado(hoje)
        x = k.carregar_expedicao(hoje)
        tier = k.tier_liberado(k.carregar_progresso())
        destaque = k.ofertas_do_dia(hoje, tier)
        limite = k.limite_de_invocacoes()
        precisa = 10 if modo == "dez" else 1
        if limite is not None and k.invocacoes_de_hoje(loja, hoje) + precisa > limite:
            faltam = limite - k.invocacoes_de_hoje(loja, hoje)
            return {"erro": "A Gacha descansa até amanhã: o limite de hoje acabou." if faltam < 1
                    else f"Hoje só cabem mais {faltam} invocação(ões)."}, 409
        if modo == "ficha":
            if k.extras_da(loja)["fichas"] < 1:
                return {"erro": "Sem fichas. Elas vêm do passe, das missões e da primeira quest do dia."}, 409
            resultados = k.invocar_ficha(loja, x, tier, destaque=destaque, dia=hoje)
        else:
            custo = k.pagamento_de_dez(k.extras_da(loja)["fichas"])[1] if modo == "dez" else k.CUSTO_DA_INVOCACAO
            if j["moedas"] < custo:
                return {"erro": f"Faltam {custo - j['moedas']} moedas para essa invocação."}, 409
            resultados = k.invocar(loja, x, tier, j["moedas"], dez=modo == "dez", destaque=destaque, dia=hoje)
        if not resultados:
            return {"erro": "Não deu para invocar agora."}, 409
        # o mesmo que Ficha.pagina_gacha.concluir faz depois do sorteio (cópia da parte que não é tela)
        falsos = k.brilho_falso(resultados) if k.travas()["quase"] else {}
        vestidas = set()
        for n, r in enumerate(resultados):
            if r.get("personagem") and not r["repetida"]:
                loja.setdefault("pet", {})["escolhido"] = r["personagem"]
            if r.get("ident") and k.cabe_sem_tirar_nada(x, r["ident"]) and k.vestir_equipamento(x, loja, r["ident"]):
                vestidas.add(n)
        k.salvar_expedicao(x)
        k.salvar_loja(loja)
        lista = [resultado_para_web(r, falsos.get(n), n in vestidas) for n, r in enumerate(resultados)]
        _, loja, j = estado(hoje)
        return {"ok": True, "resultados": lista, "saldo": saldo(j, loja), "gacha": info_da_gacha(hoje, loja, j)}, 200

    # ---------------------------------------------------------------- Mercador: suprimentos e itens mágicos
    def info_do_mercador(hoje, loja, j):
        x = k.carregar_expedicao(hoje)
        livre = None in x["bolsa"]
        precos = {s: k.precos_magicos(j, s)["selo"] for s in k.SUBEIXOS}
        base = k.precos_magicos(j)
        cobertos = sorted(d for d in k.folgas(loja) if d >= hoje)
        return {
            "saldo": saldo(j, loja), "aviso": AVISO,
            "suprimentos": [{"id": i, "nome": nome, "efeito": efeito, "preco": preco, "pode": livre and j["moedas"] >= preco}
                            for i, (_, nome, efeito, preco) in k.SUPRIMENTOS.items()],
            "bolsa": {"ocupados": sum(1 for e in x["bolsa"] if e), "total": len(x["bolsa"]),
                      "itens": [k.SUPRIMENTOS[e["item"]][1] for e in x["bolsa"] if e and e["item"] in k.SUPRIMENTOS]},
            "descanso": {"preco": base["descanso"], "pode": j["moedas"] >= base["descanso"],
                         "coberto_ate": cobertos[-1].isoformat() if cobertos else None},
            "pocao": {"preco": base["pocao"], "ativa": hoje.isoformat() in loja.get("focos", []),
                      "pode": j["moedas"] >= base["pocao"] and hoje.isoformat() not in loja.get("focos", [])},
            "selo": {"dias": k.DIAS_DO_SELO, "sugerida": next(iter(j["ferrugem"]), "programacao"),
                     "skills": [{"id": s, "nome": nome, "preco": precos[s], "selada": hoje in k.selados(loja, s),
                                 "pode": j["moedas"] >= precos[s] and hoje not in k.selados(loja, s)}
                                for s, nome in k.SUBEIXOS.items()]},
        }

    @rota("GET", "/api/loja/mercador")
    def mercador(pedido):
        _, loja, j = estado(pedido.hoje)
        return info_do_mercador(pedido.hoje, loja, j), 200

    @rota("POST", "/api/loja/abastecer")
    def abastecer(pedido):
        ident = pedido.corpo.get("item")
        if not isinstance(ident, str) or ident not in k.SUPRIMENTOS:
            return {"erro": "Suprimento desconhecido."}, 400
        hoje = pedido.hoje
        _, loja, j = estado(hoje)
        x = k.carregar_expedicao(hoje)
        nome, preco = k.SUPRIMENTOS[ident][1], k.SUPRIMENTOS[ident][3]
        if None not in x["bolsa"]:
            return {"erro": "A bolsa está cheia. Use ou devolva um item na Expedição."}, 409
        if j["moedas"] < preco:
            return {"erro": f"Faltam {preco - j['moedas']} moedas para {nome.lower()}."}, 409
        if not k.guardar_na_bolsa(x, ident, j["moedas"]):
            return {"erro": "Não deu para comprar agora."}, 409
        k.salvar_expedicao(x)
        _, loja, j = estado(hoje)
        return {"ok": True, "texto": f"{nome} na bolsa.", "saldo": saldo(j, loja)}, 200

    @rota("POST", "/api/loja/magia")
    def magia(pedido):
        item = pedido.corpo.get("item")
        hoje = pedido.hoje
        eventos, loja, j = estado(hoje)
        if item == "descanso":
            dia = k.comprar_descanso(eventos, loja, hoje)
            if not dia:
                return {"erro": f"Faltam moedas: o descanso custa {k.precos_magicos(j)['descanso']}."}, 409
            texto_ = f"Dia de descanso marcado para {dia.day:02d}/{dia.month:02d}."
        elif item == "pocao":
            if hoje.isoformat() in loja.get("focos", []):
                return {"erro": "A poção de hoje já está ativa."}, 409
            if not k.comprar_pocao(eventos, loja, hoje):
                return {"erro": f"Faltam moedas: a poção custa {k.precos_magicos(j)['pocao']}."}, 409
            texto_ = "Poção de foco ativa até a meia-noite."
        elif item == "selo":
            skill = pedido.corpo.get("skill")
            if not isinstance(skill, str) or skill not in k.SUBEIXOS:
                return {"erro": "Escolha a skill do selo."}, 400
            if hoje in k.selados(loja, skill):
                return {"erro": f"{k.SUBEIXOS[skill]} já está selada."}, 409
            if not k.comprar_selo(eventos, loja, skill, hoje):
                return {"erro": f"Faltam moedas: o selo custa {k.precos_magicos(j, skill)['selo']}."}, 409
            texto_ = f"{k.SUBEIXOS[skill]} não enferruja pelos próximos {k.DIAS_DO_SELO} dias."
        else:
            return {"erro": "Item desconhecido."}, 400
        k.salvar_loja(loja)
        _, loja, j = estado(hoje)
        return {"ok": True, "texto": texto_, "saldo": saldo(j, loja)}, 200

    # ---------------------------------------------------------------- Recompensas
    def info_das_recompensas(loja, j):
        premios = []
        for item in sorted(loja["premios"], key=lambda p: (k.falta_para(p, j) is not None, p["custo"])):
            tem = bool(item.get("unico") and k.possui(loja, item))
            falta = k.falta_para(item, j)
            moeda = k.moeda_do_premio(item)
            premios.append({"id": item["id"], "titulo": item["titulo"], "custo": item["custo"], "moeda": moeda,
                            "tipo": item["tipo"], "tipo_nome": k.TIPOS_PREMIO.get(item["tipo"], item["tipo"]),
                            "bonus": f"+{item['bonus']} {k.ATRIBUTOS[item['atributo']]}"
                            if item.get("bonus") and item.get("atributo") in k.ATRIBUTOS else "",
                            "falta": falta if falta and not tem else None, "tem": tem, "unico": bool(item.get("unico")),
                            "pode": not tem and not falta and j[moeda] >= item["custo"]})
        guardados, permanentes = k.mochila(loja)
        return {"saldo": saldo(j, loja), "aviso": AVISO, "premios": premios,
                "tipos": list(k.TIPOS_PREMIO.items()), "atributos": list(k.ATRIBUTOS.items()),
                "guardados": [{"titulo": t, "quantos": n} for t, (_, n) in guardados.items()],
                "permanentes": [c["titulo"] for c in permanentes]}

    @rota("GET", "/api/loja/recompensas")
    def recompensas(pedido):
        _, loja, j = estado(pedido.hoje)
        return info_das_recompensas(loja, j), 200

    @rota("POST", "/api/loja/recompensas/criar")
    def criar(pedido):
        c = pedido.corpo
        titulo = texto(c, "titulo")
        if not titulo:
            return {"erro": "Dê um nome à recompensa."}, 400
        custo = inteiro(c, "custo", 1, 100000, "O preço vai de 1 a 100000 cristais.")
        tipo = c.get("tipo")
        if tipo not in k.TIPOS_PREMIO:
            return {"erro": "Escolha a categoria."}, 400
        atributo = c.get("atributo", "nenhum")
        if atributo != "nenhum" and atributo not in k.ATRIBUTOS:
            return {"erro": "Atributo desconhecido."}, 400
        _, loja, _ = estado(pedido.hoje)
        if len(loja["premios"]) >= 500:
            return {"erro": "A loja já tem recompensas demais. Tire alguma antes."}, 409
        # cópia de Ficha.criar (GTK): o bônus de +1 só vale para equipamento
        com_bonus = tipo == "equipamento" and atributo != "nenhum"
        loja["premios"].append({"id": k.uuid.uuid4().hex, "titulo": titulo, "custo": custo, "tipo": tipo,
                                "atributo": atributo if com_bonus else "", "bonus": int(com_bonus)})
        k.salvar_loja(loja)
        return {"ok": True, "texto": f"{titulo} na loja."}, 200

    def achar_premio(loja, corpo):
        ident = corpo.get("id")
        if not isinstance(ident, str) or not ident:
            raise ValueError("Pedido inválido.")
        return next((p for p in loja["premios"] if p["id"] == ident), None)

    @rota("POST", "/api/loja/recompensas/comprar")
    def comprar(pedido):
        hoje = pedido.hoje
        eventos, loja, j = estado(hoje)
        item = achar_premio(loja, pedido.corpo)
        if not item:
            return {"erro": "Essa recompensa não está mais na loja."}, 404
        moeda = k.moeda_do_premio(item)
        if item.get("unico") and k.possui(loja, item):
            return {"erro": "Você já tem esse troféu."}, 409
        falta = k.falta_para(item, j)
        if falta:
            return {"erro": f"Ainda não: {falta}."}, 409
        if j[moeda] < item["custo"]:
            return {"erro": f"Faltam {item['custo'] - j[moeda]} {moeda}."}, 409
        if not k.comprar(eventos, loja, item, hoje):
            return {"erro": "Não deu para comprar agora."}, 409
        k.salvar_loja(loja)
        guarda = "" if item.get("unico") else " Está na mochila até você usar."
        return {"ok": True, "texto": f"{item['titulo']} é seu.{guarda}", "saldo": saldo_novo(hoje)}, 200

    @rota("POST", "/api/loja/recompensas/tirar")
    def tirar(pedido):
        _, loja, _ = estado(pedido.hoje)
        item = achar_premio(loja, pedido.corpo)
        if not item:
            return {"erro": "Essa recompensa já saiu da loja."}, 404
        loja["premios"] = [p for p in loja["premios"] if p["id"] != item["id"]]
        k.salvar_loja(loja)
        return {"ok": True, "texto": f"{item['titulo']} saiu da loja."}, 200

    @rota("POST", "/api/loja/recompensas/usar")
    def usar(pedido):
        titulo = pedido.corpo.get("titulo")
        if not isinstance(titulo, str) or not titulo or len(titulo) > 500:
            raise ValueError("Pedido inválido.")
        _, loja, _ = estado(pedido.hoje)
        if not k.usar(loja, titulo, pedido.hoje):
            return {"erro": "Não há esse item guardado na mochila."}, 404
        k.salvar_loja(loja)
        return {"ok": True, "texto": f"{titulo}: aproveite."}, 200

    # ---------------------------------------------------------------- Passe, missões e bênção
    def contexto(hoje):
        return k.contexto_das_missoes(hoje, k.ler_json(k.TREINO, {}), k.ler_json(k.DIETA, {}), k.ler_json(k.SONO, {}))

    def info_do_passe(hoje):
        _, loja, j = estado(hoje)
        historico = k.carregar_historico()
        pontos = k.pontos_do_passe(historico, loja, hoje)
        nivel = k.nivel_do_passe(pontos)
        pendentes = k.passe_a_resgatar(historico, loja, hoje)
        feitos = set(loja.get("passe", {}).get(k.temporada_de(hoje), {}).get("resgatados", []))
        degraus = []
        for n in range(1, k.PASSE_NIVEIS + 1):
            tipo, qtd = k.recompensa_do_passe(n)
            degraus.append({"n": n, "tipo": tipo, "quantidade": qtd, "texto": k.texto_da_recompensa(tipo, qtd),
                            "estado": "resgatado" if n in feitos else "pronto" if n in pendentes else "bloqueado"})
        missoes = [{"id": i, "texto": t, "feito": f, "meta": m, "resgatada": r, "semanal": i.startswith("semana:")}
                   for i, t, f, m, r in k.andamento_das_missoes(historico, loja, hoje, contexto(hoje))]
        skill = k.skill_da_semana(hoje)
        return {
            "saldo": saldo(j, loja), "aviso": AVISO,
            "temporada": k.temporada_de(hoje), "mes": k.MESES[hoje.month - 1],
            "pontos": pontos, "nivel": nivel, "niveis": k.PASSE_NIVEIS, "por_degrau": k.PASSE_PONTOS,
            "no_degrau": k.PASSE_PONTOS if nivel >= k.PASSE_NIVEIS else pontos % k.PASSE_PONTOS,
            "degraus": degraus, "pendentes": len(pendentes),
            "missoes": missoes, "pontos_da_missao": k.PONTOS_DA_MISSAO, "pontos_da_semanal": k.PONTOS_DA_SEMANAL,
            "fichas_da_semanal": k.FICHAS_DA_SEMANAL,
            "dia_completo": len(loja.get("missoes", {}).get(hoje.isoformat(), [])) >= k.MISSOES_POR_DIA,
            "bencao": {"escolhida": k.bencao_do_dia(loja, hoje), "opcoes": list(k.BENCAOES.items())},
            "skill_semana": {"nome": k.SUBEIXOS[skill], "bonus": round((k.BONUS_DA_SEMANA - 1) * 100)},
            "ficha_do_dia": loja.get("ficha_do_dia") == hoje.isoformat(),
            "som": loja.get("som", True),
        }

    @rota("GET", "/api/loja/passe")
    def passe(pedido):
        return info_do_passe(pedido.hoje), 200

    @rota("POST", "/api/loja/passe/resgatar")
    def resgatar(pedido):
        hoje = pedido.hoje
        _, loja, _ = estado(hoje)
        historico = k.carregar_historico()
        if pedido.corpo.get("todos") is True:
            numeros = k.passe_a_resgatar(historico, loja, hoje)
        else:
            numeros = [inteiro(pedido.corpo, "n", 1, k.PASSE_NIVEIS, f"O degrau vai de 1 a {k.PASSE_NIVEIS}.")]
        ganhos = [r for n in numeros if (r := k.resgatar_passe(historico, loja, hoje, n))]
        if not ganhos:
            return {"erro": "Nada a resgatar: esse degrau ainda não foi alcançado ou já foi resgatado."}, 409
        k.salvar_loja(loja)
        soma = {}
        for tipo, qtd in ganhos:
            soma[tipo] = soma.get(tipo, 0) + qtd
        texto_ = "Resgatado: " + ", ".join(k.texto_da_recompensa(t, q) for t, q in soma.items()) + "."
        return {"ok": True, "texto": texto_, "saldo": saldo_novo(hoje)}, 200

    @rota("POST", "/api/loja/missao")
    def missao(pedido):
        hoje = pedido.hoje
        chave = pedido.corpo.get("id")
        if not isinstance(chave, str) or not chave or len(chave) > 40:
            raise ValueError("Pedido inválido.")
        _, loja, _ = estado(hoje)
        historico = k.carregar_historico()
        texto_ = k.resgatar_missao(historico, loja, hoje, contexto(hoje), chave)
        if not texto_:
            return {"erro": "Essa missão não está pronta para resgatar (ou já foi resgatada)."}, 409
        k.salvar_loja(loja)
        return {"ok": True, "texto": f"Missão resgatada: {texto_}.", "saldo": saldo_novo(hoje)}, 200

    @rota("POST", "/api/loja/bencao")
    def bencao(pedido):
        hoje = pedido.hoje
        ident = pedido.corpo.get("id")
        if not isinstance(ident, str) or ident not in k.BENCAOES:
            return {"erro": "Bênção desconhecida."}, 400
        _, loja, _ = estado(hoje)
        if k.bencao_do_dia(loja, hoje):
            return {"erro": "A bênção de hoje já foi escolhida. Amanhã tem outra."}, 409
        if not k.escolher_bencao(loja, hoje, ident):
            return {"erro": "Não deu para escolher agora."}, 409
        k.salvar_loja(loja)
        return {"ok": True, "texto": f"Bênção ativa até a meia-noite: {k.BENCAOES[ident]}."}, 200

    @rota("POST", "/api/loja/som")
    def som(pedido):
        ligado = pedido.corpo.get("ligado")
        if not isinstance(ligado, bool):
            raise ValueError("Pedido inválido.")
        _, loja, _ = estado(pedido.hoje)
        loja["som"] = ligado
        k.salvar_loja(loja)
        return {"ok": True}, 200
