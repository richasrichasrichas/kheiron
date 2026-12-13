"""Rotas da área 'jogo' da página web (parte 1: Ficha, Skills/Estudos com a árvore de talentos e Conquistas).
Veja web/CONTRATO.md. Tudo aqui chama as funções puras do app (jogo, patente, arvore, aprender_pagando...);
o que só existia dentro das janelas GTK (Ficha, JanelaDaSkill) foi copiado para funções puras e está marcado como cópia."""

TAM_TALENTO = 120   # caracteres de um talento próprio
TAM_NOTA = 600      # caracteres da anotação de um talento próprio
TAM_LINK = 500


def registrar(k, rota):
    # ------------------------------------------------------------------ ajudantes
    def texto(corpo, chave, maximo, obrigatorio=True):
        valor = corpo.get(chave, "")
        if not isinstance(valor, str):
            raise ValueError("Pedido inválido.")
        valor = " ".join(valor.split())
        if obrigatorio and not valor:
            raise ValueError("Pedido inválido.")
        if len(valor) > maximo:
            raise ValueError(f"Texto longo demais (até {maximo} caracteres).")
        return valor

    def skill_do(pedido):
        bruto = pedido.consulta.get("s") if pedido.consulta.get("s") is not None else pedido.corpo.get("skill")
        if not isinstance(bruto, str) or bruto not in k.SUBEIXOS:
            raise ValueError("Skill desconhecida.")
        return bruto

    def estado_do_jogo(hoje, loja=None):
        return k.jogo(k.carregar(), hoje, loja)

    # ------------------------------------------------------------------ Ficha
    def ficha(hoje):
        loja = k.carregar_loja()
        j = estado_do_jogo(hoje, loja)
        classe = j["classe"]
        chefe = j["chefe"]
        semana = k.skill_da_semana(hoje)
        return {
            "nivel": j["nivel"], "xp": j["xp"], "no_nivel": j["no_nivel"], "do_nivel": j["do_nivel"],
            "titulo": k.com_titulo(j), "classe": classe["nome"], "base": classe["base"],
            "skill_do_job": k.SUBEIXOS.get(classe["skill"], "") if classe["skill"] else "",
            "proximo_grau": classe["proxima"], "graus": list(k.GRAUS),
            "pilares": [{"nome": nome, "fracao": round(f, 4)} for nome, f in j["pilares"].items()],
            "resumo_pilares": k.resumo_pilares(j["pilares"]),
            "atributos": [{"chave": c, "nome": nome, "valor": j["atributos"][c]} for c, nome in k.ATRIBUTOS.items()],
            "moedas": j["moedas"], "cristais": j["cristais"], "fichas": j["fichas"],
            "sequencia": j["sequencia"], "recorde": j["recorde"], "feitas": j["feitas"], "hoje": j["hoje"],
            "chefe": None if not chefe else {
                "nome": chefe["nome"], "fala": k.INIMIGOS[chefe["skill"]][1], "fraqueza": k.SUBEIXOS[chefe["skill"]],
                "vida": chefe["vida"], "resta": chefe["resta"], "andar": chefe["andar"], "derrotado": chefe["derrotado"]},
            "bencao": {"ativa": k.bencao_do_dia(loja, hoje) or "",
                       "opcoes": [{"id": i, "texto": t} for i, t in k.BENCAOES.items()]},
            "semana": {"id": semana, "nome": k.SUBEIXOS[semana], "bonus": round((k.BONUS_DA_SEMANA - 1) * 100)},
            "alertas": k.alertas(j),
            "conquistas": {"ganhas": len(j["conquistas"]), "total": len(k.CONQUISTAS)},
        }

    @rota("GET", "/api/jogo/ficha")
    def ver_ficha(pedido):
        return ficha(pedido.hoje), 200

    @rota("POST", "/api/jogo/bencao")
    def bencao(pedido):
        ident = pedido.corpo.get("id")
        if not isinstance(ident, str) or ident not in k.BENCAOES:
            return {"erro": "Bênção desconhecida."}, 400
        loja = k.carregar_loja()
        if not k.escolher_bencao(loja, pedido.hoje, ident):
            return {"erro": "A bênção de hoje já foi escolhida: vale até a meia-noite."}, 409
        k.salvar_loja(loja)
        return {"ok": True, "avisos": [f"Bênção ativa: {k.BENCAOES[ident]}."], "ficha": ficha(pedido.hoje)}, 200

    # ------------------------------------------------------------------ Skills e Estudos
    def celula(j, parte, roadmaps, progresso, semana):
        """Cópia de Ficha.celula_da_skill (GTK) como dado: nível, barra, patente, ferrugem e a contagem da árvore."""
        xp = j["subeixos"][parte]
        titulo, nivel, degrau = j["skills"][parte]
        parado, perdido = j["ferrugem"].get(parte, (0, 0))
        if nivel < 99:
            base, alvo = k.TABELA_XP[nivel - 1], k.TABELA_XP[nivel]
            no, do = xp - base, alvo - base
        else:
            no = do = 1
        feitos, total = k.contar_roadmap(roadmaps, progresso, parte)
        treinada = parte in j["ferrugem"]
        return {
            "id": parte, "nome": k.SUBEIXOS[parte], "xp": xp, "nivel": nivel, "patente": titulo, "degrau": degrau,
            "no_nivel": no, "do_nivel": do, "falta": max(0, do - no) if nivel < 99 else 0,
            "proxima_patente": (f"{k.PATENTES[degrau]} no nível {k.DEGRAUS[degrau]}" if degrau < len(k.DEGRAUS) else ""),
            "parado": parado if treinada else None, "perdido": perdido,
            "enferrujando": bool(parado > k.CARENCIA and perdido),
            "enferruja_em": (k.CARENCIA - parado + 1) if treinada and parado <= k.CARENCIA else None,
            "alcancado": j["niveis"].get(parte, 1), "semana": parte == semana,
            "jobs": [nome for nome, skill in k.JOBS.values() if skill == parte],
            "talentos": {"feitos": feitos, "total": total},
        }

    @rota("GET", "/api/jogo/skills")
    def skills(pedido):
        j = estado_do_jogo(pedido.hoje)
        roadmaps, progresso = k.carregar_roadmaps(), k.carregar_progresso()
        semana = k.skill_da_semana(pedido.hoje)
        grupos = [{"tipo": "eixos", "nome": nome, "skills": [celula(j, p, roadmaps, progresso, semana) for p in partes]}
                  for nome, partes in k.EIXOS.items()]
        grupos.append({"tipo": "estudos", "nome": "Geral", "skills": [celula(j, "estudos", roadmaps, progresso, semana)]})
        grupos += [{"tipo": "estudos", "nome": nome, "skills": [celula(j, p, roadmaps, progresso, semana) for p in partes]}
                   for nome, partes in k.ESTUDOS.items()]
        somas = {}
        for g in grupos:
            s = somas.setdefault(g["tipo"], [0, 0])
            s[0] += sum(c["nivel"] for c in g["skills"])
            s[1] += 99 * len(g["skills"])
        return {"grupos": grupos, "totais": {t: {"nivel": a, "maximo": b} for t, (a, b) in somas.items()},
                "semana": {"id": semana, "nome": k.SUBEIXOS[semana], "bonus": round((k.BONUS_DA_SEMANA - 1) * 100)},
                "alertas": k.alertas(j)}, 200

    # ------------------------------------------------------------------ árvore de talentos (JanelaDaSkill)
    def meus_da(progresso, skill):
        return {m if isinstance(m, str) else m["nome"] for m in k.da_skill(progresso, skill)["meus"]}

    def situacao(progresso, nos, feitos, skill, nome):
        """Cópia de JanelaDaSkill.pintar (GTK): aprendido, pronto, estudando, aberto ou fechado."""
        s = k.estado_do_talento(nos, feitos, nome)
        if s == "aberto" and k.etapa_do_talento(progresso, skill, nome) == "praticar":
            s = "estudando"
        if s in ("aberto", "estudando") and k.pronto_para_aprender(progresso, skill, nome):
            s = "pronto"
        return s

    def etapa_para_tarefa(progresso, nos, feitos, skill, nome):
        """A etapa que a tarefa de hoje cumpre: revisar o aprendido, ou a próxima (estudar, praticar, aprender)."""
        if nome in feitos:
            return "revisar"
        if k.falta_aprender(nos, feitos, nome):
            return None
        return k.etapa_do_talento(progresso, skill, nome)

    def detalhe(skill, hoje):
        j = estado_do_jogo(hoje)
        roadmaps, progresso = k.carregar_roadmaps(), k.carregar_progresso()
        nos = k.arvore(roadmaps, progresso, skill)
        d = k.da_skill(progresso, skill)
        feitos = d["feitos"]
        detalhes = roadmaps.get(skill, {}).get("detalhes", {})
        espinha = [n for n in nos if "marco" in detalhes.get(n, {})]
        lugar = k.posicoes(nos, espinha) if nos else {}
        alcancado = j["niveis"].get(skill, 1)
        livres = k.pontos_livres(alcancado, progresso, skill)
        meus = meus_da(progresso, skill)
        vencidas = set(k.revisoes_vencidas(progresso, skill, hoje, k.ler_json(k.SONO, {})))
        titulos_hoje = {e.get("titulo") for e in k.do_dia(k.carregar(), hoje)}
        talentos = []
        for nome in sorted(nos, key=lambda n: (lugar[n][1], lugar[n][0])):
            mais = k.anotacao_do_talento(roadmaps, progresso, skill, nome)
            s = situacao(progresso, nos, feitos, skill, nome)
            etapa = etapa_para_tarefa(progresso, nos, feitos, skill, nome)
            andamento = k.andamento_do(progresso, skill, nome)
            item = {
                "nome": nome, "coluna": lugar[nome][0], "linha": lugar[nome][1], "estado": s,
                "opcional": k.opcional(nome), "meu": nome in meus, "marco": nome in espinha,
                "pede": nos[nome], "libera": [n for n, pais in nos.items() if nome in pais],
                "fase": mais.get("fase", ""), "texto": mais.get("texto", "") if mais.get("texto", nome) != nome else "",
                "objetivo": mais.get("marco", ""), "leitura": mais.get("leitura", ""),
                "aprendido_em": feitos.get(nome, ""), "revisoes": andamento.get("revisoes", 0),
                "revisao_vencida": nome in vencidas,
                "presos": k.apoiados_em(nos, feitos, nome) if nome in feitos else [],
                "custo": 0 if nome in feitos else k.custo_para_aprender(nos, feitos, nome),
                "etapa": etapa or "",
            }
            if etapa:
                item["tarefa"] = k.tarefa_de_talento(roadmaps, skill, nome, etapa, progresso)[0]
                item["tarefa_hoje"] = item["tarefa"] in titulos_hoje
            talentos.append(item)
        contagem = k.contar_roadmap(roadmaps, progresso, skill)
        historico = [r for r in k.carregar_historico() if r.get("subeixo") == skill][-5:]
        titulo, nivel, _ = j["skills"][skill]
        return {
            "id": skill, "nome": k.SUBEIXOS[skill], "nivel": nivel, "patente": titulo, "alcancado": alcancado,
            "pontos": {"livres": livres, "ganhos": k.pontos_ganhos(alcancado), "gastos": k.pontos_gastos(progresso, skill),
                       "por_nivel": k.PONTOS_POR_NIVEL},
            "contagem": {"feitos": contagem[0], "total": contagem[1]},
            "fonte": roadmaps.get(skill, {}).get("fonte", ""), "link": d.get("link", ""),
            "espinha": espinha, "talentos": talentos,
            "ultimas": [{"dia": r["dia"], "titulo": r["titulo"]} for r in reversed(historico)],
        }

    @rota("GET", "/api/jogo/skill")
    def ver_skill(pedido):
        return detalhe(skill_do(pedido), pedido.hoje), 200

    def com_progresso(pedido, mudar):
        """Lê, valida e muda o progresso da árvore; grava só se `mudar` não recusou. mudar -> (resposta|None, código)."""
        skill = skill_do(pedido)
        roadmaps, progresso = k.carregar_roadmaps(), k.carregar_progresso()
        nos = k.arvore(roadmaps, progresso, skill)
        erro, codigo, avisos = mudar(skill, roadmaps, progresso, nos)
        if erro:
            return {"erro": erro}, codigo
        k.salvar_progresso(progresso)
        return {"ok": True, "avisos": avisos, "skill": detalhe(skill, pedido.hoje)}, 200

    def talento_do(corpo, nos):
        nome = corpo.get("talento")
        if not isinstance(nome, str) or not nome:
            raise ValueError("Escolha um talento.")
        if nome not in nos:
            return None
        return nome

    @rota("POST", "/api/jogo/skill/aprender")
    def aprender(pedido):
        def mudar(skill, roadmaps, progresso, nos):
            nome = talento_do(pedido.corpo, nos)
            if not nome:
                return "Talento não encontrado nesta skill.", 404, []
            nivel = estado_do_jogo(pedido.hoje)["niveis"].get(skill, 1)  # o mesmo nível que a janela do app cobra
            ok, motivo = k.aprender_pagando(progresso, nos, skill, nome, pedido.hoje, nivel,
                                            bool(pedido.corpo.get("com_a_base")))
            if not ok:
                return motivo or "Não deu para aprender.", 409, []
            return None, 200, [f"Talento aprendido: {k.nome_limpo(nome)}."]
        return com_progresso(pedido, mudar)

    @rota("POST", "/api/jogo/skill/esquecer")
    def esquecer(pedido):
        def mudar(skill, roadmaps, progresso, nos):
            nome = talento_do(pedido.corpo, nos)
            if not nome:
                return "Talento não encontrado nesta skill.", 404, []
            feitos = k.da_skill(progresso, skill)["feitos"]
            if nome not in feitos:
                return "Esse talento ainda não foi aprendido.", 409, []
            presos = k.apoiados_em(nos, feitos, nome)
            if presos:
                return "Antes, esqueça: " + "; ".join(presos), 409, []
            if not k.esquecer(progresso, nos, skill, nome):
                return "Não deu para esquecer.", 409, []
            return None, 200, [f"Esquecido: {k.nome_limpo(nome)}. O ponto voltou."]
        return com_progresso(pedido, mudar)

    @rota("POST", "/api/jogo/skill/talento")
    def novo_talento(pedido):
        def mudar(skill, roadmaps, progresso, nos):
            nome = texto(pedido.corpo, "texto", TAM_TALENTO, obrigatorio=False)
            if not nome:
                return "Escreva o talento.", 400, []
            pede = pedido.corpo.get("pede") or ""
            if not isinstance(pede, str) or (pede and pede not in nos):
                return "A base escolhida não está nesta árvore.", 400, []
            if nome in nos:
                return "Já existe um talento com esse nome.", 409, []
            if not k.adicionar_talento(roadmaps, progresso, skill, nome, pede):
                return "Não deu para adicionar.", 409, []
            return None, 200, [f"Talento novo: {nome}."]
        return com_progresso(pedido, mudar)

    @rota("POST", "/api/jogo/skill/remover")
    def remover(pedido):
        def mudar(skill, roadmaps, progresso, nos):
            nome = talento_do(pedido.corpo, nos)
            if not nome:
                return "Talento não encontrado nesta skill.", 404, []
            if nome not in meus_da(progresso, skill):
                return "Só dá para apagar os talentos que você criou.", 409, []
            presos = [n for n, pais in nos.items() if nome in pais]
            if presos:  # a janela do app deixaria órfãos; aqui pedimos para tirar os de cima antes
                return "Antes, apague o que se apoia nele: " + "; ".join(presos), 409, []
            k.remover_talento(progresso, skill, nome)
            k.da_skill(progresso, skill)["pago"].pop(nome, None)
            k.da_skill(progresso, skill)["andamento"].pop(nome, None)
            return None, 200, [f"Apagado: {nome}."]
        return com_progresso(pedido, mudar)

    @rota("POST", "/api/jogo/skill/nota")
    def nota(pedido):
        """Objetivo e leitura de um talento seu (o que anotacao_do_talento lê). Não existia na janela GTK."""
        def mudar(skill, roadmaps, progresso, nos):
            nome = talento_do(pedido.corpo, nos)
            if not nome:
                return "Talento não encontrado nesta skill.", 404, []
            if nome not in meus_da(progresso, skill):
                return "Só dá para anotar nos talentos que você criou.", 409, []
            objetivo = texto(pedido.corpo, "texto", TAM_NOTA, obrigatorio=False)
            leitura = texto(pedido.corpo, "leitura", TAM_NOTA, obrigatorio=False)
            meus = k.da_skill(progresso, skill)["meus"]
            for n, meu in enumerate(meus):
                if (meu if isinstance(meu, str) else meu["nome"]) == nome:
                    meu = {"nome": meu, "pede": ""} if isinstance(meu, str) else dict(meu)
                    for chave, valor in (("texto", objetivo), ("leitura", leitura)):
                        if valor:
                            meu[chave] = valor
                        else:
                            meu.pop(chave, None)
                    meus[n] = meu
            return None, 200, ["Anotação salva."]
        return com_progresso(pedido, mudar)

    @rota("POST", "/api/jogo/skill/link")
    def link(pedido):
        def mudar(skill, roadmaps, progresso, nos):
            bruto = texto(pedido.corpo, "link", TAM_LINK, obrigatorio=False)
            arrumado = k.arrumar_link(bruto)
            if arrumado is None:
                return "Isso não é um endereço da web.", 400, []
            k.da_skill(progresso, skill)["link"] = arrumado
            return None, 200, ["Link salvo." if arrumado else "Link apagado."]
        return com_progresso(pedido, mudar)

    @rota("POST", "/api/jogo/skill/tarefa")
    def tarefa(pedido):
        """A tarefa da próxima etapa do talento na agenda de hoje, como o gerador do app (aceitar_sugestao) faz."""
        skill = skill_do(pedido)
        roadmaps, progresso = k.carregar_roadmaps(), k.carregar_progresso()
        nos = k.arvore(roadmaps, progresso, skill)
        nome = talento_do(pedido.corpo, nos)
        if not nome:
            return {"erro": "Talento não encontrado nesta skill."}, 404
        feitos = k.da_skill(progresso, skill)["feitos"]
        etapa = etapa_para_tarefa(progresso, nos, feitos, skill, nome)
        if not etapa:
            return {"erro": "Falta a base: " + "; ".join(k.falta_aprender(nos, feitos, nome))}, 409
        if etapa == "aprender":
            nivel = estado_do_jogo(pedido.hoje)["niveis"].get(skill, 1)
            custo = k.custo_do_talento(nos, nome)
            if k.pontos_livres(nivel, progresso, skill) < custo:  # a mesma trava de sugerir_tarefas
                return {"erro": f"Sem ponto de talento: custa {custo}. Suba a skill de nível."}, 409
        titulo, dificuldade, _ = k.tarefa_de_talento(roadmaps, skill, nome, etapa, progresso)
        eventos = k.carregar()
        if any(e.get("titulo") == titulo for e in k.do_dia(eventos, pedido.hoje)):
            return {"erro": "Essa tarefa já está na agenda de hoje."}, 409
        eventos.append({"id": k.uuid.uuid4().hex, "data": pedido.hoje.isoformat(), "hora": "", "tipo": "tarefa",
                        "titulo": titulo, "prioridade": False, "repete": "", "dificuldade": dificuldade,
                        "subeixo": skill, "talento": nome, "etapa": etapa})
        k.salvar(eventos)
        return {"ok": True, "avisos": [f"Na agenda de hoje: {titulo}"], "skill": detalhe(skill, pedido.hoje)}, 200

    # ------------------------------------------------------------------ Conquistas e enciclopédia
    def conquistas(hoje):
        loja = k.carregar_loja()
        j = estado_do_jogo(hoje, loja)
        x = k.carregar_expedicao(hoje)
        usando = loja.get("titulo") if loja.get("titulo") in j["conquistas"] else ""
        categorias = []
        for categoria, grupo in k.CATEGORIAS.items():
            itens = []
            for nome, como, medida, meta, moedas, titulo in grupo:
                tem = nome in j["conquistas"]
                itens.append({"nome": nome, "como": como, "atual": min(medida(j), meta), "meta": meta, "moedas": moedas,
                              "titulo": titulo, "tem": tem, "usando": usando == nome})
            categorias.append({"nome": categoria, "ganhas": sum(i["tem"] for i in itens), "total": len(itens), "itens": itens})
        # cópia de Ficha.livro_de_chefes / livro_de_eventos / livro_de_lugares / livro_de_objetos (GTK), sem revelar o não visto
        chefes = []
        for skill, (nome, fala) in k.INIMIGOS.items():
            vitorias = sum(v["skill"] == skill for v in x["vitorias"])
            mortes = sum(t.get("morto_por") == skill for t in x["cemiterio"])
            visto = bool(vitorias or mortes or (j["chefe"] and j["chefe"]["skill"] == skill))
            chefes.append({"visto": visto, "nome": nome if visto else "", "fala": fala if visto else "",
                           "fraqueza": k.SUBEIXOS[skill], "vitorias": vitorias, "mortes": mortes})
        vezes = x["codex"]["eventos"]
        eventos = [{"visto": bool(vezes.get(c)), "nome": n if vezes.get(c) else "", "texto": t if vezes.get(c) else "",
                    "vezes": vezes.get(c, 0)} for c, (n, t) in k.EVENTOS.items()]
        porta, salas_vistas, fundo = k.porta_do_dia(hoje), x["codex"]["salas"], k.andar_mais_fundo(x)
        salas = [{"visto": bool(salas_vistas.get(c) or c == porta), "nome": n if (salas_vistas.get(c) or c == porta) else "",
                  "texto": t if (salas_vistas.get(c) or c == porta) else "", "vezes": salas_vistas.get(c, 0), "hoje": c == porta}
                 for c, (n, t) in k.SALAS.items()]
        abertas = min(len(k.MASMORRAS), max(0, fundo - 1) // k.ANDARES_POR_CHEFE + 1)
        masmorras = [{"visto": n < abertas, "nome": nome if n < abertas else "", "texto": texto_ if n < abertas else "",
                      "andares": f"{n * k.ANDARES_POR_CHEFE + 1}–{(n + 1) * k.ANDARES_POR_CHEFE}"}
                     for n, (nome, texto_) in enumerate(k.MASMORRAS)]
        meus = k.posses(loja, x)
        reliquias, suprimentos = k.reliquias_ja_vistas(x), k.suprimentos_ja_vistos(x)
        objetos = {
            "equipamento": sorted(k.EQUIPAMENTOS[i][1] for i in meus), "total_equipamento": len(k.EQUIPAMENTOS),
            "bencaos": [{"nome": n, "texto": t} for c, (n, t) in k.RELIQUIAS.items() if c in reliquias],
            "total_bencaos": len(k.RELIQUIAS),
            "suprimentos": [{"nome": n, "texto": t} for c, (_, n, t, _p) in k.SUPRIMENTOS.items() if c in suprimentos],
            "total_suprimentos": len(k.SUPRIMENTOS)}
        return {"ganhas": len(j["conquistas"]), "total": len(k.CONQUISTAS), "recompensas": j["recompensas"],
                "titulo": k.com_titulo(j), "usando": usando, "categorias": categorias,
                "bestiario": {"chefes": chefes, "vistos": sum(c["visto"] for c in chefes), "derrotados": j["vitorias"]},
                "eventos": eventos, "salas": salas, "masmorras": masmorras, "objetos": objetos}

    @rota("GET", "/api/jogo/conquistas")
    def ver_conquistas(pedido):
        return conquistas(pedido.hoje), 200

    @rota("POST", "/api/jogo/titulo")
    def titulo(pedido):
        nome = pedido.corpo.get("nome")
        if not isinstance(nome, str) or not any(c[0] == nome for c in k.CONQUISTAS):
            return {"erro": "Conquista desconhecida."}, 400
        loja = k.carregar_loja()
        j = estado_do_jogo(pedido.hoje, loja)
        if not k.equipar(loja, nome, j):
            return {"erro": "Essa conquista ainda não é sua."}, 409
        k.salvar_loja(loja)
        aviso = "Título tirado." if not loja.get("titulo") else f"Título equipado: “{k.titulo_equipado(loja, j)}”."
        return {"ok": True, "avisos": [aviso], "conquistas": conquistas(pedido.hoje)}, 200
