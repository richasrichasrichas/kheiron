#!/usr/bin/env python3
"""Testes das rotas web da área Pessoas e Hábitos (HOME temporário, servidor de verdade)."""
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from web_ajuda import a, ClienteWeb, unittest  # noqa: E402
import kheiron_test as kt  # noqa: E402


class PessoasWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = ClienteWeb()

    @classmethod
    def tearDownClass(cls):
        cls.web.parar()

    def setUp(self):
        shutil.rmtree(os.path.join(kt.CASA, ".local"), ignore_errors=True)

    def criar(self, nome="Ana", laco="amigo", **extra):
        codigo, d = self.web.post("/api/pessoas/criar", {"nome": nome, "laco": laco, **extra})
        self.assertEqual(codigo, 200, d)
        return d["pessoa"]

    def test_criar_listar_e_recusas(self):
        p = self.criar("Ana", "namorada", circulo="trabalho", aniversario="7/3")
        self.assertEqual((p["coracoes"], p["aniversario"], p["laco_nome"]), (5, "07/03", "Namorada"))
        self.assertIn("surpresa", [x["chave"] for x in p["acoes"]])
        amigo = self.criar("Beto", "amigo")
        self.assertNotIn("surpresa", [x["chave"] for x in amigo["acoes"]])
        codigo, d = self.web.get("/api/pessoas/lista")
        self.assertEqual([x["nome"] for x in d["pessoas"]], ["Ana", "Beto"])  # namorada vem antes
        self.assertEqual(len(d["lacos"]), 5)
        self.assertEqual(self.web.get("/api/pessoas/lista?circulo=trabalho")[1]["pessoas"][0]["nome"], "Ana")
        self.assertEqual(self.web.get("/api/pessoas/lista?circulo=sem")[1]["pessoas"][0]["nome"], "Beto")
        self.assertEqual(self.web.get("/api/pessoas/lista?circulo=xx")[0], 400)
        for corpo in ({"nome": "", "laco": "amigo"}, {"nome": "X", "laco": "inimigo"}, {"nome": "X"},
                      {"nome": "X", "laco": "amigo", "circulo": "lua"}, {"nome": "X", "laco": "amigo", "coracoes": 11},
                      {"nome": "X", "laco": "amigo", "coracoes": "5"}, {"nome": 5, "laco": "amigo"},
                      {"nome": "X", "laco": "amigo", "aniversario": "32/13"}, {"nome": "a" * 61, "laco": "amigo"}):
            self.assertEqual(self.web.post("/api/pessoas/criar", corpo)[0], 400, corpo)
        self.assertEqual(self.web.post("/api/pessoas/criar", {"nome": "ana", "laco": "amigo"})[0], 409)

    def test_editar_e_perfil(self):
        p = self.criar("Ana")
        codigo, d = self.web.post("/api/pessoas/editar", {
            "id": p["id"], "nome": "Aninha", "nome_completo": "Ana Souza", "laco": "familia", "circulo": "vida",
            "contatos": "tel 123", "gostos": {"comida": "massa"}, "desgostos": {"bebida": "café"}, "observacoes": "alérgica"})
        self.assertEqual(codigo, 200, d)
        ver = self.web.get("/api/pessoas/perfil?id=" + p["id"])[1]["pessoa"]
        self.assertEqual((ver["nome"], ver["laco"], ver["contatos"], ver["gostos_por_categoria"], ver["desgostos_por_categoria"]),
                         ("Aninha", "familia", "tel 123", {"comida": "massa"}, {"bebida": "café"}))
        self.assertEqual(self.web.post("/api/pessoas/editar", {"id": p["id"], "nome": " "})[0], 400)
        self.assertEqual(self.web.post("/api/pessoas/editar", {"id": p["id"], "aniversario": "99/99"})[0], 400)
        self.assertEqual(self.web.post("/api/pessoas/editar", {"id": p["id"], "laco": "x"})[0], 400)
        self.assertEqual(self.web.post("/api/pessoas/editar", {"id": p["id"], "gostos": {"comida": 3}})[0], 400)
        self.assertEqual(self.web.post("/api/pessoas/editar", {"id": p["id"], "gostos": {"lua": "x"}})[0], 400)
        self.assertEqual(self.web.post("/api/pessoas/editar", {"id": p["id"], "contatos": "x" * 1001})[0], 400)
        self.assertEqual(self.web.post("/api/pessoas/editar", {"id": "nao", "nome": "x"})[0], 404)
        # nada gravou o que foi recusado, e campo fora da lista é ignorado
        self.web.post("/api/pessoas/editar", {"id": p["id"], "feitas": {"2020-01-01": ["ligacao"]}, "base": 99999})
        salvo = a.carregar_pessoas()[0]
        self.assertEqual((salvo["nome"], salvo["feitas"]), ("Aninha", {}))
        self.assertEqual(self.web.get("/api/pessoas/perfil?id=nao")[0], 404)

    def test_contato_ganho_limite_e_desfazer(self):
        ids = [self.criar(n)["id"] for n in ("A", "B", "C", "D")]
        codigo, d = self.web.post("/api/pessoas/contato", {"id": ids[0], "acao": "ligacao"})
        self.assertEqual(codigo, 200, d)
        self.assertEqual(d["ganho"]["xp"], 25)  # quest média
        self.assertTrue(d["pessoa"]["falou_hoje"])
        self.assertEqual(self.web.post("/api/pessoas/contato", {"id": ids[0], "acao": "ligacao"})[0], 409)
        self.assertEqual(self.web.post("/api/pessoas/contato", {"id": ids[0], "acao": "surpresa"})[0], 400)
        self.assertEqual(self.web.post("/api/pessoas/contato", {"id": ids[0], "acao": 3})[0], 400)
        self.assertEqual(self.web.post("/api/pessoas/contato", {"id": "x", "acao": "ligacao"})[0], 404)
        self.web.post("/api/pessoas/contato", {"id": ids[1], "acao": "mensagem"})
        self.web.post("/api/pessoas/contato", {"id": ids[2], "acao": "mensagem"})
        d = self.web.post("/api/pessoas/contato", {"id": ids[3], "acao": "mensagem"})[1]  # o quarto não rende
        self.assertNotIn("ganho", d)
        self.assertTrue(d["avisos"])
        self.assertTrue(self.web.post("/api/pessoas/desfazer", {"id": ids[0]})[1]["ok"])
        self.assertEqual(self.web.post("/api/pessoas/desfazer", {"id": ids[0]})[0], 409)
        self.assertEqual(self.web.post("/api/pessoas/desfazer", {"id": "x"})[0], 404)

    def test_presentes(self):
        p = self.criar("Ana")
        codigo, d = self.web.post("/api/pessoas/presente", {"id": p["id"], "ideia": "livro", "link": "loja.com/x"})
        self.assertEqual(codigo, 200, d)
        self.assertEqual(d["pessoa"]["presentes"][0]["link"], "https://loja.com/x")
        self.assertEqual(self.web.post("/api/pessoas/presente", {"id": p["id"], "link": "javascript:alert(1)"})[0], 400)
        self.assertEqual(self.web.post("/api/pessoas/presente", {"id": p["id"], "ideia": ""})[0], 400)
        self.assertEqual(self.web.post("/api/pessoas/presente", {"id": "x", "ideia": "a"})[0], 404)
        self.assertEqual(self.web.post("/api/pessoas/presente/apagar", {"id": p["id"], "indice": 5})[0], 404)
        self.assertEqual(self.web.post("/api/pessoas/presente/apagar", {"id": p["id"], "indice": "0"})[0], 404)
        d = self.web.post("/api/pessoas/presente/apagar", {"id": p["id"], "indice": 0})[1]
        self.assertEqual(d["pessoa"]["presentes"], [])

    def test_apagar(self):
        p = self.criar("Ana")
        self.assertEqual(self.web.post("/api/pessoas/apagar", {"id": "x"})[0], 404)
        self.assertEqual(self.web.post("/api/pessoas/apagar", {"id": p["id"]})[0], 200)
        self.assertEqual(self.web.get("/api/pessoas/lista")[1]["pessoas"], [])

    def test_cadastro_por_nomes(self):
        self.criar("Ana")
        novas = self.web.get("/api/pessoas/novas?nomes=" + "Ana,%20Bia%20;%20bia,%20Cris")[1]["novas"]
        self.assertEqual(novas, ["Bia", "Cris"])
        codigo, d = self.web.post("/api/pessoas/cadastrar", {"pessoas": [
            {"nome": "Bia", "laco": "colega", "circulo": "trabalho"}, {"nome": "ana", "laco": "amigo"}]})
        self.assertEqual((codigo, d["cadastradas"]), (200, ["Bia"]))
        self.assertEqual(self.web.post("/api/pessoas/cadastrar", {"pessoas": []})[0], 400)
        self.assertEqual(self.web.post("/api/pessoas/cadastrar", {"pessoas": ["x"]})[0], 400)
        self.assertEqual(self.web.post("/api/pessoas/cadastrar", {"pessoas": [{"nome": "Z", "laco": "?"}]})[0], 400)

    def test_aviso_de_aniversario(self):
        hoje = a.date.today()
        self.criar("Ana", aniversario=f"{(hoje + a.timedelta(days=1)).day}/{(hoje + a.timedelta(days=1)).month}")
        avisos = self.web.get("/api/pessoas/lista")[1]["avisos"]
        self.assertTrue(any("amanhã" in x for x in avisos))

    def test_exige_token(self):
        import urllib.request
        import urllib.error
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(f"http://127.0.0.1:{self.web.porta}/api/pessoas/lista")
        self.assertEqual(e.exception.code, 401)


class HabitosWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = ClienteWeb()

    @classmethod
    def tearDownClass(cls):
        cls.web.parar()

    def setUp(self):
        shutil.rmtree(os.path.join(kt.CASA, ".local"), ignore_errors=True)

    def test_ciclo_completo(self):
        codigo, d = self.web.post("/api/habitos/criar", {"titulo": "Alongar", "dificuldade": "media", "skill": "esportes"})
        self.assertEqual(codigo, 200, d)
        ident = d["id"]
        h = self.web.get("/api/habitos")[1]["habitos"][0]
        self.assertEqual((h["titulo"], h["xp"], h["skill"], h["feito_hoje"], len(h["dias"])), ("Alongar", 25, "esportes", False, 30))
        codigo, d = self.web.post("/api/habitos/marcar", {"id": ident})
        self.assertEqual(codigo, 200, d)
        self.assertEqual(d["ganho"]["xp"] >= 25, True)
        h = self.web.get("/api/habitos")[1]["habitos"][0]
        self.assertEqual((h["feito_hoje"], h["sequencia"]), (True, 1))
        self.web.post("/api/habitos/marcar", {"id": ident})  # de novo desfaz
        self.assertFalse(self.web.get("/api/habitos")[1]["habitos"][0]["feito_hoje"])
        self.assertEqual(self.web.post("/api/habitos/editar", {"id": ident, "titulo": "Alongar 10 min", "dificuldade": "facil", "skill": ""})[0], 200)
        h = self.web.get("/api/habitos")[1]["habitos"][0]
        self.assertEqual((h["titulo"], h["xp"], h["skill"]), ("Alongar 10 min", 10, ""))
        self.assertEqual(self.web.post("/api/habitos/apagar", {"id": ident})[0], 200)
        self.assertEqual(self.web.get("/api/habitos")[1]["habitos"], [])

    def test_recusas(self):
        for corpo in ({"titulo": ""}, {"titulo": "x", "dificuldade": "absurda"}, {"titulo": "x", "skill": "voo"},
                      {"titulo": 3}, {"titulo": "x" * 121}):
            self.assertEqual(self.web.post("/api/habitos/criar", corpo)[0], 400, corpo)
        ident = self.web.post("/api/habitos/criar", {"titulo": "Ler"})[1]["id"]
        self.assertEqual(self.web.post("/api/habitos/marcar", {"id": ident, "dia": "2020-01-01"})[0], 409)
        self.assertEqual(self.web.post("/api/habitos/marcar", {"id": ident, "dia": "ontem"})[0], 400)
        self.assertEqual(self.web.post("/api/habitos/marcar", {"id": "x"})[0], 404)
        self.assertEqual(self.web.post("/api/habitos/editar", {"id": ident, "titulo": " "})[0], 400)
        self.assertEqual(self.web.post("/api/habitos/editar", {"id": ident, "dificuldade": "?"})[0], 400)
        self.assertEqual(self.web.post("/api/habitos/editar", {"id": "x", "titulo": "a"})[0], 404)
        self.assertEqual(self.web.post("/api/habitos/apagar", {"id": "x"})[0], 404)

    def test_tarefa_comum_nao_e_habito(self):
        self.web.post("/api/tarefas", {"texto": "comprar pão"})
        eventos = a.carregar()
        self.assertEqual(self.web.get("/api/habitos")[1]["habitos"], [])
        self.assertEqual(self.web.post("/api/habitos/apagar", {"id": eventos[0]["id"]})[0], 404)
        self.assertEqual(self.web.post("/api/habitos/marcar", {"id": eventos[0]["id"]})[0], 404)


if __name__ == "__main__":
    unittest.main()
