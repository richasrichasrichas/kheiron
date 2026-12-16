#!/usr/bin/env python3
"""Testes das rotas web da área Estudos (HOME temporário, servidor de verdade)."""
import os
import shutil
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from web_ajuda import a, ClienteWeb, unittest  # noqa: E402
import kheiron_test as kt  # noqa: E402

HOJE = date.today()


class EstudosWeb(unittest.TestCase):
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

    def erro(self, caminho, corpo, codigo=400):
        c, d = self.web.post(caminho, corpo)
        self.assertEqual(c, codigo, d)
        self.assertIn("erro", d)
        return d["erro"]

    def disc(self, d, nome):
        return next(x for x in d["disciplinas"] if x["nome"] == nome)

    def test_estado_vazio_traz_frentes_do_ciclo(self):
        c, d = self.web.get("/api/estudos")
        self.assertEqual(c, 200)
        self.assertEqual(len(d["plano"]), 7)
        self.assertIsNone(d["cronometro"])
        self.assertTrue(d["frentes"])
        self.assertEqual({x["nome"] for x in d["disciplinas"]}, set(d["frentes"]))

    def test_plano_bloco_remover_e_validacao(self):
        d = self.ok("/api/estudos/plano/bloco", {"dia_semana": 0, "frente": "Topografia", "inicio": "08:00", "minutos": 50})
        self.assertEqual(d["plano"][0]["blocos"][0]["frente"], "Topografia")
        self.erro("/api/estudos/plano/bloco", {"dia_semana": 9, "frente": "X", "inicio": "08:00", "minutos": 50})
        self.erro("/api/estudos/plano/bloco", {"dia_semana": 0, "frente": "X", "inicio": "25:00", "minutos": 50})
        self.erro("/api/estudos/plano/bloco", {"dia_semana": "a", "frente": "X", "inicio": "08:00", "minutos": 50})
        self.erro("/api/estudos/plano/bloco", {"dia_semana": 0, "frente": ["X"], "inicio": "08:00", "minutos": 50})
        self.erro("/api/estudos/plano/bloco", {"dia_semana": 0, "frente": "X" * 500, "inicio": "08:00", "minutos": 50})
        self.erro("/api/estudos/plano/bloco", {"dia_semana": True, "frente": "X", "inicio": "08:00", "minutos": 50})
        self.erro("/api/estudos/plano/remover", {"dia_semana": 0, "posicao": 5}, 404)
        d = self.ok("/api/estudos/plano/remover", {"dia_semana": 0, "posicao": 0})
        self.assertEqual(d["plano"][0]["blocos"], [])

    def test_preencher_pelo_ciclo_e_gerar_tarefas_idempotente(self):
        d = self.ok("/api/estudos/plano/preencher", {})
        self.assertGreater(d["postos"], 0)
        antes = sum(len(x["blocos"]) for x in d["plano"])
        d = self.ok("/api/estudos/plano/preencher", {})
        self.assertEqual(d["postos"], 0)
        self.assertEqual(sum(len(x["blocos"]) for x in d["plano"]), antes)
        self.erro("/api/estudos/plano/preencher", {"inicio": "99:99"})
        self.ok("/api/estudos/plano/bloco", {"dia_semana": 6, "frente": "Topografia", "inicio": "09:00", "minutos": 30})
        n1 = self.ok("/api/estudos/plano/gerar")["criadas"]
        n2 = self.ok("/api/estudos/plano/gerar")["criadas"]
        self.assertGreaterEqual(n1, 1)
        self.assertEqual(n2, 0)
        self.assertTrue(any(e["titulo"] == "Topografia: bloco de estudo" for e in a.carregar()))

    def test_topicos_ciclo_de_vida(self):
        d = self.ok("/api/estudos/topico", {"disciplina": "Topografia", "nome": "Poligonal"})
        t = self.disc(d, "Topografia")["topicos"][0]
        self.erro("/api/estudos/topico", {"disciplina": "Topografia", "nome": "poligonal"}, 409)
        self.erro("/api/estudos/topico", {"disciplina": "Topografia", "nome": 5})
        self.erro("/api/estudos/topico", {"disciplina": "Topografia", "nome": " "})
        self.erro("/api/estudos/topico", {"disciplina": "Topografia", "nome": "x" * 300})
        self.ok("/api/estudos/topico", {"disciplina": "Topografia", "nome": "Nivelamento"})
        d = self.ok("/api/estudos/topico/mover", {"disciplina": "Topografia", "id": t["id"], "passo": 1})
        self.assertEqual(self.disc(d, "Topografia")["topicos"][1]["nome"], "Poligonal")
        d = self.ok("/api/estudos/topico/renomear", {"disciplina": "Topografia", "id": t["id"], "nome": "Poligonais"})
        self.assertEqual(self.disc(d, "Topografia")["topicos"][1]["nome"], "Poligonais")
        self.erro("/api/estudos/topico/renomear", {"disciplina": "Topografia", "id": 999, "nome": "Z"}, 404)
        self.erro("/api/estudos/topico/renomear", {"disciplina": "Topografia", "id": "abc", "nome": "Z"})
        d = self.ok("/api/estudos/topico/estado", {"disciplina": "Topografia", "id": t["id"], "acao": "estudar"})
        t2 = next(x for x in self.disc(d, "Topografia")["topicos"] if x["id"] == t["id"])
        self.assertEqual(t2["proxima"], (HOJE + timedelta(days=1)).isoformat())
        d = self.ok("/api/estudos/topico/estado", {"disciplina": "Topografia", "id": t["id"], "acao": "revisar"})
        t2 = next(x for x in self.disc(d, "Topografia")["topicos"] if x["id"] == t["id"])
        self.assertEqual(t2["revisoes"], 1)
        d = self.ok("/api/estudos/topico/estado", {"disciplina": "Topografia", "id": t["id"], "acao": "desfazer"})
        t2 = next(x for x in self.disc(d, "Topografia")["topicos"] if x["id"] == t["id"])
        self.assertEqual(t2["revisoes"], 0)
        self.erro("/api/estudos/topico/estado", {"disciplina": "Topografia", "id": t["id"], "acao": "voar"})
        d = self.ok("/api/estudos/topico/apagar", {"disciplina": "Topografia", "id": t["id"]})
        self.assertEqual(len(self.disc(d, "Topografia")["topicos"]), 1)
        self.erro("/api/estudos/topico/apagar", {"disciplina": "Topografia", "id": t["id"]}, 404)

    def test_avaliacoes_media_e_falta(self):
        dia = (HOJE + timedelta(days=3)).isoformat()
        d = self.ok("/api/estudos/avaliacao", {"disciplina": "Topografia", "tipo": "prova", "titulo": "P1", "data": dia, "peso": "2", "nota_max": "10"})
        self.assertEqual(d["alertas"] and len(d["alertas"]), 1)
        av = self.disc(d, "Topografia")["avaliacoes"][0]
        self.assertIn("alta", self.disc(d, "Topografia")["media"]["texto"])
        d = self.ok("/api/estudos/avaliacao/editar", {"disciplina": "Topografia", "id": av["id"], "nota": "6,5"})
        m = self.disc(d, "Topografia")["media"]
        self.assertAlmostEqual(m["media"], 6.5)
        d = self.ok("/api/estudos/avaliacao/editar", {"disciplina": "Topografia", "id": av["id"], "nota": ""})
        self.assertIsNone(self.disc(d, "Topografia")["avaliacoes"][0]["nota"])
        self.erro("/api/estudos/avaliacao/editar", {"disciplina": "Topografia", "id": av["id"], "nota": 50})
        self.erro("/api/estudos/avaliacao/editar", {"disciplina": "Topografia", "id": 999, "nota": 5}, 404)
        self.erro("/api/estudos/avaliacao/editar", {"disciplina": "Topografia", "id": av["id"], "nota": "abc"})
        self.erro("/api/estudos/avaliacao/editar", {"disciplina": "Topografia", "id": av["id"]})
        self.erro("/api/estudos/avaliacao", {"disciplina": "Topografia", "tipo": "festa", "titulo": "P", "data": dia})
        self.erro("/api/estudos/avaliacao", {"disciplina": "Topografia", "tipo": "prova", "titulo": "P", "data": "31/12"})
        self.erro("/api/estudos/avaliacao", {"disciplina": "Topografia", "tipo": "prova", "titulo": "P", "data": dia, "peso": "x"})
        self.erro("/api/estudos/avaliacao", {"disciplina": ["T"], "tipo": "prova", "titulo": "P", "data": dia})
        d = self.ok("/api/estudos/avaliacao/apagar", {"disciplina": "Topografia", "id": av["id"]})
        self.assertEqual(self.disc(d, "Topografia")["avaliacoes"], [])
        self.erro("/api/estudos/avaliacao/apagar", {"disciplina": "Topografia", "id": av["id"]}, 404)

    def test_revisoes_vencidas_e_tarefas(self):
        d = a.carregar_estudos()
        t = a.adicionar_topico(d, "Topografia", "Poligonal")
        t["estudado_em"], t["proxima"] = (HOJE - timedelta(days=4)).isoformat(), (HOJE - timedelta(days=2)).isoformat()
        a.gravar_estudos(d)
        c, e = self.web.get("/api/estudos")
        self.assertEqual([r["nome"] for r in e["revisoes"]], ["Poligonal"])
        self.assertEqual(e["revisoes"][0]["atraso"], 2)
        self.assertEqual(self.ok("/api/estudos/revisoes/tarefas")["criadas"], 1)
        self.assertEqual(self.ok("/api/estudos/revisoes/tarefas")["criadas"], 0)
        self.assertTrue(any(x["titulo"] == "Topografia: revisar Poligonal" for x in a.carregar()))

    def test_concluir_e_desmarcar_tarefa_de_revisao_pela_web_avanca_e_desfaz(self):
        d = a.carregar_estudos()
        t = a.adicionar_topico(d, "Topografia", "Poligonal")
        t["estudado_em"], t["proxima"] = (HOJE - timedelta(days=4)).isoformat(), (HOJE - timedelta(days=2)).isoformat()
        a.gravar_estudos(d)
        self.ok("/api/estudos/revisoes/tarefas")
        ident = next(x["id"] for x in a.carregar() if x["titulo"] == "Topografia: revisar Poligonal")
        self.ok("/api/estado", {"id": ident, "estado": "feito", "dia": HOJE.isoformat()})
        self.assertEqual(a.carregar_estudos()["disciplinas"]["Topografia"]["topicos"][0]["revisoes"], 1)
        self.ok("/api/estado", {"id": ident, "estado": "feito", "dia": HOJE.isoformat()})  # desmarca
        self.assertEqual(a.carregar_estudos()["disciplinas"]["Topografia"]["topicos"][0]["revisoes"], 0)

    def test_cronometro(self):
        self.erro("/api/estudos/sessao/parar", {}, 409)
        self.erro("/api/estudos/sessao/iniciar", {"frente": ""})
        self.erro("/api/estudos/sessao/iniciar", {"frente": "Topografia", "topico": "x"})
        d = self.ok("/api/estudos/sessao/iniciar", {"frente": "Topografia"})
        self.assertEqual(d["cronometro"]["fase"]["fase"], "foco")
        self.erro("/api/estudos/sessao/iniciar", {"frente": "Topografia"}, 400)
        d = self.ok("/api/estudos/sessao/parar")  # menos de 1 minuto: descartada
        self.assertIsNone(d["cronometro"])
        self.assertIsNone(d["sessao"])
        self.assertEqual(d["sessoes"], [])

    def test_sessao_gravada_e_semana(self):
        d = a.carregar_estudos()
        a.iniciar_cronometro(d, "Topografia", a.datetime.now() - timedelta(minutes=30))
        a.gravar_estudos(d)
        self.ok("/api/estudos/plano/bloco", {"dia_semana": 0, "frente": "Topografia", "inicio": "08:00", "minutos": 60})
        d = self.ok("/api/estudos/sessao/parar")
        self.assertEqual(d["sessao"]["minutos"], 30)
        self.assertEqual(d["semana"][0]["feito"], 30)
        self.assertEqual(d["semana"][0]["planejado"], 60)

    def test_config(self):
        d = self.ok("/api/estudos/config", {"media_alvo": "6,5", "foco": 40, "pausa": "10"})
        self.assertEqual(d["config"], {"media_alvo": 6.5, "foco": 40, "pausa": 10})
        self.erro("/api/estudos/config", {"media_alvo": 11})
        self.erro("/api/estudos/config", {"foco": 0})
        self.erro("/api/estudos/config", {"foco": "abc"})
        self.erro("/api/estudos/config", {"pausa": [5]})

    def test_arquivo_corrompido_nao_quebra(self):
        os.makedirs(os.path.dirname(a.ESTUDOS_JSON), exist_ok=True)
        open(a.ESTUDOS_JSON, "w").write("{lixo")
        c, d = self.web.get("/api/estudos")
        self.assertEqual(c, 200)


if __name__ == "__main__":
    unittest.main()
