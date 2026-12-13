"""Rotas de jogo-2 da página web: Equipamento, Expedição (com baús, pacto e bolsa) e Companheiros. Veja web/CONTRATO.md.

Todas as regras vêm do app (bin/kheiron): vestir_equipamento, usar_habilidade/recusa_da_habilidade, escolher_reliquia,
comprar_no_mercador, aceitar_pacto, guardar_na_bolsa/usar_da_bolsa/devolver_da_bolsa, fechar_dias, pet_escolhido,
novos_pets, nivel_do_vinculo... O que só existia dentro de classes GTK (Ficha.ficha_do_item, Ficha.peca, o painel do
chefe, o Mapa e o popover dos companheiros) foi copiado aqui como funções puras e está anotado como cópia.
"""

# nomes do elemento de cada companheiro, para a interface (o app só desenha o sigilo)
NOMES_DOS_ELEMENTOS = {"estelar": "Estelar", "agua": "Água", "vento": "Vento", "fogo": "Fogo", "chip": "Chip",
                       "raio": "Raio", "gelo": "Gelo", "luz": "Luz"}
NOMES_DOS_PACTOS = {"constancia": "Constância", "peso": "Provação", "limpeza": "Ordem"}  # cópia de Ficha.pagina_expedicao


def _hex(rgb):
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02x}" for c in rgb)


def _curta(iso):
    return f"{iso[8:10]}/{iso[5:7]}"


def _inteiro(valor, nome, minimo, maximo):
    if isinstance(valor, bool) or not isinstance(valor, int) or not minimo <= valor <= maximo:
        raise ValueError(f"{nome} inválido.")
    return valor


def _texto(valor, nome, tamanho=40):
    if not isinstance(valor, str) or not valor or len(valor) > tamanho:
        raise ValueError(f"{nome} inválido.")
    return valor


