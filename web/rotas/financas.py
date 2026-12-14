"""Rotas da área 'financas' da página web (controle financeiro). Veja web/CONTRATO.md.

Dinheiro é sensível: nada daqui vai para log. As regras (valor digitado, lançamento, fixo que se repete, resumo,
apagar e encerrar) são as funções do app, chamadas por `k`; os valores trafegam em centavos e já formatados.
"""
import re
from datetime import date


def registrar(k, rota):
    def mes_de(texto, hoje):
        """'AAAA-MM' -> (ano, mês); sem nada, o mês de hoje."""
        if not texto:
            return hoje.year, hoje.month
        m = re.fullmatch(r"(\d{4})-(\d{2})", texto) if isinstance(texto, str) else None
        if not m or not int(m[1]) or not 1 <= int(m[2]) <= 12:
            raise ValueError("Mês inválido: use 2026-12.")
        return int(m[1]), int(m[2])

    @rota("GET", "/api/financas/mes")
    def mes(pedido):
        ano, numero = mes_de(pedido.consulta.get("m"), pedido.hoje)
        resumo = k.resumo_do_mes(k.carregar_financas(), ano, numero)
        itens = []
        for i in resumo["itens"]:
            valor = i["valor"] if i["tipo"] == "receita" else -i["valor"]
            itens.append({"id": i["id"], "tipo": i["tipo"], "descricao": i.get("descricao", ""),
                          "categoria": i.get("categoria", "Outros"), "quando": i["quando"], "fixo": bool(i.get("fixo")),
                          "texto": k.formatar_reais(valor)})
        return {
            "mes": f"{ano:04d}-{numero:02d}",
            "totais": [{"nome": n, "texto": k.formatar_reais(resumo[c]), "negativo": resumo[c] < 0}
                       for n, c in (("Receitas", "receitas"), ("Despesas", "despesas"), ("Saldo", "saldo"))],
            "categorias": [{"nome": n, "valor": v, "texto": k.formatar_reais(v)} for n, v in resumo["categorias"]],
            "itens": itens,
            "tipos": [{"chave": c, "nome": n, "categorias": list(k.CATEGORIAS_DE_DINHEIRO[c])}
                      for c, n in k.TIPOS_DE_LANCAMENTO.items()],
        }, 200

    @rota("POST", "/api/financas/anotar")
    def anotar(pedido):
        corpo = pedido.corpo
        campos = {n: corpo.get(n, "") for n in ("tipo", "valor", "descricao", "categoria", "dia")}
        if not all(isinstance(v, str) for v in campos.values()):
            return {"erro": "Os campos do lançamento precisam ser texto."}, 400
        try:
            dia = date.fromisoformat(campos["dia"])
        except ValueError:
            return {"erro": "Data inválida: escolha o dia."}, 400
        novo = k.lancamento(campos["tipo"], campos["valor"], campos["descricao"], campos["categoria"], dia,
                            corpo.get("fixo") is True)
        k.salvar_financas(k.carregar_financas() + [novo])
        return {"ok": True, "mes": novo["dia"][:7]}, 200

    @rota("POST", "/api/financas/apagar")
    def apagar(pedido):
        ident = pedido.corpo.get("id")
        itens = k.carregar_financas()
        if not any(i["id"] == ident for i in itens):
            return {"erro": "Esse lançamento não existe mais."}, 404
        k.salvar_financas(k.apagar_lancamento(itens, ident))
        return {"ok": True}, 200

    @rota("POST", "/api/financas/encerrar")
    def encerrar(pedido):
        ident = pedido.corpo.get("id")
        ano, numero = mes_de(pedido.corpo.get("m"), pedido.hoje)
        itens = k.carregar_financas()
        item = next((i for i in k.lancamentos_do_mes(itens, ano, numero) if i["id"] == ident), None)
        if item is None:
            return {"erro": "Esse lançamento não está neste mês."}, 404
        if not item.get("fixo"):
            return {"erro": "Só um lançamento que repete todo mês pode ser encerrado."}, 400
        k.salvar_financas(k.encerrar_lancamento(itens, ident, ano, numero))
        return {"ok": True}, 200
