"""Testes das rotas da área Ajustes da página web (web/rotas/sistema.py), com o servidor de verdade e HOME temporário."""
import os
from unittest import mock

from web_ajuda import a, ClienteWeb, unittest


class SistemaWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = ClienteWeb()

    @classmethod
    def tearDownClass(cls):
        cls.web.parar()

    def setUp(self):
        for caminho in (a.CONFIG, a.ESTUDO, a.CICLO, a.PROGRAMAS, a.REGISTRO):
            if os.path.exists(caminho):
                os.remove(caminho)

    # ---- geral
    def test_ajustes_estado_e_gravacao(self):
        codigo, d = self.web.get("/api/sistema/ajustes")
        self.assertEqual(codigo, 200)
        self.assertEqual((d["meta_agua"], d["deitar"], d["pet"]), (8, "23:00", True))
        codigo, d = self.web.post("/api/sistema/ajustes", {"meta_agua": 10, "pet": False, "som": False,
                                                           "deitar": "22:30", "acordar": "06:30", "alvo_horas": 7.5})
        self.assertEqual(codigo, 200)
        self.assertEqual((d["meta_agua"], d["pet"], d["som"], d["deitar"], d["acordar"], d["alvo_horas"]),
                         (10, False, False, "22:30", "06:30", 7.5))
        self.assertEqual(a.carregar_config()["meta_agua"], 10)
        self.assertEqual(a.carregar_estudo()["acordar"], "06:30")
        self.assertFalse(a.carregar_loja()["som"])
        self.web.post("/api/sistema/ajustes", {"som": True})

    def test_ajustes_recusa_entradas_ruins(self):
        ruins = [{}, {"meta_agua": 0}, {"meta_agua": 21}, {"meta_agua": "8"}, {"meta_agua": True}, {"meta_agua": 2.5},
                 {"pet": "sim"}, {"som": 1}, {"deitar": "25:00"}, {"deitar": 7}, {"acordar": "7h"}, {"alvo_horas": 3},
                 {"alvo_horas": 13}, {"alvo_horas": "muito"}, {"alvo_horas": True}, {"alvo_horas": [8]},
                 {"sem_travas": True}, {"debug": True}, {"comando": "rm -rf /"}]
        antes = a.carregar_config()
        for corpo in ruins:
            with self.subTest(corpo=corpo):
                codigo, d = self.web.post("/api/sistema/ajustes", corpo)
                self.assertEqual(codigo, 400, d)
                self.assertIn("erro", d)
        self.assertEqual(a.carregar_config(), antes)

    def test_ajustes_invalido_nao_grava_nada(self):
        codigo, _ = self.web.post("/api/sistema/ajustes", {"meta_agua": 12, "alvo_horas": 99})
        self.assertEqual(codigo, 400)
        self.assertEqual(a.carregar_config()["meta_agua"], 8)

    def test_cobranca_chama_o_systemd_so_quando_muda(self):
        with mock.patch.object(a, "cobranca_ativa", return_value=False), mock.patch.object(a, "ligar_cobranca") as ligar:
            codigo, _ = self.web.post("/api/sistema/ajustes", {"cobranca": True})
            self.assertEqual(codigo, 200)
            ligar.assert_called_once_with(True)
        with mock.patch.object(a, "cobranca_ativa", return_value=False), \
                mock.patch.object(a, "ligar_cobranca", side_effect=ValueError("O systemd recusou.")):
            codigo, d = self.web.post("/api/sistema/ajustes", {"cobranca": True})
            self.assertEqual((codigo, d["erro"]), (400, "O systemd recusou."))

    def test_modo_sem_travas_e_debug_nao_mudam_pela_web(self):
        for rota in ("/api/sistema/ajustes", "/api/sistema/aparencia"):
            self.web.post(rota, {"sem_travas": True, "debug": True})
        c = a.carregar_config()
        self.assertFalse(c["sem_travas"] or c["debug"])
        for (metodo, caminho) in a.ROTAS_WEB:
            self.assertNotIn("travas", caminho)
            self.assertNotIn("debug", caminho)

    # ---- aparência
    def test_aparencia_temas_tokens_e_contraste(self):
        codigo, d = self.web.get("/api/sistema/aparencia")
        self.assertEqual(codigo, 200)
        self.assertEqual({t["id"] for t in d["temas"]}, set(a.TEMAS))
        self.assertEqual(len(d["temas"]), len(a.TEMAS))
        for t in d["temas"]:
            tk = t["tokens"]
            with self.subTest(tema=t["id"]):
                self.assertGreaterEqual(self.contraste(tk["--tinta"], tk["--bg"]), 7)
                self.assertGreaterEqual(self.contraste(tk["--muda"], tk["--bg-alt"]), 4.5)
                self.assertGreaterEqual(self.contraste(tk["--acento"], tk["--bg"]), 4.5)
                self.assertGreaterEqual(self.contraste(tk["--sobre-acento"], tk["--acento"]), 4.5)

    def test_tema_caderno_paleta_e_contraste_com_cada_acento(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("kheiron_web_sistema_caderno", os.path.join(a.WEB_ROTAS, "sistema.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        base = mod.tokens_do_tema(a, "caderno", "tema")
        self.assertEqual((base["--bg"], base["--bg-alt"], base["--tinta"], base["--acento"]), ("#f3ead6", "#fbf6ea", "#2e2118", "#8f2227"))
        for acento in a.ACENTOS:
            tk = mod.tokens_do_tema(a, "caderno", acento)
            with self.subTest(acento=acento):
                self.assertGreaterEqual(self.contraste(tk["--tinta"], tk["--bg"]), 7)
                self.assertGreaterEqual(self.contraste(tk["--muda"], tk["--bg-alt"]), 4.5)
                self.assertGreaterEqual(self.contraste(tk["--acento"], tk["--bg"]), 4.5)
                self.assertGreaterEqual(self.contraste(tk["--sobre-acento"], tk["--acento"]), 4.5)
                self.assertGreaterEqual(self.contraste(tk["--linha-forte"], tk["--bg-alt"]), 3)
                self.assertGreaterEqual(self.contraste(tk["--erro"], tk["--bg-alt"]), 4.5)

    @staticmethod
    def contraste(x, y):
        def lum(c):
            def f(v):
                v /= 255
                return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
            r, g, b = (f(int(c[i:i + 2], 16)) for i in (1, 3, 5))
            return 0.2126 * r + 0.7152 * g + 0.0722 * b
        claro, escuro = sorted((lum(x), lum(y)), reverse=True)
        return (claro + 0.05) / (escuro + 0.05)

    def test_aparencia_muda_e_restaura(self):
        codigo, d = self.web.post("/api/sistema/aparencia", {"tema": "oceano", "acento": "rosa", "fonte": "Serifada",
                                                             "densidade": "compacta", "texto": 125, "transparencia": 70})
        self.assertEqual(codigo, 200)
        self.assertEqual(d["config"], {"tema": "oceano", "acento": "rosa", "fonte": "Serifada", "densidade": "compacta",
                                       "texto": 125, "transparencia": 70})
        self.assertEqual(d["tokens"]["--bg"], d["temas"][[t["id"] for t in d["temas"]].index("oceano")]["tokens"]["--bg"])
        self.assertEqual(a.carregar_config()["tema"], "oceano")
        self.web.post("/api/sistema/ajustes", {"meta_agua": 5})
        codigo, d = self.web.post("/api/sistema/aparencia/restaurar", {})
        self.assertEqual(d["config"]["tema"], a.CONFIG_PADRAO["tema"])
        self.assertEqual(a.carregar_config()["meta_agua"], 5)  # a meta de água não é aparência

    def test_aparencia_recusa_entradas_ruins(self):
        ruins = [{}, {"tema": "neon"}, {"tema": 3}, {"acento": "preto"}, {"fonte": "Comic"}, {"densidade": "apertada"},
                 {"texto": 101}, {"texto": "100"}, {"texto": 999}, {"transparencia": 10}, {"transparencia": 101},
                 {"transparencia": "x"}, {"sem_travas": True}]
        for corpo in ruins:
            with self.subTest(corpo=corpo):
                codigo, d = self.web.post("/api/sistema/aparencia", corpo)
                self.assertEqual(codigo, 400, d)
        self.assertEqual(a.carregar_config()["tema"], a.CONFIG_PADRAO["tema"])

    # ---- estudo
    def test_estudo_grava_ordem_pausa_e_programa(self):
        a.gravar_programas([{"nome": "Anki", "comando": "anki"}])
        frentes = [{"nome": "  Cálculo   II ", "blocos": 3, "ativa": True, "programa": "anki"},
                   {"nome": "Física", "blocos": 5, "ativa": False}]
        codigo, d = self.web.post("/api/sistema/estudo", {"frentes": frentes})
        self.assertEqual(codigo, 200, d)
        self.assertEqual([f["nome"] for f in d["frentes"]], ["Cálculo II", "Física"])
        self.assertEqual(d["frentes"][0]["programa"], "Anki")
        self.assertFalse(d["frentes"][1]["ativa"])
        self.assertEqual([f["nome"] for f in d["ciclo"]["frentes"]], ["Cálculo II"])  # a pausada não conta
        self.assertEqual([f["nome"] for f in a.carregar_estudo()["ciclo"]], ["Cálculo II", "Física"])
        codigo, d = self.web.post("/api/sistema/estudo", {"frentes": frentes[::-1]})
        self.assertEqual([f["nome"] for f in d["frentes"]], ["Física", "Cálculo II"])

    def test_estudo_recusa_entradas_ruins(self):
        ok = {"nome": "TCC", "blocos": 2}
        ruins = [{}, {"frentes": "TCC"}, {"frentes": ["TCC"]}, {"frentes": [{"nome": ""}]}, {"frentes": [{"nome": 5}]},
                 {"frentes": [{"nome": "x" * 61}]}, {"frentes": [ok, {"nome": "tcc", "blocos": 1}]},
                 {"frentes": [{"nome": "A", "blocos": 0}]}, {"frentes": [{"nome": "A", "blocos": 100}]},
                 {"frentes": [{"nome": "A", "blocos": "3"}]}, {"frentes": [{"nome": "A", "ativa": "sim"}]},
                 {"frentes": [{"nome": "A", "programa": "inexistente"}]}, {"frentes": [{"nome": "A", "programa": 4}]},
                 {"frentes": [{"nome": str(n)} for n in range(31)]}]
        for corpo in ruins:
            with self.subTest(corpo=str(corpo)[:60]):
                codigo, d = self.web.post("/api/sistema/estudo", corpo)
                self.assertEqual(codigo, 400, d)
        self.assertEqual(a.ler_json(a.ESTUDO, {}).get("ciclo"), None)

    def test_estudo_recomecar_ciclo(self):
        codigo, d = self.web.post("/api/sistema/estudo/recomecar", {})
        self.assertEqual((codigo, d["ciclo"]["numero"]), (200, 1))
        codigo, d = self.web.post("/api/sistema/estudo/recomecar", {"novo": True})
        self.assertEqual(d["ciclo"]["numero"], 2)
        self.assertEqual(a.ler_json(a.CICLO, {})["numero"], 2)
        self.assertEqual(self.web.post("/api/sistema/estudo/recomecar", {"novo": "sim"})[0], 400)

    # ---- programas
    def test_programas_so_listam_e_abrem_pelo_nome(self):
        a.gravar_programas([{"nome": "Anki", "comando": "anki --segredo"}, {"nome": "Site", "comando": "https://exemplo.com"}])
        codigo, d = self.web.get("/api/sistema/programas")
        self.assertEqual(d["programas"], [{"nome": "Anki", "tipo": "programa"}, {"nome": "Site", "tipo": "endereço"}])
        self.assertNotIn("segredo", str(d))  # o comando não sai do computador
        with mock.patch.object(a, "abrir_programa", return_value=None) as abrir:
            codigo, d = self.web.post("/api/sistema/programas/abrir", {"nome": " anki ", "comando": "rm -rf /"})
            self.assertEqual(codigo, 200, d)
            abrir.assert_called_once()
            self.assertEqual(abrir.call_args[0][0]["comando"], "anki --segredo")  # o do arquivo, nunca o do pedido
        with mock.patch.object(a, "abrir_programa", return_value="Não encontrei “anki” no PATH."):
            codigo, d = self.web.post("/api/sistema/programas/abrir", {"nome": "Anki"})
            self.assertEqual(codigo, 400)
        with mock.patch.object(a, "abrir_programa") as abrir:
            for corpo in ({"nome": "rm -rf /"}, {"comando": "ls"}, {"nome": ""}, {"nome": 3}, {}):
                self.assertIn(self.web.post("/api/sistema/programas/abrir", corpo)[0], (400, 404))
            abrir.assert_not_called()

    def test_nao_existe_rota_para_criar_editar_ou_apagar_programas(self):
        rotas_de_programas = sorted((m, c) for (m, c) in a.ROTAS_WEB if "programa" in c)
        self.assertEqual(rotas_de_programas, [("GET", "/api/sistema/programas"), ("POST", "/api/sistema/programas/abrir")])
        antes = a.ler_json(a.PROGRAMAS, [])
        for metodo in ("POST", "PUT", "PATCH", "DELETE", "GET"):
            for caminho in ("/api/sistema/programas", "/api/sistema/programas/criar", "/api/sistema/programas/editar",
                            "/api/sistema/programas/apagar", "/api/sistema/programas/adicionar", "/api/sistema/programas/novo"):
                if (metodo, caminho) in a.ROTAS_WEB:
                    continue
                self.assertIn(self.codigo_cru(metodo, caminho), (404, 501, 405), (metodo, caminho))
        self.assertEqual(a.ler_json(a.PROGRAMAS, []), antes)
        self.assertFalse(any(p["nome"] == "X" for p in a.carregar_programas()))

    def codigo_cru(self, metodo, caminho):
        import urllib.error
        import urllib.request
        pedido = urllib.request.Request(f"http://127.0.0.1:{self.web.porta}{caminho}", data=b'{"nome":"X","comando":"touch x"}',
                                        method=metodo, headers={"X-Token": self.web.token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(pedido) as r:
                return r.status
        except urllib.error.HTTPError as erro:
            erro.close()
            return erro.code

    # ---- registro
    def test_registro_anotar_alternar_apagar(self):
        codigo, d = self.web.post("/api/sistema/registro", {"tipo": "melhoria", "texto": "  mais   contraste "})
        self.assertEqual(codigo, 200)
        self.assertEqual(d["itens"][0]["texto"], "mais contraste")
        ident = d["itens"][0]["id"]
        codigo, d = self.web.post("/api/sistema/registro/alternar", {"id": ident})
        self.assertTrue(d["itens"][0]["feito"])
        self.web.post("/api/sistema/registro", {"texto": "outra"})
        codigo, d = self.web.get("/api/sistema/registro")
        self.assertEqual([i["feito"] for i in d["itens"]], [False, True])  # abertas primeiro
        codigo, d = self.web.post("/api/sistema/registro/apagar", {"id": ident})
        self.assertEqual([i["texto"] for i in d["itens"]], ["outra"])
        self.assertEqual(self.web.post("/api/sistema/registro/apagar", {"id": ident})[0], 404)

    def test_registro_recusa_entradas_ruins(self):
        ruins = [{}, {"texto": ""}, {"texto": "   "}, {"texto": 5}, {"texto": "x" * 501}, {"texto": "ok", "tipo": "xingamento"}]
        for corpo in ruins:
            with self.subTest(corpo=str(corpo)[:40]):
                self.assertEqual(self.web.post("/api/sistema/registro", corpo)[0], 400)
        for rota in ("alternar", "apagar"):
            for corpo in ({}, {"id": "1"}, {"id": True}, {"id": 1.5}):
                self.assertEqual(self.web.post(f"/api/sistema/registro/{rota}", corpo)[0], 400)
        self.assertEqual(self.web.get("/api/sistema/registro")[1]["itens"], [])

    # ---- ajuda e sistema
    def test_ajuda_traz_o_texto_do_app(self):
        codigo, d = self.web.get("/api/sistema/ajuda")
        self.assertEqual(codigo, 200)
        self.assertEqual([x["id"] for x in d["assuntos"]], list(a.textos_de_ajuda()))
        primeira = d["assuntos"][0]["secoes"][0]
        self.assertTrue(primeira["titulo"])
        self.assertTrue(any(s["tabela"] and s["tabela"]["linhas"] for x in d["assuntos"] for s in x["secoes"]))

    def test_sistema_so_leitura_sem_caminhos_do_usuario(self):
        os.makedirs(os.path.join(a.BACKUPS, "2026-12-10"), exist_ok=True)
        os.makedirs(os.path.join(a.BACKUPS, "2026-12-11"), exist_ok=True)
        codigo, d = self.web.get("/api/sistema/sistema")
        self.assertEqual(codigo, 200)
        self.assertEqual(d["backups"]["ultimo"], "2026-12-11")
        self.assertEqual(d["backups"]["dias"][:2], ["2026-12-11", "2026-12-10"])
        self.assertGreater(d["servidor"]["rotas"], 10)
        self.assertNotIn(os.path.expanduser("~"), str(d))
        self.assertNotIn(self.web.token, str(d))
        for metodo, caminho in a.ROTAS_WEB:
            if caminho == "/api/sistema/sistema":
                self.assertEqual(metodo, "GET")

    def test_pedidos_sem_token_sao_recusados(self):
        import urllib.error
        import urllib.request
        for caminho in ("/api/sistema/ajustes", "/api/sistema/programas", "/api/sistema/sistema"):
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(f"http://127.0.0.1:{self.web.porta}{caminho}")
            self.assertEqual(e.exception.code, 401)


if __name__ == "__main__":
    unittest.main()
