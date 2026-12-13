"""Ajuda para testar as rotas web de uma área (web/rotas/<area>.py) com o servidor de verdade e um HOME temporário.

    from web_ajuda import a, ClienteWeb, unittest
    class TreinoWeb(unittest.TestCase):
        @classmethod
        def setUpClass(cls): cls.web = ClienteWeb()
        @classmethod
        def tearDownClass(cls): cls.web.parar()
        def test_x(self):
            codigo, dados = self.web.post("/api/treino", {"tipo": "corrida", "minutos": 30})
            self.assertEqual(codigo, 200)

Rode todos os testes com:  python3 -m unittest discover -s testes -p '*_test.py'
"""
import json
import os
import sys
import threading
import unittest  # noqa: F401  (reexportado para os testes de área)
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kheiron_test as kt  # noqa: E402  cria o HOME temporário e carrega o app

a = kt.a


class ClienteWeb:
    def __init__(self):
        a.carregar_rotas_da_web()
        self.token = "t" * 24
        self.servidor = a.ServidorWeb(("127.0.0.1", 0), self.token)
        self.porta = self.servidor.server_address[1]
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    def pedir(self, metodo, caminho, corpo=None):
        dados = None if corpo is None else json.dumps(corpo).encode()
        cab = {"X-Token": self.token, "Content-Type": "application/json"}
        pedido = urllib.request.Request(f"http://127.0.0.1:{self.porta}{caminho}", data=dados, method=metodo, headers=cab)
        try:
            with urllib.request.urlopen(pedido) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as erro:
            return erro.code, json.loads(erro.read() or b"{}")

    def get(self, caminho):
        return self.pedir("GET", caminho)

    def post(self, caminho, corpo=None):
        return self.pedir("POST", caminho, corpo if corpo is not None else {})

    def parar(self):
        self.servidor.shutdown()
        self.servidor.server_close()
