"""Rotas da área 'hoje' da página web. Veja web/CONTRATO.md.

As rotas do casco (GET /api/dia, POST /api/estado|tarefas|apagar) ficam em bin/kheiron; aqui entra o resto do dia a dia:

  GET  /api/hoje/extras?d=          pendências, próximos 14 dias, lembretes, atividade do dia, foco, listas dos formulários
  GET  /api/hoje/editar?id=         o texto da tarefa na sintaxe do campo (escrever), skill e repetição
  POST /api/hoje/editar             {id, texto, skill, repete}
  POST /api/hoje/nova               {dia, texto, skill, repete}  ("> texto" anota e "/comando" registra, em vez de criar tarefa)
  POST /api/hoje/anotacao/apagar    {id}: tira uma anotação (as anotações vêm nos extras)
  POST /api/hoje/dificuldade        {id, dia}: cicla fácil, média, difícil, épica
  POST /api/hoje/migrar-pendentes   leva todas as pendências para hoje
  GET  /api/hoje/gerador?d=&rolagem=   sugestões de tarefas; POST /api/hoje/gerador/aceitar {dia, rolagem, indice}
  POST /api/hoje/atividade/aceitar  anota a atividade do dia em hoje
  POST /api/hoje/foco/iniciar|parar|concluir
  POST /api/hoje/evento             {titulo, data, hora, ocasiao, pessoas, outras, repete, avisar}
  GET  /api/hoje/planejar           POST /api/hoje/planejar {humor, intencao, itens}     (manhã)
  POST /api/hoje/ideias             {rolagem, itens}
  GET  /api/hoje/balanco            POST /api/hoje/balanco {humor, como_foi, itens}      (20h)
  POST /api/hoje/adiar              {tipo: planejar|balanco, acao: adiar|dispensar}
  GET  /api/hoje/semana?d=          os 7 dias (segunda a domingo) com feitas/total e selos

Nada daqui reimplementa regra do jogo: chama as mesmas funções que o app GTK chama (Janela.adicionar/editar/mudar,
Balanco.salvar, Planejamento.salvar...). O que era método de janela GTK foi copiado para as funções puras abaixo."""
import sys
from datetime import date, datetime, timedelta

SEGUNDOS_DO_FOCO = 300  # "Começar · 5 min" do app
FOLGA_DO_FOCO = 3       # s de tolerância para a rede e o relógio do navegador
MAX_ITENS = 30
MAX_TEXTO = 200


def _texto(valor, limite=MAX_TEXTO):
    return " ".join(str(valor or "").split())[:limite]


def _itens(k, bruto):
    """[[texto, categoria], ...] vindo do navegador -> [(texto, categoria)] validado."""
    if not isinstance(bruto, list) or len(bruto) > MAX_ITENS:
        raise ValueError(f"No máximo {MAX_ITENS} itens.")
    saida = []
    for item in bruto:
        if not (isinstance(item, (list, tuple)) and len(item) == 2):
            raise ValueError("Item inválido.")
        texto, categoria = _texto(item[0]), item[1]
        if categoria not in k.CATEGORIAS_DO_BALANCO:
            raise ValueError("Categoria desconhecida.")
        if texto:
            saida.append((texto, categoria))
    return saida


def _humor(k, bruto):
    if isinstance(bruto, bool) or not isinstance(bruto, int) or not 1 <= bruto <= len(k.HUMORES):
        raise ValueError("Escolha o humor.")
    return bruto


def _skill(k, bruto):
    """O seletor do formulário: 'auto', 'nenhuma' ou uma chave de SUBEIXOS."""
    bruto = bruto or "auto"
    if bruto not in ("auto", "nenhuma") and bruto not in k.SUBEIXOS:
        raise ValueError("Skill desconhecida.")
    return bruto


def _repete(k, bruto):
    bruto = "" if bruto in (None, "nao") else bruto
    if bruto not in {chave for chave, _ in k.REPETE}:
        raise ValueError("Repetição desconhecida.")
    return bruto


