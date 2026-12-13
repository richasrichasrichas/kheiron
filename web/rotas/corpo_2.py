"""Rotas de corpo-2 da página web (Dieta e Medidas). Veja web/CONTRATO.md.

Dieta (porte de Janela.abrir_dieta):
  GET  /api/corpo/dieta?d=            refeições do dia, totais, metas, água, 14 dias, alvo calculado do corpo, alimentos seus
  POST /api/corpo/dieta/refeicao      {dia, refeicao, texto, qualidade, kcal, proteina, carbo, gordura, fibras}
  POST /api/corpo/dieta/apagar        {dia, indice}  (o app só desfaz a última; aqui qualquer uma)
  POST /api/corpo/dieta/agua          {dia, copos}   (+1 / -1)
  POST /api/corpo/dieta/metas         {kcal, proteina, carbo, gordura, fibras}
  POST /api/corpo/dieta/metas/alvo    aplica o alvo calculado pelo corpo (como "Aplicar às metas da dieta")
  GET  /api/corpo/alimentos?q=        busca no servidor (TACO + seus), no máximo 20
  POST /api/corpo/alimentos/porcao    {nome, origem, gramas} -> nutrientes da porção
  POST /api/corpo/alimentos           cria alimento seu (por 100 g)
  POST /api/corpo/alimentos/apagar    {nome} apaga alimento seu
Medidas (porte de JanelaAvulsa.pagina_corpo):
  GET  /api/corpo/medidas?d=          perfil, histórico, tendência, composição, gasto, alvo calórico
  POST /api/corpo/medidas             {dia, peso, gordura, cintura, <outras medidas>, dobra_*}
  POST /api/corpo/medidas/apagar      {dia}
  POST /api/corpo/perfil              {altura, meta, sexo, nascimento, atividade, objetivo, ritmo}
Medidas do corpo não rendem XP nem moedas (regra do app): nenhuma rota daqui mexe no jogo.

Cópias de lógica que só existe na janela GTK: o texto das linhas de composição (_composicao) e a escolha do alvo
(_alvo_do_corpo) vêm de pagina_corpo; as contas em si são as funções puras do app, chamadas por k.*.
"""
from datetime import date, timedelta

LIMITE_BUSCA = 20
MAX_PROPRIOS = 500
MAX_REFEICOES_NO_DIA = 50
MAX_TEXTO = 200
MAX_NOME_ALIMENTO = 80
DIAS_PARA_TRAS = 366
HISTORICO_MAXIMO = 120
SERIE_MAXIMA = 365
COPOS_MAXIMOS = 100
CHAVES = ("kcal", "proteina", "carbo", "gordura", "fibras")


