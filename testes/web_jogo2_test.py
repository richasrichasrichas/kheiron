#!/usr/bin/env python3
"""Rotas web de jogo-2 (web/rotas/jogo_2.py): Equipamento, bolsa, Expedição e Companheiros. HOME temporário."""
import os
import shutil
import sys
from datetime import date, timedelta
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from web_ajuda import a, ClienteWeb, unittest  # noqa: E402
import kheiron_test as kt  # noqa: E402


def hoje():
    return date.today()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = ClienteWeb()

    @classmethod
    def tearDownClass(cls):
        cls.web.parar()

    def setUp(self):
        shutil.rmtree(os.path.join(kt.CASA, ".local"), ignore_errors=True)

    def quest(self, ident, dificuldade="epica", atras=0, skill="programacao"):
        d = hoje() - timedelta(days=atras)
        e = {"id": ident, "data": d.isoformat(), "titulo": ident, "tipo": "tarefa", "repete": "",
             "dificuldade": dificuldade, "subeixo": skill, "estados": {}}
        a.marcar_estado(e, d, "feito")
        a.atualizar_historico(e, d)
        eventos = a.carregar() + [e]
        a.salvar(eventos)
        return e

    def dar_pecas(self, *idents, moedas=0):
        loja = a.carregar_loja()
        for i in idents:
            loja["compras"].append({"titulo": a.EQUIPAMENTOS[i][1], "custo": 0, "premio": "eq:" + i,
                                    "tipo": "equipamento", "unico": True})
        a.extras_da(loja)["moedas"] += moedas
        a.salvar_loja(loja)

    def expedicao(self, **campos):
        x = {**a.nova_expedicao(hoje()), **campos}
        a.salvar_expedicao(x)
        return x


class Equipamento(Base):
    def test_vazio(self):
        codigo, d = self.web.get("/api/jogo/equipamento")
        self.assertEqual(codigo, 200)
        self.assertEqual(len(d["espacos"]), len(a.ORDEM_DOS_ESPACOS))
        self.assertEqual(d["mochila"], [])
        self.assertEqual([h["tecla"] for h in d["habilidades"]], ["Q"])  # de mãos vazias: Fôlego
        self.assertNotIn(kt.CASA, str(d))

    def test_vestir_e_tirar(self):
        self.dar_pecas("claymore", "milicia")
        codigo, d = self.web.get("/api/jogo/equipamento")
        peca = next(p for p in d["mochila"] if p["id"] == "claymore")
        self.assertEqual(peca["raridade"], a.raridade_de("claymore"))
        self.assertTrue(peca["duas_maos"])
        self.assertEqual([h["tecla"] for h in peca["habilidades"]], ["Q", "W", "E"])
        codigo, d = self.web.post("/api/jogo/equipamento/vestir", {"id": "claymore"})
        self.assertEqual(codigo, 200)
        self.assertEqual(a.carregar_expedicao(hoje())["equipado"]["arma"], "claymore")
        escudo = next(e for e in d["espacos"] if e["espaco"] == "escudo")
        self.assertTrue(escudo["ocupado_pela_arma"])
        codigo, d = self.web.post("/api/jogo/equipamento/vestir", {"id": "claymore"})
        self.assertEqual(codigo, 200)
        self.assertNotIn("arma", a.carregar_expedicao(hoje())["equipado"])

    def test_recusas(self):
        self.assertEqual(self.web.post("/api/jogo/equipamento/vestir", {"id": "claymore"})[0], 404)  # não é sua
        self.assertEqual(self.web.post("/api/jogo/equipamento/vestir", {"id": "nao-existe"})[0], 404)
        self.assertEqual(self.web.post("/api/jogo/equipamento/vestir", {"id": 3})[0], 400)
        self.assertEqual(self.web.post("/api/jogo/equipamento/vestir", {})[0], 400)
        self.assertEqual(self.web.post("/api/jogo/equipamento/vestir", {"id": "x" * 500})[0], 400)

    def test_amaldicoada_pede_confirmacao_e_prende(self):
        outra = next(i for i in a.EQUIPAMENTOS if a.EQUIPAMENTOS[i][0] == "cabeca" and i not in a.MALDITOS)
        self.dar_pecas("m_coroa", outra)
        codigo, d = self.web.post("/api/jogo/equipamento/vestir", {"id": "m_coroa"})
        self.assertEqual(codigo, 409)
        self.assertIn("confirme", d["erro"])
        self.assertEqual(self.web.post("/api/jogo/equipamento/vestir", {"id": "m_coroa", "confirmar": True})[0], 200)
        self.assertEqual(self.web.post("/api/jogo/equipamento/vestir", {"id": "m_coroa"})[0], 409)  # não sai
        codigo, d = self.web.post("/api/jogo/equipamento/vestir", {"id": outra})
        self.assertEqual(codigo, 409)
        self.assertIn("amaldiçoada", d["erro"])
        _, d = self.web.get("/api/jogo/equipamento")
        self.assertTrue(next(p for p in d["mochila"] if p["id"] == outra)["preso"])


