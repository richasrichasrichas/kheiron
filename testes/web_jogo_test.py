"""Rotas web da área Jogo, parte 1 (web/rotas/jogo.py): Ficha, Skills e árvore de talentos, Conquistas.
Rodam no servidor de verdade com um HOME temporário (veja web_ajuda.py)."""
import uuid
from datetime import date, datetime

from web_ajuda import a, ClienteWeb, unittest
import kheiron_test as kt


def concluir_quests(skill, quantas, dificuldade="epica"):
    """Quests concluídas hoje numa skill (o servidor usa date.today())."""
    hoje = date.today()
    eventos = a.carregar()
    for n in range(quantas):
        e = {"id": uuid.uuid4().hex, "data": hoje.isoformat(), "titulo": f"{skill} {n}", "tipo": "tarefa", "repete": "",
             "dificuldade": dificuldade, "subeixo": skill}
        a.marcar_estado(e, hoje, "feito")
        a.atualizar_historico(e, hoje, datetime.now())
        eventos.append(e)
    a.salvar(eventos)


class JogoWeb(kt.Base):
    @classmethod
    def setUpClass(cls):
        cls.web = ClienteWeb()

    @classmethod
    def tearDownClass(cls):
        cls.web.parar()

    def raizes(self, skill="programacao"):
        nos = a.arvore(a.carregar_roadmaps(), a.carregar_progresso(), skill)
        return [n for n, pais in nos.items() if not pais], nos

    # ---------------------------------------------------------------- Ficha
    def test_ficha_traz_personagem_radar_chefe_e_semana(self):
        concluir_quests("esportes", 3)
        codigo, f = self.web.get("/api/jogo/ficha")
        self.assertEqual(codigo, 200)
        self.assertEqual(f["nivel"], a.jogo(a.carregar(), date.today())["nivel"])
        self.assertEqual([x["chave"] for x in f["atributos"]], list(a.ATRIBUTOS))
        self.assertGreater(next(x["valor"] for x in f["atributos"] if x["chave"] == "for"), 10)
        self.assertIn(f["semana"]["id"], a.SUBEIXOS)
        self.assertEqual(len(f["bencao"]["opcoes"]), len(a.BENCAOES))
        self.assertEqual(f["conquistas"]["total"], len(a.CONQUISTAS))

    def test_bencao_uma_por_dia(self):
        self.assertEqual(self.web.post("/api/jogo/bencao", {"id": "nada"})[0], 400)
        self.assertEqual(self.web.post("/api/jogo/bencao", {"id": ["foco"]})[0], 400)
        codigo, r = self.web.post("/api/jogo/bencao", {"id": "sorte"})
        self.assertEqual((codigo, r["ficha"]["bencao"]["ativa"]), (200, "sorte"))
        self.assertEqual(a.bencao_do_dia(a.carregar_loja(), date.today()), "sorte")
        codigo, r = self.web.post("/api/jogo/bencao", {"id": "ouro"})
        self.assertEqual(codigo, 409)
        self.assertIn("erro", r)

    # ---------------------------------------------------------------- Skills
    def test_skills_traz_eixos_e_estudos(self):
        concluir_quests("matematica", 2)
        codigo, d = self.web.get("/api/jogo/skills")
        self.assertEqual(codigo, 200)
        ids = [s["id"] for g in d["grupos"] for s in g["skills"]]
        self.assertEqual(sorted(ids), sorted(a.SUBEIXOS))
        mat = next(s for g in d["grupos"] for s in g["skills"] if s["id"] == "matematica")
        self.assertGreater(mat["xp"], 0)
        self.assertEqual(mat["nivel"], a.patente(mat["xp"])[1])
        self.assertEqual({g["tipo"] for g in d["grupos"] if any(s["id"] == "estudos" for s in g["skills"])}, {"estudos"})

    def test_skill_desconhecida_e_recusada(self):
        self.assertEqual(self.web.get("/api/jogo/skill?s=nada")[0], 400)
        self.assertEqual(self.web.get("/api/jogo/skill")[0], 400)
        self.assertEqual(self.web.post("/api/jogo/skill/aprender", {"skill": "nada", "talento": "x"})[0], 400)

    def test_detalhe_da_skill(self):
        codigo, d = self.web.get("/api/jogo/skill?s=programacao")
        self.assertEqual(codigo, 200)
        self.assertEqual(d["contagem"]["total"], len(d["talentos"]))
        self.assertEqual(d["pontos"]["livres"], 0)
        raiz = next(t for t in d["talentos"] if not t["pede"])
        self.assertEqual((raiz["estado"], raiz["etapa"]), ("aberto", "estudar"))
        self.assertTrue(raiz["tarefa"].startswith("Estudar: "))

    # ---------------------------------------------------------------- aprender e esquecer
    def test_aprender_cobra_pontos_como_o_app(self):
        raizes, nos = self.raizes()
        codigo, r = self.web.post("/api/jogo/skill/aprender", {"skill": "programacao", "talento": raizes[0]})
        self.assertEqual(codigo, 409)
        self.assertIn("ponto", r["erro"])
        concluir_quests("programacao", 5)
        nivel = a.jogo(a.carregar(), date.today())["niveis"]["programacao"]
        codigo, r = self.web.post("/api/jogo/skill/aprender", {"skill": "programacao", "talento": raizes[0]})
        self.assertEqual(codigo, 200)
        p = a.carregar_progresso()
        self.assertIn(raizes[0], p["programacao"]["feitos"])
        self.assertEqual(p["programacao"]["pago"][raizes[0]], a.custo_do_talento(nos, raizes[0]))
        self.assertEqual(r["skill"]["pontos"]["livres"], a.pontos_livres(nivel, p, "programacao"))
        self.assertEqual(self.web.post("/api/jogo/skill/aprender", {"skill": "programacao", "talento": raizes[0]})[0], 409)

    def test_aprender_fechado_pede_a_base(self):
        concluir_quests("programacao", 10)
        _, nos = self.raizes()
        fundo = next(n for n, pais in nos.items() if a.falta_aprender(nos, {}, n) and len(a.a_pagar(nos, {}, n)) == 2)
        codigo, r = self.web.post("/api/jogo/skill/aprender", {"skill": "programacao", "talento": fundo})
        self.assertEqual(codigo, 409)
        self.assertIn("base", r["erro"])
        codigo, r = self.web.post("/api/jogo/skill/aprender", {"skill": "programacao", "talento": fundo, "com_a_base": True})
        self.assertEqual(codigo, 200)
        feitos = a.carregar_progresso()["programacao"]["feitos"]
        self.assertTrue(all(n in feitos for n in a.a_pagar(nos, {}, fundo)))

    def test_esquecer_devolve_o_ponto_e_respeita_quem_se_apoia(self):
        concluir_quests("programacao", 10)
        _, nos = self.raizes()
        filho = next(n for n, pais in nos.items() if len(a.a_pagar(nos, {}, n)) == 2)
        base = a.a_pagar(nos, {}, filho)[0]
        self.web.post("/api/jogo/skill/aprender", {"skill": "programacao", "talento": filho, "com_a_base": True})
        codigo, r = self.web.post("/api/jogo/skill/esquecer", {"skill": "programacao", "talento": base})
        self.assertEqual(codigo, 409)
        self.assertIn(filho, r["erro"])
        antes = self.web.get("/api/jogo/skill?s=programacao")[1]["pontos"]["livres"]
        codigo, r = self.web.post("/api/jogo/skill/esquecer", {"skill": "programacao", "talento": filho})
        self.assertEqual(codigo, 200)
        self.assertEqual(r["skill"]["pontos"]["livres"], antes + a.custo_do_talento(nos, filho))
        self.assertEqual(self.web.post("/api/jogo/skill/esquecer", {"skill": "programacao", "talento": filho})[0], 409)
        self.assertEqual(self.web.post("/api/jogo/skill/esquecer", {"skill": "programacao", "talento": "não existe"})[0], 404)
        self.assertEqual(self.web.post("/api/jogo/skill/esquecer", {"skill": "programacao", "talento": 3})[0], 400)

    # ---------------------------------------------------------------- talentos próprios, anotação e link
    def test_talento_proprio_anotacao_e_remocao(self):
        raizes, _ = self.raizes("jogos")
        corpo = {"skill": "jogos", "texto": "  Speedrun   de Celeste ", "pede": raizes[0]}
        codigo, r = self.web.post("/api/jogo/skill/talento", corpo)
        self.assertEqual(codigo, 200)
        meu = next(t for t in r["skill"]["talentos"] if t["nome"] == "Speedrun de Celeste")
        self.assertTrue(meu["meu"])
        self.assertEqual(meu["pede"], [raizes[0]])
        self.assertEqual(self.web.post("/api/jogo/skill/talento", corpo)[0], 409)
        self.assertEqual(self.web.post("/api/jogo/skill/talento", {"skill": "jogos", "texto": "  "})[0], 400)
        self.assertEqual(self.web.post("/api/jogo/skill/talento", {"skill": "jogos", "texto": "x" * 500})[0], 400)
        self.assertEqual(self.web.post("/api/jogo/skill/talento", {"skill": "jogos", "texto": "y", "pede": "não há"})[0], 400)

        self.assertEqual(self.web.post("/api/jogo/skill/nota", {"skill": "jogos", "talento": raizes[0], "texto": "a"})[0], 409)
        codigo, r = self.web.post("/api/jogo/skill/nota", {"skill": "jogos", "talento": "Speedrun de Celeste",
                                                            "texto": "Zerar any% abaixo de 40 min", "leitura": "guia da comunidade"})
        self.assertEqual(codigo, 200)
        nota = a.anotacao_do_talento(a.carregar_roadmaps(), a.carregar_progresso(), "jogos", "Speedrun de Celeste")
        self.assertEqual(nota, {"texto": "Zerar any% abaixo de 40 min", "leitura": "guia da comunidade"})
        self.assertEqual(self.web.post("/api/jogo/skill/nota", {"skill": "jogos", "talento": "Speedrun de Celeste", "texto": 5})[0], 400)

        self.assertEqual(self.web.post("/api/jogo/skill/remover", {"skill": "jogos", "talento": raizes[0]})[0], 409)
        codigo, r = self.web.post("/api/jogo/skill/remover", {"skill": "jogos", "talento": "Speedrun de Celeste"})
        self.assertEqual(codigo, 200)
        self.assertNotIn("Speedrun de Celeste", [t["nome"] for t in r["skill"]["talentos"]])
        self.assertEqual(self.web.post("/api/jogo/skill/remover", {"skill": "jogos", "talento": "Speedrun de Celeste"})[0], 404)

    def test_link(self):
        self.assertEqual(self.web.post("/api/jogo/skill/link", {"skill": "musica", "link": "isso não"})[0], 400)
        codigo, r = self.web.post("/api/jogo/skill/link", {"skill": "musica", "link": "exemplo.com/curso"})
        self.assertEqual((codigo, r["skill"]["link"]), (200, "https://exemplo.com/curso"))
        codigo, r = self.web.post("/api/jogo/skill/link", {"skill": "musica", "link": ""})
        self.assertEqual((codigo, r["skill"]["link"]), (200, ""))

    # ---------------------------------------------------------------- tarefa do talento na agenda
    def test_tarefa_do_talento_vai_para_hoje_e_avanca_ao_concluir(self):
        raizes, nos = self.raizes()
        fechado = next(n for n in nos if a.falta_aprender(nos, {}, n))
        self.assertEqual(self.web.post("/api/jogo/skill/tarefa", {"skill": "programacao", "talento": fechado})[0], 409)
        codigo, r = self.web.post("/api/jogo/skill/tarefa", {"skill": "programacao", "talento": raizes[0]})
        self.assertEqual(codigo, 200)
        hoje = date.today()
        e = next(e for e in a.carregar() if e.get("talento") == raizes[0])
        self.assertEqual((e["data"], e["etapa"], e["subeixo"], e["dificuldade"]), (hoje.isoformat(), "estudar", "programacao", "media"))
        self.assertEqual(self.web.post("/api/jogo/skill/tarefa", {"skill": "programacao", "talento": raizes[0]})[0], 409)
        codigo, _ = self.web.post("/api/estado", {"id": e["id"], "dia": hoje.isoformat(), "estado": "feito"})
        self.assertEqual(codigo, 200)
        talento = next(t for t in self.web.get("/api/jogo/skill?s=programacao")[1]["talentos"] if t["nome"] == raizes[0])
        self.assertEqual((talento["estado"], talento["etapa"]), ("estudando", "praticar"))

    # ---------------------------------------------------------------- conquistas
    def test_conquistas_e_titulo(self):
        concluir_quests("esportes", 1, "facil")
        codigo, c = self.web.get("/api/jogo/conquistas")
        self.assertEqual(codigo, 200)
        self.assertEqual(sum(cat["total"] for cat in c["categorias"]), len(a.CONQUISTAS))
        primeira = next(i for cat in c["categorias"] for i in cat["itens"] if i["nome"] == "Primeiro traço")
        self.assertTrue(primeira["tem"])
        self.assertTrue(all(not x["nome"] and not x["fala"] for x in c["bestiario"]["chefes"] if not x["visto"]))
        self.assertEqual(self.web.post("/api/jogo/titulo", {"nome": "Inventada"})[0], 400)
        self.assertEqual(self.web.post("/api/jogo/titulo", {"nome": "Milhar"})[0], 409)
        codigo, r = self.web.post("/api/jogo/titulo", {"nome": "Primeiro traço"})
        self.assertEqual((codigo, r["conquistas"]["usando"]), (200, "Primeiro traço"))
        self.assertIn("É Perigoso Ir Só", r["conquistas"]["titulo"])
        codigo, r = self.web.post("/api/jogo/titulo", {"nome": "Primeiro traço"})
        self.assertEqual((codigo, r["conquistas"]["usando"]), (200, ""))


if __name__ == "__main__":
    unittest.main()