def registrar(k, rota):
    # ------------------------------------------------------------------ validação
    def corpo_de(pedido):
        if not isinstance(pedido.corpo, dict):
            raise ValueError("Corpo do pedido inválido.")
        return pedido.corpo

    def dia_de(pedido, nome="dia"):
        """AAAA-MM-DD do corpo (ou ?d=), nunca no futuro nem mais de um ano atrás."""
        bruto = pedido.consulta.get("d") if pedido.consulta.get("d") else None
        if bruto is None and isinstance(pedido.corpo, dict):
            bruto = pedido.corpo.get(nome)
        if bruto in (None, ""):
            return pedido.hoje
        if not isinstance(bruto, str):
            raise ValueError("Dia no formato AAAA-MM-DD.")
        try:
            dia = date.fromisoformat(bruto)
        except ValueError:
            raise ValueError("Dia no formato AAAA-MM-DD.") from None
        if dia > pedido.hoje:
            raise ValueError("Esse dia ainda não chegou.")
        if (pedido.hoje - dia).days > DIAS_PARA_TRAS:
            raise ValueError("Esse dia é antigo demais (até um ano atrás).")
        return dia

    def texto_de(valor, nome, maximo):
        if valor is None:
            return ""
        if not isinstance(valor, str):
            raise ValueError(f"{nome}: use texto.")
        valor = valor.strip()
        if len(valor) > maximo:
            raise ValueError(f"{nome}: no máximo {maximo} caracteres.")
        return valor

    def numero_de(valor, nome):
        """Número ou texto curto com número; booleano, lista etc. são recusados."""
        if valor is None:
            return ""
        if isinstance(valor, bool) or not isinstance(valor, (int, float, str)):
            raise ValueError(f"{nome}: use um número.")
        if isinstance(valor, str) and len(valor) > 20:
            raise ValueError(f"{nome}: número longo demais.")
        return valor

    def inteiro_de(valor, nome, minimo, maximo):
        if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor != int(valor):
            raise ValueError(f"{nome}: use um número inteiro.")
        if not minimo <= valor <= maximo:
            raise ValueError(f"{nome}: entre {minimo} e {maximo}.")
        return int(valor)

    def nutrientes_de(corpo):
        return {c: numero_de(corpo.get(c), k.NUTRIENTES[c][0]) for c in CHAVES}

    # ------------------------------------------------------------------ dieta
    def alvo_do_corpo(pedido):
        """Alvo calórico e de macros calculado pelo corpo (a mesma conta do bloco 'Meta calórica' do app) ou None."""
        corpo, dieta = k.carregar_corpo(), k.ler_json(k.DIETA, {})
        g = k.gasto_real(corpo, dieta, pedido.hoje)
        return k.calorias_alvo(corpo, g["estimado"], pedido.hoje), g

    def lista_de_refeicoes(dieta, dia):
        saida = []
        for i, r in enumerate(dieta.get(dia.isoformat(), {}).get("refeicoes", [])):
            saida.append({"indice": i, "refeicao": r.get("refeicao", "lanche"), "nome": k.REFEICOES.get(r.get("refeicao"), "Lanche"),
                          "texto": r.get("texto", ""), "qualidade": r.get("qualidade", 3),
                          **{c: r.get(c, 0) for c in CHAVES}})
        return saida

    def estado_da_dieta(pedido, dia):
        dieta = k.ler_json(k.DIETA, {})
        if not isinstance(dieta, dict):
            dieta = {}
        metas, totais = k.metas_da_dieta(dieta), k.totais_da_dieta(dieta, dia)
        resumo = k.resumo_da_dieta(dieta, pedido.hoje)
        dias = []
        for n in range(13, -1, -1):
            d = pedido.hoje - timedelta(days=n)
            dias.append({"dia": d.isoformat(), **k.totais_da_dieta(dieta, d), "agua": dieta.get(d.isoformat(), {}).get("agua", 0)})
        alvo, g = alvo_do_corpo(pedido)
        proprios = k.carregar_alimentos_proprios()
        return {
            "dia": dia.isoformat(), "hoje": pedido.hoje.isoformat(),
            "refeicoes": lista_de_refeicoes(dieta, dia), "totais": totais, "metas": metas, "metas_padrao": k.METAS_PADRAO,
            "agua": dieta.get(dia.isoformat(), {}).get("agua", 0), "meta_de_agua": k.meta_de_agua(),
            "resumo": {"qualidade": None if resumo["qualidade"] is None else round(resumo["qualidade"], 1),
                       "kcal_media": None if resumo["kcal_media"] is None else round(resumo["kcal_media"]),
                       "dias_com_registro": resumo["dias_com_registro"], "dias_na_meta": resumo["dias_na_meta"]},
            "dias": dias,
            "tipos": [[c, n] for c, n in k.REFEICOES.items()],
            "nutrientes": [[c, n, u] for c, (n, u) in k.NUTRIENTES.items()],
            "alvo": alvo, "gasto_estimado": g["estimado"],
            "proprios": [{"nome": a["nome"], "kcal": a.get("kcal", 0)} for a in proprios],
        }

    @rota("GET", "/api/corpo/dieta")
    def dieta_do_dia(pedido):
        return estado_da_dieta(pedido, dia_de(pedido)), 200

    @rota("POST", "/api/corpo/dieta/refeicao")
    def anotar_refeicao(pedido):
        corpo = corpo_de(pedido)
        dia = dia_de(pedido)
        dieta = k.ler_json(k.DIETA, {})
        if len(dieta.get(dia.isoformat(), {}).get("refeicoes", [])) >= MAX_REFEICOES_NO_DIA:
            return {"erro": f"No máximo {MAX_REFEICOES_NO_DIA} refeições por dia."}, 400
        refeicao = corpo.get("refeicao", "lanche")
        if not isinstance(refeicao, str) or refeicao not in k.REFEICOES:
            raise ValueError("Refeição desconhecida.")
        k.registrar_refeicao(dieta, dia, refeicao, texto_de(corpo.get("texto"), "Descrição", MAX_TEXTO),
                             inteiro_de(corpo.get("qualidade", 3), "Qualidade", 1, 5), **nutrientes_de(corpo))
        k.gravar_json(k.DIETA, dieta)
        return estado_da_dieta(pedido, dia), 200

    @rota("POST", "/api/corpo/dieta/apagar")
    def apagar_refeicao(pedido):
        corpo = corpo_de(pedido)
        dia = dia_de(pedido)
        dieta = k.ler_json(k.DIETA, {})
        lista = dieta.get(dia.isoformat(), {}).get("refeicoes", [])
        indice = inteiro_de(corpo.get("indice"), "Refeição", 0, 10 ** 6)
        if indice >= len(lista):
            return {"erro": "Essa refeição não existe mais."}, 404
        lista.pop(indice)
        k.gravar_json(k.DIETA, dieta)
        return estado_da_dieta(pedido, dia), 200

    @rota("POST", "/api/corpo/dieta/agua")
    def agua(pedido):
        corpo = corpo_de(pedido)
        dia = dia_de(pedido)
        copos = inteiro_de(corpo.get("copos", 1), "Copos", -COPOS_MAXIMOS, COPOS_MAXIMOS)
        dieta = k.ler_json(k.DIETA, {})
        k.registrar_agua(dieta, dia, copos)
        dieta[dia.isoformat()]["agua"] = min(dieta[dia.isoformat()]["agua"], COPOS_MAXIMOS)
        k.gravar_json(k.DIETA, dieta)
        return estado_da_dieta(pedido, dia), 200

    @rota("POST", "/api/corpo/dieta/metas")
    def metas(pedido):
        corpo = corpo_de(pedido)
        dieta = k.ler_json(k.DIETA, {})
        k.definir_metas(dieta, **{c: numero_de(corpo.get(c), k.NUTRIENTES[c][0]) for c in CHAVES})
        k.gravar_json(k.DIETA, dieta)
        return estado_da_dieta(pedido, pedido.hoje), 200

    def aplicar_alvo(pedido):
        alvo, _ = alvo_do_corpo(pedido)
        if not alvo:
            return None
        dieta = k.ler_json(k.DIETA, {})
        k.definir_metas(dieta, kcal=str(alvo["kcal"]), proteina=str(alvo["proteina"]), carbo=str(alvo["carbo"]),
                        gordura=str(alvo["gordura"]))
        k.gravar_json(k.DIETA, dieta)
        return alvo

    @rota("POST", "/api/corpo/dieta/metas/alvo")
    def metas_pelo_corpo(pedido):
        if not aplicar_alvo(pedido):
            return {"erro": "Ainda não há gasto estimado: preencha o perfil e registre o peso na aba Medidas."}, 409
        return estado_da_dieta(pedido, pedido.hoje), 200

    # ------------------------------------------------------------------ alimentos
    def alimento_publico(a):
        return {"nome": a["nome"], "categoria": a.get("categoria", ""), "origem": a["origem"],
                **{c: a.get(c, 0) for c in CHAVES}}

    @rota("GET", "/api/corpo/alimentos")
    def buscar(pedido):
        consulta = pedido.consulta.get("q", "")
        if not isinstance(consulta, str) or len(consulta) > 80:
            return {"erro": "Busca longa demais."}, 400
        return {"q": consulta.strip(), "alimentos": [alimento_publico(a) for a in k.buscar_alimentos(consulta, LIMITE_BUSCA)]}, 200

    @rota("POST", "/api/corpo/alimentos/porcao")
    def porcao(pedido):
        corpo = corpo_de(pedido)
        nome, origem = texto_de(corpo.get("nome"), "Nome", MAX_NOME_ALIMENTO), corpo.get("origem")
        gramas = k._numero(numero_de(corpo.get("gramas"), "Quantidade"), "Quantidade")
        if gramas <= 0:
            raise ValueError("Quantidade em gramas, como 150.")
        achado = next((a for a in k.buscar_alimentos(nome, 200) if a["nome"] == nome and a["origem"] == origem), None)
        if not achado:
            return {"erro": "Alimento não encontrado."}, 404
        return {"alimento": alimento_publico(achado), "gramas": gramas, "porcao": k.nutrientes_da_porcao(achado, gramas)}, 200

    @rota("POST", "/api/corpo/alimentos")
    def criar_alimento(pedido):
        corpo = corpo_de(pedido)
        proprios = k.ler_json(k.ALIMENTOS, [])
        if not isinstance(proprios, list):
            proprios = []
        if len(proprios) >= MAX_PROPRIOS:
            return {"erro": f"No máximo {MAX_PROPRIOS} alimentos seus."}, 400
        novo = k.novo_alimento(texto_de(corpo.get("nome"), "Nome", MAX_NOME_ALIMENTO), **nutrientes_de(corpo),
                               proprios=k.carregar_alimentos_proprios())
        k.gravar_json(k.ALIMENTOS, proprios + [novo])
        return {"alimento": alimento_publico({**novo, "origem": "meu"})}, 200

    @rota("POST", "/api/corpo/alimentos/apagar")
    def apagar_alimento(pedido):
        nome = texto_de(corpo_de(pedido).get("nome"), "Nome", MAX_NOME_ALIMENTO)
        atuais = k.ler_json(k.ALIMENTOS, [])
        resto = [a for a in atuais if isinstance(a, dict) and a.get("nome") != nome]
        if len(resto) == len(atuais):
            return {"erro": "Você não tem esse alimento."}, 404
        k.gravar_json(k.ALIMENTOS, resto)
        return {"ok": True}, 200

    # ------------------------------------------------------------------ corpo
    def _composicao(corpo, hoje):
        """Cópia da montagem de pagina_corpo: as leituras de composição corporal, em dados."""
        comp = k.composicao_corporal(corpo, hoje)
        sexo = corpo.get("pessoa", {}).get("sexo")
        return {
            "imc": None if comp["imc"] is None else round(comp["imc"], 1),
            "rcq": None if comp["rcq"] is None else round(comp["rcq"], 2),
            "rcq_referencia": 0.85 if sexo == "f" else 0.90,
            "rce": None if comp["rce"] is None else round(comp["rce"], 2),
            "estimativas": [{"metodo": m, "valor": v, "usada": m == comp["fonte"]} for m, v in comp["estimativas"]],
            "gordura": comp["gordura"], "massa_gorda": comp["massa_gorda"], "massa_magra": comp["massa_magra"],
            "ffmi": None if comp["ffmi"] is None else round(comp["ffmi"], 1),
        }

    def _perfil(corpo):
        pessoa = corpo.get("pessoa", {})
        return {"altura": corpo.get("altura"), "meta": corpo.get("meta"), "sexo": pessoa.get("sexo", ""),
                "nascimento": pessoa.get("nascimento", ""), "atividade": pessoa.get("atividade", "leve"),
                "objetivo": pessoa.get("objetivo", "manter"), "ritmo": pessoa.get("ritmo") or 0.5}

    def estado_do_corpo(pedido, dia):
        corpo, dieta, hoje = k.carregar_corpo(), k.ler_json(k.DIETA, {}), pedido.hoje
        if not isinstance(corpo.get("registros"), dict):
            corpo["registros"] = {}
        resumo = k.resumo_do_corpo(corpo, hoje)
        g = k.gasto_real(corpo, dieta, hoje)
        alvo = k.calorias_alvo(corpo, g["estimado"], hoje)
        registros = corpo["registros"]
        historico = [{"dia": d, **registros[d]} for d in sorted(registros, reverse=True)[:HISTORICO_MAXIMO]]
        serie = [{"dia": d, "peso": p, "tendencia": t} for d, p, t in resumo["serie"][-SERIE_MAXIMA:]]
        ini = g["inicial"]
        return {
            "dia": dia.isoformat(), "hoje": hoje.isoformat(), "registro": registros.get(dia.isoformat()),
            "perfil": _perfil(corpo), "historico": historico, "serie": serie,
            "linhas": resumo["linhas"], "aviso": resumo["aviso"], "composicao": _composicao(corpo, hoje),
            "gasto": {"inicial": ini, "real": g["bruto"], "kcal_media": g["kcal_media"], "kg_por_semana": g["kg_por_semana"],
                      "estimado": g["estimado"], "confianca": g["confianca"], "dias_dieta": g["dias_dieta"], "pesagens": g["pesagens"],
                      "motivo": g["motivo"], "janela": k.JANELA_DO_GASTO,
                      "evolucao": [{"dia": d, "kcal": v} for d, v in k.historico_do_gasto(corpo, dieta, hoje)]},
            "alvo": alvo, "objetivo_texto": k.OBJETIVOS[_perfil(corpo)["objetivo"]],
            "opcoes": {"atividades": [[c, t] for c, (_, t) in k.FATORES_DE_ATIVIDADE.items()],
                       "objetivos": [[c, t] for c, t in k.OBJETIVOS.items()],
                       "medidas": [[c, n, u, lo, hi] for c, (n, u, lo, hi) in k.MEDIDAS.items() if c != "cintura"],
                       "dobras": [[c, n, lo, hi] for c, (n, lo, hi) in k.DOBRAS.items()]},
        }

    @rota("GET", "/api/corpo/medidas")
    def medidas(pedido):
        return estado_do_corpo(pedido, dia_de(pedido)), 200

    @rota("POST", "/api/corpo/medidas")
    def registrar_medidas(pedido):
        corpo = corpo_de(pedido)
        dia = dia_de(pedido)
        dados = k.carregar_corpo()
        if not isinstance(dados.get("registros"), dict):
            dados["registros"] = {}
        conhecidas = {"dia", "peso", "gordura", "cintura"}
        extras = {}
        for chave, valor in corpo.items():
            if chave in conhecidas:
                continue
            if chave not in k.MEDIDAS and not (chave.startswith("dobra_") and chave[6:] in k.DOBRAS):
                raise ValueError(f"Medida desconhecida: {chave[:30]}.")
            valor = numero_de(valor, chave)
            if str(valor).strip():
                extras[chave] = valor
        k.registrar_corpo(dados, dia, numero_de(corpo.get("peso"), "Peso"), numero_de(corpo.get("gordura"), "Percentual de gordura"),
                          numero_de(corpo.get("cintura"), "Cintura"), extras)
        k.gravar_json(k.CORPO, dados)
        return estado_do_corpo(pedido, dia), 200

    @rota("POST", "/api/corpo/medidas/apagar")
    def apagar_medidas(pedido):
        dia = dia_de(pedido)
        dados = k.carregar_corpo()
        if not k.desfazer_corpo(dados, dia):
            return {"erro": "Não há registro nesse dia."}, 404
        k.gravar_json(k.CORPO, dados)
        return estado_do_corpo(pedido, pedido.hoje), 200

    @rota("POST", "/api/corpo/perfil")
    def perfil(pedido):
        corpo = corpo_de(pedido)
        dados = k.carregar_corpo()
        dados["pessoa"] = dict(dados.get("pessoa") or {})
        for chave in ("sexo", "nascimento", "atividade", "objetivo"):
            if corpo.get(chave) is not None and not isinstance(corpo[chave], str):
                raise ValueError(f"{chave.capitalize()}: use texto.")
        k.definir_perfil(dados, numero_de(corpo.get("altura"), "Altura") if "altura" in corpo else None,
                         numero_de(corpo.get("meta"), "Meta") if "meta" in corpo else None)
        k.definir_pessoa(dados, corpo.get("sexo"), texto_de(corpo.get("nascimento"), "Nascimento", 12), corpo.get("atividade"),
                         corpo.get("objetivo"), numero_de(corpo.get("ritmo"), "Ritmo") if "ritmo" in corpo else None)
        k.gravar_json(k.CORPO, dados)
        return estado_do_corpo(pedido, pedido.hoje), 200

    @rota("POST", "/api/corpo/medidas/alvo")
    def alvo_nas_metas(pedido):
        if not aplicar_alvo(pedido):
            return {"erro": "Ainda não há gasto estimado: preencha o perfil e registre o peso."}, 409
        return estado_do_corpo(pedido, pedido.hoje), 200
