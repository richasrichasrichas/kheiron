"""Testes da aba Números (GET /api/numeros): dados vazios e dados semeados."""
import json
import os
import sys
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from web_ajuda import a, ClienteWeb, unittest  # noqa: E402


def por_nome(dados):
    return {c["nome"]: c for c in dados["categorias"]}


class NumerosWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = ClienteWeb()

    @classmethod
    def tearDownClass(cls):
        cls.web.parar()

    def test_vazio_tem_todas_as_categorias_sem_erro(self):
        codigo, dados = self.web.get("/api/numeros")
        self.assertEqual(codigo, 200)
        cats = por_nome(dados)
        for nome in ("Geral", "Prioridades", "Quests", "Atributos", "Skills", "Sono", "Dieta", "Treino", "Expedição",
                     "Pessoas", "Loja", "Conquistas", "Sono e energia", "Constância", "Relacionamentos", "Equilíbrio",
                     "Estudos e skills", "Comparativo"):
            self.assertIn(nome, cats)
        self.assertEqual(dados["categorias"][1]["nome"], "Prioridades")
        json.dumps(dados)
        self.assertTrue(any("Elo geral" in t for t in cats["Comparativo"]["leituras"]))
        for c in dados["categorias"]:
            for g in c["graficos"]:
                self.assertIn(g["tipo"], ("barras", "horizontal", "linha"))
                self.assertTrue(any(v for _, v in g["pontos"]))

    def test_semeado_tem_graficos_e_numeros(self):
        hoje = a.date.today()
        noites = {}
        for n in range(1, 10):
            d = hoje - timedelta(days=n)
            noites[d.isoformat()] = {"deitou": "23:30", "acordou": "07:00", "qualidade": 4}
        a.gravar_json(a.SONO, noites)
        a.gravar_json(a.TREINO, {(hoje - timedelta(days=1)).isoformat(): [{"tipo": "corrida", "minutos": 40, "intensidade": 3, "nota": ""}]})
        a.gravar_json(a.DIETA, {hoje.isoformat(): {"refeicoes": [], "agua": 5}})
        codigo, dados = self.web.get("/api/numeros")
        self.assertEqual(codigo, 200)
        cats = por_nome(dados)
        self.assertTrue(any(g["tipo"] == "linha" for g in cats["Sono"]["graficos"]))
        self.assertTrue(any("Noites registradas" == r and v == 9 for r, v in cats["Sono"]["numeros"]))
        self.assertTrue(cats["Treino"]["graficos"])
        self.assertTrue(any("Seu sono" in r for r, _ in cats["Comparativo"]["numeros"]))
        self.assertTrue(cats["Sono e energia"]["graficos"])

    def test_nao_expoe_caminhos_nem_grava_nada(self):
        self.web.get("/api/numeros")  # a primeira leitura cria o banco da agenda, como em qualquer rota
        antes = os.listdir(os.path.dirname(a.SONO)) if os.path.isdir(os.path.dirname(a.SONO)) else []
        _, dados = self.web.get("/api/numeros")
        self.assertNotIn(os.path.expanduser("~"), json.dumps(dados))
        depois = os.listdir(os.path.dirname(a.SONO)) if os.path.isdir(os.path.dirname(a.SONO)) else []
        self.assertEqual(sorted(antes), sorted(depois))


if __name__ == "__main__":
    unittest.main()
