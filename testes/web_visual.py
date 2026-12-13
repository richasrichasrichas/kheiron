#!/usr/bin/env python3
"""Ferramenta de desenvolvimento da página web: sobe o servidor do Kheiron com dados de teste (HOME temporário, nunca os seus),
abre uma rota no Firefox headless e tira uma captura depois que a página carregou e depois de um script opcional.
Erros de JavaScript aparecem numa faixa vermelha no topo da captura.

  python3 testes/web_visual.py --rota '#/hoje' --largura 1280 --saida /tmp/hoje.png
  python3 testes/web_visual.py --rota '#/corpo/treino' --js "document.querySelector('button.btn--primary').click()" --esperar 2

--semear     cria algumas tarefas e conclui uma, para a captura não sair vazia
--home DIR   reaproveita um HOME de teste anterior (os dados ficam lá)
"""
import argparse
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from datetime import date

ERROS_DE_JS = []

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INJETADO = """
<style>#__erros{position:fixed;top:0;left:0;right:0;z-index:99999;background:#7a1f1f;color:#fff;font:12px/1.4 monospace;padding:6px;white-space:pre-wrap;display:none}</style>
<div id="__erros"></div>
<script>
function __erro(t){var e=document.getElementById('__erros');e.style.display='block';e.textContent+=t+'\\n';try{fetch('/__erro?m='+encodeURIComponent(t));}catch(x){}}
window.addEventListener('error',function(ev){__erro('ERRO: '+ev.message+' ('+(ev.filename||'').split('/').pop()+':'+ev.lineno+')');});
window.addEventListener('unhandledrejection',function(ev){__erro('PROMESSA: '+(ev.reason&&ev.reason.message||ev.reason));});
var __c=console.error;console.error=function(){__erro('console.error: '+[].slice.call(arguments).join(' '));__c.apply(console,arguments);};
setTimeout(function(){try{%(js)s}catch(e){__erro('JS do teste: '+e.message);}},%(atraso)d);
</script>
<img src="/__lento?s=%(espera)s" width="1" height="1" alt="">
"""


def servidor_proxy(porta_destino, token, js, atraso, espera):
    class Proxy(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def _passar(self, metodo):
            if self.path.startswith("/__erro"):
                ERROS_DE_JS.append(urllib.parse.unquote(self.path.split("m=", 1)[-1]))
                self.send_response(204)
                self.end_headers()
                return
            if self.path.startswith("/__lento"):
                time.sleep(float(self.path.split("s=")[1]))
                self.send_response(200)
                self.send_header("Content-Type", "image/gif")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            tamanho = int(self.headers.get("Content-Length", "0"))
            corpo = self.rfile.read(tamanho) if tamanho else None
            pedido = urllib.request.Request(f"http://127.0.0.1:{porta_destino}{self.path}", data=corpo, method=metodo,
                                            headers={"X-Token": token, "Content-Type": self.headers.get("Content-Type", "application/json")})
            try:
                resposta = urllib.request.urlopen(pedido)
            except urllib.error.HTTPError as erro:
                resposta = erro
            dados = resposta.read()
            tipo = resposta.headers.get("Content-Type", "")
            if self.path.split("?")[0] == "/" and "text/html" in tipo:
                dados = dados.replace(b"</body>", (INJETADO % {"js": js, "atraso": atraso, "espera": espera}).encode() + b"</body>")
            self.send_response(resposta.status if hasattr(resposta, "status") else resposta.code)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(dados)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(dados)

        def do_GET(self):
            self._passar("GET")

        def do_POST(self):
            self._passar("POST")

    return http.server.ThreadingHTTPServer(("127.0.0.1", 0), Proxy)


def semear(porta, token):
    def post(caminho, corpo):
        pedido = urllib.request.Request(f"http://127.0.0.1:{porta}{caminho}", data=json.dumps(corpo).encode(), method="POST",
                                        headers={"X-Token": token, "Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(pedido))
    hoje = date.today().isoformat()
    for texto in ("revisar cálculo !media #matematica", "comprar pão", "estudar topografia !dificil", "14:30 dentista"):
        post("/api/tarefas", {"dia": hoje, "texto": texto})
    pedido = urllib.request.Request(f"http://127.0.0.1:{porta}/api/dia?d={hoje}", headers={"X-Token": token})
    primeira = json.load(urllib.request.urlopen(pedido))["tarefas"][0]["id"]
    post("/api/estado", {"id": primeira, "dia": hoje, "estado": "feito"})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rota", default="#/hoje")
    ap.add_argument("--largura", type=int, default=1280)
    ap.add_argument("--altura", type=int, default=900)
    ap.add_argument("--saida", default="web.png")
    ap.add_argument("--js", default="", help="código JS rodado depois que a página carrega")
    ap.add_argument("--esperar", type=float, default=2.5, help="segundos até a captura (a página tem de terminar de carregar e o --js de agir)")
    ap.add_argument("--atraso-js", type=int, default=1000, help="ms depois do carregamento para rodar o --js")
    ap.add_argument("--semear", action="store_true")
    ap.add_argument("--home", default="")
    args = ap.parse_args()

    home = args.home or tempfile.mkdtemp(prefix="kheiron-web-teste-")
    os.makedirs(home, exist_ok=True)
    ambiente = {**os.environ, "HOME": home}
    import socket
    with socket.socket() as livre:  # o sistema escolhe uma porta livre: capturas em paralelo não colidem
        livre.bind(("127.0.0.1", 0))
        porta_k = livre.getsockname()[1]
    servidor = subprocess.Popen([sys.executable, os.path.join(RAIZ, "bin", "kheiron"), "--web", "--porta", str(porta_k)],
                                env=ambiente, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        linha = servidor.stdout.readline()
        token = linha.strip().split("t=")[-1]
        if not token:
            raise SystemExit("servidor não subiu: " + servidor.stderr.read())
        if args.semear:
            semear(porta_k, token)
        proxy = servidor_proxy(porta_k, token, args.js.replace("</", "<\\/"), args.atraso_js, args.esperar)
        threading.Thread(target=proxy.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{proxy.server_address[1]}/{args.rota}"
        perfil = os.path.join(home, "firefox")
        os.makedirs(perfil, exist_ok=True)
        saida = os.path.abspath(args.saida)
        subprocess.run(["firefox", "--headless", "--no-remote", "--profile", perfil, "--screenshot", saida,
                        f"--window-size={args.largura},{args.altura}", url], capture_output=True, timeout=120, env=ambiente)
        print(saida if os.path.exists(saida) else "captura não gerada")
        print("ERROS DE JS:", "; ".join(ERROS_DE_JS) if ERROS_DE_JS else "nenhum")
        print("HOME de teste:", home)
    finally:
        servidor.terminate()
        stderr = servidor.stderr.read() if servidor.poll() is not None else ""
        if stderr.strip():
            print("--- stderr do servidor ---\n" + stderr[-2000:])


if __name__ == "__main__":
    main()
