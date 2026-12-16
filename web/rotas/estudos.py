"""Rotas da área 'estudos' da página web: plano semanal, disciplinas e provas, revisões de tópicos e sessão cronometrada. Veja web/CONTRATO.md.

GET  /api/estudos  ->  {"hoje", "agora", "frentes", "disciplinas": [...], "plano": [7 dias], "revisoes", "cronometro", "semana", "sessoes", "config", "alertas", "tipos"}
POST /api/estudos/plano/bloco      {dia_semana: 0-6, frente, inicio: HH:MM, minutos}      põe um bloco no plano
POST /api/estudos/plano/remover    {dia_semana, posicao}
POST /api/estudos/plano/preencher  {inicio?, minutos?}                              distribui os blocos das frentes ativas do ciclo
POST /api/estudos/plano/gerar                                                       cria na agenda as tarefas dos blocos de hoje ao domingo
POST /api/estudos/topico           {disciplina, nome}
POST /api/estudos/topico/renomear  {disciplina, id, nome}
POST /api/estudos/topico/mover     {disciplina, id, passo: -1|1}
POST /api/estudos/topico/apagar    {disciplina, id}
POST /api/estudos/topico/estado    {disciplina, id, acao: estudar|revisar|desfazer}
POST /api/estudos/avaliacao        {disciplina, tipo, titulo, data, peso?, nota_max?}
POST /api/estudos/avaliacao/editar {disciplina, id, nota?, titulo?, data?, peso?, nota_max?, tipo?}   nota "" tira a nota
POST /api/estudos/avaliacao/apagar {disciplina, id}
POST /api/estudos/revisoes/tarefas                                                  cria as tarefas de revisão de hoje
POST /api/estudos/sessao/iniciar   {frente, topico?}
POST /api/estudos/sessao/parar
POST /api/estudos/config           {media_alvo?, foco?, pausa?}
Todas as regras são as funções do app, chamadas por `k`; aqui só se confere o tipo e o tamanho do que chega."""
from datetime import datetime

DIAS = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")


