"""Rotas da área 'pessoas' da página web (Pessoas e Hábitos). Veja web/CONTRATO.md.

Dados de pessoas são sensíveis: nada daqui vai para log, e cada rota devolve só o que a tela usa.
As regras (afeto, corações, fase, esfriando, contato, aviso, presente) são as funções do app, chamadas por `k`.
"""
import copy
import uuid
from datetime import timedelta

MAX_PESSOAS = 500
MAX_PRESENTES = 60
MAX_HABITOS = 60
CAMPOS_DE_TEXTO = {"nome": 60, "nome_completo": 120, "aniversario": 10, "contatos": 1000, "personalidade": 200,
                   "observacoes": 2000}
FAIXA_DOS_GOSTOS = 200


def registrar(k, rota):
    # ---------------------------------------------------------------- ajudas
    def erro(texto, codigo=400):
        return {"erro": texto}, codigo

    def texto_de(valor, limite, nome="Texto"):
        if valor is None:
            return ""
        if not isinstance(valor, str):
            raise ValueError(f"{nome} precisa ser um texto.")
        valor = valor.strip()
        if len(valor) > limite:
            raise ValueError(f"{nome} passa de {limite} caracteres.")
        return valor

    def achar(pessoas, ident):
        return next((p for p in pessoas if p["id"] == ident), None) if isinstance(ident, str) else None

    def ordenar(pessoas, hoje):
        ordem = list(k.LACOS)
        return sorted(pessoas, key=lambda p: (ordem.index(p["laco"]) if p["laco"] in ordem else 99,
                                              not k.esfriando(p, hoje), p["nome"].lower()))

    def resumo(p, hoje):
        """O cartão de uma pessoa na lista (sem contatos nem observações)."""
        iso = hoje.isoformat()
        feitas = p["feitas"].get(iso, [])
        faltam = k.dias_para_o_aniversario(p, hoje)
        gostos = [v.strip(" ,") for v in k.preferencias(p, "gostos").values() if v.strip(" ,")]
        return {
            "id": p["id"], "nome": p["nome"], "laco": p["laco"], "laco_nome": k.LACOS[p["laco"]][0],
            "circulo": p.get("circulo") or "", "circulo_nome": k.nome_do_circulo(p),
            "coracoes": int(k.coracoes(p, hoje)), "maximo": k.CORACOES, "afeto": int(k.afeto(p, hoje)),
            "afeto_maximo": k.CORACOES * k.PONTOS_DO_CORACAO, "fase": k.fase(p, hoje),
            "esfriando": bool(k.esfriando(p, hoje)), "dias_sem_contato": k.dias_sem_contato(p, hoje),
            "falou_hoje": iso in p["feitas"], "aniversario": p.get("aniversario", ""), "aniversario_em": faltam,
            "personalidade": p.get("personalidade", ""), "gostos": ", ".join(gostos),
            "comentarios": k.ultimos_comentarios(p),
            "acoes": [{"chave": c, "nome": n, "afeto": k.ACOES[c][1], "feito": c in feitas,
                       "quest": k.DIFICULDADES[k.ACOES[c][2]][0].lower()} for c, n in k.acoes_de(p)],
        }

    def perfil(p, hoje):
        return {**resumo(p, hoje), "nome_completo": p.get("nome_completo", ""), "contatos": p.get("contatos", ""),
                "observacoes": p.get("observacoes", ""),
                "gostos_por_categoria": k.preferencias(p, "gostos"),
                "desgostos_por_categoria": k.preferencias(p, "desgostos"),
                "presentes": [{"indice": n, "ideia": x.get("ideia", ""), "link": x.get("link", "")}
                              for n, x in enumerate(p.get("presentes", []))]}

    def opcoes():
        return {"lacos": [{"chave": c, "nome": d[0], "iniciais": k.CORACOES_INICIAIS[c], "descricao": k.descricao_do_laco(c)}
                          for c, d in k.LACOS.items()],
                "circulos": [{"chave": c, "nome": n} for c, n in k.CIRCULOS.items()],
                "categorias": [{"chave": c, "nome": v[0], "exemplo": v[1]} for c, v in k.CATEGORIAS_DE_GOSTO.items()]}

    def xp_e_moedas(pedido):
        j = k.jogo(k.carregar(), pedido.hoje)
        return j["xp"], j["moedas"]

    def validar_laco_e_circulo(corpo, obrigatorio=True):
        laco, circulo = corpo.get("laco"), corpo.get("circulo", "")
        if laco is not None or obrigatorio:
            if laco not in k.LACOS:
                raise ValueError("Escolha o laço: " + ", ".join(d[0] for d in k.LACOS.values()) + ".")
        if circulo not in (None, "") and circulo not in k.CIRCULOS:
            raise ValueError("Círculo desconhecido.")
        return laco, circulo or ""

    def aniversario_ou_erro(texto):
        if not texto:
            return ""
        dado = k.ler_aniversario(texto)
        if not dado:
            raise ValueError("Aniversário: use dia/mês, como 07/03.")
        return dado

    # ---------------------------------------------------------------- pessoas
    @rota("GET", "/api/pessoas/lista")
    def lista(pedido):
        hoje, pessoas = pedido.hoje, k.carregar_pessoas()
        circulo = pedido.consulta.get("circulo", "")
        if circulo and circulo != "sem" and circulo not in k.CIRCULOS:
            return erro("Círculo desconhecido.")
        visiveis = ordenar(k.do_circulo(pessoas, circulo), hoje)
        return {"hoje": hoje.isoformat(), "total": len(pessoas), "pessoas": [resumo(p, hoje) for p in visiveis],
                "avisos": k.aviso_de_pessoas(pessoas, k.carregar(), hoje), **opcoes()}, 200

    @rota("GET", "/api/pessoas/perfil")
    def ver(pedido):
        p = achar(k.carregar_pessoas(), pedido.consulta.get("id"))
        if not p:
            return erro("Pessoa não encontrada.", 404)
        return {"pessoa": perfil(p, pedido.hoje)}, 200

    @rota("POST", "/api/pessoas/criar")
    def criar(pedido):
        c = pedido.corpo
        nome = texto_de(c.get("nome"), CAMPOS_DE_TEXTO["nome"], "O nome")
        if not nome:
            return erro("Dê um nome para cadastrar.")
        laco, circulo = validar_laco_e_circulo(c)
        coracoes = c.get("coracoes", k.CORACOES_INICIAIS[laco])
        if isinstance(coracoes, bool) or not isinstance(coracoes, int) or not 0 <= coracoes <= k.CORACOES:
            return erro(f"Corações para começar: de 0 a {k.CORACOES}.")
        pessoas = k.carregar_pessoas()
        if len(pessoas) >= MAX_PESSOAS:
            return erro("Já são pessoas demais cadastradas.", 409)
        if k.sem_acento(nome).lower() in {k.sem_acento(p["nome"]).strip().lower() for p in pessoas}:
            return erro(f"{nome} já está em Pessoas.", 409)
        aniversario = aniversario_ou_erro(texto_de(c.get("aniversario"), 10, "O aniversário")) \
            or k.aniversario_na_agenda(k.carregar(), nome)
        p = k.nova_pessoa(nome, laco, pedido.hoje, coracoes, aniversario, circulo=circulo)
        k.salvar_pessoas(pessoas + [p])
        return {"ok": True, "pessoa": perfil(p, pedido.hoje)}, 200

    @rota("POST", "/api/pessoas/editar")
    def editar(pedido):
        c = pedido.corpo
        pessoas = k.carregar_pessoas()
        p = achar(pessoas, c.get("id"))
        if not p:
            return erro("Pessoa não encontrada.", 404)
        campos = {}
        for chave, limite in CAMPOS_DE_TEXTO.items():
            if chave in c:
                campos[chave] = texto_de(c[chave], limite, chave.replace("_", " ").capitalize())
        if "laco" in c or "circulo" in c:
            laco, circulo = validar_laco_e_circulo(c, obrigatorio=False)
            if "laco" in c:
                campos["laco"] = laco
            if "circulo" in c:
                campos["circulo"] = circulo
        for lado in ("gostos", "desgostos"):
            dado = c.get(lado)
            if dado is None:
                continue
            if not isinstance(dado, dict) or set(dado) - set(k.CATEGORIAS_DE_GOSTO):
                return erro("Categoria de gosto desconhecida.")
            for cat in k.CATEGORIAS_DE_GOSTO:
                campos[f"{lado}.{cat}"] = texto_de(dado.get(cat), FAIXA_DOS_GOSTOS, "O gosto")
        copia = copy.deepcopy(p)
        avisos = k.atualizar_perfil(copia, campos)
        if avisos:
            return erro(" ".join(avisos))
        p.clear()
        p.update(copia)
        k.salvar_pessoas(pessoas)
        return {"ok": True, "pessoa": perfil(p, pedido.hoje)}, 200

    @rota("POST", "/api/pessoas/apagar")
    def apagar(pedido):
        pessoas = k.carregar_pessoas()
        if not achar(pessoas, pedido.corpo.get("id")):
            return erro("Pessoa não encontrada.", 404)
        k.salvar_pessoas([q for q in pessoas if q["id"] != pedido.corpo["id"]])
        return {"ok": True, "avisos": ["Pessoa removida. O XP já ganho fica."]}, 200

    def mexer_no_contato(pedido, acao):
        pessoas = k.carregar_pessoas()
        p = achar(pessoas, pedido.corpo.get("id"))
        antes = xp_e_moedas(pedido)
        if not acao(p):
            return None, p
        k.salvar_pessoas(pessoas)
        depois = xp_e_moedas(pedido)
        return (depois[0] - antes[0], depois[1] - antes[1]), p

    @rota("POST", "/api/pessoas/contato")
    def contato(pedido):
        nome = pedido.corpo.get("acao")
        antes_ = achar(k.carregar_pessoas(), pedido.corpo.get("id"))
        if antes_ is None:
            return erro("Pessoa não encontrada.", 404)
        if not isinstance(nome, str) or nome not in dict(k.acoes_de(antes_)):
            return erro("Essa ação não existe para esse laço.")
        if nome in antes_["feitas"].get(pedido.hoje.isoformat(), []):
            return erro("Essa ação já foi registrada hoje.", 409)
        delta, p = mexer_no_contato(pedido, lambda q: k.registrar_contato(q, nome, pedido.hoje))
        resposta = {"ok": True, "pessoa": resumo(p, pedido.hoje)}
        avisos = []
        if delta[0] > 0 or delta[1] > 0:
            resposta["ganho"] = {"xp": delta[0], "moedas": delta[1], "combo": 1, "critico": False}
        else:
            avisos.append(f"Hoje já são {k.LIMITE_CONTATOS_COM_XP} contatos com XP; esse só soma afeto.")
        resposta["avisos"] = avisos
        return resposta, 200

    @rota("POST", "/api/pessoas/desfazer")
    def desfazer(pedido):
        if not achar(k.carregar_pessoas(), pedido.corpo.get("id")):
            return erro("Pessoa não encontrada.", 404)
        delta, p = mexer_no_contato(pedido, lambda q: k.desfazer_contatos(q, pedido.hoje))
        if delta is None:
            return erro("Nada marcado hoje para desfazer.", 409)
        return {"ok": True, "pessoa": resumo(p, pedido.hoje)}, 200

    @rota("POST", "/api/pessoas/presente")
    def presente(pedido):
        c = pedido.corpo
        pessoas = k.carregar_pessoas()
        p = achar(pessoas, c.get("id"))
        if not p:
            return erro("Pessoa não encontrada.", 404)
        ideia, link = texto_de(c.get("ideia"), 120, "A ideia"), texto_de(c.get("link"), 300, "O link")
        if k.arrumar_link(link) is None:
            return erro("Esse link não parece um endereço da web.")
        if len(p.get("presentes", [])) >= MAX_PRESENTES:
            return erro("A lista de presentes está cheia.", 409)
        if not k.adicionar_presente(p, ideia, link):
            return erro("Escreva a ideia ou cole um link.")
        k.salvar_pessoas(pessoas)
        return {"ok": True, "pessoa": perfil(p, pedido.hoje)}, 200

    @rota("POST", "/api/pessoas/presente/apagar")
    def tirar_presente(pedido):
        pessoas = k.carregar_pessoas()
        p = achar(pessoas, pedido.corpo.get("id"))
        indice = pedido.corpo.get("indice")
        if not p:
            return erro("Pessoa não encontrada.", 404)
        if isinstance(indice, bool) or not isinstance(indice, int) or not 0 <= indice < len(p.get("presentes", [])):
            return erro("Ideia não encontrada.", 404)
        k.remover_presente(p, indice)
        k.salvar_pessoas(pessoas)
        return {"ok": True, "pessoa": perfil(p, pedido.hoje)}, 200

    @rota("GET", "/api/pessoas/novas")
    def novas(pedido):
        """Dos nomes digitados ('Ana, Bia'), os que ainda não estão em Pessoas (cópia do fluxo de perguntar_papeis)."""
        nomes = k.nomes_de_pessoas(pedido.consulta.get("nomes", "")[:2000])[:30]
        return {"novas": k.pessoas_novas([n[:60] for n in nomes], k.carregar_pessoas())}, 200

    @rota("POST", "/api/pessoas/cadastrar")
    def cadastrar(pedido):
        """Cadastra várias de uma vez: {"pessoas": [{"nome", "laco", "circulo"}]} com o preset de cada laço."""
        itens = pedido.corpo.get("pessoas")
        if not isinstance(itens, list) or not itens or len(itens) > 30:
            return erro("Informe de 1 a 30 pessoas.")
        pessoas, eventos, criadas = k.carregar_pessoas(), k.carregar(), []
        for item in itens:
            if not isinstance(item, dict):
                return erro("Pedido inválido.")
            nome = texto_de(item.get("nome"), CAMPOS_DE_TEXTO["nome"], "O nome")
            laco, circulo = validar_laco_e_circulo(item)
            if not nome:
                return erro("Dê um nome para cadastrar.")
            if k.pessoas_novas([nome], pessoas + criadas):
                criadas.append(k.nova_pessoa(nome, laco, pedido.hoje, k.CORACOES_INICIAIS[laco],
                                             k.aniversario_na_agenda(eventos, nome), circulo=circulo))
        if len(pessoas) + len(criadas) > MAX_PESSOAS:
            return erro("Já são pessoas demais cadastradas.", 409)
        if criadas:
            k.salvar_pessoas(pessoas + criadas)
        return {"ok": True, "cadastradas": [p["nome"] for p in criadas],
                "avisos": ["Cadastrada(s) em Pessoas: " + ", ".join(p["nome"] for p in criadas) + "."] if criadas else []}, 200

    # ---------------------------------------------------------------- hábitos
    def eh_habito(e):
        return e.get("repete") == "dia" and k.tipo_de(e) == "tarefa" and e.get("origem") != "aniversario" \
            and not e.get("externo")

    def habito_para_web(h, hoje):
        e = h["evento"]
        xp, moedas = k.premio(e)
        sub = e.get("subeixo") if e.get("subeixo") in k.SUBEIXOS else ""
        return {"id": e["id"], "titulo": e["titulo"], "sequencia": h["sequencia"], "recorde": h["recorde"],
                "feito_hoje": h["hoje"], "dificuldade": e.get("dificuldade") if e.get("dificuldade") in k.DIFICULDADES else "facil",
                "skill": sub, "skill_nome": k.SUBEIXOS.get(sub, ""), "xp": xp, "moedas": moedas,
                "dias": [{"dia": d.isoformat(), "estado": est} for d, est in h["dias"]]}

    def habitos_do_dia(hoje):
        eventos = k.carregar()
        lista = [h for h in k.habitos(eventos, k.carregar_historico(), k.folgas(k.carregar_loja()), hoje) if eh_habito(h["evento"])]
        return eventos, [habito_para_web(h, hoje) for h in lista]

    def opcoes_de_habito():
        return {"dificuldades": [{"chave": c, "nome": d[0], "xp": d[2], "moedas": d[3]} for c, d in k.DIFICULDADES.items()],
                "skills": [{"chave": c, "nome": n} for c, n in k.SUBEIXOS.items()]}

    def dificuldade_e_skill(c, padrao_dif="facil"):
        dif, sub = c.get("dificuldade", padrao_dif), c.get("skill", "")
        if dif not in k.DIFICULDADES:
            raise ValueError("Dificuldade desconhecida.")
        if sub not in ("", None) and sub not in k.SUBEIXOS:
            raise ValueError("Skill desconhecida.")
        return dif, sub or ""

    @rota("GET", "/api/habitos")
    def habitos(pedido):
        _, lista = habitos_do_dia(pedido.hoje)
        return {"hoje": pedido.hoje.isoformat(), "habitos": lista, **opcoes_de_habito()}, 200

    @rota("POST", "/api/habitos/criar")
    def criar_habito(pedido):
        c = pedido.corpo
        titulo = " ".join(texto_de(c.get("titulo"), 120, "O título").split())
        if not titulo:
            return erro("Dê um nome ao hábito.")
        dif, sub = dificuldade_e_skill(c)
        eventos = k.carregar()
        if sum(eh_habito(e) for e in eventos) >= MAX_HABITOS:
            return erro("Já são hábitos demais.", 409)
        novo = {"id": uuid.uuid4().hex, "data": pedido.hoje.isoformat(), "tipo": "tarefa", "prioridade": False, "hora": "",
                "titulo": titulo, "dificuldade": dif, "repete": "dia"}
        if sub:
            novo["subeixo"] = sub
        eventos.append(novo)
        k.salvar(eventos)
        return {"ok": True, "id": novo["id"]}, 200

    def achar_habito(eventos, ident):
        e = next((e for e in eventos if e["id"] == ident), None) if isinstance(ident, str) else None
        return e if e and eh_habito(e) else None

    @rota("POST", "/api/habitos/editar")
    def editar_habito(pedido):
        c = pedido.corpo
        eventos = k.carregar()
        e = achar_habito(eventos, c.get("id"))
        if not e:
            return erro("Hábito não encontrado.", 404)
        if "titulo" in c:
            titulo = " ".join(texto_de(c["titulo"], 120, "O título").split())
            if not titulo:
                return erro("Dê um nome ao hábito.")
            e["titulo"] = titulo
        if "dificuldade" in c or "skill" in c:
            dif, sub = dificuldade_e_skill({"dificuldade": c.get("dificuldade", e.get("dificuldade", "facil")),
                                            "skill": c.get("skill", e.get("subeixo", ""))})
            e.pop("rotina", None)  # como no app: trocar a dificuldade tira a quest da rotina
            e["dificuldade"] = dif
            if sub:
                e["subeixo"] = sub
            else:
                e.pop("subeixo", None)
        k.salvar(eventos)
        return {"ok": True}, 200

    @rota("POST", "/api/habitos/apagar")
    def apagar_habito(pedido):
        eventos = k.carregar()
        if not achar_habito(eventos, pedido.corpo.get("id")):
            return erro("Hábito não encontrado.", 404)
        return k.apagar_pela_web(eventos, pedido.corpo["id"])

    @rota("POST", "/api/habitos/marcar")
    def marcar(pedido):
        """Conclui (ou desfaz) o hábito no dia (padrão: hoje; só hoje ou ontem, como no app)."""
        eventos = k.carregar()
        if not achar_habito(eventos, pedido.corpo.get("id")):
            return erro("Hábito não encontrado.", 404)
        dia = pedido.dia("dia")
        if dia < pedido.hoje - timedelta(days=1) or dia > pedido.hoje:
            return erro("Só dá para marcar hoje ou ontem.", 409)
        return k.alterar_estado_da_web(eventos, pedido.corpo["id"], dia, "feito", pedido.hoje)