def _ganho_somado(ganhos):
    ganhos = [g for g in ganhos if g]
    if not ganhos:
        return None
    return {"xp": sum(g["xp"] for g in ganhos), "moedas": sum(g["moedas"] for g in ganhos), "combo": 1, "critico": False}


def _avisos_de_subida(k, antes, depois):
    return [f"{t}: {c}" for t, c in k.subidas(antes, depois)]


def _curta(k, d):
    return f"{k.DIAS[d.weekday()][:3]} {d.day:02d}/{d.month:02d}"


def _linha(k, e, d, hoje):
    return {"id": e["id"], "titulo": e["titulo"], "dia": d.isoformat(), "curta": _curta(k, d), "hora": e.get("hora", ""),
            "tipo": k.tipo_de(e), "dificuldade": e.get("dificuldade", "") if k.tipo_de(e) == "tarefa" else "",
            "atrasada": d < hoje, "externo": bool(e.get("externo"))}


def _gerar(k, eventos, dia, rolagem, hoje):
    """As sugestões do balão 'Sugerir tarefas' (Janela.abrir_gerador): a mesma rolagem repete o resultado."""
    chefe = k.jogo(eventos, hoje, k.carregar_loja())["chefe"]
    sono = k.ler_json(k.SONO, {})
    return k.sugerir_tarefas(
        k.carregar_historico(), [e["titulo"] for e in k.do_dia(eventos, dia)],
        chefe["skill"] if chefe and not chefe["derrotado"] else None, hoje, rolagem,
        roadmaps=k.carregar_roadmaps(), progresso=k.carregar_progresso(), niveis=k.jogo(eventos, hoje)["niveis"],
        carga=k.carga_do_dia(sono, hoje, k.carregar_estudo()["alvo_horas"])[0], sono=sono)


def _rolagem(pedido):
    try:
        valor = int(pedido.consulta.get("rolagem") or pedido.corpo.get("rolagem") or 0)
    except (TypeError, ValueError):
        raise ValueError("Rolagem inválida.") from None
    if not 0 <= valor <= 1000:
        raise ValueError("Rolagem inválida.")
    return valor


