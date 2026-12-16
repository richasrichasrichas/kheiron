"""Testes das rotas da área Hoje da página web (web/rotas/hoje.py), com o servidor de verdade e HOME temporário."""
import os
import shutil
from datetime import date, datetime, timedelta

from web_ajuda import a, ClienteWeb, unittest
from kheiron_test import CASA

HOJE = date.today()


def iso(n=0):
    return (HOJE + timedelta(days=n)).isoformat()


class HojeWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = ClienteWeb()

    @classmethod
    def tearDownClass(cls):
        cls.web.parar()

    def setUp(self):
        shutil.rmtree(os.path.join(CASA, ".local"), ignore_errors=True)
        a.ARRANCADA["ate"] = a.ARRANCADA["foco_web"] = None

    def tarefa(self, texto, dia=0, **extra):
        e = {"id": a.uuid.uuid4().hex, "data": iso(dia), "hora": "", "tipo": "tarefa", "titulo": texto, "prioridade": False,
             "repete": "", "dificuldade": "facil", **extra}
        eventos = a.carregar()
        eventos.append(e)
        a.salvar(eventos)
        return e["id"]

    def achar(self, ident):
        return next((e for e in a.carregar() if e["id"] == ident), None)

    def test_lista_do_dia_vem_por_impacto_e_prazo(self):
        self.tarefa("leve")
        self.tarefa("forte", prioridade=True, dificuldade="epica")
        _, r = self.web.get(f"/api/dia?d={iso()}")
        self.assertEqual([t["titulo"] for t in r["tarefas"]], ["forte", "leve"])

    def test_lista_com_atrasada_da_frente(self):
        self.tarefa("PROJ: etapa", dia=-3)
        self.tarefa("leve")
        self.tarefa("forte", prioridade=True)
        _, r = self.web.get(f"/api/dia?d={iso()}")
        self.assertEqual([t["titulo"] for t in r["tarefas"]], ["PROJ: etapa", "forte", "leve"])

    # ---------- extras ----------
    def test_extras_traz_pendencias_proximos_e_listas(self):
        velha = self.tarefa("atrasada", -3)
        self.tarefa("futura", 4)
        self.tarefa("rotina de todo dia", 0, repete="dia")
        cod, d = self.web.get("/api/hoje/extras")
        self.assertEqual(cod, 200)
        self.assertEqual([p["id"] for p in d["pendencias"]], [velha])
        self.assertTrue(d["pendencias"][0]["atrasada"])
        self.assertEqual([p["titulo"] for p in d["proximos"]], ["futura"])  # a rotina não entra
        self.assertIn(["programacao", "Programação"], d["skills"])
        self.assertEqual(d["repeticoes"][0], ["nao", "uma vez"])
        self.assertFalse(d["foco"]["ativo"])
        self.assertIn("titulo", d["atividade"])

    def test_extras_data_ruim(self):
        self.assertEqual(self.web.get("/api/hoje/extras?d=ontem")[0], 400)

    def test_lembrete_de_evento_com_aviso(self):
        a.salvar([a.evento_rapido("Festa", HOJE + timedelta(days=2), "19:00", "formal", ["Ana"], "", 3)])
        _, d = self.web.get("/api/hoje/extras")
        self.assertEqual(len(d["lembretes"]), 1)
        self.assertIn("Festa", d["lembretes"][0])

    # ---------- nova, editar ----------
    def test_nova_com_skill_e_repeticao(self):
        cod, _ = self.web.post("/api/hoje/nova", {"dia": iso(), "texto": "treinar !media", "skill": "musica", "repete": "semana"})
        self.assertEqual(cod, 200)
        e = a.carregar()[0]
        self.assertEqual((e["titulo"], e["dificuldade"], e["subeixo"], e["repete"]), ("treinar", "media", "musica", "semana"))

    def test_nova_com_comando_registra_e_conclui(self):
        cod, d = self.web.post("/api/hoje/nova", {"dia": iso(), "texto": "/agua 3"})
        self.assertEqual((cod, d["recado"][:9]), (200, "Água: 3 d"))
        self.assertEqual(a.carregar(), [])  # comando não vira tarefa
        self.web.post("/api/hoje/nova", {"dia": iso(), "texto": "entregar relatório"})
        cod, d = self.web.post("/api/hoje/nova", {"dia": iso(), "texto": "/feito relatorio"})
        self.assertEqual(cod, 200)
        self.assertEqual(a.estado(a.carregar()[0], date.today()), "feito")
        self.assertEqual(self.web.post("/api/hoje/nova", {"dia": iso(), "texto": "/feito nada disso"})[0], 400)

    def test_nova_recusas(self):
        for corpo in ({"texto": "   "}, {"texto": "x", "skill": "naoexiste"}, {"texto": "x", "repete": "quinzena"},
                      {"texto": "!media"}, {"texto": "x", "dia": "amanhã"}):
            self.assertEqual(self.web.post("/api/hoje/nova", corpo)[0], 400, corpo)
        self.assertEqual(a.carregar(), [])

    def test_ler_e_editar_com_a_sintaxe_do_campo(self):
        ident = self.tarefa("estudar", 0, dificuldade="dificil", subeixo="estudos", prioridade=True)
        cod, d = self.web.get(f"/api/hoje/editar?id={ident}")
        self.assertEqual((cod, d["texto"], d["skill"], d["repete"]), (200, "* estudar !dificil", "estudos", "nao"))
        cod, _ = self.web.post("/api/hoje/editar", {"id": ident, "texto": "14:30 dentista", "skill": "saude", "repete": "mes"})
        self.assertEqual(cod, 200)
        e = self.achar(ident)
        self.assertEqual((e["titulo"], e["hora"], e["tipo"], e["subeixo"], e["repete"]), ("dentista", "14:30", "evento", "saude", "mes"))
        self.assertNotIn("dificuldade", e)

    def test_editar_auto_nao_adivinha_skill(self):
        ident = self.tarefa("x", 0, subeixo="estudos")
        self.web.post("/api/hoje/editar", {"id": ident, "texto": "estudar python", "skill": "auto"})
        self.assertNotIn("subeixo", self.achar(ident))

    def test_editar_recusas(self):
        ident = self.tarefa("x")
        self.assertEqual(self.web.post("/api/hoje/editar", {"id": "nao", "texto": "y"})[0], 404)
        self.assertEqual(self.web.post("/api/hoje/editar", {"id": ident, "texto": " "})[0], 400)
        self.assertEqual(self.web.post("/api/hoje/editar", {"id": ident, "texto": "y", "skill": "?"})[0], 400)
        self.assertEqual(self.web.get("/api/hoje/editar?id=nao")[0], 404)
        self.assertEqual(self.achar(ident)["titulo"], "x")

    # ---------- dificuldade ----------
    def test_ciclar_dificuldade_e_tirar_da_rotina(self):
        ident = self.tarefa("x", 0, rotina=True)
        ordem = []
        for _ in range(5):
            cod, d = self.web.post("/api/hoje/dificuldade", {"id": ident, "dia": iso()})
            self.assertEqual(cod, 200)
            ordem.append(d["dificuldade"])
        self.assertEqual(ordem, ["media", "dificil", "epica", "facil", "media"])
        self.assertNotIn("rotina", self.achar(ident))

    def test_dificuldade_recusas(self):
        nota = self.tarefa("nota", 0, tipo="nota")
        self.assertEqual(self.web.post("/api/hoje/dificuldade", {"id": nota, "dia": iso()})[0], 409)
        self.assertEqual(self.web.post("/api/hoje/dificuldade", {"id": "nao", "dia": iso()})[0], 404)
        outro_dia = self.tarefa("amanhã", 1)
        self.assertEqual(self.web.post("/api/hoje/dificuldade", {"id": outro_dia, "dia": iso()})[0], 404)

    # ---------- migrar ----------
    def test_migrar_pendentes_leva_tudo_para_hoje(self):
        velha = self.tarefa("velha", -2)
        self.tarefa("outra", -5)
        self.tarefa("feita", -1, estados={iso(-1): "feito"})
        cod, d = self.web.post("/api/hoje/migrar-pendentes")
        self.assertEqual((cod, d["migradas"]), (200, 2))
        self.assertEqual(self.achar(velha)["estados"][iso(-2)], "migrado")
        self.assertEqual(sorted(e["titulo"] for e in a.do_dia(a.carregar(), HOJE)), ["outra", "velha"])
        self.assertEqual(self.web.post("/api/hoje/migrar-pendentes")[1]["migradas"], 0)

    # ---------- gerador e atividade ----------
    def test_gerador_lista_e_aceita_por_indice(self):
        cod, d = self.web.get("/api/hoje/gerador?rolagem=0")
        self.assertEqual(cod, 200)
        self.assertTrue(d["sugestoes"])
        primeira = d["sugestoes"][0]
        self.assertEqual(self.web.get("/api/hoje/gerador?rolagem=0")[1], d)  # a mesma rolagem repete
        cod, r = self.web.post("/api/hoje/gerador/aceitar", {"dia": iso(), "rolagem": 0, "indice": 0})
        self.assertEqual(cod, 200)
        e = a.carregar()[0]
        self.assertEqual((e["titulo"], e["dificuldade"]), (primeira["titulo"], primeira["dificuldade"]))
        self.assertTrue(e.get("subeixo"))

    def test_gerador_sortear_outras_muda_e_dia_passado_vira_hoje(self):
        a0 = self.web.get("/api/hoje/gerador?rolagem=0")[1]
        a1 = self.web.get("/api/hoje/gerador?rolagem=1")[1]
        self.assertNotEqual(a0["sugestoes"], a1["sugestoes"])
        self.assertEqual(self.web.get(f"/api/hoje/gerador?d={iso(-4)}")[1]["dia"], iso())

    def test_gerador_recusas(self):
        self.assertEqual(self.web.post("/api/hoje/gerador/aceitar", {"rolagem": 0, "indice": 99})[0], 404)
        self.assertEqual(self.web.post("/api/hoje/gerador/aceitar", {"rolagem": 0, "indice": "0"})[0], 404)
        self.assertEqual(self.web.post("/api/hoje/gerador/aceitar", {"rolagem": "x", "indice": 0})[0], 400)
        self.assertEqual(self.web.get("/api/hoje/gerador?rolagem=-3")[0], 400)
        self.assertEqual(a.carregar(), [])

    def test_atividade_do_dia_anota_uma_vez(self):
        cod, _ = self.web.post("/api/hoje/atividade/aceitar")
        self.assertEqual(cod, 200)
        self.assertEqual(a.carregar()[0]["titulo"], a.atividade_do_dia(HOJE)["titulo"])
        self.assertTrue(self.web.get("/api/hoje/extras")[1]["atividade"]["ja_esta"])
        self.assertEqual(self.web.post("/api/hoje/atividade/aceitar")[0], 409)
        self.assertEqual(len(a.carregar()), 1)

    # ---------- foco ----------
    def test_foco_so_conclui_depois_de_cinco_minutos(self):
        self.assertEqual(self.web.post("/api/hoje/foco/concluir")[0], 409)  # nada em andamento
        cod, d = self.web.post("/api/hoje/foco/iniciar", {"nome": "estudar"})
        self.assertEqual((cod, d["resta"]), (200, 300))
        ex = self.web.get("/api/hoje/extras")[1]["foco"]
        self.assertTrue(ex["ativo"])
        self.assertLessEqual(ex["resta"], 300)
        self.assertEqual(self.web.post("/api/hoje/foco/concluir")[0], 409)  # cedo demais
        self.assertIsNone(a.ARRANCADA["ate"])
        a.ARRANCADA["foco_web"]["inicio"] = datetime.now() - timedelta(seconds=301)
        cod, d = self.web.post("/api/hoje/foco/concluir")
        self.assertEqual(cod, 200)
        self.assertIn("arrancou", d["avisos"][0])
        self.assertGreater(a.ARRANCADA["ate"], datetime.now())
        self.assertFalse(self.web.get("/api/hoje/extras")[1]["foco"]["ativo"])
        self.assertTrue(self.web.get("/api/hoje/extras")[1]["foco"]["embalo"])

    def test_foco_dar_embalo_no_combo(self):
        ident = self.tarefa("x", 0, dificuldade="media")
        self.web.post("/api/hoje/foco/iniciar")
        a.ARRANCADA["foco_web"]["inicio"] = datetime.now() - timedelta(seconds=400)
        self.web.post("/api/hoje/foco/concluir")
        cod, d = self.web.post("/api/estado", {"id": ident, "dia": iso(), "estado": "feito"})
        self.assertEqual(cod, 200)
        self.assertGreater(d["ganho"]["combo"], 1)
        self.assertIsNone(a.ARRANCADA["ate"])  # o embalo se gasta numa conclusão

    def test_foco_parar(self):
        self.web.post("/api/hoje/foco/iniciar")
        self.web.post("/api/hoje/foco/parar")
        self.assertFalse(self.web.get("/api/hoje/extras")[1]["foco"]["ativo"])
        self.assertEqual(self.web.post("/api/hoje/foco/concluir")[0], 409)

    # ---------- evento rápido ----------
    def test_evento_rapido_completo(self):
        cod, d = self.web.post("/api/hoje/evento", {"titulo": "Confraternização", "data": iso(10), "hora": "19h", "ocasiao": "social",
                                                    "pessoas": ["Ana"], "outras": "Bia, ana; Caio", "repete": "ano", "avisar": 3})
        self.assertEqual(cod, 200)
        e = self.achar(d["id"])
        self.assertEqual((e["titulo"], e["data"], e["hora"], e["tipo"], e["repete"], e["avisar"], e["ocasiao"]),
                         ("Confraternização", iso(10), "19:00", "evento", "ano", 3, "social"))
        self.assertEqual(e["pessoas"], ["Ana", "Bia", "Caio"])
        self.assertIn("Bia", d["avisos"][0])  # ainda não estão em Pessoas

    def test_evento_rapido_recusas(self):
        base = {"titulo": "x", "data": iso(1)}
        ruins = [{**base, "titulo": " "}, {**base, "data": ""}, {**base, "data": "31/12"}, {**base, "hora": "25:00"},
                 {**base, "ocasiao": "pijama"}, {**base, "avisar": 5}, {**base, "avisar": True}, {**base, "repete": "dia"},
                 {**base, "pessoas": "Ana"}]
        for corpo in ruins:
            self.assertEqual(self.web.post("/api/hoje/evento", corpo)[0], 400, corpo)
        self.assertEqual(a.carregar(), [])

    # ---------- planejar ----------
    def test_ver_planejamento_mostra_limites_e_propostas(self):
        cod, d = self.web.get("/api/hoje/planejar")
        self.assertEqual(cod, 200)
        self.assertEqual(d["limites"], {"planejado": a.LIMITE_PLANEJADO, "importantes": a.LIMITE_PLANEJADO_IMPORTANTES})
        self.assertEqual(d["humores"], list(a.HUMORES))
        self.assertEqual([c for c, _ in d["categorias"]], ["importante", "relevante", "rotina"])
        self.assertTrue(any(p[0] == a.atividade_do_dia(HOJE)["titulo"] for p in d["propostas"]))
        self.assertIsNone(d["feito"])

    def test_planejar_grava_agenda_e_diario(self):
        itens = [["escrever relatório", "importante"], ["ler", "relevante"], ["tomar remédio", "rotina"]]
        cod, d = self.web.post("/api/hoje/planejar", {"humor": 4, "intencao": "  foco  ", "itens": itens})
        self.assertEqual((cod, d["criadas"]), (200, 3))
        por_titulo = {e["titulo"]: e for e in a.carregar()}
        self.assertEqual(por_titulo["escrever relatório"]["dificuldade"], "dificil")
        self.assertEqual(por_titulo["ler"]["dificuldade"], "media")
        self.assertTrue(por_titulo["tomar remédio"]["rotina"])
        self.assertEqual(por_titulo["ler"]["planejado"], iso())
        manha = a.carregar_diario()["manha"][iso()]
        self.assertEqual((manha["humor"], manha["intencao"]), (4, "foco"))
        self.assertEqual(self.web.get("/api/hoje/planejar")[1]["feito"]["humor"], 4)

    def test_planejar_limites_viram_avisos(self):
        itens = [[f"importante {n}", "importante"] for n in range(3)] + [[f"relevante {n}", "relevante"] for n in range(4)]
        cod, d = self.web.post("/api/hoje/planejar", {"humor": 3, "intencao": "", "itens": itens})
        self.assertEqual(cod, 200)
        eventos = a.carregar()
        self.assertEqual(sum(e.get("dificuldade") == "dificil" for e in eventos), a.LIMITE_PLANEJADO_IMPORTANTES)
        self.assertEqual(sum(1 for e in eventos if not e.get("rotina")), a.LIMITE_PLANEJADO)
        self.assertEqual(len(d["avisos"]), 3)  # 1 importante virou relevante e 2 viraram rotina

    def test_planejar_nao_duplica_titulo_do_dia(self):
        self.tarefa("ler")
        cod, d = self.web.post("/api/hoje/planejar", {"humor": 3, "itens": [["ler", "relevante"]]})
        self.assertEqual((cod, d["criadas"]), (200, 0))
        self.assertIn("já está na agenda", d["avisos"][0])

    def test_planejar_recusas(self):
        ruins = [{"humor": 0, "itens": []}, {"humor": 6, "itens": []}, {"humor": "3", "itens": []}, {"humor": True, "itens": []},
                 {"humor": 3, "itens": "ler"}, {"humor": 3, "itens": [["ler", "urgente"]]}, {"humor": 3, "itens": [["ler"]]},
                 {"humor": 3, "itens": [["x", "rotina"]] * 31}]
        for corpo in ruins:
            self.assertEqual(self.web.post("/api/hoje/planejar", corpo)[0], 400, corpo)
        self.assertEqual(a.carregar(), [])
        self.assertNotIn("manha", a.carregar_diario())

    def test_ideias_do_planejamento(self):
        cod, d = self.web.post("/api/hoje/ideias", {"rolagem": 0, "itens": []})
        self.assertEqual(cod, 200)
        self.assertTrue(d["ideias"])
        self.assertIn(d["ideias"][0]["categoria"], ("importante", "relevante", "rotina"))
        titulo = d["ideias"][0]["titulo"]
        d2 = self.web.post("/api/hoje/ideias", {"rolagem": 0, "itens": [[titulo, "rotina"]]})[1]
        self.assertNotIn(titulo, [i["titulo"] for i in d2["ideias"]])  # o que já está no plano não volta
        self.assertEqual(self.web.post("/api/hoje/ideias", {"rolagem": 5000})[0], 400)

    # ---------- balanço ----------
    def test_ver_balanco(self):
        self.tarefa("feita", 0, estados={iso(): "feito"})
        cod, d = self.web.get("/api/hoje/balanco")
        self.assertEqual((cod, d["feitas"]), (200, 1))
        self.assertEqual(d["limites"], {"retroativo": a.LIMITE_RETROATIVO, "importante": a.LIMITE_IMPORTANTE})
        self.assertEqual(d["selo"], "")
        self.assertFalse(d["planejou"])

    def test_balanco_lanca_esquecidos_com_xp_e_historico(self):
        cod, d = self.web.post("/api/hoje/balanco", {"humor": 5, "como_foi": " bom ",
                                                     "itens": [["li um capítulo", "importante"], ["lavei louça", "rotina"]]})
        self.assertEqual((cod, d["criadas"]), (200, 2))
        self.assertEqual(d["ganho"]["xp"], a.DIFICULDADES["dificil"][2])
        quest = next(e for e in a.carregar() if e["titulo"] == "li um capítulo")
        self.assertEqual((quest["dificuldade"], quest["estados"][iso()], quest["retro"]), ("dificil", "feito", iso()))
        self.assertEqual(next(e for e in a.carregar() if e["titulo"] == "lavei louça")["tipo"], "nota")
        self.assertIn(quest["id"], [r["id"] for r in a.carregar_historico()])
        self.assertEqual(a.carregar_diario()[iso()]["como_foi"], "bom")
        self.assertEqual(self.web.get("/api/hoje/balanco")[1]["feito"]["humor"], 5)

    def test_balanco_limites_viram_avisos(self):
        itens = [["a", "importante"], ["b", "importante"], ["c", "relevante"], ["d", "relevante"]]
        cod, d = self.web.post("/api/hoje/balanco", {"humor": 3, "como_foi": "", "itens": itens})
        self.assertEqual(cod, 200)
        feitos = [e for e in a.carregar() if e.get("tipo") == "tarefa"]
        self.assertEqual(len(feitos), a.LIMITE_RETROATIVO)
        self.assertEqual(sum(e["dificuldade"] == "dificil" for e in feitos), a.LIMITE_IMPORTANTE)
        texto = " ".join(d["avisos"])  # b virou relevante; d ficou só nota (e pode haver avisos de nível)
        self.assertIn("só 1 importante por dia", texto)
        self.assertIn("ficou só como nota", texto)

    def test_balanco_nao_conta_duas_vezes_o_que_ja_foi_feito(self):
        self.tarefa("ler", 0, estados={iso(): "feito"})
        _, d = self.web.post("/api/hoje/balanco", {"humor": 3, "itens": [["Ler", "relevante"]]})
        self.assertEqual(d["criadas"], 0)
        self.assertIsNone(d["ganho"])
        self.assertIn("já estava feito", d["avisos"][0])

    def test_balanco_mostra_selo_do_plano(self):
        self.web.post("/api/hoje/planejar", {"humor": 3, "itens": [["ler", "relevante"]]})
        ident = next(e["id"] for e in a.carregar() if e["titulo"] == "ler")
        self.web.post("/api/estado", {"id": ident, "dia": iso(), "estado": "feito"})
        self.assertEqual(self.web.get("/api/hoje/balanco")[1]["selo"], "seguiu")
        _, d = self.web.post("/api/hoje/balanco", {"humor": 4, "itens": []})
        self.assertEqual(d["selo"], "seguiu")

    def test_balanco_recusas(self):
        for corpo in ({"humor": 9, "itens": []}, {"itens": []}, {"humor": 3, "itens": [["x", "nada"]]}, {"humor": 3, "itens": {}}):
            self.assertEqual(self.web.post("/api/hoje/balanco", corpo)[0], 400, corpo)
        self.assertNotIn(iso(), a.carregar_diario())

    def test_adiar_e_dispensar(self):
        self.assertEqual(self.web.post("/api/hoje/adiar", {"tipo": "planejar", "acao": "adiar"})[0], 200)
        self.assertIn("_adiado_manha", a.carregar_diario())
        self.assertEqual(self.web.post("/api/hoje/adiar", {"tipo": "balanco", "acao": "dispensar"})[0], 200)
        self.assertEqual(a.carregar_diario()["_dispensado"], iso())
        for corpo in ({"tipo": "x", "acao": "adiar"}, {"tipo": "balanco", "acao": "sumir"}, {}):
            self.assertEqual(self.web.post("/api/hoje/adiar", corpo)[0], 400)

    # ---------- semana ----------
    def test_semana_conta_feitas_e_selos(self):
        self.web.post("/api/hoje/planejar", {"humor": 2, "itens": [["ler", "relevante"]]})
        self.tarefa("outra", 0)
        ident = next(e["id"] for e in a.carregar() if e["titulo"] == "ler")
        self.web.post("/api/estado", {"id": ident, "dia": iso(), "estado": "feito"})
        cod, d = self.web.get("/api/hoje/semana")
        self.assertEqual(cod, 200)
        self.assertEqual(len(d["dias"]), 7)
        self.assertEqual(date.fromisoformat(d["inicio"]).weekday(), 0)
        hoje = next(x for x in d["dias"] if x["hoje"])
        self.assertEqual((hoje["feitas"], hoje["total"], hoje["selo"], hoje["humor"], hoje["planejou"]), (1, 2, "seguiu", 2, True))
        self.assertEqual((d["feitas"], d["total"]), (1, 2))
        self.assertEqual(self.web.get(f"/api/hoje/semana?d={d['proxima']}")[1]["inicio"], d["proxima"])
        self.assertEqual(self.web.get("/api/hoje/semana?d=zzz")[0], 400)

    # ---------- acesso ----------
    def test_rotas_exigem_token(self):
        import urllib.request
        import urllib.error
        for metodo, caminho in (("GET", "/api/hoje/extras"), ("POST", "/api/hoje/nova")):
            pedido = urllib.request.Request(f"http://127.0.0.1:{self.web.porta}{caminho}", method=metodo,
                                            data=b"{}" if metodo == "POST" else None, headers={"Content-Type": "application/json"})
            with self.assertRaises(urllib.error.HTTPError) as erro:
                urllib.request.urlopen(pedido)
            self.assertEqual(erro.exception.code, 401)


if __name__ == "__main__":
    unittest.main()
