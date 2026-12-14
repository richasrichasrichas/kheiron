#!/usr/bin/env python3
"""Testes das rotas web da área Finanças (HOME temporário, servidor de verdade)."""
import os
import shutil
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from web_ajuda import a, ClienteWeb, unittest  # noqa: E402
import kheiron_test as kt  # noqa: E402


class FinancasWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = ClienteWeb()

    @classmethod
    def tearDownClass(cls):
        cls.web.parar()

    def setUp(self):
        shutil.rmtree(os.path.join(kt.CASA, ".local"), ignore_errors=True)

    def anotar(self, **campos):
        corpo = {"tipo": "despesa", "valor": "10", "descricao": "pão", "categoria": "Alimentação", "dia": "2026-03-05", **campos}
        codigo, d = self.web.post("/api/financas/anotar", corpo)
        self.assertEqual(codigo, 200, d)
        return d

    def mes(self, m):
        codigo, d = self.web.get("/api/financas/mes?m=" + m)
        self.assertEqual(codigo, 200, d)
        return d

    def totais(self, d):
        return [t["texto"] for t in d["totais"]]

    def test_anotar_e_resumo(self):
        self.assertEqual(self.anotar(tipo="receita", valor="R$ 1.000,00", descricao="salário", categoria="Salário")["mes"], "2026-03")
        self.anotar(valor="1.200,50", descricao="aluguel", categoria="Moradia", dia="2026-01-31", fixo=True)
        self.anotar(valor="25,9", categoria="categoria inventada")
        d = self.mes("2026-03")
        self.assertEqual(self.totais(d), ["R$ 1.000,00", "R$ 1.226,40", "−R$ 226,40"])
        self.assertEqual([t["negativo"] for t in d["totais"]], [False, False, True])
        self.assertEqual([(c["nome"], c["valor"]) for c in d["categorias"]], [("Moradia", 120050), ("Outros", 2590)])
        aluguel = next(i for i in d["itens"] if i["fixo"])
        self.assertEqual((aluguel["quando"], aluguel["texto"]), ("2026-03-31", "−R$ 1.200,50"))
        self.assertEqual(self.mes("2026-02")["itens"][0]["quando"], "2026-02-28")
        self.assertEqual(self.mes("2025-12")["itens"], [])
        self.assertEqual([t["chave"] for t in d["tipos"]], ["despesa", "receita"])
        self.assertEqual(self.web.get("/api/financas/mes")[1]["mes"], date.today().strftime("%Y-%m"))

    def test_erros_de_validacao(self):
        base = {"tipo": "despesa", "valor": "10", "descricao": "x", "categoria": "Outros", "dia": "2026-03-05"}
        for troca in ({"tipo": "doação"}, {"tipo": ["despesa"]}, {"valor": "0"}, {"valor": "-5"}, {"valor": "abc"},
                      {"valor": 10}, {"descricao": "  "}, {"descricao": None}, {"dia": "05/03/2026"}, {"dia": ""},
                      {"dia": "2026-02-30"}):
            codigo, d = self.web.post("/api/financas/anotar", {**base, **troca})
            self.assertEqual(codigo, 400, troca)
            self.assertTrue(d["erro"], troca)
        self.assertEqual(a.carregar_financas(), [])
        for m in ("2026-13", "2026-0", "0000-01", "ontem"):
            self.assertEqual(self.web.get("/api/financas/mes?m=" + m)[0], 400, m)

    def test_apagar(self):
        self.anotar(fixo=True)
        self.anotar(descricao="leite")
        ident = next(i["id"] for i in self.mes("2026-03")["itens"] if i["fixo"])
        self.assertEqual(self.web.post("/api/financas/apagar", {"id": "nada"})[0], 404)
        self.assertEqual(self.web.post("/api/financas/apagar", {})[0], 404)
        self.assertEqual(self.web.post("/api/financas/apagar", {"id": ident})[0], 200)
        self.assertEqual([i["descricao"] for i in self.mes("2026-03")["itens"]], ["leite"])
        self.assertEqual(self.mes("2026-04")["itens"], [])

    def test_encerrar(self):
        self.anotar(fixo=True, dia="2026-01-10")
        self.anotar(descricao="avulso")
        itens = {i["descricao"]: i["id"] for i in self.mes("2026-03")["itens"]}
        encerrar = lambda ident, m: self.web.post("/api/financas/encerrar", {"id": ident, "m": m})[0]
        self.assertEqual(encerrar(itens["avulso"], "2026-03"), 400)
        self.assertEqual(encerrar(itens["pão"], "2025-12"), 404)  # antes de começar não apaga
        self.assertEqual(encerrar(itens["pão"], "2026-99"), 400)
        self.assertEqual(encerrar(itens["pão"], "2026-03"), 200)
        self.assertEqual(len(self.mes("2026-02")["itens"]), 1)
        self.assertEqual([i["descricao"] for i in self.mes("2026-03")["itens"]], ["avulso"])
        self.assertEqual(encerrar(itens["pão"], "2026-03"), 404)
        self.assertEqual(encerrar(itens["pão"], "2026-01"), 200)  # encerrado no mês em que começou, some
        self.assertEqual(self.mes("2026-01")["itens"], [])


if __name__ == "__main__":
    unittest.main()
