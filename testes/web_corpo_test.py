"""Testes das rotas web de Corpo, parte 1: Treino e Sono (web/rotas/corpo.py)."""
import os
import shutil
from datetime import date, timedelta

from web_ajuda import a, ClienteWeb, unittest, kt

HOJE = date.today()


def iso(n=0):
    return (HOJE - timedelta(days=n)).isoformat()


class CorpoWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = ClienteWeb()

    @classmethod
    def tearDownClass(cls):
        cls.web.parar()

    def setUp(self):
        shutil.rmtree(os.path.join(kt.CASA, ".local"), ignore_errors=True)

    # ---------------- treino
    def test_estado_vazio(self):
        codigo, d = self.web.get("/api/corpo/treino")
        self.assertEqual(codigo, 200)
        self.assertEqual(d["hoje_lista"], [])
        self.assertEqual(len(d["semanas"]), 8)
        self.assertEqual(d["modelos"], {"forca": [], "aerobico": []})

    def test_aerobico_registra_e_apaga(self):
        c, d = self.web.post("/api/corpo/treino/aerobico", {"tipo": "corrida", "minutos": 30, "distancia": "5,2", "fc_media": 150, "intensidade": 4, "nota": "chuva"})
        self.assertEqual(c, 200, d)
        s = d["estado"]["hoje_lista"][0]
        self.assertEqual((s["tipo"], s["minutos"], s["distancia"], s["fc_media"], s["nota"]), ("corrida", 30, 5.2, 150, "chuva"))
        self.assertTrue(s["ritmo"].endswith("/km"))
        self.assertEqual(d["estado"]["semana"]["km"], 5.2)
        c, d = self.web.post("/api/corpo/treino/apagar", {"indice": 0})
        self.assertEqual((c, d["estado"]["hoje_lista"]), (200, []))
        self.assertEqual(self.web.post("/api/corpo/treino/apagar", {"indice": 0})[0], 404)

    def test_aerobico_recusa(self):
        ruins = [{"tipo": "voo", "minutos": 30, "distancia": 5}, {"tipo": "corrida", "minutos": 0, "distancia": 5},
                 {"tipo": "corrida", "minutos": 601, "distancia": 5}, {"tipo": "corrida", "minutos": "abc", "distancia": 5},
                 {"tipo": "corrida", "minutos": 30, "distancia": ""}, {"tipo": "corrida", "minutos": 30, "distancia": 501},
                 {"tipo": "corrida", "minutos": 30, "distancia": 5, "fc_media": 10},
                 {"tipo": "corrida", "minutos": 30, "distancia": 5, "intensidade": 9},
                 {"tipo": "corrida", "minutos": 30, "distancia": 5, "intensidade": "x"},
                 {"tipo": "corrida", "minutos": 30, "distancia": 5, "nota": "x" * 300},
                 {"tipo": ["corrida"], "minutos": 30, "distancia": 5},
                 {"tipo": "corrida", "minutos": True, "distancia": 5},
                 {"tipo": "corrida", "minutos": 30, "distancia": 5, "dia": "amanha"},
                 {"tipo": "corrida", "minutos": 30, "distancia": 5, "dia": (HOJE + timedelta(days=1)).isoformat()},
                 {"tipo": "corrida", "minutos": 30, "distancia": 5, "dia": "2001-01-01"}]
        for corpo in ruins:
            c, d = self.web.post("/api/corpo/treino/aerobico", corpo)
            self.assertEqual(c, 400, corpo)
            self.assertIn("erro", d)
        self.assertEqual(self.web.get("/api/corpo/treino")[1]["hoje_lista"], [])

    def test_aerobico_em_dia_passado_e_recorde(self):
        self.web.post("/api/corpo/treino/aerobico", {"tipo": "corrida", "minutos": 30, "distancia": 5, "dia": iso(3)})
        c, d = self.web.post("/api/corpo/treino/aerobico", {"tipo": "corrida", "minutos": 50, "distancia": 8})
        self.assertEqual(c, 200)
        self.assertIn("Nova maior distância!", d["avisos"])
        self.assertEqual(d["estado"]["recentes"][0]["dia"], iso(3))
        self.assertEqual(d["estado"]["recordes"]["aerobico"]["corrida"]["maior"]["distancia"], 8)

    def test_limite_de_sessoes_por_dia(self):
        for _ in range(20):
            self.assertEqual(self.web.post("/api/corpo/treino/aerobico", {"tipo": "caminhada", "minutos": 5, "distancia": 0.5})[0], 200)
        self.assertEqual(self.web.post("/api/corpo/treino/aerobico", {"tipo": "caminhada", "minutos": 5, "distancia": 0.5})[0], 400)

    def test_forca_registra_e_recorde(self):
        corpo = {"tipo": "musculacao", "minutos": 50, "intensidade": 3, "texto": "Supino 80kg 8x3\nBarra fixa 8x4"}
        c, d = self.web.post("/api/corpo/treino/forca", {**corpo, "dia": iso(2)})
        self.assertEqual(c, 200, d)
        c, d = self.web.post("/api/corpo/treino/forca", {**corpo, "texto": "Supino 90kg 8x3"})
        self.assertEqual(c, 200)
        self.assertTrue(any("Supino" in x for x in d["avisos"]), d["avisos"])
        est = d["estado"]
        self.assertEqual(est["hoje_lista"][0]["volume"], 90 * 8 * 3)
        self.assertEqual(est["exercicios"][0]["nome"], "Supino")
        self.assertEqual(est["semana"]["series"], 3 + 4 + 3)
        c, ev = self.web.get("/api/corpo/treino/evolucao?exercicio=supino")
        self.assertEqual([p["carga"] for p in ev["pontos"]], [80, 90])

    def test_forca_recusa(self):
        base = {"minutos": 40, "texto": "Supino 80kg 8x3"}
        ruins = [{**base, "texto": ""}, {**base, "texto": "lixo sem numero"}, {**base, "texto": "Supino 80kg 500x3"},
                 {**base, "texto": "Supino 5000kg 8x3"}, {**base, "texto": "x" * 5000}, {**base, "texto": "\n".join(["Supino 8x3"] * 41)},
                 {**base, "texto": 123}, {**base, "minutos": 0}, {**base, "minutos": ""}, {**base, "intensidade": 0},
                 {**base, "nota": "n" * 201}]
        for corpo in ruins:
            c, d = self.web.post("/api/corpo/treino/forca", corpo)
            self.assertEqual(c, 400, corpo)
        self.assertEqual(self.web.get("/api/corpo/treino")[1]["hoje_lista"], [])

    def test_tipo_de_forca_invalido_vira_musculacao(self):
        c, d = self.web.post("/api/corpo/treino/forca", {"minutos": 30, "texto": "Agachamento 100kg 5", "tipo": "corrida"})
        self.assertEqual(d["estado"]["hoje_lista"][0]["tipo"], "musculacao")

    def test_apagar_recusa_entradas_ruins(self):
        for corpo in ({}, {"indice": "0"}, {"indice": True}, {"indice": 1.5}, {"indice": 0, "dia": "x"}):
            self.assertEqual(self.web.post("/api/corpo/treino/apagar", corpo)[0], 400, corpo)
        self.assertEqual(self.web.post("/api/corpo/treino/apagar", {"indice": -1})[0], 404)

    def test_busca_de_exercicios_filtra_no_servidor(self):
        c, d = self.web.get("/api/corpo/treino/exercicios?q=supino&limite=5")
        self.assertEqual(c, 200)
        self.assertTrue(0 < len(d["itens"]) <= 5)
        self.assertIn("descricao", d["itens"][0])
        self.assertEqual(self.web.get("/api/corpo/treino/exercicios?q=")[1]["itens"], [])
        self.assertLessEqual(len(self.web.get("/api/corpo/treino/exercicios?q=a&limite=999")[1]["itens"]), 30)
        self.assertEqual(self.web.get("/api/corpo/treino/exercicios?q=supino&limite=x")[0], 400)
        self.assertEqual(self.web.get("/api/corpo/treino/exercicios?q=" + "z" * 500)[0], 200)

    def test_previa(self):
        c, d = self.web.post("/api/corpo/treino/previa", {"modalidade": "forca", "texto": "Supino 80kg 8x3"})
        self.assertEqual(c, 200)
        self.assertIn("3 séries", d["linhas"][0])
        self.assertEqual(self.web.post("/api/corpo/treino/previa", {"modalidade": "forca", "texto": "bobagem"})[1]["linhas"], [])
        self.assertTrue(self.web.post("/api/corpo/treino/previa", {"modalidade": "forca", "texto": "bobagem"})[1]["aviso"])
        c, d = self.web.post("/api/corpo/treino/previa", {"modalidade": "aerobico", "tipo": "corrida", "minutos": "30", "distancia": "5"})
        self.assertEqual(d["linhas"], ["Ritmo: 6:00 /km"])
        self.assertEqual(self.web.post("/api/corpo/treino/previa", {"modalidade": "aerobico", "tipo": "corrida", "minutos": "30", "distancia": "0"})[1]["linhas"], [])

    def test_evolucao_pede_exercicio(self):
        self.assertEqual(self.web.get("/api/corpo/treino/evolucao")[0], 400)
        self.assertEqual(self.web.get("/api/corpo/treino/evolucao?exercicio=nada")[1]["pontos"], [])

    def test_modelos(self):
        c, d = self.web.post("/api/corpo/treino/modelo", {"modalidade": "forca", "nome": "Treino A", "tipo": "musculacao",
                                                           "texto": "Supino 80kg 8x3\nAgachamento 100kg 5", "minutos": "50", "intensidade": 3})
        self.assertEqual(c, 200, d)
        self.assertEqual(d["estado"]["modelos"]["forca"], ["Treino A"])
        c, d = self.web.get("/api/corpo/treino/modelo?modalidade=forca&nome=Treino%20A")
        self.assertIn("Supino 80kg 8x3", d["modelo"]["texto"])
        self.web.post("/api/corpo/treino/forca", {"minutos": 40, "texto": "Supino 80kg 10x3"})
        c, d = self.web.get("/api/corpo/treino/modelo?modalidade=forca&nome=Treino%20A&modo=progressao")
        self.assertIn("Supino 82.5kg", d["modelo"]["texto"])
        c, d = self.web.get("/api/corpo/treino/modelo?modalidade=forca")  # repetir o último
        self.assertIn("Supino 80kg 10x3", d["modelo"]["texto"])
        self.assertEqual(self.web.get("/api/corpo/treino/modelo?modalidade=aerobico")[0], 404)
        c, d = self.web.post("/api/corpo/treino/modelo", {"modalidade": "aerobico", "nome": "Longão", "tipo": "corrida", "distancia": "10", "minutos": "60"})
        self.assertEqual(c, 200)
        c, d = self.web.post("/api/corpo/treino/modelo/apagar", {"modalidade": "forca", "nome": "Treino A"})
        self.assertEqual((c, d["estado"]["modelos"]), (200, {"forca": [], "aerobico": ["Longão"]}))
        self.assertEqual(self.web.post("/api/corpo/treino/modelo/apagar", {"modalidade": "forca", "nome": "Treino A"})[0], 404)

    def test_modelos_recusa(self):
        ok = {"modalidade": "forca", "nome": "A", "texto": "Supino 80kg 8x3"}
        for corpo in ({**ok, "modalidade": "yoga"}, {**ok, "nome": ""}, {**ok, "nome": "n" * 41}, {**ok, "texto": "lixo"},
                      {**ok, "intensidade": "alta"}, {"modalidade": "aerobico", "nome": "B", "tipo": "voo"}):
            self.assertEqual(self.web.post("/api/corpo/treino/modelo", corpo)[0], 400, corpo)
        self.assertEqual(self.web.get("/api/corpo/treino/modelo?modalidade=forca&nome=A&modo=x")[0], 400)

    def test_dia_torto_no_get(self):
        self.assertEqual(self.web.get("/api/corpo/treino?d=ontem")[0], 400)

    # ---------------- sono
    def test_sono_vazio(self):
        c, d = self.web.get("/api/corpo/sono")
        self.assertEqual(c, 200)
        self.assertEqual(len(d["noites"]), 30)
        self.assertEqual(d["carga"], "plena")
        self.assertEqual(d["meta"]["deitar"], "23:00")
        self.assertNotIn("elo", d)
        self.assertNotIn("linhas_do_elo", d)
        self.assertEqual(d["painel"]["log"], [])
        self.assertEqual(len(d["painel"]["grafico"]), 30)

    def test_sono_registra_e_corrige(self):
        c, d = self.web.post("/api/corpo/sono", {"deitou": "23:00", "acordou": "7:00", "qualidade": 4})
        self.assertEqual(c, 200, d)
        hoje = d["estado"]["noites"][-1]
        self.assertEqual((hoje["horas"], hoje["acordou"], hoje["qualidade"]), (8, "07:00", 4))
        self.assertIn("Sono registrado: 8.0 h", d["mensagem"])
        self.assertEqual(d["estado"]["estado"], "bom")
        c, d = self.web.post("/api/corpo/sono", {"deitou": "01:00", "acordou": "05:30", "qualidade": 2})  # corrige a mesma noite
        self.assertEqual(d["estado"]["noites"][-1]["horas"], 4.5)
        self.assertEqual(d["estado"]["carga"], "recuperacao")
        self.assertGreater(d["estado"]["divida"], 3)

    def test_sono_em_dia_passado_e_elo(self):
        for n in (3, 2, 1, 0):
            c, d = self.web.post("/api/corpo/sono", {"dia": iso(n), "deitou": "22:30", "acordou": "06:30", "qualidade": 5})
            self.assertEqual(c, 200)
        self.assertNotIn("elo", d["estado"])
        painel = d["estado"]["painel"]
        self.assertEqual(len(painel["log"]), 4)
        self.assertEqual(painel["log"][0]["dia"], iso(0))  # mais recente primeiro
        self.assertEqual(painel["numeros"]["media"]["7"], 8)
        self.assertEqual(painel["numeros"]["nota_media"]["7"], 5)
        self.assertEqual(painel["numeros"]["noites_7h"], 4)
        self.assertEqual(len(painel["partidas"]), 4)
        self.assertEqual(sum(n["horas"] is not None for n in d["estado"]["noites"]), 4)

    def test_sono_recusa(self):
        ruins = [{}, {"deitou": "23:00"}, {"deitou": "25:00", "acordou": "07:00"}, {"deitou": "abc", "acordou": "07:00"},
                 {"deitou": 2300, "acordou": "07:00"}, {"deitou": "23:00", "acordou": "07:00", "qualidade": 6},
                 {"deitou": "23:00", "acordou": "07:00", "qualidade": 0}, {"deitou": "23:00", "acordou": "07:00", "qualidade": "12"},
                 {"deitou": "23:00", "acordou": "07:00", "qualidade": True}, {"deitou": "23:00", "acordou": "23:10"},
                 {"deitou": "23:00", "acordou": "23:00"}, {"deitou": "01:00", "acordou": "19:00"},
                 {"deitou": "23:00", "acordou": "07:00", "dia": (HOJE + timedelta(days=1)).isoformat()},
                 {"deitou": "23:00", "acordou": "07:00", "dia": iso(40)}, {"deitou": "23:00", "acordou": "07:00", "dia": "x"}]
        for corpo in ruins:
            c, d = self.web.post("/api/corpo/sono", corpo)
            self.assertEqual(c, 400, corpo)
            self.assertIn("erro", d)
        self.assertEqual(self.web.get("/api/corpo/sono")[1]["noites"][-1]["horas"], None)

    def test_apagar_noite(self):
        for n in (1, 0):
            self.web.post("/api/corpo/sono", {"dia": iso(n), "deitou": "23:00", "acordou": "07:00", "qualidade": 4})
        c, d = self.web.post("/api/corpo/sono/apagar", {"dia": iso(1)})
        self.assertEqual(c, 200, d)
        self.assertEqual([n["dia"] for n in d["estado"]["painel"]["log"]], [iso(0)])
        self.assertIsNone(d["estado"]["noites"][-2]["horas"])
        self.assertEqual(self.web.post("/api/corpo/sono/apagar", {"dia": iso(1)})[0], 404)  # de novo: já não existe
        for corpo in ({}, {"dia": "x"}, {"dia": 5}, {"dia": iso(40)}, {"dia": (HOJE + timedelta(days=1)).isoformat()}, {"dia": None}):
            self.assertEqual(self.web.post("/api/corpo/sono/apagar", corpo)[0], 400, corpo)
        self.assertEqual(len(self.web.get("/api/corpo/sono")[1]["painel"]["log"]), 1)

    def test_metas_de_sono(self):
        c, d = self.web.post("/api/corpo/sono/metas", {"deitar": "22:30", "acordar": "6:30", "alvo_horas": "8,5"})
        self.assertEqual(c, 200, d)
        self.assertEqual(d["estado"]["meta"], {"deitar": "22:30", "acordar": "06:30", "alvo_horas": 8.5})
        for corpo in ({}, {"deitar": "22:30", "acordar": "06:30"}, {"deitar": "22:30", "acordar": "06:30", "alvo_horas": 2},
                      {"deitar": "22:30", "acordar": "06:30", "alvo_horas": 13}, {"deitar": "22:30", "acordar": "06:30", "alvo_horas": "x"},
                      {"deitar": "99:99", "acordar": "06:30", "alvo_horas": 8}, {"deitar": 5, "acordar": "06:30", "alvo_horas": 8},
                      {"deitar": "22:30", "acordar": "06:30", "alvo_horas": True}):
            self.assertEqual(self.web.post("/api/corpo/sono/metas", corpo)[0], 400, corpo)
        self.assertEqual(self.web.get("/api/corpo/sono")[1]["meta"]["alvo_horas"], 8.5)

    def test_arquivo_de_sono_estragado_nao_derruba(self):
        a.gravar_json(a.SONO, {iso(0): {"deitou": "lixo", "acordou": "07:00", "qualidade": 3}, iso(1): "x"})
        c, d = self.web.get("/api/corpo/sono")
        self.assertEqual(c, 200)
        self.assertIsNone(d["noites"][-1]["horas"])
        self.assertEqual(d["painel"]["log"], [])


if __name__ == "__main__":
    unittest.main()