class Bolsa(Base):
    def test_abastecer_usar_e_devolver(self):
        self.assertEqual(self.web.post("/api/jogo/bolsa/abastecer", {"item": "pocao"})[0], 409)  # sem moedas
        self.dar_pecas(moedas=200)
        antes = a.jogo([], hoje())["moedas"]
        codigo, d = self.web.post("/api/jogo/bolsa/abastecer", {"item": "pocao"})
        self.assertEqual(codigo, 200)
        self.assertEqual(a.jogo([], hoje())["moedas"], antes - a.SUPRIMENTOS["pocao"][3])
        self.assertEqual(self.web.post("/api/jogo/bolsa/abastecer", {"item": "bomba"})[0], 200)
        codigo, d = self.web.post("/api/jogo/bolsa/abastecer", {"item": "corda"})
        self.assertEqual(codigo, 409)
        self.assertIn("cheia", d["erro"])
        codigo, d = self.web.post("/api/jogo/bolsa/usar", {"espaco": 0})  # vida cheia: a poção não faria nada
        self.assertEqual(codigo, 409)
        x = a.carregar_expedicao(hoje())
        a.salvar_expedicao({**x, "hp": 50})
        self.assertEqual(self.web.post("/api/jogo/bolsa/usar", {"espaco": 0})[0], 200)
        self.assertEqual(a.carregar_expedicao(hoje())["hp"], 80)
        self.assertEqual(self.web.post("/api/jogo/bolsa/usar", {"espaco": 0})[0], 409)  # já usada
        self.assertEqual(self.web.post("/api/jogo/bolsa/devolver", {"espaco": 0})[0], 409)
        antes = a.jogo([], hoje())["moedas"]
        self.assertEqual(self.web.post("/api/jogo/bolsa/devolver", {"espaco": 1})[0], 200)
        self.assertEqual(a.jogo([], hoje())["moedas"], antes + a.SUPRIMENTOS["bomba"][3])

    def test_entradas_ruins(self):
        self.assertEqual(self.web.post("/api/jogo/bolsa/abastecer", {"item": "dragao"})[0], 404)
        self.assertEqual(self.web.post("/api/jogo/bolsa/abastecer", {"item": 1})[0], 400)
        for espaco in ("0", 5, -1, True, None):
            self.assertEqual(self.web.post("/api/jogo/bolsa/usar", {"espaco": espaco})[0], 400, espaco)
        self.assertEqual(self.web.post("/api/jogo/bolsa/usar", {"espaco": 1})[0], 409)  # vazio
        self.assertEqual(self.web.post("/api/jogo/bolsa/devolver", {"espaco": 9})[0], 400)


