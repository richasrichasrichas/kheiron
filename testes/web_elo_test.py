"""Testes da rota web do Elo geral (web/rotas/elo.py)."""
import os
import shutil
from datetime import date, timedelta

from web_ajuda import a, ClienteWeb, unittest, kt

HOJE = date.today()


def iso(n=0):
    return (HOJE - timedelta(days=n)).isoformat()


class EloWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = ClienteWeb()

    @classmethod
    def tearDownClass(cls):
        cls.web.parar()

    def setUp(self):
        shutil.rmtree(os.path.join(kt.CASA, ".local"), ignore_errors=True)

    def test_sem_classificacao(self):
        c, d = self.web.get("/api/elo")
        self.assertEqual(c, 200)
        self.assertFalse(d["classificado"])
        self.assertIn("texto", d)

    def test_classificado(self):
        for n in range(5):
            self.web.post("/api/corpo/sono", {"dia": iso(n), "deitou": "22:30", "acordou": "06:30", "qualidade": 5})
        c, d = self.web.get("/api/elo")
        self.assertEqual(c, 200)
        self.assertTrue(d["classificado"])
        for chave in ("nome", "pdl", "percentil", "posicao", "elo", "indicadores", "regra_da_noite", "partidas"):
            self.assertIn(chave, d)
        self.assertIn("Sono", [i["nome"] for i in d["indicadores"]])
        self.assertTrue(all(i["base"] in ("mundo", "meta") for i in d["indicadores"]))

    def test_arquivo_de_sono_estragado_nao_derruba(self):
        a.gravar_json(a.SONO, ["lixo"])
        c, d = self.web.get("/api/elo")
        self.assertEqual(c, 200)
        self.assertFalse(d["classificado"])

    def test_sono_nao_traz_mais_o_elo(self):
        c, d = self.web.get("/api/corpo/sono")
        self.assertNotIn("elo", d)


if __name__ == "__main__":
    unittest.main()
