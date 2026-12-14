"""Rotas da área 'sistema' (Ajustes) da página web. Veja web/CONTRATO.md.

Abas: geral (ajustes rápidos), aparência, estudo, programas, registro, ajuda e sistema.
Segurança: pelo navegador os atalhos de Programas só são LISTADOS e ABERTOS pelo nome. Não existe rota para criar, editar ou
apagar um comando (isso seria execução remota se o token vazasse). O 'Modo sem travas' e o Debug ficam só no app.
"""
import os
import re
import sys

# Campos que cada rota de escrita aceita; qualquer outro (sem_travas, debug, comando...) é recusado.
CAMPOS_AJUSTES = {"som", "pet", "cobranca", "meta_agua", "deitar", "acordar", "alvo_horas"}
CAMPOS_APARENCIA = {"tema", "acento", "fonte", "densidade", "texto", "transparencia"}
MAX_FRENTES = 30
MAX_REGISTRO = 500
MAX_ITENS_DO_REGISTRO = 1000

# Cores-base da página web (iguais às de web/app.css). Cada tema recolore estas com as mesmas regras do app.
BASE_NEUTROS = {"--bg": "#17120d", "--bg-alt": "#1f1812", "--bg-alto": "#281f17", "--linha": "#3a2f23", "--linha-forte": "#5b4a37",
                "--tinta": "#f0e4cc", "--muda": "#b3a385", "--sobre-acento": "#1b130c"}
BASE_ACENTO = "#e6c88a"
# Tema Caderno (claro, papel e tinta, lacre como único destaque): paleta fixa, não é recolorida como os temas escuros.
CADERNO = {"--bg": "#f3ead6", "--bg-alt": "#fbf6ea", "--bg-alto": "#e9dec3", "--linha": "#d9cbab", "--linha-forte": "#8a7658",
           "--tinta": "#2e2118", "--muda": "#6f5b46", "--sobre-acento": "#fbf6ea", "--ok": "#3f6b3a", "--aviso": "#8a5a1c",
           "--erro": "#b8321f"}
LACRE = "#8f2227"
# Acentos escolhidos nos temas claros: tintas escuras de brilho parecido com o do lacre (contraste de 4,5:1 sobre o papel)
CADERNO_ACENTOS = {"dourado": "#7a5a10", "ambar": "#9a4a12", "rosa": "#a02a58", "verde": "#2f6a3a", "azul": "#2f4f73", "lilas": "#6a3f8f"}
FONTES_CSS = {"Inter": 'Inter, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
              "Sistema": "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
              "Serifada": "Georgia, 'Times New Roman', serif",
              "Monoespaçada": "ui-monospace, 'SF Mono', Menlo, Consolas, monospace"}


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


def _rgb(texto):
    return tuple(int(texto[i:i + 2], 16) for i in (1, 3, 5))


def tokens_do_tema(k, tema, acento):
    """Cores CSS (--bg, --acento...) de um tema e acento. Cópia adaptada de css_do_tema()/cor_do_tema() do app, que só existem
    ligadas ao CSS do GTK: usa as mesmas _recolorir e as mesmas tabelas TEMAS/ACENTOS, então o brilho (e o contraste) se mantém."""
    if tema == "caderno":  # o acento "Do tema" é o lacre
        return {**CADERNO, "--acento": CADERNO_ACENTOS.get(acento, LACRE)}
    t = k.TEMAS[tema]
    matiz_acento = k.ACENTOS[acento][1]
    if "paleta" in t:  # as mesmas cores do app
        cores = {nome: _hex(k._na_paleta(_rgb(base), t["paleta"])) for nome, base in BASE_NEUTROS.items()}
        destaque = t["paleta"]["destaque"]
        if matiz_acento is not None:
            destaque = k._recolorir(destaque, matiz_acento, 1.0)
        return {**cores, "--acento": _hex(destaque), "--sobre-acento": _hex(t["paleta"]["fundo"]),
                "--ok": _hex(t["paleta"]["sucesso"]), "--erro": _hex(t["paleta"]["vida"])}
    if matiz_acento is None:
        matiz_acento = t["destaque"]
    saida = {}
    for nome, base in BASE_NEUTROS.items():
        cor = base
        for de, para in t.get("trocas", {}).items():  # trocas exatas do tema de alto contraste, sobre a cor original
            if de.lower() == base.lower():
                cor = para
        if cor == base and t["matiz"] is not None:
            cor = _hex(k._recolorir(_rgb(base), t["matiz"], t["sat"]))
        saida[nome] = cor
    if tema == "contraste":  # texto de apoio e linhas sobem de brilho (as bordas de campos precisam de 3:1)
        saida.update({"--muda": "#d4d4d4", "--linha": "#5a5a5a", "--linha-forte": "#9a9a9a"})
    saida["--acento"] = BASE_ACENTO if matiz_acento is None else _hex(k._recolorir(_rgb(BASE_ACENTO), matiz_acento, 1.0))
    return saida