def registrar(k, rota):
    # k.ARRANCADA["foco_web"] = {"inicio": datetime, "nome": str} enquanto o cronômetro roda

    # ---------- extras do dia ----------
    @rota("GET", "/api/hoje/extras")
    def extras(pedido):
        hoje, eventos = pedido.hoje, k.carregar()
        todos = eventos + k.carregar_google()
        dia = pedido.dia()
        atrasadas = [_linha(k, e, d, hoje) for d, e in k.pendentes(eventos, hoje)]
        proximos = []
        for n in range(1, k.PROXIMOS_DIAS + 1):
            d = hoje + timedelta(days=n)
            for e in k.do_dia(todos, d):
                if not k.estado(e, d) and not k.e_rotina(e):  # a rotina já aparece no dia
                    proximos.append(_linha(k, e, d, hoje))
        a = k.atividade_do_dia(hoje)
        ja = any(e["titulo"] == a["titulo"] for e in k.do_dia(eventos, hoje))
        f = k.ARRANCADA.get("foco_web")
        resta = max(0, SEGUNDOS_DO_FOCO - int((datetime.now() - f["inicio"]).total_seconds())) if f else 0
        arrancada = k.ARRANCADA.get("ate")
        return {
            "dia": dia.isoformat(), "hoje": hoje.isoformat(),
            "pendencias": atrasadas, "proximos": proximos, "dias_a_frente": k.PROXIMOS_DIAS,
            "lembretes": k.lembretes_do_dia(eventos, hoje),
            "atividade": {"titulo": a["titulo"], "seria": a["seria"], "ja_esta": ja},
            "foco": {"ativo": bool(f), "resta": resta, "nome": f["nome"] if f else "", "segundos": SEGUNDOS_DO_FOCO,
                     "embalo": bool(arrancada and datetime.now() <= arrancada), "minutos_de_embalo": k.ARRANCADA_MINUTOS},
            "skills": [[c, n] for c, n in k.SUBEIXOS.items()],
            "repeticoes": [[c or "nao", n] for c, n in k.REPETE],
            "dificuldades": {c: v[0] for c, v in k.DIFICULDADES.items()},
            "ocasioes": [[c, n] for c, (n, _) in k.OCASIOES.items()],
            "ocasioes_avisar": {c: v for c, (_, v) in k.OCASIOES.items()},
            "avisos_antes": [[d, n] for d, n in k.AVISOS_ANTES],
            "pessoas": [p["nome"] for p in k.carregar_pessoas() if p.get("nome")],
            "anotacoes": [{"id": a["id"], "dia": a["dia"], "texto": a["texto"], "projeto": a.get("projeto", "")}
                          for a in k.carregar_anotacoes()],
        }, 200

    @rota("POST", "/api/hoje/anotacao/apagar")
    def apagar_anotacao(pedido):
        lista = k.carregar_anotacoes()
        if not k.apagar_anotacao(lista, str(pedido.corpo.get("id", ""))):
            return {"erro": "Essa anotação não existe mais."}, 404
        k.gravar_anotacoes(lista)
        return {"ok": True}, 200

    # ---------- criar, editar, dificuldade ----------
    @rota("POST", "/api/hoje/nova")
    def nova(pedido):
        c = pedido.corpo
        texto = _texto(c.get("texto"))
        if not texto:
            return {"erro": "Escreva a tarefa."}, 400
        eventos_ = k.carregar()
        comando = k.executar_comando(texto, date.today(), eventos_)  # ValueError vira 400 com a frase
        if comando:
            if comando.get("concluir"):
                ident, dia_ = comando["concluir"]
                resposta, codigo = k.alterar_estado_da_web(eventos_, ident, date.fromisoformat(dia_), "feito", date.today())
                return ({**resposta, "recado": comando["mensagem"]}, codigo) if codigo == 200 else (resposta, codigo)
            if comando.get("agenda"):
                k.salvar(eventos_)
            return {"ok": True, "recado": comando["mensagem"]}, 200
        try:
            anotado = k.anotar_comentario(texto, date.today())
        except ValueError as erro:
            return {"erro": str(erro)}, 409
        if anotado:
            return {"ok": True, "recado": anotado}, 200
        escolha, repete = _skill(k, c.get("skill")), _repete(k, c.get("repete"))
        dia = pedido.dia()
        eventos = k.carregar()
        novo = k.montar_entrada(texto, escolha, k.carregar_historico_como_tarefas() + eventos, date.today())
        if not novo["titulo"]:
            return {"erro": "Escreva a tarefa."}, 400
        eventos.append({"id": k.uuid.uuid4().hex, "data": dia.isoformat(), **novo, "repete": repete})
        k.salvar(eventos)
        return {"ok": True, **({"data": novo["data"]} if "data" in novo else {})}, 200

    @rota("GET", "/api/hoje/editar")
    def ler_para_editar(pedido):
        alvo = next((e for e in k.carregar() if e["id"] == pedido.consulta.get("id")), None)
        if not alvo:
            return {"erro": "Tarefa não encontrada."}, 404
        skill = alvo.get("subeixo") if alvo.get("subeixo") in k.SUBEIXOS else "auto"
        return {"id": alvo["id"], "texto": k.escrever(alvo), "skill": skill, "repete": alvo.get("repete") or "nao"}, 200

    @rota("POST", "/api/hoje/editar")
    def editar(pedido):
        c = pedido.corpo
        texto, escolha, repete = _texto(c.get("texto")), _skill(k, c.get("skill")), _repete(k, c.get("repete"))
        eventos = k.carregar()
        alvo = next((e for e in eventos if e["id"] == str(c.get("id", ""))), None)
        if not alvo or alvo.get("externo"):
            return {"erro": "Tarefa não encontrada."}, 404
        # como o app: editando, 'auto' vira 'nenhuma' (não adivinha a skill de novo)
        # um título que já tinha "na sexta" não muda de dia só por ser editado
        hoje = None if k.separar_prazo(alvo["titulo"], date.today())[0] else date.today()
        novo = k.montar_entrada(texto, "nenhuma" if escolha == "auto" else escolha,
                                k.carregar_historico_como_tarefas() + eventos, hoje)
        if not novo["titulo"]:
            return {"erro": "Escreva a tarefa."}, 400
        for chave in ("dificuldade", "subeixo", "atributo"):
            alvo.pop(chave, None)
        alvo.update(novo, repete=repete)
        k.salvar(eventos)
        return {"ok": True}, 200

    @rota("POST", "/api/hoje/dificuldade")
    def dificuldade(pedido):
        eventos, dia = k.carregar(), pedido.dia()
        alvo = next((e for e in eventos if e["id"] == str(pedido.corpo.get("id", ""))), None)
        if not alvo or alvo.get("externo") or not k.acontece(alvo, dia):
            return {"erro": "Tarefa não encontrada nesse dia."}, 404
        if k.tipo_de(alvo) != "tarefa":
            return {"erro": "Só tarefa tem dificuldade."}, 409
        alvo.pop("rotina", None)  # trocar a dificuldade tira a quest da rotina
        ordem = list(k.DIFICULDADES)
        alvo["dificuldade"] = ordem[(ordem.index(alvo.get("dificuldade", "facil")) + 1) % len(ordem)]
        k.salvar(eventos)
        return {"ok": True, "dificuldade": alvo["dificuldade"]}, 200

    @rota("POST", "/api/hoje/migrar-pendentes")
    def migrar_pendentes(pedido):
        eventos, hoje = k.carregar(), pedido.hoje
        lista = k.pendentes(eventos, hoje)
        for d, e in lista:
            k.migrar(eventos, e, d, hoje)
        if lista:
            k.salvar(eventos)
        return {"ok": True, "migradas": len(lista)}, 200

    # ---------- gerador e atividade ----------
    @rota("GET", "/api/hoje/gerador")
    def gerador(pedido):
        hoje, eventos = pedido.hoje, k.carregar()
        dia = max(pedido.dia(), hoje)
        sugestoes = _gerar(k, eventos, dia, _rolagem(pedido), hoje)
        return {"dia": dia.isoformat(), "sugestoes": [
            {"titulo": s["titulo"], "dificuldade": s["dificuldade"], "marca": k.DIFICULDADES[s["dificuldade"]][0],
             "skill": k.SUBEIXOS[s["subeixo"]], "motivo": s["motivo"]} for s in sugestoes]}, 200

    @rota("POST", "/api/hoje/gerador/aceitar")
    def aceitar_sugestao(pedido):
        hoje, eventos = pedido.hoje, k.carregar()
        dia = max(pedido.dia(), hoje)
        indice = pedido.corpo.get("indice")
        sugestoes = _gerar(k, eventos, dia, _rolagem(pedido), hoje)
        if isinstance(indice, bool) or not isinstance(indice, int) or not 0 <= indice < len(sugestoes):
            return {"erro": "Essa sugestão não existe mais. Sorteie de novo."}, 404
        s = sugestoes[indice]
        eventos.append({"id": k.uuid.uuid4().hex, "data": dia.isoformat(), "hora": "", "tipo": "tarefa", "titulo": s["titulo"],
                        "prioridade": False, "repete": "", "dificuldade": s["dificuldade"], "subeixo": s["subeixo"],
                        **{c: s[c] for c in ("talento", "etapa") if c in s}})
        k.salvar(eventos)
        return {"ok": True, "dia": dia.isoformat()}, 200

    @rota("POST", "/api/hoje/atividade/aceitar")
    def aceitar_atividade(pedido):
        hoje, eventos = pedido.hoje, k.carregar()
        a = k.atividade_do_dia(hoje)
        if any(e["titulo"] == a["titulo"] for e in k.do_dia(eventos, hoje)):
            return {"erro": "Essa atividade já está no dia."}, 409
        eventos.append({"id": k.uuid.uuid4().hex, "data": hoje.isoformat(), "hora": "", "tipo": "tarefa", "titulo": a["titulo"],
                        "prioridade": False, "repete": "", "dificuldade": "facil"})
        k.salvar(eventos)
        return {"ok": True}, 200

    # ---------- foco de 5 minutos (Janela.alternar_foco / tique_do_foco) ----------
    @rota("POST", "/api/hoje/foco/iniciar")
    def foco_iniciar(pedido):
        nome = _texto(pedido.corpo.get("nome"), 60) or "qualquer tarefa"
        k.ARRANCADA["foco_web"] = {"inicio": datetime.now(), "nome": nome}
        return {"ok": True, "resta": SEGUNDOS_DO_FOCO, "nome": nome}, 200

    @rota("POST", "/api/hoje/foco/parar")
    def foco_parar(pedido):
        k.ARRANCADA["foco_web"] = None
        return {"ok": True}, 200

    @rota("POST", "/api/hoje/foco/concluir")
    def foco_concluir(pedido):
        f = k.ARRANCADA.get("foco_web")
        if not f:
            return {"erro": "Nenhum foco em andamento. Comece um de 5 minutos."}, 409
        passou = (datetime.now() - f["inicio"]).total_seconds()
        if passou < SEGUNDOS_DO_FOCO - FOLGA_DO_FOCO:
            return {"erro": f"Ainda faltam {int(SEGUNDOS_DO_FOCO - passou)} segundos."}, 409
        k.ARRANCADA["foco_web"] = None
        k.ARRANCADA["ate"] = datetime.now() + timedelta(minutes=k.ARRANCADA_MINUTOS)
        return {"ok": True, "avisos": [f"Você arrancou! Conclua algo em {k.ARRANCADA_MINUTOS} min e ganhe combo."],
                "minutos": k.ARRANCADA_MINUTOS}, 200

    # ---------- evento rápido (Janela.abrir_novo_evento) ----------
    @rota("POST", "/api/hoje/evento")
    def evento(pedido):
        c = pedido.corpo
        titulo = _texto(c.get("titulo"))
        if not titulo:
            return {"erro": "Dê um nome ao evento."}, 400
        try:
            dia = date.fromisoformat(str(c.get("data") or ""))
        except ValueError:
            return {"erro": "Escolha a data."}, 400
        hora = k.hora_valida(_texto(c.get("hora"), 10))
        if hora is None:
            return {"erro": "Hora inválida: use 19:00."}, 400
        ocasiao = c.get("ocasiao") or ""
        if ocasiao and ocasiao not in k.OCASIOES:
            return {"erro": "Ocasião desconhecida."}, 400
        antes = c.get("avisar", 0)
        if isinstance(antes, bool) or antes not in {d for d, _ in k.AVISOS_ANTES}:
            return {"erro": "Aviso antecipado inválido."}, 400
        repete = c.get("repete") or ""
        if repete not in ("", "ano"):
            return {"erro": "Evento só repete ano a ano."}, 400
        marcadas = c.get("pessoas") or []
        if not isinstance(marcadas, list) or len(marcadas) > 40:
            return {"erro": "Lista de pessoas inválida."}, 400
        quem = k.nomes_de_pessoas(", ".join([_texto(n, 60) for n in marcadas] + [_texto(c.get("outras"), 300)]))[:40]
        novo = k.evento_rapido(titulo, dia, hora, ocasiao, quem, repete, antes)
        eventos = k.carregar()
        eventos.append(novo)
        k.salvar(eventos)
        novas = k.pessoas_novas(k.nomes_de_pessoas(_texto(c.get("outras"), 300)), k.carregar_pessoas())
        avisos = [f"Não cadastrada(s) em Pessoas: {', '.join(novas)}."] if novas else []
        return {"ok": True, "dia": novo["data"], "id": novo["id"], "avisos": avisos}, 200

    # ---------- planejamento da manhã (Planejamento) ----------
    def _regras(k_, planejar):
        if planejar:
            return ("Importante vira quest difícil (até 2), relevante uma média; rotina entra na agenda como tarefa que só marca, "
                    f"sem XP. No máximo {k_.LIMITE_PLANEJADO} quests com XP no plano; o resto entra como rotina.")
        return ("Importante vale uma quest difícil (1 por dia), relevante uma média; rotina só fica anotada. "
                f"No máximo {k_.LIMITE_RETROATIVO} quests lançadas por balanço.")

    def _comum(eventos, hoje):
        feitas = [e for e in eventos if e.get("data") == hoje.isoformat() and k.estado(e, hoje) == "feito"]
        return {"dia": hoje.isoformat(), "titulo": k.nome_do_dia(hoje), "feitas": len(feitas), "humores": list(k.HUMORES),
                "categorias": [[c, n] for c, (n, _) in k.CATEGORIAS_DO_BALANCO.items()]}

    @rota("GET", "/api/hoje/planejar")
    def ver_planejamento(pedido):
        hoje, agora = pedido.hoje, datetime.now()
        try:  # como o app ao abrir o planejamento: fecha o ciclo de estudo se já deu
            k.fechar_ciclo(k.carregar_historico(), k.carregar_estudo(), hoje)
        except Exception as erro:  # noqa: BLE001  (o ciclo nunca pode impedir o planejamento)
            print(f"kheiron: ciclo falhou: {erro}", file=sys.stderr)
        eventos, diario = k.carregar(), k.carregar_diario()
        propostas = k.propostas_do_planejamento(eventos, hoje, k.carregar_historico(), k.carregar_estudo(), k.ler_json(k.CICLO, {}))
        feito = diario.get("manha", {}).get(hoje.isoformat())
        return {**_comum(eventos, hoje), "regras": _regras(k, True), "lembretes": k.lembretes_do_dia(eventos, hoje),
                "limites": {"planejado": k.LIMITE_PLANEJADO, "importantes": k.LIMITE_PLANEJADO_IMPORTANTES},
                "propostas": [list(p) for p in propostas], "feito": feito,
                "deve": k.deve_planejar(agora, diario), "selo": k.seguiu_o_planejamento(eventos, diario, hoje)}, 200

    @rota("POST", "/api/hoje/planejar")
    def planejar(pedido):
        c, hoje = pedido.corpo, pedido.hoje
        humor, itens = _humor(k, c.get("humor")), _itens(k, c.get("itens"))
        intencao = _texto(c.get("intencao"), 500)
        eventos = k.carregar()
        anteriores = k.carregar_historico_como_tarefas() + eventos
        criados, avisos = k.planejar_o_dia(eventos, hoje, itens, anteriores)
        k.salvar(eventos)
        k.gravar_json(k.DIARIO, k.registrar_planejamento(k.carregar_diario(), hoje, humor, intencao, itens))
        return {"ok": True, "criadas": len(criados), "avisos": avisos}, 200

    @rota("POST", "/api/hoje/ideias")
    def ideias(pedido):
        hoje, c = pedido.hoje, pedido.corpo
        eventos = k.carregar()
        escolhidos = [t for t, _ in _itens(k, c.get("itens") or [])]
        chefe = k.jogo(eventos, hoje, k.carregar_loja())["chefe"]
        sono = k.ler_json(k.SONO, {})
        achadas = k.sugerir_tarefas(
            k.carregar_historico(), [e["titulo"] for e in k.do_dia(eventos, hoje)] + escolhidos,
            chefe["skill"] if chefe and not chefe["derrotado"] else None, hoje, _rolagem(pedido),
            roadmaps=k.carregar_roadmaps(), progresso=k.carregar_progresso(), niveis=k.jogo(eventos, hoje)["niveis"],
            carga=k.carga_do_dia(sono, hoje, k.carregar_estudo()["alvo_horas"])[0], sono=sono)
        return {"ideias": [{"titulo": x["titulo"], "skill": k.SUBEIXOS[x["subeixo"]], "motivo": x["motivo"],
                            "categoria": k.categoria_da_ideia(x["dificuldade"])} for x in achadas]}, 200

    # ---------- balanço das 20h (Balanco) ----------
    @rota("GET", "/api/hoje/balanco")
    def ver_balanco(pedido):
        hoje, agora = pedido.hoje, datetime.now()
        eventos, diario = k.carregar(), k.carregar_diario()
        return {**_comum(eventos, hoje), "regras": _regras(k, False), "hora": k.HORA_DO_BALANCO,
                "limites": {"retroativo": k.LIMITE_RETROATIVO, "importante": k.LIMITE_IMPORTANTE},
                "feito": diario.get(hoje.isoformat()), "deve": k.deve_perguntar(agora, diario),
                "planejou": hoje.isoformat() in diario.get("manha", {}),
                "selo": k.seguiu_o_planejamento(eventos, diario, hoje),
                "lancadas": sum(1 for e in eventos if e.get("retro") == hoje.isoformat() and e.get("dificuldade"))}, 200

    @rota("POST", "/api/hoje/balanco")
    def balanco(pedido):
        c, hoje = pedido.corpo, pedido.hoje
        humor, itens = _humor(k, c.get("humor")), _itens(k, c.get("itens"))
        como_foi = _texto(c.get("como_foi"), 500)
        eventos = k.carregar()
        antes = k.jogo(eventos, hoje)
        anteriores = k.carregar_historico_como_tarefas() + eventos
        criados, avisos = k.lancar_esquecidos(eventos, hoje, itens, anteriores)
        k.salvar(eventos)
        ganho = _ganho_somado([k.atualizar_historico(e, hoje) for e in criados])
        k.gravar_json(k.DIARIO, k.registrar_balanco(k.carregar_diario(), hoje, humor, como_foi, itens))
        avisos = avisos + _avisos_de_subida(k, antes, k.jogo(eventos, hoje))
        selo = k.seguiu_o_planejamento(eventos, k.carregar_diario(), hoje)
        return {"ok": True, "criadas": len(criados), "ganho": ganho, "avisos": avisos, "selo": selo}, 200

    @rota("POST", "/api/hoje/adiar")
    def adiar(pedido):
        tipo, acao = pedido.corpo.get("tipo"), pedido.corpo.get("acao")
        if tipo not in ("planejar", "balanco") or acao not in ("adiar", "dispensar"):
            return {"erro": "Pedido inválido."}, 400
        sufixo = "_manha" if tipo == "planejar" else ""
        diario = k.carregar_diario()
        if acao == "adiar":
            diario["_adiado" + sufixo] = (datetime.now() + timedelta(minutes=30)).isoformat()
        else:
            diario["_dispensado" + sufixo] = pedido.hoje.isoformat()
        k.gravar_json(k.DIARIO, diario)
        return {"ok": True}, 200

    # ---------- semana ----------
    @rota("GET", "/api/hoje/semana")
    def semana(pedido):
        hoje, eventos, diario = pedido.hoje, k.carregar(), k.carregar_diario()
        base = pedido.dia()
        segunda = base - timedelta(days=base.weekday())
        dias = []
        for n in range(7):
            d = segunda + timedelta(days=n)
            tarefas = [e for e in k.do_dia(eventos, d) if k.tipo_de(e) == "tarefa" and not k.e_rotina(e)]
            manha, noite = diario.get("manha", {}).get(d.isoformat()), diario.get(d.isoformat())
            dias.append({"dia": d.isoformat(), "curta": _curta(k, d), "nome": k.DIAS[d.weekday()], "hoje": d == hoje,
                         "feitas": sum(k.estado(e, d) == "feito" for e in tarefas), "total": len(tarefas),
                         "selo": k.seguiu_o_planejamento(eventos, diario, d), "planejou": bool(manha), "balanco": bool(noite),
                         "humor": (noite or manha or {}).get("humor")})
        return {"inicio": segunda.isoformat(), "fim": (segunda + timedelta(days=6)).isoformat(), "hoje": hoje.isoformat(),
                "anterior": (segunda - timedelta(days=7)).isoformat(), "proxima": (segunda + timedelta(days=7)).isoformat(),
                "humores": list(k.HUMORES), "dias": dias,
                "feitas": sum(x["feitas"] for x in dias), "total": sum(x["total"] for x in dias)}, 200