def registrar(k, rota):
    # ------------------------------------------------------------------ peças
    def peca(ident, x):
        """Cópia de Ficha.ficha_do_item + Ficha.peca (GTK): o que o app mostra de uma peça, como dado."""
        espaco, nome = k.EQUIPAMENTOS[ident][:2]
        raridade = k.raridade_de(ident)
        habilidades = []
        if espaco == "arma":
            estilo = k.estilo_da_arma(ident)
            if estilo:
                habilidades = [{"tecla": t, "nome": h[0], "texto": k.texto_da_habilidade(h[1]), "custo": k.CUSTOS[t]}
                               for t, h in zip("QWE", k.HABILIDADES_DA_ARMA[estilo])]
        armadura = ""
        if espaco == "corpo":
            peso = k.peso_da_armadura(ident)
            armadura = k.PESOS[peso]
            nome_r, efeitos_r = k.HABILIDADE_DO_PEITO[peso]
            habilidades = [{"tecla": "R", "nome": nome_r, "texto": k.texto_da_habilidade(efeitos_r), "custo": k.CUSTOS["R"]}]
        vestida = x["equipado"].get(espaco) == ident
        preso = any(i in k.MALDITOS for i in k.desalojados(x, ident))
        golpe, defesa, cura = k.stats_do_item(ident)
        return {"id": ident, "nome": nome, "espaco": espaco, "espaco_nome": k.ESPACOS[espaco],
                "raridade": raridade, "raridade_nome": k.RARIDADES[raridade], "cor": _hex(k.COR_DA_RARIDADE[raridade]),
                "tier": k.tier_do_item(ident), "subtipo": k.subtipo_do_item(ident),
                "detalhes": " · ".join(dict.fromkeys([k.subtipo_do_item(ident), k.ESPACOS[espaco]])),
                "efeitos": k.efeitos(ident).split(" · ") if k.efeitos(ident) else [],
                "golpe": golpe, "defesa": defesa, "cura": cura, "armadura": armadura,
                "habilidades": habilidades, "venda": k.valor_de_venda(ident), "maldita": ident in k.MALDITOS,
                "duas_maos": espaco == "arma" and k.duas_maos(ident), "vestida": vestida, "preso": preso and not vestida}

    def bolsa(x, moedas):
        espacos = []
        for n, guardado in enumerate(x["bolsa"]):
            if not guardado:
                espacos.append({"n": n, "vazio": True})
            else:
                _, nome, efeito, preco = k.SUPRIMENTOS[guardado["item"]]
                espacos.append({"n": n, "vazio": False, "item": guardado["item"], "nome": nome, "efeito": efeito,
                                "usado": guardado["usado"], "preco": preco})
        livre = None in x["bolsa"]
        loja = [{"id": i, "nome": nome, "efeito": efeito, "preco": preco, "pode": livre and moedas >= preco}
                for i, (_, nome, efeito, preco) in k.SUPRIMENTOS.items()]
        return {"espacos": espacos, "suprimentos": loja, "livres": sum(1 for e in x["bolsa"] if not e)}

    def estado_do_equipamento(hoje):
        eventos, loja = k.carregar(), k.carregar_loja()
        x = k.carregar_expedicao(hoje)
        j = k.jogo(eventos, hoje, loja)
        meus = k.posses(loja, x)
        espacos = []
        for espaco in k.ORDEM_DOS_ESPACOS:
            ident = x["equipado"].get(espaco)
            casa = {"espaco": espaco, "nome": k.ESPACOS[espaco], "peca": peca(ident, x) if ident else None,
                    "ocupado_pela_arma": False}
            if not ident and espaco == "escudo" and k.duas_maos(x["equipado"].get("arma")):
                casa["ocupado_pela_arma"] = True
            espacos.append(casa)
        mochila = [peca(i, x) for i in sorted(meus, key=lambda i: (k.ORDEM_DOS_ESPACOS.index(k.EQUIPAMENTOS[i][0]),
                                                                    k.EQUIPAMENTOS[i][1]))]
        soma = k.dos_equipados(x)
        return {"classe": j["classe"]["base"], "moedas": j["moedas"], "espacos": espacos, "mochila": mochila,
                "soma": soma, "resumo": k.resumo_do_traje(soma),
                "habilidades": [{"tecla": t, "nome": n, "texto": k.texto_da_habilidade(e), "custo": k.CUSTOS[t]}
                                for t, n, e in k.habilidades_de(x["equipado"])],
                "bolsa": bolsa(x, j["moedas"])}

    @rota("GET", "/api/jogo/equipamento")
    def equipamento(pedido):
        return estado_do_equipamento(pedido.hoje), 200

    @rota("POST", "/api/jogo/equipamento/vestir")
    def vestir(pedido):
        """Veste uma peça sua; vestir a que já está vestida tira. A amaldiçoada pede confirmar: true (não há volta)."""
        ident = _texto(pedido.corpo.get("id"), "Peça")
        hoje, loja = pedido.hoje, k.carregar_loja()
        x = k.carregar_expedicao(hoje)
        if ident not in k.EQUIPAMENTOS or ident not in k.posses(loja, x):
            return {"erro": "Essa peça não é sua."}, 404
        vestida = ident in x["equipado"].values()
        if any(i in k.MALDITOS for i in k.desalojados(x, ident)) or (vestida and ident in k.MALDITOS):
            return {"erro": "Uma peça amaldiçoada ocupa esse lugar até você morrer."}, 409
        if ident in k.MALDITOS and not vestida and pedido.corpo.get("confirmar") is not True:
            return {"erro": "Peça amaldiçoada: confirme para vestir. Ela só sai quando você morrer."}, 409
        if not k.vestir_equipamento(x, loja, ident):
            return {"erro": "Não deu para vestir essa peça."}, 409
        k.salvar_expedicao(x)
        nome = k.EQUIPAMENTOS[ident][1]
        estado = estado_do_equipamento(hoje)
        return {"ok": True, "avisos": [f"{nome}: {'tirada' if vestida else 'vestida'}."], **estado}, 200

    # ------------------------------------------------------------------ bolsa (das duas abas)
    def mexer_na_bolsa(pedido, acao, erro, aviso):
        hoje = pedido.hoje
        x = k.carregar_expedicao(hoje)
        if not acao(x):
            return {"erro": erro}, 409
        k.salvar_expedicao(x)
        return {"ok": True, "avisos": [aviso] if aviso else []}, 200

    def espaco_da_bolsa(pedido):
        x = k.carregar_expedicao(pedido.hoje)
        return _inteiro(pedido.corpo.get("espaco"), "Espaço da bolsa", 0, len(x["bolsa"]) - 1), x

    @rota("POST", "/api/jogo/bolsa/abastecer")
    def abastecer(pedido):
        """Cópia de Ficha.abastecer: compra um suprimento com as moedas do jogo e guarda no primeiro espaço livre."""
        item = _texto(pedido.corpo.get("item"), "Suprimento")
        if item not in k.SUPRIMENTOS:
            return {"erro": "Esse suprimento não existe."}, 404
        hoje = pedido.hoje
        x = k.carregar_expedicao(hoje)
        if None not in x["bolsa"]:
            return {"erro": "A bolsa está cheia. Use ou devolva um item antes."}, 409
        moedas = k.jogo(k.carregar(), hoje)["moedas"]
        if moedas < k.SUPRIMENTOS[item][3]:
            return {"erro": f"Faltam moedas: custa ◈ {k.SUPRIMENTOS[item][3]} e você tem ◈ {moedas}."}, 409
        return mexer_na_bolsa(pedido, lambda x: k.guardar_na_bolsa(x, item, moedas), "Não deu para comprar.",
                              f"{k.SUPRIMENTOS[item][1]} na bolsa (−◈ {k.SUPRIMENTOS[item][3]}).")

    @rota("POST", "/api/jogo/bolsa/usar")
    def usar(pedido):
        n, x = espaco_da_bolsa(pedido)
        guardado = x["bolsa"][n]
        if not guardado:
            return {"erro": "Esse espaço da bolsa está vazio."}, 409
        if guardado["usado"]:
            return {"erro": "Esse item já foi usado nesta expedição."}, 409
        historico = k.carregar_historico()
        _, nome, efeito, _ = k.SUPRIMENTOS[guardado["item"]]
        return mexer_na_bolsa(pedido, lambda x: k.usar_da_bolsa(x, n, historico, pedido.hoje),
                              f"{nome} não faria nada agora.", f"{nome}: {efeito}")

    @rota("POST", "/api/jogo/bolsa/devolver")
    def devolver(pedido):
        n, x = espaco_da_bolsa(pedido)
        guardado = x["bolsa"][n]
        if not guardado or guardado["usado"]:
            return {"erro": "Só dá para devolver um item ainda não usado."}, 409
        _, nome, _, preco = k.SUPRIMENTOS[guardado["item"]]
        return mexer_na_bolsa(pedido, lambda x: k.devolver_da_bolsa(x, n), "Não deu para devolver.",
                              f"{nome} devolvido (+◈ {preco}).")

    # ------------------------------------------------------------------ expedição
    def mapa(x):
        """Cópia das contas de Mapa.__init__ (GTK): quantos andares desenhar e de onde começar."""
        colunas = 15
        fundo = max([x["andar"] + k.ANDARES_POR_CHEFE] + [t["andar"] for t in x["cemiterio"]])
        total = max(30, -(-fundo // colunas) * colunas)
        linhas = min(3, -(-total // colunas))
        return {"colunas": colunas, "total": total, "primeiro": max(0, total - linhas * colunas),
                "andar": x["andar"], "por_chefe": k.ANDARES_POR_CHEFE, "chefe_vivo": bool(x["chefe"]),
                "tumbas": sorted({max(1, t["andar"]) for t in x["cemiterio"]})}

    def chefe(j, x):
        """Cópia de Ficha.painel_do_chefe (GTK)."""
        r = j["chefe"]
        if r:
            linhas = ["Caído! O saque já está na bolsa; o caminho abre quando o dia fechar." if r["derrotado"]
                      else f"Vida: {r['resta']} de {r['vida']}. Ele bloqueia o andar {r['andar']}.",
                      f"Fraqueza: {k.SUBEIXOS[r['skill']]} (dano em dobro).",
                      f"Saque: ◈ {r['saque']} e +{k.CHEFE} de vida.",
                      "Cada quest concluída causa dano igual ao XP dela.",
                      f"Dia sem golpe: ele tira {k.ATAQUE_DO_CHEFE} da sua vida."]
            return {"vivo": True, "nome": r["nome"], "fala": k.INIMIGOS[r["skill"]][1], "resta": r["resta"],
                    "vida": r["vida"], "andar": r["andar"], "derrotado": r["derrotado"],
                    "fraqueza": k.SUBEIXOS[r["skill"]], "saque": r["saque"], "linhas": linhas}
        porta = (x["andar"] // k.ANDARES_POR_CHEFE + 1) * k.ANDARES_POR_CHEFE
        return {"vivo": False, "linhas": ["Caminho livre.", f"O próximo chefe espera no andar {porta}. Você está no {x['andar']}.",
                                          f"Há um a cada {k.ANDARES_POR_CHEFE} andares, cada um com +{k.VIDA_DO_CHEFE} de vida."]}

    def estado_da_expedicao(hoje):
        """Cópia de Ficha.pagina_expedicao (GTK), como dado."""
        eventos, loja, historico = k.carregar(), k.carregar_loja(), k.carregar_historico()
        x = k.carregar_expedicao(hoje)
        j = k.jogo(eventos, hoje, loja, historico)
        iso, cheia = hoje.isoformat(), k.vida_maxima(x)
        previa = k.contas_do_dia(x, hoje, eventos, historico, k.folgas(loja))
        porta = k.porta_do_dia(hoje)
        habilidades = []
        for tecla, nome, efeitos_ in k.habilidades_de(x["equipado"]):
            habilidades.append({"tecla": tecla, "nome": nome, "custo": k.CUSTOS[tecla],
                                "texto": k.texto_da_habilidade(efeitos_),
                                "recusa": k.recusa_da_habilidade(x, tecla, historico, hoje),
                                "usada": nome in x["usadas"].get(iso, [])})
        p, pacto = x["pacto"], {}
        if p:
            pacto = {"ativo": True, "nome": NOMES_DOS_PACTOS[p["tipo"]], "texto": k.texto_do_pacto(p),
                     "feito": k.progresso_do_pacto(p, eventos, historico, hoje), "meta": p["meta"], "fim": _curta(p["fim"])}
        elif x["pacto_semana"] == "%d-%d" % hoje.isocalendar()[:2]:
            pacto = {"ativo": False, "ja_feito": True}
        else:
            pacto = {"ativo": False, "ja_feito": False,
                     "opcoes": [{"tipo": q["tipo"], "nome": NOMES_DOS_PACTOS[q["tipo"]], "texto": k.texto_do_pacto(q)}
                                for q in k.pactos_da_semana(historico, hoje)]}
        diario = [{"dia": _curta(r["dia"]), "andar": r["andar"], "sala": k.SALAS[r["porta"]][0], "texto": k.narrar(r),
                   "dano": r["dano"], "cura": r["cura"], "hp": r["hp"]}
                  for r in reversed(x["diario"]) if "porta" in r]
        cemiterio = [{"de": _curta(t["inicio"]), "ate": _curta(t["fim"]), "andar": t["andar"], "chefes": t["chefes"],
                      "morto_por": k.INIMIGOS[t["morto_por"]][0] if t.get("morto_por") in k.INIMIGOS else ""}
                     for t in reversed(x["cemiterio"])]
        return {"numero": len(x["cemiterio"]) + 1, "andar": x["andar"], "masmorra": list(k.masmorra_do_andar(x["andar"])),
                "hp": x["hp"], "vida_maxima": cheia, "moedas": j["moedas"], "classe": j["classe"]["base"],
                "previa": {"dano": previa["dano"], "cura": previa["cura"], "andares": previa["andares"],
                           "golpe": previa["golpe"]},
                "baus": [{"chave": c, "nome": k.RELIQUIAS[c][0], "texto": k.RELIQUIAS[c][1]} for c in k.ofertas(x)],
                "proximo_bau": k.ANDARES_POR_RELIQUIA - x["andar"] % k.ANDARES_POR_RELIQUIA,
                "reliquias": [{"chave": c, "nome": k.RELIQUIAS[c][0], "texto": k.RELIQUIAS[c][1]} for c in x["reliquias"]],
                "maldicoes": [{"chave": c, "nome": k.MALDICOES[c][0], "texto": k.MALDICOES[c][1]} for c in x["maldicoes"]],
                "chefe": chefe(j, x),
                "porta": {"id": porta, "nome": k.SALAS[porta][0], "efeito": k.SALAS[porta][1]},
                "mercador": {"aberto": porta == "mercador" and x["mercador"] != iso, "preco": k.PRECO_DO_MERCADOR,
                             "pode": j["moedas"] >= k.PRECO_DO_MERCADOR},
                "energia": k.energia(x, historico), "energia_maxima": k.ENERGIA_MAXIMA, "habilidades": habilidades,
                "pacto": pacto, "diario": diario, "cemiterio": cemiterio, "mapa": mapa(x), "bolsa": bolsa(x, j["moedas"])}

    @rota("GET", "/api/jogo/expedicao")
    def expedicao(pedido):
        """Fecha os dias que já não mudam (como o timer do app faz) e devolve o estado com os avisos do fechamento."""
        avisos = k.fechar_dias(k.carregar(), pedido.hoje)
        return {**estado_da_expedicao(pedido.hoje), "avisos": [f"{t}. {c}" for t, c in avisos]}, 200

    def _resultado(antes, depois, historico, hoje):
        """Frases do que a jogada mudou: vida, dano no chefe, andar, baú novo e queda do chefe."""
        frases = []
        if depois["hp"] != antes["hp"]:
            frases.append(f"Vida {'+' if depois['hp'] > antes['hp'] else '−'}{abs(depois['hp'] - antes['hp'])}"
                          f" ({depois['hp']}/{k.vida_maxima(depois)}).")
        if antes["chefe"] and depois["chefe"] and depois["chefe"]["dano"] > antes["chefe"]["dano"]:
            frases.append(f"{depois['chefe']['dano'] - antes['chefe']['dano']} de dano em "
                          f"{k.INIMIGOS[depois['chefe']['skill']][0]}.")
            vivo = k.chefe_ao_vivo(depois, historico, hoje)
            if vivo and vivo["derrotado"]:
                frases.append(f"{vivo['nome']} caiu! Saque: ◈ {vivo['saque']}.")
        if depois["andar"] > antes["andar"]:
            frases.append(f"Desceu para o andar {depois['andar']}.")
            if depois["chefe"] and not antes["chefe"]:
                frases.append(f"{k.INIMIGOS[depois['chefe']['skill']][0]} surgiu no andar {depois['andar']}.")
        if len(k.ofertas(depois)) and not len(k.ofertas(antes)):
            frases.append("Um baú apareceu: escolha uma bênção.")
        elif depois["baus"] > antes["baus"]:
            frases.append("Você ganhou um baú.")
        if len(depois["maldicoes"]) < len(antes["maldicoes"]):
            frases.append("Uma maldição foi desfeita.")
        return frases

    def jogar(pedido, acao, recusa):
        """Aplica a jogada com a função do app, grava e devolve o estado novo com o que mudou."""
        import copy
        hoje = pedido.hoje
        x = k.carregar_expedicao(hoje)
        antes = copy.deepcopy(x)
        if not acao(x):
            return {"erro": recusa}, 409
        k.salvar_expedicao(x)
        resultados = _resultado(antes, x, k.carregar_historico(), hoje)
        return {"ok": True, "resultados": resultados, "avisos": resultados, **estado_da_expedicao(hoje)}, 200

    @rota("POST", "/api/jogo/expedicao/habilidade")
    def habilidade(pedido):
        tecla = _texto(pedido.corpo.get("tecla"), "Tecla", 1)
        if tecla not in k.CUSTOS:
            return {"erro": "Tecla de habilidade inválida: use Q, W, E ou R."}, 400
        hoje, historico = pedido.hoje, k.carregar_historico()
        x = k.carregar_expedicao(hoje)
        porque = k.recusa_da_habilidade(x, tecla, historico, hoje)
        if porque:
            return {"erro": f"Habilidade {tecla}: {porque}."}, 409
        nome, efeitos_ = next((n, e) for t, n, e in k.habilidades_de(x["equipado"]) if t == tecla)
        resposta, codigo = jogar(pedido, lambda x: k.usar_habilidade(x, tecla, historico, hoje), "Não deu para usar.")
        if codigo == 200:
            resposta["avisos"] = [f"{nome} (−{k.CUSTOS[tecla]} de energia): {k.texto_da_habilidade(efeitos_)}"] + resposta["avisos"]
        return resposta, codigo

    @rota("POST", "/api/jogo/expedicao/bau")
    def bau(pedido):
        """Cópia de Ficha.abrir_bau: escolhe uma das relíquias do baú aberto."""
        chave = _texto(pedido.corpo.get("chave"), "Relíquia")
        x = k.carregar_expedicao(pedido.hoje)
        if not k.ofertas(x):
            return {"erro": "Não há baú para abrir agora."}, 409
        if chave not in k.ofertas(x):
            return {"erro": "Essa relíquia não está neste baú."}, 400
        resposta, codigo = jogar(pedido, lambda x: k.escolher_reliquia(x, chave), "Não deu para abrir o baú.")
        if codigo == 200:
            resposta["avisos"] = [f"{k.RELIQUIAS[chave][0]}: {k.RELIQUIAS[chave][1]}"] + resposta["avisos"]
        return resposta, codigo

    @rota("POST", "/api/jogo/expedicao/mercador")
    def mercador(pedido):
        """Cópia de Ficha.mercar: um baú por visita do mercador."""
        hoje = pedido.hoje
        x = k.carregar_expedicao(hoje)
        if k.porta_do_dia(hoje) != "mercador":
            return {"erro": "O mercador não está na porta de hoje."}, 409
        if x["mercador"] == hoje.isoformat():
            return {"erro": "Você já comprou o baú do mercador hoje."}, 409
        moedas = k.jogo(k.carregar(), hoje)["moedas"]
        if moedas < k.PRECO_DO_MERCADOR:
            return {"erro": f"Faltam moedas: o baú custa ◈ {k.PRECO_DO_MERCADOR}."}, 409
        return jogar(pedido, lambda x: k.comprar_no_mercador(x, hoje, moedas), "Não deu para comprar.")

    @rota("POST", "/api/jogo/expedicao/pacto")
    def pacto(pedido):
        """Cópia de Ficha.pactuar: aceita um dos pactos da semana."""
        tipo = _texto(pedido.corpo.get("tipo"), "Pacto", 20)
        hoje = pedido.hoje
        escolhido = next((p for p in k.pactos_da_semana(k.carregar_historico(), hoje) if p["tipo"] == tipo), None)
        if not escolhido:
            return {"erro": "Esse pacto não existe."}, 400
        return jogar(pedido, lambda x: k.aceitar_pacto(x, escolhido, hoje), "Você já tem um pacto ou já fez o desta semana.")

    # ------------------------------------------------------------------ companheiros
    def estado_dos_companheiros(hoje, salvar_vistos=True):
        """Cópia de Janela.abrir_pets/atualizar_pet (GTK), como dado: todos os companheiros, quem está ativo e o vínculo."""
        loja = k.carregar_loja()
        j = k.jogo(k.carregar(), hoje, loja)
        novos = k.novos_pets(loja, j)
        if salvar_vistos and (novos or "vistos" not in loja.get("pet", {})):
            k.salvar_loja(loja)
        liberados, ativo = k.pets_liberados(j), k.pet_escolhido(loja, j)
        vinculos = loja.get("pet", {}).get("vinculo", {})
        lista = []
        for ident, (nome, como, _, corpo, cor, forma, elemento, flutua, *resto) in k.PETS.items():
            pontos = vinculos.get(ident, 0)
            nivel = k.nivel_do_vinculo(pontos)
            maximo = nivel >= k.VINCULO_MAXIMO
            premios = []
            for n in range(1, k.VINCULO_MAXIMO + 1):
                tipo, qtd = k.premio_do_vinculo(n)
                premios.append({"nivel": n, "texto": k.texto_da_recompensa(tipo, qtd), "alcancado": n <= nivel,
                                "pontos": k.pontos_do_nivel_de_vinculo(n)})
            extra = resto[0] if resto else {}
            lista.append({"id": ident, "nome": nome, "como": como, "liberado": ident in liberados, "ativo": ident == ativo,
                          "novo": ident in novos, "forma": forma, "elemento": elemento,
                          "elemento_nome": NOMES_DOS_ELEMENTOS.get(elemento, elemento.capitalize()),
                          "cor_corpo": _hex(corpo), "cor_elemento": _hex(cor), "flutua": flutua,
                          "humano": {"genero": extra["genero"], "estrelas": extra["estrelas"],
                                     "cabelo": _hex(extra["cabelo"]), "roupa": _hex(extra["roupa"]),
                                     "detalhe": _hex(extra["detalhe"])} if extra else None,
                          "constelacao": max(0, loja.get("personagens", {}).get(ident, 0) - 1) if extra else 0,
                          "vinculo": {"nivel": nivel, "pontos": pontos, "maximo": k.VINCULO_MAXIMO,
                                      "de": k.pontos_do_nivel_de_vinculo(nivel),
                                      "ate": k.pontos_do_nivel_de_vinculo(min(nivel + 1, k.VINCULO_MAXIMO)),
                                      "faltam": 0 if maximo else k.pontos_do_nivel_de_vinculo(nivel + 1) - pontos},
                          "premios": premios})
        avisos = ["Novo companheiro: " + ", ".join(k.PETS[i][0] for i in novos) + "."] if novos else []
        return {"ativo": ativo, "companheiros": lista, "avisos": avisos}

    @rota("GET", "/api/jogo/companheiros")
    def companheiros(pedido):
        return estado_dos_companheiros(pedido.hoje), 200

    @rota("POST", "/api/jogo/companheiros/escolher")
    def escolher(pedido):
        """Cópia de Janela.escolher_pet: troca o companheiro ativo (só um liberado)."""
        ident = _texto(pedido.corpo.get("id"), "Companheiro")
        if ident not in k.PETS:
            return {"erro": "Esse companheiro não existe."}, 404
        loja = k.carregar_loja()
        j = k.jogo(k.carregar(), pedido.hoje, loja)
        if ident not in k.pets_liberados(j):
            return {"erro": f"{k.PETS[ident][0]} ainda está bloqueado: {k.PETS[ident][1]}."}, 409
        loja.setdefault("pet", {})["escolhido"] = ident
        k.salvar_loja(loja)
        estado = estado_dos_companheiros(pedido.hoje, salvar_vistos=False)
        return {"ok": True, **estado, "avisos": [f"{k.PETS[ident][0]} agora anda com você."]}, 200