class Expedicao(Base):
    def test_estado(self):
        codigo, d = self.web.get("/api/jogo/expedicao")
        self.assertEqual(codigo, 200)
        for chave in ("andar", "hp", "vida_maxima", "previa", "baus", "chefe", "porta", "energia", "habilidades",
                      "pacto", "diario", "cemiterio", "mapa", "bolsa", "avisos"):
            self.assertIn(chave, d)
        self.assertEqual(d["habilidades"][0]["recusa"], a.recusa_da_habilidade(a.carregar_expedicao(hoje()), "Q", [], hoje()))

    def test_fecha_os_dias_como_o_app(self):
        self.expedicao(inicio=(hoje() - timedelta(days=6)).isoformat(), fechado=(hoje() - timedelta(days=6)).isoformat())
        codigo, d = self.web.get("/api/jogo/expedicao")
        self.assertEqual(codigo, 200)
        x = a.carregar_expedicao(hoje())
        self.assertEqual(x["fechado"], (hoje() - timedelta(days=2)).isoformat())
        self.assertEqual(len(d["diario"]), 4)
        self.assertLess(d["hp"], a.VIDA)  # dias sem quest machucam

    def test_habilidade_usa_a_regra_do_app(self):
        self.expedicao(hp=50)
        codigo, d = self.web.post("/api/jogo/expedicao/habilidade", {"tecla": "Q"})
        self.assertEqual(codigo, 409)
        self.assertIn("sem energia", d["erro"])
        self.quest("q1")  # épica: 8 de energia
        codigo, d = self.web.post("/api/jogo/expedicao/habilidade", {"tecla": "Q"})
        self.assertEqual(codigo, 200)
        self.assertEqual(d["hp"], 56)
        self.assertEqual(d["energia"], 8 - a.CUSTOS["Q"])
        self.assertTrue(any("Fôlego" in t for t in d["avisos"]))
        self.assertTrue(any("Vida +6" in t for t in d["resultados"]))
        codigo, d = self.web.post("/api/jogo/expedicao/habilidade", {"tecla": "Q"})
        self.assertEqual(codigo, 409)
        self.assertIn("já usada hoje", d["erro"])
        self.assertIn("você não tem", self.web.post("/api/jogo/expedicao/habilidade", {"tecla": "R"})[1]["erro"])

    def test_dano_no_chefe(self):
        self.dar_pecas("milicia")
        self.expedicao(andar=5, equipado={"arma": "milicia"},
                       chefe={"skill": "financas", "andar": 5, "vida": 500, "dano": 0})
        for n in range(2):
            self.quest(f"q{n}", skill="esportes")
        codigo, d = self.web.post("/api/jogo/expedicao/habilidade", {"tecla": "E"})  # Lança Arremessada: 80
        self.assertEqual(codigo, 200)
        self.assertEqual(a.carregar_expedicao(hoje())["chefe"]["dano"], 80)
        self.assertTrue(any("80 de dano" in t for t in d["resultados"]))

    def test_teclas_ruins(self):
        for tecla in ("Z", "", 5, None, "QQ"):
            self.assertEqual(self.web.post("/api/jogo/expedicao/habilidade", {"tecla": tecla})[0], 400, tecla)

    def test_bau(self):
        self.assertEqual(self.web.post("/api/jogo/expedicao/bau", {"chave": "fenix"})[0], 409)
        x = self.expedicao(andar=3)
        oferta = a.ofertas(x)
        fora = next(k for k in a.RELIQUIAS if k not in oferta)
        self.assertEqual(self.web.post("/api/jogo/expedicao/bau", {"chave": fora})[0], 400)
        codigo, d = self.web.post("/api/jogo/expedicao/bau", {"chave": oferta[0]})
        self.assertEqual(codigo, 200)
        self.assertEqual([r["chave"] for r in d["reliquias"]], [oferta[0]])
        self.assertEqual(d["baus"], [])
        self.assertEqual(self.web.post("/api/jogo/expedicao/bau", {"chave": oferta[1]})[0], 409)

    def test_mercador(self):
        with mock.patch.object(a, "porta_do_dia", return_value="corredor"):
            self.assertEqual(self.web.post("/api/jogo/expedicao/mercador", {})[0], 409)
        with mock.patch.object(a, "porta_do_dia", return_value="mercador"):
            self.assertIn("moedas", self.web.post("/api/jogo/expedicao/mercador", {})[1]["erro"])
            self.dar_pecas(moedas=100)
            codigo, d = self.web.post("/api/jogo/expedicao/mercador", {})
            self.assertEqual(codigo, 200)
            self.assertEqual(len(d["baus"]), 3)
            self.assertFalse(d["mercador"]["aberto"])
            self.assertEqual(self.web.post("/api/jogo/expedicao/mercador", {})[0], 409)  # um por visita

    def test_pacto(self):
        self.assertEqual(self.web.post("/api/jogo/expedicao/pacto", {"tipo": "nada"})[0], 400)
        self.assertEqual(self.web.post("/api/jogo/expedicao/pacto", {"tipo": ["peso"]})[0], 400)
        codigo, d = self.web.post("/api/jogo/expedicao/pacto", {"tipo": "peso"})
        self.assertEqual(codigo, 200)
        self.assertTrue(d["pacto"]["ativo"])
        self.assertEqual(self.web.post("/api/jogo/expedicao/pacto", {"tipo": "limpeza"})[0], 409)


class Companheiros(Base):
    def test_lista_e_vinculo(self):
        loja = a.carregar_loja()
        loja["pet"] = {"vinculo": {"gato": a.pontos_do_nivel_de_vinculo(3) + 5}}
        a.salvar_loja(loja)
        codigo, d = self.web.get("/api/jogo/companheiros")
        self.assertEqual(codigo, 200)
        self.assertEqual(d["ativo"], "gato")
        self.assertEqual(len(d["companheiros"]), len(a.PETS))
        gato = d["companheiros"][0]
        self.assertEqual(gato["vinculo"]["nivel"], 3)
        self.assertEqual([p["alcancado"] for p in gato["premios"]][:4], [True, True, True, False])
        self.assertEqual(gato["premios"][2]["texto"], "1 ficha")
        self.assertFalse(next(p for p in d["companheiros"] if p["id"] == "dragao")["liberado"])

    def test_escolher(self):
        self.assertEqual(self.web.post("/api/jogo/companheiros/escolher", {"id": "dragao"})[0], 409)
        self.assertEqual(self.web.post("/api/jogo/companheiros/escolher", {"id": "unicornio"})[0], 404)
        self.assertEqual(self.web.post("/api/jogo/companheiros/escolher", {"id": None})[0], 400)
        loja = a.carregar_loja()
        loja["personagens"] = {"selene": 2}
        a.salvar_loja(loja)
        codigo, d = self.web.post("/api/jogo/companheiros/escolher", {"id": "selene"})
        self.assertEqual(codigo, 200)
        self.assertEqual(d["ativo"], "selene")
        self.assertEqual(a.pet_escolhido(a.carregar_loja(), a.jogo([], hoje())), "selene")
        selene = next(p for p in d["companheiros"] if p["id"] == "selene")
        self.assertEqual(selene["constelacao"], 1)
        self.assertEqual(selene["humano"]["estrelas"], 5)


if __name__ == "__main__":
    unittest.main()
