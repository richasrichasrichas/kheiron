# Contrato da página web do Kheiron

A página é um app de uma tela só (`#/area/aba`). O servidor (`bin/kheiron --web`) é só biblioteca padrão do Python.
Cada **área** é independente: tem **um** arquivo de rotas, **um** de interface e **um** de estilo. Não mexa nos arquivos das outras áreas.

| Área (nav)   | rotas (Python)          | interface (JS)        | estilo (CSS)        |
|--------------|-------------------------|-----------------------|---------------------|
| Hoje         | `web/rotas/hoje.py`     | `web/views/hoje.js`   | `web/css/hoje.css`  |
| Jogo         | `web/rotas/jogo.py`     | `web/views/jogo.js`   | `web/css/jogo.css`  |
| Loja         | `web/rotas/loja.py`     | `web/views/loja.js`   | `web/css/loja.css`  |
| Corpo        | `web/rotas/corpo.py`    | `web/views/corpo.js`  | `web/css/corpo.css` |
| Pessoas      | `web/rotas/pessoas.py`  | `web/views/pessoas.js`| `web/css/pessoas.css`|
| Finanças     | `web/rotas/financas.py` | `web/views/financas.js` | `web/css/financas.css` |
| Estudos      | `web/rotas/estudos.py`  | `web/views/estudos.js`| `web/css/estudos.css`|
| Ajustes      | `web/rotas/sistema.py`  | `web/views/sistema.js`| `web/css/sistema.css`|

Uma área pode ter arquivos extras (`jogo-2`, `corpo-2`, `numeros`) feitos por outras pessoas: `Kheiron.area({ id: 'jogo', abas: [...] })` em qualquer arquivo **junta** as abas à área (use `ordem` na aba para posicionar).
O arquivo de rotas do `corpo-2` é `web/rotas/corpo_2.py`, e assim por diante.

Não edite `web/app.js` (casco), `web/index.html`, `web/app.css` nem `bin/kheiron`. Se precisar de algo deles, **relate** no seu resumo final.
Se uma função do app que você precisa só existe dentro de uma classe GTK, não importe GTK: copie a regra para uma função pura no seu
arquivo de rotas (e anote que é cópia), ou chame as funções puras que ela usa. Nunca altere os dados reais: testes e verificações usam `HOME` temporário.

## Rotas (Python)

```python
# web/rotas/corpo.py
def registrar(k, rota):
    @rota("GET", "/api/corpo/treino")
    def treino(pedido):
        dia = pedido.dia()                      # ?d=AAAA-MM-DD ou hoje; ValueError vira 400
        return {"treinos": k.ler_json(k.TREINO, {})}, 200

    @rota("POST", "/api/corpo/treino")
    def anotar(pedido):
        corpo = pedido.corpo                    # dict do JSON enviado
        if not corpo.get("tipo"):
            return {"erro": "Escolha o tipo."}, 400
        ...
        return {"ok": True}, 200
```
- `k` é o app inteiro (`k.jogo`, `k.carregar()`, `k.salvar()`, `k.ler_json`, `k.gravar_json`, constantes de caminho...). `pedido.consulta` (query),
  `pedido.corpo`, `pedido.hoje` (date) e `pedido.dia()`.
- Retorne sempre `(dict, código HTTP)`. Erro do usuário: `{"erro": "frase em português, curta e útil"}` com 400/404/409. `raise ValueError("msg")` também vira 400.
  Qualquer outra exceção vira 500 com o texto do erro (e o traceback sai no terminal do servidor).
- Prefixo `/api/<area>/...` (hoje: `/api/hoje/...`). Rotas do casco que já existem: `GET /api/dia`, `POST /api/estado|tarefas|apagar`, `GET /api/jogador`, `GET /api/meta`.
- O servidor roda uma rota por vez (trava global): não precisa de trava sua. Leia e grave os arquivos a cada pedido (o app desktop pode ter mexido).
  Para tarefas use `k.carregar()` + `k.salvar(eventos)` (o app aberto recarrega sozinho). Para o resto, as funções `carregar_*`/`salvar_*` do app.
- Reaproveite as regras do jogo (XP, moedas, vínculo, limites diários, validações) chamando as mesmas funções que o app GTK chama. Não reimplemente fórmulas.
- Quando uma ação mexe em XP/moedas, devolva `ganho` (`{xp, moedas, combo, critico}`) e/ou `avisos` (lista de str) no JSON: `Kheiron.mostrarGanho(dados)` mostra.
- Nunca devolva caminhos do disco do usuário, token nem segredos. Valide tipos e tamanhos (o corpo cabe em 64 KB).
- Teste com `testes/web_<area>_test.py` usando `testes/web_ajuda.py` (veja o topo dele). Rode tudo: `python3 -m unittest discover -s testes -p '*_test.py'`.