def luminancia(cor):
    def canal(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (canal(v) for v in _rgb(cor))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a, b):
    la, lb = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def inteiro(valor, nome, minimo, maximo):
    """Inteiro estrito (não aceita bool, texto nem fração) dentro da faixa; senão ValueError com a frase para a tela."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor != int(valor):
        raise ValueError(f"{nome}: um número inteiro.")
    if not minimo <= valor <= maximo:
        raise ValueError(f"{nome}: entre {minimo} e {maximo}.")
    return int(valor)


def booleano(valor, nome):
    if not isinstance(valor, bool):
        raise ValueError(f"{nome}: ligado ou desligado.")
    return valor


def so_campos(corpo, aceitos):
    extras = sorted(set(corpo) - aceitos - {"dia"})
    if extras:
        raise ValueError("Campo não aceito pela página web: " + ", ".join(str(x)[:30] for x in extras) + ".")


def registrar(k, rota):
    # ------------------------------------------------------------------ geral
    def cobranca_ligada():
        try:
            return bool(k.cobranca_ativa())
        except Exception:  # sem systemd (ou sob teste): conta como desligado
            return False

    def estado_geral():
        c, estudo = k.carregar_config(), k.carregar_estudo()
        try:
            som = bool(k.carregar_loja().get("som", True))
        except Exception:
            som = True
        return {"som": som, "pet": c["pet"], "cobranca": cobranca_ligada(), "meta_agua": c["meta_agua"],
                "deitar": estudo["deitar"], "acordar": estudo["acordar"], "alvo_horas": estudo["alvo_horas"],
                "limites": {"meta_agua": [1, 20], "alvo_horas": [4, 12]}}

    @rota("GET", "/api/sistema/ajustes")
    def ajustes(pedido):
        return estado_geral(), 200

    @rota("POST", "/api/sistema/ajustes")
    def mudar_ajustes(pedido):
        corpo = pedido.corpo
        so_campos(corpo, CAMPOS_AJUSTES)
        if not any(c in corpo for c in CAMPOS_AJUSTES):
            raise ValueError("Nada para mudar.")
        # valida tudo antes de gravar qualquer coisa
        mud = {}
        if "pet" in corpo:
            mud["pet"] = booleano(corpo["pet"], "Companheiro")
        if "meta_agua" in corpo:
            mud["meta_agua"] = inteiro(corpo["meta_agua"], "Meta de água", 1, 20)
        som = booleano(corpo["som"], "Som") if "som" in corpo else None
        cobranca = booleano(corpo["cobranca"], "Avisos de cobrança") if "cobranca" in corpo else None
        sono = None
        if any(c in corpo for c in ("deitar", "acordar", "alvo_horas")):
            atual = k.carregar_estudo()
            sono = []
            for nome in ("deitar", "acordar"):
                v = corpo.get(nome, atual[nome])
                if not isinstance(v, str) or len(v) > 5:
                    raise ValueError(f"Hora de {nome} no formato 23:00.")
                sono.append(v)
            alvo = corpo.get("alvo_horas", atual["alvo_horas"])
            if isinstance(alvo, bool) or not isinstance(alvo, (int, float, str)) or len(str(alvo)) > 6:
                raise ValueError("Meta de sono: um número de horas.")
            sono.append(alvo)
            k.salvar_ajuste_de_sono(sono[0], sono[1], str(sono[2]))  # valida (ValueError vira 400) antes de gravar o resto
        if mud:
            k.gravar_json(k.CONFIG, k.normalizar_config({**k.carregar_config(), **mud}))
        if som is not None:
            loja = k.carregar_loja()
            loja["som"] = som
            k.salvar_loja(loja)
        if cobranca is not None and cobranca != cobranca_ligada():
            k.ligar_cobranca(cobranca)  # ValueError se o systemd recusar
        return estado_geral(), 200

    # --------------------------------------------------------------- aparência
    def estado_aparencia():
        c = k.carregar_config()
        tokens = tokens_do_tema(k, c["tema"], c["acento"])
        return {
            "config": {x: c[x] for x in sorted(CAMPOS_APARENCIA)},
            "tokens": tokens,
            "fonte_css": FONTES_CSS[c["fonte"]],
            "temas": [{"id": i, "nome": t["nome"], "tokens": tokens_do_tema(k, i, c["acento"])} for i, t in k.TEMAS.items()],
            "acentos": [{"id": i, "nome": v[0], "cor": tokens_do_tema(k, c["tema"], i)["--acento"]} for i, v in k.ACENTOS.items()],
            "fontes": [{"id": i, "css": FONTES_CSS[i]} for i in k.FONTES],
            "densidades": [{"id": i, "nome": n} for i, n in k.DENSIDADES.items()],
            "escalas": list(k.ESCALAS_DE_TEXTO),
            "limites": {"transparencia": [55, 100]},
        }

    @rota("GET", "/api/sistema/aparencia")
    def aparencia(pedido):
        return estado_aparencia(), 200

    @rota("POST", "/api/sistema/aparencia")
    def mudar_aparencia(pedido):
        corpo = pedido.corpo
        so_campos(corpo, CAMPOS_APARENCIA)
        if not any(c in corpo for c in CAMPOS_APARENCIA):
            raise ValueError("Nada para mudar.")
        mud = {}
        for chave, aceitos, nome in (("tema", k.TEMAS, "Tema"), ("acento", k.ACENTOS, "Cor de destaque"),
                                     ("fonte", k.FONTES, "Fonte"), ("densidade", k.DENSIDADES, "Densidade")):
            if chave in corpo:
                if not isinstance(corpo[chave], str) or corpo[chave] not in aceitos:
                    raise ValueError(f"{nome}: escolha uma das opções da lista.")
                mud[chave] = corpo[chave]
        if "texto" in corpo:
            v = inteiro(corpo["texto"], "Tamanho do texto", 90, 140)
            if v not in k.ESCALAS_DE_TEXTO:
                raise ValueError("Tamanho do texto: " + ", ".join(f"{e}%" for e in k.ESCALAS_DE_TEXTO) + ".")
            mud["texto"] = v
        if "transparencia" in corpo:
            mud["transparencia"] = inteiro(corpo["transparencia"], "Transparência", 55, 100)
        k.gravar_json(k.CONFIG, k.normalizar_config({**k.carregar_config(), **mud}))
        return estado_aparencia(), 200

    @rota("POST", "/api/sistema/aparencia/restaurar")
    def restaurar_aparencia(pedido):
        # igual ao botão do app: volta a aparência ao padrão e mantém companheiro e meta de água
        c = k.carregar_config()
        novo = {**c, **{x: k.CONFIG_PADRAO[x] for x in CAMPOS_APARENCIA}}
        k.gravar_json(k.CONFIG, k.normalizar_config(novo))
        return estado_aparencia(), 200

    # ------------------------------------------------------------------ estudo
    def estado_estudo(hoje):
        estudo, programas = k.carregar_estudo(), k.carregar_programas()
        frentes = k.normalizar_frentes(estudo["ciclo"])
        for f in frentes:
            if f.get("programa") and not k.programa_da_frente(f, programas):
                f["programa"] = ""
        ciclo = k.ciclo_de_estudo(k.carregar_historico(), {**estudo, "ciclo": frentes}, k.ler_json(k.CICLO, {}), hoje)
        return {"frentes": [{"nome": f["nome"], "blocos": f["blocos"], "ativa": f["ativa"], "programa": f.get("programa", "")}
                            for f in frentes],
                "programas": [p["nome"] for p in programas],
                "ciclo": {"numero": ciclo["numero"], "inicio": ciclo["inicio"], "completo": ciclo["completo"],
                          "proxima": ciclo["proxima"], "frentes": ciclo["frentes"]},
                "resumo": k.resumo_do_ciclo(hoje)[0], "limites": {"blocos": [1, 99], "frentes": MAX_FRENTES}}

    @rota("GET", "/api/sistema/estudo")
    def estudo(pedido):
        return estado_estudo(pedido.hoje), 200

    @rota("POST", "/api/sistema/estudo")
    def gravar_estudo(pedido):
        bruto = pedido.corpo.get("frentes")
        if not isinstance(bruto, list) or len(bruto) > MAX_FRENTES:
            raise ValueError(f"Envie a lista de frentes (no máximo {MAX_FRENTES}).")
        nomes_de_programa = {k.chave_de_nome(p["nome"]): p["nome"] for p in k.carregar_programas()}
        frentes, vistos = [], set()
        for n, f in enumerate(bruto, 1):
            if not isinstance(f, dict):
                raise ValueError(f"Frente {n}: formato inválido.")
            nome = f.get("nome")
            if not isinstance(nome, str) or not " ".join(nome.split()):
                raise ValueError(f"Frente {n}: escreva o nome.")
            nome = " ".join(nome.split())
            if len(nome) > 60:
                raise ValueError(f"Frente {n}: o nome tem no máximo 60 letras.")
            chave = k.chave_de_nome(nome)
            if chave in vistos:
                raise ValueError(f"A frente “{nome}” aparece duas vezes.")
            vistos.add(chave)
            blocos = inteiro(f.get("blocos", 1), f"Blocos de {nome}", 1, 99)
            ativa = booleano(f.get("ativa", True), f"Ativa de {nome}")
            programa = f.get("programa", "")
            if not isinstance(programa, str):
                raise ValueError(f"Programa de {nome}: escolha um da lista.")
            item = {"nome": nome, "blocos": blocos, "ativa": ativa}
            if programa.strip():
                if k.chave_de_nome(programa) not in nomes_de_programa:
                    raise ValueError(f"Programa de {nome}: não existe esse atalho.")
                item["programa"] = nomes_de_programa[k.chave_de_nome(programa)]
            frentes.append(item)
        k.gravar_frentes(frentes)
        return estado_estudo(pedido.hoje), 200

    @rota("POST", "/api/sistema/estudo/recomecar")
    def recomecar(pedido):
        novo = pedido.corpo.get("novo", False)
        if not isinstance(novo, bool):
            raise ValueError("Escolha recomeçar ou começar o próximo.")
        numero = k.reiniciar_ciclo(pedido.hoje, novo)
        dados = estado_estudo(pedido.hoje)
        dados["aviso"] = f"Ciclo {numero} recomeçado hoje."
        return dados, 200

    # --------------------------------------------------------------- programas
    def estado_programas():
        # só nome e tipo: o comando fica no PC. Criar, editar e apagar atalhos só existe no app.
        return {"programas": [{"nome": p["nome"], "tipo": "endereço" if re.match(r"^(https?|file)://", p["comando"].strip()) else "programa"}
                              for p in k.carregar_programas()]}

    @rota("GET", "/api/sistema/programas")
    def programas(pedido):
        return estado_programas(), 200

    @rota("POST", "/api/sistema/programas/abrir")
    def abrir_atalho(pedido):
        nome = pedido.corpo.get("nome")
        if not isinstance(nome, str) or not nome.strip() or len(nome) > 80:
            raise ValueError("Diga o nome do atalho.")
        alvo = k.chave_de_nome(nome)
        # só abre um atalho que já existe, procurado pelo nome; qualquer outro campo do pedido é ignorado
        programa = next((p for p in k.carregar_programas() if k.chave_de_nome(p["nome"]) == alvo), None)
        if programa is None:
            return {"erro": "Esse atalho não existe. Cadastre no app, na aba Programas."}, 404
        erro = k.abrir_programa(programa)
        if erro:
            return {"erro": erro}, 400
        return {"ok": True, "aviso": f"{programa['nome']}: aberto no computador."}, 200

    # ---------------------------------------------------------------- registro
    def estado_registro():
        itens = sorted(k.carregar_registro(), key=lambda x: (bool(x.get("feito")), -int(x.get("id", 0))))
        return {"itens": [{"id": i["id"], "tipo": i.get("tipo", ""), "texto": str(i["texto"]), "dia": str(i.get("dia", "")),
                           "feito": bool(i.get("feito"))} for i in itens if isinstance(i.get("id"), int)],
                "tipos": list(k.TIPOS_DE_REGISTRO), "limite": MAX_REGISTRO}

    @rota("GET", "/api/sistema/registro")
    def registro(pedido):
        return estado_registro(), 200

    @rota("POST", "/api/sistema/registro")
    def anotar(pedido):
        tipo, texto = pedido.corpo.get("tipo", k.TIPOS_DE_REGISTRO[0]), pedido.corpo.get("texto")
        if tipo not in k.TIPOS_DE_REGISTRO:
            raise ValueError("Tipo: " + " ou ".join(k.TIPOS_DE_REGISTRO) + ".")
        if not isinstance(texto, str) or not texto.strip():
            raise ValueError("Escreva o que você notou ou quer melhorar.")
        if len(texto) > MAX_REGISTRO:
            raise ValueError(f"O texto cabe em {MAX_REGISTRO} letras.")
        itens = k.carregar_registro()
        if len(itens) >= MAX_ITENS_DO_REGISTRO:
            raise ValueError("O registro está cheio: apague o que já foi feito.")
        k.adicionar_registro(itens, tipo, texto, pedido.hoje)
        k.gravar_registro(itens)
        return estado_registro(), 200

    def com_item(pedido, acao):
        ident = pedido.corpo.get("id")
        if isinstance(ident, bool) or not isinstance(ident, int):
            raise ValueError("Item inválido.")
        itens = k.carregar_registro()
        if not any(i.get("id") == ident for i in itens):
            return {"erro": "Esse item não existe mais."}, 404
        acao(itens, ident)
        k.gravar_registro(itens)
        return estado_registro(), 200

    @rota("POST", "/api/sistema/registro/alternar")
    def alternar(pedido):
        return com_item(pedido, k.alternar_registro)

    @rota("POST", "/api/sistema/registro/apagar")
    def apagar(pedido):
        return com_item(pedido, k.apagar_registro)

    # ------------------------------------------------------------------- ajuda
    @rota("GET", "/api/sistema/ajuda")
    def ajuda(pedido):
        # o mesmo texto do app (textos_de_ajuda é função pura); as tabelas viram listas de texto
        assuntos = []
        for chave, (titulo, secoes) in k.textos_de_ajuda().items():
            assuntos.append({"id": chave, "titulo": titulo, "secoes": [
                {"titulo": str(sub), "texto": str(texto or ""),
                 "tabela": {"cabecalho": [str(c) for c in tabela[0]], "linhas": [[str(c) for c in linha] for linha in tabela[1]]} if tabela else None}
                for sub, texto, tabela in secoes]})
        return {"assuntos": assuntos}, 200

    # ----------------------------------------------------------------- sistema
    @rota("GET", "/api/sistema/sistema")
    def sistema(pedido):
        hoje = pedido.hoje
        try:
            dias = sorted((n for n in os.listdir(k.BACKUPS) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", n)), reverse=True)
        except OSError:
            dias = []
        ultimo = dias[0] if dias else None
        atras = None
        if ultimo:
            try:
                atras = (hoje - k.date.fromisoformat(ultimo)).days
            except ValueError:
                pass
        google = k.carregar_google()
        itens_google = len(google) if isinstance(google, list) else 0
        try:
            sincronizado = k.datetime.fromtimestamp(os.path.getmtime(k.GOOGLE)).isoformat(timespec="minutes")
        except OSError:
            sincronizado = None
        areas = [{"modulo": a["modulo"], "ok": a["ok"], "rotas": len(a["rotas"])} for a in k.AREAS_DA_WEB]
        return {
            "backups": {"total": len(dias), "dias": dias[:30], "ultimo": ultimo, "dias_desde_o_ultimo": atras,
                        "regra": "uma cópia por dia; ficam os 30 últimos dias e o primeiro de cada mês"},
            "dados": {"pasta": "~/.local/share/kheiron", "backups": "~/.local/share/kheiron-backups",
                      "arquivos": ["eventos.json", "agenda.db", "config.json", "estudo.json", "programas.json", "registro.json"]},
            "google": {"conectado": sincronizado is not None, "itens": itens_google, "atualizado": sincronizado,
                       "nota": "Só leitura: os itens do Google nunca entram nos seus registros."},
            "servidor": {"python": ".".join(str(x) for x in sys.version_info[:3]), "catalogo": k.VERSAO_CATALOGO,
                         "areas": areas, "rotas": sum(a["rotas"] for a in areas), "areas_com_erro": [a["modulo"] for a in areas if not a["ok"]]},
            "seguranca": "O modo sem travas e o debug só existem no app, por segurança. Atalhos de programas só se criam no app.",
        }, 200