def registrar(k, rota):
    def texto(corpo, nome, obrigatorio=True, maximo=200):
        valor = corpo.get(nome, "")
        if valor is None:
            valor = ""
        if not isinstance(valor, str):
            raise ValueError(f"O campo {nome} precisa ser texto.")
        valor = valor.strip()
        if len(valor) > maximo:
            raise ValueError(f"O campo {nome} aceita até {maximo} caracteres.")
        if obrigatorio and not valor:
            raise ValueError(f"Preencha o campo {nome}.")
        return valor

    def inteiro(corpo, nome, padrao=None, rotulo=None):
        valor = corpo.get(nome, padrao)
        if isinstance(valor, str) and valor.strip():
            valor = valor.strip()
            valor = int(valor) if valor.lstrip("-").isdigit() else valor
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ValueError(f"{rotulo or nome}: informe um número inteiro.")
        return valor

    def numero(corpo, nome, rotulo=None):
        valor = corpo.get(nome)
        if isinstance(valor, str):
            try:
                valor = float(valor.strip().replace(",", "."))
            except ValueError:
                valor = None
        if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor != valor or abs(valor) == float("inf"):
            raise ValueError(f"{rotulo or nome}: informe um número.")
        return valor

    def opcional(corpo, nome, funcao):
        v = corpo.get(nome)
        return None if v is None or (isinstance(v, str) and not v.strip()) else funcao(corpo, nome)

    def estado(pedido):
        d, hoje = k.carregar_estudos(), pedido.hoje
        agora = datetime.now()
        e = k.carregar_estudo()
        frentes = [f["nome"] for f in e.get("ciclo", []) if isinstance(f, dict) and f.get("ativa", True) and isinstance(f.get("nome"), str)]
        nomes, vistos = [], set()
        for n in frentes + list(d["disciplinas"]):
            if k.chave_de_nome(n) not in vistos:
                vistos.add(k.chave_de_nome(n))
                nomes.append(n)
        disciplinas = []
        for n in nomes:
            chave = k.disciplina_de_estudos(d, n)
            disc = d["disciplinas"].get(chave) if chave else {"topicos": [], "avaliacoes": []}
            m = k.media_da_disciplina(d, chave or n)
            prox = m["proxima"]
            disciplinas.append({
                "nome": chave or n, "topicos": [{"id": t["id"], "nome": t["nome"], "estudado_em": t["estudado_em"], "revisoes": t["revisoes"],
                                                 "proxima": t["proxima"], "pode_desfazer": isinstance(t.get("anterior"), dict)} for t in disc["topicos"]],
                "avaliacoes": sorted(({"id": v["id"], "tipo": v["tipo"], "titulo": v["titulo"], "dia": v["dia"], "peso": v["peso"], "nota": v["nota"],
                                       "nota_max": v["nota_max"]} for v in disc["avaliacoes"]), key=lambda v: (v["dia"], v["id"])),
                "media": {"media": m["media"], "alvo": m["alvo"], "falta": m["falta"], "texto": m["texto"],
                          "proxima": prox["titulo"] if prox else None}})
        plano = [{"dia": n, "nome": DIAS[n], "blocos": [{"posicao": p, **b} for p, b in enumerate(d["plano"][str(n)])]} for n in range(7)]
        cron = d["cronometro"]
        cronometro = None
        if cron:
            cronometro = {"frente": cron["frente"], "topico": cron["topico"], "inicio": cron["inicio"], "fase": k.fase_do_pomodoro(d, agora),
                          "topico_nome": next((t["nome"] for disc in d["disciplinas"].values() for t in disc["topicos"] if t["id"] == cron["topico"]), None)}
        return {"hoje": hoje.isoformat(), "agora": agora.replace(microsecond=0).isoformat(), "frentes": frentes, "disciplinas": disciplinas,
                "plano": plano, "revisoes": k.topicos_a_revisar(d, hoje), "cronometro": cronometro,
                "semana": k.minutos_da_semana(d, hoje), "sessoes": list(reversed(d["sessoes"][-15:])),
                "config": {"media_alvo": d["media_alvo"], "foco": d["pomodoro"]["foco"], "pausa": d["pomodoro"]["pausa"]},
                "alertas": k.alertas_de_estudo(d, hoje), "tipos": [[c, n] for c, n in k.TIPOS_DE_AVALIACAO.items()]}

    def gravar(d, pedido, extra=None):
        k.gravar_estudos(d)
        r = estado(pedido)
        r.update(extra or {})
        return r, 200

    def disciplina(corpo):
        return texto(corpo, "disciplina", maximo=80)

    def achar_topico(d, c):
        return k.topico_de_estudos(d, disciplina(c), inteiro(c, "id"))

    @rota("GET", "/api/estudos")
    def ver(pedido):
        return estado(pedido), 200

    # ---- plano
    @rota("POST", "/api/estudos/plano/bloco")
    def bloco(pedido):
        c, d = pedido.corpo, k.carregar_estudos()
        if not k.adicionar_bloco(d, inteiro(c, "dia_semana"), texto(c, "frente", maximo=80), texto(c, "inicio", maximo=5), inteiro(c, "minutos")):
            return {"erro": "Bloco inválido: confira o dia, o horário (HH:MM) e os minutos (1 a 1440)."}, 400
        return gravar(d, pedido)

    @rota("POST", "/api/estudos/plano/remover")
    def remover(pedido):
        c, d = pedido.corpo, k.carregar_estudos()
        if not k.remover_bloco(d, inteiro(c, "dia_semana"), inteiro(c, "posicao")):
            return {"erro": "Bloco não encontrado."}, 404
        return gravar(d, pedido)

    @rota("POST", "/api/estudos/plano/preencher")
    def preencher(pedido):
        c, d = pedido.corpo, k.carregar_estudos()
        inicio = texto(c, "inicio", obrigatorio=False, maximo=5) or "08:00"
        minutos = inteiro(c, "minutos", 50)
        n = k.preencher_plano_pelo_ciclo(d, k.carregar_estudo(), inicio, minutos)
        return gravar(d, pedido, {"postos": n})

    @rota("POST", "/api/estudos/plano/gerar")
    def gerar(pedido):
        n = k.gerar_tarefas_da_semana(pedido.hoje)
        r = estado(pedido)
        r["criadas"] = n
        return r, 200

    # ---- tópicos
    @rota("POST", "/api/estudos/topico")
    def novo_topico(pedido):
        c, d = pedido.corpo, k.carregar_estudos()
        if not k.adicionar_topico(d, disciplina(c), texto(c, "nome", maximo=80)):
            return {"erro": "Esse tópico já existe nesta disciplina."}, 409
        return gravar(d, pedido)

    @rota("POST", "/api/estudos/topico/renomear")
    def renomear(pedido):
        c, d = pedido.corpo, k.carregar_estudos()
        if not achar_topico(d, c):
            return {"erro": "Tópico não encontrado."}, 404
        if not k.renomear_topico(d, disciplina(c), c["id"], texto(c, "nome", maximo=80)):
            return {"erro": "Nome igual ao atual ou já usado por outro tópico."}, 409
        return gravar(d, pedido)

    @rota("POST", "/api/estudos/topico/mover")
    def mover(pedido):
        c, d = pedido.corpo, k.carregar_estudos()
        if not achar_topico(d, c):
            return {"erro": "Tópico não encontrado."}, 404
        if k.mover_topico(d, disciplina(c), c["id"], inteiro(c, "passo")):
            k.gravar_estudos(d)
        return estado(pedido), 200

    @rota("POST", "/api/estudos/topico/apagar")
    def apagar(pedido):
        c, d = pedido.corpo, k.carregar_estudos()
        if not k.apagar_topico(d, disciplina(c), inteiro(c, "id")):
            return {"erro": "Tópico não encontrado."}, 404
        return gravar(d, pedido)

    @rota("POST", "/api/estudos/topico/estado")
    def estado_do_topico(pedido):
        c, d = pedido.corpo, k.carregar_estudos()
        t = achar_topico(d, c)
        if not t:
            return {"erro": "Tópico não encontrado."}, 404
        acao = texto(c, "acao", maximo=10)
        if acao == "estudar":
            k.marcar_estudado(t, pedido.hoje)
        elif acao == "revisar":
            k.revisar_topico(t, pedido.hoje)
        elif acao == "desfazer":
            if not isinstance(t.get("anterior"), dict):
                return {"erro": "Não há o que desfazer neste tópico."}, 409
            k.desfazer_topico(t)
        else:
            return {"erro": "Ação desconhecida: use estudar, revisar ou desfazer."}, 400
        return gravar(d, pedido)

    # ---- avaliações
    @rota("POST", "/api/estudos/avaliacao")
    def nova_avaliacao(pedido):
        c, d = pedido.corpo, k.carregar_estudos()
        peso = numero(c, "peso") if c.get("peso") not in (None, "") else 1
        teto = numero(c, "nota_max") if c.get("nota_max") not in (None, "") else 10
        if not k.adicionar_avaliacao(d, disciplina(c), texto(c, "tipo", maximo=20), texto(c, "titulo", maximo=80), texto(c, "data", maximo=10), peso, teto):
            return {"erro": "Avaliação inválida: confira o tipo, o título, a data (AAAA-MM-DD), o peso e a nota máxima."}, 400
        return gravar(d, pedido)

    @rota("POST", "/api/estudos/avaliacao/editar")
    def editar_avaliacao(pedido):
        c, d = pedido.corpo, k.carregar_estudos()
        campos = {}
        for n in ("tipo", "titulo"):
            if n in c:
                campos[n] = texto(c, n, maximo=80)
        if "data" in c:
            campos["dia"] = texto(c, "data", maximo=10)
        for n in ("peso", "nota_max"):
            if n in c:
                campos[n] = numero(c, n)
        if "nota" in c:
            campos["nota"] = opcional(c, "nota", numero)
        if not campos:
            return {"erro": "Nada para mudar."}, 400
        nome, ident = disciplina(c), inteiro(c, "id")
        chave = k.disciplina_de_estudos(d, nome)
        if not chave or not any(v["id"] == ident for v in d["disciplinas"][chave]["avaliacoes"]):
            return {"erro": "Avaliação não encontrada."}, 404
        if not k.editar_avaliacao(d, nome, ident, **campos):
            return {"erro": "Valor inválido: a nota vai de 0 até a nota máxima e o peso precisa ser maior que 0."}, 400
        return gravar(d, pedido)

    @rota("POST", "/api/estudos/avaliacao/apagar")
    def apagar_avaliacao(pedido):
        c, d = pedido.corpo, k.carregar_estudos()
        if not k.apagar_avaliacao(d, disciplina(c), inteiro(c, "id")):
            return {"erro": "Avaliação não encontrada."}, 404
        return gravar(d, pedido)

    # ---- revisões
    @rota("POST", "/api/estudos/revisoes/tarefas")
    def tarefas_de_revisao(pedido):
        n = k.criar_tarefas_de_revisao(pedido.hoje)
        r = estado(pedido)
        r["criadas"] = n
        return r, 200

    # ---- sessão
    @rota("POST", "/api/estudos/sessao/iniciar")
    def iniciar(pedido):
        c, d = pedido.corpo, k.carregar_estudos()
        topico = None if c.get("topico") in (None, "") else inteiro(c, "topico")
        k.iniciar_cronometro(d, texto(c, "frente", maximo=80), datetime.now(), topico)
        return gravar(d, pedido)

    @rota("POST", "/api/estudos/sessao/parar")
    def parar(pedido):
        d = k.carregar_estudos()
        if not d["cronometro"]:
            return {"erro": "Não há sessão em andamento."}, 409
        s = k.parar_cronometro(d, datetime.now())
        return gravar(d, pedido, {"sessao": s})

    @rota("POST", "/api/estudos/config")
    def configurar(pedido):
        c, d = pedido.corpo, k.carregar_estudos()
        k.configurar_estudos(d, media_alvo=opcional(c, "media_alvo", numero), foco=opcional(c, "foco", inteiro), pausa=opcional(c, "pausa", inteiro))
        return gravar(d, pedido)