## Interface (JS)

```js
// web/views/corpo.js
(() => {
  'use strict';
  const { el, ui, pedir, avisar } = Kheiron;
  Kheiron.area({
    id: 'corpo', titulo: 'Corpo', ordem: 4,
    abas: [
      { id: 'treino', titulo: 'Treino', async montar(raiz) {
          const dados = await pedir('/api/corpo/treino');   // null se falhou (o aviso de erro já saiu)
          if (!dados) return;
          raiz.append(ui.cartao('Treinos', ...));
          return () => { /* limpeza opcional: timers, listeners no document */ };
      } },
    ],
  });
})();
```
- **Mantenha** o `id`, `titulo` e `ordem` da área que já está no arquivo. Uma área com uma aba só não mostra a barra de abas.
- `Kheiron.el(tag, props, ...filhos)`: `class`, `texto` (textContent), `valor`, `onclick`..., o resto vira atributo. **Nunca** use `innerHTML` com dado do servidor.
- `Kheiron.api(caminho, corpo?)` → `{ok, status, dados}`; `Kheiron.pedir(caminho, corpo?, msgErro?)` → dados ou `null` (já mostra o erro). `corpo` omitido = GET, objeto = POST JSON.
- `Kheiron.avisar(texto, 'erro'|'ganho'|undefined)`; `Kheiron.mostrarGanho(respostaDoServidor)` (XP, moedas, avisos e atualiza o nível na barra).
- `Kheiron.ui`: `botao(texto,{primario,pequeno,onclick,tipo,desabilitado,aria,classe})`, `cartao(titulo,...filhos)`, `campo({rotulo,tipo,valor,dica,placeholder,min,max,step,maxlength,obrigatorio})`→`{raiz,input}`,
  `seletor({rotulo,opcoes:[[valor,texto]],valor})`→`{raiz,select}`, `caixa({rotulo,marcada,onchange})`→`{raiz,input}`, `barra(valor,max,rotulo,textoAcessivel)`,
  `vazio(texto)`, `pares([[nome,valor]])`, `grade(...cartoes)`, `linha(...botoes)`, `confirmar(texto,pergunta,aoConfirmar)` (botão de dois toques), `abas([{id,titulo,montar}])` (abas dentro de uma aba).
- `Kheiron.datas`: `MESES, DIAS, hoje(), paraIso, deIso, somarDias, somarMeses, mesDe, br`. Datas são sempre `AAAA-MM-DD` local.
- Depois de qualquer ação que muda XP/moedas/nível: `Kheiron.recarregarJogador()` (ou `mostrarGanho`).
- Formulários: `<form class="formulario">`, rótulo visível em cada campo, **exatamente um** botão `primario` por vista, erro do servidor em `avisar(..., 'erro')`.
- Redesenhe só o que mudou depois de uma ação; recarregue os dados do servidor em vez de adivinhar o novo estado.

## Estilo e acessibilidade (taste)

- Tokens em `web/app.css` (`--bg`, `--bg-alt`, `--tinta`, `--muda`, `--acento`, `--ok`, `--aviso`, `--erro`, `--s-1..--s-8`, `--r-sm/md/lg`, `--m-in/out/press`). Use-os; nada de cor solta, nada de violeta, sem emoji, sem gradiente em botão.
- Texto ≥ 16px no corpo, nunca menos de 13px; frases em minúsculas (sentence case); rótulos 13px peso 500.
- Alvos de toque de 44px; um botão preenchido por vista; hover só com ponteiro fino; foco visível sempre; movimento só de `transform`/`opacity` e respeitando `prefers-reduced-motion`.
- Sem rolagem lateral de 390px a 1440px (rolagem interna num contêiner, como tabelas largas, é aceitável com `overflow-x: auto`).
- Gráficos: SVG inline feito com `Kheiron.svg`/`document.createElementNS`, com `role="img"` e `aria-label` descrevendo o dado (e uma tabela ou lista equivalente para leitor de tela). Sem bibliotecas.
- Imagens do jogo: os ícones SVG do app estão em `icones/` mas o servidor só serve `web/`. Se precisar de um ícone, desenhe inline.
- CSS da área só em `web/css/<area>.css`, com classes prefixadas pelo nome da área (`.corpo-...`).

## Como verificar

`python3 testes/web_visual.py --rota '#/corpo/treino' --largura 1280 --saida /tmp/x.png --semear` sobe o servidor com um HOME temporário, abre no Firefox headless
e tira a captura (leia o PNG para olhar). `--js "document.querySelector('button').click()"` roda um script antes da captura; erros de JS aparecem numa faixa vermelha.
Faça capturas em 1280 e 390 de largura. Não há `node`: não dá para rodar o JS fora do navegador, então olhe a captura e a faixa de erros.
