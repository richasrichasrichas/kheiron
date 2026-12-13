/* Kheiron web: aba Números da área Jogo (estatísticas, gráficos e insights). Veja web/CONTRATO.md.
   Os gráficos são SVG inline desenhados na largura real do contêiner (texto sempre legível) e têm tabela equivalente. */
(() => {
  'use strict';
  const { el, pedir, ui } = Kheiron;
  const SVGNS = 'http://www.w3.org/2000/svg';

  const no = (tag, atributos, texto) => {
    const n = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(atributos || {})) n.setAttribute(k, v);
    if (texto != null) n.textContent = texto;
    return n;
  };
  const fmt = (v) => (Math.round(v * 100) / 100).toLocaleString('pt-BR');
  const cortar = (t, n) => (t.length > n ? t.slice(0, Math.max(1, n - 1)) + '…' : t);
  const AZUL = 'numeros-g'; // prefixo das classes do desenho

  // ---------- desenho ----------
  function desenhar(g, largura) {
    const pontos = g.pontos;
    const n = pontos.length;
    if (g.tipo === 'horizontal') return horizontal(g, largura);
    const alturaTotal = 220, esq = 40, dir = 10, topo = 12, base = alturaTotal - 30;
    const util = Math.max(40, largura - esq - dir), alto = base - topo;
    const minimo = g.minimo || 0, maximo = g.maximo > minimo ? g.maximo : minimo + 1;
    const y = (v) => base - alto * (Math.min(Math.max(v, minimo), maximo) - minimo) / (maximo - minimo);
    const s = no('svg', { viewBox: `0 0 ${largura} ${alturaTotal}`, width: largura, height: alturaTotal, class: AZUL, focusable: 'false' });
    for (const t of [minimo, (minimo + maximo) / 2, maximo]) {
      s.append(no('line', { x1: esq, x2: esq + util, y1: y(t), y2: y(t), class: `${AZUL}__grade` }));
      s.append(no('text', { x: esq - 6, y: y(t) + 4, 'text-anchor': 'end', class: `${AZUL}__txt` }, fmt(t)));
    }
    const passo = util / n;
    const cada = Math.max(1, Math.ceil(n / Math.max(2, Math.floor(util / 54))));
    const caminho = [];
    pontos.forEach(([rot, v], i) => {
      const x = esq + i * passo + passo / 2;
      if (g.tipo === 'barras' && v > minimo) {
        const topoBarra = y(v);
        s.append(no('rect', { x: esq + i * passo + passo * 0.15, y: topoBarra, width: Math.max(1, passo * 0.7), height: base - topoBarra, rx: 2, class: `${AZUL}__barra` }));
      }
      caminho.push([x, y(v)]);
      if ((n - 1 - i) % cada === 0) s.append(no('text', { x, y: base + 18, 'text-anchor': 'middle', class: `${AZUL}__txt` }, rot));
    });
    if (g.tipo === 'linha') {
      s.append(no('polyline', { points: caminho.map(([x, yy]) => `${x.toFixed(1)},${yy.toFixed(1)}`).join(' '), class: `${AZUL}__linha` }));
      for (const [x, yy] of caminho) s.append(no('circle', { cx: x, cy: yy, r: n > 30 ? 2 : 3.5, class: `${AZUL}__ponto` }));
    }
    s.append(no('line', { x1: esq, x2: esq + util, y1: base, y2: base, class: `${AZUL}__eixo` }));
    return s;
  }

  function horizontal(g, largura) {
    const pontos = g.pontos, passo = 30, topo = 4;
    const maxChars = Math.max(8, Math.min(26, Math.floor(largura * 0.4 / 7.5)));
    const nomes = pontos.map(([r]) => cortar(r, maxChars));
    const esq = Math.min(largura * 0.45, Math.max(...nomes.map((t) => t.length)) * 7.5 + 10);
    const util = Math.max(30, largura - esq - 56);
    const maximo = g.maximo || 1;
    const s = no('svg', { viewBox: `0 0 ${largura} ${topo + passo * pontos.length + 4}`, width: largura, height: topo + passo * pontos.length + 4, class: AZUL, focusable: 'false' });
    pontos.forEach(([, v], i) => {
      const yy = topo + i * passo, w = v > 0 ? Math.max(3, util * Math.min(v, maximo) / maximo) : 0;
      s.append(no('text', { x: esq - 8, y: yy + 19, 'text-anchor': 'end', class: `${AZUL}__txt` }, nomes[i]));
      s.append(no('rect', { x: esq, y: yy + 6, width: util, height: 14, rx: 2, class: `${AZUL}__fundo` }));
      if (w) s.append(no('rect', { x: esq, y: yy + 6, width: w, height: 14, rx: 2, class: `${AZUL}__barra` }));
      s.append(no('text', { x: esq + util + 8, y: yy + 19, class: `${AZUL}__val` }, fmt(v)));
    });
    return s;
  }

  function descricao(g) {
    const p = g.pontos;
    if (!p.length) return `${g.titulo}: sem dados.`;
    const maior = p.reduce((a, b) => (b[1] > a[1] ? b : a));
    const menor = p.reduce((a, b) => (b[1] < a[1] ? b : a));
    const tipo = { horizontal: 'Barras horizontais', barras: 'Barras', linha: 'Linha' }[g.tipo] || 'Gráfico';
    let t = `${tipo}: ${g.titulo}. ${p.length} pontos, de ${p[0][0]} a ${p[p.length - 1][0]}. Maior valor ${fmt(maior[1])} (${maior[0]}), menor ${fmt(menor[1])} (${menor[0]}).`;
    if (g.tipo !== 'horizontal') t += ` Último valor ${fmt(p[p.length - 1][1])}.`;
    return t;
  }

  function grafico(g, aoRedesenhar) {
    const area = el('div', { class: 'numeros-grafico__area' });
    const figura = el('figure', { class: 'numeros-grafico' });
    const titulo = el('figcaption', { class: 'numeros-grafico__titulo', texto: g.titulo });
    const desc = descricao(g);
    const tabela = el('table', { class: 'numeros-tabela' },
      el('caption', { class: 'numeros-so-leitor', texto: g.titulo }),
      el('thead', null, el('tr', null, el('th', { scope: 'col', texto: 'Ponto' }), el('th', { scope: 'col', texto: 'Valor' }))),
      el('tbody', null, g.pontos.map(([r, v]) => el('tr', null, el('th', { scope: 'row', texto: r }), el('td', { texto: fmt(v) })))));
    const detalhes = el('details', { class: 'numeros-grafico__tabela' }, el('summary', { texto: 'Ver como tabela' }), el('div', { class: 'numeros-rolagem' }, tabela));
    figura.append(titulo, area, detalhes);
    let ultima = 0;
    const pintar = (largura) => {
      if (largura < 120 || largura === ultima) return;
      ultima = largura;
      const s = desenhar(g, largura);
      s.setAttribute('role', 'img');
      s.setAttribute('aria-label', desc);
      area.replaceChildren(s);
    };
    aoRedesenhar.push((largura) => pintar(largura));
    return figura;
  }

  // ---------- aba ----------
  async function montar(raiz) {
    const dados = await pedir('/api/numeros');
    if (!dados) return;
    const cats = dados.categorias;
    if (!cats.length) { raiz.append(ui.cartao('Números', ui.vazio('Ainda não há números para mostrar.'))); return; }
    const salva = sessionStorage.getItem('numeros-categoria');
    let atual = cats.find((c) => c.nome === salva) || cats[0];
    const painel = el('div', { class: 'numeros-painel', tabindex: '-1' });
    const lista = el('div', { class: 'numeros-lista', role: 'group', 'aria-label': 'Categorias' });
    const botoes = new Map();
    let redesenhos = [];
    let larguraAtual = 0;

    const resize = new ResizeObserver(() => {
      const l = Math.floor(painel.clientWidth);
      if (l === larguraAtual) return;
      larguraAtual = l;
      for (const f of redesenhos) f(l);
    });

    function mostrar(cat, foco) {
      atual = cat;
      sessionStorage.setItem('numeros-categoria', cat.nome);
      for (const [nome, b] of botoes) b.setAttribute('aria-current', nome === cat.nome ? 'true' : 'false');
      redesenhos = [];
      const filhos = [el('h2', { class: 'h2 numeros-titulo', texto: cat.nome })];
      for (const frase of cat.leituras) filhos.push(el('p', { class: 'numeros-leitura', texto: frase }));
      for (const g of cat.graficos) filhos.push(grafico(g, redesenhos));
      if (cat.numeros.length) {
        filhos.push(el('dl', { class: 'numeros-pares' },
          cat.numeros.map(([r, v]) => el('div', { class: 'numeros-par' }, el('dt', { texto: r }), el('dd', { texto: typeof v === 'number' ? fmt(v) : v })))));
      }
      if (!cat.leituras.length && !cat.graficos.length && !cat.numeros.length) filhos.push(ui.vazio('Nada registrado nesta categoria ainda.'));
      painel.replaceChildren(...filhos);
      const l = Math.floor(painel.clientWidth);
      larguraAtual = l;
      for (const f of redesenhos) f(l);
      if (foco) painel.focus({ preventScroll: true });
    }

    for (const c of cats) {
      const b = el('button', { type: 'button', class: 'numeros-cat', texto: c.nome, onclick: () => mostrar(c, false) });
      botoes.set(c.nome, b);
      lista.append(b);
    }
    // celular: seletor no lugar da lista
    const sel = ui.seletor({ rotulo: 'Categoria', opcoes: cats.map((c) => [c.nome, c.nome]), valor: atual.nome });
    sel.raiz.classList.add('numeros-seletor');
    sel.select.addEventListener('change', () => mostrar(cats.find((c) => c.nome === sel.select.value), false));
    const cartao = el('div', { class: 'numeros' }, el('nav', { class: 'numeros-nav', 'aria-label': 'Categorias de números' }, sel.raiz, lista), painel);
    raiz.append(cartao);
    mostrar(atual, false);
    sel.select.value = atual.nome;
    resize.observe(painel);
    for (const b of botoes.values()) b.addEventListener('click', () => { sel.select.value = b.textContent; });
    return () => resize.disconnect();
  }

  Kheiron.area({ id: 'jogo', abas: [{ id: 'numeros', titulo: 'Números', ordem: 70, montar }] });
})();
