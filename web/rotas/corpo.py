"""Rotas da área 'corpo' da página web (parte 1: Treino e Sono). Veja web/CONTRATO.md.

As regras vêm do app (registrar_aerobico, registrar_forca, anotar_sono, pagar_elo, salvar_ajuste_de_sono...). O que só existia
dentro da classe GTK (pré-visualização do formulário, aviso de recorde aeróbico, listas) foi copiado aqui em funções puras
e está marcado com "cópia".
"""
from datetime import date, timedelta

MAX_TEXTO = 4000  # caracteres do campo de exercícios
MAX_LINHAS = 40  # exercícios por sessão
MAX_NOTA = 200
MAX_POR_DIA = 20  # sessões no mesmo dia
MAX_MODELOS = 60  # por modalidade
DIAS_PARA_TRAS = 366  # treino: até um ano atrás
DIAS_DE_SONO = 30  # sono: noites que dá para anotar ou corrigir
MODOS = ("modelo", "ultima", "progressao")
SEMANAS_NO_GRAFICO = 8
NOITES_NO_GRAFICO = 14


def registrar(k, rota):
    # ------------------------------------------------------------------ utilidades
    def dia_do_corpo(pedido, nome="dia", minimo_dias=DIAS_PARA_TRAS):
        bruto = pedido.corpo.get(nome) or pedido.consulta.get(nome)
        if not bruto:
            return pedido.hoje
        try:
            dia = date.fromisoformat(str(bruto))
        except ValueError:
            raise ValueError("Data no formato AAAA-MM-DD.") from None
        if dia > pedido.hoje:
            raise ValueError("Esse dia ainda não chegou.")
        if (pedido.hoje - dia).days > minimo_dias:
            raise ValueError(f"Só dá para anotar até {minimo_dias} dias atrás.")
        return dia

    def texto(corpo, nome, maximo, obrigatorio=False, rotulo=None):
        valor = corpo.get(nome, "")
        if valor is None:
            valor = ""
        if not isinstance(valor, (str, int, float)) or isinstance(valor, bool):
            raise ValueError(f"{rotulo or nome.capitalize()}: texto inválido.")
        valor = str(valor).strip()
        if len(valor) > maximo:
            raise ValueError(f"{rotulo or nome.capitalize()}: até {maximo} caracteres.")
        if obrigatorio and not valor:
            raise ValueError(f"Informe {rotulo or nome}.")
        return valor

    def esforco(corpo):
        bruto = corpo.get("intensidade", 3)
        if isinstance(bruto, bool) or not isinstance(bruto, (int, float, str)):
            raise ValueError("Esforço de 1 a 5.")
        try:
            valor = int(float(str(bruto).replace(",", ".")))
        except ValueError:
            raise ValueError("Esforço de 1 a 5.") from None
        if not 1 <= valor <= 5:
            raise ValueError("Esforço de 1 a 5.")
        return valor

    def treinos_do_disco():
        dados = k.ler_json(k.TREINO, {})
        return dados if isinstance(dados, dict) else {}

    def lista_do_dia(treinos, dia):
        lista = treinos.get(dia.isoformat(), [])
        return lista if isinstance(lista, list) else []

    # ------------------------------------------------------------------ treino: leitura
    def sessao_web(dia, indice, s):
        """Uma sessão como a página mostra (tolerante a registro antigo ou incompleto)."""
        try:
            descricao = k.descricao_da_sessao(s)
        except (KeyError, TypeError, ValueError):
            descricao = f"{k.TIPOS_DE_TREINO.get(s.get('tipo'), 'Treino')}: {s.get('minutos', 0)} min"
        series = [x for x in s.get("series", []) if isinstance(x, dict) and {"exercicio", "carga", "reps", "series"} <= set(x)]
        return {"dia": dia, "indice": indice, "tipo": s.get("tipo", "outro"), "tipo_nome": k.TIPOS_DE_TREINO.get(s.get("tipo"), "Treino"),
                "modalidade": k.modalidade_de(s), "minutos": s.get("minutos", 0), "intensidade": s.get("intensidade", 3),
                "nota": s.get("nota", ""), "descricao": descricao, "distancia": s.get("distancia"), "fc_media": s.get("fc_media"),
                "ritmo": k.ritmo_de(s) if s.get("distancia") and s.get("minutos") else None,
                "series": series, "volume": round(sum(x["carga"] * x["reps"] * x["series"] for x in series))}

    def sessoes_do_dia(treinos, dia):
        return [sessao_web(dia.isoformat(), i, s) for i, s in enumerate(lista_do_dia(treinos, dia)) if isinstance(s, dict)]

    def recentes(treinos, hoje, limite=30):
        saida = []
        for d in sorted((d for d in treinos if isinstance(d, str) and d < hoje.isoformat()), reverse=True):
            lista = treinos[d] if isinstance(treinos[d], list) else []
            for i in range(len(lista) - 1, -1, -1):
                if isinstance(lista[i], dict):
                    saida.append(sessao_web(d, i, lista[i]))
            if len(saida) >= limite:
                break
        return saida[:limite]

    def minutos_por_semana(treinos, hoje):
        """Os minutos treinados em cada janela de 7 dias, da mais antiga para a atual, separados por modalidade."""
        saida = []
        for j in range(SEMANAS_NO_GRAFICO - 1, -1, -1):
            fim = hoje - timedelta(days=7 * j)
            inicio = fim - timedelta(days=6)
            total = {"aerobico": 0, "forca": 0, "outra": 0}
            for n in range(7):
                for s in lista_do_dia(treinos, inicio + timedelta(days=n)):
                    if isinstance(s, dict) and isinstance(s.get("minutos"), (int, float)):
                        total[k.modalidade_de(s)] += s["minutos"]
            saida.append({"inicio": inicio.isoformat(), "fim": fim.isoformat(), **total, "minutos": sum(total.values())})
        return saida

    def recordes_web(treinos):
        aero = {}
        for tipo, r in k.recordes_aerobicos(treinos).items():
            aero[tipo] = {"nome": k.TIPOS_DE_TREINO[tipo], "maior": {"distancia": r["maior"]["distancia"], "dia": r["maior"]["dia"]}}
            if r.get("ritmo"):
                aero[tipo]["ritmo"] = {"texto": k.ritmo_de(r["ritmo"]), "distancia": r["ritmo"]["distancia"], "dia": r["ritmo"]["dia"]}
        forca = sorted(k.recordes_de_forca(treinos).values(), key=lambda r: -r["e1rm"])[:12]
        return {"aerobico": aero, "forca": forca}

    def estado_do_treino(hoje):
        treinos = treinos_do_disco()
        semana = k.semana_do_treino(treinos, hoje)
        exercicios = k.resumo_dos_exercicios(treinos, hoje)
        modelos = k.carregar_modelos()
        minimo, maximo = k.SERIES_POR_GRUPO_NA_SEMANA
        return {
            "hoje": hoje.isoformat(),
            "tipos": {"aerobico": [[t, k.TIPOS_DE_TREINO[t]] for t in k.AEROBICOS], "forca": [[t, k.TIPOS_DE_TREINO[t]] for t in k.FORCA]},
            "semana": {**semana, "meta_forca": k.SESSOES_DE_FORCA_POR_SEMANA, "faixa_series": [minimo, maximo],
                       "piso_carga": k.PISO_DA_CARGA, "limite_carga": k.LIMITE_DA_CARGA,
                       "equivalente_oms": k.minutos_equivalentes(treinos, hoje), "meta_oms": k.META_DA_OMS,
                       "minutos": semana["aerobico_min"] + sum(
                           s["minutos"] for n in range(7) for s in lista_do_dia(treinos, hoje - timedelta(days=n))
                           if isinstance(s, dict) and k.modalidade_de(s) != "aerobico" and isinstance(s.get("minutos"), (int, float)))},
            "parado": k.resumo_do_treino(treinos, hoje)["parado"],
            "hoje_lista": sessoes_do_dia(treinos, hoje),
            "recentes": recentes(treinos, hoje),
            "recordes": recordes_web(treinos),
            "exercicios": [{**r, "volume": round(r["volume"]), "volume_semana": round(r["volume_semana"])} for r in exercicios[:40]],
            "semanas": minutos_por_semana(treinos, hoje),
            "modelos": {m: sorted(modelos.get(m, {})) for m in ("forca", "aerobico")},
            "ultimo": {m: k.ultima_sessao_de(treinos, m) is not None for m in ("forca", "aerobico")},
        }

    @rota("GET", "/api/corpo/treino")
    def treino(pedido):
        return estado_do_treino(pedido.dia()), 200

    # ------------------------------------------------------------------ treino: busca, prévia, evolução
    @rota("GET", "/api/corpo/treino/exercicios")
    def exercicios(pedido):
        consulta = str(pedido.consulta.get("q", "")).strip()[:60]
        try:
            limite = max(1, min(30, int(pedido.consulta.get("limite", 12))))
        except ValueError:
            raise ValueError("Limite inválido.") from None
        if not consulta:
            return {"itens": [], "q": ""}, 200
        treinos = treinos_do_disco()
        achados = k.buscar_exercicios(consulta, limite, incluir_alongamento=pedido.consulta.get("alongamento") == "1")
        return {"q": consulta, "itens": [{"nome": e["nome"], "descricao": k.descricao_do_exercicio(e),
                                          "sugestao": k.sugestao_de_carga(treinos, e["nome"])} for e in achados]}, 200

    def linhas_da_previa(corpo, treinos):
        """Cópia da pré-visualização que o formulário do app GTK mostra (ritmo no aeróbico; séries, volume e 1RM na força)."""
        if corpo.get("modalidade") == "aerobico":
            try:
                s = {"tipo": corpo.get("tipo"), "minutos": float(str(corpo.get("minutos", "")).replace(",", ".")),
                     "distancia": float(str(corpo.get("distancia", "")).replace(",", "."))}
                ritmo = k.ritmo_de(s) if s["tipo"] in k.AEROBICOS else None
            except (ValueError, ZeroDivisionError):
                return [], ""
            return ([f"Ritmo: {ritmo}"] if ritmo else []), ""
        conteudo = texto(corpo, "texto", MAX_TEXTO)
        if not conteudo:
            return [], ""
        try:
            series = k.interpretar_series(conteudo)
        except ValueError as erro:
            return [], str(erro)
        volume = sum(x["carga"] * x["reps"] * x["series"] for x in series)
        melhor = max(series, key=lambda x: k.e1rm(x["carga"], x["reps"]))
        linhas = [f"{sum(x['series'] for x in series)} séries · volume {volume:,.0f} kg".replace(",", ".")
                  + (f" · maior carga {max(x['carga'] for x in series):g} kg" if volume else "")]
        if k.e1rm(melhor["carga"], melhor["reps"]):
            linhas.append(f"1RM estimado de {melhor['exercicio']}: {k.e1rm(melhor['carga'], melhor['reps']):.1f} kg")
        for nome in dict.fromkeys(x["exercicio"] for x in series):
            dica = k.sugestao_de_carga(treinos, nome)
            if dica:
                linhas.append(f"{nome}: {dica}")
        return linhas, ""

    @rota("POST", "/api/corpo/treino/previa")
    def previa(pedido):
        linhas, aviso = linhas_da_previa(pedido.corpo, treinos_do_disco())
        return {"linhas": linhas, "aviso": aviso}, 200

    @rota("GET", "/api/corpo/treino/evolucao")
    def evolucao(pedido):
        nome = str(pedido.consulta.get("exercicio", "")).strip()[:120]
        if not nome:
            raise ValueError("Escolha um exercício.")
        chave = nome.lower()
        pontos = []
        treinos = treinos_do_disco()
        for dia in sorted(d for d in treinos if isinstance(d, str)):
            achadas = [x for s in lista_do_dia(treinos, date.fromisoformat(dia)) if isinstance(s, dict)
                       for x in s.get("series", []) if isinstance(x, dict) and str(x.get("exercicio", "")).lower() == chave]
            if achadas:
                pontos.append({"dia": dia, "carga": max(x["carga"] for x in achadas),
                               "e1rm": max(round(k.e1rm(x["carga"], x["reps"]), 1) for x in achadas),
                               "volume": round(sum(x["carga"] * x["reps"] * x["series"] for x in achadas))})
        return {"exercicio": nome, "pontos": pontos[-40:]}, 200

    # ------------------------------------------------------------------ treino: registrar e apagar
    def conferir_limite_do_dia(treinos, dia):
        if len(lista_do_dia(treinos, dia)) >= MAX_POR_DIA:
            raise ValueError(f"No máximo {MAX_POR_DIA} sessões por dia.")

    def novos_recordes_aerobicos(antes, depois, sessao):
        """Cópia da conferência de recorde do app GTK: maior distância e melhor ritmo (só vale com recorde anterior)."""
        tipo = sessao["tipo"]
        a, d = antes.get(tipo), depois.get(tipo, {})
        saida = []
        if a and d.get("maior", {}).get("distancia") == sessao["distancia"] and sessao["distancia"] > a["maior"]["distancia"]:
            saida.append("Nova maior distância!")
        if a and a.get("ritmo") and d.get("ritmo", {}).get("distancia") == sessao["distancia"] \
                and d["ritmo"]["minutos"] == sessao["minutos"] and k._ritmo_numerico(sessao) < k._ritmo_numerico(a["ritmo"]):
            saida.append("Novo melhor ritmo!")
        return saida

    @rota("POST", "/api/corpo/treino/aerobico")
    def anotar_aerobico(pedido):
        c = pedido.corpo
        dia = dia_do_corpo(pedido)
        treinos = treinos_do_disco()
        conferir_limite_do_dia(treinos, dia)
        antes = k.recordes_aerobicos(treinos)
        sessao = k.registrar_aerobico(treinos, dia, texto(c, "tipo", 20), texto(c, "minutos", 12), texto(c, "distancia", 12),
                                      texto(c, "fc_media", 12), esforco(c), texto(c, "nota", MAX_NOTA))
        k.gravar_json(k.TREINO, treinos)
        extras = novos_recordes_aerobicos(antes, k.recordes_aerobicos(treinos), sessao)
        return {"ok": True, "mensagem": " ".join([k.descricao_da_sessao(sessao) + "."] + extras), "avisos": extras,
                "estado": estado_do_treino(pedido.hoje)}, 200

    @rota("POST", "/api/corpo/treino/forca")
    def anotar_forca(pedido):
        c = pedido.corpo
        dia = dia_do_corpo(pedido)
        conteudo = texto(c, "texto", MAX_TEXTO, True, "os exercícios")
        if len([x for x in conteudo.replace(";", "\n").splitlines() if x.strip()]) > MAX_LINHAS:
            raise ValueError(f"No máximo {MAX_LINHAS} exercícios por sessão.")
        if any(len(x) > 120 for x in conteudo.splitlines()):
            raise ValueError("Cada linha com até 120 caracteres.")
        treinos = treinos_do_disco()
        conferir_limite_do_dia(treinos, dia)
        minutos = k._medida(texto(c, "minutos", 12), "a duração", 1, 600, "min")
        sessao, novos = k.registrar_forca(treinos, dia, minutos, esforco(c), conteudo, texto(c, "nota", MAX_NOTA),
                                          texto(c, "tipo", 20) or "musculacao")
        k.gravar_json(k.TREINO, treinos)
        avisos = [f"Novo recorde de {r['nome']}: 1RM estimado {r['e1rm']:g} kg!" for _, r in novos]
        return {"ok": True, "mensagem": " ".join([k.descricao_da_sessao(sessao) + "."] + avisos), "avisos": avisos,
                "estado": estado_do_treino(pedido.hoje)}, 200

    @rota("POST", "/api/corpo/treino/apagar")
    def apagar_sessao(pedido):
        dia = dia_do_corpo(pedido)
        indice = pedido.corpo.get("indice")
        if isinstance(indice, bool) or not isinstance(indice, int):
            raise ValueError("Qual sessão?")
        treinos = treinos_do_disco()
        lista = lista_do_dia(treinos, dia)
        if not 0 <= indice < len(lista):
            return {"erro": "Sessão não encontrada."}, 404
        lista.pop(indice)
        if not lista:
            treinos.pop(dia.isoformat(), None)
        k.gravar_json(k.TREINO, treinos)
        return {"ok": True, "estado": estado_do_treino(pedido.hoje)}, 200

    # ------------------------------------------------------------------ treino: modelos
    def modalidade_do_corpo(fonte):
        m = fonte.get("modalidade")
        if m not in ("forca", "aerobico"):
            raise ValueError("Modalidade desconhecida.")
        return m

    @rota("GET", "/api/corpo/treino/modelo")
    def ler_modelo(pedido):
        modalidade = modalidade_do_corpo(pedido.consulta)
        nome = " ".join(str(pedido.consulta.get("nome", "")).split())
        modo = pedido.consulta.get("modo", "modelo")
        if modo not in MODOS:
            raise ValueError("Modo desconhecido.")
        treinos = treinos_do_disco()
        if not nome:  # "repetir o último"
            modelo = k.ultima_sessao_de(treinos, modalidade)
            modo = "modelo"
            if not modelo:
                return {"erro": "Ainda não há treino desse tipo para repetir."}, 404
        else:
            modelo = k.carregar_modelos().get(modalidade, {}).get(nome)
            if not modelo:
                return {"erro": "Modelo não encontrado."}, 404
        modelo = dict(modelo)
        if modalidade == "forca" and "texto" in modelo:
            modelo["texto"] = k.texto_do_modelo(modelo, treinos, modo)
        return {"modelo": modelo}, 200

    @rota("POST", "/api/corpo/treino/modelo")
    def gravar_modelo(pedido):
        c = pedido.corpo
        modalidade = modalidade_do_corpo(c)
        nome = texto(c, "nome", 40, True, "o nome do modelo")
        dados = {"tipo": texto(c, "tipo", 20), "minutos": texto(c, "minutos", 12), "distancia": texto(c, "distancia", 12),
                 "fc_media": texto(c, "fc_media", 12), "texto": texto(c, "texto", MAX_TEXTO), "intensidade": esforco(c)}
        modelos = k.carregar_modelos()
        if nome not in modelos[modalidade] and len(modelos[modalidade]) >= MAX_MODELOS:
            raise ValueError(f"No máximo {MAX_MODELOS} modelos.")
        k.salvar_modelo(modelos, modalidade, nome, dados)
        k.gravar_json(k.MODELOS_DE_TREINO, modelos)
        return {"ok": True, "mensagem": f"Modelo '{' '.join(nome.split())}' salvo.", "estado": estado_do_treino(pedido.hoje)}, 200

    @rota("POST", "/api/corpo/treino/modelo/apagar")
    def apagar_modelo(pedido):
        modalidade = modalidade_do_corpo(pedido.corpo)
        nome = " ".join(str(pedido.corpo.get("nome", "")).split())
        modelos = k.carregar_modelos()
        if not k.apagar_modelo(modelos, modalidade, nome):
            return {"erro": "Modelo não encontrado."}, 404
        k.gravar_json(k.MODELOS_DE_TREINO, modelos)
        return {"ok": True, "mensagem": f"Modelo '{nome}' apagado.", "estado": estado_do_treino(pedido.hoje)}, 200

    # ------------------------------------------------------------------ sono
    def horas_seguras(registro):
        try:
            return k.horas_de_sono(registro)
        except (KeyError, TypeError, ValueError, AttributeError):
            return None

    def resumo_do_sono(sono_limpo, estudo, hoje, carga, dica):
        """Cópia de resumo_do_sono do app, sobre o sono já limpo de registros estragados."""
        registro = sono_limpo.get(hoje.isoformat())
        limpeza = k.texto_da_progressao(k.progressao_do_sono(hoje, sono_limpo))
        if not registro:
            return ["Sono: sem registro de hoje.", dica, limpeza]
        divida = k.divida_de_sono(sono_limpo, hoje, estudo["alvo_horas"])
        return [f"Sono: {k.horas_de_sono(registro):.1f} h (qualidade {registro['qualidade']}/5), dívida da semana {divida:.1f} h. "
                f"Carga de hoje: {carga}.", dica, limpeza]

    def estado_do_sono(hoje):
        estudo, sono = k.carregar_estudo(), k.ler_json(k.SONO, {})
        sono = sono if isinstance(sono, dict) else {}
        treinos = treinos_do_disco()
        sono_limpo = {d: r for d, r in sono.items() if isinstance(r, dict) and horas_seguras(r) is not None
                      and isinstance(r.get("qualidade", 3), int)}
        alvo = estudo["alvo_horas"]
        noites = []
        for n in range(DIAS_DE_SONO - 1, -1, -1):
            dia = (hoje - timedelta(days=n)).isoformat()
            r = sono_limpo.get(dia)
            noites.append({"dia": dia, "deitou": r["deitou"], "acordou": r["acordou"], "horas": round(horas_seguras(r), 2),
                           "qualidade": r.get("qualidade", 3)} if r else {"dia": dia, "horas": None})
        carga, dica = k.carga_do_dia(sono_limpo, hoje, alvo)
        elo = k.painel_do_elo(hoje)
        painel = k.painel_do_sono(sono_limpo, hoje, estudo, elo["elo"] if elo.get("classificado") else 0)
        painel["log"] = [n for n in painel["log"] if (hoje - date.fromisoformat(n["dia"])).days <= DIAS_DE_SONO]  # só o que dá para corrigir
        return {"hoje": hoje.isoformat(), "meta": {"deitar": estudo["deitar"], "acordar": estudo["acordar"], "alvo_horas": alvo},
                "noites": noites, "noites_no_grafico": NOITES_NO_GRAFICO, "dias_editaveis": DIAS_DE_SONO,
                "estado": k.estado_do_sono(sono_limpo, hoje, alvo), "carga": carga, "dica": dica,
                "divida": round(k.divida_de_sono(sono_limpo, hoje, alvo), 1), "resumo": resumo_do_sono(sono_limpo, estudo, hoje, carga, dica),
                "painel": painel, "horas_para_vencer": k.HORAS_PARA_VENCER}

    @rota("GET", "/api/corpo/sono")
    def sono(pedido):
        return estado_do_sono(pedido.dia()), 200

    def hora_do_corpo(c, nome, rotulo):
        bruto = c.get(nome)
        if not isinstance(bruto, str):
            raise ValueError(f"Hora de {rotulo} no formato 23:00.")
        try:
            minutos = k.minutos_de(bruto.strip())
        except (ValueError, AttributeError):
            raise ValueError(f"Hora de {rotulo} no formato 23:00.") from None
        return f"{minutos // 60:02d}:{minutos % 60:02d}"

    @rota("POST", "/api/corpo/sono")
    def anotar_noite(pedido):
        c = pedido.corpo
        dia = dia_do_corpo(pedido, minimo_dias=DIAS_DE_SONO)
        deitou, acordou = hora_do_corpo(c, "deitou", "deitar"), hora_do_corpo(c, "acordou", "acordar")
        qualidade = c.get("qualidade", 3)
        if isinstance(qualidade, bool) or not isinstance(qualidade, (int, str)) or str(qualidade) not in ("1", "2", "3", "4", "5"):
            raise ValueError("Qualidade de 1 a 5.")
        horas = k.horas_de_sono({"deitou": deitou, "acordou": acordou})
        if horas < 0.5:
            raise ValueError("Dormiu menos de 30 minutos? Confira as horas de deitar e acordar.")
        if horas > 16:
            raise ValueError("Mais de 16 horas de sono? Confira as horas de deitar e acordar.")
        antes = k.jogo(k.carregar(), pedido.hoje)
        mensagem = k.anotar_sono(dia, deitou, acordou, int(qualidade))
        depois = k.jogo(k.carregar(), pedido.hoje)
        resposta = {"ok": True, "mensagem": mensagem, "avisos": [mensagem], "estado": estado_do_sono(pedido.hoje)}
        xp, moedas = depois["xp"] - antes["xp"], depois["moedas"] - antes["moedas"]
        if xp > 0 or moedas > 0:
            resposta["ganho"] = {"xp": max(0, xp), "moedas": max(0, moedas), "combo": 0, "critico": False}
        return resposta, 200

    @rota("POST", "/api/corpo/sono/apagar")
    def apagar_noite(pedido):
        if not pedido.corpo.get("dia"):
            raise ValueError("Diga qual noite apagar.")
        dia = dia_do_corpo(pedido, minimo_dias=DIAS_DE_SONO)
        sono = k.ler_json(k.SONO, {})
        sono = sono if isinstance(sono, dict) else {}
        if not k.apagar_noite(sono, dia):
            return {"erro": "Não há noite anotada nesse dia."}, 404
        k.gravar_json(k.SONO, sono)
        return {"ok": True, "mensagem": f"Noite de {dia:%d/%m} apagada.", "estado": estado_do_sono(pedido.hoje)}, 200

    @rota("POST", "/api/corpo/sono/metas")
    def metas_de_sono(pedido):
        c = pedido.corpo
        for nome in ("deitar", "acordar"):
            if not isinstance(c.get(nome), str):
                raise ValueError(f"Hora de {nome} no formato 23:00.")
        if isinstance(c.get("alvo_horas"), bool) or not isinstance(c.get("alvo_horas"), (int, float, str)):
            raise ValueError("Meta de sono: um número de horas.")
        deitar, acordar = hora_do_corpo(c, "deitar", "deitar"), hora_do_corpo(c, "acordar", "acordar")
        k.salvar_ajuste_de_sono(deitar, acordar, c["alvo_horas"])
        return {"ok": True, "mensagem": "Metas de sono salvas.", "estado": estado_do_sono(pedido.hoje)}, 200
