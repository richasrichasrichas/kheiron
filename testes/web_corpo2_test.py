"""Testes das rotas web de Dieta e Medidas (web/rotas/corpo_2.py)."""
import os
from datetime import date, timedelta

from web_ajuda import a, ClienteWeb, unittest


class Corpo2Web(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = ClienteWeb()

    @classmethod
    def tearDownClass(cls):
        cls.web.parar()

    def setUp(self):
        for caminho in (a.DIETA, a.CORPO, a.ALIMENTOS):
            if os.path.exists(caminho):
                os.remove(caminho)
        self.hoje = date.today().isoformat()

    # ---------- dieta ----------
    def test_dieta_vazia(self):
        c, d = self.web.get("/api/corpo/dieta")
        self.assertEqual(c, 200)
        self.assertEqual(d["refeicoes"], [])
        self.assertEqual(d["totais"]["kcal"], 0)
        self.assertEqual(len(d["dias"]), 14)
        self.assertIsNone(d["alvo"])

    def test_refeicao_soma_e_apaga(self):
        c, d = self.web.post("/api/corpo/dieta/refeicao", {"refeicao": "almoco", "texto": "arroz", "qualidade": 4,
                                                           "proteina": "10,5", "carbo": 50, "gordura": 5})
        self.assertEqual(c, 200)
        self.assertEqual(d["refeicoes"][0]["kcal"], round(4 * 10.5 + 200 + 45))
        self.assertEqual(d["totais"]["proteina"], 10.5)
        self.web.post("/api/corpo/dieta/refeicao", {"texto": "banana", "kcal": 90})
        c, d = self.web.post("/api/corpo/dieta/apagar", {"indice": 0})
        self.assertEqual((c, len(d["refeicoes"]), d["refeicoes"][0]["texto"]), (200, 1, "banana"))
        self.assertEqual(self.web.post("/api/corpo/dieta/apagar", {"indice": 5})[0], 404)
        self.assertEqual(self.web.post("/api/corpo/dieta/apagar", {"indice": "x"})[0], 400)

    def test_refeicao_recusas(self):
        ruins = [{}, {"texto": "x" * 201}, {"texto": "a", "qualidade": 9}, {"texto": "a", "qualidade": True},
                 {"texto": "a", "kcal": -1}, {"texto": "a", "kcal": "abc"}, {"texto": "a", "kcal": [1]},
                 {"texto": "a", "refeicao": "brunch"}, {"texto": 5}, {"texto": "a", "kcal": 99999},
                 {"texto": "a", "dia": "ontem"}, {"texto": "a", "dia": (date.today() + timedelta(days=1)).isoformat()},
                 {"texto": "a", "dia": "2001-01-01"}]
        for corpo in ruins:
            c, d = self.web.post("/api/corpo/dieta/refeicao", corpo)
            self.assertEqual(c, 400, corpo)
            self.assertIn("erro", d)
        self.assertEqual(self.web.get("/api/corpo/dieta")[1]["refeicoes"], [])
        self.assertEqual(self.web.get("/api/corpo/dieta?d=lixo")[0], 400)

    def test_refeicao_em_dia_passado(self):
        ontem = (date.today() - timedelta(days=1)).isoformat()
        c, d = self.web.post("/api/corpo/dieta/refeicao", {"dia": ontem, "texto": "pizza", "kcal": 800})
        self.assertEqual((c, d["dia"], d["totais"]["kcal"]), (200, ontem, 800))
        self.assertEqual(self.web.get("/api/corpo/dieta")[1]["totais"]["kcal"], 0)

    def test_agua(self):
        self.assertEqual(self.web.post("/api/corpo/dieta/agua", {"copos": 1})[1]["agua"], 1)
        self.assertEqual(self.web.post("/api/corpo/dieta/agua", {"copos": 1})[1]["agua"], 2)
        self.assertEqual(self.web.post("/api/corpo/dieta/agua", {"copos": -5})[1]["agua"], 0)
        self.assertEqual(self.web.post("/api/corpo/dieta/agua", {"copos": 1000})[0], 400)
        self.assertEqual(self.web.post("/api/corpo/dieta/agua", {"copos": 1.5})[0], 400)
        self.assertEqual(self.web.post("/api/corpo/dieta/agua", {"copos": "1"})[0], 400)

    def test_metas(self):
        c, d = self.web.post("/api/corpo/dieta/metas", {"kcal": "1800", "proteina": 130})
        self.assertEqual((c, d["metas"]["kcal"], d["metas"]["proteina"], d["metas"]["carbo"]), (200, 1800, 130, 250))
        self.assertEqual(self.web.post("/api/corpo/dieta/metas", {"kcal": 0})[0], 400)
        self.assertEqual(self.web.post("/api/corpo/dieta/metas", {"kcal": -3})[0], 400)
        self.assertEqual(self.web.get("/api/corpo/dieta")[1]["metas"]["kcal"], 1800)

    def test_busca_filtra_no_servidor(self):
        c, d = self.web.get("/api/corpo/alimentos?q=arroz")
        self.assertEqual(c, 200)
        self.assertTrue(0 < len(d["alimentos"]) <= 20)
        self.assertTrue(all("arroz" in x["nome"].lower() for x in d["alimentos"]))
        self.assertEqual(self.web.get("/api/corpo/alimentos")[1]["alimentos"], [])
        self.assertEqual(self.web.get("/api/corpo/alimentos?q=" + "a" * 100)[0], 400)
        self.assertEqual(self.web.get("/api/corpo/alimentos?q=zzzzqx")[1]["alimentos"], [])

    def test_porcao(self):
        alimento = self.web.get("/api/corpo/alimentos?q=arroz")[1]["alimentos"][0]
        c, d = self.web.post("/api/corpo/alimentos/porcao", {"nome": alimento["nome"], "origem": "taco", "gramas": 200})
        self.assertEqual(c, 200)
        self.assertAlmostEqual(d["porcao"]["kcal"], alimento["kcal"] * 2, places=1)
        for corpo in ({"nome": alimento["nome"], "origem": "taco", "gramas": 0}, {"nome": alimento["nome"], "origem": "taco", "gramas": "x"},
                      {"nome": alimento["nome"], "origem": "taco", "gramas": -5}, {"nome": alimento["nome"], "origem": "taco"}):
            self.assertEqual(self.web.post("/api/corpo/alimentos/porcao", corpo)[0], 400, corpo)
        self.assertEqual(self.web.post("/api/corpo/alimentos/porcao", {"nome": "inexistente", "origem": "taco", "gramas": 10})[0], 404)

    def test_alimento_proprio(self):
        c, d = self.web.post("/api/corpo/alimentos", {"nome": "Marmita da firma", "kcal": 650, "proteina": 30})
        self.assertEqual((c, d["alimento"]["origem"]), (200, "meu"))
        busca = self.web.get("/api/corpo/alimentos?q=marmita")[1]["alimentos"]
        self.assertEqual(busca[0]["nome"], "Marmita da firma")
        self.assertEqual(self.web.post("/api/corpo/alimentos", {"nome": "marmita da FIRMA", "kcal": 1})[0], 400)
        self.assertEqual(self.web.post("/api/corpo/alimentos", {"nome": "", "kcal": 1})[0], 400)
        self.assertEqual(self.web.post("/api/corpo/alimentos", {"nome": "Vazio"})[0], 400)
        self.assertEqual(self.web.post("/api/corpo/alimentos", {"nome": "x" * 81, "kcal": 1})[0], 400)
        self.assertEqual(len(self.web.get("/api/corpo/dieta")[1]["proprios"]), 1)
        self.assertEqual(self.web.post("/api/corpo/alimentos/apagar", {"nome": "Marmita da firma"})[0], 200)
        self.assertEqual(self.web.post("/api/corpo/alimentos/apagar", {"nome": "Marmita da firma"})[0], 404)
        self.assertEqual(self.web.get("/api/corpo/alimentos?q=marmita")[1]["alimentos"], [])

    # ---------- medidas ----------
    def perfil_completo(self):
        return self.web.post("/api/corpo/perfil", {"altura": "175", "meta": 70, "sexo": "m", "nascimento": "1990-05-10",
                                                   "atividade": "moderado", "objetivo": "perder", "ritmo": "0,5"})

    def test_medidas_vazias(self):
        c, d = self.web.get("/api/corpo/medidas")
        self.assertEqual(c, 200)
        self.assertEqual((d["historico"], d["serie"], d["alvo"]), ([], [], None))
        self.assertTrue(d["linhas"])

    def test_registrar_e_apagar(self):
        c, d = self.web.post("/api/corpo/medidas", {"peso": "80,5", "gordura": 20, "cintura": 90, "pescoco": 38, "dobra_triceps": 12})
        self.assertEqual(c, 200)
        self.assertEqual(d["registro"], {"peso": 80.5, "gordura": 20.0, "cintura": 90.0, "pescoco": 38.0, "dobra_triceps": 12.0})
        self.assertEqual(d["serie"][0]["peso"], 80.5)
        ontem = (date.today() - timedelta(days=1)).isoformat()
        c, d = self.web.post("/api/corpo/medidas", {"dia": ontem, "peso": 81})
        self.assertEqual(len(d["historico"]), 2)
        self.assertEqual(d["historico"][0]["dia"], self.hoje)
        self.assertEqual(self.web.post("/api/corpo/medidas/apagar", {"dia": ontem})[0], 200)
        self.assertEqual(self.web.post("/api/corpo/medidas/apagar", {"dia": ontem})[0], 404)
        self.assertEqual(len(self.web.get("/api/corpo/medidas")[1]["historico"]), 1)

    def test_medidas_nao_rendem_recompensa(self):
        antes = self.web.get("/api/jogador")[1]
        c, d = self.web.post("/api/corpo/medidas", {"peso": 80})
        self.assertNotIn("ganho", d)
        self.assertEqual(self.web.get("/api/jogador")[1], antes)

    def test_medidas_recusas(self):
        ruins = [{}, {"peso": ""}, {"peso": 5}, {"peso": 500}, {"peso": "abc"}, {"peso": True}, {"peso": [80]},
                 {"peso": 80, "gordura": 99}, {"peso": 80, "cintura": 5}, {"peso": 80, "dobra_x": 5}, {"peso": 80, "joelho": 5},
                 {"peso": 80, "pescoco": 3}, {"peso": 80, "dobra_triceps": 500}, {"peso": "nan"}, {"peso": "9" * 40},
                 {"peso": 80, "dia": (date.today() + timedelta(days=2)).isoformat()}]
        for corpo in ruins:
            c, d = self.web.post("/api/corpo/medidas", corpo)
            self.assertEqual(c, 400, corpo)
            self.assertIn("erro", d)
        self.assertEqual(self.web.get("/api/corpo/medidas")[1]["historico"], [])

    def test_perfil_e_gasto(self):
        self.web.post("/api/corpo/medidas", {"peso": 80})
        c, d = self.perfil_completo()
        self.assertEqual(c, 200)
        self.assertEqual((d["perfil"]["altura"], d["perfil"]["sexo"], d["perfil"]["nascimento"]), (175.0, "m", "1990-05-10"))
        ini = d["gasto"]["inicial"]
        self.assertEqual(ini["metodo"], "Mifflin-St Jeor")
        idade = a.idade_em("1990-05-10", date.today())
        self.assertEqual(ini["tmb"], round(10 * 80 + 6.25 * 175 - 5 * idade + 5))
        self.assertEqual(ini["gasto"], round(ini["tmb"] * 1.55))
        self.assertLess(d["alvo"]["kcal"], d["gasto"]["estimado"])
        self.assertEqual(d["objetivo_texto"], "Perder gordura")

    def test_katch_com_gordura(self):
        self.perfil_completo()
        d = self.web.post("/api/corpo/medidas", {"peso": 80, "gordura": 20})[1]
        self.assertEqual(d["gasto"]["inicial"]["metodo"], "Katch-McArdle")
        self.assertEqual(d["composicao"]["massa_magra"], 64.0)

    def test_perfil_recusas(self):
        for corpo in ({"altura": 50}, {"altura": "abc"}, {"meta": 5}, {"sexo": "x"}, {"nascimento": "2999-01-01"},
                      {"nascimento": "ontem"}, {"atividade": "sofa"}, {"objetivo": "voar"}, {"ritmo": 5}, {"sexo": 1},
                      {"altura": 170, "sexo": "z"}):
            c, d = self.web.post("/api/corpo/perfil", corpo)
            self.assertEqual(c, 400, corpo)
        d = self.web.get("/api/corpo/medidas")[1]
        self.assertIsNone(d["perfil"]["altura"])  # nada foi gravado pela metade
        self.perfil_completo()
        d = self.web.post("/api/corpo/perfil", {"meta": ""})[1]
        self.assertIsNone(d["perfil"]["meta"])
        self.assertEqual(d["perfil"]["altura"], 175.0)

    def test_alvo_vira_metas_da_dieta(self):
        self.assertEqual(self.web.post("/api/corpo/dieta/metas/alvo")[0], 409)
        self.assertEqual(self.web.post("/api/corpo/medidas/alvo")[0], 409)
        self.web.post("/api/corpo/medidas", {"peso": 80})
        self.perfil_completo()
        alvo = self.web.get("/api/corpo/dieta")[1]["alvo"]
        c, d = self.web.post("/api/corpo/dieta/metas/alvo")
        self.assertEqual((c, d["metas"]["kcal"], d["metas"]["proteina"]), (200, alvo["kcal"], alvo["proteina"]))

    def test_corpo_nao_json(self):
        self.assertEqual(self.web.pedir("POST", "/api/corpo/medidas", [1, 2])[0], 400)


if __name__ == "__main__":
    unittest.main()
