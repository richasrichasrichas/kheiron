#!/usr/bin/env python3
"""Testes das regras da agenda. Roda numa pasta pessoal temporária; não toca nos seus dados."""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from importlib.machinery import SourceFileLoader

CASA = tempfile.mkdtemp(prefix="agenda-teste-")
os.environ["HOME"] = CASA
sys.dont_write_bytecode = True
_carregador = SourceFileLoader("agenda", os.path.join(os.path.dirname(os.path.abspath(__file__)), "../scripts/agenda"))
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


class Historico(Base):
    def test_apagar_e_editar_nao_mudam_o_passado(self):
        e = quest("correr", feita=False, skill="esportes", repete="dia", data=dia(1).isoformat())
        a.salvar([e])
        self.concluir(e, dia(1))
        self.concluir(e)
        antes = a.jogo([e], HOJE)
        self.assertEqual((antes["xp"], antes["moedas"]), (200, 100 + antes["saque"]))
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

    def test_curva_e_classes(self):
        self.assertEqual([a.TABELA_XP[n - 1] for n in (2, 10, 99)], [83, 1154, 13034431])
        self.assertEqual(a.classe_do_conjunto({"esportes": 500, "meditacao": 450})[0], "Paladino")
        self.assertEqual(a.forma_da_classe({"esportes": a.TABELA_XP[9]})["nome"], "Bárbaro de ferro")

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
        self.assertEqual(a.sequencias({dia(3), dia(2)}, set(), HOJE), (0, 2))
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
        self.assertEqual(j["moedas"], 100 + j["saque"] - sum(c["custo"] for c in loja["compras"]))
        self.assertIsNone(a.comprar_descanso([], {"compras": [{"custo": 110}], "premios": []}, HOJE))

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
        self.assertFalse(a.comprar(eventos, loja, self.item(loja, "Botas do corredor"), HOJE))
        grimorio = self.item(loja, "Grimório das teias")
        self.assertTrue(a.comprar(eventos, loja, grimorio, HOJE))
        self.assertFalse(a.comprar(eventos, loja, grimorio, HOJE))
        j = a.jogo(eventos, HOJE, loja)
        self.assertEqual((j["moedas"], j["atributos"]["int"]), (300 + j["saque"], 10 + 12 + 2))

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


class Inimigos(Base):
    SEGUNDA = date(2026, 12, 7)

    def golpe(self, d, xp=25, skill=None):
        return {"dia": d.isoformat(), "xp": xp, "subeixo": skill}

    def test_um_por_skill(self):
        self.assertEqual(set(a.INIMIGOS), set(a.SUBEIXOS))

    def test_dano_fraqueza_e_saque(self):
        r = a.cacadas([], set(), HOJE)[-1]
        self.assertEqual((r["inicio"], r["vida"], r["dano"], r["derrotado"], r["saque"]), (self.SEGUNDA, 100, 0, False, 0))
        fraca = r["skill"]
        r = a.cacadas([self.golpe(HOJE, 50, fraca)], set(), HOJE)[-1]
        self.assertEqual((r["dano"], r["derrotado"], r["saque"]), (100, True, 20))
        r = a.cacadas([self.golpe(HOJE, 50), self.golpe(HOJE + timedelta(1), 100)], set(), HOJE)[-1]
        self.assertEqual((r["dano"], r["derrotado"]), (50, False))  # quest no futuro não conta

    def test_fuga_enfurece_e_descanso_enfraquece(self):
        skill = a.cacadas([], set(), HOJE)[-1]["skill"]
        daqui = HOJE + timedelta(70)  # a mesma skill volta 10 semanas depois
        semanas = a.cacadas([self.golpe(HOJE, 10)], set(), daqui)
        self.assertEqual(len(semanas), 11)
        self.assertTrue(semanas[0]["fugiu"])
        self.assertEqual((semanas[-1]["skill"], semanas[-1]["furia"], semanas[-1]["vida"]), (skill, 1, 130))
        self.assertFalse(semanas[-1]["fugiu"])  # a semana atual ainda não acabou
        parado = {self.SEGUNDA + timedelta(n) for n in range(7)}
        self.assertFalse(a.cacadas([self.golpe(HOJE, 10)], parado, daqui)[0]["fugiu"])
        self.assertEqual(a.cacadas([], {self.SEGUNDA, self.SEGUNDA + timedelta(1)}, HOJE)[-1]["vida"], 70)

    def test_vida_segue_o_ritmo_e_nasce_do_esquecido(self):
        antes = self.SEGUNDA - timedelta(7)
        historico = [self.golpe(antes, 100, "musica"), self.golpe(antes + timedelta(2), 100, "redes"),
                     self.golpe(antes + timedelta(3), 200, "idiomas")]
        r = a.cacadas(historico, set(), HOJE)[-1]
        self.assertEqual((r["skill"], r["vida"]), ("musica", 440))

    def test_saque_entra_nas_moedas_e_avisa(self):
        vazio = a.jogo([], HOJE)
        e = quest("golpe")
        a.salvar([e])
        a.atualizar_historico(e, HOJE)
        j = a.jogo([e], HOJE)
        self.assertEqual((j["moedas"], j["vitorias"]), (50 + 20, 1))
        self.assertIn("Primeira caçada", j["conquistas"])
        self.assertTrue(any(t.startswith("Inimigo derrotado") for t, _ in a.subidas(vazio, j)))
        self.assertIn("⚔", a.mensagem([], HOJE + timedelta(7), manha=True)[1])


class Expedicao(Base):
    def dia_sem(self, sala):
        return next(dia(n) for n in range(1, 400) if a.sala_do_dia(dia(n)) == sala)

    def contas(self, d, eventos=(), historico=(), reliquias=(), descanso=frozenset()):
        x = {**a.nova_expedicao(d), "reliquias": list(reliquias)}
        r = a.contas_do_dia(x, d, list(eventos), list(historico), descanso)
        return r["dano"], r["cura"], r["andares"]

    def test_dano_e_cura_do_dia(self):
        d = self.dia_sem("corredor")
        if d.weekday() == 6:
            self.skipTest("domingo")
        aberta = quest("a", feita=False, data=d.isoformat())
        feito = [{"dia": d.isoformat(), "dificuldade": "epica"}]
        self.assertEqual(self.contas(d), (10, 0, 0))
        self.assertEqual(self.contas(d, [aberta]), (18, 0, 0))
        self.assertEqual(self.contas(d, [aberta] * 9), (30, 0, 0))
        self.assertEqual(self.contas(d, [aberta], feito), (8, 0, 1))
        self.assertEqual(self.contas(d, historico=feito), (0, 10, 1))
        self.assertEqual(self.contas(d, historico=feito, reliquias=["botas", "presas", "cantil"]), (0, 25, 2))
        self.assertEqual(self.contas(d, [aberta], reliquias=["escudo", "pao"]), (9, 0, 0))
        self.assertEqual(self.contas(d, [aberta], descanso={d}), (0, 15, 0))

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


if __name__ == "__main__":
    try:
        unittest.main()
    finally:
        shutil.rmtree(CASA, ignore_errors=True)
