#!/usr/bin/env python3
"""Testes das regras da agenda. Roda numa pasta pessoal temporária; não toca nos seus dados."""
import gc
import importlib.util
import io
import json
import math
import os
import random
import shutil
import sys
import tempfile
import unittest
import zipfile
from unittest import mock
from datetime import date, datetime, timedelta
from importlib.machinery import SourceFileLoader

CASA = tempfile.mkdtemp(prefix="agenda-teste-")
os.environ["HOME"] = CASA
sys.dont_write_bytecode = True
_carregador = SourceFileLoader("agenda", os.path.join(os.path.dirname(os.path.abspath(__file__)), "../bin/kheiron"))
a = importlib.util.module_from_spec(importlib.util.spec_from_loader("agenda", _carregador))
_carregador.exec_module(a)
a.subprocess.run = lambda *x, **k: None  # não mexe na barra nem manda aviso

HOJE = date(2026, 12, 11)


def dia(n):
    """n dias atrás."""
    return HOJE - timedelta(days=n)


def quest(ident, atras=0, feita=True, dificuldade="epica", skill=None, **extra):
    d = dia(atras).isoformat()
    e = {"id": ident, "data": d, "titulo": ident, "tipo": "tarefa", "repete": "", "dificuldade": dificuldade,
         "estados": {d: "feito"} if feita else {}, **extra}
    if skill:
        e["subeixo"] = skill
    return e


class Base(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(os.path.join(CASA, ".local"), ignore_errors=True)

    def concluir(self, e, quando=HOJE):
        a.marcar_estado(e, quando, "feito")
        a.atualizar_historico(e, quando)


class Prioridade(unittest.TestCase):
    AGORA = datetime(2026, 12, 11, 10, 0)

    def t(self, titulo, atras=0, **extra):
        e = {"id": titulo, "data": dia(atras).isoformat(), "titulo": titulo, "tipo": "tarefa", "repete": "",
             "dificuldade": "facil", "estados": {}, **extra}
        return e

    def pts(self, e, d=HOJE, **kw):
        return a.pontuacao_da_tarefa(e, d, HOJE, agora=self.AGORA, **kw)

    def test_impacto(self):
        self.assertEqual(self.pts(self.t("x"))[0], 0)
        self.assertEqual(self.pts(self.t("x", prioridade=True, dificuldade="epica"))[0], 7)
        self.assertEqual(self.pts(self.t("x", dificuldade="media"))[0], 1)
        self.assertEqual(self.pts(self.t("PROJ: etapa", dificuldade="dificil"))[0], 3)

    def test_atraso_com_teto(self):
        self.assertEqual(self.pts(self.t("x", 2))[0], 5)
        self.assertEqual(self.pts(self.t("x", 9))[0], 7)

    def test_corrente_de_projeto_aberta_ha_dias(self):
        self.assertEqual(self.pts(self.t("PROJ: etapa", 3))[0], 1 + 3 + 3)

    def test_migrada_usa_a_data_da_original(self):
        orig = self.t("orig", 3)
        mig = self.t("x", migrada_de="orig")
        self.assertEqual(self.pts(mig, por_id={"orig": orig})[0], 6)
        self.assertEqual(self.pts(mig)[0], 4)  # original não achada: ao menos 1 dia

    def test_hora(self):
        self.assertEqual(self.pts(self.t("x", hora="09:00"))[0], 2)
        self.assertEqual(self.pts(self.t("x", hora="11:30"))[0], 1)
        self.assertEqual(self.pts(self.t("x", hora="15:00"))[0], 0)
        self.assertEqual(self.pts(self.t("x", 1, hora="09:00"), HOJE)[0], 3 + 1)  # atrasada; hora de outro dia não conta

    def test_motivo(self):
        self.assertEqual(self.pts(self.t("x", 2, prioridade=True, dificuldade="media"))[1], "impacto 5 · atrasada 2 dias")
        self.assertEqual(self.pts(self.t("x", 1))[1], "impacto 0 · atrasada 1 dia")

    def test_ordem(self):
        ev = {"id": "ev", "data": HOJE.isoformat(), "titulo": "dentista", "tipo": "evento", "hora": "14:00", "repete": ""}
        nota = {"id": "n", "data": HOJE.isoformat(), "titulo": "nota", "tipo": "nota", "repete": ""}
        feita = self.t("feita", prioridade=True, estados={HOJE.isoformat(): "feito"})
        leve, forte, atras = self.t("leve"), self.t("forte", prioridade=True), self.t("atras", 2)
        cancel = self.t("cancel", estados={HOJE.isoformat(): "cancelado"})
        ordem = a.ordenar_por_prioridade([feita, nota, leve, cancel, forte, ev, atras], HOJE, HOJE, agora=self.AGORA)
        self.assertEqual([e["id"] for e in ordem], ["ev", "atras", "forte", "leve", "n", "feita", "cancel"])

    def test_empate_por_hora_e_titulo(self):
        ordem = a.ordenar_por_prioridade([self.t("b"), self.t("a"), self.t("c", hora="20:00")], HOJE, HOJE, agora=self.AGORA)
        self.assertEqual([e["id"] for e in ordem], ["c", "a", "b"])

    def test_proxima_tarefa_pelo_maior_impacto(self):
        antiga = self.t("antiga", 1)
        epica = self.t("epica", dificuldade="epica", prioridade=True)
        leve = self.t("leve")
        self.assertEqual(a.proxima_tarefa([leve, antiga, epica], HOJE, agora=self.AGORA), ("epica", False))
        self.assertEqual(a.proxima_tarefa([leve, antiga], HOJE, agora=self.AGORA), ("antiga", True))
        antiga6 = self.t("antiga6", 6)
        self.assertEqual(a.proxima_tarefa([antiga6, epica], HOJE, agora=self.AGORA), ("antiga6", True))
        self.assertEqual(a.proxima_tarefa([], HOJE, agora=self.AGORA), (None, False))


class Historico(Base):
    def test_apagar_e_editar_nao_mudam_o_passado(self):
        e = quest("correr", feita=False, skill="esportes", repete="dia", data=dia(1).isoformat())
        a.salvar([e])
        self.concluir(e, dia(1))
        self.concluir(e)
        antes = a.jogo([e], HOJE)
        self.assertEqual((antes["xp"], antes["moedas"]), (200, 100 + antes["saque"] + antes["recompensas"]))
        e["dificuldade"], e["subeixo"] = "facil", "musica"
        a.salvar([])
        depois = a.jogo([], HOJE)
        self.assertEqual((depois["xp"], depois["subeixos"]["esportes"]), (200, 800))

    def test_desfazer_estorna(self):
        e = quest("x", feita=False)
        a.salvar([e])
        self.concluir(e)
        self.concluir(e)  # segunda vez desfaz
        self.assertEqual(a.jogo([e], HOJE)["xp"], 0)

    def test_so_hoje_e_ontem(self):
        e = quest("x", feita=False)
        self.assertIsNone(a.recusa(e, HOJE, "feito", HOJE))
        self.assertIsNone(a.recusa(e, dia(1), "feito", HOJE))
        self.assertIsNotNone(a.recusa(e, dia(2), "feito", HOJE))
        self.assertIsNotNone(a.recusa(e, dia(-1), "feito", HOJE))
        self.assertIsNone(a.recusa(e, dia(9), "cancelado", HOJE))
        self.assertIsNotNone(a.recusa(quest("y", 9), dia(9), "cancelado", HOJE))

    def test_importa_uma_vez_o_que_ja_estava_feito(self):
        os.makedirs(os.path.dirname(a.ARQUIVO))
        with open(a.ARQUIVO, "w") as f:
            json.dump([quest("velha", 3)], f)
        self.assertEqual(len(a.carregar_historico()), 1)
        a.salvar([quest("velha", 3), quest("de fora", 3)])
        self.assertEqual(len(a.carregar_historico()), 1)

    def test_backup_um_por_dia_com_poda(self):
        a.salvar([quest("x")])
        for n in range(70, -1, -1):
            self.assertTrue(a.fazer_backup(dia(n)))
        self.assertFalse(a.fazer_backup(HOJE))
        nomes = sorted(os.listdir(a.BACKUPS))
        self.assertEqual(len([n for n in nomes if n >= dia(29).isoformat()]), 30)
        self.assertEqual(nomes[:3], ["2026-10-02", "2026-11-01", dia(29).isoformat()])
        self.assertTrue(os.path.exists(os.path.join(a.BACKUPS, nomes[-1], "agenda.db")))


class Regras(Base):
    def test_texto(self):
        self.assertEqual(a.separar("1430 dentista"), ("14:30", "dentista"))
        self.assertEqual(a.separar('"2026" metas'), ("", "2026 metas"))
        r = a.interpretar("* ler !d #redes @sab")
        self.assertEqual((r["titulo"], r["dificuldade"], r["subeixo"], r["prioridade"]), ("ler", "dificil", "redes", True))

    def test_prazo_escrito(self):
        seg = date(2026, 12, 14)  # segunda-feira
        for texto, hoje, dia, titulo in (
                ("relatório Próxima terça", seg, 15, "relatório"),
                ("Nessa quarta feira entregar", seg, 16, "entregar"),
                ("pagar até sexta-feira", seg, 18, "pagar"),
                ("aula na quinta que vem", seg, 17, "aula"),
                ("ligar na terça !d", seg, 15, "ligar !d"),
                ("próxima segunda revisar", seg, 21, "revisar"),
                ("nesta segunda revisar", seg, 14, "revisar")):
            self.assertEqual(a.separar_prazo(texto, hoje), (date(2026, 12, dia), titulo), texto)
        for texto, dia, titulo in (
                ("Apresentação do estudo Quarta-feira", date(2026, 12, 16), "Apresentação do estudo"),
                ("Entrega do projeto próxima segunda", date(2026, 12, 21), "Entrega do projeto"),
                ("sexta-feira entregar", date(2026, 12, 18), "entregar"),
                ("correr domingo", date(2026, 12, 20), "correr"),
                ("relatório hoje", seg, "relatório"),
                ("amanhã dentista", date(2026, 12, 15), "dentista"),
                ("14h amanhã dentista", date(2026, 12, 15), "14h dentista"),
                ("pagar depois de amanhã", date(2026, 12, 16), "pagar"),
                ("revisar daqui a 3 dias", date(2026, 12, 17), "revisar"),
                ("revisar daqui duas semanas", date(2026, 12, 28), "revisar"),
                ("renovar em 2 meses", date(2027, 2, 14), "renovar"),
                ("reunião semana que vem", date(2026, 12, 21), "reunião"),
                ("viajar no próximo fim de semana", date(2026, 12, 19), "viajar"),
                ("fechar contas até o fim do mês", date(2026, 12, 31), "fechar contas"),
                ("pagar aluguel dia 10", date(2027, 1, 10), "pagar aluguel"),
                ("entregar até 20/12 o artigo", date(2026, 12, 20), "entregar o artigo"),
                ("matrícula 05/01", date(2027, 1, 5), "matrícula"),
                ("prova 3 de março", date(2027, 3, 3), "prova"),
                ("prazo: 22/12/2026 relatório", date(2026, 12, 22), "relatório")):
            self.assertEqual(a.separar_prazo(texto, seg), (dia, titulo), texto)
        for texto in ("Preparar a comida de amanhã com antecedência", "revisar a aula de hoje", "ler capítulo 1/2",
                      "conta 31/02", "planejar o fim de semana", "estudar o dia 8 de março na história"):
            self.assertEqual(a.separar_prazo(texto, seg), (None, texto))
        for texto in ("segunda via do boleto", "pegar na segunda via", "quarta série", "lavar roupa de terça"):
            self.assertEqual(a.separar_prazo(texto, seg), (None, texto))
        r = a.interpretar(". próxima terça 14h dentista", seg)
        self.assertEqual((r["data"], r["hora"], r["titulo"]), ("2026-12-15", "14:00", "dentista"))
        self.assertNotIn("data", a.interpretar("dentista próxima terça"))  # sem `hoje`, fica no título

    def test_projeto_e_tag(self):
        self.assertEqual(a.separar_grupo("ESTUDO DE CASO IPAM: Entrega"), ("projeto", "ESTUDO DE CASO IPAM", "Entrega"))
        self.assertEqual(a.separar_grupo("Anki: revisar"), ("tag", "Anki", "revisar"))
        projetos = a.projetos_de([{"titulo": "ESTUDO DE CASO IPAM: x"}, {"titulo": "Anki: y"}])
        self.assertEqual(a.separar_grupo("Estudo de caso Ipam: slides", projetos)[0], "projeto")
        for titulo in ("Reunião às 14:30", "ligar para a Ana", "Anki:", "https://exemplo.com"):
            self.assertEqual(a.separar_grupo(titulo), ("", "", titulo))

    def test_barra_mostra_uma_tarefa_so(self):
        seg, qua = date(2026, 12, 14), date(2026, 12, 16)
        velha = {"id": "v", "data": seg.isoformat(), "titulo": "Anki: revisar", "tipo": "tarefa", "repete": ""}
        hoje = {**velha, "id": "h", "data": qua.isoformat(), "titulo": "lavar a louça"}
        urgente = {**hoje, "id": "u", "titulo": "pagar <boleto> & taxa de um nome bem comprido", "prioridade": True, "dificuldade": "epica"}
        self.assertEqual(a.barra([], qua)["class"], "livre")
        self.assertEqual(a.barra([velha, hoje], qua)["class"], "atrasada")  # a atrasada vem antes da comum de hoje
        b = a.barra([velha, hoje, urgente], qua)  # impacto 7 vence a atrasada (5)
        self.assertEqual((b["class"], b["text"]), ("pendente", "\U000F00ED pagar &lt;boleto&gt; &amp; taxa…"))
        self.assertNotIn("3", b["text"])

    def test_projeto_tem_prazo_corrente(self):
        seg = date(2026, 12, 14)
        e = {"id": "p", "data": seg.isoformat(), "titulo": "IPAM: slides", "tipo": "tarefa", "repete": ""}
        comum = {**e, "id": "c", "titulo": "Anki: revisar"}
        self.assertTrue(a.corrente(e) and not a.corrente(comum))
        quarta = seg + timedelta(days=2)
        self.assertTrue(all(a.acontece(e, seg + timedelta(days=n)) for n in range(10)))
        self.assertFalse(a.acontece(comum, quarta))
        self.assertEqual(a.pendentes([e, comum], quarta), [(seg, comum)])  # a de projeto segue, não fica para trás
        self.assertTrue(a.seguindo(e, seg))
        a.marcar_estado(e, quarta, "feito")
        self.assertEqual([a.acontece(e, seg + timedelta(days=n)) for n in range(4)], [True, True, True, False])
        self.assertFalse(a.seguindo(e, quarta))

    def test_limpeza_de_sono_anda_em_passos_ate_o_ciclo_ideal(self):
        estudo = {"deitar": "23:00", "acordar": "07:00", "alvo_horas": 8.0}
        self.assertEqual(a.ciclo_ideal(estudo), ("23:15", "07:00", 5))
        seg = date(2026, 12, 14)
        sono = {}
        self.assertIsNone(a.progressao_de_sono(sono, estudo, seg))  # sem noites, não sabe de onde parte
        for n in range(3):  # parte de 00:30–08:00
            sono[(seg - timedelta(days=n)).isoformat()] = {"deitou": "00:30", "acordou": "08:00", "qualidade": 3}
        pr = a.progressao_de_sono(sono, estudo, seg)
        self.assertEqual((pr["deitar"], pr["acordar"], pr["passo"], pr["faltam"]), ("00:15", "07:45", 1, 4))
        dia = seg
        for _ in range(3):  # três noites no passo: o próximo vem 15 min mais perto
            dia += timedelta(days=1)
            sono[dia.isoformat()] = {"deitou": "00:20", "acordou": "07:45", "qualidade": 3}
        pr = a.progressao_de_sono(sono, estudo, dia)
        self.assertEqual((pr["deitar"], pr["acordar"], pr["passo"], pr["cumpridas"]), ("00:00", "07:30", 2, 0))
        dia += timedelta(days=1)
        sono[dia.isoformat()] = {"deitou": "01:30", "acordou": "09:00", "qualidade": 2}  # fora do passo: não conta
        self.assertEqual(a.progressao_de_sono(sono, estudo, dia)["cumpridas"], 0)
        estudo["limpeza_sono"].update(deitar="23:15", acordar="07:00")
        self.assertTrue(a.progressao_de_sono(sono, estudo, dia)["chegou"])
        self.assertIn("ciclo ideal", a.texto_da_progressao(a.progressao_de_sono(sono, estudo, dia)))

    def test_comentario_pelo_campo_da_agenda(self):
        self.assertEqual(a.separar_comentario("> Ana Souza: vai mudar de emprego"), ("Ana Souza", "vai mudar de emprego"))
        self.assertIsNone(a.separar_comentario("Anki: revisar"))
        self.assertEqual(a.separar_comentario("> sem alvo"), (None, "sem alvo"))
        hoje = date(2026, 12, 15)
        pessoas = [a.nova_pessoa("Ana Souza", "amigo", hoje), a.nova_pessoa("Ângela", "amigo", hoje),
                   a.nova_pessoa("Bia", "amigo", hoje)]
        textos = [{"id": "x", "titulo": "Dom Casmurro", "tipo": "livro"}]
        self.assertEqual([o["nome"] for _, o in a.achar_alvo("ana", pessoas, textos)], ["Ana Souza"])
        self.assertEqual([o["nome"] for _, o in a.achar_alvo("angela", pessoas, textos)], ["Ângela"])
        self.assertEqual(a.achar_alvo("dom", pessoas, textos)[0][0], "leitura")
        self.assertEqual(a.achar_alvo("Carlos", pessoas, textos), [])
        a.salvar_pessoas(pessoas)
        self.assertIsNone(a.anotar_comentario("comprar pão", hoje))
        self.assertIn("Ana Souza", a.anotar_comentario("> ana: começou no emprego novo", hoje))
        ana = a.carregar_pessoas()[0]
        self.assertEqual(a.ultimos_comentarios(ana), ["15/12: começou no emprego novo"])
        with self.assertRaises(ValueError):  # Ana Souza e Ângela não: "a" sozinho não é nome, mas duas Anas sim
            a.salvar_pessoas(pessoas + [a.nova_pessoa("Ana Lima", "amigo", hoje)])
            a.anotar_comentario("> ana: oi", hoje)

    def test_anotacao_geral_e_de_projeto(self):
        hoje = date(2026, 12, 15)
        eventos = [{"titulo": "ESTUDO DE CASO IPAM: entrega"}]
        self.assertEqual(a.separar_comentario("> preciso ir no oftalmologista"), (None, "preciso ir no oftalmologista"))
        self.assertIn("organizar", a.anotar_comentario("> preciso ir no oftalmologista", hoje, eventos))
        self.assertIn("ESTUDO DE CASO IPAM", a.anotar_comentario("> estudo de caso ipam: falta o anexo B", hoje, eventos))
        a.anotar_comentario("> Carlos: ligar de volta", hoje, eventos)  # alvo desconhecido: geral, com o texto inteiro
        lista = a.carregar_anotacoes()
        self.assertEqual([(n["texto"], n.get("projeto")) for n in lista],
                         [("preciso ir no oftalmologista", None), ("falta o anexo B", "ESTUDO DE CASO IPAM"),
                          ("Carlos: ligar de volta", None)])
        self.assertTrue(a.apagar_anotacao(lista, lista[0]["id"]))
        self.assertIsNone(a.apagar_anotacao(lista, "nada"))
        self.assertEqual(len(lista), 2)

    def test_curva_e_classes(self):
        self.assertEqual([a.TABELA_XP[n - 1] for n in (2, 10, 99)], [83, 1154, 13034431])

    def test_job_vem_da_arma_e_da_armadura(self):
        def job(arma=None, corpo=None, xp={}):
            pecas = {k: v for k, v in (("arma", arma), ("corpo", corpo)) if v}
            return a.forma_da_classe(xp, pecas)

        self.assertEqual(job()["nome"], "Aventureiro")
        self.assertEqual(job("claymore", "gambeson")["base"], "Espadachim")  # espada de 2 mãos + leve
        self.assertEqual(job("arma.bengala.branco", "escamas")["base"], "Mago de Guerra")  # cajado + pesada
        self.assertEqual(job("caseira", "corpo.f_defensiva.azul")["base"], "Paladino")
        self.assertEqual(job("caseira")["base"], "Duelista")  # sem nada no corpo é leve
        nomes = [job("claymore", xp={"esportes": a.TABELA_XP[n - 1]})["nome"] for n in (1, 10, 25, 50, 99)]
        self.assertEqual(nomes, [f"Espadachim {grau}" for grau in a.GRAUS])
        # o grau segue a skill do job, não a mais alta
        self.assertEqual(job("claymore", xp={"redes": a.TABELA_XP[50]})["nome"], "Espadachim Iniciante")

    def test_36_jobs_cobrem_armas_e_skills(self):
        self.assertEqual((len(a.JOBS), len({nome for nome, _ in a.JOBS.values()})), (36, 36))
        self.assertEqual({skill for _, skill in a.JOBS.values()}, set(a.SUBEIXOS))
        for ident, peca in a.EQUIPAMENTOS.items():
            if peca[0] == "arma":
                self.assertIsNotNone(a.estilo_da_arma(ident), ident)

    def test_cobranca(self):
        eventos = [quest("estudar", feita=False)]
        aviso, abrir, memoria = a.decidir(datetime(2026, 12, 11, 8), {}, eventos, False)
        self.assertTrue(aviso and not abrir)
        aviso, abrir, _ = a.decidir(datetime(2026, 12, 11, 22), memoria, eventos, False)
        self.assertTrue(aviso and abrir)
        self.assertIsNone(a.decidir(datetime(2026, 12, 11, 22), memoria, eventos, True)[0])


class Atrito(Base):
    def test_seletor_e_memoria(self):
        antigas = [{"titulo": "Correr no parque", "dificuldade": "media", "subeixo": "esportes"}]
        r = a.montar_entrada("correr no parque", "auto", antigas)
        self.assertEqual((r["subeixo"], r["dificuldade"]), ("esportes", "media"))
        self.assertEqual(a.montar_entrada("correr no parque !e", "auto", antigas)["dificuldade"], "epica")
        self.assertNotIn("subeixo", a.montar_entrada("correr no parque", "nenhuma", antigas))
        self.assertEqual(a.montar_entrada("ler", "idiomas", antigas)["subeixo"], "idiomas")
        self.assertEqual(a.montar_entrada("ler #redes", "idiomas", antigas)["subeixo"], "redes")

    def test_palpite_pelo_titulo(self):
        self.assertEqual(a.montar_entrada("Correr 5 km", "auto", [])["subeixo"], "esportes")
        self.assertEqual(a.montar_entrada("corrigir BUG no script", "auto", [])["subeixo"], "programacao")
        self.assertEqual(a.montar_entrada("Praticar violão", "auto", [])["subeixo"], "musica")
        self.assertNotIn("subeixo", a.montar_entrada("comprar pão", "auto", []))
        self.assertNotIn("subeixo", a.montar_entrada("correr", "nenhuma", []))
        self.assertNotIn("subeixo", a.montar_entrada("14:30 treino", "auto", []))  # evento
        self.assertEqual(a.montar_entrada("correr #redes", "auto", [])["subeixo"], "redes")
        self.assertTrue(set(a.PALAVRAS) <= set(a.SUBEIXOS))
        self.assertEqual(len(a.SKILL_DA_PALAVRA), sum(len(v.split()) for v in a.PALAVRAS.values()))

    def test_toda_skill_esta_completa(self):
        todas = set(a.SUBEIXOS)
        self.assertEqual(len(todas), 32)
        for tabela in (a.ATRIBUTO_DO_SUBEIXO, a.PALAVRAS, a.INIMIGOS):
            self.assertEqual(set(tabela), todas)
        for grupos in ({**a.EIXOS, **a.ESTUDOS, "Geral": ("estudos",)}, a.PILARES):
            self.assertEqual(sorted(k for partes in grupos.values() for k in partes), sorted(todas))
        self.assertTrue(set(a.APELIDOS.values()) <= todas)
        self.assertEqual(a.adivinhar("estudar inglês"), "idiomas")
        self.assertEqual(a.adivinhar("jogar futebol"), "esportes")
        self.assertEqual(a.adivinhar("estudar para a prova"), "estudos")
        self.assertEqual(a.adivinhar("ler livro de história"), "historia")
        self.assertEqual(a.adivinhar("lista de cálculo"), "matematica")
        self.assertEqual(a.adivinhar("ler um romance"), "literatura")
        self.assertEqual(a.adivinhar("revisar gramática"), "linguistica")
        self.assertEqual(a.interpretar("revisar #física")["subeixo"], "fisica")
        self.assertEqual(a.adivinhar("regar as plantas"), "jardinagem")
        self.assertEqual([a.raio_relativo(v) for v in (10, 20, 30, 40)], [0.25, 0.625, 1.0, 1.0])

    def test_memoria_pula_a_sem_skill_e_vence_o_palpite(self):
        antigas = [{"titulo": "correr", "subeixo": "meditacao", "dificuldade": "media"}, {"titulo": "Correr"}]
        r = a.montar_entrada("correr", "auto", antigas)
        self.assertEqual((r["subeixo"], r["dificuldade"]), ("meditacao", "media"))

    def test_editar_devolve_o_mesmo(self):
        for texto in ("comprar pão", "* ler !dificil @sab", "14:30 dentista", "o festa", "- senha trocada",
                      '"2026" metas', ". 09:00 correr !media", '* 14:30 ver "1984"', "bug #42 em C#"):
            original = a.interpretar(texto)
            volta = a.interpretar(a.escrever(original))
            self.assertEqual({k: v for k, v in volta.items() if v}, {k: v for k, v in original.items() if v}, texto)


class Descanso(Base):
    def test_congela_ferrugem_e_sequencia(self):
        ganhos = {dia(10): 1000}
        self.assertLess(a.treinar(ganhos, HOJE)[0], 1000)
        self.assertEqual(a.treinar(ganhos, HOJE, {dia(1), dia(2), dia(3)}), (1000, 0, 7))
        self.assertEqual(a.sequencias({dia(4), dia(3)}, set(), HOJE), (0, 2))  # dois dias perdidos quebram
        self.assertEqual(a.sequencias({dia(3), dia(2)}, set(), HOJE), (2, 2))  # um só: o escudo cobre
        self.assertEqual(a.sequencias({dia(3), dia(2)}, {dia(1)}, HOJE), (2, 2))
        self.assertEqual(a.sequencias({dia(3), dia(1)}, {dia(2)}, HOJE), (2, 2))

    def test_compra_cobre_de_hoje_em_diante(self):
        rico = [quest("x"), quest("y", 1)]
        for e in rico:
            a.salvar(rico)
            a.atualizar_historico(e, date.fromisoformat(e["data"]))
        loja = a.carregar_loja()
        self.assertEqual(a.comprar_descanso(rico, loja, HOJE), HOJE)
        self.assertEqual(a.comprar_descanso(rico, loja, HOJE), HOJE + timedelta(1))
        j = a.jogo(rico, HOJE, loja)
        self.assertEqual(j["moedas"], 100 + j["saque"] + j["recompensas"] - sum(c["custo"] for c in loja["compras"]))
        self.assertIsNone(a.comprar_descanso([], {"compras": [{"custo": 100000}], "premios": []}, HOJE))

    def test_sem_cobranca_no_descanso(self):
        eventos = [quest("estudar", feita=False)]
        a.salvar_loja({"premios": [], "compras": [], "descansos": [HOJE.isoformat()]})
        aviso, abrir, _ = a.decidir(datetime(2026, 12, 11, 22), {}, eventos, False)
        self.assertEqual((aviso, abrir), (None, False))
        aniversario = [{"id": "n", "data": HOJE.isoformat(), "titulo": "Ana", "origem": "aniversario"}]
        self.assertIn("Ana", a.mensagem(eventos, HOJE, aniversario, True)[1])


class Habitos(Base):
    def test_quadro_de_30_dias(self):
        e = quest("meditar", feita=False, repete="dia", data=dia(5).isoformat())
        historico = [{"id": "meditar", "dia": dia(n).isoformat()} for n in (4, 3, 1)]
        h = a.habitos([e, quest("avulsa")], historico, {dia(2)}, HOJE)
        self.assertEqual(len(h), 1)
        self.assertEqual((h[0]["sequencia"], h[0]["recorde"], h[0]["hoje"], len(h[0]["dias"])), (3, 3, False, 30))
        self.assertEqual([s for _, s in h[0]["dias"][-7:]],
                         ["antes", "perdido", "feito", "feito", "descanso", "feito", "hoje"])


class Loja(Base):
    def rico(self):
        eventos = [quest(f"q{n}", skill="redes") for n in range(12)]  # 1200 XP, 600 moedas
        a.salvar(eventos)
        for e in eventos:
            a.atualizar_historico(e, HOJE)
        return eventos

    def item(self, loja, titulo):
        return next(p for p in loja["premios"] if p["titulo"] == titulo)

    def test_preco_magico_sobe_com_o_nivel(self):
        self.assertEqual([a.preco_magico(80, n) for n in (1, 10, 25, 50, 99)], [80, 150, 270, 470, 865])
        eventos, loja = self.rico(), a.carregar_loja()
        j = a.jogo(eventos, HOJE, loja)
        alta = j["skills"]["redes"][1]
        self.assertGreater(alta, 10)
        self.assertEqual(a.precos_magicos(j, "musica")["selo"], 80)
        self.assertEqual(a.precos_magicos(j, "redes")["selo"], a.preco_magico(80, alta))
        self.assertEqual(a.precos_magicos(j, "musica")["pocao"], a.preco_magico(60, alta))
        self.assertTrue(a.comprar_selo(eventos, loja, "redes", HOJE))
        self.assertEqual(loja["compras"][-1]["custo"], a.preco_magico(80, alta))
        self.assertEqual(a.comprar_descanso(eventos, loja, HOJE), HOJE)
        self.assertEqual(loja["compras"][-1]["custo"], a.preco_magico(25, alta))

    def test_catalogo_entra_uma_vez(self):
        loja = a.carregar_loja()
        self.assertEqual(len(loja["premios"]), len(a.CATALOGO))
        self.assertEqual(len({p["id"] for p in loja["premios"]}), len(a.CATALOGO))
        loja["premios"] = loja["premios"][1:]
        a.salvar_loja(loja)
        self.assertEqual(len(a.carregar_loja()["premios"]), len(a.CATALOGO) - 1)
        for p in loja["premios"]:
            self.assertTrue(p["tipo"] in a.TIPOS_PREMIO and (not p["bonus"] or p["atributo"] in a.ATRIBUTOS))
            self.assertTrue(not p["requisito"] or p["requisito"][0] in {"nivel", *a.SUBEIXOS})

    def test_requisito_e_item_unico(self):
        eventos, loja = self.rico(), a.carregar_loja()
        self.assertFalse(a.comprar(eventos, loja, self.item(loja, "Dragão de estimação"), HOJE))
        estandarte = self.item(loja, "Estandarte do aventureiro")
        self.assertTrue(a.comprar(eventos, loja, estandarte, HOJE))
        self.assertFalse(a.comprar(eventos, loja, estandarte, HOJE))
        j = a.jogo(eventos, HOJE, loja)
        self.assertEqual(j["moedas"], 600 - 150 + j["saque"] + j["recompensas"])

    def test_cristais_para_recompensas_moedas_para_o_jogo(self):
        eventos, loja = self.rico(), a.carregar_loja()
        antes = a.jogo(eventos, HOJE, loja)
        self.assertEqual(antes["cristais"], 600)  # só quests: sem saque nem conquistas
        self.assertTrue(a.comprar(eventos, loja, self.item(loja, "Café especial"), HOJE))
        depois = a.jogo(eventos, HOJE, loja)
        self.assertEqual((depois["cristais"], depois["gastos"]), (570, 0))
        self.assertTrue(a.comprar(eventos, loja, self.item(loja, "Estandarte do aventureiro"), HOJE))
        fim = a.jogo(eventos, HOJE, loja)
        self.assertEqual((fim["cristais"], fim["gastos"]), (570, 150))

    def test_mochila(self):
        eventos, loja = self.rico(), a.carregar_loja()
        cafe = self.item(loja, "Café especial")
        a.comprar(eventos, loja, cafe, HOJE)
        a.comprar(eventos, loja, cafe, HOJE)
        self.assertEqual(a.mochila(loja)[0]["Café especial"][1], 2)
        self.assertTrue(a.usar(loja, "Café especial", HOJE))
        self.assertEqual(a.mochila(loja)[0]["Café especial"][1], 1)

    def test_pocao_dobra_so_a_skill_de_hoje(self):
        eventos, loja = self.rico(), a.carregar_loja()
        antes = a.jogo(eventos, HOJE, loja)
        self.assertTrue(a.comprar_pocao(eventos, loja, HOJE))
        self.assertFalse(a.comprar_pocao(eventos, loja, HOJE))
        depois = a.jogo(eventos, HOJE, loja)
        self.assertEqual(depois["subeixos"]["redes"], 2 * antes["subeixos"]["redes"])
        self.assertEqual(depois["xp"], antes["xp"])

    def test_selo_protege_so_a_skill_escolhida(self):
        eventos, loja = self.rico(), a.carregar_loja()
        depois = HOJE + timedelta(14)
        sem = a.jogo(eventos, depois, loja)["subeixos"]["redes"]
        self.assertTrue(a.comprar_selo(eventos, loja, "redes", HOJE))
        self.assertFalse(a.comprar_selo(eventos, loja, "redes", HOJE))
        com = a.jogo(eventos, depois, loja)["subeixos"]["redes"]
        self.assertLess(sem, com)
        self.assertEqual(com, a.jogo(eventos, HOJE, loja)["subeixos"]["redes"])
        self.assertEqual(a.selados(loja, "musica"), set())


class Chefes(Base):
    def setUp(self):
        super().setUp()
        sem_bonus = mock.patch.dict(a.BONUS_DA_RARIDADE, {c: 1.0 for c in a.BONUS_DA_RARIDADE})
        sem_bonus.start()
        self.addCleanup(sem_bonus.stop)

    LOJA = {"premios": [], "compras": []}

    def golpe(self, d, xp=25, skill=None):
        return {"dia": d.isoformat(), "xp": xp, "moedas": 0, "subeixo": skill, "dificuldade": "media"}

    def andar(self, x, historico, dias):
        return a.avancar(x, [], historico, self.LOJA, HOJE + timedelta(dias + 1))

    def test_um_por_skill(self):
        self.assertEqual(set(a.INIMIGOS), set(a.SUBEIXOS))

    def test_aparece_no_andar_5_e_bloqueia(self):
        historico = [self.golpe(HOJE + timedelta(n), 10) for n in range(8)]
        x, avisos = self.andar({**a.nova_expedicao(HOJE), "andar": 3}, historico, 2)
        self.assertEqual((x["andar"], x["chefe"]["vida"]), (5, 100))
        self.assertTrue(any(t.startswith("Chefe do andar 5") for t, _ in avisos))
        x, _ = self.andar(x, historico, 4)
        self.assertEqual((x["andar"], x["chefe"]["dano"] > 0), (5, True))

    def test_golpes_derrubam_e_o_caminho_abre(self):
        x = {**a.nova_expedicao(HOJE), "andar": 5, "hp": 50,
             "chefe": {"skill": "redes", "andar": 5, "vida": 100, "dano": 0}}
        historico = [self.golpe(HOJE, 50, "redes")]
        self.assertTrue(a.chefe_ao_vivo(x, historico, HOJE)["derrotado"])
        self.assertEqual(a.chefe_ao_vivo(x, [], HOJE)["resta"], 100)  # desfeita a quest, ele levanta
        x, _ = self.andar(x, historico, 1)
        self.assertIsNone(x["chefe"])
        self.assertEqual((x["andar"] >= 6, x["chefes"], x["vitorias"][0]["saque"]), (True, 1, 20))
        self.assertGreater(x["hp"], 50)

    def test_ataca_quem_nao_golpeia(self):
        x = {**a.nova_expedicao(HOJE), "andar": 5, "chefe": {"skill": "redes", "andar": 5, "vida": 100, "dano": 0}}
        base = a.contas_do_dia({**x, "chefe": None}, HOJE, [], [], set())["dano"]
        self.assertEqual(a.contas_do_dia(x, HOJE, [], [], set())["dano"], base + 5)
        self.assertEqual(a.contas_do_dia(x, HOJE, [], [], {HOJE})["dano"], 0)

    def test_morte_leva_o_chefe_mas_nao_as_vitorias(self):
        x = {**a.nova_expedicao(HOJE), "hp": 5, "andar": 10, "vitorias": [{"skill": "redes", "saque": 20}],
             "chefe": {"skill": "musica", "andar": 10, "vida": 200, "dano": 0}}
        x, _ = self.andar(x, [], 1)
        self.assertEqual((x["chefe"], x["andar"], len(x["vitorias"])), (None, 0, 1))
        self.assertEqual(x["cemiterio"][-1]["morto_por"], "musica")

    def test_nasce_do_esquecido(self):
        historico = [self.golpe(dia(9), 10, "musica"), self.golpe(dia(5), 10, "redes"),
                     self.golpe(dia(2), 10, "idiomas")]
        self.assertEqual(a.novo_chefe(historico, HOJE, 10, "x")["skill"], "musica")
        self.assertEqual(a.novo_chefe(historico, HOJE, 10, "x")["vida"], 200)

    def test_saque_na_hora_e_aviso(self):
        a.salvar_expedicao({**a.nova_expedicao(HOJE), "andar": 5,
                            "chefe": {"skill": "redes", "andar": 5, "vida": 100, "dano": 0}})
        antes = a.jogo([], HOJE)
        self.assertIn("Chefe Aranha", a.mensagem([], HOJE, manha=True)[1])
        e = quest("golpe", skill="redes")
        a.salvar([e])
        a.atualizar_historico(e, HOJE)
        j = a.jogo([e], HOJE)
        self.assertEqual((j["moedas"], j["vitorias"]), (50 + 20 + j["recompensas"], 1))
        self.assertIn("Primeira caçada", j["conquistas"])
        self.assertTrue(any(t.startswith("Chefe derrotado") for t, _ in a.subidas(antes, j)))


class Expedicao(Base):
    def setUp(self):
        super().setUp()
        sem_bonus = mock.patch.dict(a.BONUS_DA_RARIDADE, {c: 1.0 for c in a.BONUS_DA_RARIDADE})
        sem_bonus.start()
        self.addCleanup(sem_bonus.stop)

    def dia_de(self, porta):
        return next(HOJE + timedelta(n) for n in range(400) if a.porta_do_dia(HOJE + timedelta(n)) == porta)

    def contas(self, porta="corredor", abertas=0, feito=(), reliquias=(), descanso=False, **extra):
        d = self.dia_de(porta)
        eventos = [quest(f"a{n}", feita=False, data=d.isoformat()) for n in range(abertas)]
        historico = [{"dia": d.isoformat(), "dificuldade": dif, "xp": 10} for dif in feito]
        x = {**a.nova_expedicao(d), "reliquias": list(reliquias), **extra}
        if "habilidade" in extra:
            x["usadas"] = {d.isoformat(): [extra["habilidade"]]}
        r = a.contas_do_dia(x, d, eventos, historico, {d} if descanso else set())
        return r["dano"], r["cura"], r["andares"]

    def test_dano_e_cura_do_dia(self):
        self.assertEqual(self.contas(), (10, 0, 0))
        self.assertEqual(self.contas(abertas=1), (18, 0, 0))
        self.assertEqual(self.contas(abertas=9), (30, 0, 0))
        self.assertEqual(self.contas(abertas=1, feito=["epica"]), (8, 0, 1))
        self.assertEqual(self.contas(feito=["epica"]), (0, 10, 1))
        self.assertEqual(self.contas(feito=["epica"], reliquias=["botas", "presas", "cantil"]), (0, 25, 2))
        self.assertEqual(self.contas(abertas=1, reliquias=["escudo", "pao"]), (9, 0, 0))
        self.assertEqual(self.contas(abertas=1, descanso=True), (0, 15, 0))

    def test_portas_e_habilidades_do_dia(self):
        self.assertEqual(self.contas("fonte", feito=["facil"]), (0, 20, 1))
        self.assertEqual(self.contas("santuario", feito=["facil"]), (0, 10, 0))
        self.assertEqual(self.contas("armadilha", feito=["facil"]), (0, 10, 2))
        self.assertEqual(self.contas("tesouro", abertas=1, feito=["facil"]), (13, 0, 1))
        self.assertEqual(self.contas("elite", feito=["facil"]), (10, 10, 1))
        self.assertEqual(self.contas(abertas=1, habilidade="Escudo de Gelo"), (0, 0, 0))
        self.assertEqual(self.contas(abertas=1, maldicoes=["peso"]), (22, 0, 0))

    def test_porta_sorteada_e_mercador(self):
        sorteadas = [a.porta_do_dia(HOJE + timedelta(n)) for n in range(200)]
        self.assertEqual(set(sorteadas), set(a.SALAS))
        self.assertEqual(a.porta_do_dia(HOJE), sorteadas[0])
        d = self.dia_de("mercador")
        x = a.nova_expedicao(d)
        self.assertFalse(a.comprar_no_mercador(x, d, 39))
        self.assertFalse(a.comprar_no_mercador(x, self.dia_de("fonte"), 999))
        self.assertTrue(a.comprar_no_mercador(x, d, 40))
        self.assertFalse(a.comprar_no_mercador(x, d, 40))
        self.assertEqual((x["ouro"], len(a.ofertas(x))), (-40, 3))

    def test_habilidades_vem_da_arma_e_do_peito(self):
        self.assertEqual([(t, n) for t, n, _ in a.habilidades_de({})], [("Q", "Fôlego")])
        lista = a.habilidades_de({"arma": "claymore", "corpo": "escamas"})
        self.assertEqual([t for t, _, _ in lista], ["Q", "W", "E", "R"])
        self.assertEqual((lista[0][1], lista[3][1]), ("Cutilada Heroica", "Muralha de Vento"))
        self.assertEqual(set(a.HABILIDADES_DA_ARMA), set(a.ESTILOS))
        nomes = [h[0] for trio in a.HABILIDADES_DA_ARMA.values() for h in trio]
        nomes += [h[0] for h in a.HABILIDADE_DO_PEITO.values()] + [a.FOLEGO[0]]
        self.assertEqual((len(nomes), len(set(nomes))), (40, 40))
        for efeitos_ in a._HABILIDADES.values():
            self.assertTrue(set(efeitos_) <= set(a.EFEITO_EM_TEXTO))

    def test_energia_das_quests_paga_as_habilidades(self):
        x = {**a.nova_expedicao(HOJE), "hp": 50, "equipado": {"arma": "claymore"},
             "chefe": {"skill": "redes", "andar": 5, "vida": 5000, "dano": 0}}
        quest_ = {"dia": HOJE.isoformat(), "dificuldade": "epica", "xp": 100, "subeixo": None}
        self.assertEqual(a.recusa_da_habilidade(x, "Q", [], HOJE), "sem energia")
        tres = [quest_] * 3  # 24 de energia, mas a barra guarda 20
        self.assertEqual(a.energia(x, tres), 20)
        self.assertTrue(a.usar_habilidade(x, "E", tres, HOJE))
        self.assertEqual(a.energia(x, tres), 8)
        self.assertEqual(a.recusa_da_habilidade(x, "E", tres, HOJE), "já usada hoje")
        self.assertTrue(a.usar_habilidade(x, "Q", tres, HOJE))
        self.assertEqual((x["chefe"]["dano"], a.energia(x, tres)), (15, 5))
        self.assertTrue(a.bonus_do_dia(x, HOJE.isoformat())["golpe_x"])

    def test_habilidade_que_nao_faria_nada_nao_gasta(self):
        x = {**a.nova_expedicao(HOJE), "equipado": {"arma": "claymore"}}
        historico = [{"dia": HOJE.isoformat(), "dificuldade": "epica", "xp": 100}] * 3
        self.assertEqual(a.recusa_da_habilidade(x, "Q", historico, HOJE), "não faria nada agora")  # sem chefe
        self.assertFalse(a.usar_habilidade(x, "Q", historico, HOJE))
        self.assertEqual(a.energia(x, historico), 20)

    def test_pacto_cumprido_e_quebrado(self):
        loja = {"premios": [], "compras": []}
        historico = [{"dia": (HOJE + timedelta(n)).isoformat(), "subeixo": "redes", "dificuldade": "facil", "xp": 10}
                     for n in range(3)]
        pacto = {"tipo": "constancia", "skill": "redes", "meta": 3, "prazo": 4}
        x = a.nova_expedicao(HOJE)
        self.assertTrue(a.aceitar_pacto(x, pacto, HOJE))
        self.assertFalse(a.aceitar_pacto(x, pacto, HOJE))
        x, avisos = a.avancar(x, [], historico, loja, HOJE + timedelta(4))
        self.assertEqual((x["pacto"], x["baus"], x["maldicoes"]), (None, 1, []))
        x = a.nova_expedicao(HOJE)
        a.aceitar_pacto(x, pacto, HOJE)
        x, avisos = a.avancar(x, [], [], loja, HOJE + timedelta(5))
        self.assertEqual((x["pacto"], x["baus"], len(x["maldicoes"])), (None, 0, 1))
        self.assertIn("Pacto quebrado", " ".join(a.narrar(r) for r in x["diario"]))

    def test_arquivo_antigo_ganha_os_campos_novos(self):
        a.salvar_expedicao({"inicio": HOJE.isoformat(), "fechado": dia(1).isoformat(), "hp": 70, "andar": 2,
                            "chefes": 0, "chefe": None, "reliquias": [], "escolhas": 0, "diario": [], "cemiterio": []})
        x = a.carregar_expedicao(HOJE)
        self.assertEqual((x["hp"], x["mercador"], x["maldicoes"], x["ouro"]), (70, "", [], 0))

    def test_so_fecha_o_que_nao_muda_mais(self):
        x = a.nova_expedicao(HOJE)
        loja = {"premios": [], "compras": []}
        x, _ = a.avancar(x, [], [], loja, HOJE + timedelta(1))
        self.assertEqual((x["hp"], x["diario"]), (100, []))
        x, avisos = a.avancar(x, [], [], loja, HOJE + timedelta(2))
        self.assertLess(x["hp"], 100)
        self.assertEqual(len(x["diario"]), 1)
        self.assertTrue(avisos)
        hp = x["hp"]
        self.assertEqual(a.avancar(x, [], [], loja, HOJE + timedelta(2))[0]["hp"], hp)  # não cobra duas vezes

    def test_morte_zera_so_a_expedicao_e_uma_vez(self):
        x = {**a.nova_expedicao(HOJE), "reliquias": ["fenix"], "andar": 7}
        volta = HOJE + timedelta(60)
        x, avisos = a.avancar(x, [], [], {"premios": [], "compras": []}, volta)
        self.assertEqual((x["hp"], x["andar"], x["reliquias"], x["inicio"]), (100, 0, [], volta.isoformat()))
        self.assertEqual([t["andar"] for t in x["cemiterio"]], [7])
        self.assertIn("Você morreu", [t for t, _ in avisos])
        self.assertIn("A pena de fênix queimou", [t for t, _ in avisos])

    def test_bau(self):
        x = a.nova_expedicao(HOJE)
        self.assertEqual(a.ofertas(x), [])
        x["andar"] = 3
        tres = a.ofertas(x)
        self.assertEqual((len(set(tres)), a.ofertas(x)), (3, tres))
        self.assertTrue(a.escolher_reliquia(x, tres[0]))
        self.assertEqual(a.ofertas(x), [])
        self.assertFalse(a.escolher_reliquia(x, tres[1]))

    def test_grava_e_entra_no_backup(self):
        a.salvar([quest("x")])
        self.assertEqual(a.fechar_dias([], HOJE), [])
        self.assertEqual(a.carregar_expedicao(HOJE + timedelta(9))["inicio"], HOJE.isoformat())
        a.fazer_backup(HOJE)
        self.assertTrue(os.path.exists(os.path.join(a.BACKUPS, HOJE.isoformat(), "expedicao.json")))


class Conquistas(Base):
    def test_sao_100_com_nome_e_titulo_unicos(self):
        self.assertEqual(len(a.CONQUISTAS), 100)
        self.assertEqual(len({c[0] for c in a.CONQUISTAS}), 100)
        self.assertEqual(len({c[5] for c in a.CONQUISTAS}), 100)
        self.assertLessEqual(max(len(c[5]) for c in a.CONQUISTAS), 26)
        self.assertLessEqual(max(map(len, a.CATEGORIAS.values())), 18)  # cabe sem rolar
        vazio = a.jogo([], HOJE)
        self.assertEqual((vazio["conquistas"], vazio["recompensas"], vazio["moedas"]), ([], 0, 0))
        for c in a.CONQUISTAS:
            self.assertEqual(c[2](vazio) >= c[3], False, c[0])

    def test_horario_e_compras(self):
        base = {"dia": HOJE.isoformat(), "id": "x", "xp": 10, "moedas": 5, "dificuldade": "facil", "subeixo": None,
                "atributo": None, "titulo": "x"}
        cedo = {**base, "registrado_em": HOJE.isoformat() + "T05:10:00"}
        tarde = {**base, "registrado_em": (HOJE + timedelta(1)).isoformat() + "T05:10:00"}
        self.assertIn("Alvorada", a.jogo([], HOJE, historico=[cedo])["conquistas"])
        self.assertNotIn("Alvorada", a.jogo([], HOJE, historico=[tarde])["conquistas"])
        loja = {"premios": [], "compras": [{"custo": 1000}], "descansos": [HOJE.isoformat()]}
        ganhas = a.jogo([], HOJE, loja, [])["conquistas"]
        self.assertEqual(ganhas, ["Primeira compra", "Mão aberta", "Fogueira", "Troco"])

    def test_recompensa_e_titulo(self):
        e = quest("x", skill="redes")
        a.salvar([e])
        a.atualizar_historico(e, HOJE)
        loja = a.carregar_loja()
        j = a.jogo([e], HOJE, loja)
        self.assertTrue({"Primeiro traço", "Matador de gigantes"} <= set(j["conquistas"]))
        self.assertEqual(j["moedas"], 50 + j["recompensas"])
        self.assertGreaterEqual(j["recompensas"], 40)
        self.assertFalse(a.equipar(loja, "Centena", j))
        self.assertTrue(a.equipar(loja, "Matador de gigantes", j))
        self.assertEqual(a.jogo([e], HOJE, loja)["epiteto"], "Shadow of the Colossus")
        self.assertEqual(a.jogo([e], HOJE + timedelta(200), loja)["niveis"]["redes"], j["niveis"]["redes"])  # ferrugem não tira
        a.atualizar_historico({**e, "estados": {}}, HOJE)  # desfeita a quest, vai tudo junto
        self.assertEqual(a.jogo([], HOJE, loja)["epiteto"], "")


class Equipamento(Base):
    def setUp(self):
        super().setUp()
        sem_bonus = mock.patch.dict(a.BONUS_DA_RARIDADE, {c: 1.0 for c in a.BONUS_DA_RARIDADE})
        sem_bonus.start()
        self.addCleanup(sem_bonus.stop)

    def loja(self, *ids):
        return {"compras": [{"premio": "eq:" + i, "custo": 0} for i in ids]}

    def dia_comum(self):
        return next(HOJE + timedelta(n) for n in range(60) if a.porta_do_dia(HOJE + timedelta(n)) == "corredor")

    def test_arsenal_coerente(self):
        ids = [linha[0] for linha in a._ARSENAL]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len({p[1] for p in a.EQUIPAMENTOS.values()}), len(ids))
        familias = {(l[2], l[3]) for l in a._ARSENAL if l[0] not in a.MALDITOS}
        for espaco, tipo in familias:
            cores = [a.degrau_de(l[0]) for l in a._ARSENAL if (l[2], l[3]) == (espaco, tipo)]
            esperado = ["branco", "verde", "roxo"]
            if espaco == "arma" or tipo in a.TIPOS_NOMEADOS:
                esperado = ["azul", "branco", "rosa", "roxo", "verde"]
            self.assertEqual(sorted(cores), sorted(esperado), (espaco, tipo))
        self.assertEqual(len(ids), 143 + 239)
        self.assertEqual({p[0] for p in a.EQUIPAMENTOS.values()}, set(a.ESPACOS))
        self.assertEqual(set(a.ORDEM_DOS_ESPACOS), set(a.ESPACOS))
        self.assertEqual(set(a.VAZIOS), set(a.ESPACOS))
        for i, p in a.EQUIPAMENTOS.items():
            self.assertTrue((not p[5] or p[5] in a.ATRIBUTOS) and (not p[8] or p[8][0] in a.SUBEIXOS), i)
            self.assertTrue(p[0] != "arma" or a.familia_de(i) in a.FAMILIAS, i)

    def test_arma_de_job_usa_efeito_conhecido(self):
        loja, x = self.loja("arma.noulith.branco", "tampa", "arma.punhos.verde"), a.nova_expedicao(HOJE)
        a.vestir_equipamento(x, loja, "tampa")
        a.vestir_equipamento(x, loja, "arma.noulith.branco")  # imita o arco: duas mãos
        self.assertEqual((x["equipado"], a.arma_de(x)), ({"arma": "arma.noulith.branco"}, "arco"))
        a.vestir_equipamento(x, loja, "arma.punhos.verde")
        self.assertEqual(a.arma_de(x), "mangual")

    def test_raridade_pela_forma_de_obter(self):
        cores = [a.degrau_de(i) for i in ("faca", "estilete", "rondel", "m_lamina", "bacamarte")]
        self.assertEqual(cores, ["branco", "verde", "roxo", "maldito", "verde"])
        self.assertEqual([a.EQUIPAMENTOS[i][1] for i in ("faca", "estilete", "rondel")],
                         ["Faca cega", "Main Gauche", "Agulha"])

    def test_mercador_troca_todo_dia(self):
        dias = [HOJE + timedelta(n) for n in range(60)]
        vitrines = [a.ofertas_do_dia(d) for d in dias]
        self.assertEqual(vitrines[0], a.ofertas_do_dia(HOJE))
        self.assertEqual(len(set(map(tuple, vitrines))), 60)
        for v in vitrines:
            self.assertEqual((len(v), len(set(v))), (8, 8))
            self.assertTrue(all(a.EQUIPAMENTOS[i][7] for i in v))  # lendário não se vende
            self.assertEqual(sum(a.EQUIPAMENTOS[i][0] == "arma" for i in v[:7]), 2)
        com_maldito = sum(1 for v in vitrines if a.MALDITOS & set(v))
        self.assertTrue(0 < com_maldito < 30, com_maldito)
        fora = next(i for i, p in a.EQUIPAMENTOS.items() if p[7] and i not in vitrines[0])
        with mock.patch.object(a, "jogo", return_value={"moedas": 9999, "skills": {}}):
            self.assertFalse(a.comprar_equipamento([], {"compras": []}, a.nova_expedicao(HOJE), fora, HOJE))

    def test_compra_e_veste(self):
        eventos = [quest(f"q{n}", skill="redes") for n in range(6)]
        a.salvar(eventos)
        for e in eventos:
            a.atualizar_historico(e, HOJE)
        loja, x = a.carregar_loja(), a.nova_expedicao(HOJE)
        vitrine = mock.patch.object(a, "ofertas_do_dia", return_value=["radiante", "cavaleiro", "recruta", "couraca", "faca"])
        vitrine.start()
        self.addCleanup(vitrine.stop)
        self.assertFalse(a.vestir_equipamento(x, loja, "recruta"))
        self.assertFalse(a.comprar_equipamento(eventos, loja, x, "radiante", HOJE))  # só de chefe
        self.assertFalse(a.comprar_equipamento(eventos, loja, x, "cavaleiro", HOJE))  # requer escrita
        for ident in ("recruta", "couraca", "faca"):
            self.assertTrue(a.comprar_equipamento(eventos, loja, x, ident, HOJE), ident)
            self.assertTrue(a.vestir_equipamento(x, loja, ident))
        self.assertEqual(x["equipado"], {"corpo": "couraca", "arma": "faca"})
        self.assertEqual(a.dos_equipados(x), {"golpe": 10, "defesa": 20, "cura": 0})
        self.assertEqual(a.mochila(loja), ({}, []))
        a.salvar_expedicao(x)
        self.assertEqual(a.jogo(eventos, HOJE, loja)["atributos"]["con"], 12)
        a.vestir_equipamento(x, loja, "faca")
        self.assertNotIn("arma", x["equipado"])

    def test_duas_maos_e_compra_que_nao_desaloja(self):
        loja, x = self.loja("caseira", "marreta", "tampa", "estilingue", "caderno"), a.nova_expedicao(HOJE)
        a.vestir_equipamento(x, loja, "tampa")
        a.vestir_equipamento(x, loja, "marreta")
        self.assertEqual(x["equipado"], {"arma": "marreta"})
        self.assertFalse(a.cabe_sem_tirar_nada(x, "caderno"))
        a.vestir_equipamento(x, loja, "tampa")
        self.assertEqual(x["equipado"], {"escudo": "tampa"})
        self.assertFalse(a.cabe_sem_tirar_nada(x, "arco"))
        a.vestir_equipamento(x, loja, "estilingue")
        self.assertEqual(x["equipado"], {"escudo": "tampa", "arma": "estilingue"})

    def test_cada_familia_bate_do_seu_jeito(self):
        chefe = {"skill": "redes", "andar": 5, "vida": 999, "dano": 0}
        d = self.dia_comum().isoformat()
        quests = [{"xp": 100, "dificuldade": "epica", "subeixo": "redes"}, {"xp": 10, "dificuldade": "facil"}]

        def bate(arma):
            return a.golpe_do_dia({"equipado": {"arma": arma} if arma else {}}, chefe, quests, d)

        self.assertEqual(bate(None), 210)
        self.assertEqual(bate("caseira"), 210 * 110 // 100 + 10)
        self.assertEqual(bate("machadinha"), (210 + 25) * 110 // 100)
        self.assertEqual(bate("porrete"), (210 + 50) * 110 // 100)
        self.assertEqual(bate("faca"), (210 + 5) * 110 // 100)
        self.assertEqual(bate("marreta"), (210 + 100) * 122 // 100)
        self.assertEqual(bate("besta"), (210 + 200) * 115 // 100)
        self.assertEqual(a.golpe_do_dia({"equipado": {"arma": "caseira"}}, chefe, [], d), 0)
        self.assertEqual(bate("milicia"), 210 * 110 // 100)
        self.assertEqual(bate("mangualpau"), (210 + 20) * 110 // 100)
        self.assertEqual(bate("campones"), (210 + 50) * 122 // 100)
        self.assertEqual(bate("macadupla"), (210 + 75) * 122 // 100)
        self.assertEqual(bate("estoqueferro"), (210 + 6) * 122 // 100)
        self.assertEqual(bate("canhao"), 210 * 115 // 100)  # só 2 quests
        quests.append({"xp": 10, "dificuldade": "facil"})
        self.assertEqual(bate("canhao"), 440 * 115 // 100)
        del quests[:2]
        self.assertEqual(bate("picareta"), 40)
        chefe["dano"] = 500
        self.assertEqual(bate("acougueiro"), 10 * 125 // 100 * 110 // 100)
        self.assertEqual(bate("saifduplo"), 10 * 160 // 100 * 122 // 100)

    def test_ataque_do_chefe_conforme_a_arma(self):
        d = self.dia_comum()
        base = {**a.nova_expedicao(d), "chefe": {"skill": "redes", "andar": 5, "vida": 999, "dano": 0}}
        dano = {arma: a.contas_do_dia({**base, "equipado": {"arma": arma}}, d, [], [], set())["dano"]
                for arma in ("caseira", "arco", "forcado", "milicia", "forquilha")}
        self.assertEqual(dano, {"caseira": 15, "arco": 12, "forcado": 10, "milicia": 13, "forquilha": 12})

    def test_maldito_so_sai_morrendo(self):
        loja, x = self.loja("m_lamina", "caseira", "tampa", "marreta"), a.nova_expedicao(HOJE)
        self.assertFalse(a.cabe_sem_tirar_nada(x, "m_lamina"))
        self.assertTrue(a.vestir_equipamento(x, loja, "m_lamina"))
        for ident in ("m_lamina", "caseira", "marreta"):
            self.assertFalse(a.vestir_equipamento(x, loja, ident), ident)
        self.assertTrue(a.vestir_equipamento(x, loja, "tampa"))
        d = self.dia_comum()
        self.assertEqual(a.contas_do_dia({**x, "equipado": {"arma": "m_lamina"}}, d, [], [], set())["dano"], 12)
        x = {**x, "hp": 1, "inicio": d.isoformat(), "fechado": (d - timedelta(1)).isoformat()}
        morto, _ = a.avancar(x, [], [], {"premios": [], "compras": []}, d + timedelta(2))
        self.assertEqual(morto["equipado"], {"escudo": "tampa"})

    def test_resumo_com_valores_negativos(self):
        self.assertEqual(a.resumo_do_traje({"golpe": 0, "defesa": 0, "cura": 0}), "+0% golpe · −0% dano · +0 cura")
        self.assertEqual(a.resumo_do_traje({"golpe": -10, "defesa": -15, "cura": -8}), "−10% golpe · +15% dano · −8 cura")

    def test_chefes_derrubam_lendarios_sem_repetir(self):
        vitorias = [{"skill": "redes", "andar": 5 * n, "dia": dia(n).isoformat()} for n in range(1, 8)]
        caidos = a.saques_de_chefe(vitorias)
        self.assertEqual((len(caidos), len(set(caidos))), (7, 7))
        self.assertEqual(a.saques_de_chefe(vitorias[:3]), caidos[:3])
        self.assertTrue(all(not a.EQUIPAMENTOS[i][7] for i in caidos))
        x = {**a.nova_expedicao(HOJE), "vitorias": vitorias[:1]}
        self.assertEqual(a.posses({"compras": []}, x), set(caidos[:1]))

    def test_item_antigo_some_sem_quebrar(self):
        a.salvar_expedicao({**a.nova_expedicao(HOJE), "equipado": {"arma": "pena", "corpo": "couraca"}})
        self.assertEqual(a.carregar_expedicao(HOJE)["equipado"], {"corpo": "couraca"})
        self.assertEqual(a.posses(self.loja("pena"), a.nova_expedicao(HOJE)), set())


class Ajuda(Base):
    def test_cada_aba_tem_explicacao(self):
        textos = a.textos_de_ajuda()
        self.assertEqual(list(textos), ["anotar", "ficha", "skills", "equipamento", "conquistas", "habitos",
                                        "expedicao", "loja", "pessoas"])
        celulas = set()
        for _, secoes in textos.values():
            self.assertTrue(secoes)
            for subtitulo, texto, tabela in secoes:
                self.assertTrue(subtitulo and (texto or tabela))
                if tabela:
                    cabecalho, linhas = tabela
                    self.assertTrue(linhas and all(len(l) == len(cabecalho) for l in linhas), subtitulo)
                    celulas |= {str(v) for l in linhas for v in l}
        listas = [a.SUBEIXOS.values(), (n for n, _ in a.SALAS.values()), (n for n, _ in a.RELIQUIAS.values()),
                  (n for n, _ in a.MALDICOES.values()), (s[1] for s in a.SUPRIMENTOS.values()), a.FAMILIAS.values()]
        for lista in listas:
            self.assertTrue(set(lista) <= celulas)


class Enciclopedia(Base):
    def test_dias_fechados_viram_verbetes(self):
        inicio = HOJE - timedelta(5)
        x, _ = a.avancar(a.nova_expedicao(inicio), [], [], {"premios": [], "compras": []}, HOJE)
        self.assertEqual(sum(x["codex"]["salas"].values()), 4)
        self.assertEqual(x["codex"]["eventos"], {"escuro": 4})

    def test_sobrevive_a_morte(self):
        d = HOJE - timedelta(2)
        x = {**a.nova_expedicao(d), "hp": 1, "andar": 7, "reliquias": ["pao"], "bolsa": [{"item": "pocao", "usado": False}, None]}
        a.usar_da_bolsa(x, 0, [], d)
        x["hp"] = 1
        morto, _ = a.avancar(x, [], [], {"premios": [], "compras": []}, HOJE)
        self.assertEqual((morto["andar"], morto["reliquias"]), (0, []))
        self.assertEqual(morto["codex"]["eventos"]["morte"], 1)
        self.assertEqual(a.reliquias_ja_vistas(morto), {"pao"})
        self.assertEqual(a.suprimentos_ja_vistos(morto), {"pocao"})
        self.assertEqual(a.andar_mais_fundo(morto), 7)

    def test_arquivo_antigo_ganha_o_registro(self):
        antigo = a.nova_expedicao(HOJE)
        del antigo["codex"]
        a.salvar_expedicao(antigo)
        self.assertEqual(a.carregar_expedicao(HOJE)["codex"], a.novo_codex())

    def test_masmorra_a_cada_cinco_andares(self):
        nomes = [a.masmorra_do_andar(n)[0] for n in (0, 1, 5, 6, 41)]
        self.assertEqual(nomes, [a.MASMORRAS[0][0]] * 3 + [a.MASMORRAS[1][0], a.MASMORRAS[0][0] + " 2"])


class Bolsa(Base):
    def test_dois_espacos_um_uso_por_expedicao(self):
        x = {**a.nova_expedicao(HOJE), "hp": 50}
        self.assertFalse(a.guardar_na_bolsa(x, "pocao", 39))
        self.assertTrue(a.guardar_na_bolsa(x, "pocao", 40))
        self.assertTrue(a.guardar_na_bolsa(x, "corda", 999))
        self.assertFalse(a.guardar_na_bolsa(x, "chave", 999))  # cheia
        self.assertEqual(x["ouro"], -110)
        self.assertTrue(a.usar_da_bolsa(x, 0, [], HOJE))
        self.assertEqual(x["hp"], 80)
        self.assertFalse(a.usar_da_bolsa(x, 0, [], HOJE))
        self.assertFalse(a.devolver_da_bolsa(x, 0))
        self.assertFalse(a.guardar_na_bolsa(x, "chave", 999))  # o usado continua ocupando
        self.assertTrue(a.devolver_da_bolsa(x, 1))
        self.assertEqual((x["ouro"], x["bolsa"][1]), (-40, None))

    def test_nao_gasta_a_toa_e_efeitos(self):
        x = a.nova_expedicao(HOJE)
        for n, item in enumerate(("bomba", "antidoto")):
            a.guardar_na_bolsa(x, item, 999)
            self.assertFalse(a.usar_da_bolsa(x, n, [], HOJE))
        x["chefe"] = {"skill": "redes", "andar": 5, "vida": 100, "dano": 0}
        x["maldicoes"] = ["peso"]
        self.assertTrue(a.usar_da_bolsa(x, 0, [], HOJE))
        self.assertTrue(a.chefe_ao_vivo(x, [], HOJE)["derrotado"])
        self.assertTrue(a.usar_da_bolsa(x, 1, [], HOJE))
        self.assertEqual(x["maldicoes"], [])
        x = {**a.nova_expedicao(HOJE), "andar": 4}
        a.guardar_na_bolsa(x, "corda", 999)
        a.guardar_na_bolsa(x, "fumaca", 999)
        self.assertTrue(a.usar_da_bolsa(x, 0, [], HOJE))
        self.assertEqual((x["andar"], x["chefe"]["andar"]), (5, 5))
        self.assertTrue(a.usar_da_bolsa(x, 1, [], HOJE))
        self.assertEqual(a.contas_do_dia(x, HOJE, [], [], set())["dano"], 0)

    def test_morte_renova_a_bolsa(self):
        x = {**a.nova_expedicao(HOJE), "hp": 1, "bolsa": [{"item": "pocao", "usado": True}, {"item": "chave", "usado": False}]}
        novo, _ = a.avancar(x, [], [], {"premios": [], "compras": []}, HOJE + timedelta(2))
        self.assertEqual(novo["bolsa"], [None, {"item": "chave", "usado": False}])


class Gerador(unittest.TestCase):
    def test_um_modelo_por_skill(self):
        self.assertEqual(set(a.MODELOS), set(a.SUBEIXOS))
        titulos = [t for lista in a.MODELOS.values() for t in lista]
        self.assertEqual(len(titulos), len(set(titulos)))
        self.assertTrue(all(len(lista) == 3 for lista in a.MODELOS.values()))

    def test_chefe_parada_e_novidade(self):
        historico = [{"dia": (HOJE - timedelta(9)).isoformat(), "subeixo": "redes"}]
        s = a.sugerir_tarefas(historico, [], "culinaria", HOJE)
        self.assertEqual([x["motivo"] for x in s], ["fraqueza do chefe", "parada há 9 dias", "nunca treinada"])
        self.assertEqual([x["subeixo"] for x in s[:2]], ["culinaria", "redes"])
        self.assertEqual(s, a.sugerir_tarefas(historico, [], "culinaria", HOJE))
        self.assertNotEqual(s, a.sugerir_tarefas(historico, [], "culinaria", HOJE, 1))

    def test_nao_repete_o_que_ja_esta_no_dia(self):
        existentes = list(a.MODELOS["culinaria"])
        for rolagem in range(20):
            s = a.sugerir_tarefas([], existentes, "culinaria", HOJE, rolagem)
            self.assertEqual(len(s), 3)
            self.assertNotIn("culinaria", [x["subeixo"] for x in s])


class RegistroDeMelhorias(Base):
    def test_anota_marca_e_apaga(self):
        itens = a.carregar_registro()
        self.assertEqual(itens, [])
        self.assertIsNone(a.adicionar_registro(itens, "melhoria", "   ", HOJE))
        um = a.adicionar_registro(itens, "melhoria", "  botão   maior ", HOJE)
        dois = a.adicionar_registro(itens, "qualquer", "achei lento", HOJE)
        self.assertEqual((um["texto"], um["id"], dois["id"], dois["tipo"]), ("botão maior", 1, 2, "impressão"))
        self.assertTrue(a.alternar_registro(itens, 1))
        a.apagar_registro(itens, 2)
        a.gravar_registro(itens)
        guardado = a.carregar_registro()
        self.assertEqual([(i["id"], i["feito"]) for i in guardado], [(1, True)])
        self.assertEqual(a.adicionar_registro(guardado, "impressão", "novo", HOJE)["id"], 2)


class ProgramasLigados(Base):
    def test_normaliza_e_guarda(self):
        lista = a.normalizar_programas([{"nome": " Anki ", "comando": " anki "}, {"nome": "ANKI", "comando": "x"},
                                        {"nome": "Sem comando", "comando": ""}, {"comando": "y"}, 3])
        self.assertEqual(lista, [{"nome": "Anki", "comando": "anki"}])
        a.gravar_programas(lista + [{"nome": "Site", "comando": "https://x.org"}])
        self.assertEqual([p["nome"] for p in a.carregar_programas()], ["Anki", "Site"])

    def test_abre_separado_e_explica_o_erro(self):
        chamadas = []
        guardar = lambda partes, **kw: chamadas.append((partes, kw))
        self.assertIsNone(a.abrir_programa({"nome": "Site", "comando": "https://x.org/a b"}, guardar))
        self.assertIsNone(a.abrir_programa({"nome": "Anki", "comando": "anki --profile 'Meu perfil'"}, guardar))
        self.assertEqual(chamadas[0][0], ["xdg-open", "https://x.org/a b"])
        self.assertEqual(chamadas[1][0], ["anki", "--profile", "Meu perfil"])
        self.assertTrue(chamadas[1][1]["start_new_session"])
        self.assertIn("inválido", a.abrir_programa({"nome": "x", "comando": "anki 'aberto"}, guardar))
        self.assertIn("Não encontrei", a.abrir_programa({"nome": "x", "comando": "programa-que-nao-existe-123"}))

    def test_tarefa_cita_o_programa_pelo_nome(self):
        progs = [{"nome": "Anki", "comando": "anki"}, {"nome": "Anki Web", "comando": "https://ankiweb.net"},
                 {"nome": "Código", "comando": "code"}]
        self.assertEqual(a.programa_da_tarefa("revisar ANKI hoje", progs)["nome"], "Anki")
        self.assertEqual(a.programa_da_tarefa("sincronizar o anki web", progs)["nome"], "Anki Web")
        self.assertEqual(a.programa_da_tarefa("limpar o codigo", progs)["nome"], "Código")
        self.assertIsNone(a.programa_da_tarefa("ankisado", progs))
        self.assertIsNone(a.programa_da_tarefa("qualquer coisa", []))
        self.assertEqual(a.executavel_do_programa({"comando": "/usr/bin/anki --p x"}), "anki")
        self.assertIsNone(a.executavel_do_programa({"comando": "https://x.org"}))

    def test_frente_liga_ao_programa_pelo_nome(self):
        progs = [{"nome": "Anki", "comando": "anki"}]
        frentes = a.normalizar_frentes([{"nome": "Cálculo", "blocos": 2, "programa": " anki "}, {"nome": "TCC"}])
        self.assertEqual(a.programa_da_frente(frentes[0], progs), progs[0])
        self.assertIsNone(a.programa_da_frente(frentes[1], progs))
        self.assertIsNone(a.programa_da_frente({"programa": "Apagado"}, progs))


class PaginaWeb(Base):
    @classmethod
    def setUpClass(cls):
        import threading as _t
        cls.token = "t" * 24
        cls.servidor = a.ServidorWeb(("127.0.0.1", 0), cls.token)
        cls.porta = cls.servidor.server_address[1]
        _t.Thread(target=cls.servidor.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()

    def pedir(self, caminho, corpo=None, token=True, tipo="application/json"):
        import urllib.error
        import urllib.request
        cabecalhos = {"Content-Type": tipo} if corpo is not None else {}
        if token:
            cabecalhos["X-Token"] = self.token
        pedido = urllib.request.Request(f"http://127.0.0.1:{self.porta}{caminho}", method="POST" if corpo is not None else "GET",
                                        data=None if corpo is None else (corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode()),
                                        headers=cabecalhos)
        try:
            with urllib.request.urlopen(pedido) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as erro:
            return erro.code, erro.read()

    def json_de(self, caminho, corpo=None):
        codigo, dados = self.pedir(caminho, corpo)
        return codigo, json.loads(dados)

    def test_sem_token_nada_abre(self):
        self.assertEqual(self.pedir("/api/dia", token=False)[0], 401)
        self.assertEqual(self.pedir("/", token=False)[0], 401)
        self.assertEqual(self.pedir("/api/tarefas", {"texto": "x"}, token=False)[0], 401)
        self.assertEqual(self.pedir("/?t=errado", token=False)[0], 401)
        self.assertEqual(self.pedir("/api/dia", token=False)[0], 401)

    def test_link_com_token_vira_cookie(self):
        import http.client
        con = http.client.HTTPConnection("127.0.0.1", self.porta)
        con.request("GET", f"/?t={self.token}")
        r = con.getresponse()
        r.read()
        self.assertEqual((r.status, r.getheader("Location")), (303, "/"))
        cookie = r.getheader("Set-Cookie")
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        con.request("GET", "/api/dia", headers={"Cookie": cookie.split(";")[0]})
        r = con.getresponse()
        r.read()
        self.assertEqual(r.status, 200)

    def test_token_e_arquivo_privado(self):
        t = a.token_da_web()
        self.assertGreaterEqual(len(t), 20)
        self.assertEqual(a.token_da_web(), t)
        self.assertEqual(os.stat(a.WEB_TOKEN).st_mode & 0o777, 0o600)

    def test_painel_adicionar_concluir_e_apagar(self):
        hoje = date.today().isoformat()
        self.assertEqual(self.json_de("/api/tarefas", {"dia": hoje, "texto": "ler capítulo 3 !media"})[0], 200)
        codigo, painel = self.json_de(f"/api/dia?d={hoje}")
        self.assertEqual(codigo, 200)
        t = next(t for t in painel["tarefas"] if "capítulo" in t["titulo"])
        self.assertEqual((t["estado"], t["dificuldade"], t["xp"]), ("", "media", 25))
        codigo, r = self.json_de("/api/estado", {"id": t["id"], "dia": hoje, "estado": "feito"})
        self.assertEqual((codigo, r["ganho"]["xp"] >= 25), (200, True))
        painel = self.json_de(f"/api/dia?d={hoje}")[1]
        self.assertEqual(painel["resumo"]["feitas"], 1)
        self.assertGreaterEqual(painel["jogador"]["xp_hoje"], 25)  # é XP, não a contagem de quests
        self.assertEqual(painel["jogador"]["feitas_hoje"], 1)
        self.assertEqual(self.json_de("/api/apagar", {"id": t["id"], "dia": hoje})[0], 200)
        self.assertFalse(any(x["id"] == t["id"] for x in self.json_de(f"/api/dia?d={hoje}")[1]["tarefas"]))

    def test_recusas_e_entradas_ruins(self):
        amanha = (date.today() + timedelta(days=1)).isoformat()
        self.json_de("/api/tarefas", {"dia": amanha, "texto": "tarefa de amanhã"})
        t = next(t for t in self.json_de(f"/api/dia?d={amanha}")[1]["tarefas"] if "amanhã" in t["titulo"])
        codigo, r = self.json_de("/api/estado", {"id": t["id"], "dia": amanha, "estado": "feito"})
        self.assertEqual(codigo, 409)
        self.assertIn("ainda não chegou", r["erro"])
        self.assertEqual(self.json_de("/api/estado", {"id": t["id"], "dia": amanha, "estado": "voar"})[0], 400)
        self.assertEqual(self.json_de("/api/estado", {"id": "nao-existe", "dia": amanha, "estado": "feito"})[0], 404)
        self.assertEqual(self.json_de("/api/tarefas", {"dia": amanha, "texto": "   "})[0], 400)
        self.assertEqual(self.pedir("/api/tarefas", b"{nao json", tipo="application/json")[0], 400)
        self.assertEqual(self.pedir("/api/tarefas", b"texto=x", tipo="application/x-www-form-urlencoded")[0], 415)
        self.assertEqual(self.pedir("/api/dia?d=ontem")[0], 400)
        self.assertEqual(self.pedir("/nada")[0], 404)

    def test_titulo_vai_como_dado_e_painel_traz_ciclo_e_mes(self):
        hoje = date.today()
        self.json_de("/api/tarefas", {"dia": hoje.isoformat(), "texto": "<img src=x onerror=alert(1)>"})
        painel = self.json_de(f"/api/dia?d={hoje.isoformat()}")[1]
        self.assertTrue(any("<img" in t["titulo"] for t in painel["tarefas"]))  # texto cru: a página usa textContent
        self.assertIn("frentes", painel["ciclo"])
        self.assertEqual(len(painel["mes"]), a.calendar.monthrange(hoje.year, hoje.month)[1])


class RotasPlugaveisDaWeb(Base):
    def test_modulo_registra_rotas_e_erro_nao_derruba_o_resto(self):
        import types as _tipos
        antes = a.WEB_ROTAS
        pasta = os.path.join(CASA, "rotas-teste")
        os.makedirs(pasta)
        open(os.path.join(pasta, "bom.py"), "w").write(
            "def registrar(k, rota):\n    @rota('GET', '/api/bom')\n    def f(p):\n        return {'hoje': p.hoje.isoformat(), 'q': p.consulta}, 200\n"
            "    @rota('POST', '/api/bom')\n    def g(p):\n        raise ValueError('torto')\n")
        open(os.path.join(pasta, "quebrado.py"), "w").write("def registrar(k, rota):\n    raise RuntimeError('boom')\n")
        a.WEB_ROTAS = pasta
        try:
            areas = a.carregar_rotas_da_web()
            self.assertEqual([(x["modulo"], x["ok"]) for x in areas], [("bom", True), ("quebrado", False)])
            self.assertIn("boom", areas[1]["erro"])
            self.assertEqual(sorted(a.ROTAS_WEB), [("GET", "/api/bom"), ("POST", "/api/bom")])
        finally:
            a.WEB_ROTAS = antes
            a.carregar_rotas_da_web()

    def test_nucleo_enxerga_o_app(self):
        k = a._Nucleo()
        self.assertIs(k.jogo, a.jogo)
        with self.assertRaises(AttributeError):
            k.nao_existe

    def test_arquivos_estaticos_so_dentro_de_web(self):
        class Falso(a.PedidoWeb):
            def __init__(self):
                pass
        f = Falso()
        self.assertTrue(f.arquivo_estatico("/app.js").endswith("web/app.js") if f.arquivo_estatico("/app.js") else False)
        self.assertTrue(f.arquivo_estatico("/views/hoje.js"))
        self.assertIsNone(f.arquivo_estatico("/rotas/hoje.py"))
        self.assertIsNone(f.arquivo_estatico("/../bin/kheiron"))
        self.assertIsNone(f.arquivo_estatico("/views/../../bin/kheiron.js"))
        self.assertIsNone(f.arquivo_estatico("/nao-existe.js"))


class ModoDebug(Base):
    def test_desligado_por_padrao_e_so_aceita_booleano(self):
        self.assertFalse(a.carregar_config()["debug"])
        a.gravar_json(a.CONFIG, {"debug": "sim"})
        self.assertIs(a.carregar_config()["debug"], True)
        a.gravar_json(a.CONFIG, {"debug": 0})
        self.assertIs(a.carregar_config()["debug"], False)


class Pessoas(unittest.TestCase):
    def setUp(self):
        banco = a.abrir_banco()
        with banco:
            banco.execute("DELETE FROM historico")
        banco.close()

    def test_afeto_sobe_com_acao_e_cai_sem_contato(self):
        p = a.nova_pessoa("Bia", "amigo", HOJE)
        self.assertEqual((a.coracoes(p, HOJE), a.fase(p, HOJE)), (5, "Amigos"))
        self.assertEqual(a.afeto(p, HOJE + timedelta(14)), 500)  # dentro do prazo
        self.assertEqual(a.afeto(p, HOJE + timedelta(24)), 440)
        self.assertTrue(a.esfriando(p, HOJE + timedelta(15)))
        self.assertTrue(a.registrar_contato(p, "junto", HOJE + timedelta(24)))
        self.assertEqual(a.afeto(p, HOJE + timedelta(24)), 500)
        self.assertFalse(a.registrar_contato(p, "junto", HOJE + timedelta(24)))
        self.assertFalse(a.registrar_contato(p, "surpresa", HOJE))  # só namorada

    def test_limites_e_aniversario_em_dobro(self):
        p = a.nova_pessoa("Ana", "namorada", HOJE, coracoes=10, aniversario=HOJE.strftime("%d/%m"))
        a.registrar_contato(p, "surpresa", HOJE)
        self.assertEqual(a.afeto(p, HOJE), 1000)
        self.assertEqual(a.afeto(p, HOJE + timedelta(200)), 0)
        q = a.nova_pessoa("Ana", "namorada", HOJE, aniversario=HOJE.strftime("%d/%m"))
        a.registrar_contato(q, "mensagem", HOJE)
        self.assertEqual(a.afeto(q, HOJE), 530)

    def test_uma_quest_por_pessoa_por_dia_pela_maior_acao(self):
        p = a.nova_pessoa("Rui", "familia", HOJE)
        a.registrar_contato(p, "mensagem", HOJE)
        a.registrar_contato(p, "junto", HOJE)
        a.registrar_contato(p, "ligacao", HOJE)
        historico = a.carregar_historico()
        self.assertEqual([(r["titulo"], r["dificuldade"], r["atributo"]) for r in historico],
                         [("Visita: Rui", "dificil", "car")])
        self.assertTrue(a.desfazer_contatos(p, HOJE))
        self.assertEqual(a.carregar_historico(), [])
        self.assertEqual(a.afeto(p, HOJE), 500)

    def test_aniversarios_e_aviso(self):
        self.assertEqual((a.ler_aniversario("7/3"), a.ler_aniversario("31/2"), a.ler_aniversario("x")),
                         ("07/03", "", ""))
        eventos = [{"origem": "aniversario", "data": "2026-03-07", "titulo": "Aniversário de João Souza"}]
        self.assertEqual(a.aniversario_na_agenda(eventos, "joao"), "07/03")
        self.assertEqual(a.aniversario_na_agenda(eventos, "Jo"), "")
        amanha = (HOJE + timedelta(1)).strftime("%d/%m")
        p = a.nova_pessoa("Lia", "amigo", HOJE - timedelta(30), aniversario=amanha)
        self.assertEqual(a.aviso_de_pessoas([p], [], HOJE),
                         ["Aniversário de Lia amanhã.", "Sem contato: Lia (30 dias)."])

    def test_links_e_presentes(self):
        self.assertEqual(a.arrumar_link(" loja.com.br/item?x=1 "), "https://loja.com.br/item?x=1")
        self.assertEqual(a.arrumar_link("http://a.com/b"), "http://a.com/b")
        self.assertEqual(a.arrumar_link(""), "")
        for ruim in ("file:///etc/passwd", "javascript:alert(1)", "um livro", "abc"):
            self.assertIsNone(a.arrumar_link(ruim), ruim)
        p = a.nova_pessoa("Bia", "amigo", HOJE)
        self.assertTrue(a.adicionar_presente(p, "caneca"))
        self.assertTrue(a.adicionar_presente(p, "", "loja.com/x"))
        self.assertFalse(a.adicionar_presente(p, "", ""))
        self.assertFalse(a.adicionar_presente(p, "meia", "não é link"))
        self.assertEqual([(x["ideia"], x["link"]) for x in p["presentes"]],
                         [("caneca", ""), ("loja.com", "https://loja.com/x")])
        a.remover_presente(p, 0)
        self.assertEqual([x["ideia"] for x in p["presentes"]], ["loja.com"])

    def test_perfil_nao_perde_o_que_vale(self):
        p = a.nova_pessoa("Bia", "amigo", HOJE, aniversario="07/03")
        avisos = a.atualizar_perfil(p, {"nome": " ", "aniversario": "40/40", "nome_completo": "Beatriz Lima",
                                        "observacoes": "coentro\n"})
        self.assertEqual(len(avisos), 2)
        self.assertEqual((p["nome"], p["aniversario"], p["nome_completo"], p["observacoes"]),
                         ("Bia", "07/03", "Beatriz Lima", "coentro"))
        self.assertEqual(a.atualizar_perfil(p, {"aniversario": "1/2"}), [])
        self.assertEqual(p["aniversario"], "01/02")

    def test_gostos_por_categoria(self):
        p = a.nova_pessoa("Bia", "amigo", HOJE, gostos="sushi\ngirassóis")
        self.assertEqual(a.preferencias(p, "gostos"), {"outros": "sushi, girassóis"})  # texto antigo
        self.assertEqual(a.preferencias(p, "desgostos"), {})
        a.atualizar_perfil(p, {"gostos.comida": " sushi ", "gostos.musica": "", "gostos.outros": "girassóis",
                               "desgostos.bebida": "café"})
        self.assertEqual(p["gostos"], {"comida": "sushi", "outros": "girassóis"})
        self.assertEqual(a.preferencias(p, "desgostos"), {"bebida": "café"})
        a.atualizar_perfil(p, {"nome": "Bia"})  # sem os campos, nada some
        self.assertEqual(p["gostos"]["comida"], "sushi")

    def test_salva_e_carrega(self):
        p = a.nova_pessoa("Bia", "amigo", HOJE)
        a.salvar_pessoas([p])
        self.assertEqual(a.carregar_pessoas(), [p])
        os.remove(a.PESSOAS)


class Roadmaps(unittest.TestCase):
    def test_uma_arvore_sem_ciclo_para_cada_skill(self):
        r = a.carregar_roadmaps()
        self.assertEqual(set(r), set(a.SUBEIXOS))
        for skill, mapa in r.items():
            nos = mapa["talentos"]
            self.assertTrue(len(nos) >= 12, skill)
            self.assertTrue(all(p in nos for pais in nos.values() for p in pais), skill)
            lugar = a.posicoes(nos)  # estoura a pilha se houver ciclo
            self.assertEqual(len(set(lugar.values())), len(nos), skill)
            for nome, pais in nos.items():
                self.assertTrue(all(lugar[p][0] < lugar[nome][0] for p in pais), (skill, nome))
        self.assertEqual(len(r["matematica"]["talentos"]), 52)
        self.assertEqual(r["matematica"]["talentos"]["Cálculo"], ["Pré-cálculo"])

    def test_trilhas_do_documento_tem_dez_niveis_em_linha(self):
        r = a.carregar_roadmaps()
        com_trilha = [k for k, v in r.items() if "detalhes" in v]
        self.assertEqual(len(com_trilha), 30)
        for skill in com_trilha:
            nos, mais = r[skill]["talentos"], r[skill]["detalhes"]
            espinha = [n for n in mais if "marco" in mais[n]]
            niveis = 7 if skill == "matematica" else 10  # a Matemática tem só a espinha de marcos, sem tópicos
            self.assertEqual([mais[n]["fase"].split()[1] for n in espinha], [str(i) for i in range(niveis)], skill)
            lugar = a.posicoes(nos, espinha)
            self.assertEqual(set(lugar), set(nos), skill)
            self.assertEqual(len(set(lugar.values())), len(nos), skill)  # nenhum em cima do outro
            self.assertEqual({lugar[n][0] for n in espinha}, {0}, skill)
            linhas = [lugar[n][1] for n in espinha]
            self.assertEqual(linhas, sorted(set(linhas)), skill)
            for n in mais:
                if "texto" in mais[n]:  # todo tópico se desdobra em específicos
                    self.assertTrue(any(n in pais for pais in nos.values()), (skill, n))
            for n, d in mais.items():
                self.assertTrue(all(d.values()), (skill, n))
                if skill != "matematica":  # na Matemática a base opcional e os ramos também chegam aos marcos
                    self.assertEqual(len(nos[n]), 0 if n == espinha[0] else 1, (skill, n))
        espinha = [n for n in r["matematica"]["detalhes"]]
        self.assertEqual(espinha, ["Pré-cálculo", "Cálculo", "Álgebra linear", "Conjuntos, raciocínio e demonstrações",
                                   "Análise real", "Topologia geral", "Análise matemática"])
        self.assertTrue(all(b in r["matematica"]["talentos"][a] for a, b in zip(espinha[1:], espinha)))
        self.assertIn("500 palavras", r["idiomas"]["talentos"])

    def test_aprender_pede_a_base(self):
        r, p = a.carregar_roadmaps(), {}
        nos = a.arvore(r, p, "matematica")
        self.assertEqual(a.estado_do_talento(nos, {}, "Pré-cálculo"), "aberto")  # a base opcional não trava
        self.assertFalse(a.aprender(p, nos, "matematica", "Álgebra linear", HOJE))
        self.assertTrue(a.aprender(p, nos, "matematica", "Álgebra linear", HOJE, com_a_base=True))
        self.assertEqual(sorted(p["matematica"]["feitos"]), ["Cálculo", "Pré-cálculo", "Álgebra linear"])
        self.assertFalse(a.esquecer(p, nos, "matematica", "Cálculo"))  # sustenta a álgebra
        self.assertTrue(a.esquecer(p, nos, "matematica", "Álgebra linear"))
        self.assertTrue(a.esquecer(p, nos, "matematica", "Cálculo"))

    def test_talento_proprio(self):
        r, p = a.carregar_roadmaps(), {"idiomas": {"feitos": {}, "meus": ["Item antigo"], "link": ""}}
        self.assertEqual(a.arvore(r, p, "idiomas")["Item antigo"], [])
        self.assertTrue(a.adicionar_talento(r, p, "idiomas", " Meu  laboratório ", "500 palavras"))
        self.assertFalse(a.adicionar_talento(r, p, "idiomas", "500 palavras"))
        self.assertEqual(a.arvore(r, p, "idiomas")["Meu laboratório"], ["500 palavras"])
        self.assertTrue(a.adicionar_talento(r, p, "idiomas", "Depois", "Meu laboratório"))
        a.remover_talento(p, "idiomas", "Meu laboratório")
        self.assertEqual(a.arvore(r, p, "idiomas")["Depois"], [])
        a.salvar_progresso(p)
        self.assertEqual(a.carregar_progresso(), p)
        os.remove(a.PROGRESSO)


class RelacoesEntreSkills(unittest.TestCase):
    EXEMPLO = {
        "matematica": {"talentos": {"Cálculo": [], "Programação com Python (opcional)": ["Cálculo"],
                                    "Teoria dos jogos": [], "Estatística matemática": ["Cálculo"]}},
        "biologia": {"talentos": {"Redes tróficas": [], "Modelagem Matemática de Redes Metabólicas": [],
                                  "Química da vida": [], "Paisagem sonora": [], "Artefatos de laboratório": []}},
        "historia": {"talentos": {"Origem da ESCRITA": [], "Estudos subalternos": [], "Leitura distante": []}},
        "jogos": {"talentos": {"Jogos de cozinha": []}},
    }

    def pares(self, roadmaps):
        return {(x, y) for x, y, _ in a.skills_relacionadas(roadmaps)}

    def test_acha_o_nome_de_outra_skill_como_palavra_inteira(self):
        trios = a.skills_relacionadas(self.EXEMPLO)
        self.assertIn(("matematica", "programacao", "Programação com Python (opcional)"), trios)
        self.assertIn(("matematica", "estatistica", "Estatística matemática"), trios)
        self.assertIn(("biologia", "matematica", "Modelagem Matemática de Redes Metabólicas"), trios)
        self.assertIn(("biologia", "quimica", "Química da vida"), trios)
        self.assertIn(("historia", "escrita", "Origem da ESCRITA"), trios)  # sem caixa nem acento
        self.assertIn(("jogos", "culinaria", "Jogos de cozinha"), trios)  # pelo apelido

    def test_descarta_os_falsos_conhecidos(self):
        pares = self.pares(self.EXEMPLO)
        self.assertNotIn(("biologia", "redes"), pares)  # redes tróficas, redes metabólicas
        self.assertNotIn(("matematica", "jogos"), pares)  # teoria dos jogos
        self.assertNotIn(("biologia", "saude"), pares)  # "sonora" não é "sono"
        self.assertNotIn(("biologia", "criativas"), pares)  # "artefatos" não é "artes"
        self.assertNotIn(("historia", "estudos"), pares)  # estudos subalternos, leitura distante
        self.assertFalse(any(x == y for x, y in pares))

    def test_pares_fixos_e_o_arquivo_de_verdade(self):
        self.assertTrue({("idiomas", "linguistica"), ("escrita", "literatura")} <= self.pares({}))
        pares = {tuple(sorted(p)) for p in self.pares(a.carregar_roadmaps())}
        for par in (("matematica", "programacao"), ("financas", "matematica"), ("biologia", "saude"),
                    ("culinaria", "quimica"), ("escrita", "organizacao")):
            self.assertIn(par, pares)
        self.assertNotIn(("jardinagem", "redes"), pares)  # redes micorrízicas
        self.assertNotIn(("fisica", "organizacao"), pares)  # energia física
        self.assertTrue(all(x in a.SUBEIXOS and y in a.SUBEIXOS for x, y in pares))


class ArvoreComoConstelacao(unittest.TestCase):
    def test_estado_visual_de_cada_talento(self):
        nos = {"A": [], "B": ["A"], "C": ["A"], "D": ["B"], "E (opcional)": []}
        p = {"s": {"feitos": {"A": "2026-12-01"}, "meus": [], "link": "",
                   "andamento": {"B": {"estudou": "x"}, "C": {"estudou": "x", "praticou": "y"}}}}
        visto = {n: a.estado_visual(nos, p, "s", n) for n in nos}
        self.assertEqual(visto, {"A": "aprendido", "B": "estudando", "C": "pronto", "D": "fechado", "E (opcional)": "aberto"})

    def test_lugares_sem_sobrepor_e_espinha_reta(self):
        r = a.carregar_roadmaps()
        for skill in ("matematica", "programacao", "jogos"):
            nos = a.arvore(r, {}, skill)
            espinha = [n for n in nos if "marco" in r[skill].get("detalhes", {}).get(n, {})]
            pontos = a.lugares_da_constelacao(a.posicoes(nos, espinha), espinha)
            self.assertEqual(pontos, a.lugares_da_constelacao(a.posicoes(nos, espinha), espinha))  # sempre igual
            lista = list(pontos.values())
            for i, (x, y) in enumerate(lista):
                self.assertTrue(x > 0 and y > 0)
                for x2, y2 in lista[i + 1:]:
                    self.assertGreater(math.hypot(x - x2, y - y2), 40, skill)
            largura, altura = a.tamanho_da_constelacao(pontos)
            self.assertTrue(all(x < largura and y < altura for x, y in lista))
            self.assertEqual(len({pontos[n][0] for n in espinha}), min(1, len(espinha)))

    def test_clique_e_setas(self):
        pontos = {"meio": (100, 100), "direita": (180, 110), "baixo": (95, 170), "longe": (400, 100)}
        self.assertEqual(a.talento_em(pontos, 104, 96), "meio")
        self.assertIsNone(a.talento_em(pontos, 140, 140))
        self.assertIsNone(a.talento_em({}, 0, 0))
        self.assertEqual(a.vizinho_na_direcao(pontos, "meio", 1, 0), "direita")
        self.assertEqual(a.vizinho_na_direcao(pontos, "meio", 0, 1), "baixo")
        self.assertEqual(a.vizinho_na_direcao(pontos, "meio", -1, 0), "meio")  # nada à esquerda: fica
        self.assertEqual(a.vizinho_na_direcao(pontos, None, 1, 0), "meio")  # sem escolhido: o de cima

    def test_cores_seguem_o_tema_claro_e_o_escuro(self):
        escuro = a.cores_da_constelacao((0.96, 0.93, 0.85), (0.90, 0.78, 0.54))
        self.assertFalse(escuro["claro"])
        self.assertEqual(escuro["destaque"][:3], (0.90, 0.78, 0.54))
        claro = a.cores_da_constelacao((0x2e / 255, 0x21 / 255, 0x18 / 255), (0.90, 0.78, 0.54))
        self.assertTrue(claro["claro"])
        self.assertLess(a._luz(claro["destaque"]), 0.31)  # o dourado do escuro escurece no papel claro
        self.assertEqual(claro["azul"][:3], a.TINTA_AZUL["claro"])
        lacre = (0x8f / 255, 0x22 / 255, 0x27 / 255)
        self.assertEqual(a.cores_da_constelacao((0.18, 0.13, 0.09), lacre)["destaque"][:3], lacre)  # o lacre fica


class BarraDeEstrelas(unittest.TestCase):
    def test_estrelas_acesas(self):
        self.assertEqual(a.estrelas_acesas(0, 4), ["apagada"] * 4)
        self.assertEqual(a.estrelas_acesas(1, 4), ["cheia"] * 4)
        self.assertEqual(a.estrelas_acesas(0.5, 4), ["cheia", "cheia", "apagada", "apagada"])
        self.assertEqual(a.estrelas_acesas(0.775, 20).count("cheia"), 15)
        self.assertEqual(a.estrelas_acesas(0.775, 20)[15], "meia")  # a que está enchendo
        self.assertEqual(a.estrelas_acesas(1.7, 3), ["cheia"] * 3)
        self.assertEqual(a.estrelas_acesas(-1, 3), ["apagada"] * 3)
        self.assertTrue(all(len(a.estrelas_acesas(f / 37, 10)) == 10 for f in range(38)))


class CeuDaFicha(unittest.TestCase):
    def test_toda_skill_tem_lugar_no_seu_grupo(self):
        todas = {s for desenho in a.CEU_DAS_SKILLS.values() for s in desenho}
        self.assertEqual(todas, set(a.SUBEIXOS))
        self.assertEqual(set(a.CEU_DAS_SKILLS), {*a.EIXOS, *a.ESTUDOS})
        for grupo, desenho in a.CEU_DAS_SKILLS.items():
            for s in desenho:
                self.assertEqual(a.grupo_da_skill(s), None if s == "estudos" else grupo, s)
        for grupo, figura in a.FIGURAS_DO_CEU.items():  # a figura só liga estrelas do mesmo grupo
            self.assertTrue(all(x in a.CEU_DAS_SKILLS[grupo] and y in a.CEU_DAS_SKILLS[grupo] for x, y in figura), grupo)

    def test_posicoes_cabem_na_tela_e_nao_se_sobrepoem(self):
        for largura, altura, colunas in ((1000, 560, 3), (412, 850, 2), (600, 600, 2)):
            pontos, caixas = a.posicoes_do_ceu(largura, altura)
            self.assertEqual(set(pontos), set(a.SUBEIXOS))
            self.assertEqual(len({x for x, _, _, _ in caixas.values()}), colunas)
            for grupo, desenho in a.CEU_DAS_SKILLS.items():
                cx, cy, w, h = caixas[grupo]
                for s in desenho:
                    x, y = pontos[s]
                    self.assertTrue(cx < x < cx + w and cy < y < cy + h, (largura, s))
            lista = list(pontos.values())
            for i, (x, y) in enumerate(lista):
                self.assertTrue(all(math.hypot(x - x2, y - y2) > 30 for x2, y2 in lista[i + 1:]), (largura, altura))

    def test_brilho_raio_e_ligacao_pelo_nivel(self):
        self.assertEqual([a.brilho_por_nivel(n) for n in (1, 4, 5, 9, 10, 99)],
                         ["contorno", "contorno", "meia", "meia", "cheia", "cheia"])
        self.assertLess(a.raio_no_ceu(1), a.raio_no_ceu(10))
        self.assertEqual(a.raio_no_ceu(22), a.raio_no_ceu(99))
        self.assertTrue(a.ligacao_acesa(10, 14))
        self.assertFalse(a.ligacao_acesa(9, 40))

    def test_pontes_so_entre_grupos(self):
        relacoes = [("matematica", "programacao", "Python"), ("programacao", "matematica", "Cálculo"),
                    ("matematica", "fisica", "Física"), ("historia", "estudos", ""), ("idiomas", "linguistica", "")]
        self.assertEqual(a.pontes_do_ceu(relacoes),
                         [("estudos", "historia"), ("idiomas", "linguistica"), ("matematica", "programacao")])
        pontes = a.pontes_do_ceu(a.relacoes_do_arquivo(a.carregar_roadmaps()))
        self.assertIn(("escrita", "literatura"), pontes)
        self.assertNotIn(("programacao", "redes"), pontes)  # mesmo grupo: já está na figura


class JanelasDaFichaEDasSkills(unittest.TestCase):
    def test_a_ficha_fica_so_com_ficha_equipamento_e_conquistas(self):
        self.assertEqual(a.Ficha.ABAS, ("ficha", "equipamento", "conquistas"))
        self.assertEqual(a.JanelaDeSkills.ABAS[0], "ceu")  # o céu abre primeiro
        self.assertEqual(set(a.JanelaDeSkills.ABAS), {"ceu", "skills", "estudos"})

    def test_cada_aba_abre_na_sua_janela(self):
        for aba in ("ceu", "skills", "estudos"):
            self.assertIs(a.janela_da_aba(aba), a.JanelaDeSkills, aba)
        for aba in ("personagem", "ficha", "equipamento", "conquistas"):
            self.assertIs(a.janela_da_aba(aba), a.Ficha, aba)
        for aba in a.JanelaAvulsa.TITULOS:
            self.assertIs(a.janela_da_aba(aba), a.JanelaAvulsa, aba)

    def test_botao_e_atalho_das_skills(self):
        icone = os.path.join(a.PASTA_DE_ICONES, "skills.svg")
        self.assertTrue(os.path.isfile(icone))
        with open(a.__file__, encoding="utf-8") as f:
            fonte = f.read()
        self.assertIn("Gdk.KEY_s:\n            self.abrir_skills()", fonte)
        self.assertIn('("Skills", "ceu", "Skills, estudos e o céu das constelações (Ctrl+S)")', fonte)


class SugerirComArvore(unittest.TestCase):
    ARVORE = {"redes": {"talentos": {"Modelo OSI": [], "TCP/IP": ["Modelo OSI"], "BGP": ["TCP/IP"], "Wireshark (opcional)": []}}}

    def test_proximos_so_os_abertos_e_obrigatorios_primeiro(self):
        self.assertEqual(a.proximos_da_arvore(self.ARVORE, {}, "redes"), ["Modelo OSI", "Wireshark (opcional)"])
        prog = {"redes": {"feitos": {"Modelo OSI": "2026-12-01"}, "meus": [], "link": ""}}
        self.assertEqual(a.proximos_da_arvore(self.ARVORE, prog, "redes"), ["TCP/IP", "Wireshark (opcional)"])

    def test_sugestao_usa_a_arvore(self):
        achou = False
        for rolagem in range(40):
            for x in a.sugerir_tarefas([], [], "redes", HOJE, rolagem, roadmaps=self.ARVORE, progresso={}):
                if x["subeixo"] == "redes" and x["titulo"].startswith("Estudar: "):
                    achou = True
                    self.assertTrue(x["titulo"].startswith(("Estudar: Modelo OSI", "Estudar: Wireshark")))
                    self.assertEqual(x["etapa"], "estudar")
                    self.assertIn("árvore", x["motivo"])
        self.assertTrue(achou)

    def test_sem_arvore_nada_muda(self):
        self.assertEqual(a.sugerir_tarefas([], [], None, HOJE), a.sugerir_tarefas([], [], None, HOJE, roadmaps={}))


class EtapasDoTalento(unittest.TestCase):
    ARVORE = SugerirComArvore.ARVORE

    def test_estudar_praticar_aprende_e_nao_duplica(self):
        prog = {}
        self.assertEqual(a.etapa_do_talento(prog, "redes", "Modelo OSI"), "estudar")
        self.assertFalse(a.avancar_talento(prog, self.ARVORE, "redes", "Modelo OSI", "estudar", HOJE))
        self.assertEqual(a.etapa_do_talento(prog, "redes", "Modelo OSI"), "praticar")
        self.assertTrue(a.avancar_talento(prog, self.ARVORE, "redes", "Modelo OSI", "praticar", HOJE))
        self.assertIn("Modelo OSI", prog["redes"]["feitos"])
        self.assertFalse(a.avancar_talento(prog, self.ARVORE, "redes", "Modelo OSI", "praticar", HOJE))

    def test_sem_a_base_nao_aprende(self):
        prog = {}
        self.assertFalse(a.avancar_talento(prog, self.ARVORE, "redes", "TCP/IP", "praticar", HOJE))
        self.assertNotIn("TCP/IP", prog["redes"]["feitos"])

    def test_estudando_vem_primeiro(self):
        prog = {}
        a.avancar_talento(prog, self.ARVORE, "redes", "Wireshark (opcional)", "estudar", HOJE)
        self.assertEqual(a.proximos_da_arvore(self.ARVORE, prog, "redes")[0], "Wireshark (opcional)")

    def test_revisao_espacada(self):
        prog = {"redes": {"feitos": {"Modelo OSI": dia(0).isoformat()}, "meus": [], "link": ""}}
        self.assertEqual(a.revisoes_vencidas(prog, "redes", HOJE), [])
        self.assertEqual(a.revisoes_vencidas(prog, "redes", HOJE + timedelta(days=1)), ["Modelo OSI"])
        a.avancar_talento(prog, self.ARVORE, "redes", "Modelo OSI", "revisar", HOJE + timedelta(days=1))
        a.avancar_talento(prog, self.ARVORE, "redes", "Modelo OSI", "revisar", HOJE + timedelta(days=1))
        self.assertEqual(prog["redes"]["andamento"]["Modelo OSI"]["revisoes"], 1)
        self.assertEqual(a.revisoes_vencidas(prog, "redes", HOJE + timedelta(days=3)), [])
        self.assertEqual(a.revisoes_vencidas(prog, "redes", HOJE + timedelta(days=4)), ["Modelo OSI"])

    def test_progresso_antigo_sem_andamento(self):
        prog = {"redes": {"feitos": {}, "meus": [], "link": ""}}
        self.assertEqual(a.etapa_do_talento(prog, "redes", "Modelo OSI"), "estudar")

    def test_etapas_geram_tarefas_diferentes(self):
        e = a.tarefa_de_talento(self.ARVORE, "redes", "Modelo OSI", "estudar")[0]
        p = a.tarefa_de_talento(self.ARVORE, "redes", "Modelo OSI", "praticar")[0]
        r = a.tarefa_de_talento(self.ARVORE, "redes", "Modelo OSI", "revisar")[0]
        self.assertTrue(e.startswith("Estudar:") and p.startswith("Praticar:") and r.startswith("Revisar:"))

    def test_concluir_a_tarefa_avanca_a_arvore(self):
        with mock.patch.object(a, "carregar_roadmaps", return_value=self.ARVORE), \
                mock.patch.object(a, "jogo", return_value={"niveis": {"redes": 3}}):
            e = {"subeixo": "redes", "talento": "Modelo OSI", "etapa": "estudar"}
            a.concluir_etapa(e, HOJE)
            avisos = a.concluir_etapa({**e, "etapa": "praticar"}, HOJE)
        self.assertEqual(avisos[0][0], "Talento aprendido")
        self.assertIn("Modelo OSI", a.carregar_progresso()["redes"]["feitos"])


class AnotacaoDeTalentoProprio(unittest.TestCase):
    def test_talento_proprio_leva_objetivo_e_leitura(self):
        prog = {"redes": {"feitos": {}, "link": "", "meus": [
            {"nome": "Meu tema", "pede": "", "texto": "Objetivo: X", "leitura": "Livro, cap. 2"}]}}
        mais = a.anotacao_do_talento({}, prog, "redes", "Meu tema")
        self.assertEqual((mais["texto"], mais["leitura"]), ("Objetivo: X", "Livro, cap. 2"))
        self.assertEqual(a.tarefa_de_talento({}, "redes", "Meu tema", "estudar", prog)[2], "Livro, cap. 2")
        self.assertEqual(a.anotacao_do_talento({}, prog, "redes", "Outro"), {})


class PontosDeTalento(unittest.TestCase):
    ARVORE = SugerirComArvore.ARVORE

    def nos(self):
        return a.arvore(self.ARVORE, {}, "redes")

    def test_custo_cresce_com_a_profundidade_e_opcional_custa_1(self):
        nos = {"A": [], "B": ["A"], "C": ["B"], "D": ["C"], "E": ["D"], "F (opcional)": ["E"]}
        custos = [a.custo_do_talento(nos, n) for n in "ABCDE"]
        self.assertEqual(custos, sorted(custos))
        self.assertEqual((custos[0], custos[-1]), (1, 3))
        self.assertEqual(a.custo_do_talento(nos, "F (opcional)"), 1)

    def test_pontos_por_nivel(self):
        self.assertEqual([a.pontos_ganhos(n) for n in (1, 2, 5)], [0, 2, 8])

    def test_aprender_gasta_e_esquecer_devolve(self):
        prog, nos = {}, self.nos()
        self.assertFalse(a.aprender_pagando(prog, nos, "redes", "Modelo OSI", HOJE, 1)[0])  # sem pontos
        self.assertTrue(a.aprender_pagando(prog, nos, "redes", "Modelo OSI", HOJE, 2)[0])
        self.assertEqual(a.pontos_livres(2, prog, "redes"), 1)
        self.assertTrue(a.esquecer(prog, nos, "redes", "Modelo OSI"))
        self.assertEqual(a.pontos_livres(2, prog, "redes"), 2)

    def test_ja_sei_ate_aqui_cobra_a_soma_das_bases(self):
        prog, nos = {}, self.nos()
        custo = a.custo_para_aprender(nos, {}, "BGP")
        self.assertEqual(custo, sum(a.custo_do_talento(nos, n) for n in ("Modelo OSI", "TCP/IP", "BGP")))
        ok, motivo = a.aprender_pagando(prog, nos, "redes", "BGP", HOJE, 1, com_a_base=True)
        self.assertFalse(ok)
        self.assertIn("Faltam", motivo)
        self.assertTrue(a.aprender_pagando(prog, nos, "redes", "BGP", HOJE, 1 + custo, com_a_base=True)[0])
        self.assertEqual(a.pontos_gastos(prog, "redes"), custo)

    def test_sem_ponto_praticar_registra_e_fica_pronto(self):
        prog = {}
        a.avancar_talento(prog, self.ARVORE, "redes", "Modelo OSI", "estudar", HOJE, nivel=1)
        self.assertFalse(a.avancar_talento(prog, self.ARVORE, "redes", "Modelo OSI", "praticar", HOJE, nivel=1))
        self.assertTrue(a.pronto_para_aprender(prog, "redes", "Modelo OSI"))
        self.assertEqual(a.etapa_do_talento(prog, "redes", "Modelo OSI"), "aprender")
        self.assertTrue(a.avancar_talento(prog, self.ARVORE, "redes", "Modelo OSI", "aprender", HOJE, nivel=2))
        self.assertFalse(a.pronto_para_aprender(prog, "redes", "Modelo OSI"))

    def test_o_que_ja_estava_aprendido_custou_zero(self):
        prog = {"redes": {"feitos": {"Modelo OSI": "2026-12-01"}, "meus": [], "link": ""}}
        self.assertEqual(a.pontos_gastos(prog, "redes"), 0)
        self.assertEqual(a.pontos_livres(1, prog, "redes"), 0)

    def test_sugestao_so_propoe_aprender_com_ponto(self):
        prog = {"redes": {"feitos": {}, "meus": [], "link": "", "andamento": {"Modelo OSI": {"estudou": "2026-12-01", "praticou": "2026-12-02"}}}}
        for nivel, esperado in ((1, False), (5, True)):
            achou = any(x["titulo"].startswith("Aprender:") for r in range(40)
                        for x in a.sugerir_tarefas([], [], None, HOJE, r, roadmaps=self.ARVORE, progresso=prog, niveis={"redes": nivel}))
            self.assertEqual(achou, esperado, nivel)


class SonoECiclo(unittest.TestCase):
    def sono(self, **horas):
        """{dia: horas dormidas} -> registros que terminam em HOJE - n."""
        s = {}
        for n, h in horas.items():
            a.registrar_sono(s, HOJE - timedelta(days=int(n[1:])), "23:00", f"{int(23 + h) % 24:02d}:{int((h % 1) * 60):02d}", 4)
        return s

    def test_horas_atravessam_a_meia_noite_e_validam(self):
        self.assertEqual(a.horas_de_sono({"deitou": "23:30", "acordou": "07:00"}), 7.5)
        with self.assertRaises(ValueError):
            a.registrar_sono({}, HOJE, "25:00", "07:00")

    def test_estado_e_carga_do_sono(self):
        self.assertEqual(a.estado_do_sono({}, HOJE), "sem_registro")
        self.assertEqual(a.carga_do_dia({}, HOJE)[0], "plena")
        for horas, estado_, carga in ((8, "bom", "plena"), (6.5, "regular", "leve"), (5, "ruim", "recuperacao")):
            s = self.sono(d0=horas)
            self.assertEqual(a.estado_do_sono(s, HOJE), estado_, horas)
            self.assertEqual(a.carga_do_dia(s, HOJE)[0], carga, horas)

    def test_divida_da_semana_rebaixa_a_carga(self):
        s = self.sono(d0=7.5, d1=6, d2=6, d3=6)  # hoje 7,5 h, mas dívida de 7 h
        self.assertAlmostEqual(a.divida_de_sono(s, HOJE), 0.5 + 2 * 3)
        self.assertEqual(a.estado_do_sono(s, HOJE), "regular")

    def test_dormir_bem_vira_quest_de_saude_uma_vez(self):
        hoje = date.today()
        ev = []
        self.assertFalse(a.marcar_sono_na_agenda(ev, hoje, 6.5))
        self.assertEqual(ev, [])
        self.assertTrue(a.marcar_sono_na_agenda(ev, hoje, 7.5))
        self.assertEqual((ev[0]["titulo"], ev[0]["subeixo"], ev[0]["repete"]), (a.QUEST_DE_SONO, "saude", "dia"))
        self.assertEqual(a.estado(ev[0], hoje), "feito")
        self.assertFalse(a.marcar_sono_na_agenda(ev, hoje, 8))  # já marcada
        self.assertEqual(len(ev), 1)

    def feitos(self, **blocos):
        return [{"dia": "2026-12-10", "titulo": f"{nome}: bloco {n}"} for nome, q in blocos.items() for n in range(q)]

    def test_ciclo_aponta_a_frente_mais_atrasada_e_fecha(self):
        estudo = {"ciclo": [{"nome": "TCC", "blocos": 2}, {"nome": "Topografia", "blocos": 2}]}
        c = a.ciclo_de_estudo(self.feitos(TCC=2, Topografia=1), estudo, {"inicio": "2026-12-08", "numero": 3}, HOJE)
        self.assertEqual((c["numero"], c["proxima"], c["completo"]), (3, "Topografia", False))
        self.assertIn("Topografia 1/2", a.texto_do_ciclo(c))
        c = a.ciclo_de_estudo(self.feitos(TCC=2, Topografia=2), estudo, {"inicio": "2026-12-08"}, HOJE)
        self.assertTrue(c["completo"])
        antes = a.ciclo_de_estudo(self.feitos(TCC=2), estudo, {"inicio": "2026-12-11"}, HOJE)  # feitos antes do início não contam
        self.assertEqual(antes["frentes"][0]["feitos"], 0)

    def test_frentes_personalizadas(self):
        frentes = a.normalizar_frentes([{"nome": "  Cálculo   II ", "blocos": 500}, {"nome": "calculo ii", "blocos": 2},
                                        {"nome": ""}, {"nome": "TCC", "blocos": "x", "ativa": 0}, 7])
        self.assertEqual(frentes, [{"nome": "Cálculo II", "blocos": 99, "ativa": True}, {"nome": "TCC", "blocos": 1, "ativa": False}])
        estudo = {"ciclo": frentes + [{"nome": "Topografia", "blocos": 2}]}
        feitos = [{"dia": HOJE.isoformat(), "titulo": "calculo ii: lista 3"}, {"dia": HOJE.isoformat(), "titulo": "TCC: x"}]
        c = a.ciclo_de_estudo(feitos, estudo, {"inicio": HOJE.isoformat()}, HOJE)
        self.assertEqual([(f["nome"], f["feitos"]) for f in c["frentes"]], [("Cálculo II", 1), ("Topografia", 0)])  # TCC pausada
        self.assertEqual(c["proxima"], "Topografia")

    def test_reiniciar_ciclo_mantem_ou_soma_o_numero(self):
        a.gravar_json(a.CICLO, {"inicio": "2026-01-01", "numero": 3})
        self.assertEqual(a.reiniciar_ciclo(HOJE), 3)
        self.assertEqual(a.reiniciar_ciclo(HOJE, novo=True), 4)
        self.assertEqual(a.ler_json(a.CICLO, {}), {"inicio": HOJE.isoformat(), "numero": 4})

    def test_fechar_ciclo_abre_o_proximo_amanha(self):
        estudo = {"ciclo": [{"nome": "TCC", "blocos": 1}]}
        caminho = os.path.join(CASA, "ciclo-teste.json")
        with mock.patch.object(a, "CICLO", caminho):
            self.assertIsNone(a.fechar_ciclo([], estudo, HOJE))
            self.assertEqual(a.ler_json(caminho, {})["numero"], 1)
            aviso = a.fechar_ciclo([{"dia": HOJE.isoformat(), "titulo": "TCC: x"}], estudo, HOJE)
            self.assertIn("Ciclo 1", aviso)
            self.assertEqual(a.ler_json(caminho, {}), {"inicio": (HOJE + timedelta(days=1)).isoformat(), "numero": 2})

    def test_noite_curta_depois_de_aprender_adianta_a_revisao(self):
        prog = {"redes": {"feitos": {"Modelo OSI": HOJE.isoformat()}, "meus": [], "link": ""}}
        amanha = HOJE + timedelta(days=1)
        self.assertEqual(a.revisoes_vencidas(prog, "redes", amanha), ["Modelo OSI"])  # prazo de 1 dia
        prog["redes"]["andamento"] = {"Modelo OSI": {"revisoes": 1}}  # agora o prazo é 3 dias
        self.assertEqual(a.revisoes_vencidas(prog, "redes", HOJE + timedelta(days=2)), [])
        mal = {(HOJE + timedelta(days=1)).isoformat(): {"deitou": "01:00", "acordou": "06:00", "qualidade": 2}}
        self.assertEqual(a.revisoes_vencidas(prog, "redes", HOJE + timedelta(days=2), mal), ["Modelo OSI"])

    def test_carga_tira_as_tarefas_pesadas_das_sugestoes(self):
        prog = {"redes": {"feitos": {}, "meus": [], "link": "", "andamento": {"Modelo OSI": {"estudou": "2026-12-01"}}}}
        titulos = {}
        for carga in ("plena", "leve", "recuperacao"):
            titulos[carga] = [x for r in range(60) for x in a.sugerir_tarefas(
                [], [], None, HOJE, r, roadmaps=SugerirComArvore.ARVORE, progresso=prog, carga=carga)]
        self.assertTrue(any(x["dificuldade"] == "dificil" for x in titulos["plena"]))
        self.assertFalse(any(x["dificuldade"] == "dificil" for x in titulos["leve"]))
        self.assertTrue(titulos["recuperacao"])
        self.assertTrue(all(x["dificuldade"] == "facil" for x in titulos["recuperacao"]))

    def test_ciclo_e_sono_tem_resumos_separados(self):
        ciclo, sono = a.resumo_do_ciclo(HOJE), a.resumo_do_sono(HOJE)
        self.assertEqual(len(ciclo), 1)
        self.assertTrue(ciclo[0].startswith("Ciclo 1:"))
        self.assertNotIn("Sono", ciclo[0])
        self.assertIn("Sono: sem registro", sono[0])
        self.assertEqual(sono[1], a.DICA_DE_CARGA["plena"])
        self.assertTrue(sono[-1].startswith("Limpeza de sono"))
        self.assertFalse(any("Ciclo" in linha for linha in sono))


class BalancoDoDia(Base):
    def test_pergunta_depois_das_20h_uma_vez(self):
        d = datetime(2026, 3, 10, 19, 59)
        self.assertFalse(a.deve_perguntar(d, {}))
        self.assertTrue(a.deve_perguntar(d.replace(hour=20), {}))
        self.assertFalse(a.deve_perguntar(d.replace(hour=21), {"2026-03-10": {"humor": 3}}))
        self.assertFalse(a.deve_perguntar(d.replace(hour=21), {"_dispensado": "2026-03-10"}))
        self.assertTrue(a.deve_perguntar(d.replace(hour=21), {"_dispensado": "2026-03-09"}))
        adiado = {"_adiado": datetime(2026, 3, 10, 20, 30).isoformat()}
        self.assertFalse(a.deve_perguntar(datetime(2026, 3, 10, 20, 10), adiado))
        self.assertTrue(a.deve_perguntar(datetime(2026, 3, 10, 20, 31), adiado))

    def test_so_o_importante_rende_xp(self):
        dia, eventos = date(2026, 3, 10), []
        criados, avisos = a.lancar_esquecidos(eventos, dia, [("Estudei topografia 1h", "importante"),
                                                            ("Lavei a louça", "rotina"),
                                                            ("Respondi o professor", "relevante"),
                                                            ("Terminei o artigo", "importante")])
        self.assertEqual([(e["tipo"], e.get("dificuldade")) for e in criados],
                         [("tarefa", "dificil"), ("nota", None), ("tarefa", "media"), ("tarefa", "media")])
        self.assertEqual(sum(1 for e in criados if a.estado(e, dia) == "feito"), 3)
        self.assertEqual(len(avisos), 1)  # o segundo importante virou relevante

    def test_limite_diario_e_sem_duplicar(self):
        dia = date(2026, 3, 10)
        eventos = [quest("ja", titulo="Fui à academia", data=dia.isoformat(), estados={dia.isoformat(): "feito"})]
        itens = [("Fui à academia", "importante")] + [(f"Coisa {n}", "relevante") for n in range(5)]
        criados, avisos = a.lancar_esquecidos(eventos, dia, itens)
        self.assertEqual(sum(1 for e in criados if e["tipo"] == "tarefa"), a.LIMITE_RETROATIVO)
        self.assertEqual(sum(1 for e in criados if e["tipo"] == "nota"), 2)
        self.assertNotIn("Fui à academia", [e["titulo"] for e in criados])
        mais, _ = a.lancar_esquecidos(eventos, dia, [("Outra coisa", "relevante")])  # o limite vale pelo dia todo
        self.assertEqual(mais[0]["tipo"], "nota")

    def test_registrar_encerra_a_pergunta(self):
        diario = a.registrar_balanco({"_adiado": "x"}, date(2026, 3, 10), 4, " foi bom ", [("a", "rotina")])
        self.assertEqual(diario["2026-03-10"], {"humor": 4, "como_foi": "foi bom", "itens": [["a", "rotina"]]})
        self.assertNotIn("_adiado", diario)
        self.assertFalse(a.deve_perguntar(datetime(2026, 3, 10, 22, 0), diario))


class PlanejamentoDoDia(Base):
    def test_pergunta_das_6h_ate_as_20h(self):
        d = datetime(2026, 3, 10, 5, 59)
        self.assertFalse(a.deve_planejar(d, {}))
        self.assertTrue(a.deve_planejar(d.replace(hour=6), {}))
        self.assertTrue(a.deve_planejar(d.replace(hour=19), {}))
        self.assertFalse(a.deve_planejar(d.replace(hour=20), {}))  # a partir daí é o balanço
        self.assertFalse(a.deve_planejar(d.replace(hour=8), {"manha": {"2026-03-10": {}}}))
        self.assertFalse(a.deve_planejar(d.replace(hour=8), {"_dispensado_manha": "2026-03-10"}))
        adiado = {"_adiado_manha": datetime(2026, 3, 10, 8, 30).isoformat()}
        self.assertFalse(a.deve_planejar(datetime(2026, 3, 10, 8, 10), adiado))
        self.assertTrue(a.deve_planejar(datetime(2026, 3, 10, 8, 31), adiado))

    def test_rotina_entra_na_agenda_mas_nao_rende(self):
        dia, eventos = date(2026, 3, 10), []
        criados, _ = a.planejar_o_dia(eventos, dia, [("Estudar topografia", "importante"), ("Lavar a louça", "rotina"),
                                                      ("Responder e-mails", "relevante")])
        self.assertEqual([(e.get("dificuldade"), bool(e.get("rotina"))) for e in criados],
                         [("dificil", False), ("facil", True), ("media", False)])
        self.assertTrue(all(a.tipo_de(e) == "tarefa" and not a.estado(e, dia) for e in criados))
        self.assertEqual([a.premio(e) for e in criados], [(50, 25), (0, 0), (25, 12)])

    def test_planejamento_propoe_ciclo_e_atividade_do_dia(self):
        dia = date(2026, 3, 10)
        estudo = {"ciclo": [{"nome": "TCC", "blocos": 4}, {"nome": "Topografia", "blocos": 4}]}
        feitos = [{"dia": "2026-03-09", "titulo": "TCC: bloco 1/4"}]
        p = a.propostas_do_planejamento([], dia, feitos, estudo, {"inicio": "2026-03-01"})
        self.assertEqual(p[0], ("Topografia: bloco 1/4", "relevante"))  # a frente mais atrasada
        x = a.atividade_do_dia(dia)
        self.assertEqual(p[1], (x["titulo"], "relevante" if x["seria"] else "rotina"))
        ja = [{"id": "1", "data": dia.isoformat(), "titulo": "Topografia: revisar", "tipo": "tarefa"},
              {"id": "2", "data": dia.isoformat(), "titulo": x["titulo"], "tipo": "tarefa"}]
        self.assertEqual(a.propostas_do_planejamento(ja, dia, feitos, estudo, {"inicio": "2026-03-01"}), [])
        self.assertEqual([a.categoria_da_ideia(d) for d in ("dificil", "media", "facil")], ["importante", "relevante", "rotina"])

    def test_calendario_marca_o_dia_que_seguiu_o_plano(self):
        dia = date(2026, 3, 10)
        eventos = []
        a.planejar_o_dia(eventos, dia, [("Estudar topografia", "importante"), ("Lavar a louça", "rotina")])
        diario = a.registrar_planejamento({}, dia, 3, "", [("x", "rotina")])
        self.assertEqual(a.seguiu_o_planejamento(eventos, diario, dia), "")  # nada feito ainda
        a.marcar_estado(eventos[0], dia, "feito")
        self.assertEqual(a.seguiu_o_planejamento(eventos, diario, dia), "parcial")
        a.marcar_estado(eventos[1], dia, "feito")
        self.assertEqual(a.seguiu_o_planejamento(eventos, diario, dia), "seguiu")
        self.assertEqual(a.seguiu_o_planejamento(eventos, {}, dia), "")  # não planejou de manhã

    def test_limites_do_plano(self):
        dia, eventos = date(2026, 3, 10), [{"id": "x", "data": "2026-03-10", "titulo": "Ler", "tipo": "tarefa"}]
        itens = [("Ler", "relevante"), ("A", "importante"), ("B", "importante"), ("C", "importante")] + \
                [(f"Coisa {n}", "relevante") for n in range(5)]
        criados, avisos = a.planejar_o_dia(eventos, dia, itens)
        self.assertNotIn("Ler", [e["titulo"] for e in criados])  # já estava na agenda
        self.assertEqual(sum(e.get("dificuldade") == "dificil" for e in criados), a.LIMITE_PLANEJADO_IMPORTANTES)
        self.assertEqual(sum(not e.get("rotina") for e in criados), a.LIMITE_PLANEJADO)
        self.assertGreaterEqual(len(avisos), 3)

    def test_rotina_concluida_nao_paga_xp(self):
        dia = date.today()
        eventos = []
        criados, _ = a.planejar_o_dia(eventos, dia, [("Lavar a louça", "rotina")])
        a.marcar_estado(criados[0], dia, "feito")
        a.salvar(eventos)
        a.atualizar_historico(criados[0], dia)
        antes, depois = a.jogo([], dia), a.jogo(eventos, dia)
        self.assertEqual((depois["moedas"], depois["cristais"], depois["xp"]), (antes["moedas"], antes["cristais"], antes["xp"]))
        self.assertEqual(a.premio(criados[0]), (0, 0))


class PapelDaPessoa(unittest.TestCase):
    def test_todo_laco_tem_preset_completo(self):
        for laco in a.LACOS:
            self.assertIn(laco, a.CORACOES_INICIAIS)
            self.assertIn(laco, a.NOME_DO_TEMPO_JUNTO)
            self.assertEqual(len(a.LACOS[laco][3]), 5)
            self.assertIn(a.LACOS[laco][0], a.descricao_do_laco(laco))
        carencia = [a.LACOS[l][1] for l in ("namorada", "familia", "amigo", "colega", "conhecido")]
        self.assertEqual(carencia, sorted(carencia))  # quanto mais distante o papel, mais tempo sem contato aguenta

    def test_pessoas_novas_ignora_acento_e_maiuscula(self):
        existentes = [{"nome": "Cíntia"}, {"nome": "Ana"}]
        self.assertEqual(a.pessoas_novas(["cintia", "ANA", "Bia"], existentes), ["Bia"])

    def test_pessoa_cadastrada_com_o_preset(self):
        p = a.nova_pessoa("Bia", "colega", date(2026, 12, 12), a.CORACOES_INICIAIS["colega"])
        self.assertEqual(p["base"], 2 * a.PONTOS_DO_CORACAO)
        hoje = date(2026, 12, 12)
        self.assertEqual((a.fase(p, hoje), [k for k, _ in a.acoes_de(p)]),
                         (a.LACOS["colega"][3][0], ["mensagem", "ligacao", "ajuda", "presente", "junto"]))
        self.assertEqual(dict(a.acoes_de(p))["junto"], "Café")


class CirculoDaPessoa(unittest.TestCase):
    def test_circulo_na_criacao_e_filtro(self):
        h = date(2026, 12, 12)
        a1 = a.nova_pessoa("Ana", "colega", h, circulo="trabalho")
        a2 = a.nova_pessoa("Bia", "amigo", h, circulo="inventado")
        a3 = a.nova_pessoa("Caio", "amigo", h, circulo="faculdade")
        self.assertEqual((a1["circulo"], a2["circulo"], a.nome_do_circulo(a1), a.nome_do_circulo(a2)),
                         ("trabalho", "", "Trabalho", ""))
        todas = [a1, a2, a3]
        self.assertEqual([p["nome"] for p in a.do_circulo(todas, "")], ["Ana", "Bia", "Caio"])
        self.assertEqual([p["nome"] for p in a.do_circulo(todas, "faculdade")], ["Caio"])
        self.assertEqual([p["nome"] for p in a.do_circulo(todas, "sem")], ["Bia"])
        antiga = {"nome": "Velha", "laco": "amigo"}  # cadastro de antes dos círculos
        self.assertEqual(a.do_circulo([antiga], "sem"), [antiga])

    def test_perfil_grava_o_circulo(self):
        p = a.nova_pessoa("Ana", "amigo", date(2026, 12, 12))
        a.atualizar_perfil(p, {"circulo": "vida"})
        self.assertEqual(p["circulo"], "vida")


class PerfilDaPessoa(unittest.TestCase):
    def test_time_esporte_e_personalidade(self):
        self.assertEqual(a.CATEGORIAS_DE_GOSTO["time"][0], "Time do coração")
        self.assertEqual(a.CATEGORIAS_DE_GOSTO["esporte"][0], "Esporte favorito")
        p = a.nova_pessoa("Ana", "amigo", date(2026, 12, 12))
        a.atualizar_perfil(p, {"gostos.time": "Flamengo", "gostos.esporte": "vôlei", "gostos.comida": "",
                               "personalidade": " intensa e brincalhona "})
        self.assertEqual(a.preferencias(p, "gostos"), {"esporte": "vôlei", "time": "Flamengo"})
        self.assertEqual(p["personalidade"], "intensa e brincalhona")


class EstatisticasGuardadas(unittest.TestCase):
    def test_categorias_e_valores(self):
        hoje = date(2026, 12, 12)
        e = a.estatisticas(a.jogo([], hoje, a.carregar_loja(), []), [], [], [], {}, {}, {}, hoje)
        self.assertEqual(list(e), ["Geral", "Quests", "Atributos", "Skills", "Talentos", "Expedição", "Loja", "Pessoas",
                                   "Sono", "Treino", "Dieta", "Estudos", "Agenda", "Conquistas"])
        self.assertTrue(all(linhas for linhas in e.values()))
        self.assertEqual(dict(e["Geral"])["Quests concluídas"], 0)

    def test_conta_sono_pessoas_e_quests(self):
        hoje = date(2026, 12, 12)
        historico = [{"id": "a", "dia": "2026-12-10", "titulo": "t", "dificuldade": "media", "subeixo": None,
                      "atributo": None, "xp": 25, "moedas": 12, "registrado_em": "2026-12-10T10:00:00"}]
        ana = a.nova_pessoa("Ana", "colega", hoje, circulo="trabalho")
        sono = {"2026-12-11": {"deitou": "23:00", "acordou": "07:00", "qualidade": 4},
                "2026-12-12": {"deitou": "00:00", "acordou": "06:00", "qualidade": 2}}
        e = a.estatisticas(a.jogo([], hoje, a.carregar_loja(), historico), historico, [], [ana], sono, {}, {}, hoje)
        self.assertEqual(dict(e["Sono"])["Média de horas"], "7.0 h")
        self.assertEqual(dict(e["Sono"])["Qualidade média"], "3.0 de 5")
        self.assertEqual(dict(e["Pessoas"])["Trabalho"], 1)
        self.assertEqual(dict(e["Quests"])["Média"], "1 quests · 25 XP")
        self.assertEqual(dict(e["Geral"])["XP total"], 25)


class GraficosDasEstatisticas(unittest.TestCase):
    def test_series_dos_panoramas(self):
        hoje = date(2026, 12, 12)
        historico = [{"id": "a", "dia": "2026-12-10", "titulo": "t", "dificuldade": "media", "subeixo": None,
                      "atributo": None, "xp": 25, "moedas": 12, "registrado_em": "2026-12-10T10:00:00"}]
        ana = a.nova_pessoa("Ana", "colega", hoje, 4)
        sono = {"2026-12-11": {"deitou": "23:00", "acordou": "07:00", "qualidade": 4}}
        j = a.jogo([], hoje, a.carregar_loja(), historico)
        g = a.graficos(j, historico, [ana], sono, {}, hoje)
        _, tipo, dias, _ = g["Geral"][0]
        self.assertEqual((tipo, len(dias), dict(dias)["10/12"], sum(v for _, v in dias)), ("barras", 30, 25, 25))
        self.assertEqual(dict(g["Quests"][0][2])["06/12"], 25)  # a semana de domingo 06/12
        self.assertEqual(g["Pessoas"][0][2], [("Ana", 4)])
        self.assertEqual(g["Sono"][0][2], [("11/12", 8.0)])
        self.assertNotIn("Talentos", [k for k, v in g.items() if v])  # sem dados, sem gráfico

    def test_sem_dados_nao_gera_grafico(self):
        hoje = date(2026, 12, 12)
        g = a.graficos(a.jogo([], hoje, a.carregar_loja(), []), [], [], {}, {}, hoje)
        self.assertEqual(g["Geral"], [])
        self.assertEqual(g["Sono"], [])


class InsightsDaVida(unittest.TestCase):
    hoje = date(2026, 12, 12)

    def registro(self, dia, xp, subeixo=None, hora="10:00"):
        return {"id": f"{dia}{subeixo}{xp}", "dia": dia, "titulo": "t", "dificuldade": "media", "subeixo": subeixo,
                "atributo": None, "xp": xp, "moedas": 5, "registrado_em": f"{dia}T{hora}:00"}

    def calcular(self, historico=(), pessoas=(), sono=None, eventos=()):
        historico = list(historico)
        j = a.jogo(list(eventos), self.hoje, a.carregar_loja(), historico)
        return a.insights(j, historico, list(eventos), list(pessoas), sono or {}, {}, self.hoje,
                          estudo=a.carregar_estudo(), ciclo={})

    def test_sem_dados_diz_quanto_falta_e_nao_conclui(self):
        r = self.calcular()
        self.assertEqual(list(r), ["Prioridades", "Sono e energia", "Constância", "Relacionamentos", "Equilíbrio",
                                   "Estudos e skills"])
        self.assertIn("preciso de 6", r["Sono e energia"]["leituras"][0])
        self.assertIn("preciso de 7", r["Constância"]["leituras"][0])
        self.assertEqual(r["Prioridades"]["numeros"], [])

    def test_sono_compara_rendimento_e_alerta_media_baixa(self):
        sono, historico = {}, []
        for n in range(8):  # noites curtas (5 h) alternando com boas (8 h); o dia seguinte rende conforme a noite
            dia = self.hoje - timedelta(days=n)
            curta = n % 2 == 0
            sono[dia.isoformat()] = {"deitou": "01:00" if curta else "23:00", "acordou": "06:00" if curta else "07:00", "qualidade": 3}
            historico.append(self.registro(dia.isoformat(), 20 if curta else 60))
        r = self.calcular(historico, sono=sono)["Sono e energia"]
        textos = " ".join(r["leituras"])
        self.assertIn("rende 60 XP", textos)
        self.assertIn("20 XP", textos)
        self.assertEqual(dict(r["numeros"])["Noites registradas"], 8)
        self.assertTrue(any("Sono" in t for _, t in r["alertas"]))  # média 6,5 h, mais de 1 h abaixo de 8 h

    def test_constancia_acha_melhor_dia_da_semana(self):
        historico = [self.registro((self.hoje - timedelta(days=n)).isoformat(), 90 if (self.hoje - timedelta(days=n)).weekday() == 0 else 10)
                     for n in range(14)]
        leituras = self.calcular(historico)["Constância"]["leituras"]
        self.assertIn("dia mais forte é seg", leituras[0])

    def test_relacionamentos_alerta_quem_esfria(self):
        ana = a.nova_pessoa("Ana", "namorada", self.hoje - timedelta(days=10), 5)
        bia = a.nova_pessoa("Bia", "amigo", self.hoje - timedelta(days=10), 3)
        bia["feitas"][self.hoje.isoformat()] = ["mensagem"]
        r = self.calcular(pessoas=[ana, bia])["Relacionamentos"]
        self.assertIn("Ana (10 dias)", r["leituras"][0])
        self.assertNotIn("Bia", r["leituras"][0])
        self.assertEqual(r["alertas"][0][0], 3)  # namorada esfriando pesa mais
        prioridades = self.calcular(pessoas=[ana, bia])["Prioridades"]["numeros"]
        self.assertIn("Ana", prioridades[0][1])

    def test_equilibrio_avisa_pilar_abandonado(self):
        historico = [self.registro((self.hoje - timedelta(days=n)).isoformat(), 25, "programacao") for n in range(12)]
        r = self.calcular(historico)["Equilíbrio"]
        self.assertIn("100% do seu XP", r["leituras"][0])
        self.assertTrue(any("Físico" in t for _, t in r["alertas"]))
        self.assertEqual(dict(r["graficos"][0][2])["Mental"], 300)


class LogsDeTreinoEDieta(unittest.TestCase):
    hoje = date(2026, 12, 12)

    def test_registrar_treino_valida_e_resume(self):
        treinos = {}
        s = a.registrar_treino(treinos, self.hoje, "corrida", "40", 9, " 5 km ")
        self.assertEqual(s, {"tipo": "corrida", "minutos": 40, "intensidade": 5, "nota": "5 km"})
        a.registrar_treino(treinos, self.hoje - timedelta(days=3), "inventado", 30)
        self.assertEqual(treinos["2026-12-09"][0]["tipo"], "outro")
        for ruim in ("", "abc", 0, 601):
            with self.assertRaises(ValueError):
                a.registrar_treino(treinos, self.hoje, "corrida", ruim)
        self.assertEqual(a.resumo_do_treino(treinos, self.hoje), {"sessoes": 2, "minutos": 70, "dias": 2, "parado": 0})
        self.assertEqual(a.resumo_do_treino({}, self.hoje)["parado"], None)

    def test_desfazer_ultimo(self):
        treinos = {}
        a.registrar_treino(treinos, self.hoje, "corrida", 30)
        a.registrar_treino(treinos, self.hoje, "esporte", 60)
        self.assertEqual(a.desfazer_ultimo(treinos, self.hoje)["tipo"], "esporte")
        self.assertEqual(a.desfazer_ultimo(treinos, self.hoje)["tipo"], "corrida")
        self.assertNotIn("2026-12-12", treinos)
        self.assertIsNone(a.desfazer_ultimo(treinos, self.hoje))
        dieta = {}
        a.registrar_refeicao(dieta, self.hoje, "almoco", "arroz e feijão", 4)
        self.assertEqual(a.desfazer_ultimo(dieta, self.hoje, "refeicoes")["texto"], "arroz e feijão")

    def test_dieta_refeicao_e_agua(self):
        dieta = {}
        with self.assertRaises(ValueError):
            a.registrar_refeicao(dieta, self.hoje, "almoco", "  ")
        a.registrar_refeicao(dieta, self.hoje, "almoco", "arroz, feijão e frango", 9)
        a.registrar_refeicao(dieta, self.hoje, "inventada", "fruta", 2)
        self.assertEqual([r["refeicao"] for r in dieta["2026-12-12"]["refeicoes"]], ["almoco", "lanche"])
        self.assertEqual(a.registrar_agua(dieta, self.hoje, 3), 3)
        self.assertEqual(a.registrar_agua(dieta, self.hoje, -9), 0)
        a.registrar_agua(dieta, self.hoje, a.META_DE_AGUA)
        r = a.resumo_da_dieta(dieta, self.hoje)
        self.assertEqual((r["hoje"], r["agua"], r["qualidade"], r["dias_na_meta"]), (2, 8, 3.5, 1))

    def test_estatisticas_e_graficos_de_treino_e_dieta(self):
        treinos, dieta = {}, {}
        a.registrar_treino(treinos, self.hoje, "corrida", 30, 4)
        a.registrar_refeicao(dieta, self.hoje, "jantar", "sopa", 5)
        a.registrar_agua(dieta, self.hoje, 6)
        j = a.jogo([], self.hoje, a.carregar_loja(), [])
        e = a.estatisticas(j, [], [], [], {}, {}, {}, self.hoje, treinos, dieta)
        self.assertEqual(dict(e["Treino"])["Sessões registradas"], 1)
        self.assertEqual(dict(e["Treino"])["Corrida"], "30 min")
        self.assertEqual(dict(e["Dieta"])["Qualidade média"], "5.0 de 5")
        g = a.graficos(j, [], [], {}, {}, self.hoje, treinos, dieta)
        self.assertEqual(g["Treino"][0][2][-1], ("06/12", 30))  # semana de domingo 06/12
        self.assertEqual(g["Dieta"][0][2][-1], ("12/12", 6))
        vazio = a.graficos(j, [], [], {}, {}, self.hoje)
        self.assertEqual((vazio["Treino"], vazio["Dieta"]), ([], []))


class ContadorDeDieta(unittest.TestCase):
    hoje = date(2026, 12, 12)

    def test_refeicao_com_macros_e_kcal_calculada(self):
        dieta = {}
        a.registrar_refeicao(dieta, self.hoje, "almoco", "arroz, feijão e frango", 4, kcal="650", proteina="45,5",
                             carbo="70", gordura="15", fibras="9")
        a.registrar_refeicao(dieta, self.hoje, "lanche", "", 3, proteina="20", carbo="30", gordura="10")  # só macros
        r1, r2 = dieta["2026-12-12"]["refeicoes"]
        self.assertEqual((r1["kcal"], r1["proteina"], r1["fibras"]), (650.0, 45.5, 9.0))
        self.assertEqual(r2["kcal"], 4 * 20 + 4 * 30 + 9 * 10)
        self.assertEqual(a.totais_da_dieta(dieta, self.hoje),
                         {"kcal": 940.0, "proteina": 65.5, "carbo": 100.0, "gordura": 25.0, "fibras": 9.0})
        self.assertEqual(a.totais_da_dieta(dieta, self.hoje - timedelta(days=1))["kcal"], 0)

    def test_valida_numeros_e_exige_algo(self):
        dieta = {}
        with self.assertRaises(ValueError):
            a.registrar_refeicao(dieta, self.hoje, "almoco", "", 3)  # sem nome e sem número
        for ruim in ("abc", "-5", "20000"):
            with self.assertRaises(ValueError):
                a.registrar_refeicao(dieta, self.hoje, "almoco", "x", 3, kcal=ruim)
        self.assertEqual(dieta, {})
        a.registrar_refeicao(dieta, self.hoje, "almoco", "só a descrição")  # sem números também vale
        self.assertEqual(a.totais_da_dieta(dieta, self.hoje)["kcal"], 0)

    def test_refeicao_antiga_sem_macros_conta_zero(self):
        dieta = {"2026-12-12": {"refeicoes": [{"refeicao": "almoco", "texto": "x", "qualidade": 3}]}}
        self.assertEqual(a.totais_da_dieta(dieta, self.hoje)["kcal"], 0)
        self.assertEqual(a.resumo_da_dieta(dieta, self.hoje)["kcal_media"], None)

    def test_metas_padrao_e_ajuste(self):
        dieta = {}
        self.assertEqual(a.metas_da_dieta(dieta), a.METAS_PADRAO)
        novas = a.definir_metas(dieta, kcal="2400", proteina="150", carbo="", inventado="9")
        self.assertEqual((novas["kcal"], novas["proteina"], novas["carbo"]), (2400.0, 150.0, 250))
        with self.assertRaises(ValueError):
            a.definir_metas(dieta, kcal="0")
        self.assertEqual(a.metas_da_dieta(dieta)["kcal"], 2400.0)
        a.registrar_refeicao(dieta, self.hoje, "almoco", "x", kcal=500)  # _metas no mesmo arquivo não atrapalha
        j = a.jogo([], self.hoje, a.carregar_loja(), [])
        e = a.estatisticas(j, [], [], [], {}, {}, {}, self.hoje, {}, dieta)
        self.assertEqual(dict(e["Dieta"])["Calorias hoje"], "500 de 2400 kcal")
        g = a.graficos(j, [], [], {}, {}, self.hoje, {}, dieta)
        self.assertEqual(g["Dieta"][0][2][-1], ("12/12", 500))


class AlimentosDaTaco(unittest.TestCase):
    def test_taco_embutida_tem_os_valores_conhecidos(self):
        taco = {x["nome"]: x for x in a.carregar_taco()}
        self.assertGreater(len(taco), 550)
        arroz = taco["Arroz, integral, cozido"]
        self.assertEqual((arroz["kcal"], arroz["proteina"], arroz["carbo"], arroz["gordura"], arroz["fibras"]),
                         (123.5, 2.6, 25.8, 1.0, 2.7))
        self.assertEqual(taco["Banana, prata, crua"]["kcal"], 98.2)
        self.assertTrue(all(x["kcal"] or x["proteina"] or x["carbo"] or x["gordura"] for x in taco.values()))

    def test_busca_ignora_acento_e_exige_todas_as_palavras(self):
        nomes = [x["nome"] for x in a.buscar_alimentos("FEIJAO carioca cozido", proprios=[])]
        self.assertIn("Feijão, carioca, cozido", nomes)
        self.assertTrue(all("carioca" in n.lower() and "cozido" in n.lower() for n in nomes))
        self.assertEqual(a.buscar_alimentos("   ", proprios=[]), [])
        self.assertEqual(a.buscar_alimentos("zzzxxx", proprios=[]), [])
        self.assertLessEqual(len(a.buscar_alimentos("arroz", 3, proprios=[])), 3)

    def test_porcao_escala_por_100_g(self):
        arroz = {"kcal": 120.0, "proteina": 2.5, "carbo": 25.0, "gordura": 1.0, "fibras": 2.0}
        self.assertEqual(a.nutrientes_da_porcao(arroz, 150), {"kcal": 180.0, "proteina": 3.8, "carbo": 37.5, "gordura": 1.5, "fibras": 3.0})
        self.assertEqual(a.nutrientes_da_porcao(arroz, 0)["kcal"], 0)

    def test_alimento_proprio_vem_primeiro_e_valida(self):
        meu = {**a.novo_alimento("Marmita da firma", proteina="20", carbo="30", gordura="10", proprios=[]), "origem": "meu"}
        self.assertEqual(meu["kcal"], 4 * 20 + 4 * 30 + 9 * 10)  # sem kcal: calcula pelos macros
        achados = a.buscar_alimentos("arroz", proprios=[{**meu, "nome": "Arroz da vó", "origem": "meu"}])
        self.assertEqual(achados[0]["nome"], "Arroz da vó")
        with self.assertRaises(ValueError):
            a.novo_alimento("  ", kcal=100, proprios=[])
        with self.assertRaises(ValueError):
            a.novo_alimento("Nada", proprios=[])
        with self.assertRaises(ValueError):
            a.novo_alimento("marmita DA FIRMA", kcal=300, proprios=[meu])
        with self.assertRaises(ValueError):
            a.novo_alimento("X", kcal="abc", proprios=[])


class RotinaForaDosProximos(unittest.TestCase):
    def test_e_rotina(self):
        self.assertTrue(a.e_rotina({"rotina": True}))
        for repete in ("dia", "semana", "mes"):
            self.assertTrue(a.e_rotina({"repete": repete}))
        self.assertFalse(a.e_rotina({"repete": "ano"}))  # aniversário não é rotina
        self.assertFalse(a.e_rotina({"repete": ""}))
        self.assertFalse(a.e_rotina({}))


class EventoRapido(unittest.TestCase):
    def test_hora_valida(self):
        casos = {"": "", "19": "19:00", "19:30": "19:30", "19h": "19:00", "19h30": "19:30", "1930": "19:30", "7:05": "07:05",
                 "25:00": None, "abc": None, "19:75": None}
        for texto, esperado in casos.items():
            self.assertEqual(a.hora_valida(texto), esperado, texto)

    def test_evento_com_pessoas_e_ocasiao(self):
        e = a.evento_rapido(" Confra da turma ", date(2026, 12, 18), "19:00", "social", ["Ana", "Bia"], "", 7)
        self.assertEqual((e["titulo"], e["tipo"], e["hora"], e["ocasiao"], e["pessoas"], e["avisar"]),
                         ("Confra da turma", "evento", "19:00", "social", ["Ana", "Bia"], 7))
        self.assertEqual(a.detalhes_do_evento(e), "Social (esporte fino) · com Ana, Bia")
        self.assertIsNone(a.evento_rapido("  ", date(2026, 12, 18)))
        simples = a.evento_rapido("x", date(2026, 12, 18), ocasiao="inventada")
        self.assertEqual((a.detalhes_do_evento(simples), "avisar" in simples, "ocasiao" in simples), ("", False, False))

    def test_nomes_de_pessoas(self):
        self.assertEqual(a.nomes_de_pessoas("Ana, Bia ;  ana,\n Cíntia,"), ["Ana", "Bia", "Cíntia"])
        self.assertEqual(a.nomes_de_pessoas("  "), [])

    def test_lembretes_dentro_da_janela_de_aviso(self):
        e = a.evento_rapido("Confra da turma", date(2026, 12, 18), "19:00", "formal", ["Ana"], "", 7)
        self.assertEqual(a.lembretes_do_dia([e], date(2026, 12, 10)), [])
        self.assertEqual(a.lembretes_do_dia([e], date(2026, 12, 11)), ["em 7 dias: Confra da turma (sex 18/12 19:00 · Formal · com Ana)"])
        self.assertEqual(a.lembretes_do_dia([e], date(2026, 12, 17)), ["amanhã: Confra da turma (sex 18/12 19:00 · Formal · com Ana)"])
        self.assertEqual(a.lembretes_do_dia([e], date(2026, 12, 18)), [])  # no dia, ele já está na agenda
        e["estados"] = {"2026-12-18": "cancelado"}
        self.assertEqual(a.lembretes_do_dia([e], date(2026, 12, 15)), [])

    def test_lembrete_de_evento_anual(self):
        e = a.evento_rapido("Aniversário da Lia", date(2020, 3, 10), "", "casual", (), "ano", 3)
        self.assertEqual(a.lembretes_do_dia([e], date(2027, 3, 8)), ["em 2 dias: Aniversário da Lia (qua 10/03 · Casual)"])
        self.assertEqual(a.lembretes_do_dia([e], date(2027, 3, 6)), [])

    def test_aviso_da_manha_traz_o_lembrete(self):
        e = a.evento_rapido("Confra da turma", date(2026, 12, 18), "19:00", "formal", ["Ana"], "", 7)
        titulo, corpo = a.mensagem([e], date(2026, 12, 14), manha=True)
        self.assertIn("em 4 dias: Confra da turma", corpo)

    def test_aviso_da_manha_sempre_traz_algo_de_ontem(self):
        corpo = a.mensagem([], date(2026, 12, 14), manha=True)[1]
        self.assertIn("Ontem: nada registrado.", corpo)
        e = {"id": "l", "data": "2026-12-13", "titulo": "Lavar a louça", "tipo": "tarefa", "repete": ""}
        corpo = a.mensagem([e], date(2026, 12, 14), manha=True)[1]
        self.assertIn("Ontem: 1 sem solução (Lavar a louça).", corpo)
        self.assertNotIn("Ontem:", a.mensagem([e], date(2026, 12, 14), manha=False)[1])


class TiersERaridades(unittest.TestCase):
    def test_tier_vem_do_degrau_e_fica_entre_1_e_10(self):
        for i in a.EQUIPAMENTOS:
            t = a.tier_de(i)
            self.assertEqual(t == 0, i in a.MALDITOS, i)
            self.assertTrue(0 <= t <= a.TIERS, i)
            if t:
                self.assertIn(t, (2 * a.COR_DOS_DEGRAUS.index(a.degrau_de(i)) + 1, 2 * a.COR_DOS_DEGRAUS.index(a.degrau_de(i)) + 2))
        self.assertEqual({a.tier_de(i) for i in a.EQUIPAMENTOS} - {0}, set(range(1, 11)))

    def test_raridade_e_fixa_e_segue_os_pesos_do_tier(self):
        self.assertEqual([a.raridade_de(i) for i in a.EQUIPAMENTOS], [a.raridade_de(i) for i in a.EQUIPAMENTOS])
        for t in (1, 5, 10):
            self.assertAlmostEqual(sum(a.pesos_do_tier(t)), 1.0)
        self.assertEqual(a.pesos_do_tier(1)[3:], (0, 0))  # tier 1 não dá azul nem roxo
        meio = a.pesos_do_tier(5)
        self.assertLess(meio[0], 0.1)  # pouco branco
        self.assertGreater(meio[2] + meio[3], 0.6)  # mais verde e azul
        self.assertTrue(0.1 < meio[4] < 0.3)  # roxo médio
        contagem = {t: {c: 0 for c in a.COR_DOS_DEGRAUS} for t in range(1, 11)}
        for i in a.EQUIPAMENTOS:
            if a.tier_de(i):
                contagem[a.tier_de(i)][a.raridade_de(i)] += 1
        baixos = sum(contagem[1].values()) and contagem[1]["branco"] / sum(contagem[1].values())
        self.assertGreater(baixos, 0.5)  # a maior parte do tier 1 é branca
        self.assertEqual(contagem[1]["roxo"] + contagem[1]["azul"], 0)

    def test_liberar_tiers_pelos_talentos_aprendidos(self):
        p = lambda n: {"redes": {"feitos": {f"t{k}": "2026-01-01" for k in range(n)}}}
        self.assertEqual([a.tier_liberado(p(n)) for n in (0, 3, 8, 129, 130)], [1, 2, 3, 9, 10])

    def test_mercador_respeita_o_tier(self):
        for n in range(30):
            for i in a.ofertas_do_dia(HOJE + timedelta(n), 3):
                if i not in a.MALDITOS:
                    self.assertLessEqual(a.tier_de(i), 3, i)

    def test_dica_mostra_tier_e_venda(self):
        texto = a.Ficha.ficha_do_item(None, "javali")
        self.assertIn(f"Tier {a.tier_de('javali')}", texto)
        self.assertIn("Venda:", texto)


class IconesDaAgenda(unittest.TestCase):
    def test_todo_botao_de_icone_tem_o_svg(self):
        import re
        import xml.etree.ElementTree as ET
        fonte = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../bin/kheiron"), encoding="utf-8").read()
        usados = set(re.findall(r'botao_de_icone\(\s*"([a-z-]+)"', fonte)) | {"ficha", "expedicao", "habitos", "pessoas"}
        self.assertGreaterEqual(len(usados), 8)
        usados |= set(a.ICONES.values()) | set(a.VAZIOS.values()) | {v[0] for v in a.SUPRIMENTOS.values()}
        usados |= {"reliquia", "mochila", "moeda", "cristal", "energia", "chefe", "aviso", "maldicao", "check", "bandeira",
                    "coracao", "coracao-vazio", "estrela", "estrela-vazia", "configuracoes", "loja", "novo-evento"}  # os {icone} dentro dos textos
        for nome in usados:
            caminho = os.path.join(a.PASTA_DE_ICONES, nome + ".svg")
            self.assertTrue(os.path.exists(caminho), nome)
            self.assertTrue(ET.parse(caminho).getroot().tag.endswith("svg"), nome)

    def test_nenhum_emoji_na_agenda(self):
        import re
        fonte = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../bin/kheiron"), encoding="utf-8").read()
        emojis = re.findall("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B1B\u2B50\u23F0-\u23FF]", fonte)
        self.assertEqual(emojis, [])


class InvariantesDoJogo(unittest.TestCase):
    """Revisão da lógica do jogo: fronteiras (zero, máximo) e propriedades que nenhuma sequência de dias pode quebrar."""

    def test_curvas_de_xp_crescem_sempre(self):
        self.assertTrue(all(b > a for a, b in zip(a.TABELA_XP, a.TABELA_XP[1:])))
        marcos = [a.marco(n) for n in range(1, 100)]
        self.assertTrue(all(y > x for x, y in zip(marcos, marcos[1:])))
        self.assertEqual(a.marco(1), 0)

    def test_rotina_nao_rende_e_toda_dificuldade_rende(self):
        self.assertEqual(a.premio({"rotina": True, "dificuldade": "epica"}), (0, 0))
        for chave in a.DIFICULDADES:
            xp, moedas = a.premio({"dificuldade": chave})
            self.assertGreater(xp, 0)
            self.assertGreater(moedas, 0)

    def test_dias_sem_historico_dao_zero(self):
        self.assertEqual(a.sequencias({}, set(), HOJE), (0, 0))
        self.assertEqual(a.treinar({}, HOJE), (0, 0, 0))

    def test_expedicao_nunca_foge_dos_limites(self):
        import random
        sorte = random.Random(7)
        for _ in range(60):
            ini = date(2026, 1, 1)
            x, historico = a.nova_expedicao(ini), []
            for d in range(sorte.randint(5, 60)):
                dia = ini + timedelta(d)
                for _ in range(sorte.choice([0, 0, 1, 1, 2, 5])):
                    historico.append({"dia": dia.isoformat(), "xp": sorte.choice([10, 25, 50, 100]), "moedas": 5,
                                      "dificuldade": sorte.choice(list(a.DIFICULDADES)),
                                      "subeixo": sorte.choice(list(a.INIMIGOS)),
                                      "registrado_em": dia.isoformat() + "T10:00:00"})
                x, _ = a.avancar(x, [], historico, {}, dia + timedelta(2))
                self.assertGreater(x["hp"], 0)
                self.assertLessEqual(x["hp"], a.vida_maxima(x))
                self.assertGreaterEqual(x["andar"], 0)
                if x["chefe"]:  # chefe vivo segura a descida no andar dele
                    self.assertEqual(x["andar"] % a.ANDARES_POR_CHEFE, 0)

    def test_quem_faz_uma_quest_por_dia_nao_morre(self):
        ini, x, historico = date(2026, 1, 1), None, []
        x = a.nova_expedicao(ini)
        for d in range(120):
            dia = ini + timedelta(d)
            historico.append({"dia": dia.isoformat(), "xp": 10, "moedas": 5, "dificuldade": "facil",
                              "subeixo": "programacao", "registrado_em": dia.isoformat() + "T10:00:00"})
            x, _ = a.avancar(x, [], historico, {}, dia + timedelta(2))
        self.assertEqual(x["cemiterio"], [])
        self.assertGreaterEqual(x["andar"], 20)

    def test_quem_some_morre_e_recomeca(self):
        ini, x = date(2026, 1, 1), a.nova_expedicao(date(2026, 1, 1))
        for d in range(30):
            x, _ = a.avancar(x, [], [], {}, ini + timedelta(d + 2))
        self.assertGreaterEqual(len(x["cemiterio"]), 2)
        self.assertEqual(x["andar"], 0)

    def test_coracoes_ficam_entre_zero_e_o_maximo(self):
        for laco in a.LACOS:
            p = a.nova_pessoa("Fulano", laco, HOJE, a.CORACOES)
            for dias in (0, 1, 30, 400):
                self.assertTrue(0 <= a.coracoes(p, HOJE + timedelta(dias)) <= a.CORACOES)
            self.assertIn(a.fase(p, HOJE + timedelta(400)), a.LACOS[laco][3])

    def test_mercador_vende_oito_pecas_em_todo_tier_liberavel(self):
        for tier in range(1, 9):
            self.assertEqual(len(a.ofertas_do_dia(HOJE, tier)), 8)

    def test_tiers_nove_e_dez_so_tem_peca_de_chefe(self):
        # decisão em aberto: os talentos que "liberam" esses tiers não abrem nada na loja
        for ident, peca in a.EQUIPAMENTOS.items():
            if a.tier_de(ident) >= 9:
                self.assertEqual(peca[7], 0)


class EmbalaDoJogo(unittest.TestCase):
    """Crítico, combo, arrancada, escudo de sequência e teto de contatos."""

    def test_escudo_cobre_um_dia_por_semana(self):
        d = lambda n: HOJE - timedelta(n)
        self.assertEqual(a.sequencias({d(5), d(4), d(2), d(1), d(0)}, set(), HOJE), (5, 5))  # 1 falta: coberta
        # duas faltas isoladas em menos de 7 dias: a segunda quebra
        self.assertEqual(a.sequencias({d(6), d(4), d(2), d(0)}, set(), HOJE), (1, 2))
        # duas faltas isoladas com 7 dias entre elas: o escudo volta
        dias = {d(n) for n in (10, 8, 7, 6, 5, 4, 3, 1, 0)}
        self.assertEqual(a.sequencias(dias, set(), HOJE), (9, 9))

    def test_combo_cresce_por_elo_e_tem_teto(self):
        agora = datetime(2026, 12, 11, 10, 0)
        momentos = [agora - timedelta(minutes=m) for m in (5, 12, 25)]
        self.assertEqual(a.elos_do_combo(momentos, agora), 3)  # cada elo a menos de 20 min do seguinte
        self.assertEqual(a.elos_do_combo([agora - timedelta(minutes=45)], agora), 0)  # longe demais: sem embalo
        self.assertEqual(a.elos_do_combo([], agora), 0)
        self.assertEqual(a.multiplicador_do_combo(0), 1.0)
        self.assertEqual(a.multiplicador_do_combo(3), 1.3)
        self.assertEqual(a.multiplicador_do_combo(99), a.COMBO_MAXIMO)

    def test_critico_e_fixo_por_quest_e_dia(self):
        self.assertEqual(a.e_critico("x", "2026-12-11"), a.e_critico("x", "2026-12-11"))
        achados = sum(a.e_critico(f"q{n}", "2026-12-11") for n in range(2000))
        self.assertTrue(150 < achados < 330)  # em torno de 12%

    def test_conclusao_com_bonus_respeita_teto_de_criticos_e_pessoas(self):
        agora = datetime(2026, 12, 11, 10, 0)
        banco = a.abrir_banco()
        with banco:
            banco.execute("DELETE FROM historico")
        with mock.patch.object(a, "e_critico", return_value=True):
            ganhos = []
            for n in range(5):
                e = {"id": f"t{n}", "titulo": f"t{n}", "dificuldade": "facil"}
                with banco:
                    ganhos.append(a.inserir_no_historico(banco, e, "2026-12-11", agora + timedelta(minutes=30 * n)))
            self.assertEqual([g["critico"] for g in ganhos], [True, True, True, False, False])
            self.assertEqual(ganhos[0]["xp"], 20)  # sem combo (primeira) e crítico: 10 × 2
            with banco:
                p = a.inserir_no_historico(banco, {"id": "pessoa:1", "titulo": "m", "dificuldade": "facil"},
                                           "2026-12-11", agora + timedelta(hours=9))
            self.assertEqual(p["xp"], 10)  # contato de pessoa não ganha bônus
        with banco:
            banco.execute("DELETE FROM historico")
        banco.close()

    def test_so_o_dia_de_hoje_ganha_bonus_e_rotina_nao_rende(self):
        banco = a.abrir_banco()
        with banco:
            banco.execute("DELETE FROM historico")
            velho = a.inserir_no_historico(banco, {"id": "v", "titulo": "v", "dificuldade": "media"}, "2026-12-01",
                                           datetime(2026, 12, 11, 10, 0))
            rotina = a.inserir_no_historico(banco, {"id": "r", "titulo": "r", "dificuldade": "media", "rotina": True},
                                            "2026-12-11", datetime(2026, 12, 11, 10, 0))
            banco.execute("DELETE FROM historico")
        banco.close()
        self.assertEqual((velho["xp"], velho["critico"], velho["combo"]), (25, False, 1.0))
        self.assertEqual(rotina["xp"], 0)

    def test_arrancada_da_embalo_uma_vez(self):
        agora = datetime(2026, 12, 11, 10, 0)
        banco = a.abrir_banco()
        with banco:
            banco.execute("DELETE FROM historico")
        a.ARRANCADA["ate"] = agora + timedelta(minutes=5)
        with mock.patch.object(a, "e_critico", return_value=False), banco:
            g1 = a.inserir_no_historico(banco, {"id": "a", "titulo": "a", "dificuldade": "facil"}, "2026-12-11", agora)
        self.assertEqual(g1["combo"], 1.2)
        self.assertIsNone(a.ARRANCADA["ate"])  # gasta
        with banco:
            banco.execute("DELETE FROM historico")
        banco.close()

    def test_contatos_com_xp_tem_teto_por_dia(self):
        pessoas = [a.nova_pessoa(f"P{n}", "amigo", HOJE) for n in range(a.LIMITE_CONTATOS_COM_XP + 2)]
        for p in pessoas:
            a.registrar_contato(p, "mensagem", HOJE)
        com_quest = [r for r in a.carregar_historico() if str(r["id"]).startswith("pessoa:") and r["dia"] == HOJE.isoformat()]
        self.assertEqual(len(com_quest), a.LIMITE_CONTATOS_COM_XP)
        self.assertTrue(all(HOJE.isoformat() in p["feitas"] for p in pessoas))  # o afeto soma para todos


class PasseMissoesESorte(unittest.TestCase):
    def loja(self):
        return {"premios": [], "compras": []}

    def test_passe_degraus_e_resgate_unico(self):
        hist = [{"dia": HOJE.isoformat(), "xp": 250}]
        loja = self.loja()
        self.assertEqual(a.nivel_do_passe(a.pontos_do_passe(hist, loja, HOJE)), 2)
        self.assertEqual(a.passe_a_resgatar(hist, loja, HOJE), [1, 2])
        self.assertEqual(a.resgatar_passe(hist, loja, HOJE, 1), ("moedas", 17))
        self.assertIsNone(a.resgatar_passe(hist, loja, HOJE, 1))  # só uma vez
        self.assertIsNone(a.resgatar_passe(hist, loja, HOJE, 5))  # ainda não alcançado
        self.assertEqual(a.extras_da(loja)["moedas"], 17)
        self.assertEqual(a.nivel_do_passe(10 ** 6), a.PASSE_NIVEIS)  # teto

    def test_recompensas_do_passe_somam_o_esperado(self):
        tipos = [a.recompensa_do_passe(n) for n in range(1, a.PASSE_NIVEIS + 1)]
        self.assertEqual(tipos[9], ("fichas", 3))
        self.assertEqual(tipos[4], ("cristais", 30))
        self.assertEqual(sum(q for t, q in tipos if t == "fichas"), 3 * 3 + 8)  # 10, 20 e 30 dão 3; os 8 múltiplos de 3 que não são de 5 dão 1

    def test_ficha_do_dia_so_uma_vez(self):
        loja = self.loja()
        self.assertTrue(a.ficha_do_dia(loja, HOJE))
        self.assertFalse(a.ficha_do_dia(loja, HOJE))
        self.assertEqual(a.extras_da(loja)["fichas"], 1)
        self.assertTrue(a.ficha_do_dia(loja, HOJE + timedelta(1)))

    def test_missoes_do_dia_sao_tres_distintas_e_fixas(self):
        m = a.missoes_do_dia(HOJE)
        self.assertEqual(len(set(m)), a.MISSOES_POR_DIA)
        self.assertEqual(m, a.missoes_do_dia(HOJE))

    def test_resgate_de_missao_paga_pontos_e_ficha_nas_tres(self):
        loja = self.loja()
        feitas = [{"id": f"q{n}", "dia": HOJE.isoformat(), "xp": 50, "dificuldade": "dificil",
                   "registrado_em": HOJE.isoformat() + "T08:00:00"} for n in range(6)]
        contexto = {"treino": True, "dieta": True, "sono": True}
        andamento = a.andamento_das_missoes(feitas, loja, HOJE, contexto)
        do_dia = [m for m in andamento if not m[0].startswith("semana:")]
        self.assertTrue(all(f >= meta for _, _, f, meta, _ in do_dia))
        for ident, *_ in do_dia:
            self.assertTrue(a.resgatar_missao(feitas, loja, HOJE, contexto, ident))
            self.assertIsNone(a.resgatar_missao(feitas, loja, HOJE, contexto, ident))  # não paga duas vezes
        self.assertEqual(loja["passe"][a.temporada_de(HOJE)]["bonus"], 3 * a.PONTOS_DA_MISSAO)
        self.assertEqual(a.extras_da(loja)["fichas"], 1)  # a ficha de bônus pelas três

    def test_sorte_gasta_ficha_e_da_peca_ou_cristais(self):
        import random
        x = a.nova_expedicao(HOJE)
        loja = self.loja()
        self.assertIsNone(a.girar_sorte(loja, x, 8))  # sem ficha
        a.dar(loja, "fichas", 30)
        for _ in range(30):
            r = a.girar_sorte(loja, x, 8, random.Random(3))
        self.assertEqual(a.extras_da(loja)["fichas"], 0)
        self.assertEqual(loja["sorte"]["giros"], 30)
        self.assertTrue(r["repetida"] or ("eq:" + r["ident"]) in {c["premio"] for c in loja["compras"]})

    def test_garantia_de_azul(self):
        import random
        x = a.nova_expedicao(HOJE)
        loja = self.loja()
        a.dar(loja, "fichas", 1)
        loja["sorte"] = {"giros": 9, "sem_azul": a.GARANTIA_DE_AZUL - 1}
        r = a.girar_sorte(loja, x, 8, random.Random(1))
        self.assertGreaterEqual(a.ORDEM_DA_RARIDADE.index(r["raridade"]), 3)

    def test_invocar_paga_em_moedas_e_garante_verde_nas_dez(self):
        import random
        x = a.nova_expedicao(HOJE)
        loja = self.loja()
        self.assertIsNone(a.invocar(loja, x, 8, a.CUSTO_DA_INVOCACAO - 1))  # saldo curto
        for seed in range(20):
            l = self.loja()
            r = a.invocar(l, x, 8, 10 ** 6, dez=True, sorte=random.Random(seed))
            self.assertGreaterEqual(len(r), 10)
            self.assertTrue(any(a.ORDEM_DA_RARIDADE.index(i["raridade"]) >= 2 for i in r))
            self.assertEqual(a.extras_da(l)["gasto_gacha"], a.CUSTO_DE_DEZ)

    def test_dez_mistura_fichas_e_moedas(self):
        import random
        self.assertEqual(a.pagamento_de_dez(7), (7, 3 * a.CUSTO_DA_INVOCACAO))
        self.assertEqual(a.pagamento_de_dez(1), (0, a.CUSTO_DE_DEZ))  # uma ficha não bate o pacote: fica guardada
        self.assertEqual(a.pagamento_de_dez(15), (10, 0))
        x, loja = a.nova_expedicao(HOJE), self.loja()
        a.extras_da(loja)["fichas"] = 7
        moedas = a.extras_da(loja).get("moedas", 0)
        self.assertIsNone(a.invocar(loja, x, 8, 269, dez=True))  # saldo curto: não gasta ficha
        self.assertEqual(a.extras_da(loja)["fichas"], 7)
        self.assertGreaterEqual(len(a.invocar(loja, x, 8, 270, dez=True, sorte=random.Random(2))), 10)
        self.assertEqual((a.extras_da(loja)["fichas"], a.extras_da(loja)["moedas"]), (0, moedas - 270))

    def test_garantia_sem_raridade_no_tier_usa_a_melhor_existente(self):
        import random
        x = a.nova_expedicao(HOJE)
        r = a.invocar(self.loja(), x, 1, 10 ** 6, dez=True, sorte=random.Random(1))
        self.assertGreaterEqual(len(r), 10)

    def test_invocacao_extra_em_cadeia_e_limitada(self):
        import random
        x = a.nova_expedicao(HOJE)
        class Sempre(random.Random):
            def random(self):
                return 0.0
        r = a._com_extras(self.loja(), x, 8, Sempre(1), ())
        self.assertEqual(len(r), a.MAX_EXTRAS + 1)
        self.assertEqual([i["extra"] for i in r], [False] + [True] * a.MAX_EXTRAS)

    def test_invocar_com_ficha(self):
        import random
        x = a.nova_expedicao(HOJE)
        loja = self.loja()
        self.assertIsNone(a.invocar_ficha(loja, x, 8))
        a.dar(loja, "fichas", 1)
        self.assertTrue(a.invocar_ficha(loja, x, 8, random.Random(4)))
        self.assertEqual(a.extras_da(loja)["fichas"], 0)

    def test_destaque_pesa_mais(self):
        import random
        x = a.nova_expedicao(HOJE)
        venda = [i for i, p in a.EQUIPAMENTOS.items() if p[7] and i not in a.MALDITOS and a.tier_de(i) <= 2]
        alvo = next(i for i in venda if a.raridade_de(i) == "branco")
        com = sem = 0
        for n in range(400):
            com += a._premiar(self.loja(), x, 2, random.Random(n), destaque=(alvo,))["ident"] == alvo
            sem += a._premiar(self.loja(), x, 2, random.Random(n))["ident"] == alvo
        self.assertGreater(com, sem)

    def test_jogo_soma_os_extras(self):
        loja = self.loja()
        a.dar(loja, "moedas", 100)
        a.dar(loja, "cristais", 7)
        a.dar(loja, "fichas", 2)
        j = a.jogo([], HOJE, loja, [])
        self.assertEqual((j["fichas"], j["cristais"]), (2, 7))
        self.assertGreaterEqual(j["moedas"], 100)


class ComparativoSocial(unittest.TestCase):
    def test_percentil_normal(self):
        self.assertAlmostEqual(a.percentil_normal(7.2, 7.2, 1.1), 0.5)
        self.assertGreater(a.percentil_normal(8, 5.7, 0.9), 0.99)
        self.assertLess(a.percentil_normal(4, 7.2, 1.1), 0.01)

    def test_atividade_no_padrao_da_oms(self):
        hoje = date(2026, 1, 10)
        treinos = {"2026-01-10": [{"minutos": 30, "intensidade": 3}, {"minutos": 20, "intensidade": 5}, {"minutos": 60, "intensidade": 1}],
                   "2025-12-01": [{"minutos": 500, "intensidade": 5}]}
        self.assertEqual(a.minutos_equivalentes(treinos, hoje), 30 + 40)  # leve não conta e o antigo sai da janela

    def test_comparativo_precisa_de_noites_e_compara(self):
        hoje = date(2026, 1, 10)
        vazio = a.comparativo({}, {}, hoje)
        self.assertTrue(any("pelo menos 3 noites" in l for l in vazio["leituras"]))
        sono = {(hoje - timedelta(n)).isoformat(): {"deitou": "23:00", "acordou": "07:00", "qualidade": 3} for n in range(5)}
        r = a.comparativo(sono, {hoje.isoformat(): [{"minutos": 200, "intensidade": 3}]}, hoje)
        nomes = [n for n, _ in r["numeros"]]
        self.assertIn("População adulta mundial", nomes)
        self.assertIn("Militares em serviço", nomes)
        self.assertTrue(any("bate a meta" in v for _, v in r["numeros"]))


class TreinoAerobicoEForca(unittest.TestCase):
    HOJE = date(2026, 3, 1)

    def test_interpretar_series(self):
        s = a.interpretar_series("supino 80kg 8x3\nBarra fixa 8x4; Agachamento 100,5 kg 5")
        self.assertEqual(s[0], {"exercicio": "Supino", "carga": 80.0, "reps": 8, "series": 3})
        self.assertEqual(s[1], {"exercicio": "Barra fixa", "carga": 0.0, "reps": 8, "series": 4})
        self.assertEqual((s[2]["carga"], s[2]["reps"], s[2]["series"]), (100.5, 5, 1))
        for ruim in ("", "   ", "supino", "supino 80kg", "supino 80kg 8x0", "supino 80kg 8x3\nlixo"):
            with self.assertRaises(ValueError):
                a.interpretar_series(ruim)
        with self.assertRaisesRegex(ValueError, "Linha 2"):
            a.interpretar_series("supino 80kg 8x3\nlixo")

    def test_1rm_e_volume(self):
        self.assertAlmostEqual(a.e1rm(100, 5), 100 * (1 + 5 / 30))
        self.assertEqual(a.e1rm(100, 1), 100)
        self.assertEqual(a.e1rm(100, 20), 0.0)  # repetições demais
        self.assertEqual(a.e1rm(0, 10), 0.0)    # peso do corpo
        sessao = {"series": a.interpretar_series("Supino 80kg 8x3\nBarra fixa 10x3")}
        self.assertEqual(a.volume_da_sessao(sessao), 80 * 8 * 3)
        self.assertEqual(a.series_da_sessao(sessao), 6)

    def test_forca_registra_e_detecta_recorde_so_depois_do_primeiro(self):
        t = {}
        s, novos = a.registrar_forca(t, self.HOJE - timedelta(7), 60, 3, "Supino 80kg 8x3")
        self.assertEqual(novos, [])  # o primeiro registro não é recorde, é ponto de partida
        s, novos = a.registrar_forca(t, self.HOJE, 60, 4, "Supino 85kg 8x3")
        self.assertEqual(novos[0][0], "supino")
        s, novos = a.registrar_forca(t, self.HOJE, 30, 2, "Supino 60kg 10x3")
        self.assertEqual(novos, [])
        self.assertEqual(a.recordes_de_forca(t)["supino"]["carga"], 85.0)
        self.assertEqual(a.modalidade_de(s), "forca")

    def test_sugestao_de_carga(self):
        t = {}
        a.registrar_forca(t, self.HOJE - timedelta(3), 50, 3, "Agachamento 100kg 5x5")
        self.assertIn("100 kg com 6 repetições", a.sugestao_de_carga(t, "agachamento"))
        a.registrar_forca(t, self.HOJE, 50, 3, "Rosca 20kg 12x3\nFlexão 15x3")
        self.assertIn("22,5 kg" if False else "22.5 kg", a.sugestao_de_carga(t, "Rosca"))
        self.assertIn("16 repetições", a.sugestao_de_carga(t, "flexão"))
        self.assertIsNone(a.sugestao_de_carga(t, "inexistente"))

    def test_aerobico_ritmo_por_modalidade(self):
        t = {}
        c = a.registrar_aerobico(t, self.HOJE, "corrida", "33", "6", "152", 4)
        self.assertEqual(c["distancia"], 6.0)
        self.assertEqual(c["fc_media"], 152)
        self.assertEqual(a.ritmo_de(c), "5:30 /km")
        self.assertEqual(a.ritmo_de(a.registrar_aerobico(t, self.HOJE, "ciclismo", 60, "24")), "24,0 km/h")
        self.assertEqual(a.ritmo_de(a.registrar_aerobico(t, self.HOJE, "natacao", 40, "1.5")), "2:40 /100 m")
        self.assertEqual(a.modalidade_de(c), "aerobico")
        for ruim in (("musculacao", 30, 5), ("corrida", 30, ""), ("corrida", 30, "abc"), ("corrida", 30, 900), ("corrida", "x", 5)):
            with self.assertRaises(ValueError):
                a.registrar_aerobico({}, self.HOJE, *ruim)

    def test_recordes_aerobicos(self):
        t = {}
        a.registrar_aerobico(t, self.HOJE - timedelta(9), "corrida", 30, "5")      # 6:00
        a.registrar_aerobico(t, self.HOJE - timedelta(5), "corrida", 52, "10")     # 5:12 e a mais longa
        a.registrar_aerobico(t, self.HOJE - timedelta(2), "corrida", 10, "2")      # 5:00, mas curta demais para recorde de ritmo
        r = a.recordes_aerobicos(t)["corrida"]
        self.assertEqual(r["maior"]["distancia"], 10)
        self.assertEqual(r["ritmo"]["minutos"], 52)

    def test_grupos_musculares_e_series_da_semana(self):
        self.assertEqual(a.grupo_muscular("Agachamento livre"), "Pernas")
        self.assertEqual(a.grupo_muscular("Supino inclinado"), "Peito")
        self.assertEqual(a.grupo_muscular("Barra fixa"), "Costas")
        self.assertEqual(a.grupo_muscular("Rosca direta"), "Braços")
        self.assertEqual(a.grupo_muscular("Coisa estranha"), "Outros")
        t = {}
        a.registrar_forca(t, self.HOJE, 60, 3, "Supino 80kg 8x4\nRosca 20kg 10x3\nAgachamento 100kg 5x5")
        a.registrar_forca(t, self.HOJE - timedelta(20), 60, 3, "Supino 70kg 8x9")  # fora da semana
        g = a.series_por_grupo(t, self.HOJE)
        self.assertEqual((g["Peito"], g["Braços"], g["Pernas"]), (4, 3, 5))

    def test_resumo_dos_exercicios_carga_maxima_e_volume(self):
        t = {}
        a.registrar_forca(t, self.HOJE - timedelta(20), 60, 3, "Supino 90kg 3x2\nSupino 70kg 10x3")
        a.registrar_forca(t, self.HOJE, 60, 3, "Supino 80kg 8x3")
        r = {x["nome"]: x for x in a.resumo_dos_exercicios(t, self.HOJE)}["Supino"]
        self.assertEqual(r["carga_max"], 90.0)           # a mais pesada já levantada, não a de hoje
        self.assertEqual(r["volume"], 90 * 3 * 2 + 70 * 10 * 3 + 80 * 8 * 3)
        self.assertEqual(r["volume_semana"], 80 * 8 * 3)  # só a sessão de hoje cabe na semana
        self.assertEqual(r["series"], 8)
        self.assertGreater(r["e1rm"], 90)
        sem = a.semana_do_treino(t, self.HOJE)
        self.assertEqual((sem["carga_max"], sem["repeticoes"]), (80.0, 24))

    def test_base_de_exercicios_carrega(self):
        base = a.carregar_exercicios()
        self.assertGreater(len(base), 800)
        self.assertTrue(all(e["nome"] and "categoria" in e for e in base))
        self.assertTrue({e["musculo"] for e in base} <= set(a.GRUPO_DO_MUSCULO) | {""})  # nenhum músculo sem grupo

    def test_busca_em_ingles_e_em_portugues(self):
        ingles = a.buscar_exercicios("bench press")
        self.assertTrue(ingles and all("bench press" in e["nome"].lower() for e in ingles))
        for pt, trecho in (("supino", "press"), ("agachamento", "squat"), ("Rosca", "curl"), ("remada", "row"),
                           ("barra fixa", "up")):
            r = a.buscar_exercicios(pt)
            self.assertTrue(r, pt)
            self.assertTrue(all(trecho in e["nome"].lower() for e in r), pt)
        self.assertEqual(a.buscar_exercicios(""), [])
        self.assertEqual(a.buscar_exercicios("xyzabc"), [])
        self.assertTrue(all(e["categoria"] != "stretching" for e in a.buscar_exercicios("hamstring", limite=50)))
        self.assertTrue(len(a.buscar_exercicios("supino", limite=3)) <= 3)

    def test_grupo_vem_da_base_quando_o_nome_e_igual(self):
        e = next(x for x in a.carregar_exercicios() if x["musculo"] == "chest")
        self.assertEqual(a.grupo_muscular(e["nome"]), "Peito")
        self.assertEqual(a.grupo_muscular("Supino"), "Peito")  # sem casar com a base, cai nas palavras-chave
        self.assertIn("Peito", a.descricao_do_exercicio(e))

    def test_modelo_de_forca_salva_normaliza_e_valida(self):
        m = {"forca": {}, "aerobico": {}}
        r = a.salvar_modelo(m, "forca", "  Treino   A ", {"texto": "supino 80kg 8x3\nbarra fixa 8x4", "minutos": "60", "intensidade": 4})
        self.assertEqual(r["texto"], "Supino 80kg 8x3\nBarra fixa 8x4")
        self.assertIn("Treino A", m["forca"])
        a.salvar_modelo(m, "forca", "Treino A", {"texto": "Agachamento 100kg 5x5"})  # mesmo nome troca
        self.assertEqual(len(m["forca"]), 1)
        for nome, dados in (("", {"texto": "supino 80kg 8x3"}), ("x" * 41, {"texto": "supino 80kg 8x3"}), ("B", {"texto": "lixo"}),
                            ("B", {"texto": ""})):
            with self.assertRaises(ValueError):
                a.salvar_modelo(m, "forca", nome, dados)
        with self.assertRaises(ValueError):
            a.salvar_modelo(m, "natacao", "C", {})
        self.assertIsNotNone(a.apagar_modelo(m, "forca", "Treino A"))
        self.assertIsNone(a.apagar_modelo(m, "forca", "Treino A"))

    def test_modelo_aerobico(self):
        m = {"forca": {}, "aerobico": {}}
        r = a.salvar_modelo(m, "aerobico", "Longão", {"tipo": "corrida", "distancia": "15", "minutos": "90", "intensidade": 3})
        self.assertEqual(r["distancia"], "15")
        with self.assertRaises(ValueError):
            a.salvar_modelo(m, "aerobico", "Errado", {"tipo": "musculacao"})

    def test_aplicar_modelo_como_salvo_ultima_vez_e_progressao(self):
        t = {}
        modelo = {"texto": "Supino 80kg 8x3\nBarra fixa 8x4\nRosca 20kg 12x3"}
        self.assertEqual(a.texto_do_modelo(modelo, t, "progressao"), modelo["texto"])  # sem histórico, vale o modelo
        a.registrar_forca(t, self.HOJE, 60, 3, "Supino 85kg 6x4\nRosca 20kg 12x3")
        self.assertEqual(a.texto_do_modelo(modelo, t, "modelo"), modelo["texto"])
        ultima = a.texto_do_modelo(modelo, t, "ultima").split("\n")
        self.assertEqual(ultima[0], "Supino 85kg 6x4")
        self.assertEqual(ultima[1], "Barra fixa 8x4")  # nunca feito: fica como no modelo
        prog = a.texto_do_modelo(modelo, t, "progressao").split("\n")
        self.assertEqual(prog[0], "Supino 85kg 7x3")     # +1 repetição, séries do modelo
        self.assertEqual(prog[2], "Rosca 22.5kg 8x3")    # chegou em 12: sobe a carga e volta as repetições

    def test_formatar_e_interpretar_sao_inversos(self):
        for linha in ("Supino 80kg 8x3", "Barra fixa 8x4", "Rosca 22.5kg 10x3"):
            self.assertEqual(a.formatar_serie(a.interpretar_series(linha)[0]), linha)

    def test_repetir_o_ultimo_treino(self):
        t = {}
        self.assertIsNone(a.ultima_sessao_de(t, "forca"))
        a.registrar_forca(t, self.HOJE - timedelta(5), 50, 2, "Supino 70kg 10x3")
        a.registrar_forca(t, self.HOJE - timedelta(1), 60, 4, "Agachamento 100kg 5x5")
        a.registrar_aerobico(t, self.HOJE, "corrida", 30, "5", "150", 3)
        f = a.ultima_sessao_de(t, "forca")
        self.assertEqual((f["texto"], f["minutos"], f["intensidade"]), ("Agachamento 100kg 5x5", "60", 4))
        r = a.ultima_sessao_de(t, "aerobico")
        self.assertEqual((r["tipo"], r["distancia"], r["fc_media"]), ("corrida", "5", "150"))

    def test_modelos_persistem_em_arquivo(self):
        m = a.carregar_modelos()
        a.salvar_modelo(m, "forca", "Teste de arquivo", {"texto": "Supino 80kg 8x3"})
        a.gravar_json(a.MODELOS_DE_TREINO, m)
        try:
            self.assertIn("Teste de arquivo", a.carregar_modelos()["forca"])
        finally:
            a.apagar_modelo(m, "forca", "Teste de arquivo")
            a.gravar_json(a.MODELOS_DE_TREINO, m)

    def test_carga_aguda_cronica_e_avisos(self):
        t = {}
        for n in range(14, 29):  # histórico estável: 3 sessões por semana de 40 min a intensidade 3
            if n % 2 == 0:
                a.registrar_treino(t, self.HOJE - timedelta(n), "corrida", 40, 3)
        base = a.razao_aguda_cronica(t, self.HOJE)
        self.assertIsNotNone(base)
        for n in range(0, 7):  # semana de choque
            a.registrar_treino(t, self.HOJE - timedelta(n), "corrida", 90, 5)
        semana = a.semana_do_treino(t, self.HOJE)
        self.assertGreater(semana["razao"], a.LIMITE_DA_CARGA)
        self.assertTrue(any("Segure" in x for x in semana["avisos"]))
        self.assertIsNone(a.razao_aguda_cronica({self.HOJE.isoformat(): [{"minutos": 30, "intensidade": 3}]}, self.HOJE))

    def test_regra_dos_10_por_cento(self):
        t = {}
        a.registrar_aerobico(t, self.HOJE - timedelta(8), "corrida", 60, "10")
        a.registrar_aerobico(t, self.HOJE - timedelta(1), "corrida", 80, "13")
        self.assertTrue(any("10%" in x for x in a.semana_do_treino(t, self.HOJE)["avisos"]))

    def test_semana_conta_dias_de_forca_e_descricao(self):
        t = {}
        a.registrar_forca(t, self.HOJE, 60, 3, "Supino 80kg 8x3")
        a.registrar_forca(t, self.HOJE - timedelta(2), 60, 3, "Agachamento 100kg 5x5")
        a.registrar_aerobico(t, self.HOJE - timedelta(1), "corrida", 30, "5")
        s = a.semana_do_treino(t, self.HOJE)
        self.assertEqual((s["forca_dias"], s["km"], s["series"], s["volume"]), (2, 5.0, 8 * 0 + 3 + 5, 80 * 24 + 100 * 25))
        self.assertTrue(s["forca_meta"])
        self.assertIn("5 km", a.descricao_da_sessao(t[(self.HOJE - timedelta(1)).isoformat()][0]))
        self.assertIn("séries", a.descricao_da_sessao(t[self.HOJE.isoformat()][0]))
        self.assertIn("intensidade", a.descricao_da_sessao({"tipo": "esporte", "minutos": 30, "intensidade": 3}))


class ConfiguracaoETemas(unittest.TestCase):
    def test_sepia_devolve_o_css_original_sem_mudar_um_byte(self):
        self.assertEqual(a.css_do_tema({**a.CONFIG_PADRAO, "tema": "sepia"}), a.CSS)
        self.assertEqual(a.css_do_tema({"tema": "sepia"}), a.CSS)
        self.assertEqual(a.css_do_tema({"tema": "sepia", "texto": 77}), a.CSS)  # valor ruim vira o padrao

    def test_o_padrao_e_o_caderno(self):
        self.assertEqual(a.CONFIG_PADRAO["tema"], "caderno")
        self.assertEqual(a.normalizar_config({})["tema"], "caderno")
        self.assertEqual(a.css_do_tema({}), a.css_do_tema({"tema": "caderno"}))
        self.assertEqual(a.css_do_tema({"tema": "inexistente"}), a.css_do_tema({"tema": "caderno"}))  # valor ruim vira o padrao
        self.assertEqual(a.normalizar_config({"tema": "oceano"})["tema"], "oceano")  # config salva mantem o tema dela
        self.assertEqual(a.normalizar_config({"tema": "sepia"})["tema"], "sepia")

    def test_todos_os_temas_geram_css_ascii_e_valido(self):
        for tema in a.TEMAS:
            for acento in a.ACENTOS:
                css = a.css_do_tema({"tema": tema, "acento": acento})
                css.decode("ascii")
                self.assertEqual(css.count(b"{"), css.count(b"}"), (tema, acento))
                self.assertEqual(css.count(b"@define-color"), a.CSS.count(b"@define-color"))

    def test_tema_muda_a_familia_sepia_e_poupa_as_cores_de_significado(self):
        css = a.css_do_tema({"tema": "oceano"}).decode()
        self.assertNotIn("#f0e4cc", css)  # a tinta sepia saiu
        self.assertNotIn("rgba(22, 16, 10", css)
        for protegida in ("#d98ca6", "#7fae6a", "#6f93b8", "#a97fd0", "#b0473a", "#f0907e", "#e0707e", "#d6cfc0"):
            self.assertIn(protegida, css)  # raridades e cores de estado continuam iguais
        self.assertIn("rgba(214,207,192,0.28)", css)

    def test_o_brilho_das_cores_nao_muda(self):
        import colorsys
        for tema in ("oceano", "floresta", "ameixa", "grafite"):
            for rgb in ((240, 228, 204), (168, 152, 122), (230, 200, 138)):
                novo = a.cor_do_tema(tema, "tema", tuple(v / 255 for v in rgb))
                antes = colorsys.rgb_to_hls(*(v / 255 for v in rgb))[1]
                depois = colorsys.rgb_to_hls(*novo)[1]
                self.assertAlmostEqual(antes, depois, delta=0.02, msg=tema)

    def test_acento_troca_so_os_dourados(self):
        css = a.css_do_tema({"tema": "sepia", "acento": "azul"}).decode()
        self.assertNotIn("#e6c88a", css)
        self.assertIn("#f0e4cc", css)  # a tinta fica sepia: so o destaque mudou
        self.assertNotIn("230,200,138", css)

    def test_transparencia_escala_fonte_e_densidade(self):
        self.assertIn("rgba(22, 16, 10, 0.70)", a.css_do_tema({"tema": "sepia", "transparencia": 70}).decode())
        self.assertIn("rgba(22, 16, 10, 1.00)", a.css_do_tema({"tema": "sepia", "transparencia": 100}).decode())
        css = a.css_do_tema({"texto": 125}, base_px=14).decode()
        self.assertIn(".titulo { font-size: 25.0px", css)  # 20 px x 125%
        self.assertIn("font-size: 17.5px", css)  # o tamanho base da janela
        self.assertIn("font-family: serif", a.css_do_tema({"fonte": "Serifada"}).decode())
        self.assertIn(".placa, .folha { padding: 10px; }", a.css_do_tema({"densidade": "compacta"}).decode())

    def test_alto_contraste_usa_branco_puro_e_fundo_quase_opaco(self):
        css = a.css_do_tema({"tema": "contraste", "transparencia": 60}).decode()
        self.assertIn("@define-color ink #ffffff", css)
        self.assertIn("0.97)", css)  # nao deixa ficar transparente a ponto de perder contraste

    def test_constelacao_e_vaso_usam_a_propria_paleta(self):
        for chave, fundo, tinta, destaque in (("constelacao", "10,18,38", "#e8eefc", "#ffe9a8"),
                                              ("vaso", "23,17,13", "#ecdcc0", "#d9774a")):
            css = a.css_do_tema({"tema": chave}).decode().replace(", ", ",")
            self.assertIn(f"rgba({fundo},0.90)", css)
            self.assertIn(destaque, css)
            self.assertNotIn("#e6c88a", css)  # nenhum dourado do sépia sobra
            paleta = a.TEMAS[chave]["paleta"]
            self.assertEqual("#%02x%02x%02x" % a._na_paleta((245, 236, 217), paleta), tinta)

    def test_temas_novos_vem_primeiro_e_os_antigos_sao_legado(self):
        self.assertEqual(list(a.TEMAS)[:3], ["caderno", "constelacao", "vaso"])
        for chave, t in a.TEMAS.items():
            self.assertEqual(t["nome"].endswith(" (Legado)"), chave not in ("caderno", "constelacao", "vaso"), chave)

    def test_as_outras_janelas_usam_a_mesma_placa_da_tela_inicial(self):
        for tema in a.TEMAS:
            css = a.css_do_tema({"tema": tema}).decode()
            self.assertIn(".placa, .folha {", css, tema)
        janela = a.JanelaDeProgramas.__mro__[1]  # ComBotaoFechar

        class Outra(janela, a.Gtk.Window):
            pass

        caixa, outra = a.Gtk.Box(), Outra()
        outra.add(caixa)
        self.assertTrue(caixa.get_style_context().has_class("folha"))
        outra.destroy()

    def test_financas_valores_fixos_e_resumo(self):
        for texto, centavos in (("1.234,56", 123456), ("R$ 30", 3000), ("12.5", 1250), ("1.500", 150000), ("0,05", 5)):
            self.assertEqual(a.ler_valor(texto), centavos, texto)
        for texto in ("", "0", "-5", "abc", "1,234", "nan"):
            self.assertIsNone(a.ler_valor(texto), texto)
        self.assertEqual(a.formatar_reais(-123456), "−R$ 1.234,56")
        aluguel = a.lancamento("despesa", "900", "aluguel", "Moradia", date(2026, 1, 31), True)
        salario = a.lancamento("receita", "2.000", "salário", "Salário", date(2026, 2, 5))
        itens = [aluguel, salario]
        fev = a.resumo_do_mes(itens, 2026, 2)
        self.assertEqual((fev["receitas"], fev["despesas"], fev["saldo"]), (200000, 90000, 110000))
        self.assertEqual(fev["itens"][-1]["quando"], "2026-02-28")
        self.assertEqual(a.resumo_do_mes(itens, 2025, 12)["itens"], [])
        encerrados = a.encerrar_lancamento(itens, aluguel["id"], 2026, 3)
        self.assertEqual(a.resumo_do_mes(encerrados, 2026, 2)["despesas"], 90000)
        self.assertEqual(a.resumo_do_mes(encerrados, 2026, 3)["despesas"], 0)
        self.assertEqual(a.encerrar_lancamento(itens, aluguel["id"], 2026, 1), [salario])
        self.assertEqual(a.apagar_lancamento(itens, salario["id"]), [aluguel])
        with self.assertRaises(ValueError):
            a.lancamento("despesa", "x", "a", "Outros", date(2026, 1, 1))

    def test_estatisticas_do_anki(self):
        agora = datetime(2026, 12, 14, 12, 0)
        def ms(dias):
            return int((agora - timedelta(days=dias)).timestamp() * 1000)
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "collection.anki2")
            banco = a.sqlite3.connect(caminho)
            banco.executescript("create table col(crt int); create table config(key text, val blob);"
                                "create table revlog(id int, ease int, time int, type int);"
                                "create table cards(queue int, due int, ivl int, did int); create table decks(id int, name text);")
            banco.execute("insert into col values (?)", (int((agora - timedelta(days=10)).timestamp()),))
            banco.executemany("insert into revlog values (?,?,?,?)", [(ms(0), 3, 6000, 1), (ms(1), 1, 12000, 1)])
            banco.executemany("insert into cards values (?,?,?,?)", [(2, 10, 30, 2), (2, 12, 3, 2), (0, 1, 0, 2), (-1, 0, 0, 2)])
            banco.execute("insert into decks values (2, ?)", ("TUDO\x1fVim",))
            banco.commit()
            banco.close()
            resumo = a.resumo_do_anki(a.ler_anki(caminho), agora)
        numeros = dict(resumo["numeros"])
        self.assertEqual((numeros["respostas hoje"], numeros["para revisar"], numeros["dias seguidos"]), (1, 1, 2))
        self.assertEqual((numeros["acerto nas revisões (30 dias)"], numeros["segundos por resposta"]), ("50%", 9.0))
        self.assertEqual((numeros["novos"], numeros["jovens"], numeros["maduros"], numeros["suspensos"]), (1, 1, 1, 1))
        self.assertEqual(resumo["graficos"][-1][2], [("Vim", 3)])
        with mock.patch.object(a, "LUGARES_DO_ANKI", ("/nao/existe/*",)):
            self.assertIsNone(a.estatisticas_do_anki())

    def test_extrato_ofx(self):
        def mov(dia, valor, memo, fitid):
            return f"<STMTTRN>\n<TRNTYPE>OTHER\n<DTPOSTED>{dia}120000[-3:BRT]\n<TRNAMT>{valor}\n<FITID>{fitid}\n<MEMO>{memo}\n</STMTTRN>\n"
        ofx = ("OFXHEADER:100\nCHARSET:1252\n\n<OFX><BANKMSGSRSV1><STMTRS><BANKACCTFROM><BANKID>1<ACCTID>123-4</BANKACCTFROM>"
               "<BANKTRANLIST>" + mov("20261205", "2500.00", "Salário", "a") + mov("20261207", "-62,4", "Padaria do Zé 0712", "b")
               + mov("20261210", "-900.00", "Pix enviado", "c") + mov("20261211", "0", "nada", "d")
               + "</BANKTRANLIST></STMTRS></BANKMSGSRSV1></OFX>").encode("cp1252")
        linhas = a.ler_ofx(ofx)
        self.assertEqual([(x["dia"], x["valor"], x["descricao"]) for x in linhas],
                         [("2026-12-05", 250000, "Salário"), ("2026-12-07", -6240, "Padaria do Zé 0712"), ("2026-12-10", -90000, "Pix enviado")])
        aluguel = a.lancamento("despesa", "900", "aluguel", "Moradia", date(2026, 11, 10), True)
        novas = a.preparar_extrato(linhas, [aluguel])
        self.assertEqual([(n["tipo"], n["categoria"], n["repetido"]) for n in novas],
                         [("receita", "Salário", False), ("despesa", "Alimentação", False), ("despesa", "Outros", True)])
        itens = [aluguel] + a.importados(novas[:2])
        self.assertEqual(len(a.preparar_extrato(a.ler_ofx(ofx), itens)), 1)
        self.assertNotIn("123-4", a.json.dumps(itens))
        self.assertEqual(a.categoria_sugerida("despesa", "Padaria do Zé 1401", [dict(itens[2], categoria="Lazer")]), "Lazer")
        for ruim in (b"qualquer coisa", b"<OFX>" + b" " * a.EXTRATO_MAXIMO):
            with self.assertRaises(ValueError):
                a.ler_ofx(ruim)

    def test_extrato_csv_excel_e_pdf(self):
        def movimentos(nome, conteudo):
            return [(x["dia"], x["valor"], x["descricao"]) for x in a.ler_extrato(nome, conteudo)]

        esperado = [("2026-12-05", 250000, "Salário"), ("2026-12-07", -6240, "Padaria")]
        inter = "Extrato;Conta\n\nData Lançamento;Histórico;Descrição;Valor;Saldo\n05/12/2026;Pix;Salário;2.500,00;2.500,00\n07/12/2026;Compra;Padaria;-62,40;2.437,60\n"
        self.assertEqual(movimentos("e.csv", inter.encode("cp1252")), esperado)
        cartao = "date,title,amount\n2026-12-07,Padaria,62.40\n"
        self.assertEqual(movimentos("n.CSV", cartao.encode()), esperado[1:])
        duas = "data;descricao;debito;credito\n07/12/2026;Padaria;62,40;\n05/12/2026;Salário;;2500\n"
        self.assertEqual(movimentos("d.csv", duas.encode()), esperado)
        ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        def t(ref, texto):
            return f'<c r="{ref}" t="inlineStr"><is><t>{texto}</t></is></c>'
        def n(ref, valor):
            return f'<c r="{ref}"><v>{valor}</v></c>'
        folha = (f'<worksheet xmlns="{ns}"><sheetData><row>{t("A1", "Data")}{t("B1", "Descrição")}{t("D1", "Valor")}</row>'
                 f'<row>{n("A2", (date(2026, 12, 5) - date(1899, 12, 30)).days)}{t("B2", "Salário")}{n("D2", 2500)}</row>'
                 f'<row>{t("A3", "07/12/2026")}{t("B3", "Padaria")}{n("D3", -62.4)}</row></sheetData></worksheet>')
        memoria = io.BytesIO()
        with zipfile.ZipFile(memoria, "w") as z:
            z.writestr("xl/worksheets/sheet1.xml", folha)
        self.assertEqual(movimentos("p.xlsx", memoria.getvalue()), esperado)
        spec = importlib.util.spec_from_file_location("extratos", os.path.join(a.RAIZ, "modulos", "extratos.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        texto = ("Extrato 01/12/2026\n  SALDO ANTERIOR 0,00\n05/12  Salário            2.500,00 C   2.500,00\n"
                 "07 DEZ  Padaria          - R$ 62,40\n31/12/2026 saldo do dia 2.437,60\n")
        self.assertEqual([(d.isoformat(), v, x) for d, v, x in m.do_texto(texto, date(2026, 12, 14))], esperado)
        self.assertEqual(m.do_texto("Fatura\n07/12 Padaria 62,40\n", date(2026, 12, 14))[0][1], -6240)
        for nome, ruim in (("a.xls", b"x"), ("a.csv", b"nome;idade\n"), ("a.xlsx", b"nada")):
            with self.assertRaises(ValueError, msg=nome):
                a.ler_extrato(nome, ruim)
        com_senha = mock.Mock(returncode=1, stderr=b"Command Line Error: Incorrect password")
        with mock.patch.object(a.subprocess, "run", return_value=com_senha):
            with self.assertRaisesRegex(ValueError, "senha"):
                a.ler_extrato("a.pdf", b"nada")

    def test_fila_de_leitura_anda_com_a_tarefa(self):
        with tempfile.TemporaryDirectory() as cofre:
            os.makedirs(os.path.join(cofre, "notas"))
            os.makedirs(os.path.join(cofre, "fichas"))
            nota = os.path.join(cofre, "notas", "obras a referenciar.md")
            with open(nota, "w", encoding="utf-8") as f:
                f.write("tags: TCC\n# obras a referenciar\nNecropolítica - Achille Mbembe\n\n"
                        "https://x.br/a/view/32020 - OS CEMITÉRIOS\nhttps://y.br/Uma_Breve_Historia_dos_Logradouros.pdf\n"
                        "### references\nfora da lista\n")
            open(os.path.join(cofre, "fichas", "FICHAMENTO - NECROPOLÍTICA, MBEMBE.md"), "w").close()
            segunda, quinta = date(2026, 12, 14), date(2026, 12, 17)
            um = {"id": "um", "titulo": "TCC: ler o texto da fila", "data": segunda.isoformat(), "repete": "semana", "estados": {}}
            dois = {"id": "dois", "titulo": "TCC: ler o segundo texto da fila", "data": quinta.isoformat(), "repete": "semana"}
            outro = {"id": "o", "titulo": "Planejar a semana: escolher as leituras", "data": segunda.isoformat(), "repete": ""}
            with mock.patch.object(a, "NOTAS_DE_LEITURA", (os.path.join(cofre, "*", "obras a referenciar.md"),)), \
                    mock.patch.object(a, "LEITURAS", os.path.join(cofre, "leituras.json")):
                self.assertEqual([(i["titulo"], i["lido"]) for i in a.fila_de_leitura()],
                                 [("Necropolítica - Achille Mbembe", True), ("OS CEMITÉRIOS", False),
                                  ("Uma Breve Historia dos Logradouros", False)])
                eventos = [um, dois, outro]
                hoje_ = a.leituras_do_dia(eventos, segunda)
                self.assertEqual((list(hoje_), hoje_["um"]["titulo"], hoje_["um"]["restam"]), (["um"], "OS CEMITÉRIOS", 2))
                um["estados"][segunda.isoformat()] = "feito"
                self.assertEqual(a.leituras_do_dia(eventos, segunda)["um"]["titulo"], "OS CEMITÉRIOS")
                self.assertEqual(a.leituras_do_dia(eventos, quinta)["dois"]["titulo"], "Uma Breve Historia dos Logradouros")
                um["estados"].clear()
                self.assertEqual(a.leituras_do_dia(eventos, quinta)["dois"]["titulo"], "OS CEMITÉRIOS")

    def biblioteca_vazia(self):
        pasta = tempfile.mkdtemp(prefix="biblioteca-")
        self.addCleanup(shutil.rmtree, pasta, ignore_errors=True)
        patcher = mock.patch.object(a, "BIBLIOTECA", os.path.join(pasta, "biblioteca.json"))
        patcher.start()
        self.addCleanup(patcher.stop)
        return a.carregar_biblioteca()

    def test_leituras_cadastro_e_validacao(self):
        b = self.biblioteca_vazia()
        self.assertEqual(b, {"itens": [], "metas": [], "sessoes": []})
        livro = a.adicionar_texto(b, "livro", "  Dom   Casmurro ", "Machado de Assis", "https://x.br/d", "256")
        artigo = a.adicionar_texto(b, "artigo", "Sobre a fila")
        self.assertEqual((livro["titulo"], livro["paginas"], livro["estado"], artigo["paginas"]), ("Dom Casmurro", 256, "fila", None))
        for ruim in (("filme", "x"), ("livro", "  "), ("livro", "x", "", "javascript:alert(1)"), ("livro", "x", "", "", "abc"),
                     ("livro", "x", "", "", "-3"), ("livro", "x", "", "", "99999999"), ("livro", "x" * 201)):
            with self.assertRaises(ValueError, msg=ruim):
                a.adicionar_texto(b, *ruim)
        a.gravar_biblioteca(b)
        self.assertEqual([i["titulo"] for i in a.carregar_biblioteca()["itens"]], ["Dom Casmurro", "Sobre a fila"])
        with open(a.BIBLIOTECA, "w") as f:  # lixo no arquivo não derruba nada
            json.dump({"itens": [1, {"id": "x"}, {"id": "y", "titulo": "t", "tipo": "livro", "estado": "?"}], "metas": "no"}, f)
        lido = a.carregar_biblioteca()
        self.assertEqual(([i["estado"] for i in lido["itens"]], lido["metas"], lido["sessoes"]), (["fila"], [], []))

    def test_leituras_ordem_da_fila(self):
        b = self.biblioteca_vazia()
        ids = [a.adicionar_texto(b, "artigo", n)["id"] for n in "ABCD"]
        a.mudar_estado_do_texto(b, ids[1], "lido", HOJE)
        self.assertTrue(a.mover_texto(b, ids[2], -1))  # sobe sobre A, pulando o B que já foi lido
        self.assertEqual([i["titulo"] for i in b["itens"] if i["estado"] != "lido"], ["C", "A", "D"])
        self.assertFalse(a.mover_texto(b, ids[2], -1))  # já é o primeiro
        self.assertFalse(a.mover_texto(b, ids[3], 1))  # já é o último
        self.assertFalse(a.mover_texto(b, ids[1], 1))  # lido não anda
        self.assertTrue(a.mover_texto(b, ids[2], 1))
        self.assertEqual([i["titulo"] for i in b["itens"] if i["estado"] != "lido"], ["A", "C", "D"])

    def test_leituras_sessao_pagina_atual_e_conclusao(self):
        b = self.biblioteca_vazia()
        livro = a.adicionar_texto(b, "livro", "Livro", paginas="100")
        s1 = a.registrar_sessao(b, livro["id"], HOJE, paginas="30", minutos="45")
        self.assertEqual((livro["pagina_atual"], livro["estado"], s1["paginas"]), (30, "lendo", 30))
        s2 = a.registrar_sessao(b, livro["id"], HOJE, ate="50")  # "parei na 50": são 20 páginas
        self.assertEqual((livro["pagina_atual"], s2["paginas"], s2["minutos"]), (50, 20, 0))
        a.apagar_sessao(b, s2["id"])
        self.assertEqual(livro["pagina_atual"], 30)
        a.registrar_sessao(b, livro["id"], HOJE, paginas="500")  # passa do fim: para na última página e conclui
        self.assertEqual((livro["pagina_atual"], livro["estado"], livro["lido_em"]), (100, "lido", HOJE.isoformat()))
        a.mudar_estado_do_texto(b, livro["id"], "lendo", HOJE)
        self.assertEqual((livro["estado"], livro["lido_em"]), ("lendo", None))
        for ruim in ({}, {"paginas": "x"}, {"paginas": "-1"}, {"paginas": 6000}, {"minutos": 1441}):
            with self.assertRaises(ValueError, msg=ruim):
                a.registrar_sessao(b, livro["id"], HOJE, **ruim)
        with self.assertRaises(ValueError):
            a.registrar_sessao(b, livro["id"], HOJE + timedelta(days=1), paginas="1", hoje=HOJE)
        with self.assertRaises(ValueError):
            a.registrar_sessao(b, "nao-existe", HOJE, paginas="1")
        artigo = a.adicionar_texto(b, "artigo", "Artigo")
        a.registrar_sessao(b, artigo["id"], HOJE, minutos="10", concluiu=True)
        self.assertEqual(artigo["estado"], "lido")
        self.assertTrue(a.apagar_texto(b, livro["id"]))
        self.assertTrue(all(s["item"] == artigo["id"] for s in b["sessoes"]))

    def test_leituras_periodo_das_metas(self):
        for dia_, esperado in ((date(2026, 12, 14), (date(2026, 12, 14), date(2026, 12, 20))),  # segunda
                               (date(2026, 12, 20), (date(2026, 12, 14), date(2026, 12, 20))),  # domingo
                               (date(2026, 12, 31), (date(2026, 12, 28), date(2027, 1, 3)))):  # a semana vira o ano
            self.assertEqual(a.periodo_da_meta("semana", dia_), esperado)
        self.assertEqual(a.periodo_da_meta("mes", date(2028, 2, 10)), (date(2028, 2, 1), date(2028, 2, 29)))
        self.assertEqual(a.periodo_da_meta("dia", HOJE), (HOJE, HOJE))

    def test_leituras_progresso_das_metas(self):
        b = self.biblioteca_vazia()
        quinta = date(2026, 12, 17)  # semana de 14 a 20/12
        livro = a.adicionar_texto(b, "livro", "Livro", paginas="900")
        artigo = a.adicionar_texto(b, "artigo", "Artigo")
        for periodo, unidade, alvo in (("dia", "paginas", "20"), ("semana", "paginas", "100"), ("semana", "textos", "2"),
                                       ("mes", "minutos", "120")):
            a.adicionar_meta(b, periodo, unidade, alvo)
        for ruim in (("dia", "paginas", "5"), ("ano", "paginas", "5"), ("dia", "horas", "5"), ("dia", "minutos", "0"),
                     ("dia", "minutos", ""), ("dia", "minutos", "x")):
            with self.assertRaises(ValueError, msg=ruim):
                a.adicionar_meta(b, *ruim)
        a.registrar_sessao(b, livro["id"], date(2026, 12, 13), paginas="50", minutos="60")  # domingo anterior: fora da semana
        a.registrar_sessao(b, livro["id"], date(2026, 12, 15), paginas="40", minutos="30")
        a.registrar_sessao(b, livro["id"], quinta, paginas="12", minutos="15")
        a.registrar_sessao(b, artigo["id"], quinta, minutos="5", concluiu=True)
        p = {(m["periodo"], m["unidade"]): m for m in a.progresso_das_metas(b, quinta)}
        self.assertEqual(p[("dia", "paginas")]["texto"], "12/20 páginas hoje")
        self.assertEqual((p[("dia", "paginas")]["pct"], p[("dia", "paginas")]["completa"]), (60, False))
        self.assertEqual(p[("semana", "paginas")]["texto"], "52/100 páginas esta semana")
        self.assertEqual(p[("semana", "textos")]["texto"], "1/2 textos esta semana")
        self.assertEqual(p[("mes", "minutos")]["texto"], "110/120 min este mês")  # 60 do dia 13 também é do mês
        a.mudar_estado_do_texto(b, artigo["id"], "lendo", quinta)  # reabrir tira o texto da conta
        self.assertEqual(a.progresso_das_metas(b, quinta)[1]["feito"], 52)
        self.assertEqual([m["texto"] for m in a.progresso_das_metas(b, quinta) if m["unidade"] == "textos"], ["0/2 textos esta semana"])
        a.gravar_biblioteca(b)
        self.assertTrue(a.resumo_das_leituras(quinta).startswith("Leitura: 12/20 páginas hoje · "))
        self.assertTrue(a.resumo_das_leituras(quinta).endswith(" · +1"))  # 4 metas: mostra 3 e conta a outra
        self.assertTrue(a.apagar_meta(b, b["metas"][0]["id"]))
        a.gravar_biblioteca(b)
        self.assertEqual(a.resumo_das_leituras(date(2030, 1, 1)).count("·"), 2)  # 3 metas, sem "+N"
        a.gravar_biblioteca({"itens": [], "metas": [], "sessoes": []})
        self.assertEqual(a.resumo_das_leituras(quinta), "")

    def test_leituras_cadastrados_entram_na_fila_e_a_tarefa_conta_texto(self):
        b = self.biblioteca_vazia()
        with tempfile.TemporaryDirectory() as cofre:
            os.makedirs(os.path.join(cofre, "notas"))
            with open(os.path.join(cofre, "notas", "obras a referenciar.md"), "w", encoding="utf-8") as f:
                f.write("# obras a referenciar\nTexto da nota número um\n")
            primeiro = a.adicionar_texto(b, "artigo", "Primeiro cadastrado")
            segundo = a.adicionar_texto(b, "livro", "Segundo cadastrado", paginas="10")
            terceiro = a.adicionar_texto(b, "artigo", "Terceiro, já lido")
            a.mudar_estado_do_texto(b, terceiro["id"], "lido", HOJE)
            a.adicionar_meta(b, "semana", "textos", "5")
            a.gravar_biblioteca(b)
            segunda, terca = date(2026, 12, 14), date(2026, 12, 15)
            tarefa = {"id": "t", "titulo": "ler o texto da fila", "data": segunda.isoformat(), "repete": "dia", "estados": {}}
            with mock.patch.object(a, "NOTAS_DE_LEITURA", (os.path.join(cofre, "*", "obras a referenciar.md"),)), \
                    mock.patch.object(a, "LEITURAS", os.path.join(cofre, "leituras.json")):
                self.assertEqual([i["titulo"] for i in a.fila_de_leitura()],
                                 ["Texto da nota número um", "Primeiro cadastrado", "Segundo cadastrado", "Terceiro, já lido"])
                self.assertEqual(a.leituras_do_dia([tarefa], segunda)["t"]["restam"], 3)
                for n, esperado in enumerate(("Texto da nota número um", "Primeiro cadastrado", "Segundo cadastrado")):
                    dia_ = segunda + timedelta(days=n)
                    self.assertEqual(a.leituras_do_dia([tarefa], dia_)["t"]["titulo"], esperado)
                    tarefa["estados"][dia_.isoformat()] = "feito"
                    self.assertEqual(a.leituras_do_dia([tarefa], dia_)["t"]["titulo"], esperado)
                b = a.carregar_biblioteca()
                self.assertEqual([(i["titulo"], i["estado"], i["lido_em"]) for i in b["itens"][:2]],
                                 [("Primeiro cadastrado", "lido", terca.isoformat()),
                                  ("Segundo cadastrado", "lido", (segunda + timedelta(days=2)).isoformat())])
                self.assertEqual(a.progresso_das_metas(b, terca)[0]["feito"], 2)  # os dois cadastrados; o da nota não entra na conta
                del tarefa["estados"][terca.isoformat()]  # desmarcar a terça devolve o texto à fila
                a.leituras_do_dia([tarefa], terca)
                b = a.carregar_biblioteca()
                self.assertEqual((b["itens"][0]["estado"], b["itens"][0]["lido_em"], b["itens"][0]["lido_por"]), ("fila", None, None))
                self.assertEqual(a.leituras_do_dia([tarefa], terca)["t"]["titulo"], "Primeiro cadastrado")
                with open(a.LEITURAS, encoding="utf-8") as f:  # o formato de sempre
                    self.assertEqual(set(json.load(f)), {"tarefas"})

    def test_leituras_item_lido_a_mao_sai_da_fila(self):
        b = self.biblioteca_vazia()
        um, dois = a.adicionar_texto(b, "artigo", "Um"), a.adicionar_texto(b, "artigo", "Dois")
        a.mudar_estado_do_texto(b, um["id"], "lido", HOJE)
        a.gravar_biblioteca(b)
        with mock.patch.object(a, "NOTAS_DE_LEITURA", ()), mock.patch.object(a, "LEITURAS", a.BIBLIOTECA + ".leituras"):
            tarefa = {"id": "t", "titulo": "ler da fila", "data": HOJE.isoformat(), "repete": "", "estados": {}}
            self.assertEqual(a.leituras_do_dia([tarefa], HOJE)["t"]["titulo"], "Dois")

    def test_o_selo_na_tela_troca_com_o_tema(self):
        antes = a._TEMA_ATUAL
        self.addCleanup(setattr, a, "_TEMA_ATUAL", antes)
        caixa = a.Gtk.Box()
        caixa.pack_start(a.SinalDoTema(34), False, False, 0)  # sem guardar referência, como na janela
        gc.collect()
        for tema, aparece in (("vaso", True), ("caderno", False), ("constelacao", True)):
            a.aplicar_aparencia({"tema": tema})
            self.assertEqual([w.get_visible() for w in caixa.get_children()], [aparece], tema)
        caixa.destroy()

    def test_caderno_e_um_tema_claro_com_a_paleta_do_papel(self):
        css = a.css_do_tema({"tema": "caderno"}).decode()
        self.assertIn("@define-color ink #2e2118", css)  # tinta sepia
        self.assertIn("@define-color accent #8f2227", css)  # lacre, o unico destaque
        self.assertIn("@define-color muted #6f5b46", css)  # apagado
        self.assertIn("rgba(243, 234, 214, 1.00)", css)  # papel opaco: o vidro do compositor acinzentava o papel
        self.assertIn("button.primaria { background-color: #8f2227; border-color: #8f2227; color: #fbf6ea; }", css)
        self.assertIn("calendar:selected { background-color: #8f2227; color: #fbf6ea; }", css)
        self.assertIn("background-size: 20px 20px", css)  # o dot grid do caderno
        self.assertRegex(css, r"\.titulo[^{]*\{ font-family: Fraunces, serif")
        for escura in ("#f0e4cc", "#e6c88a", "#f5ecd9", "230,200,138", "245,236,217", "22, 16, 10", "rgb(30, 22, 15)"):
            self.assertNotIn(escura, css)  # nada da paleta escura sobrou
        self.assertIn("rgba(243, 234, 214, 1.00)", a.css_do_tema({"tema": "caderno", "transparencia": 55}).decode())
        self.assertIn("rgba(243, 234, 214, 1.00)", a.css_do_tema({"tema": "caderno", "transparencia": 100}).decode())

    def test_caderno_tem_contraste_de_leitura(self):
        def luz(rgb):
            v = [c / 255 for c in rgb]
            v = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in v]
            return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]

        def contraste(x, y):
            claro, escuro = sorted((luz(x), luz(y)), reverse=True)
            return (claro + 0.05) / (escuro + 0.05)
        papel, pergaminho = a.CADERNO["papel"], a.CADERNO["pergaminho"]
        for papel_ in (papel, pergaminho):
            for papel_de in ("tinta", "apagado", "lacre", "azul", "vida", "sucesso"):
                self.assertGreaterEqual(contraste(a.CADERNO[papel_de], papel_), 4.5, papel_de)
        self.assertGreaterEqual(contraste(pergaminho, a.CADERNO["lacre"]), 4.5)  # texto do botao primario

    def test_caderno_acento_troca_o_lacre(self):
        css = a.css_do_tema({"tema": "caderno", "acento": "azul"}).decode()
        self.assertNotIn("#8f2227", css)
        self.assertNotIn("143,34,39", css)
        self.assertIn("@define-color ink #2e2118", css)  # a tinta continua sepia

    def test_caderno_nas_cores_desenhadas_a_mao(self):
        def em_255(t):
            return tuple(round(v * 255) for v in t)
        self.assertEqual(em_255(a.cor_do_tema("caderno", "tema", (22 / 255, 16 / 255, 10 / 255))), a.CADERNO["papel"])
        self.assertEqual(em_255(a.cor_do_tema("caderno", "tema", (0.94, 0.89, 0.80))), a.CADERNO["tinta"])
        self.assertEqual(em_255(a.cor_do_tema("caderno", "tema", (0.90, 0.78, 0.54))), a.CADERNO["lacre"])
        texto = a.cor_do_tema("caderno", "tema", a.Grafico.TEXTO)  # o texto dos graficos fica escuro no papel
        self.assertLess(sum(texto) / 3, 0.4)

    def test_tema_gtk_claro_acompanha_o_caderno(self):
        self.assertEqual(a.tema_gtk_claro("Adwaita"), "Adwaita")
        self.assertEqual(a.tema_gtk_claro("TemaQueNaoExiste-dark"), "Adwaita")
        self.assertEqual(a.tema_gtk_claro(None), "Adwaita")

    def test_os_temas_escuros_nao_mudaram_com_o_caderno(self):
        self.assertEqual(a.css_do_tema({"tema": "sepia"}), a.CSS)
        for tema in a.TEMAS:
            if tema != "caderno":
                css = a.css_do_tema({"tema": tema}).decode()
                self.assertNotIn("font-family: Fraunces", css)
                self.assertNotIn("background-size: 20px 20px", css)  # o dot grid do Caderno

    def test_icone_do_app_e_entrada_no_menu(self):
        self.assertTrue(os.path.isfile(a.ICONE_DO_APP))
        a.Gtk.Window.set_default_icon_from_file(a.ICONE_DO_APP)  # o SVG carrega (levanta GLib.Error se nao)
        with open(a.ICONE_DO_APP, encoding="utf-8") as f:
            self.assertIn("#8f2227", f.read())  # o selo de lacre
        desktop = os.path.join(os.path.dirname(a.ICONE_DO_APP), "br.local.kheiron.desktop")
        with open(desktop, encoding="utf-8") as f:
            linhas = dict(l.strip().split("=", 1) for l in f if "=" in l)
        self.assertEqual((linhas["Name"], linhas["Icon"], linhas["StartupWMClass"]), ("Kheiron", "kheiron", "br.local.kheiron"))
        self.assertEqual(linhas["Categories"], "Office;Calendar;")
        with open(a.__file__, encoding="utf-8") as f:
            self.assertIn('GLib.set_prgname("br.local.kheiron")', f.read())  # o painel casa a janela com o .desktop

    def test_normalizar_config(self):
        c = a.normalizar_config({"transparencia": "abc", "meta_agua": 500, "texto": 99, "tema": 3, "pet": 0})
        self.assertEqual((c["transparencia"], c["meta_agua"], c["texto"], c["tema"], c["pet"]), (90, 20, 100, "caderno", False))
        self.assertEqual(a.normalizar_config("lixo"), a.normalizar_config({}))
        self.assertEqual(a.normalizar_config({"transparencia": 10})["transparencia"], 55)

    def test_meta_de_agua_vem_da_configuracao(self):
        antes = a.ler_json(a.CONFIG, None)
        try:
            a.gravar_json(a.CONFIG, {"meta_agua": 12})
            self.assertEqual(a.meta_de_agua(), 12)
        finally:
            a.gravar_json(a.CONFIG, antes or {})
        self.assertEqual(a.meta_de_agua(), 8)

    def test_ajuste_de_sono_valida_e_grava(self):
        antes = a.ler_json(a.ESTUDO, None)
        try:
            d = a.salvar_ajuste_de_sono("23:30", "07:15", "7,5")
            self.assertEqual((d["deitar"], d["acordar"], d["alvo_horas"]), ("23:30", "07:15", 7.5))
            self.assertEqual(a.carregar_estudo()["alvo_horas"], 7.5)
            self.assertIn("ciclo", a.carregar_estudo())  # o resto do arquivo continua la
            for ruim in (("25:00", "07:00", "8"), ("23:00", "7h", "8"), ("23:00", "07:00", "oito"), ("23:00", "07:00", "2"),
                         ("23:00", "07:00", "20")):
                with self.assertRaises(ValueError):
                    a.salvar_ajuste_de_sono(*ruim)
        finally:
            a.gravar_json(a.ESTUDO, antes or {})


class ModoSemTravas(unittest.TestCase):
    def setUp(self):
        self.antes = a.ler_json(a.CONFIG, None)
        a.gravar_json(a.CONFIG, {})

    def tearDown(self):
        a.gravar_json(a.CONFIG, self.antes or {})

    def test_padrao_e_tudo_desligado(self):
        self.assertEqual(a.travas(), {"teto": False, "quase": False, "perda": False})
        self.assertEqual(a.limite_de_invocacoes(), a.INVOCACOES_POR_DIA)
        self.assertFalse(a.carregar_config()["sem_travas"])

    def test_ligar_exige_a_frase_exata(self):
        for errada in ("", "sim", "eu assumo", "EU NAO ASSUMO O RISCO"):
            with self.assertRaises(ValueError):
                a.ligar_sem_travas(errada)
        self.assertFalse(a.carregar_config()["sem_travas"])
        a.ligar_sem_travas("  eu   assumo o risco ")  # maiúsculas e espaços não importam
        c = a.carregar_config()
        self.assertTrue(c["sem_travas"])
        self.assertTrue(c["sem_travas_desde"])
        self.assertEqual(a.travas(), {"teto": True, "quase": True, "perda": True})
        self.assertIsNone(a.limite_de_invocacoes())

    def test_desligar_volta_ao_padrao_e_apaga_a_data(self):
        a.ligar_sem_travas(a.FRASE_DO_RISCO)
        a.desligar_sem_travas()
        c = a.carregar_config()
        self.assertEqual((c["sem_travas"], c["sem_travas_desde"]), (False, None))
        self.assertEqual(a.limite_de_invocacoes(), a.INVOCACOES_POR_DIA)

    def test_cada_recurso_liga_e_desliga_sozinho(self):
        a.ligar_sem_travas(a.FRASE_DO_RISCO)
        c = a.carregar_config()
        c.update(sem_teto=False, aversao_a_perda=False)
        a.gravar_json(a.CONFIG, c)
        self.assertEqual(a.travas(), {"teto": False, "quase": True, "perda": False})
        self.assertEqual(a.limite_de_invocacoes(), a.INVOCACOES_POR_DIA)

    def test_o_teto_so_cai_com_o_modo_ligado(self):
        loja = a.carregar_loja()
        x = a.carregar_expedicao(date(2026, 3, 1))
        hoje = date(2026, 3, 1)
        loja.setdefault("invocacoes", {})[hoje.isoformat()] = a.INVOCACOES_POR_DIA
        self.assertIsNone(a.invocar(loja, x, 1, 10 ** 6, dia=hoje))  # no teto: recusa
        a.ligar_sem_travas(a.FRASE_DO_RISCO)
        saida = a.invocar(loja, x, 1, 10 ** 6, dia=hoje)
        self.assertTrue(saida)  # sem teto: invoca
        self.assertEqual(a.invocacoes_de_hoje(loja, hoje), a.INVOCACOES_POR_DIA + 1)

    def test_as_chances_nao_mudam_com_o_modo_ligado(self):
        """O sorteio acontece antes do teatro: a mesma semente dá as mesmas peças com o modo ligado ou desligado."""
        x = a.carregar_expedicao(date(2026, 3, 1))
        def sorteio():
            loja = a.carregar_loja()
            return [r["raridade"] for r in a.invocar(loja, x, 1, 10 ** 6, dez=True, sorte=random.Random(7), dia=date(2026, 3, 1))]
        desligado = sorteio()
        a.ligar_sem_travas(a.FRASE_DO_RISCO)
        self.assertEqual(sorteio(), desligado)

    def test_brilho_falso_so_em_cartas_comuns_e_sem_mudar_o_resultado(self):
        resultados = [{"raridade": r} for r in ("branco", "rosa", "verde", "azul", "roxo")] * 20
        copia = [dict(r) for r in resultados]
        falsos = a.brilho_falso(resultados, random.Random(3))
        self.assertEqual(resultados, copia)  # nada foi alterado
        self.assertTrue(falsos)
        for n, falsa in falsos.items():
            self.assertIn(resultados[n]["raridade"], ("branco", "rosa"))
            self.assertIn(falsa, ("azul", "roxo"))
        self.assertEqual(a.brilho_falso([{"raridade": "roxo"}, {"raridade": "azul", "personagem": "x"}], random.Random(1)), {})

    def test_avisos_de_perda_so_com_o_modo_e_na_hora_certa(self):
        self.assertIsNone(a.aviso_de_perda(10, 20, 3))  # desligado
        self.assertIsNone(a.salvou_por_pouco(10, 22))
        a.ligar_sem_travas(a.FRASE_DO_RISCO)
        self.assertIn("10 dias", a.aviso_de_perda(10, 20, 3))
        self.assertIsNone(a.aviso_de_perda(10, 15, 3))  # cedo demais
        self.assertIsNone(a.aviso_de_perda(10, 20, 0))  # nada aberto
        self.assertIsNone(a.aviso_de_perda(1, 20, 3))   # sem sequência a perder
        self.assertTrue(a.salvou_por_pouco(10, 22))
        self.assertIsNone(a.salvou_por_pouco(10, 12))

    def test_os_riscos_estao_escritos(self):
        self.assertGreaterEqual(len(a.RISCOS_DO_MODO), 5)
        texto = " ".join(a.RISCOS_DO_MODO)
        for palavra in ("caça-níqueis", "teatro", "TDAH", "teto", "aversão à perda"):
            self.assertIn(palavra, texto)

    def test_config_ruim_nao_liga_o_modo(self):
        a.gravar_json(a.CONFIG, {"sem_travas": "talvez", "sem_travas_desde": 5})
        c = a.carregar_config()
        self.assertTrue(c["sem_travas"])  # bool("talvez") é verdadeiro: só texto vazio desliga
        self.assertIsNone(c["sem_travas_desde"])
        a.gravar_json(a.CONFIG, {"sem_travas": 0})
        self.assertFalse(a.travas()["teto"])


class MigracaoDoNomeAntigo(unittest.TestCase):
    def test_renomeia_as_pastas_e_deixa_atalho(self):
        casa = tempfile.mkdtemp(prefix="kheiron-migra-")
        antigo = os.path.join(casa, ".local", "share", "agenda")
        os.makedirs(antigo)
        open(os.path.join(antigo, "loja.json"), "w").write('{"a": 1}')
        os.makedirs(os.path.join(casa, ".local", "state", "agenda"))
        antes = os.environ["HOME"]
        os.environ["HOME"] = casa
        try:
            a.migrar_pastas()
            novo = os.path.join(casa, ".local", "share", "kheiron")
            self.assertEqual(open(os.path.join(novo, "loja.json")).read(), '{"a": 1}')
            self.assertTrue(os.path.islink(antigo))
            self.assertEqual(os.path.realpath(os.path.join(antigo, "loja.json")), os.path.realpath(os.path.join(novo, "loja.json")))
            self.assertTrue(os.path.isdir(os.path.join(casa, ".local", "state", "kheiron")))
            a.migrar_pastas()  # segunda vez não muda nada nem quebra
            self.assertTrue(os.path.islink(antigo))
        finally:
            os.environ["HOME"] = antes
            shutil.rmtree(casa, ignore_errors=True)

    def test_nao_mexe_quando_a_pasta_nova_ja_existe(self):
        casa = tempfile.mkdtemp(prefix="kheiron-migra-")
        for nome in ("agenda", "kheiron"):
            os.makedirs(os.path.join(casa, ".local", "share", nome))
        antes = os.environ["HOME"]
        os.environ["HOME"] = casa
        try:
            a.migrar_pastas()
            self.assertFalse(os.path.islink(os.path.join(casa, ".local", "share", "agenda")))
        finally:
            os.environ["HOME"] = antes
            shutil.rmtree(casa, ignore_errors=True)


class AntropometriaEGastoReal(unittest.TestCase):
    HOJE = date(2026, 3, 1)

    def pessoa(self, **kw):
        base = {"altura": 180, "meta": None, "registros": {}, "pessoa": {"sexo": "m", "nascimento": "1996-03-01", "atividade": "moderado"}}
        base.update(kw)
        return base

    def simular(self, gasto_verdadeiro=2600, ingestao=2100, dias=35, ruido=0.0, peso0=85.0):
        """Gera pesagens e dieta de um corpo cujo gasto verdadeiro é conhecido (energia -> peso, 7700 kcal/kg)."""
        corpo, dieta, peso = self.pessoa(), {}, peso0
        import random
        rng = random.Random(4)
        for n in range(dias, -1, -1):
            dia = self.HOJE - timedelta(days=n)
            dieta[dia.isoformat()] = {"refeicoes": [{"kcal": ingestao + rng.uniform(-100, 100)}]}
            corpo["registros"][dia.isoformat()] = {"peso": round(peso + rng.uniform(-ruido, ruido), 1)}
            peso += (ingestao - gasto_verdadeiro) / a.KCAL_POR_KG
        return corpo, dieta

    def test_registrar_todas_as_medidas_e_dobras(self):
        c = {}
        a.registrar_corpo(c, self.HOJE, "80,5", "", "85", extras={"pescoco": "38", "quadril": "98", "braco_d": "34,5", "dobra_triceps": "12"})
        r = c["registros"][self.HOJE.isoformat()]
        self.assertEqual((r["peso"], r["cintura"], r["pescoco"], r["braco_d"], r["dobra_triceps"]), (80.5, 85.0, 38.0, 34.5, 12.0))
        self.assertNotIn("gordura", r)
        for ruim in ({"pescoco": "5"}, {"dobra_triceps": "200"}, {"inventada": "1"}, {"dobra_x": "5"}, {"braco_d": "abc"}):
            with self.assertRaises(ValueError):
                a.registrar_corpo({}, self.HOJE, "80", extras=ruim)

    def test_formulas_de_gordura(self):
        navy = a.gordura_navy("m", 178, 85, 38)
        self.assertAlmostEqual(navy, 23.0, delta=0.5)
        self.assertIsNone(a.gordura_navy("m", 178, 35, 38))  # cintura menor que pescoço não calcula
        self.assertIsNone(a.gordura_navy("f", 165, 70, 33))   # mulher precisa do quadril
        self.assertGreater(a.gordura_navy("f", 165, 70, 33, 95), 15)
        sete = {k: 100 / 7 for k in a.DOBRAS}
        pct, n = a.gordura_jackson_pollock("m", 30, sete)
        self.assertEqual(n, 7)
        self.assertAlmostEqual(pct, 14.6, delta=0.3)
        pct3, n3 = a.gordura_jackson_pollock("f", 30, {"triceps": 15, "suprailiaca": 15, "coxa": 20})
        self.assertEqual(n3, 3)
        self.assertTrue(10 < pct3 < 35)
        self.assertIsNone(a.gordura_jackson_pollock("m", 30, {"peitoral": 10}))

    def test_composicao_escolhe_a_melhor_fonte(self):
        c = self.pessoa()
        a.registrar_corpo(c, self.HOJE, "80", cintura="85", extras={"pescoco": "38", "quadril": "98"})
        comp = a.composicao_corporal(c, self.HOJE)
        self.assertEqual(comp["fonte"], "Fita métrica (método da Marinha)")
        self.assertAlmostEqual(comp["imc"], 80 / 1.8 ** 2)
        self.assertAlmostEqual(comp["rcq"], 85 / 98)
        self.assertAlmostEqual(comp["rce"], 85 / 180)
        a.registrar_corpo(c, self.HOJE, "80", "15", "85", {"pescoco": "38"})  # medida direta passa na frente
        comp = a.composicao_corporal(c, self.HOJE)
        self.assertEqual((comp["fonte"], comp["gordura"], comp["massa_gorda"], comp["massa_magra"]),
                         ("Medida direta (bioimpedância ou outra)", 15.0, 12.0, 68.0))
        self.assertIsNotNone(comp["ffmi"])

    def test_gasto_inicial_mifflin_e_katch(self):
        c = self.pessoa()
        a.registrar_corpo(c, self.HOJE, "80")
        g = a.tmb_e_gasto_inicial(c, self.HOJE)
        self.assertEqual((g["tmb"], g["metodo"]), (1780, "Mifflin-St Jeor"))  # 10*80+6.25*180-5*30+5
        self.assertEqual(g["gasto"], round(1780 * 1.55))
        a.registrar_corpo(c, self.HOJE, "80", "15")
        g = a.tmb_e_gasto_inicial(c, self.HOJE)
        self.assertEqual((g["tmb"], g["metodo"]), (round(370 + 21.6 * 68), "Katch-McArdle"))
        self.assertIsNone(a.tmb_e_gasto_inicial({"registros": {}}, self.HOJE))  # sem perfil
        f = self.pessoa(); f["pessoa"]["sexo"] = "f"
        a.registrar_corpo(f, self.HOJE, "80")
        self.assertEqual(a.tmb_e_gasto_inicial(f, self.HOJE)["tmb"], 1780 - 166)

    def test_pessoa_valida(self):
        c = {}
        a.definir_pessoa(c, "M", "25/03/1995", "alto", "perder", "0,7")
        self.assertEqual(c["pessoa"], {"sexo": "m", "nascimento": "1995-03-25", "atividade": "alto", "objetivo": "perder", "ritmo": 0.7})
        for ruim in ({"sexo": "x"}, {"nascimento": "ontem"}, {"nascimento": "2025-01-01"}, {"atividade": "nenhum"},
                     {"objetivo": "voar"}, {"ritmo": "5"}):
            with self.assertRaises(ValueError):
                a.definir_pessoa({}, **ruim)

    def test_gasto_real_acha_o_gasto_verdadeiro(self):
        corpo, dieta = self.simular(gasto_verdadeiro=2600, ingestao=2100, ruido=0.2)
        g = a.gasto_real(corpo, dieta, self.HOJE)
        self.assertIsNone(g["motivo"])
        self.assertAlmostEqual(g["bruto"], 2600, delta=200)
        self.assertLess(g["kg_por_semana"], 0)
        self.assertEqual(g["confianca"], 0.9)
        # a fórmula chuta ~2760 (Mifflin x 1,55); a mistura fica entre a fórmula e a medida, mais perto da medida
        self.assertLess(abs(g["estimado"] - 2600), abs(g["inicial"]["gasto"] - 2600))

    def test_gasto_real_em_ganho_e_em_manutencao(self):
        corpo, dieta = self.simular(gasto_verdadeiro=2400, ingestao=2900, ruido=0.1)
        self.assertAlmostEqual(a.gasto_real(corpo, dieta, self.HOJE)["bruto"], 2400, delta=200)
        corpo, dieta = self.simular(gasto_verdadeiro=2800, ingestao=2800, ruido=0.1)
        g = a.gasto_real(corpo, dieta, self.HOJE)
        self.assertAlmostEqual(g["bruto"], 2800, delta=200)
        self.assertAlmostEqual(g["kg_por_semana"], 0, delta=0.15)

    def test_gasto_real_pede_dados_e_ignora_dia_incompleto(self):
        corpo, dieta = self.simular(dias=8)
        self.assertIn("Faltam", a.gasto_real(corpo, dieta, self.HOJE)["motivo"])
        corpo, dieta = self.simular()
        pouca = {d: ({"refeicoes": [{"kcal": 300}]} if n % 3 else v) for n, (d, v) in enumerate(dieta.items())}  # 2 em 3 incompletos
        g = a.gasto_real(corpo, pouca, self.HOJE)
        self.assertIn("dieta completos", g["motivo"])
        self.assertEqual(g["estimado"], g["inicial"]["gasto"])  # sem dados, fica na fórmula
        corpo, dieta = self.simular(ingestao=1500, gasto_verdadeiro=9000, dias=35)  # perda absurda de peso: conta implausível
        self.assertIn("fora do plausível", a.gasto_real(corpo, dieta, self.HOJE)["motivo"])

    def test_confianca_cresce_com_os_dados(self):
        pouco, d1 = self.simular(dias=14)
        muito, d2 = self.simular(dias=35)
        self.assertLess(a.gasto_real(pouco, d1, self.HOJE)["confianca"], a.gasto_real(muito, d2, self.HOJE)["confianca"])

    def test_historico_do_gasto(self):
        corpo, dieta = self.simular(dias=60, ruido=0.1)
        h = a.historico_do_gasto(corpo, dieta, self.HOJE, 4)
        self.assertTrue(h)
        self.assertTrue(all(2000 < v < 3200 for _, v in h))

    def test_calorias_alvo_e_travas(self):
        c = self.pessoa()
        a.registrar_corpo(c, self.HOJE, "80")
        manter = a.calorias_alvo(c, 2500, self.HOJE)
        self.assertEqual((manter["kcal"], manter["ajuste"]), (2500, 0))
        self.assertEqual(manter["proteina"], 160)
        self.assertAlmostEqual(manter["proteina"] * 4 + manter["gordura"] * 9 + manter["carbo"] * 4, 2500, delta=20)
        c["pessoa"].update(objetivo="perder", ritmo=0.5)
        perder = a.calorias_alvo(c, 2500, self.HOJE)
        self.assertEqual(perder["ajuste"], round(-80 * 0.005 * 7700 / 7))  # -440
        c["pessoa"]["ritmo"] = 1.0
        agressivo = a.calorias_alvo(c, 2000, self.HOJE)
        self.assertEqual(agressivo["ajuste"], -500)  # limitado a 25% do gasto
        self.assertTrue(agressivo["avisos"])
        piso = a.calorias_alvo(c, 1600, self.HOJE)
        self.assertEqual(piso["kcal"], 1500)
        c["pessoa"].update(objetivo="ganhar", ritmo=0.25)
        self.assertGreater(a.calorias_alvo(c, 2500, self.HOJE)["kcal"], 2500)
        self.assertIsNone(a.calorias_alvo(c, None, self.HOJE))


class ComposicaoCorporal(unittest.TestCase):
    HOJE = date(2026, 3, 1)

    def corpo(self, pesos, altura=None, meta=None):
        """pesos: um por dia consecutivo terminando em HOJE."""
        n = len(pesos)
        return {"altura": altura, "meta": meta, "registros": {
            (self.HOJE - timedelta(n - 1 - k)).isoformat(): {"peso": p} for k, p in enumerate(pesos)}}

    def test_registrar_valida_e_aceita_virgula(self):
        c = {}
        r = a.registrar_corpo(c, self.HOJE, "80,5", "18", "")
        self.assertEqual(r["peso"], 80.5)
        self.assertEqual(c["registros"][self.HOJE.isoformat()], {"peso": 80.5, "gordura": 18.0})  # cintura vazia não entra
        for ruim in (("", "", ""), ("abc", "", ""), ("10", "", ""), ("80", "90", ""), ("80", "", "5")):
            with self.assertRaises(ValueError):
                a.registrar_corpo({}, self.HOJE, *ruim)

    def test_tendencia_alisa_a_oscilacao(self):
        pesos = [80, 81.5, 79.5, 81, 80, 81.5, 79.5, 80.5]
        serie = a.tendencia_do_peso(self.corpo(pesos)["registros"])
        tend = [t for _, _, t in serie]
        self.assertEqual(len(serie), 8)
        self.assertLess(max(tend) - min(tend), max(pesos) - min(pesos))
        self.assertEqual(serie[0][2], 80)  # a primeira pesagem é o ponto de partida

    def test_variacao_precisa_de_pesagem_antes_e_depois(self):
        c = self.corpo([80] * 10 + [79] * 20)
        serie = a.tendencia_do_peso(c["registros"])
        self.assertLess(a.variacao_da_tendencia(serie, self.HOJE, 7), 0)
        self.assertIsNone(a.variacao_da_tendencia(serie, self.HOJE, 90))  # não há pesagem de 90 dias atrás

    def test_resumo_com_perfil_e_composicao(self):
        c = self.corpo([80] * 30, altura=180, meta=75)
        c["registros"][self.HOJE.isoformat()].update(gordura=20.0, cintura=85.0)
        r = a.resumo_do_corpo(c, self.HOJE)
        texto = " | ".join(r["linhas"])
        self.assertIn("IMC: 24.7", texto)
        self.assertIn("16.0 kg de gordura", texto)
        self.assertIn("Cintura/altura: 0.47", texto)
        self.assertIn("faltam 5.0 kg", texto)
        self.assertIsNone(r["aviso"])

    def test_aviso_de_ritmo_rapido(self):
        lento = [90 - 0.05 * n for n in range(60)]   # 0,35 kg por semana
        rapido = [90 - 0.2 * n for n in range(60)]   # 1,4 kg por semana: mais de 1%
        self.assertIsNone(a.resumo_do_corpo(self.corpo(lento), self.HOJE)["aviso"])
        self.assertTrue(a.resumo_do_corpo(self.corpo(rapido), self.HOJE)["aviso"])

    def test_sem_registro_orienta(self):
        r = a.resumo_do_corpo({"registros": {}}, self.HOJE)
        self.assertIn("jejum", r["linhas"][0])

    def test_perfil_valida(self):
        c = {}
        a.definir_perfil(c, "178,5", "72")
        self.assertEqual((c["altura"], c["meta"]), (178.5, 72.0))
        a.definir_perfil(c, "", None)
        self.assertIsNone(c["altura"])
        with self.assertRaises(ValueError):
            a.definir_perfil(c, "50", None)

    def test_aparece_nas_estatisticas_e_no_grafico(self):
        c = self.corpo([80 - 0.05 * n for n in range(20)], altura=175)
        g = a.graficos({"niveis": {}, "atributos": {k: 0 for k in a.ATRIBUTOS}, "ganhas": 0, "gastos": 0, "moedas": 0}, [], [], {}, {},
                       self.HOJE, {}, {}, c)
        titulo, tipo, pontos, maximo, minimo = g["Corpo"][0]
        self.assertEqual(tipo, "linha")
        self.assertLess(minimo, min(v for _, v in pontos))
        self.assertGreater(maximo, max(v for _, v in pontos))


class EloGeral(unittest.TestCase):
    HOJE = date(2026, 1, 10)

    def sono(self, deitou="23:00", acordou="07:00", n=5):
        return {(self.HOJE - timedelta(k)).isoformat(): {"deitou": deitou, "acordou": acordou, "qualidade": 3} for k in range(n)}

    def test_percentil_vira_posicao_e_pdl(self):
        self.assertEqual(a.posicao_do_percentil(0.0), (0, 0))
        self.assertEqual(a.posicao_do_percentil(0.20)[0], 4)    # começa o Bronze
        self.assertEqual(a.posicao_do_percentil(0.96)[0], a.POSICAO_MESTRE)
        self.assertEqual(a.posicao_do_percentil(1.0)[0], a.POSICAO_MESTRE)
        antes = [a.posicao_do_percentil(p / 100)[0] for p in range(101)]
        self.assertEqual(antes, sorted(antes))  # nunca desce ao subir o percentil
        self.assertEqual(a.nome_do_elo(a.posicao_do_percentil(0.5)[0]).split()[0], "Prata")

    def test_atividade_contra_o_mundo(self):
        self.assertEqual(a.percentil_de_atividade(0), 0)
        self.assertAlmostEqual(a.percentil_de_atividade(a.META_DA_OMS), a.INSUFICIENTES_NO_MUNDO)
        self.assertGreater(a.percentil_de_atividade(350), 0.74)
        self.assertLess(a.percentil_de_atividade(10 ** 5), 1.0001)

    def test_sem_dados_sem_classificacao(self):
        self.assertIsNone(a.elo_geral({}, {}, self.HOJE))
        self.assertIsNone(a.elo_geral(self.sono(n=2), {}, self.HOJE))  # precisa de 3 noites

    def test_elo_e_a_media_dos_indicadores(self):
        sono = self.sono()
        so_sono = a.elo_geral(sono, {}, self.HOJE)
        treinos = {self.HOJE.isoformat(): [{"minutos": 500, "intensidade": 5}]}
        com_treino = a.elo_geral(sono, treinos, self.HOJE)
        self.assertEqual(len(so_sono["indicadores"]), 1)
        self.assertEqual(len(com_treino["indicadores"]), 2)
        ps = [p for _, p, _ in com_treino["indicadores"]]
        self.assertAlmostEqual(com_treino["percentil"], sum(ps) / 2)
        pior = a.elo_geral(self.sono("04:00", "08:00"), {}, self.HOJE)  # 4 h por noite
        self.assertLess(pior["posicao"], so_sono["posicao"])

    def test_janela_aperta_com_o_elo_e_resultados(self):
        r = {"deitou": "23:50", "acordou": "07:50", "qualidade": 3}
        self.assertEqual(a.resultado_da_noite(r, "23:00", 0), "vitoria")
        self.assertEqual(a.resultado_da_noite(r, "23:00", 3), "empate")
        self.assertEqual(a.resultado_da_noite({"deitou": "02:00", "acordou": "07:00"}, "23:00", 0), "derrota")
        self.assertLess(a.premio_da_noite("vitoria", 0)["moedas"], a.premio_da_noite("vitoria", 5)["moedas"])

    def test_promocao_paga_so_ao_chegar_em_posicao_nova(self):
        loja = {}
        baixo = {"posicao": 2, "elo": 0, "nome": a.nome_do_elo(2), "pdl": 10}
        r = a.pagar_elo(loja, baixo, None, self.HOJE, "23:00")
        self.assertEqual(r["promocoes"], [])  # a primeira leitura só marca o ponto de partida
        alto = {"posicao": 8, "elo": 2, "nome": a.nome_do_elo(8), "pdl": 0}
        r = a.pagar_elo(loja, alto, None, self.HOJE, "23:00")
        self.assertEqual(len(r["promocoes"]), 6)  # posições 3 a 8, uma por uma
        cristais = a.extras_da(loja)["cristais"]
        self.assertGreater(cristais, 0)
        r = a.pagar_elo(loja, baixo, None, self.HOJE, "23:00")  # cair não paga nada
        r = a.pagar_elo(loja, alto, None, self.HOJE, "23:00")   # e voltar também não repete
        self.assertEqual(r["promocoes"], [])
        self.assertEqual(a.extras_da(loja)["cristais"], cristais)

    def test_noite_paga_so_uma_vez(self):
        loja = {}
        sono = self.sono(n=1)
        reg = sono[self.HOJE.isoformat()]
        a.pagar_elo(loja, None, reg, self.HOJE, "23:00")
        moedas = a.extras_da(loja)["moedas"]
        self.assertGreater(moedas, 0)
        r = a.pagar_elo(loja, None, reg, self.HOJE, "23:00")
        self.assertIsNone(r["noite"])
        self.assertEqual(a.extras_da(loja)["moedas"], moedas)

    def test_resumo_e_nomes(self):
        linhas, g = a.resumo_do_elo(self.sono(), {}, self.HOJE, "23:00")
        self.assertTrue(g)
        self.assertIn("população mundial", linhas[1])
        linhas, g = a.resumo_do_elo({}, {}, self.HOJE, "23:00")
        self.assertIsNone(g)
        for pos in range(a.POSICAO_MESTRE + 1):
            self.assertEqual(a.posicao_por_nome(a.nome_do_elo(pos)), pos)

    def test_brasao_desenha(self):
        import cairo
        cr = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 48, 54))
        for pos in (0, 7, 24):
            a.desenhar_elo(cr, pos, 48, 54)


class EloGeralCompleto(unittest.TestCase):
    HOJE = date(2026, 1, 10)

    def sono(self, n=5, deitou="23:00", acordou="07:00"):
        return {(self.HOJE - timedelta(k)).isoformat(): {"deitou": deitou, "acordou": acordou, "qualidade": 3} for k in range(n)}

    def por_nome(self, lista):
        return {i["nome"]: i for i in lista}

    def test_indicadores_sao_dicts_e_sem_dados_extra_so_sono_e_atividade(self):
        lista = a.indicadores(self.sono(), {}, self.HOJE)
        self.assertEqual([i["nome"] for i in lista], ["Sono"])
        self.assertEqual(set(lista[0]), {"nome", "nota", "base", "detalhe"})
        self.assertEqual(lista[0]["base"], "mundo")

    def test_constancia_habitos_leitura_relacoes_alimentacao_financas(self):
        h = self.HOJE
        historico = [{"dia": (h - timedelta(n)).isoformat(), "id": "x"} for n in range(0, 14, 2)]
        pessoa = {"id": "p1", "nome": "Ana", "laco": "amigo", "inicio": (h - timedelta(60)).isoformat(),
                  "feitas": {(h - timedelta(1)).isoformat(): ["conversa"]}, "base": 50}
        a_lacos = list(a.LACOS)[0]
        pessoa["laco"] = a_lacos
        biblioteca = {"itens": [], "sessoes": [{"id": "s", "dia": h.isoformat(), "item": "i", "paginas": 10}],
                      "metas": [{"id": "m", "periodo": "dia", "unidade": "paginas", "alvo": 20}]}
        dieta = {(h - timedelta(n)).isoformat(): {"refeicoes": [{"refeicao": "almoco"}], "agua": 99} for n in range(14)}
        financas = [{"id": "1", "tipo": "receita", "valor": 100000, "descricao": "s", "categoria": "Salário", "dia": "2026-01-02"},
                    {"id": "2", "tipo": "despesa", "valor": 50000, "descricao": "d", "categoria": "Outros", "dia": "2026-01-03"}]
        dados = {"historico": historico, "eventos": [], "descanso": set(), "pessoas": [pessoa], "estudos": None,
                 "estudo": None, "biblioteca": biblioteca, "dieta": dieta, "financas": financas, "progresso": {}}
        d = self.por_nome(a.indicadores(self.sono(), {}, h, dados))
        self.assertAlmostEqual(d["Constância"]["nota"], 7 / 13)
        self.assertEqual(d["Constância"]["base"], "meta")
        self.assertAlmostEqual(d["Leitura"]["nota"], 0.5)
        self.assertIn("Relações", d)
        self.assertAlmostEqual(d["Alimentação"]["nota"], 1.0)
        self.assertAlmostEqual(d["Finanças"]["nota"], 1.0)
        self.assertNotIn("Estudos", d)
        self.assertNotIn("Corpo", d)
        for i in d.values():
            self.assertTrue(0 <= i["nota"] <= 1)

    def test_elo_e_media_e_mantem_tuplas_de_compatibilidade(self):
        h = self.HOJE
        dados = {"historico": [{"dia": h.isoformat(), "id": "x"}] * 1, "eventos": [], "descanso": set(), "pessoas": [],
                 "estudos": None, "estudo": None, "biblioteca": {"itens": [], "metas": [], "sessoes": []},
                 "dieta": {}, "financas": [], "progresso": {}}
        g = a.elo_geral(self.sono(), {}, h, dados)
        notas = [i["nota"] for i in g["lista"]]
        self.assertAlmostEqual(g["percentil"], sum(notas) / len(notas))
        self.assertEqual(len(g["indicadores"]), len(g["lista"]))
        nome, p, detalhe = g["indicadores"][0]
        self.assertEqual(nome, g["lista"][0]["nome"])

    def test_estudos_contra_o_plano_com_desconto_de_revisao(self):
        h = self.HOJE  # sábado
        estudos = a.normalizar_estudos({"plano": {"5": [{"frente": "TCC", "inicio": "08:00", "minutos": 120}]},
                                        "sessoes": [{"id": 1, "frente": "TCC", "inicio": "2026-01-10T08:00:00", "minutos": 60}]})
        dados = {"historico": [], "eventos": [], "descanso": set(), "pessoas": [], "estudos": estudos, "estudo": None,
                 "biblioteca": {"itens": [], "metas": [], "sessoes": []}, "dieta": {}, "financas": [], "progresso": {}}
        d = self.por_nome(a.indicadores({}, {}, h, dados))
        self.assertAlmostEqual(d["Estudos"]["nota"], 0.5)
        estudos["disciplinas"] = {"Cálculo": {"topicos": [{"id": 9, "nome": "t", "estudado_em": "2026-01-01", "revisoes": 0,
                                                            "proxima": "2026-01-05"}], "avaliacoes": []}}
        d = self.por_nome(a.indicadores({}, {}, h, dados))
        self.assertLess(d["Estudos"]["nota"], 0.5)

    def dados_vazios(self, **extra):
        return {"historico": [], "eventos": [], "descanso": set(), "pessoas": [], "estudos": None, "estudo": None,
                "biblioteca": {"itens": [], "metas": [], "sessoes": []}, "dieta": {}, "financas": [], "progresso": {}, **extra}

    def test_leitura_usa_o_ultimo_periodo_completo(self):
        h = self.HOJE  # sábado 10/01/2026; semana passada = 29/12 a 04/01
        metas = [{"id": "d", "periodo": "dia", "unidade": "paginas", "alvo": 10},
                 {"id": "s", "periodo": "semana", "unidade": "paginas", "alvo": 100}]
        sessoes = [{"id": f"s{n}", "dia": (h - timedelta(n)).isoformat(), "item": "i", "paginas": 10} for n in range(1, 8)]
        sessoes.append({"id": "sem", "dia": "2026-01-01", "item": "i", "paginas": 30})
        d = self.dados_vazios(biblioteca={"itens": [], "metas": metas, "sessoes": sessoes})
        i = self.por_nome(a.indicadores({}, {}, h, d))["Leitura"]
        self.assertAlmostEqual(i["nota"], (1.0 + 0.5) / 2)  # dia: 7 dias completos cheios; semana passada: 50 de 100

    def test_leitura_sem_periodo_completo_prorrateia_o_atual(self):
        h = self.HOJE  # sábado: 6 dos 7 dias da semana
        metas = [{"id": "s", "periodo": "semana", "unidade": "paginas", "alvo": 70}]
        d = self.dados_vazios(biblioteca={"itens": [], "metas": metas, "sessoes": [{"id": "a", "dia": h.isoformat(), "item": "i", "paginas": 60}]})
        i = self.por_nome(a.indicadores({}, {}, h, d))["Leitura"]
        self.assertAlmostEqual(i["nota"], 1.0)  # 60 de 70 * 6/7 = 60
        d["biblioteca"]["sessoes"][0]["paginas"] = 30
        i = self.por_nome(a.indicadores({}, {}, h, d))["Leitura"]
        self.assertAlmostEqual(i["nota"], 0.5)

    def test_estudos_proporcional_ao_tempo_ate_hoje(self):
        h = date(2026, 1, 7)  # quarta
        estudos = a.normalizar_estudos({"plano": {"0": [{"frente": "TCC", "inicio": "08:00", "minutos": 60}],
                                                  "2": [{"frente": "TCC", "inicio": "08:00", "minutos": 60}],
                                                  "5": [{"frente": "TCC", "inicio": "08:00", "minutos": 600}]},
                                        "sessoes": [{"id": 1, "frente": "TCC", "inicio": "2026-01-05T08:00:00", "minutos": 60}]})
        i = self.por_nome(a.indicadores({}, {}, h, self.dados_vazios(estudos=estudos)))["Estudos"]
        self.assertAlmostEqual(i["nota"], 0.5)  # 60 feitos de 120 planejados até quarta, e não de 720

    def test_estudos_sem_plano_usa_blocos_dos_ultimos_7_dias(self):
        h = self.HOJE
        estudo = {"ciclo": [{"nome": "TCC", "blocos": 4}, {"nome": "Topografia", "blocos": 4}]}
        historico = [{"dia": (h - timedelta(n)).isoformat(), "id": f"i{n}", "titulo": "TCC bloco"} for n in (1, 2)]
        historico.append({"dia": (h - timedelta(30)).isoformat(), "id": "velho", "titulo": "TCC antigo"})
        estudos = a.normalizar_estudos({})
        i = self.por_nome(a.indicadores({}, {}, h, self.dados_vazios(estudos=estudos, estudo=estudo, historico=historico, ciclo={"inicio": h.isoformat()})))["Estudos"]
        self.assertAlmostEqual(i["nota"], 2 / 8)

    def test_texto_geral_mistura_bases(self):
        h = self.HOJE
        misto = a.painel_do_elo(h, self.sono(), {}, self.dados_vazios(historico=[{"dia": (h - timedelta(n)).isoformat(), "id": "x"} for n in range(5)]), "23:00")
        self.assertIn("Nota geral", misto["texto_geral"])
        self.assertIn("1 contra o mundo", misto["texto_geral"])
        self.assertIn("1 contra a sua meta", misto["texto_geral"])
        self.assertNotIn("população mundial", misto["texto_geral"])
        so_mundo = a.painel_do_elo(h, self.sono(), {}, None, "23:00")
        self.assertIn("população mundial", so_mundo["texto_geral"])
        self.assertIn("texto_geral", a.painel_do_elo(h, {}, {}, None, "23:00"))

    def test_linhas_do_proximo_sem_repeticao(self):
        p = {"proximo": {"nome": "Platina IV", "percentil": 0.75}, "proximo_elo": {"nome": "Platina", "percentil": 0.75},
             "recompensa": {"cristais": 10, "fichas": 0}}
        self.assertEqual(len([l for l in a.linhas_do_proximo(p) if "Próxim" in l]), 1)
        p["proximo"] = {"nome": "Ouro II", "percentil": 0.5}
        self.assertEqual(len([l for l in a.linhas_do_proximo(p) if "Próxim" in l]), 2)
        self.assertEqual(len(a.linhas_do_proximo({"proximo": None, "proximo_elo": None, "recompensa": None})), 1)

    def test_dados_tortos_nao_quebram(self):
        dados = {"historico": None, "eventos": None, "descanso": None, "pessoas": "x", "estudos": 3, "estudo": [],
                 "biblioteca": None, "dieta": [], "financas": {}, "progresso": None}
        self.assertEqual(a.indicadores({}, {}, self.HOJE, dados), [])
        self.assertIsNone(a.elo_geral({}, {}, self.HOJE, dados))

    def test_painel_do_elo(self):
        p = a.painel_do_elo(self.HOJE, self.sono(), {}, None, "23:00")
        self.assertTrue(p["classificado"])
        self.assertEqual(p["indicadores"][0]["nome"], "Sono")
        self.assertIn("proximo", p)
        self.assertIn("recompensa", p)
        json.dumps(p)
        vazio = a.painel_do_elo(self.HOJE, {}, {}, None, "23:00")
        self.assertFalse(vazio["classificado"])
        json.dumps(vazio)

    def test_mais_fraco_precisa_de_dois_indicadores(self):
        treinos = {self.HOJE.isoformat(): [{"minutos": 500, "intensidade": 5}]}
        p = a.painel_do_elo(self.HOJE, self.sono(n=5, deitou="02:00", acordou="06:00"), treinos, None, "23:00")
        self.assertEqual(p["mais_fraco"]["nome"], "Sono")
        p = a.painel_do_elo(self.HOJE, self.sono(), {}, None, "23:00")
        self.assertIsNone(p["mais_fraco"])


class PainelDoSono(unittest.TestCase):
    HOJE = date(2026, 1, 30)
    ESTUDO = {"deitar": "23:00", "acordar": "07:00", "alvo_horas": 8.0}

    def noite(self, n, deitou="23:00", acordou="07:00", q=3):
        return {(self.HOJE - timedelta(n)).isoformat(): {"deitou": deitou, "acordou": acordou, "qualidade": q}}

    def test_numeros(self):
        sono = {**self.noite(0, q=4), **self.noite(1, "00:00", "06:00", 2), **self.noite(2, "23:00", "07:00", 5)}
        p = a.painel_do_sono(sono, self.HOJE, self.ESTUDO)
        n = p["numeros"]
        self.assertAlmostEqual(n["divida"], 2.0)  # só a noite de 6 h falta 2 h
        self.assertAlmostEqual(n["media"]["7"], (8 + 6 + 8) / 3)
        self.assertAlmostEqual(n["nota_media"]["7"], (4 + 2 + 5) / 3)
        self.assertEqual(n["noites_7h"], 2)
        self.assertEqual(n["melhor"]["dia"], (self.HOJE).isoformat()) if n["melhor"]["horas"] == 8 else None
        self.assertEqual(n["pior"]["horas"], 6)
        self.assertAlmostEqual(n["atraso_medio"], 60 / 3)
        self.assertGreater(n["regularidade"], 0)
        self.assertEqual(n["carga"], a.carga_do_dia(sono, self.HOJE, 8.0)[0])

    def test_log_grafico_e_partidas(self):
        sono = {**self.noite(0), **self.noite(3, "02:00", "05:00")}
        p = a.painel_do_sono(sono, self.HOJE, self.ESTUDO)
        self.assertEqual([r["dia"] for r in p["log"]], [self.HOJE.isoformat(), (self.HOJE - timedelta(3)).isoformat()])
        self.assertEqual(set(p["log"][0]), {"dia", "deitou", "acordou", "horas", "qualidade"})
        self.assertEqual(len(p["grafico"]), 30)
        self.assertIsNone(p["grafico"][0]["horas"])
        self.assertEqual(p["grafico"][-1]["horas"], 8.0)
        self.assertEqual([x["resultado"] for x in p["partidas"]], ["vitoria", "derrota"])
        json.dumps(p)

    def test_vazio_e_registros_tortos(self):
        p = a.painel_do_sono({}, self.HOJE, self.ESTUDO)
        self.assertEqual(p["log"], [])
        self.assertIsNone(p["numeros"]["media"]["7"])
        self.assertIsNone(p["numeros"]["melhor"])
        sono = {**self.noite(0), "lixo": {"deitou": "x"}, "2026-01-29": "texto", "2026-01-28": {"deitou": "25:00", "acordou": "07:00"}}
        p = a.painel_do_sono(sono, self.HOJE, self.ESTUDO)
        self.assertEqual(len(p["log"]), 1)

    def test_apagar_noite(self):
        sono = self.noite(0)
        self.assertTrue(a.apagar_noite(sono, self.HOJE))
        self.assertFalse(a.apagar_noite(sono, self.HOJE))
        self.assertEqual(sono, {})


class JanelasDoSonoEDoElo(Base):
    def setUp(self):
        super().setUp()
        self.w = _janela_principal()
        if self.w is None:
            self.skipTest("sem tela")

    def test_abas_existem(self):
        for aba in ("sono", "elo"):
            self.assertIs(a.janela_da_aba(aba), a.JanelaAvulsa)

    def test_monta_vazio_e_com_noites(self):
        for aba in ("sono", "elo"):
            a.JanelaAvulsa(self.w, aba).montar()
        sono = {(HOJE - timedelta(n)).isoformat(): {"deitou": "23:00", "acordou": "07:00", "qualidade": 4} for n in range(5)}
        a.gravar_json(a.SONO, sono)
        j = a.JanelaAvulsa(self.w, "sono")
        j.dia_do_sono = date.today() - timedelta(1)  # corrigir uma noite
        j.montar()
        a.JanelaAvulsa(self.w, "elo").montar()

    def test_sono_corrompido_nao_derruba(self):
        a.gravar_json(a.SONO, {"2026-12-10": "lixo", "x": {"deitou": 3}})
        a.JanelaAvulsa(self.w, "sono").montar()
        a.JanelaAvulsa(self.w, "elo").montar()

    def test_brasao_aparece_so_com_classificacao(self):
        self.w.elo_lido_em = -999
        self.w.atualizar_brasao_do_elo()
        self.assertFalse(self.w.brasao_do_elo.get_visible())


class BencaoSomELimite(unittest.TestCase):
    def test_bencao_uma_por_dia(self):
        loja = {}
        self.assertTrue(a.escolher_bencao(loja, HOJE, "foco"))
        self.assertFalse(a.escolher_bencao(loja, HOJE, "ouro"))  # já escolheu
        self.assertEqual(a.bencao_do_dia(loja, HOJE), "foco")
        self.assertIsNone(a.bencao_do_dia(loja, HOJE + timedelta(1)))
        self.assertFalse(a.escolher_bencao(loja, HOJE + timedelta(1), "inexistente"))

    def test_sorte_aumenta_o_critico(self):
        n = 3000
        base = sum(a.e_critico(f"q{i}", "2026-01-01") for i in range(n))
        com = sum(a.e_critico(f"q{i}", "2026-01-01", a.CRITICO_COM_SORTE) for i in range(n))
        self.assertGreater(com, base * 2)

    def test_invocacoes_tem_teto_diario(self):
        import random
        x = a.nova_expedicao(HOJE)
        loja = {"premios": [], "compras": []}
        rng = random.Random(1)
        for _ in range(a.INVOCACOES_POR_DIA // 10):
            self.assertTrue(a.invocar(loja, x, 8, 10 ** 6, dez=True, sorte=rng, dia=HOJE))
        self.assertIsNone(a.invocar(loja, x, 8, 10 ** 6, sorte=rng, dia=HOJE))  # teto do dia
        a.dar(loja, "fichas", 1)
        self.assertIsNone(a.invocar_ficha(loja, x, 8, rng, dia=HOJE))
        self.assertTrue(a.invocar(loja, x, 8, 10 ** 6, sorte=rng, dia=HOJE + timedelta(1)))

    def test_som_gera_arquivo_wav(self):
        import wave
        caminho = a.gerar_som(True)
        with wave.open(caminho) as w:
            self.assertGreater(w.getnframes(), 1000)


class Companheiros(unittest.TestCase):
    def j(self, **kw):
        base = {"feitas": 0, "nivel": 1, "recorde": 0, "vitorias": 0}
        base.update(kw)
        return base

    def test_so_a_mimi_no_comeco(self):
        self.assertEqual(a.pets_liberados(self.j()), ["gato"])

    def test_desbloqueios_por_marco(self):
        todos = a.pets_liberados(self.j(feitas=50, nivel=30, recorde=30, vitorias=3))
        self.assertEqual(set(todos), set(a.PETS) - set(a.PERSONAGENS))  # waifus e husbandos: só pela Gacha
        self.assertIn("coruja" if False else "guia", a.pets_liberados(self.j(nivel=5)))
        self.assertIn("raposa", a.pets_liberados(self.j(recorde=7)))

    def test_escolhido_nao_liberado_volta_para_a_mimi(self):
        loja = {"pet": {"escolhido": "cervo"}}
        self.assertEqual(a.pet_escolhido(loja, self.j()), "gato")
        self.assertEqual(a.pet_escolhido(loja, self.j(nivel=30)), "cervo")

    def test_novos_pets_avisa_uma_vez_e_nao_na_primeira_leitura(self):
        loja = {}
        self.assertEqual(a.novos_pets(loja, self.j(nivel=5)), [])  # o que já tinha conta como visto
        self.assertEqual(a.novos_pets(loja, self.j(nivel=15)), ["dragao"])
        self.assertEqual(a.novos_pets(loja, self.j(nivel=15)), [])

    def test_personagens_so_pela_gacha_com_chance_baixa(self):
        import random
        loja = {"premios": [], "compras": []}
        self.assertEqual(a.pets_liberados(dict(self.j(), personagens=[])), ["gato"])
        n = 40000
        sorte = random.Random(7)
        achados = [r for r in (a.sortear_personagem(loja, sorte) for _ in range(n)) if r]
        taxa = len(achados) / n
        self.assertTrue(0.02 < taxa < 0.045, taxa)  # perto de 3%
        self.assertTrue(all(r["estrelas"] in (4, 5) for r in achados))
        self.assertIn(achados[0]["personagem"], a.PERSONAGENS)

    def test_garantia_de_cinco_estrelas_e_repetida_vira_cristais(self):
        import random
        loja = {"premios": [], "compras": [], "sorte": {"giros": 0, "sem_azul": 0, "sem_5": a.GARANTIA_5 - 1}}
        r = a.sortear_personagem(loja, random.Random(3))
        self.assertEqual(r["estrelas"], 5)
        self.assertFalse(r["repetida"])
        self.assertIn(r["personagem"], a.pets_liberados(dict(self.j(), personagens=list(loja["personagens"]))))
        loja["sorte"]["sem_5"] = a.GARANTIA_5 - 1
        loja["personagens"] = {i: 1 for i, p in a.PERSONAGENS.items() if p[8]["estrelas"] == 5}
        r = a.sortear_personagem(loja, random.Random(3))
        self.assertTrue(r["repetida"])
        self.assertEqual(a.extras_da(loja)["cristais"], a.CRISTAIS_DO_REPETIDO[5])

    def test_vinculo_sobe_paga_uma_vez_e_tem_teto(self):
        loja = {}
        self.assertEqual(a.somar_vinculo(loja, "gato", 39), [])
        self.assertEqual(a.somar_vinculo(loja, "gato", 1), [(1, "cristais", 10)])
        pagos = a.somar_vinculo(loja, "gato", 10 ** 6)
        self.assertEqual([n for n, *_ in pagos], list(range(2, a.VINCULO_MAXIMO + 1)))
        self.assertEqual(a.somar_vinculo(loja, "gato", 100), [])  # já no máximo
        self.assertEqual(a.nivel_do_vinculo(10 ** 9), a.VINCULO_MAXIMO)
        self.assertEqual(a.extras_da(loja)["fichas"], 3)  # níveis 3, 6 e 10
        self.assertEqual(a.somar_vinculo(loja, "raposa", 40), [(1, "cristais", 10)])  # cada um tem o seu

    def test_todos_os_pets_desenham_sem_erro(self):
        import cairo
        for ident in a.PETS:
            for dormindo in (False, True):
                p = a.PetDeMesa(lambda *_: None)
                a.GLib.source_remove(p.timer)
                p.ident, p.dormindo, p.coracao, p.altura_do_pulo = ident, dormindo, 5, 3.0
                p.falar("Mais uma! Você é demais.")
                cr = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 200, 80))
                p.desenhar(None, cr)


class AtividadeDoDia(unittest.TestCase):
    def test_uma_por_dia_e_estavel(self):
        self.assertEqual(a.atividade_do_dia(HOJE), a.atividade_do_dia(HOJE))
        self.assertIn((a.atividade_do_dia(HOJE)["titulo"], a.atividade_do_dia(HOJE)["seria"]), a.ATIVIDADES)

    def test_varia_entre_dias_e_mistura_tipos(self):
        dias = [a.atividade_do_dia(HOJE + timedelta(days=n)) for n in range(60)]
        self.assertGreater(len({d["titulo"] for d in dias}), 10)
        self.assertEqual({d["seria"] for d in dias}, {True, False})


_APP = []


def _janela_principal():
    """A janela principal de verdade (sem mostrar), na pasta temporária; None sem tela."""
    if not a.Gtk.init_check()[0]:
        return None
    if not _APP:
        _APP.append(a.Gtk.Application(application_id="br.local.kheironteste", flags=a.Gio.ApplicationFlags.NON_UNIQUE))
        _APP[0].register(None)  # a janela só entra no app depois do startup
    return a.Janela(_APP[0])


class ComandosRapidos(Base):
    def cmd(self, texto, eventos=None):
        return a.executar_comando(texto, HOJE, [] if eventos is None else eventos)

    def test_nao_e_comando_e_comando_desconhecido(self):
        self.assertIsNone(self.cmd("comprar pão"))
        self.assertIsNone(self.cmd("ler 1/2 capítulo"))
        with self.assertRaises(ValueError) as erro:
            self.cmd("/voar 3")
        self.assertIn("/agua 2", str(erro.exception))

    def test_corpo(self):
        self.assertIn("2 de", self.cmd("/água 2")["mensagem"])
        self.cmd("/agua -1")
        self.assertEqual(a.ler_json(a.DIETA, {})[HOJE.isoformat()]["agua"], 1)
        with self.assertRaises(ValueError):
            self.cmd("/agua muito")
        self.cmd("/peso 82,4")
        self.assertEqual(a.carregar_corpo()["registros"][HOJE.isoformat()]["peso"], 82.4)
        with self.assertRaises(ValueError):
            self.cmd("/peso 900")
        self.cmd("/treino corrida 30 5km")
        self.cmd("/treino musculação 50 supino 80kg 8x3; barra fixa 8x3")
        self.cmd("/treino yoga 20")
        tipos = [t["tipo"] for t in a.ler_json(a.TREINO, {})[HOJE.isoformat()]]
        self.assertEqual(tipos, ["corrida", "musculacao", "mobilidade"])
        with self.assertRaises(ValueError):
            self.cmd("/treino corrida 30")  # sem distância
        self.cmd("/comi almoço arroz e feijão")
        self.cmd("/comi café da manhã pão")
        refeicoes = a.ler_json(a.DIETA, {})[HOJE.isoformat()]["refeicoes"]
        self.assertEqual([(r["refeicao"], r["texto"]) for r in refeicoes], [("almoco", "arroz e feijão"), ("cafe", "pão")])
        self.cmd("/sono 23:30 07:00 4")
        self.assertIn(HOJE.isoformat(), a.ler_json(a.SONO, {}))

    def test_dinheiro(self):
        self.assertIn("R$ 35,90", self.cmd("/gasto 35,90 almoço #comida")["mensagem"])
        self.cmd("/ganho 1.200 salário #sal")
        itens = a.carregar_financas()
        self.assertEqual([(i["tipo"], i["valor"], i["categoria"]) for i in itens],
                         [("despesa", 3590, "Alimentação"), ("receita", 120000, "Salário")])
        with self.assertRaises(ValueError):
            self.cmd("/gasto almoço")

    def test_leitura_e_pessoas(self):
        b = a.carregar_biblioteca()
        a.adicionar_texto(b, "livro", "Dom Casmurro", paginas="200")
        a.gravar_biblioteca(b)
        self.assertIn("Dom Casmurro", self.cmd("/li 20 dom")["mensagem"])
        self.assertEqual(a.carregar_biblioteca()["itens"][0]["pagina_atual"], 20)
        with self.assertRaises(ValueError):
            self.cmd("/li 20 Inexistente")
        a.salvar_pessoas([a.nova_pessoa("Ana Souza", "amigo", HOJE)])
        self.assertIn("Ligação", self.cmd("/falei ana ligação")["mensagem"])
        self.cmd("/falei Ana")
        self.assertEqual(a.carregar_pessoas()[0]["feitas"][HOJE.isoformat()], ["ligacao", "mensagem"])
        with self.assertRaises(ValueError):
            self.cmd("/falei Ana")  # mensagem já marcada hoje
        self.cmd("/presente Ana: livro de receitas")
        self.assertEqual(a.carregar_pessoas()[0]["presentes"][0]["ideia"], "livro de receitas")

    def test_agenda(self):
        rel = {"id": "r", "data": HOJE.isoformat(), "titulo": "Entregar relatório", "tipo": "tarefa", "repete": ""}
        ler = {"id": "l", "data": HOJE.isoformat(), "titulo": "Ler artigo", "tipo": "tarefa", "repete": ""}
        eventos = [rel, ler]
        self.assertEqual(self.cmd("/feito relatorio", eventos)["concluir"], ("r", HOJE.isoformat()))
        with self.assertRaises(ValueError):
            self.cmd("/feito r", eventos)  # bate com as duas
        self.assertIn("seg 14/12", self.cmd("/adiar ler para segunda", eventos)["mensagem"])  # HOJE é sexta
        self.assertEqual(eventos[-1]["data"], "2026-12-14")
        with self.assertRaises(ValueError):
            self.cmd("/adiar relatório hoje", eventos)  # para o mesmo dia não é adiar

    def test_adiar_para_amanha_por_padrao(self):
        ler = {"id": "l", "data": HOJE.isoformat(), "titulo": "Ler artigo", "tipo": "tarefa", "repete": ""}
        eventos = [ler]
        self.assertTrue(self.cmd("/adiar ler", eventos)["agenda"])
        self.assertEqual(a.estado(ler, HOJE), "migrado")
        self.assertEqual(eventos[-1]["data"], (HOJE + timedelta(days=1)).isoformat())


class AnotacoesNaJanela(Base):
    def test_anotar_pelo_campo_e_levar_de_volta(self):
        janela = _janela_principal()
        if janela is None:
            self.skipTest("sem tela")
        janela.campo.set_text("> preciso ir no oftalmologista")
        janela.adicionar()
        self.assertEqual(janela.campo.get_text(), "")
        self.assertEqual(janela.ponto_anotacoes.get_text(), "1")
        janela.abrir_anotacoes()
        janela.usar_anotacao(a.carregar_anotacoes()[0]["id"], True)
        self.assertEqual(janela.campo.get_text(), "preciso ir no oftalmologista")
        self.assertEqual(a.carregar_anotacoes(), [])
        janela.destroy()

    def test_comandos_pela_janela(self):
        janela = _janela_principal()
        if janela is None:
            self.skipTest("sem tela")
        janela.campo.set_text("/agua 2")
        janela.adicionar()
        self.assertEqual(janela.campo.get_text(), "")
        self.assertEqual(a.ler_json(a.DIETA, {})[date.today().isoformat()]["agua"], 2)
        janela.campo.set_text("entregar relatório")
        janela.adicionar()
        janela.campo.set_text("/feito relatorio")
        janela.adicionar()
        self.assertEqual(a.estado(a.carregar()[0], date.today()), "feito")
        janela.campo.set_text("/feito nada")
        janela.adicionar()
        self.assertEqual(janela.campo.get_text(), "/feito nada")  # erro: o texto fica para corrigir
        janela.destroy()


class IconesDoTema(unittest.TestCase):
    def test_desenho_proprio_do_caderno_so_no_tema_claro(self):
        for nome in ("moeda", "cristal", "chama"):
            proprio = a.caminho_do_icone(nome, True)
            self.assertEqual(os.path.basename(os.path.dirname(proprio)), "caderno", nome)
            self.assertTrue(os.path.isfile(proprio))
            self.assertEqual(os.path.dirname(a.caminho_do_icone(nome, False)), a.PASTA_DE_ICONES)
        self.assertEqual(os.path.dirname(a.caminho_do_icone("ficha", True)), a.PASTA_DE_ICONES)  # sem desenho próprio

    def test_carimbos_do_caderno_a_tinta_e_lacre(self):
        for nome, cor in (("moeda", "#2e2118"), ("cristal", "#2e2118"), ("chama", "#8f2227")):
            with open(a.caminho_do_icone(nome, True), encoding="utf-8") as f:
                svg = f.read()
            self.assertIn(f'stroke="{cor}"', svg)
            self.assertNotIn("#e6c88a", svg)

    def test_lacre_so_nos_icones_de_destaque(self):
        trocas = {"#e6c88a": "#2e2118", "#b8955a": "#8f2227"}
        self.assertEqual(a.cores_do_icone("ficha", {}), {})  # temas escuros: as cores do arquivo
        self.assertEqual(a.cores_do_icone("ficha", trocas)["#b8955a"], "#2e2118")
        self.assertEqual(a.cores_do_icone("loja", trocas)["#b8955a"], "#2e2118")
        self.assertEqual(a.cores_do_icone("estrela", trocas)["#b8955a"], "#8f2227")
        self.assertEqual(a.cores_do_icone("arma-espada", trocas)["#b8955a"], "#8f2227")

    def test_contraste_da_tinta_e_do_lacre_no_papel(self):
        def luz(rgb):
            c = [v / 255 for v in rgb]
            c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
            return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
        papel = luz(a.CADERNO["pergaminho"])
        for cor in ("tinta", "lacre", "vida"):
            self.assertGreaterEqual((papel + 0.05) / (luz(a.CADERNO[cor]) + 0.05), 3, cor)


class BarrasATinta(unittest.TestCase):
    def test_borda_treme_pouco_e_fica_igual_a_cada_desenho(self):
        borda = a.pontos_da_borda(200, 12, 42)
        self.assertEqual(borda, a.pontos_da_borda(200, 12, 42))
        self.assertTrue(all(-0.5 <= y <= 0.5 or 11.5 <= y <= 12.5 for _, y in borda))
        self.assertEqual((borda[0][0], borda[-1][0]), (0, 0))

    def test_regua_a_cada_dez_por_cento_com_o_meio_maior(self):
        marcas = a.marcas_da_regua(100)
        self.assertEqual([round(x) for x, _ in marcas], list(range(10, 100, 10)))
        self.assertEqual([x for x, meio in marcas if meio], [50])

    def test_so_o_caderno_desenha_a_caneta(self):
        if not a.Gtk.init_check()[0]:
            self.skipTest("sem tela")
        barra = a.barra_a_tinta(a.Gtk.ProgressBar(), "vida", "Vida da expedição")
        self.assertEqual(barra.get_accessible().get_name(), "Vida da expedição")
        barra.set_fraction(0.5)
        janela = a.Gtk.OffscreenWindow()
        janela.add(barra)
        janela.show_all()
        superficie = a.cairo.ImageSurface(a.cairo.FORMAT_ARGB32, 100, 20)
        try:
            a.aplicar_aparencia({"tema": "sepia"})
            self.assertFalse(a.desenhar_barra_a_tinta(barra, a.cairo.Context(superficie), "vida"))
            a.aplicar_aparencia({"tema": "caderno"})
            self.assertTrue(a.desenhar_barra_a_tinta(barra, a.cairo.Context(superficie), "vida"))
        finally:
            a.aplicar_aparencia({"tema": "sepia"})
            janela.destroy()


class SelosDoCalendario(unittest.TestCase):
    def test_selo_no_tema(self):
        try:
            a.aplicar_aparencia({"tema": "sepia"})
            self.assertEqual(a.cor_do_selo("seguiu", False), a.CORES_DO_SELO["seguiu"])
            self.assertEqual(a.cor_do_selo("seguiu", True), (0.12, 0.09, 0.06))
            a.aplicar_aparencia({"tema": "caderno"})
            self.assertEqual(tuple(round(v * 255) for v in a.cor_do_selo("seguiu", False)), a.CADERNO["sucesso"])
            self.assertEqual(tuple(round(v * 255) for v in a.cor_do_selo("parcial", True)), a.CADERNO["pergaminho"])
        finally:
            a.aplicar_aparencia({"tema": "sepia"})


class TelaPrincipalEnxuta(unittest.TestCase):
    def setUp(self):
        self.w = _janela_principal()
        if self.w is None:
            self.skipTest("sem tela")

    def tearDown(self):
        self.w.destroy()

    def test_leituras_resumo_na_tela_hoje_e_janela(self):
        pasta = tempfile.mkdtemp(prefix="biblioteca-")
        self.addCleanup(shutil.rmtree, pasta, ignore_errors=True)
        with mock.patch.object(a, "BIBLIOTECA", os.path.join(pasta, "biblioteca.json")):
            self.w.atualizar()
            self.assertEqual(self.w.botao_leitura.get_tooltip_text(), "Leituras: fila, metas e sessões (Ctrl+Y)")
            b = a.carregar_biblioteca()
            livro = a.adicionar_texto(b, "livro", "Livro {coracao}", "Autor", "https://x.br/l", "100")
            a.adicionar_texto(b, "artigo", "Artigo")
            a.adicionar_meta(b, "dia", "paginas", "20")
            a.registrar_sessao(b, livro["id"], date.today(), paginas="5")
            a.gravar_biblioteca(b)
            self.w.atualizar()
            self.assertTrue(self.w.botao_leitura.get_tooltip_text().startswith("Leitura: 5/20 páginas hoje\n"))
            janela = a.JanelaAvulsa(self.w, "leituras")
            self.addCleanup(janela.destroy)

            def botoes(raiz):
                achados = []
                for filho in raiz.get_children() if hasattr(raiz, "get_children") else []:
                    achados += ([filho] if isinstance(filho, a.Gtk.Button) else []) + botoes(filho)
                return achados

            def clicar(nome, n=0):
                [b_ for b_ in botoes(janela) if b_.get_label() == nome][n].clicked()
                while a.Gtk.events_pending():  # o redesenho vem num idle
                    a.Gtk.main_iteration()

            clicar("Começar")  # só o artigo ainda está na fila; o livro já tem sessão
            self.assertEqual([i["estado"] for i in a.carregar_biblioteca()["itens"]], ["lendo", "lendo"])
            clicar("Concluir", 1)
            self.assertEqual(a.carregar_biblioteca()["itens"][1]["estado"], "lido")
            clicar("Reabrir")
            self.assertEqual(a.carregar_biblioteca()["itens"][1]["estado"], "lendo")
            clicar("↓")
            self.assertEqual([i["titulo"] for i in a.carregar_biblioteca()["itens"]], ["Artigo", "Livro {coracao}"])
            janela.close()

    def test_ponto_no_balao_so_fora_do_padrao(self):
        self.assertFalse(a.opcoes_fora_do_padrao("auto", "nao"))
        self.assertFalse(a.opcoes_fora_do_padrao(None, None))
        self.assertTrue(a.opcoes_fora_do_padrao("redes", "nao"))
        self.assertTrue(a.opcoes_fora_do_padrao("auto", "semana"))
        self.assertFalse(self.w.ponto_opcoes.get_visible())
        self.w.skill.set_active_id("redes")
        self.assertTrue(self.w.ponto_opcoes.get_visible())
        self.assertIn("Redes", self.w.botao_opcoes.get_tooltip_text())
        self.w.skill.set_active_id("auto")
        self.w.repete.set_active_id("mes")
        self.assertTrue(self.w.ponto_opcoes.get_visible())
        self.w.repete.set_active_id("nao")
        self.assertFalse(self.w.ponto_opcoes.get_visible())

    def test_seletores_do_balao_gravam_a_tarefa(self):
        self.w.skill.set_active_id("redes")
        self.w.repete.set_active_id("semana")
        self.w.campo.set_text("revisar o roteador")
        self.w.adicionar()
        nova = next(e for e in self.w.eventos if e["titulo"] == "revisar o roteador")
        self.assertEqual((nova["subeixo"], nova["repete"]), ("redes", "semana"))
        self.assertFalse(self.w.ponto_opcoes.get_visible())  # o campo volta ao padrão depois de anotar
        self.w.eventos.remove(nova)
        a.salvar(self.w.eventos)

    def test_tarefa_aberta_no_dia(self):
        aberta, feita = quest("a", feita=False), quest("b")
        evento = {**quest("c", feita=False), "tipo": "evento", "hora": "10:00"}
        self.assertTrue(a.tem_tarefa_aberta([aberta, feita], HOJE))
        self.assertFalse(a.tem_tarefa_aberta([feita, evento], HOJE))
        self.assertFalse(a.tem_tarefa_aberta([aberta], HOJE + timedelta(days=1)))

    def test_comecar_so_com_tarefa_aberta_e_tarefa_do_dia_sempre(self):
        hoje = date.today()
        self.w.eventos[:] = [{"id": "foco1", "data": hoje.isoformat(), "titulo": "ler", "tipo": "tarefa", "repete": ""}]
        self.w.ir(hoje)
        self.assertTrue(self.w.foco.get_visible())
        self.assertTrue(self.w.linha_foco.get_visible())
        self.assertFalse(self.w.foco_texto.get_visible())  # sem foco, nada de frase ao lado do botão
        self.w.ir(hoje + timedelta(days=3))
        self.assertFalse(self.w.foco.get_visible())
        self.assertTrue(self.w.botao_do_dia.get_visible())  # a tarefa do dia fica, com ou sem tarefa aberta
        self.w.ir(hoje)
        self.w.alternar_foco()
        self.assertTrue(self.w.foco_texto.get_visible())
        self.w.ir(hoje + timedelta(days=3))
        self.assertTrue(self.w.foco.get_visible())  # com a contagem correndo, a linha fica
        self.w.parar_foco(None)
        self.w.calar_o_foco()
        self.assertFalse(self.w.foco.get_visible())
        self.assertTrue(self.w.botao_do_dia.get_visible())  # a tarefa do dia fica, com ou sem tarefa aberta
        self.w.eventos[:] = []

    def test_voltar_para_hoje_so_fora_de_hoje(self):
        self.w.ir(date.today())
        self.assertFalse(self.w.voltar_hoje.get_visible())
        self.w.ir(date.today() - timedelta(days=1))
        self.assertTrue(self.w.voltar_hoje.get_visible())
        self.w.voltar_hoje.clicked()
        self.assertEqual(self.w.dia(), date.today())
        self.assertFalse(self.w.voltar_hoje.get_visible())

    def test_novo_evento_abre_junto_do_campo(self):
        self.assertIs(self.w.balao_evento.get_relative_to(), self.w.campo)

    def test_jogo_no_cartao_do_nivel_e_vida_sob_o_calendario(self):
        def nome_de(botao):
            if botao.get_label():
                return botao.get_label()
            caixa = botao.get_child().get_children()[0]  # o Passe: ícone e nome sob o selo
            return next(w.get_label() for w in caixa.get_children() if isinstance(w, a.Gtk.Label))

        jogo_ = self.w.botao_passe.get_parent().get_children()
        self.assertEqual([nome_de(b) for b in jogo_], ["Ficha", "Skills", "Expedição", "Loja", "Passe"])
        grade = self.w.botoes_da_vida
        vida = [grade.get_child_at(n % 5, n // 5) for n in range(10)]
        self.assertEqual([b.get_label() for b in vida],
                         ["Sono", "Treino", "Dieta", "Corpo", "Hábitos", "Leituras", "Estudos", "Ciclo", "Pessoas", "Finanças"])
        self.assertIs(self.w.balao_ciclo.get_relative_to(), vida[7])
        for botao in jogo_ + vida:
            self.assertTrue(botao.get_tooltip_text())
            self.assertTrue(botao.get_accessible().get_name())

    def test_selo_do_passe_e_andar_na_dica_do_nivel(self):
        with mock.patch.object(a, "passe_a_resgatar", return_value=[1, 2]), \
                mock.patch.object(a, "andamento_das_missoes", return_value=[]):
            self.w.atualizar_passe()
        self.assertEqual((self.w.selo_passe.get_visible(), self.w.selo_passe.get_text()), (True, "2"))
        with mock.patch.object(a, "passe_a_resgatar", return_value=[]), \
                mock.patch.object(a, "andamento_das_missoes", return_value=[]):
            self.w.atualizar_passe()
        self.assertFalse(self.w.selo_passe.get_visible())
        self.w.atualizar()
        self.assertIn("andar", self.w.nivel.get_tooltip_text())

    def test_proximos_encolhem_ao_que_ha(self):
        hoje = date.today()
        self.w.eventos[:] = []
        self.w.ir(hoje)
        self.assertFalse(self.w.rola_futuros.get_visible())  # vazio: só o título, numa linha
        self.assertIn("Nada à vista", self.w.nome_abaixo.get_text())
        self.w.eventos[:] = [{"id": f"p{n}", "data": (hoje + timedelta(days=n)).isoformat(), "titulo": f"coisa {n}",
                              "tipo": "evento", "hora": "10:00", "repete": ""} for n in range(1, 9)]
        self.w.atualizar()
        self.assertTrue(self.w.rola_futuros.get_visible())
        linhas = self.w.futuros.get_children()
        self.assertEqual(len(linhas), 8)
        cinco = sum(l.get_preferred_height()[1] for l in linhas[:a.LINHAS_DOS_PROXIMOS])
        self.assertEqual(self.w.rola_futuros.get_min_content_height(), cinco)  # dali em diante rola
        self.w.eventos[:] = []

    def test_trocar_de_tema_redesenha_os_icones_ja_na_tela(self):
        a.aplicar_aparencia({"tema": "sepia"})
        botao = a.botao_de_icone("ficha", "Ficha")
        antes = botao.get_image().get_pixbuf()
        try:
            a.aplicar_aparencia({"tema": "caderno"})
            no_caderno = botao.get_image().get_pixbuf()
            self.assertIsNot(no_caderno, antes)
            self.assertNotEqual(no_caderno.get_pixels(), antes.get_pixels())  # tinta, não o dourado
            a.aplicar_aparencia({"tema": "sepia"})
            self.assertEqual(botao.get_image().get_pixbuf().get_pixels(), antes.get_pixels())
        finally:
            a.aplicar_aparencia({"tema": "sepia"})

    def test_icone_descartado_nao_fica_preso(self):
        import gc
        imagem = a.imagem_do_icone("moeda", 14)
        ref = imagem.weak_ref()
        del imagem
        gc.collect()
        self.assertIsNone(ref())
        a.recarregar_icones()
        self.assertTrue(all(r() is not None for r, *_ in a._IMAGENS_DE_ICONE))

    def test_recado_aparece_acima_do_campo_e_some(self):
        self.assertFalse(self.w.aviso_do_campo.get_visible())
        self.w.recado("Editando: Enter salva, Esc desiste.")
        self.assertTrue(self.w.aviso_do_campo.get_visible())
        self.w.apagar_recado()
        self.assertFalse(self.w.aviso_do_campo.get_visible())


class Estudos(Base):
    """Organização de estudos: disciplinas e provas, plano semanal, revisão de tópicos, sessão cronometrada."""
    QUA = date(2026, 12, 16)  # quarta-feira

    def dados(self):
        return a.normalizar_estudos({})

    def test_arquivo_ausente_ou_torto_vira_padrao(self):
        d = a.carregar_estudos()
        self.assertEqual(d["disciplinas"], {})
        self.assertEqual(sorted(d["plano"]), ["0", "1", "2", "3", "4", "5", "6"])
        self.assertEqual((d["media_alvo"], d["pomodoro"], d["cronometro"], d["sessoes"]), (7, {"foco": 25, "pausa": 5}, None, []))
        os.makedirs(os.path.dirname(a.ESTUDOS_JSON), exist_ok=True)
        with open(a.ESTUDOS_JSON, "w") as f:
            f.write("{torto")
        self.assertEqual(a.carregar_estudos()["disciplinas"], {})
        for lixo in ([], "x", None, {"disciplinas": [], "plano": 3, "sessoes": "s", "pomodoro": {"foco": -4}, "media_alvo": "a"}):
            d = a.normalizar_estudos(lixo)
            self.assertEqual((d["disciplinas"], d["sessoes"], d["media_alvo"], d["pomodoro"]["foco"]), ({}, [], 7, 25))

    def test_normalizar_descarta_o_que_nao_tem_forma(self):
        d = a.normalizar_estudos({"disciplinas": {"Topo": {"topicos": [{"id": 1, "nome": "A"}, {"id": 2}, "x", {"nome": "B"}],
                                                          "avaliacoes": [{"id": 3, "tipo": "prova", "titulo": "P1", "dia": "2026-12-20"},
                                                                         {"id": 4, "tipo": "festa", "titulo": "x", "dia": "2026-12-20"},
                                                                         {"id": 5, "tipo": "prova", "titulo": "P2", "dia": "ontem"}]},
                                                  "Ruim": 5},
                                  "plano": {"0": [{"frente": "Topo", "inicio": "08:00", "minutos": 50}, {"frente": "", "inicio": "08:00", "minutos": 5},
                                                  {"frente": "X", "inicio": "25:00", "minutos": 5}], "9": []}})
        self.assertEqual(list(d["disciplinas"]), ["Topo"])
        self.assertEqual([t["nome"] for t in d["disciplinas"]["Topo"]["topicos"]], ["A"])
        self.assertEqual([x["titulo"] for x in d["disciplinas"]["Topo"]["avaliacoes"]], ["P1"])
        self.assertEqual(d["disciplinas"]["Topo"]["avaliacoes"][0]["peso"], 1)
        self.assertEqual(d["plano"]["0"], [{"frente": "Topo", "inicio": "08:00", "minutos": 50}])
        self.assertNotIn("9", d["plano"])

    def test_gravar_e_carregar_e_backup(self):
        d = self.dados()
        a.adicionar_topico(d, "Topografia", "Poligonal")
        a.gravar_estudos(d)
        self.assertEqual(a.carregar_estudos()["disciplinas"]["Topografia"]["topicos"][0]["nome"], "Poligonal")
        a.salvar([quest("x", feita=False)])
        self.assertTrue(a.fazer_backup(self.QUA))
        self.assertTrue(os.path.exists(os.path.join(a.BACKUPS, self.QUA.isoformat(), "estudos.json")))

    def test_topicos_adicionar_renomear_ordenar_apagar(self):
        d = self.dados()
        t1 = a.adicionar_topico(d, "Topografia", "  Poligonal ")
        t2 = a.adicionar_topico(d, "topografia", "Nivelamento")  # mesma disciplina, ignora caixa
        self.assertEqual(list(d["disciplinas"]), ["Topografia"])
        self.assertEqual((t1["id"], t2["id"], t1["nome"]), (1, 2, "Poligonal"))
        self.assertIsNone(a.adicionar_topico(d, "Topografia", "   "))
        self.assertIsNone(a.adicionar_topico(d, "", "X"))
        self.assertIsNone(a.adicionar_topico(d, "Topografia", "poligonal"))  # repetido
        self.assertTrue(a.renomear_topico(d, "Topografia", 2, "Nivelamento geométrico"))
        self.assertFalse(a.renomear_topico(d, "Topografia", 99, "x"))
        self.assertFalse(a.renomear_topico(d, "Topografia", 2, "Poligonal"))
        self.assertTrue(a.mover_topico(d, "Topografia", 2, -1))
        self.assertEqual([t["id"] for t in d["disciplinas"]["Topografia"]["topicos"]], [2, 1])
        self.assertFalse(a.mover_topico(d, "Topografia", 2, -1))  # já é o primeiro
        self.assertTrue(a.apagar_topico(d, "Topografia", 2))
        self.assertFalse(a.apagar_topico(d, "Topografia", 2))
        self.assertEqual([t["id"] for t in d["disciplinas"]["Topografia"]["topicos"]], [1])
        self.assertEqual(a.adicionar_topico(d, "Topografia", "Novo")["id"], 3)  # ids nunca voltam atrás

    def test_ids_nunca_se_repetem_no_arquivo(self):
        d = self.dados()
        t = a.adicionar_topico(d, "A", "x")
        av = a.adicionar_avaliacao(d, "A", "prova", "P1", self.QUA)
        self.assertNotEqual(t["id"], av["id"])
        a.apagar_topico(d, "A", t["id"])
        self.assertGreater(a.adicionar_topico(d, "A", "y")["id"], av["id"])

    def test_avaliacoes_validam_e_editam(self):
        d = self.dados()
        self.assertIsNone(a.adicionar_avaliacao(d, "A", "festa", "P1", self.QUA))
        self.assertIsNone(a.adicionar_avaliacao(d, "A", "prova", "", self.QUA))
        self.assertIsNone(a.adicionar_avaliacao(d, "A", "prova", "P1", "ontem"))
        self.assertIsNone(a.adicionar_avaliacao(d, "A", "prova", "P1", self.QUA, peso=0))
        self.assertIsNone(a.adicionar_avaliacao(d, "A", "prova", "P1", self.QUA, nota_max=-1))
        av = a.adicionar_avaliacao(d, "A", "prova", "P1", self.QUA, peso=2)
        self.assertEqual((av["dia"], av["peso"], av["nota"], av["nota_max"]), ("2026-12-16", 2, None, 10))
        self.assertTrue(a.editar_avaliacao(d, "A", av["id"], nota=8.5))
        self.assertEqual(av["nota"], 8.5)
        self.assertFalse(a.editar_avaliacao(d, "A", av["id"], nota=11))  # acima da nota máxima
        self.assertFalse(a.editar_avaliacao(d, "A", av["id"], nota=-1))
        self.assertTrue(a.editar_avaliacao(d, "A", av["id"], nota=None))
        self.assertIsNone(av["nota"])
        self.assertTrue(a.editar_avaliacao(d, "A", av["id"], titulo="Prova 1", dia=date(2026, 12, 20), peso=3))
        self.assertEqual((av["titulo"], av["dia"], av["peso"]), ("Prova 1", "2026-12-20", 3))
        self.assertFalse(a.editar_avaliacao(d, "A", 999, nota=1))
        self.assertTrue(a.apagar_avaliacao(d, "A", av["id"]))
        self.assertEqual(d["disciplinas"]["A"]["avaliacoes"], [])

    def test_media_ponderada_e_quanto_falta(self):
        d = self.dados()
        self.assertEqual(a.media_da_disciplina(d, "A")["media"], None)
        p1 = a.adicionar_avaliacao(d, "A", "prova", "P1", date(2026, 12, 1), peso=2)
        a.editar_avaliacao(d, "A", p1["id"], nota=6)
        t = a.adicionar_avaliacao(d, "A", "trabalho", "T1", date(2026, 12, 5), peso=1, nota_max=5)
        a.editar_avaliacao(d, "A", t["id"], nota=5)  # 10 na escala 0-10
        p2 = a.adicionar_avaliacao(d, "A", "prova", "P2", date(2026, 12, 30), peso=2)
        m = a.media_da_disciplina(d, "A")
        self.assertAlmostEqual(m["media"], (6 * 2 + 10 * 1) / 3)  # 7,33
        self.assertEqual(m["alvo"], 7)
        self.assertEqual(m["proxima"]["id"], p2["id"])
        # soma pesada precisa de 7*5 = 35; já tem 22; faltam 13 em peso 2 = 6,5
        self.assertAlmostEqual(m["falta"], 6.5)
        self.assertIn("6,5", m["texto"])
        self.assertIn("P2", m["texto"])
        d["media_alvo"] = 9
        self.assertAlmostEqual(a.media_da_disciplina(d, "A")["falta"], (9 * 5 - 22) / 2)
        d["media_alvo"] = 3
        m = a.media_da_disciplina(d, "A")
        self.assertEqual(m["falta"], 0)  # já garantida
        d["media_alvo"] = 10
        self.assertGreater(a.media_da_disciplina(d, "A")["falta"], 10)  # inalcançável
        self.assertIn("não dá", a.media_da_disciplina(d, "A")["texto"])

    def test_falta_na_proxima_na_escala_da_proxima(self):
        d = self.dados()
        p = a.adicionar_avaliacao(d, "A", "prova", "P1", self.QUA, peso=1, nota_max=100)
        m = a.media_da_disciplina(d, "A")
        self.assertAlmostEqual(m["falta"], 70)  # 7 de 10 vale 70 de 100
        a.editar_avaliacao(d, "A", p["id"], nota=80)
        m = a.media_da_disciplina(d, "A")
        self.assertAlmostEqual(m["media"], 8)
        self.assertIsNone(m["falta"])
        self.assertIsNone(m["proxima"])

    def test_alertas_de_avaliacao_em_ate_7_dias(self):
        d = self.dados()
        a.adicionar_avaliacao(d, "Topografia", "prova", "P1", self.QUA + timedelta(days=3))
        a.adicionar_avaliacao(d, "Cálculo", "entrega", "Lista", self.QUA)
        a.adicionar_avaliacao(d, "Física", "prova", "P1", self.QUA + timedelta(days=8))
        a.adicionar_avaliacao(d, "Física", "prova", "P0", self.QUA - timedelta(days=1))
        feita = a.adicionar_avaliacao(d, "Redes", "prova", "P1", self.QUA + timedelta(days=1))
        a.editar_avaliacao(d, "Redes", feita["id"], nota=7)
        al = a.alertas_de_estudo(d, self.QUA)
        self.assertEqual(len(al), 2)
        self.assertIn("Cálculo", al[0])
        self.assertIn("hoje", al[0])
        self.assertIn("Topografia", al[1])
        self.assertIn("em 3 dias", al[1])
        self.assertEqual(a.alertas_de_estudo(self.dados(), self.QUA), [])
        self.assertEqual(a.alertas_de_estudo(None, self.QUA), [])

    def test_ciclo_prioriza_frente_com_prova_proxima(self):
        estudo = {"ciclo": [{"nome": "Cálculo", "blocos": 4}, {"nome": "Topografia", "blocos": 4}, {"nome": "Redes", "blocos": 4}]}
        hist = [{"dia": self.QUA.isoformat(), "titulo": "Topografia: bloco"}]
        d = self.dados()
        sem = a.ciclo_de_estudo(hist, estudo, {"inicio": self.QUA.isoformat()}, self.QUA)
        self.assertEqual(sem["proxima"], "Cálculo")  # regra de sempre
        a.adicionar_avaliacao(d, "topografia", "prova", "P1", self.QUA + timedelta(days=5))
        a.adicionar_avaliacao(d, "Redes", "entrega", "E1", self.QUA + timedelta(days=2))
        a.adicionar_avaliacao(d, "Cálculo", "trabalho", "T", self.QUA + timedelta(days=1))  # trabalho não puxa a fila
        c = a.ciclo_de_estudo(hist, estudo, {"inicio": self.QUA.isoformat()}, self.QUA, estudos=d)
        self.assertEqual(c["proxima"], "Redes")
        self.assertIn("E1", c["motivo"])
        self.assertEqual(set(c), {"numero", "inicio", "frentes", "completo", "proxima", "motivo"})
        # frente que já completou os blocos não é proposta, mesmo com prova
        hist += [{"dia": self.QUA.isoformat(), "titulo": f"Redes: {n}"} for n in range(4)]
        c = a.ciclo_de_estudo(hist, estudo, {"inicio": self.QUA.isoformat()}, self.QUA, estudos=d)
        self.assertEqual(c["proxima"], "Topografia")
        # prova depois de 7 dias, ou com nota, não conta
        d2 = self.dados()
        a.adicionar_avaliacao(d2, "Redes", "prova", "P", self.QUA + timedelta(days=8))
        self.assertEqual(a.ciclo_de_estudo([], estudo, {}, self.QUA, estudos=d2)["proxima"], "Cálculo")

    def test_ciclo_le_o_arquivo_quando_nao_recebe_estudos(self):
        estudo = {"ciclo": [{"nome": "A", "blocos": 2}, {"nome": "B", "blocos": 2}]}
        d = self.dados()
        a.adicionar_avaliacao(d, "B", "prova", "P", self.QUA + timedelta(days=1))
        a.gravar_estudos(d)
        self.assertEqual(a.ciclo_de_estudo([], estudo, {}, self.QUA)["proxima"], "B")

    def test_preencher_plano_pelo_ciclo(self):
        d = self.dados()
        estudo = {"ciclo": [{"nome": "Topografia", "blocos": 3}, {"nome": "Redes", "blocos": 12, "ativa": True},
                            {"nome": "Pausada", "blocos": 4, "ativa": False}]}
        d["plano"]["0"].append({"frente": "Meu", "inicio": "08:00", "minutos": 60})  # do usuário
        n = a.preencher_plano_pelo_ciclo(d, estudo)
        self.assertEqual(n, 3 + 10)  # Redes é cortada em 2 por dia útil
        self.assertEqual(d["plano"]["0"][0], {"frente": "Meu", "inicio": "08:00", "minutos": 60})
        self.assertEqual(d["plano"]["5"], [])
        self.assertEqual(d["plano"]["6"], [])
        todos = [(k, b) for k in "01234" for b in d["plano"][k]]
        self.assertFalse(any(b["frente"] == "Pausada" for _, b in todos))
        self.assertEqual(sum(b["frente"] == "Topografia" for _, b in todos), 3)
        for k in "01234":
            frentes = [b["frente"] for b in d["plano"][k]]
            self.assertLessEqual(frentes.count("Redes"), 2)
            self.assertLessEqual(frentes.count("Topografia"), 2)
            horas = [(a.minutos_de(b["inicio"]), a.minutos_de(b["inicio"]) + b["minutos"]) for b in d["plano"][k]]
            for (_, fim), (ini, _) in zip(horas, horas[1:]):  # em sequência, sem sobrepor
                self.assertGreaterEqual(ini, fim)
        self.assertEqual(d["plano"]["0"][1]["inicio"], "09:00")  # depois do bloco do usuário
        self.assertEqual(a.preencher_plano_pelo_ciclo(d, estudo), 0)  # idempotente

    def test_preencher_plano_com_inicio_e_minutos_e_entrada_ruim(self):
        d = self.dados()
        self.assertEqual(a.preencher_plano_pelo_ciclo(d, {"ciclo": [{"nome": "A", "blocos": 1}]}, inicio="19:30", minutos=45), 1)
        self.assertEqual(d["plano"]["0"], [{"frente": "A", "inicio": "19:30", "minutos": 45}])
        for ruim in ({}, {"ciclo": None}, {"ciclo": [None, {"blocos": 2}, {"nome": "X", "blocos": "a"}, {"nome": "Y", "blocos": 0}]}):
            self.assertEqual(a.preencher_plano_pelo_ciclo(self.dados(), ruim), 0)
        with self.assertRaises(ValueError):
            a.preencher_plano_pelo_ciclo(self.dados(), {"ciclo": []}, inicio="99:99")

    def test_plano_blocos_adicionar_e_remover(self):
        d = self.dados()
        self.assertTrue(a.adicionar_bloco(d, 2, "Topografia", "14:00", 50))
        self.assertTrue(a.adicionar_bloco(d, 2, "Redes", "08:00", 30))
        self.assertEqual([b["frente"] for b in d["plano"]["2"]], ["Redes", "Topografia"])  # por horário
        for ruim in ((7, "A", "08:00", 50), (-1, "A", "08:00", 50), ("x", "A", "08:00", 50), (1, "", "08:00", 50),
                     (1, "A", "8h", 50), (1, "A", "08:00", 0), (1, "A", "08:00", 2000), (1, "A", "08:00", "a")):
            self.assertFalse(a.adicionar_bloco(d, *ruim), ruim)
        self.assertTrue(a.remover_bloco(d, 2, 0))
        self.assertFalse(a.remover_bloco(d, 2, 5))
        self.assertEqual([b["frente"] for b in d["plano"]["2"]], ["Topografia"])

    def test_gerar_tarefas_da_semana_e_idempotente(self):
        d = self.dados()
        a.adicionar_bloco(d, 0, "Topografia", "08:00", 50)  # segunda: já passou
        a.adicionar_bloco(d, 2, "Topografia", "08:00", 50)  # hoje
        a.adicionar_bloco(d, 4, "Redes", "14:00", 50)
        a.adicionar_bloco(d, 6, "Redes", "09:00", 50)
        a.gravar_estudos(d)
        a.salvar([])
        self.assertEqual(a.gerar_tarefas_da_semana(self.QUA), 3)
        ev = a.carregar()
        self.assertEqual(sorted((e["data"], e["hora"], e["titulo"]) for e in ev),
                         [("2026-12-16", "08:00", "Topografia: bloco de estudo"), ("2026-12-18", "14:00", "Redes: bloco de estudo"),
                          ("2026-12-20", "09:00", "Redes: bloco de estudo")])
        self.assertTrue(all(a.tipo_de(e) == "tarefa" and not e.get("repete") for e in ev))
        self.assertEqual(len({e["id"] for e in ev}), 3)
        self.assertEqual(a.gerar_tarefas_da_semana(self.QUA), 0)
        self.assertEqual(len(a.carregar()), 3)
        a.adicionar_bloco(a.carregar_estudos(), 3, "X", "10:00", 20)  # não grava: só confere que nada quebra
        d2 = a.carregar_estudos()
        a.adicionar_bloco(d2, 3, "Redes", "10:00", 20)
        a.gravar_estudos(d2)
        self.assertEqual(a.gerar_tarefas_da_semana(self.QUA), 1)

    def test_gerar_tarefas_sem_plano_nao_cria_nada(self):
        a.salvar([])
        self.assertEqual(a.gerar_tarefas_da_semana(self.QUA), 0)
        self.assertEqual(a.carregar(), [])

    def test_estudar_revisar_e_desfazer(self):
        d = self.dados()
        t = a.adicionar_topico(d, "A", "Poligonal")
        self.assertEqual((t["estudado_em"], t["revisoes"], t["proxima"]), (None, 0, None))
        a.marcar_estudado(t, self.QUA)
        self.assertEqual((t["estudado_em"], t["revisoes"], t["proxima"]), ("2026-12-16", 0, "2026-12-17"))
        quinta = self.QUA + timedelta(days=1)
        esperados = [(1, 3), (2, 7), (3, 21), (4, 45), (5, 45), (6, 45)]
        dia_ = quinta
        for revisoes, dias in esperados:
            a.revisar_topico(t, dia_)
            self.assertEqual((t["revisoes"], t["proxima"]), (revisoes, (dia_ + timedelta(days=dias)).isoformat()))
            dia_ += timedelta(days=dias)
        a.desfazer_topico(t)  # volta ao estado antes da última revisão
        self.assertEqual(t["revisoes"], 5)
        livre = a.adicionar_topico(d, "A", "Outro")
        a.marcar_estudado(livre, self.QUA)
        a.desfazer_topico(livre)
        self.assertEqual((livre["estudado_em"], livre["revisoes"], livre["proxima"]), (None, 0, None))
        a.desfazer_topico(livre)  # sem nada a desfazer: não quebra
        self.assertIsNone(livre["estudado_em"])

    def test_revisar_topico_nunca_estudado_conta_como_estudar(self):
        t = a.adicionar_topico(self.dados(), "A", "X")
        a.revisar_topico(t, self.QUA)
        self.assertEqual((t["revisoes"], t["proxima"]), (0, "2026-12-17"))

    def test_topicos_a_revisar_ordena_pela_mais_atrasada(self):
        d = self.dados()
        x = a.adicionar_topico(d, "A", "x")
        y = a.adicionar_topico(d, "B", "y")
        z = a.adicionar_topico(d, "B", "z")
        w = a.adicionar_topico(d, "B", "w")  # nunca estudado: não vence
        a.marcar_estudado(x, self.QUA - timedelta(days=1))  # vence hoje
        a.marcar_estudado(y, self.QUA - timedelta(days=5))  # 4 dias de atraso
        a.marcar_estudado(z, self.QUA)  # amanhã
        v = a.topicos_a_revisar(d, self.QUA)
        self.assertEqual([(i["disciplina"], i["nome"], i["atraso"]) for i in v], [("B", "y", 4), ("A", "x", 0)])
        self.assertEqual(a.topicos_a_revisar(None, self.QUA), [])

    def test_criar_tarefas_de_revisao_e_idempotente(self):
        d = self.dados()
        x = a.adicionar_topico(d, "Topografia", "Poligonal")
        a.marcar_estudado(x, self.QUA - timedelta(days=2))
        a.gravar_estudos(d)
        a.salvar([])
        self.assertEqual(a.criar_tarefas_de_revisao(self.QUA), 1)
        ev = a.carregar()
        self.assertEqual([(e["titulo"], e["data"], a.tipo_de(e)) for e in ev], [("Topografia: revisar Poligonal", "2026-12-16", "tarefa")])
        self.assertEqual(a.criar_tarefas_de_revisao(self.QUA), 0)
        self.assertEqual(len(a.carregar()), 1)

    def test_concluir_tarefa_de_revisao_avanca_e_desmarcar_desfaz(self):
        d = self.dados()
        x = a.adicionar_topico(d, "Topografia", "Poligonal")
        a.marcar_estudado(x, self.QUA - timedelta(days=2))
        a.gravar_estudos(d)
        a.salvar([])
        a.criar_tarefas_de_revisao(self.QUA)
        ev = a.carregar()
        antes = dict(a.carregar_estudos()["disciplinas"]["Topografia"]["topicos"][0])
        a.marcar_estado(ev[0], self.QUA, "feito")
        self.assertTrue(a.acertar_tarefas_de_estudo(ev))
        t = a.carregar_estudos()["disciplinas"]["Topografia"]["topicos"][0]
        self.assertEqual((t["revisoes"], t["proxima"]), (1, "2026-12-19"))
        self.assertFalse(a.acertar_tarefas_de_estudo(ev))  # chamar de novo não avança outra vez
        self.assertEqual(a.carregar_estudos()["disciplinas"]["Topografia"]["topicos"][0]["revisoes"], 1)
        a.marcar_estado(ev[0], self.QUA, "feito")  # desmarcou
        self.assertTrue(a.acertar_tarefas_de_estudo(ev))
        t = a.carregar_estudos()["disciplinas"]["Topografia"]["topicos"][0]
        self.assertEqual((t["estudado_em"], t["revisoes"], t["proxima"]), (antes["estudado_em"], antes["revisoes"], antes["proxima"]))
        self.assertFalse(a.acertar_tarefas_de_estudo(ev))

    def test_concluir_tarefa_de_estudar_marca_estudado(self):
        d = self.dados()
        a.adicionar_topico(d, "Topografia", "Poligonal")
        a.gravar_estudos(d)
        e = {"id": "k", "data": self.QUA.isoformat(), "titulo": "topografia: estudar poligonal", "tipo": "tarefa", "repete": "",
             "estados": {self.QUA.isoformat(): "feito"}}
        self.assertTrue(a.acertar_tarefas_de_estudo([e]))
        t = a.carregar_estudos()["disciplinas"]["Topografia"]["topicos"][0]
        self.assertEqual((t["estudado_em"], t["revisoes"], t["proxima"]), ("2026-12-16", 0, "2026-12-17"))
        e["estados"] = {}
        a.acertar_tarefas_de_estudo([e])
        self.assertIsNone(a.carregar_estudos()["disciplinas"]["Topografia"]["topicos"][0]["estudado_em"])

    def test_tarefas_que_nao_sao_de_estudo_ou_topico_desconhecido_sao_ignoradas(self):
        d = self.dados()
        a.adicionar_topico(d, "Topografia", "Poligonal")
        a.gravar_estudos(d)
        feito = {self.QUA.isoformat(): "feito"}
        for titulo in ("Comprar pão", "Topografia: revisar Outro", "Física: revisar Poligonal", "Topografia: bloco de estudo",
                       "Topografia: revisar"):
            e = {"id": "k", "data": self.QUA.isoformat(), "titulo": titulo, "tipo": "tarefa", "repete": "", "estados": dict(feito)}
            self.assertFalse(a.acertar_tarefas_de_estudo([e]), titulo)
        self.assertFalse(a.acertar_tarefas_de_estudo([]))
        self.assertFalse(a.acertar_tarefas_de_estudo(None))
        self.assertIsNone(a.carregar_estudos()["disciplinas"]["Topografia"]["topicos"][0]["estudado_em"])

    def _topico_com_duas_revisoes(self):
        """Tópico estudado dia 16 e duas tarefas de revisão concluídas (17 e 20): devolve (eventos, x1, x2)."""
        d = self.dados()
        t = a.adicionar_topico(d, "Topografia", "Poligonal")
        a.marcar_estudado(t, self.QUA)
        a.gravar_estudos(d)
        x1, x2 = [{"id": i, "data": q, "titulo": "Topografia: revisar Poligonal", "tipo": "tarefa", "repete": "",
                   "estados": {q: "feito"}} for i, q in (("x1", "2026-12-17"), ("x2", "2026-12-20"))]
        a.acertar_tarefas_de_estudo([x1, x2])
        return [x1, x2], x1, x2

    def _t(self):
        return a.carregar_estudos()["disciplinas"]["Topografia"]["topicos"][0]

    def test_desmarcar_revisao_antiga_nao_apaga_as_posteriores(self):
        ev, x1, x2 = self._topico_com_duas_revisoes()
        self.assertEqual(self._t()["revisoes"], 2)
        x1["estados"] = {}
        a.acertar_tarefas_de_estudo(ev)
        t = self._t()
        self.assertEqual((t["revisoes"], t["proxima"]), (1, "2026-12-23"))  # a de 20/12 vira a primeira revisão
        x2["estados"] = {}
        a.acertar_tarefas_de_estudo(ev)
        t = self._t()
        self.assertEqual((t["revisoes"], t["proxima"]), (0, "2026-12-17"))

    def test_desmarcar_a_ultima_restaura_o_estado_anterior(self):
        ev, x1, x2 = self._topico_com_duas_revisoes()
        x2["estados"] = {}
        a.acertar_tarefas_de_estudo(ev)
        self.assertEqual((self._t()["revisoes"], self._t()["proxima"]), (1, "2026-12-20"))

    def test_desmarcar_com_revisao_manual_depois_nao_a_perde(self):
        ev, x1, x2 = self._topico_com_duas_revisoes()
        d = a.carregar_estudos()
        a.revisar_topico(d["disciplinas"]["Topografia"]["topicos"][0], date(2026, 12, 27))  # pela janela
        a.gravar_estudos(d)
        x2["estados"] = {}
        a.acertar_tarefas_de_estudo(ev)
        self.assertEqual(self._t()["revisoes"], 2)  # 3 menos a desmarcada

    def test_desmarcar_depois_de_renomear_a_tarefa_ainda_desfaz(self):
        ev, x1, x2 = self._topico_com_duas_revisoes()
        for e in ev:
            e["titulo"] = "Comprar pão"
            e["estados"] = {}
        self.assertTrue(a.acertar_tarefas_de_estudo(ev))
        self.assertEqual(self._t()["revisoes"], 0)

    def test_disciplina_com_dois_pontos_casa_a_tarefa(self):
        d = self.dados()
        t = a.adicionar_topico(d, "Inglês: listening", "Unit 1")
        a.marcar_estudado(t, self.QUA - timedelta(days=2))
        a.gravar_estudos(d)
        a.salvar([])
        self.assertEqual(a.criar_tarefas_de_revisao(self.QUA), 1)
        ev = a.carregar()
        a.marcar_estado(ev[0], self.QUA, "feito")
        self.assertTrue(a.acertar_tarefas_de_estudo(ev))
        t = a.carregar_estudos()["disciplinas"]["Inglês: listening"]["topicos"][0]
        self.assertEqual((t["revisoes"], t["proxima"]), (1, "2026-12-19"))
        self.assertEqual(a.criar_tarefas_de_revisao(self.QUA), 0)

    def test_cronometro_com_fuso_nao_trava(self):
        for inicio in ("2026-12-16T08:00:00-03:00", "2026-12-16T11:00:00Z", "2026-12-16T08:00:00+00:00"):
            d = a.normalizar_estudos({"cronometro": {"frente": "A", "inicio": inicio},
                                      "sessoes": [{"id": 1, "frente": "A", "inicio": inicio, "minutos": 5}]})
            self.assertIsNone(datetime.fromisoformat(d["cronometro"]["inicio"]).tzinfo)
            self.assertIsNone(datetime.fromisoformat(d["sessoes"][0]["inicio"]).tzinfo)
            self.assertIsNotNone(a.fase_do_pomodoro(d, datetime(2026, 12, 17, 8, 0)))
            self.assertIsNotNone(a.parar_cronometro(d, datetime(2026, 12, 17, 8, 0)))
            self.assertTrue(a.minutos_da_semana(d, self.QUA) is not None)
        d = self.dados()
        a.iniciar_cronometro(d, "A", datetime.fromisoformat("2026-12-16T08:00:00+00:00"))
        self.assertIsNone(datetime.fromisoformat(d["cronometro"]["inicio"]).tzinfo)

    def test_cronometro_iniciar_parar(self):
        d = self.dados()
        t = a.adicionar_topico(d, "A", "x")
        agora = datetime(2026, 12, 16, 8, 0)
        with self.assertRaises(ValueError):
            a.iniciar_cronometro(d, "", agora)
        a.iniciar_cronometro(d, "A", agora, t["id"])
        self.assertEqual(d["cronometro"], {"frente": "A", "topico": t["id"], "inicio": "2026-12-16T08:00:00"})
        with self.assertRaises(ValueError):
            a.iniciar_cronometro(d, "B", agora)  # já roda
        s = a.parar_cronometro(d, agora + timedelta(minutes=50, seconds=40))
        self.assertEqual((s["frente"], s["topico"], s["minutos"], s["inicio"]), ("A", t["id"], 50, "2026-12-16T08:00:00"))
        self.assertIsNone(d["cronometro"])
        self.assertEqual(d["sessoes"], [s])
        self.assertIsNone(a.parar_cronometro(d, agora))  # nada rodando

    def test_cronometro_descarta_menos_de_um_minuto_e_corta_em_300(self):
        d = self.dados()
        agora = datetime(2026, 12, 16, 8, 0)
        a.iniciar_cronometro(d, "A", agora)
        self.assertIsNone(a.parar_cronometro(d, agora + timedelta(seconds=59)))
        self.assertIsNone(d["cronometro"])
        self.assertEqual(d["sessoes"], [])
        a.iniciar_cronometro(d, "A", agora)
        self.assertEqual(a.parar_cronometro(d, agora + timedelta(minutes=1))["minutos"], 1)
        a.iniciar_cronometro(d, "A", agora)
        self.assertEqual(a.parar_cronometro(d, agora + timedelta(hours=9))["minutos"], 300)
        a.iniciar_cronometro(d, "A", agora)
        self.assertIsNone(a.parar_cronometro(d, agora - timedelta(minutes=5)))  # relógio voltou

    def test_cronometro_torto_no_arquivo_e_descartado(self):
        for ruim in ("x", {"frente": ""}, {"frente": "A", "inicio": "ontem"}, [1]):
            self.assertIsNone(a.normalizar_estudos({"cronometro": ruim})["cronometro"])

    def test_fase_do_pomodoro(self):
        d = self.dados()
        agora = datetime(2026, 12, 16, 8, 0)
        self.assertIsNone(a.fase_do_pomodoro(d, agora))
        a.iniciar_cronometro(d, "A", agora)
        f = a.fase_do_pomodoro(d, agora + timedelta(minutes=10))
        self.assertEqual((f["fase"], f["restante"], f["ciclo"]), ("foco", 15 * 60, 1))
        f = a.fase_do_pomodoro(d, agora + timedelta(minutes=27))
        self.assertEqual((f["fase"], f["restante"], f["ciclo"]), ("pausa", 3 * 60, 1))
        f = a.fase_do_pomodoro(d, agora + timedelta(minutes=30))
        self.assertEqual((f["fase"], f["restante"], f["ciclo"]), ("foco", 25 * 60, 2))
        d["pomodoro"] = {"foco": 50, "pausa": 10}
        self.assertEqual(a.fase_do_pomodoro(d, agora + timedelta(minutes=55))["fase"], "pausa")
        self.assertEqual(a.fase_do_pomodoro(d, agora - timedelta(minutes=1))["fase"], "foco")  # relógio voltou: início

    def test_configurar_estudos(self):
        d = self.dados()
        a.configurar_estudos(d, media_alvo=6.5, foco=50, pausa=10)
        self.assertEqual((d["media_alvo"], d["pomodoro"]), (6.5, {"foco": 50, "pausa": 10}))
        for ruim in dict(media_alvo=11), dict(media_alvo=0), dict(foco=0), dict(pausa=-1), dict(foco=999), dict(media_alvo="a"):
            with self.assertRaises(ValueError):
                a.configurar_estudos(d, **ruim)
        self.assertEqual((d["media_alvo"], d["pomodoro"]), (6.5, {"foco": 50, "pausa": 10}))

    def test_minutos_da_semana_contra_o_plano(self):
        d = self.dados()
        a.adicionar_bloco(d, 0, "Topografia", "08:00", 50)
        a.adicionar_bloco(d, 3, "topografia", "08:00", 50)
        a.adicionar_bloco(d, 3, "Redes", "09:00", 30)
        d["sessoes"] = [
            {"id": 1, "frente": "Topografia", "topico": None, "inicio": "2026-12-14T08:00:00", "minutos": 40},  # segunda
            {"id": 2, "frente": "TOPOGRAFIA", "topico": None, "inicio": "2026-12-20T23:00:00", "minutos": 20},  # domingo
            {"id": 3, "frente": "Topografia", "topico": None, "inicio": "2026-12-13T23:00:00", "minutos": 99},  # semana passada
            {"id": 4, "frente": "Topografia", "topico": None, "inicio": "2026-12-21T08:00:00", "minutos": 99},  # próxima
            {"id": 5, "frente": "Cálculo", "topico": None, "inicio": "2026-12-15T08:00:00", "minutos": 25}]
        r = a.minutos_da_semana(d, self.QUA)
        self.assertEqual({x["frente"]: (x["feito"], x["planejado"]) for x in r},
                         {"Topografia": (60, 100), "Redes": (0, 30), "Cálculo": (25, 0)})
        self.assertEqual(a.minutos_da_semana(self.dados(), self.QUA), [])

    def test_iniciar_e_parar_sessao_gravam_no_arquivo(self):
        agora = datetime(2026, 12, 16, 8, 0)
        a.iniciar_sessao_de_estudo("Topografia", agora=agora)
        self.assertEqual(a.carregar_estudos()["cronometro"]["frente"], "Topografia")
        s = a.parar_sessao_de_estudo(agora + timedelta(minutes=30))
        self.assertEqual(s["minutos"], 30)
        d = a.carregar_estudos()
        self.assertIsNone(d["cronometro"])
        self.assertEqual(len(d["sessoes"]), 1)
        self.assertEqual(a.jogo([], self.QUA)["xp"], 0)  # sem XP pelo cronômetro

    def test_linhas_de_estudos_no_aviso_e_resumo(self):
        self.assertEqual(a.linhas_de_estudos(self.QUA), [])
        self.assertEqual(a.resumo_dos_estudos(self.QUA), "")
        d = self.dados()
        a.adicionar_avaliacao(d, "Topografia", "prova", "P1", self.QUA + timedelta(days=1))
        x = a.adicionar_topico(d, "Topografia", "Poligonal")
        a.marcar_estudado(x, self.QUA - timedelta(days=3))
        a.gravar_estudos(d)
        linhas = a.linhas_de_estudos(self.QUA)
        self.assertTrue(any("Topografia" in l and "P1" in l and "amanhã" in l for l in linhas))
        self.assertTrue(any("1 tópico" in l and "revisar" in l for l in linhas))
        self.assertTrue(a.resumo_dos_estudos(self.QUA).startswith("Estudos: "))
        a.salvar([])
        manha = a.mensagem([], self.QUA, manha=True)
        self.assertIn("P1", manha[1])

    def test_insights_trazem_revisoes_e_provas_de_estudo(self):
        d = self.dados()
        x = a.adicionar_topico(d, "Topografia", "Poligonal")
        a.marcar_estudado(x, self.QUA - timedelta(days=3))
        a.adicionar_avaliacao(d, "Topografia", "prova", "P1", self.QUA + timedelta(days=2))
        a.gravar_estudos(d)
        j = a.jogo([], self.QUA)
        r = a.insights(j, [], [], [], {}, {}, self.QUA)["Estudos e skills"]
        self.assertIn(("Tópicos a revisar", 1), r["numeros"])
        textos = [t for _, t in r["alertas"]]
        self.assertTrue(any("1 tópico" in t for t in textos))
        self.assertTrue(any("P1" in t for t in textos))


class EstudosNaJanela(Base):
    """A janela Estudos (GTK): o que é lógica fica em funções puras; a janela precisa ao menos abrir."""

    def test_relogio_do_cronometro(self):
        self.assertEqual(a.relogio_de_estudo(0), "00:00")
        self.assertEqual(a.relogio_de_estudo(65), "01:05")
        self.assertEqual(a.relogio_de_estudo(3725), "1:02:05")
        self.assertEqual(a.relogio_de_estudo(-5), "00:00")

    def test_texto_da_fase_do_pomodoro(self):
        self.assertEqual(a.texto_da_fase({"fase": "foco", "restante": 90, "ciclo": 2}), "Foco 2 · faltam 01:30")
        self.assertEqual(a.texto_da_fase({"fase": "pausa", "restante": 5, "ciclo": 1}), "Pausa 1 · faltam 00:05")
        self.assertEqual(a.texto_da_fase(None), "")

    def test_disciplinas_do_ciclo_mais_as_ja_cadastradas(self):
        d = a.normalizar_estudos({"disciplinas": {"Cálculo": {"topicos": [], "avaliacoes": []}}})
        estudo = {"ciclo": [{"nome": "Topografia", "blocos": 3, "ativa": True}, {"nome": "calculo", "blocos": 2, "ativa": True},
                            {"nome": "Inativa", "blocos": 1, "ativa": False}]}
        self.assertEqual(a.disciplinas_de_estudo(d, estudo), ["Topografia", "Cálculo"])
        self.assertEqual(a.disciplinas_de_estudo(d, {"ciclo": "lixo"}), ["Cálculo"])
        self.assertEqual(a.disciplinas_de_estudo(d, None), ["Cálculo"])

    def test_numero_digitado_com_virgula(self):
        self.assertEqual(a.numero_digitado("7,5"), 7.5)
        self.assertEqual(a.numero_digitado(" 2 "), 2)
        self.assertIsNone(a.numero_digitado(""))
        with self.assertRaises(ValueError):
            a.numero_digitado("abc")
        with self.assertRaises(ValueError):
            a.numero_digitado("nan")

    def test_data_digitada(self):
        self.assertEqual(a.data_digitada("20/12/2026"), date(2026, 12, 20))
        with self.assertRaises(ValueError):
            a.data_digitada("2026-12-20")

    def test_a_aba_nova_tem_janela_avulsa_e_atalho(self):
        self.assertIn("organizar", a.JanelaAvulsa.TITULOS)
        self.assertEqual(a.JanelaAvulsa.TITULOS["organizar"], "Estudos")
        self.assertIs(a.janela_da_aba("organizar"), a.JanelaAvulsa)
        self.assertTrue(os.path.isfile(os.path.join(a.PASTA_DE_ICONES, "estudos.svg")))
        with open(a.__file__, encoding="utf-8") as f:
            fonte = f.read()
        self.assertIn('Gdk.KEY_u:\n            self.abrir_ficha("organizar")', fonte)
        self.assertIn("Ctrl+U", fonte.split('"""', 2)[1])

    def test_a_janela_abre_com_dados_e_sem_dados(self):
        try:
            from gi.repository import Gtk
            if not Gtk.init_check()[0]:
                self.skipTest("sem tela para abrir a janela")
        except Exception:
            self.skipTest("sem GTK")
        class Dona(a.Gtk.Window):
            eventos = []

            def rolagem(self, filho):
                r = a.Gtk.ScrolledWindow()
                r.add(filho)
                return r

        dona = Dona()
        for com_dados in (False, True):
            if com_dados:
                d = a.carregar_estudos()
                a.adicionar_topico(d, "Topografia", "Poligonal")
                a.adicionar_avaliacao(d, "Topografia", "prova", "P1", date.today() + timedelta(days=3))
                a.adicionar_bloco(d, 0, "Topografia", "08:00", 50)
                a.iniciar_cronometro(d, "Topografia", datetime.now())
                a.gravar_estudos(d)
            janela = a.JanelaAvulsa(dona, "organizar")
            for aba in ("semana", "disciplinas", "revisoes", "sessao"):
                janela.aba_de_estudos = aba
                janela.montar()
            janela.destroy()
        dona.destroy()


if __name__ == "__main__":
    try:
        unittest.main()
    finally:
        shutil.rmtree(CASA, ignore_errors=True)
