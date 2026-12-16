"""Rota web do Elo geral (aba Elo da área Jogo). Veja web/CONTRATO.md.

Só lê: o painel vem pronto de painel_do_elo (o mesmo que a janela GTK usa), sem recalcular nada aqui.
"""
from datetime import date


def registrar(k, rota):
    def so_a_forma(painel):
        """Devolve o painel sem nada além do que a interface desenha (e sem tipos que o JSON não leva)."""
        if not painel.get("classificado"):
            return {"classificado": False, "texto": painel.get("texto", ""), "regra_da_noite": painel.get("regra_da_noite", ""),
                    "indicadores": []}
        painel = dict(painel)
        painel["percentil"] = round(painel["percentil"], 4)
        painel["indicadores"] = [{"nome": i["nome"], "nota": round(i["nota"], 4), "base": i["base"], "detalhe": i["detalhe"]}
                                 for i in painel["indicadores"]]
        return painel

    @rota("GET", "/api/elo")
    def elo(pedido):
        hoje = pedido.hoje if isinstance(pedido.hoje, date) else date.today()
        return so_a_forma(k.painel_do_elo(hoje)), 200
