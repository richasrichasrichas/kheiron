"""Rotas web da área Loja (Gacha, Mercador, Recompensas, Passe) com o servidor de verdade e um HOME temporário."""
import os
import shutil
from datetime import date
from unittest import mock

from web_ajuda import a, ClienteWeb, unittest


def gravar_loja(**extra):
    loja = a.completar_catalogo({"premios": [], "compras": []})
    loja.update(extra)
    a.salvar_loja(loja)
    return loja


class LojaWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = ClienteWeb()

    @classmethod
    def tearDownClass(cls):
        cls.web.parar()

    def setUp(self):
        shutil.rmtree(os.path.join(os.environ["HOME"], ".local"), ignore_errors=True)
        a.gravar_json(a.CONFIG, {})

    def moedas(self, n):
        gravar_loja(extras={"moedas": n, "cristais": 0, "fichas": 0})

    # ------------------------------------------------------------ Gacha
    def test_gacha_mostra_custos_chances_e_teto(self):
        codigo, d = self.web.get("/api/loja/gacha")
        self.assertEqual(codigo, 200)
        self.assertEqual(d["custo"], {"um": a.CUSTO_DA_INVOCACAO, "dez": a.CUSTO_DE_DEZ, "dez_fichas": 0})
        self.assertEqual(d["limite"], a.INVOCACOES_POR_DIA)
        self.assertEqual(sum(p["peso"] for p in d["pesos"]), 100)
        self.assertFalse(d["sem_teto"])
        self.assertFalse(d["quase"])
        self.assertIn("dinheiro de verdade", d["aviso"])
        self.assertTrue(d["destaque"])

    def test_invocar_sem_moedas_recusa(self):
        self.moedas(0)
        codigo, d = self.web.post("/api/loja/invocar", {"modo": "um"})
        self.assertEqual(codigo, 409)
        self.assertIn("moedas", d["erro"])
        self.assertEqual(a.invocacoes_de_hoje(a.carregar_loja(), date.today()), 0)

    def test_invocar_um_paga_e_devolve_saldo(self):
        self.moedas(a.CUSTO_DA_INVOCACAO)
        codigo, d = self.web.post("/api/loja/invocar", {"modo": "um"})
        self.assertEqual(codigo, 200, d)
        self.assertGreaterEqual(len(d["resultados"]), 1)
        self.assertEqual(d["saldo"]["moedas"], a.jogo([], date.today())["moedas"])
        loja = a.carregar_loja()
        self.assertEqual(loja["extras"]["gasto_gacha"], a.CUSTO_DA_INVOCACAO)
        # o segundo clique (saldo zerado) não gasta de novo
        codigo, _ = self.web.post("/api/loja/invocar", {"modo": "um"})
        self.assertEqual(codigo, 409)
        self.assertEqual(a.carregar_loja()["extras"]["gasto_gacha"], a.CUSTO_DA_INVOCACAO)

    def test_invocar_dez_garante_verde(self):
        self.moedas(a.CUSTO_DE_DEZ)
        codigo, d = self.web.post("/api/loja/invocar", {"modo": "dez"})
        self.assertEqual(codigo, 200, d)
        self.assertGreaterEqual(len(d["resultados"]), 10)
        self.assertEqual(a.invocacoes_de_hoje(a.carregar_loja(), date.today()), 10)

    def test_ficha(self):
        gravar_loja(extras={"moedas": 0, "cristais": 0, "fichas": 0})
        codigo, d = self.web.post("/api/loja/invocar", {"modo": "ficha"})
        self.assertEqual(codigo, 409)
        self.assertIn("ficha", d["erro"].lower())
        gravar_loja(extras={"moedas": 0, "cristais": 0, "fichas": 1})
        codigo, d = self.web.post("/api/loja/invocar", {"modo": "ficha"})
        self.assertEqual(codigo, 200, d)
        self.assertEqual(d["saldo"]["fichas"], 0)

    def test_teto_diario(self):
        hoje = date.today().isoformat()
        gravar_loja(extras={"moedas": 5000, "cristais": 0, "fichas": 3}, invocacoes={hoje: a.INVOCACOES_POR_DIA - 5})
        codigo, d = self.web.post("/api/loja/invocar", {"modo": "dez"})
        self.assertEqual(codigo, 409)
        self.assertIn("5", d["erro"])
        gravar_loja(extras={"moedas": 5000, "cristais": 0, "fichas": 3}, invocacoes={hoje: a.INVOCACOES_POR_DIA})
        for modo in ("um", "ficha"):
            codigo, d = self.web.post("/api/loja/invocar", {"modo": modo})
            self.assertEqual(codigo, 409)
            self.assertIn("amanhã", d["erro"])
        self.assertEqual(a.carregar_loja()["extras"]["fichas"], 3)

    def test_sem_travas_so_se_le(self):
        # o modo é ligado no app; a web só respeita (sem teto) e nunca o liga
        a.gravar_json(a.CONFIG, {"sem_travas": True, "sem_teto": True, "quase_vitoria": True})
        hoje = date.today().isoformat()
        gravar_loja(extras={"moedas": 100, "cristais": 0, "fichas": 0}, invocacoes={hoje: 99})
        codigo, d = self.web.get("/api/loja/gacha")
        self.assertTrue(d["sem_teto"])
        self.assertIsNone(d["limite"])
        codigo, d = self.web.post("/api/loja/invocar", {"modo": "um"})
        self.assertEqual(codigo, 200, d)
        a.gravar_json(a.CONFIG, {})
        self.assertFalse(a.travas()["teto"])

    def test_modo_invalido(self):
        for corpo in ({}, {"modo": "cem"}, {"modo": 1}, {"modo": None}):
            codigo, d = self.web.post("/api/loja/invocar", corpo)
            self.assertEqual(codigo, 400, corpo)
            self.assertIn("erro", d)

    # ------------------------------------------------------------ Mercador
    def test_mercador_lista(self):
        codigo, d = self.web.get("/api/loja/mercador")
        self.assertEqual(codigo, 200)
        self.assertEqual(len(d["suprimentos"]), len(a.SUPRIMENTOS))
        self.assertEqual(len(d["selo"]["skills"]), len(a.SUBEIXOS))

    def test_abastecer(self):
        self.moedas(0)
        codigo, d = self.web.post("/api/loja/abastecer", {"item": "pocao"})
        self.assertEqual(codigo, 409)
        self.moedas(40)
        codigo, d = self.web.post("/api/loja/abastecer", {"item": "pocao"})
        self.assertEqual(codigo, 200, d)
        self.assertEqual(d["saldo"]["moedas"], a.jogo([], date.today())["moedas"])
        x = a.carregar_expedicao(date.today())
        self.assertEqual(sum(1 for e in x["bolsa"] if e), 1)
        codigo, d = self.web.post("/api/loja/abastecer", {"item": "pocao"})
        self.assertEqual(codigo, 409)  # o saldo acabou: o duplo clique não compra duas
        codigo, d = self.web.post("/api/loja/abastecer", {"item": "nada"})
        self.assertEqual(codigo, 400)
        codigo, d = self.web.post("/api/loja/abastecer", {"item": ["pocao"]})
        self.assertEqual(codigo, 400)

    def test_bolsa_cheia(self):
        self.moedas(10000)
        x = a.carregar_expedicao(date.today())
        x["bolsa"] = [{"item": "bomba", "usado": False} for _ in x["bolsa"]]
        a.salvar_expedicao(x)
        codigo, d = self.web.post("/api/loja/abastecer", {"item": "bomba"})
        self.assertEqual(codigo, 409)
        self.assertIn("cheia", d["erro"])

    def test_magia(self):
        self.moedas(0)
        for corpo in ({"item": "descanso"}, {"item": "pocao"}, {"item": "selo", "skill": "redes"}):
            codigo, _ = self.web.post("/api/loja/magia", corpo)
            self.assertEqual(codigo, 409, corpo)
        self.moedas(1000)
        codigo, d = self.web.post("/api/loja/magia", {"item": "pocao"})
        self.assertEqual(codigo, 200, d)
        codigo, d = self.web.post("/api/loja/magia", {"item": "pocao"})
        self.assertEqual(codigo, 409)  # uma por dia
        codigo, d = self.web.post("/api/loja/magia", {"item": "selo", "skill": "redes"})
        self.assertEqual(codigo, 200, d)
        codigo, d = self.web.post("/api/loja/magia", {"item": "selo", "skill": "redes"})
        self.assertEqual(codigo, 409)
        codigo, d = self.web.post("/api/loja/magia", {"item": "descanso"})
        self.assertEqual(codigo, 200, d)
        self.assertEqual(len(a.carregar_loja()["descansos"]), 1)
        for corpo in ({"item": "selo", "skill": "xadrez"}, {"item": "selo"}, {"item": "bola"}, {}):
            codigo, _ = self.web.post("/api/loja/magia", corpo)
            self.assertEqual(codigo, 400, corpo)

    # ------------------------------------------------------------ Recompensas
    def test_criar_comprar_usar_tirar(self):
        gravar_loja(extras={"moedas": 0, "cristais": 0, "fichas": 0})
        codigo, d = self.web.post("/api/loja/recompensas/criar",
                                  {"titulo": "  Pizza   de sexta ", "custo": 30, "tipo": "consumivel", "atributo": "for"})
        self.assertEqual(codigo, 200, d)
        loja = a.carregar_loja()
        nova = next(p for p in loja["premios"] if p["titulo"] == "Pizza de sexta")
        self.assertEqual((nova["bonus"], nova["atributo"]), (0, ""))  # bônus só em equipamento
        codigo, d = self.web.post("/api/loja/recompensas/comprar", {"id": nova["id"]})
        self.assertEqual(codigo, 409)
        self.assertIn("cristais", d["erro"])
        gravar_loja(premios=loja["premios"], extras={"moedas": 0, "cristais": 30, "fichas": 0})
        codigo, d = self.web.post("/api/loja/recompensas/comprar", {"id": nova["id"]})
        self.assertEqual(codigo, 200, d)
        self.assertEqual(d["saldo"]["cristais"], 0)
        codigo, d = self.web.post("/api/loja/recompensas/comprar", {"id": nova["id"]})
        self.assertEqual(codigo, 409)  # sem saldo para a segunda
        codigo, d = self.web.get("/api/loja/recompensas")
        self.assertEqual(d["guardados"], [{"titulo": "Pizza de sexta", "quantos": 1}])
        codigo, d = self.web.post("/api/loja/recompensas/usar", {"titulo": "Pizza de sexta"})
        self.assertEqual(codigo, 200, d)
        codigo, d = self.web.post("/api/loja/recompensas/usar", {"titulo": "Pizza de sexta"})
        self.assertEqual(codigo, 404)
        codigo, d = self.web.post("/api/loja/recompensas/tirar", {"id": nova["id"]})
        self.assertEqual(codigo, 200)
        codigo, d = self.web.post("/api/loja/recompensas/tirar", {"id": nova["id"]})
        self.assertEqual(codigo, 404)

    def test_trofeu_pede_nivel(self):
        gravar_loja(extras={"moedas": 10000, "cristais": 0, "fichas": 0})
        trofeu = next(p for p in a.carregar_loja()["premios"] if p.get("requisito"))
        codigo, d = self.web.post("/api/loja/recompensas/comprar", {"id": trofeu["id"]})
        self.assertEqual(codigo, 409)
        self.assertIn("requer", d["erro"])

    def test_criar_entradas_ruins(self):
        ruins = ({"titulo": "", "custo": 5, "tipo": "consumivel"}, {"titulo": 3, "custo": 5, "tipo": "consumivel"},
                 {"titulo": "x", "custo": 0, "tipo": "consumivel"}, {"titulo": "x", "custo": "5", "tipo": "consumivel"},
                 {"titulo": "x", "custo": 1.5, "tipo": "consumivel"}, {"titulo": "x", "custo": True, "tipo": "consumivel"},
                 {"titulo": "x", "custo": 200000, "tipo": "consumivel"}, {"titulo": "x", "custo": 5, "tipo": "carro"},
                 {"titulo": "x", "custo": 5, "tipo": "equipamento", "atributo": "sorte"})
        for corpo in ruins:
            codigo, d = self.web.post("/api/loja/recompensas/criar", corpo)
            self.assertEqual(codigo, 400, corpo)
            self.assertIn("erro", d)
        codigo, _ = self.web.post("/api/loja/recompensas/criar", {"titulo": "y" * 500, "custo": 5, "tipo": "equipamento",
                                                                   "atributo": "int"})
        self.assertEqual(codigo, 200)
        nova = a.carregar_loja()["premios"][-1]
        self.assertEqual((len(nova["titulo"]), nova["atributo"], nova["bonus"]), (80, "int", 1))
        for rota in ("comprar", "tirar"):
            codigo, _ = self.web.post(f"/api/loja/recompensas/{rota}", {"id": 5})
            self.assertEqual(codigo, 400)
        codigo, _ = self.web.post("/api/loja/recompensas/usar", {})
        self.assertEqual(codigo, 400)

    # ------------------------------------------------------------ Passe, missões, bênção
    def com_xp(self, xp):
        historico = [{"id": "q", "dia": date.today().isoformat(), "xp": xp, "moedas": 0, "dificuldade": "media",
                      "registrado_em": date.today().isoformat() + "T09:00:00"}]
        return mock.patch.object(a, "carregar_historico", lambda: historico)

    def test_passe(self):
        gravar_loja()
        codigo, d = self.web.get("/api/loja/passe")
        self.assertEqual(codigo, 200)
        self.assertEqual(len(d["degraus"]), a.PASSE_NIVEIS)
        self.assertEqual(len(d["missoes"]), a.MISSOES_POR_DIA + 1)
        codigo, d = self.web.post("/api/loja/passe/resgatar", {"n": 1})
        self.assertEqual(codigo, 409)  # não alcançado
        with self.com_xp(250):
            codigo, d = self.web.post("/api/loja/passe/resgatar", {"n": 1})
            self.assertEqual(codigo, 200, d)
            codigo, d = self.web.post("/api/loja/passe/resgatar", {"n": 1})
            self.assertEqual(codigo, 409)  # já resgatado
            codigo, d = self.web.post("/api/loja/passe/resgatar", {"todos": True})
            self.assertEqual(codigo, 200, d)
            codigo, d = self.web.post("/api/loja/passe/resgatar", {"todos": True})
            self.assertEqual(codigo, 409)
            codigo, d = self.web.get("/api/loja/passe")
            self.assertEqual([g["estado"] for g in d["degraus"][:3]], ["resgatado", "resgatado", "bloqueado"])
        for corpo in ({"n": 0}, {"n": 31}, {"n": "1"}, {}, {"todos": "sim"}):
            codigo, _ = self.web.post("/api/loja/passe/resgatar", corpo)
            self.assertEqual(codigo, 400, corpo)

    def test_missao(self):
        gravar_loja()
        codigo, d = self.web.post("/api/loja/missao", {"id": "nada"})
        self.assertEqual(codigo, 409)
        codigo, d = self.web.post("/api/loja/missao", {"id": 3})
        self.assertEqual(codigo, 400)
        with self.com_xp(50):
            pronta = next((m for m in self.web.get("/api/loja/passe")[1]["missoes"] if m["feito"] >= m["meta"]), None)
            if pronta:
                codigo, d = self.web.post("/api/loja/missao", {"id": pronta["id"]})
                self.assertEqual(codigo, 200, d)
                codigo, d = self.web.post("/api/loja/missao", {"id": pronta["id"]})
                self.assertEqual(codigo, 409)

    def test_bencao_uma_por_dia(self):
        gravar_loja()
        codigo, _ = self.web.post("/api/loja/bencao", {"id": "chuva"})
        self.assertEqual(codigo, 400)
        codigo, d = self.web.post("/api/loja/bencao", {"id": "ouro"})
        self.assertEqual(codigo, 200, d)
        codigo, d = self.web.post("/api/loja/bencao", {"id": "foco"})
        self.assertEqual(codigo, 409)
        self.assertEqual(a.bencao_do_dia(a.carregar_loja(), date.today()), "ouro")

    def test_som(self):
        gravar_loja()
        codigo, _ = self.web.post("/api/loja/som", {"ligado": False})
        self.assertEqual(codigo, 200)
        self.assertFalse(a.carregar_loja()["som"])
        codigo, _ = self.web.post("/api/loja/som", {"ligado": "não"})
        self.assertEqual(codigo, 400)


if __name__ == "__main__":
    unittest.main()
