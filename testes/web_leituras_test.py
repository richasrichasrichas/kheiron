#!/usr/bin/env python3
"""Testes das rotas web da área Leitura (HOME temporário, servidor de verdade)."""
import json
import os
import shutil
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from web_ajuda import a, ClienteWeb, unittest  # noqa: E402
import kheiron_test as kt  # noqa: E402


class LeiturasWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = ClienteWeb()

    @classmethod
    def tearDownClass(cls):
        cls.web.parar()

    def setUp(self):
        shutil.rmtree(os.path.join(kt.CASA, ".local"), ignore_errors=True)

    def ok(self, caminho, corpo=None):
        codigo, d = self.web.post(caminho, corpo or {})
        self.assertEqual(codigo, 200, d)
        return d

    def erro(self, caminho, corpo, codigo_esperado=400):
        codigo, d = self.web.post(caminho, corpo)
        self.assertEqual(codigo, codigo_esperado, d)
        self.assertTrue(d["erro"])
        return d["erro"]

    def texto(self, titulo="Livro", tipo="livro", **extra):
        return self.ok("/api/leituras/texto", {"tipo": tipo, "titulo": titulo, **extra})["itens"][-1]

    def test_vazio_e_opcoes(self):
        codigo, d = self.web.get("/api/leituras")
        self.assertEqual(codigo, 200)
        self.assertEqual((d["itens"], d["metas"], d["sessoes"], d["resumo"]), ([], [], [], ""))
        self.assertEqual([c for c, _ in d["periodos"]], ["dia", "semana", "mes"])
        self.assertEqual([c for c, _ in d["unidades"]], ["paginas", "minutos", "textos"])
        self.assertEqual([c for c, _ in d["tipos"]], ["livro", "artigo"])

    def test_cadastrar_validar_mover_e_apagar(self):
        um = self.texto("Um", paginas="200", autor="Ana", url="https://x.br/um")
        dois = self.texto("Dois", tipo="artigo")
        self.assertEqual((um["paginas"], um["autor"], um["estado"], dois["paginas"]), (200, "Ana", "fila", None))
        self.erro("/api/leituras/texto", {"tipo": "livro", "titulo": ""})
        self.erro("/api/leituras/texto", {"tipo": "filme", "titulo": "x"})
        self.erro("/api/leituras/texto", {"tipo": "livro", "titulo": "x", "url": "javascript:alert(1)"})
        self.erro("/api/leituras/texto", {"tipo": "livro", "titulo": ["x"]})
        self.erro("/api/leituras/texto", {"tipo": "livro", "titulo": "x", "paginas": [1]})
        d = self.ok("/api/leituras/mover", {"id": dois["id"], "passo": -1})
        self.assertEqual([i["titulo"] for i in d["itens"]], ["Dois", "Um"])
        d = self.ok("/api/leituras/mover", {"id": dois["id"], "passo": -1})  # já é o primeiro: nada muda
        self.assertEqual([i["titulo"] for i in d["itens"]], ["Dois", "Um"])
        self.erro("/api/leituras/mover", {"id": "nada", "passo": 1}, 404)
        self.erro("/api/leituras/apagar", {"id": "nada"}, 404)
        self.assertEqual([i["titulo"] for i in self.ok("/api/leituras/apagar", {"id": dois["id"]})["itens"]], ["Um"])

    def test_sessao_pagina_atual_e_meta_de_paginas(self):
        livro = self.texto("Livro", paginas="100")
        self.ok("/api/leituras/meta", {"periodo": "dia", "unidade": "paginas", "alvo": "20"})
        d = self.ok("/api/leituras/sessao", {"item": livro["id"], "paginas": "12", "minutos": 30})
        self.assertEqual((d["itens"][0]["pagina_atual"], d["itens"][0]["estado"]), (12, "lendo"))
        self.assertEqual((d["metas"][0]["texto"], d["metas"][0]["pct"]), ("12/20 páginas hoje", 60))
        self.assertEqual(d["resumo"], "Leitura: 12/20 páginas hoje")
        self.assertEqual((d["sessoes"][0]["titulo"], d["sessoes"][0]["paginas"], d["sessoes"][0]["minutos"]), ("Livro", 12, 30))
        d = self.ok("/api/leituras/sessao", {"item": livro["id"], "ate": "40"})
        self.assertEqual((d["itens"][0]["pagina_atual"], d["metas"][0]["feito"]), (40, 40))  # 12 + 28
        self.erro("/api/leituras/sessao", {"item": livro["id"]})
        self.erro("/api/leituras/sessao", {"item": livro["id"], "paginas": "abc"})
        self.erro("/api/leituras/sessao", {"item": "nada", "paginas": "1"})
        amanha = (date.today() + timedelta(days=1)).isoformat()
        self.erro("/api/leituras/sessao", {"item": livro["id"], "paginas": "1", "dia": amanha})
        self.erro("/api/leituras/sessao", {"item": livro["id"], "paginas": "1", "dia": 5})
        d = self.ok("/api/leituras/sessao/apagar", {"id": d["sessoes"][0]["id"]})
        self.assertEqual(d["itens"][0]["pagina_atual"], 12)
        self.erro("/api/leituras/sessao/apagar", {"id": "nada"}, 404)

    def test_concluir_conta_um_texto_e_reabrir_tira(self):
        artigo = self.texto("Artigo", tipo="artigo")
        self.ok("/api/leituras/meta", {"periodo": "semana", "unidade": "textos", "alvo": 2})
        d = self.ok("/api/leituras/estado", {"id": artigo["id"], "estado": "lido"})
        self.assertEqual((d["metas"][0]["texto"], d["itens"][0]["lido_em"]), ("1/2 textos esta semana", date.today().isoformat()))
        d = self.ok("/api/leituras/estado", {"id": artigo["id"], "estado": "lendo"})
        self.assertEqual((d["metas"][0]["feito"], d["itens"][0]["lido_em"]), (0, None))
        self.erro("/api/leituras/estado", {"id": "nada", "estado": "lido"}, 404)
        self.erro("/api/leituras/estado", {"id": artigo["id"], "estado": "feito"}, 404)

    def test_metas_validacao_e_apagar(self):
        m = self.ok("/api/leituras/meta", {"periodo": "mes", "unidade": "minutos", "alvo": "600"})["metas"][0]
        self.assertEqual(m["texto"], "0/600 min este mês")
        self.erro("/api/leituras/meta", {"periodo": "mes", "unidade": "minutos", "alvo": "5"})  # repetida
        for ruim in ({"periodo": "ano", "unidade": "paginas", "alvo": 5}, {"periodo": "dia", "unidade": "horas", "alvo": 5},
                     {"periodo": "dia", "unidade": "paginas", "alvo": 0}, {"periodo": "dia", "unidade": "paginas", "alvo": ""},
                     {"periodo": "dia", "unidade": "paginas", "alvo": "a"}, {"periodo": "dia", "unidade": "paginas", "alvo": 10 ** 9}):
            self.erro("/api/leituras/meta", ruim)
        self.assertEqual(self.ok("/api/leituras/meta/apagar", {"id": m["id"]})["metas"], [])
        self.erro("/api/leituras/meta/apagar", {"id": m["id"]}, 404)

    def test_resumo_na_tela_hoje(self):
        self.assertEqual(self.web.get("/api/dia")[1]["leitura"], "")
        self.ok("/api/leituras/meta", {"periodo": "dia", "unidade": "paginas", "alvo": 20})
        self.assertEqual(self.web.get("/api/dia")[1]["leitura"], "Leitura: 0/20 páginas hoje")

    def test_cadastrados_entram_na_fila_do_obsidian_e_a_tarefa_conclui(self):
        pasta = os.path.join(kt.CASA, "cofre", "notas")
        os.makedirs(pasta)
        with open(os.path.join(pasta, "obras a referenciar.md"), "w", encoding="utf-8") as f:
            f.write("# obras a referenciar\nTexto da nota um\n")
        self.addCleanup(shutil.rmtree, os.path.join(kt.CASA, "cofre"), ignore_errors=True)
        d = self.ok("/api/leituras/texto", {"tipo": "artigo", "titulo": "Meu artigo"})
        self.assertEqual(d["nota"], {"restam": 1, "proximos": ["Texto da nota um"]})
        self.ok("/api/leituras/meta", {"periodo": "dia", "unidade": "textos", "alvo": 1})
        hoje = date.today().isoformat()
        tarefa = {"id": "leit", "titulo": "ler o texto da fila", "data": hoje, "repete": "", "estados": {}}
        a.salvar([tarefa])
        d = self.web.get(f"/api/dia?d={hoje}")[1]
        self.assertEqual([t["leitura"]["titulo"] for t in d["tarefas"] if t.get("leitura")], ["Texto da nota um"])
        tarefa["estados"][hoje] = "feito"
        a.salvar([tarefa])
        self.web.get(f"/api/dia?d={hoje}")  # a nota vem primeiro: a tarefa de hoje consumiu o texto dela
        d = self.web.get("/api/leituras")[1]
        self.assertEqual((d["metas"][0]["feito"], d["nota"]["restam"], d["itens"][0]["estado"]), (0, 0, "fila"))
        tarefa2 = {"id": "leit2", "titulo": "ler o segundo texto da fila", "data": hoje, "repete": "", "estados": {hoje: "feito"}}
        a.salvar([tarefa, tarefa2])
        self.web.get(f"/api/dia?d={hoje}")
        d = self.web.get("/api/leituras")[1]
        self.assertEqual((d["itens"][0]["estado"], d["itens"][0]["da_tarefa"], d["metas"][0]["feito"]), ("lido", True, 1))
        self.assertEqual(d["nota"]["restam"], 0)
        with open(a.LEITURAS, encoding="utf-8") as f:
            self.assertEqual(set(json.load(f)), {"tarefas"})


if __name__ == "__main__":
    unittest.main()
