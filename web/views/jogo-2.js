/* Kheiron web: abas extras da área Jogo (jogo-2): Equipamento, Expedição e Companheiros. Veja web/CONTRATO.md.
   As regras ficam no servidor (web/rotas/jogo_2.py chama as funções do app); aqui só se desenha o estado que ele devolve. */
(() => {
  'use strict';
  const { el, ui, pedir, mostrarGanho } = Kheiron;
  const NS = 'http://www.w3.org/2000/svg';

  /* ---------- SVG ---------- */
  function no(tag, atributos) {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(atributos || {})) if (v != null) n.setAttribute(k, v);
    return n;
  }
  function tela(caixa, rotulo, classe) {
    const s = no('svg', { viewBox: caixa, class: classe, focusable: 'false' });
    if (rotulo) { s.setAttribute('role', 'img'); s.setAttribute('aria-label', rotulo); } else s.setAttribute('aria-hidden', 'true');
    return s;
  }

  // um desenho de traço por espaço do boneco (24×24)
  const GLIFOS = {
    arma: 'M6 18L17 7l1.5-1.5M8.5 12.5l3 3M4.5 19.5l2-2',
    escudo: 'M12 4l7 3v5c0 4-3 7-7 8-4-1-7-4-7-8V7z',
    cabeca: 'M5 16a7 7 0 0 1 14 0v3H5zM9.5 16v3M12 6V4',
    corpo: 'M8 5L4 8l2 4 2-1v9h8v-9l2 1 2-4-4-3-1.5 2h-5z',
    luvas: 'M8 20v-7L6 10V6.5h2V10h1V5h2v5h1V5h2v5h1V7h2v6l-2 3v4z',
    pernas: 'M8 4h8l-1 16h-2.5L12 10l-.5 10H9z',
    pes: 'M8 4h5v9l6 3v3H6v-3l2-1.5z',
    capa: 'M8 4h8l3 16H5zM12 4v5',
    cinto: 'M4 10h16v4H4zM10 9h4v6h-4z',
    brincos: 'M8 6v5M16 6v5M6 14a2 2 0 1 0 4 0a2 2 0 1 0-4 0M14 14a2 2 0 1 0 4 0a2 2 0 1 0-4 0',
    amuleto: 'M6 4l6 8 6-8M12 12l3 3.5-3 4-3-4z',
    bracelete: 'M5 12a7 4 0 1 0 14 0a7 4 0 1 0-14 0',
    anel: 'M7 15a5 5 0 1 0 10 0a5 5 0 1 0-10 0M10 7.5l2-3 2 3-2 2z',
  };

  function desenhoDaPeca(espaco, cor, apagado) {
    const s = tela('0 0 24 24', null, 'jogo2-glifo' + (apagado ? ' jogo2-glifo--vazio' : ''));
    if (cor) s.style.setProperty('--jogo2-cor', cor);
    s.append(no('rect', { x: 1, y: 1, width: 22, height: 22, rx: 4, class: 'jogo2-glifo__moldura' }),
      no('path', { d: GLIFOS[espaco] || GLIFOS.anel, class: 'jogo2-glifo__traco' }));
    return s;
  }

  // o sigilo do elemento, como o _sigilo do app (centro em 0,0, raio r)
  function sigilo(elemento, r, cor) {
    const g = no('g', { class: 'jogo2-sigilo' });
    const estrela = (pontas, fora, dentro, giro) => Array.from({ length: pontas * 2 }, (_, k) => {
      const a = k * Math.PI / pontas + giro; const rr = k % 2 ? dentro : fora;
      return `${(rr * Math.cos(a)).toFixed(1)},${(rr * Math.sin(a)).toFixed(1)}`;
    }).join(' ');
    const gota = `M0 ${-r * 1.2}C${r * 0.4} ${-r * 0.4} ${r * 0.85} 0 ${r * 0.7} ${r * 0.5}C${r * 0.5} ${r * 1.1} ${-r * 0.5} ${r * 1.1} ${-r * 0.7} ${r * 0.5}C${-r * 0.85} 0 ${-r * 0.4} ${-r * 0.4} 0 ${-r * 1.2}Z`;
    const formas = {
      fogo: ['path', { d: `M0 ${-r * 1.2}C${r * 0.2} ${-r * 0.5} ${r * 0.9} ${-r * 0.2} ${r * 0.7} ${r * 0.5}C${r * 0.5} ${r * 1.1} ${-r * 0.5} ${r * 1.1} ${-r * 0.7} ${r * 0.5}C${-r * 0.9} ${-r * 0.1} ${-r * 0.2} ${-r * 0.4} 0 ${-r * 1.2}Z` }],
      agua: ['path', { d: gota }],
      raio: ['polygon', { points: [[0.2, -1.2], [-0.7, 0.1], [-0.05, 0.1], [-0.3, 1.2], [0.7, -0.2], [0.05, -0.2]].map(([a, b]) => `${a * r},${b * r}`).join(' ') }],
      luz: ['polygon', { points: estrela(4, r * 1.1, r * 0.45, 0) }],
      chip: ['rect', { x: -r * 0.7, y: -r * 0.7, width: r * 1.4, height: r * 1.4, rx: r * 0.15 }],
      estelar: ['polygon', { points: estrela(4, r * 1.25, r * 0.38, -Math.PI / 2) }],
    };
    if (elemento === 'gelo') {
      for (let k = 0; k < 3; k++) {
        const a = k * Math.PI / 3;
        g.append(no('line', { x1: -r * Math.cos(a), y1: -r * Math.sin(a), x2: r * Math.cos(a), y2: r * Math.sin(a), stroke: cor, 'stroke-width': 2.4, 'stroke-linecap': 'round' }));
      }
    } else if (elemento === 'vento') {
      const pts = Array.from({ length: 30 }, (_, k) => { const a = k / 29 * 3.5 * Math.PI; const rr = r * (0.15 + 0.85 * k / 29); return `${(rr * Math.cos(a)).toFixed(1)},${(rr * Math.sin(a)).toFixed(1)}`; });
      g.append(no('polyline', { points: pts.join(' '), fill: 'none', stroke: cor, 'stroke-width': 2.4, 'stroke-linecap': 'round' }));
    } else {
      const [tag, d] = formas[elemento] || formas.estelar;
      g.append(no(tag, { ...d, fill: cor, class: 'jogo2-contorno-fino' }));
    }
    return g;
  }

  const DESCRICAO_DA_FORMA = { gato: 'uma gatinha', slime: 'um slime em forma de gota', guia: 'uma fadinha guia com asas', raposa: 'uma raposa',
    bangboo: 'um robozinho de orelhas compridas', dragao: 'um dragãozinho de chifres', espectro: 'um espectro flutuante', cervo: 'um cervo de galhadas', humano: 'uma pessoa' };

  // O companheiro em formas simples: corpo na cor dele, olhos grandes e o sigilo do elemento por cima.
  function desenhoDoPet(p, classe) {
    const forma = p.forma;
    const quem = forma === 'humano' ? (p.humano && p.humano.genero === 'husbando' ? 'um rapaz' : 'uma moça') : DESCRICAO_DA_FORMA[forma] || 'um bichinho';
    const rotulo = `${p.nome}: ${quem}, elemento ${p.elemento_nome}${p.liberado ? '' : ', ainda bloqueado'}.`;
    const s = tela('0 0 100 100', rotulo, 'jogo2-pet ' + (classe || '') + (p.liberado ? '' : ' jogo2-pet--bloqueado'));
    const corpo = p.cor_corpo; const cor = p.cor_elemento;
    const sobe = p.flutua ? -4 : 0;
    const g = no('g', { transform: `translate(0 ${sobe})` });
    s.append(no('ellipse', { cx: 50, cy: 92, rx: 24, ry: 4, class: 'jogo2-pet__sombra' }), g);
    const contorno = { class: 'jogo2-contorno' };
    const ponta = (pts) => no('polygon', { points: pts, fill: corpo, ...contorno });
    if (forma === 'raposa') g.append(no('path', { d: 'M70 76C90 74 92 52 80 48C84 62 76 68 66 70Z', fill: corpo, ...contorno }));
    if (forma === 'dragao' || forma === 'guia') {
      const asa = forma === 'dragao' ? corpo : cor;
      g.append(no('path', { d: 'M28 60C12 50 10 38 16 34C20 44 26 48 32 52Z', fill: asa, ...contorno, opacity: forma === 'guia' ? 0.7 : 1 }),
        no('path', { d: 'M72 60C88 50 90 38 84 34C80 44 74 48 68 52Z', fill: asa, ...contorno, opacity: forma === 'guia' ? 0.7 : 1 }));
    }
    if (forma === 'humano') {
      const h = p.humano || {};
      g.append(no('path', { d: 'M30 92C30 74 38 66 50 66C62 66 70 74 70 92Z', fill: h.roupa || cor, ...contorno }),
        no('path', { d: 'M44 66L50 74L56 66', fill: 'none', stroke: h.detalhe || cor, 'stroke-width': 3 }),
        no('circle', { cx: 50, cy: 46, r: 20, fill: corpo, ...contorno }),
        no('path', { d: 'M29 46C28 28 40 22 50 22C60 22 72 28 71 46C66 36 58 32 50 33C42 32 34 36 29 46Z', fill: h.cabelo || cor, ...contorno }));
      if (h.genero === 'waifu') g.append(no('path', { d: 'M30 44C28 56 30 64 34 70L36 50ZM70 44C72 56 70 64 66 70L64 50Z', fill: h.cabelo || cor, ...contorno }));
    } else if (forma === 'slime') {
      g.append(no('path', { d: 'M50 26C62 42 78 54 78 70C78 84 66 90 50 90C34 90 22 84 22 70C22 54 38 42 50 26Z', fill: corpo, ...contorno }));
    } else if (forma === 'espectro') {
      g.append(no('path', { d: 'M26 62C26 40 38 30 50 30C62 30 74 40 74 62V88L66 82L58 88L50 82L42 88L34 82L26 88Z', fill: corpo, ...contorno }));
    } else if (forma === 'bangboo') {
      g.append(no('rect', { x: 34, y: 18, width: 8, height: 22, rx: 4, fill: corpo, ...contorno }),
        no('rect', { x: 58, y: 18, width: 8, height: 22, rx: 4, fill: corpo, ...contorno }),
        no('rect', { x: 26, y: 36, width: 48, height: 50, rx: 16, fill: corpo, ...contorno }),
        no('rect', { x: 32, y: 44, width: 36, height: 24, rx: 8, class: 'jogo2-pet__tela' }));
    } else {
      if (forma === 'gato') g.append(ponta('30,46 34,24 46,38'), ponta('70,46 66,24 54,38'));
      if (forma === 'raposa') g.append(ponta('28,48 30,18 46,36'), ponta('72,48 70,18 54,36'));
      if (forma === 'dragao') g.append(no('path', { d: 'M36 36L30 20L42 32ZM64 36L70 20L58 32Z', fill: cor, ...contorno }));
      if (forma === 'cervo') g.append(no('path', { d: 'M38 34L30 16M33 24L24 22M62 34L70 16M67 24L76 22', fill: 'none', stroke: cor, 'stroke-width': 3, 'stroke-linecap': 'round' }));
      g.append(no('ellipse', { cx: 50, cy: 62, rx: 27, ry: 25, fill: corpo, ...contorno }));
    }
    // rosto: olhos grandes com brilho
    const olhoY = forma === 'humano' ? 50 : forma === 'bangboo' ? 56 : 60;
    const olho = (forma === 'humano' && p.humano) ? p.cor_elemento : null;
    for (const x of [41, 59]) {
      g.append(no('ellipse', { cx: x, cy: olhoY, rx: 4, ry: 5.5, class: forma === 'bangboo' ? 'jogo2-pet__olho-tela' : 'jogo2-pet__olho', fill: olho }),
        no('circle', { cx: x + 1.4, cy: olhoY - 2, r: 1.5, class: 'jogo2-pet__brilho' }));
    }
    if (forma !== 'bangboo') g.append(no('path', { d: `M46 ${olhoY + 9}Q50 ${olhoY + 12} 54 ${olhoY + 9}`, fill: 'none', class: 'jogo2-pet__boca' }));
    const topo = no('g', { transform: `translate(${forma === 'humano' ? 82 : 80} 16)` });
    topo.append(sigilo(p.elemento, 7, cor));
    s.append(topo);
    return s;
  }

  /* ---------- pedaços comuns ---------- */
  const estiloCor = (cor) => `--jogo2-cor: ${cor}`;

  function lista(itens, classe) { return el('ul', { class: 'jogo2-lista ' + (classe || '') }, itens); }

  // A bolsa: dois espaços que valem uma vez por expedição; com `comLoja`, também os suprimentos à venda.
  function cartaoDaBolsa(bolsa, aoMudar, comLoja) {
    const acao = async (caminho, corpo) => {
      const r = await pedir(caminho, corpo);
      if (r) { mostrarGanho(r); aoMudar(); }
    };
    const espacos = bolsa.espacos.map((e) => {
      if (e.vazio) return el('li', { class: 'jogo2-bolsa__espaco jogo2-bolsa__espaco--vazio' }, el('span', { class: 'jogo2-nome', texto: `Espaço ${e.n + 1}: vazio` }));
      return el('li', { class: 'jogo2-bolsa__espaco' },
        el('div', null, el('p', { class: 'jogo2-nome', texto: e.nome + (e.usado ? ' (usado)' : '') }),
          el('p', { class: 'jogo2-detalhe', texto: e.usado ? 'Volta na próxima expedição.' : e.efeito })),
        e.usado ? null : ui.linha(
          ui.botao('Usar', { pequeno: true, aria: `Usar ${e.nome}`, onclick: () => acao('/api/jogo/bolsa/usar', { espaco: e.n }) }),
          ui.botao(`Devolver (+◈ ${e.preco})`, { pequeno: true, aria: `Devolver ${e.nome} e receber ${e.preco} moedas`, onclick: () => acao('/api/jogo/bolsa/devolver', { espaco: e.n }) })));
    });
    const filhos = [el('p', { class: 'meta', texto: 'Um uso de cada por expedição. O que não foi usado continua com você depois da morte.' }), lista(espacos, 'jogo2-bolsa')];
    if (comLoja) {
      filhos.push(el('h3', { class: 'jogo2-h3', texto: 'Suprimentos à venda' }),
        lista(bolsa.suprimentos.map((s) => el('li', { class: 'jogo2-linha' },
          el('div', null, el('p', { class: 'jogo2-nome', texto: s.nome }), el('p', { class: 'jogo2-detalhe', texto: s.efeito })),
          ui.botao(`◈ ${s.preco}`, { pequeno: true, desabilitado: !s.pode, aria: `Comprar ${s.nome} por ${s.preco} moedas`, onclick: () => acao('/api/jogo/bolsa/abastecer', { item: s.id }) })))),
        el('p', { class: 'dica', texto: bolsa.livres ? `${bolsa.livres} espaço(s) livre(s) na bolsa.` : 'A bolsa está cheia: use ou devolva um item para comprar outro.' }));
    }
    return ui.cartao('Bolsa', ...filhos);
  }

  /* ================= Equipamento ================= */
  function montarEquipamento(raiz) {
    let estado = null; let selecionada = null;

    async function carregar(dados) {
      estado = dados || await pedir('/api/jogo/equipamento');
      if (!estado) return;
      desenhar();
    }

    function todasAsPecas() {
      const vestidas = estado.espacos.filter((e) => e.peca).map((e) => e.peca);
      return [...estado.mochila, ...vestidas.filter((v) => !estado.mochila.some((m) => m.id === v.id))];
    }

    function ficha(p) {
      if (!p) return ui.cartao('Peça', ui.vazio('Escolha uma peça no boneco ou na mochila para ver o que ela faz.'));
      let acao;
      if (p.preso) acao = el('p', { class: 'jogo2-alerta', texto: 'Preso: uma peça amaldiçoada ocupa esse lugar até você morrer.' });
      else if (p.vestida && p.maldita) acao = el('p', { class: 'jogo2-alerta', texto: 'Amaldiçoada: não sai até você morrer.' });
      else if (p.maldita) acao = ui.confirmar('Vestir amaldiçoada', 'Não há volta até morrer. Vestir?', () => vestir(p, true));
      else acao = ui.botao(p.vestida ? 'Tirar' : 'Vestir', { primario: true, onclick: () => vestir(p) });
      const hab = p.habilidades.length ? [el('h3', { class: 'jogo2-h3', texto: 'Habilidades' }),
        lista(p.habilidades.map((h) => el('li', null, el('span', { class: 'jogo2-tecla', texto: h.tecla }), ' ', el('strong', { texto: h.nome }), ` · ${h.custo} de energia. ${h.texto}`)))] : [];
      return ui.cartao('Peça',
        el('div', { class: 'jogo2-ficha', style: estiloCor(p.cor) },
          desenhoDaPeca(p.espaco, p.cor),
          el('div', null,
            el('p', { class: 'jogo2-ficha__nome', texto: p.nome }),
            el('p', { class: 'jogo2-detalhe', texto: `${p.raridade_nome} · ${p.tier} · ${p.detalhes}${p.armadura ? ' · armadura ' + p.armadura : ''}` }))),
        lista(p.efeitos.map((t) => el('li', { texto: t })), 'jogo2-efeitos'),
        ...hab,
        el('p', { class: 'meta', texto: `Venda: ${p.venda}.${p.vestida ? ' Vestida agora.' : ''}` }),
        acao);
    }

    async function vestir(p, confirmar) {
      const r = await pedir('/api/jogo/equipamento/vestir', confirmar ? { id: p.id, confirmar: true } : { id: p.id });
      if (!r) return;
      mostrarGanho(r);
      selecionada = p.id;
      carregar(r);
    }

    function botaoDaPeca(p, legenda, classe) {
      const ativo = selecionada === p.id;
      return el('button', { type: 'button', class: 'jogo2-casa ' + (classe || '') + (p.vestida ? ' jogo2-casa--vestida' : ''), style: estiloCor(p.cor),
        'aria-pressed': String(ativo), 'aria-label': `${legenda}: ${p.nome}, ${p.raridade_nome}, ${p.tier}${p.vestida ? ', vestida' : ''}${p.maldita ? ', amaldiçoada' : ''}${p.preso ? ', presa' : ''}. Ver detalhes`,
        onclick: () => { selecionada = p.id; desenhar(); raiz.querySelector('.jogo2-coluna-ficha h2').focus?.(); } },
      desenhoDaPeca(p.espaco, p.cor),
      el('span', { class: 'jogo2-casa__nome', texto: p.nome, 'aria-hidden': 'true' }),
      el('span', { class: 'jogo2-casa__rodape', texto: p.vestida && classe !== 'jogo2-casa--slot' ? 'vestida' : p.preso ? 'presa' : legenda, 'aria-hidden': 'true' }));
    }

    function desenhar() {
      const pecas = todasAsPecas();
      if (selecionada === null) selecionada = (estado.espacos.find((e) => e.peca) || { peca: estado.mochila[0] || {} }).peca.id || '';
      const atual = pecas.find((p) => p.id === selecionada) || null;
      const boneco = el('ul', { class: 'jogo2-boneco', 'aria-label': 'Espaços do equipamento' }, estado.espacos.map((e) => {
        if (e.peca) return el('li', null, botaoDaPeca(e.peca, e.nome, 'jogo2-casa--slot'));
        return el('li', null, el('div', { class: 'jogo2-casa jogo2-casa--slot jogo2-casa--vazia' },
          desenhoDaPeca(e.espaco, null, true),
          el('span', { class: 'jogo2-casa__nome', texto: e.ocupado_pela_arma ? '2 mãos' : e.nome }),
          el('span', { class: 'jogo2-casa__rodape', texto: e.ocupado_pela_arma ? 'a arma ocupa' : 'vazio' })));
      }));
      const hab = lista(estado.habilidades.map((h) => el('li', null, el('span', { class: 'jogo2-tecla', texto: h.tecla }), ' ', el('strong', { texto: h.nome }), ` · ${h.custo} de energia. ${h.texto}`)));
      const mochila = estado.mochila.length
        ? el('ul', { class: 'jogo2-mochila', 'aria-label': 'Peças na mochila' }, estado.mochila.map((p) => el('li', null, botaoDaPeca(p, p.espaco_nome))))
        : ui.vazio('Vazia. A Gacha, na Loja, traz peças novas; chefes derrubam peças roxas.');
      raiz.replaceChildren(
        el('div', { class: 'jogo2-equip' },
          el('div', { class: 'jogo2-equip__boneco' }, ui.cartao(`Equipado · ${estado.classe}`, boneco,
            el('p', { class: 'jogo2-resumo', texto: estado.resumo }),
            el('h3', { class: 'jogo2-h3', texto: 'Habilidades na expedição' }), hab)),
          el('div', { class: 'jogo2-coluna-ficha' }, ficha(atual))),
        ui.cartao(`Mochila · ${estado.mochila.length} ${estado.mochila.length === 1 ? 'peça' : 'peças'}`, mochila),
        cartaoDaBolsa(estado.bolsa, () => carregar(), false));
      const titulo = raiz.querySelector('.jogo2-coluna-ficha h2');
      if (titulo) titulo.setAttribute('tabindex', '-1');
    }

    carregar();
  }

  /* ================= Expedição ================= */
  function desenhoDoMapa(dados) {
    const PX = 56; const PY = 42;
    // no celular o ziguezague fica com 8 colunas (e até 4 linhas), para os andares não virarem pontinhos
    const colunas = window.matchMedia('(max-width: 639px)').matches ? 8 : dados.colunas;
    const linhas = Math.min(colunas === dados.colunas ? 3 : 4, Math.ceil(dados.total / colunas));
    const m = { ...dados, colunas, primeiro: Math.max(0, dados.total - linhas * colunas) };
    const lugar = (andar) => {
      const n = andar - 1 - m.primeiro; const linha = Math.floor(n / m.colunas); let col = n % m.colunas;
      if (linha % 2) col = m.colunas - 1 - col;
      return [col * PX + PX / 2, linha * PY + PY / 2];
    };
    const atual = Math.max(1, m.andar);
    const proxChefe = (Math.floor(m.andar / m.por_chefe) + 1) * m.por_chefe;
    const rotulo = `Mapa da expedição: você está no andar ${m.andar}. ${m.chefe_vivo ? `Um chefe bloqueia o andar ${m.andar}.` : `Próximo chefe no andar ${proxChefe}.`}`
      + (m.tumbas.length ? ` Você morreu antes nos andares ${m.tumbas.join(', ')}.` : '') + ` Há um chefe a cada ${m.por_chefe} andares.`;
    const s = tela(`0 0 ${m.colunas * PX} ${linhas * PY}`, rotulo, 'jogo2-mapa');
    for (let n = m.primeiro + 2; n <= m.total; n++) {
      const [x1, y1] = lugar(n - 1); const [x2, y2] = lugar(n);
      s.append(no('line', { x1, y1, x2, y2, class: 'jogo2-mapa__trilha' + (n <= m.andar ? ' jogo2-mapa__trilha--feita' : '') }));
    }
    for (let n = m.primeiro + 1; n <= m.total; n++) {
      const [cx, cy] = lugar(n);
      const chefe = n % m.por_chefe === 0;
      const passou = n <= m.andar && !(m.chefe_vivo && n === m.andar);
      const classe = 'jogo2-mapa__andar' + (chefe ? ' jogo2-mapa__andar--chefe' : '') + (passou ? ' jogo2-mapa__andar--feito' : '');
      s.append(chefe ? no('rect', { x: cx - 11, y: cy - 11, width: 22, height: 22, rx: 3, class: classe }) : no('circle', { cx, cy, r: 8, class: classe }));
      if (n === atual) s.append(no('circle', { cx, cy, r: 16, class: 'jogo2-mapa__voce' }));
      if (m.tumbas.includes(n)) s.append(no('path', { d: `M${cx + 12} ${cy - 19}V${cy - 8}M${cx + 8} ${cy - 16}H${cx + 16}`, class: 'jogo2-mapa__tumba' }));
    }
    return el('div', { class: 'jogo2-mapa-caixa' }, s);
  }

  function montarExpedicao(raiz) {
    let ultimo = [];

    async function carregar(dados) {
      const x = dados || await pedir('/api/jogo/expedicao');
      if (!x) return;
      if (!dados && x.avisos && x.avisos.length) mostrarGanho({ avisos: x.avisos });
      desenhar(x);
    }

    async function jogar(caminho, corpo) {
      const r = await pedir(caminho, corpo);
      if (!r) return;
      ultimo = r.avisos && r.avisos.length ? [...r.avisos] : ['Feito.'];
      mostrarGanho(r);
      desenhar(r);
      const caixa = raiz.querySelector('.jogo2-resultado');
      if (caixa) caixa.focus();
    }

    function desenhar(x) {
      const vida = ui.barra(Math.max(0, x.hp), x.vida_maxima, 'Vida', `${x.hp} de ${x.vida_maxima}`);
      vida.classList.add('jogo2-barra-vida');
      const agora = ui.cartao(`Expedição ${x.numero} · andar ${x.andar}`,
        el('p', { class: 'jogo2-detalhe', texto: `${x.masmorra[0]}. ${x.masmorra[1]}` }),
        el('p', { class: 'jogo2-grande', texto: `Vida ${x.hp} de ${x.vida_maxima}` }), vida,
        el('p', { class: 'jogo2-paragrafo', texto: `Se o dia acabasse agora: −${x.previa.dano} / +${x.previa.cura} de vida, ${x.previa.andares} andar(es)${x.previa.golpe ? `, ${x.previa.golpe} de golpe no chefe` : ''}.` }),
        x.baus.length
          ? [el('h3', { class: 'jogo2-h3 jogo2-destaque', texto: 'Baú! Escolha uma bênção' }),
            lista(x.baus.map((b) => el('li', { class: 'jogo2-linha' },
              el('div', null, el('p', { class: 'jogo2-nome', texto: b.nome }), el('p', { class: 'jogo2-detalhe', texto: b.texto })),
              ui.botao('Escolher', { pequeno: true, aria: `Escolher ${b.nome}`, onclick: () => jogar('/api/jogo/expedicao/bau', { chave: b.chave }) }))))]
          : el('p', { class: 'meta', texto: `Próximo baú em ${x.proximo_bau} andar(es).` }),
        x.reliquias.length ? [el('h3', { class: 'jogo2-h3', texto: 'Relíquias (valem até a morte)' }), lista(x.reliquias.map((r) => el('li', null, el('strong', { texto: r.nome }), `: ${r.texto}`)))] : null,
        x.maldicoes.length ? [el('h3', { class: 'jogo2-h3', texto: 'Maldições' }), lista(x.maldicoes.map((r) => el('li', { class: 'jogo2-alerta' }, el('strong', { texto: r.nome }), `: ${r.texto}`)))] : null);

      const c = x.chefe;
      const chefe = ui.cartao('Chefe do andar',
        c.vivo ? [el('p', { class: 'jogo2-grande', texto: c.nome }), el('p', { class: 'jogo2-detalhe jogo2-fala', texto: `“${c.fala}”` }),
          ui.barra(c.resta, c.vida, `Vida de ${c.nome}`, `${c.resta} de ${c.vida}`)] : null,
        lista(c.linhas.map((t) => el('li', { texto: t }))));

      const primeiroLivre = x.habilidades.find((h) => !h.recusa);
      const hab = lista(x.habilidades.map((h) => el('li', { class: 'jogo2-linha' },
        el('div', null,
          el('p', { class: 'jogo2-nome' }, el('span', { class: 'jogo2-tecla', texto: h.tecla }), ` ${h.nome} · ${h.custo} de energia`),
          el('p', { class: 'jogo2-detalhe', texto: h.texto + (h.recusa ? ` (${h.recusa})` : '') })),
        ui.botao('Usar', { pequeno: true, primario: h === primeiroLivre, desabilitado: !!h.recusa, aria: `Usar ${h.nome}${h.recusa ? ': ' + h.recusa : ''}`,
          onclick: () => jogar('/api/jogo/expedicao/habilidade', { tecla: h.tecla }) }))));
      const hoje = ui.cartao('Hoje',
        el('p', { class: 'jogo2-nome', texto: `Porta de hoje: ${x.porta.nome}` }), el('p', { class: 'jogo2-detalhe', texto: x.porta.efeito }),
        x.mercador.aberto ? el('div', { class: 'jogo2-linha jogo2-linha--solta' }, el('p', { texto: `O mercador vende um baú por ◈ ${x.mercador.preco}.` }),
          ui.botao(`Comprar baú · ◈ ${x.mercador.preco}`, { pequeno: true, desabilitado: !x.mercador.pode, onclick: () => jogar('/api/jogo/expedicao/mercador', {}) })) : null,
        el('h3', { class: 'jogo2-h3', texto: `Habilidades de ${x.classe} · energia ${x.energia} de ${x.energia_maxima}` }),
        ui.barra(x.energia, x.energia_maxima, 'Energia', `${x.energia} de ${x.energia_maxima}`),
        el('p', { class: 'dica', texto: 'Quests enchem a energia (fácil 1, média 2, difícil 4, épica 8). Cada habilidade vale uma vez por dia.' }),
        hab);

      const p = x.pacto;
      let pacto;
      if (p.ativo) pacto = [el('p', { class: 'jogo2-nome', texto: `${p.nome}: ${p.texto}` }), ui.barra(p.feito, p.meta, 'Progresso do pacto', `${p.feito} de ${p.meta}`), el('p', { class: 'meta', texto: `Progresso ${p.feito}/${p.meta}, até ${p.fim}.` })];
      else if (p.ja_feito) pacto = ui.vazio('Você já fez o pacto desta semana.');
      else pacto = [el('p', { class: 'meta', texto: 'Cumprir dá um baú; falhar, uma maldição até a morte.' }),
        lista(p.opcoes.map((o) => el('li', { class: 'jogo2-linha' }, el('div', null, el('p', { class: 'jogo2-nome', texto: o.nome }), el('p', { class: 'jogo2-detalhe', texto: o.texto })),
          ui.confirmar('Aceitar', 'Aceitar o pacto?', () => jogar('/api/jogo/expedicao/pacto', { tipo: o.tipo })))))];

      const diario = x.diario.length ? lista(x.diario.map((r) => el('li', null, el('strong', { texto: `${r.dia} · andar ${r.andar}, ${r.sala}. ` }), `${r.texto} (−${r.dano} +${r.cura}, vida ${r.hp})`)), 'jogo2-diario')
        : ui.vazio('Um dia entra aqui dois dias depois, quando já não dá para concluir nada nele.');
      const cemiterio = x.cemiterio.length ? lista(x.cemiterio.map((t) => el('li', { texto: `${t.de} a ${t.ate} · andar ${t.andar} · ${t.chefes} chefe(s)${t.morto_por ? ' · morto por ' + t.morto_por : ''}` })))
        : ui.vazio('Você ainda não morreu.');

      const resultado = ultimo.length ? el('section', { class: 'jogo2-resultado', tabindex: '-1', role: 'status', 'aria-label': 'Resultado da última jogada' },
        el('p', { class: 'rotulo', texto: 'Resultado da última jogada' }), lista(ultimo.map((t) => el('li', { texto: t })))) : null;

      raiz.replaceChildren(
        ...[resultado,
          ui.cartao('Mapa da expedição', desenhoDoMapa(x.mapa)),
          ui.grade(agora, chefe, hoje),
          ui.grade(ui.cartao('Pacto', pacto), cartaoDaBolsa(x.bolsa, () => carregar(), true)),
          ui.grade(ui.cartao('Diário', diario), ui.cartao('Cemitério', cemiterio))].filter(Boolean));
    }

    carregar();
  }

  /* ================= Companheiros ================= */
  function montarCompanheiros(raiz) {
    async function carregar(dados) {
      const d = dados || await pedir('/api/jogo/companheiros');
      if (!d) return;
      if (!dados && d.avisos.length) mostrarGanho({ avisos: d.avisos });
      desenhar(d);
    }

    async function escolher(p) {
      const r = await pedir('/api/jogo/companheiros/escolher', { id: p.id });
      if (!r) return;
      mostrarGanho(r);
      desenhar(r);
      raiz.querySelector('.jogo2-ativo h2')?.focus();
    }

    function desenhar(d) {
      const ativo = d.companheiros.find((p) => p.ativo) || d.companheiros[0];
      const v = ativo.vinculo;
      const faixa = v.nivel >= v.maximo ? 'Vínculo máximo.' : `Faltam ${v.faltam} XP para o nível ${v.nivel + 1}.`;
      const premios = el('ol', { class: 'jogo2-premios', 'aria-label': 'Recompensas por nível de vínculo' }, ativo.premios.map((pr) =>
        el('li', { class: pr.alcancado ? 'jogo2-premio jogo2-premio--feito' : 'jogo2-premio' },
          el('span', { class: 'jogo2-premio__nivel', texto: `Nível ${pr.nivel}` }),
          el('span', { texto: pr.texto }),
          el('span', { class: 'so-leitor', texto: pr.alcancado ? ', recebido' : `, com ${pr.pontos} XP de vínculo` }))));
      const cartaoAtivo = ui.cartao(`Ativo: ${ativo.nome}`,
        el('div', { class: 'jogo2-ativo__topo' },
          desenhoDoPet(ativo, 'jogo2-pet--grande'),
          el('div', { class: 'jogo2-ativo__texto' },
            el('p', { class: 'jogo2-detalhe', texto: `Elemento ${ativo.elemento_nome}${ativo.humano ? ` · ${ativo.humano.estrelas} estrelas · ${ativo.humano.genero}` : ''}${ativo.constelacao ? ` · constelação ${ativo.constelacao}` : ''}` }),
            el('p', { class: 'jogo2-grande', texto: `Vínculo ${v.nivel} de ${v.maximo}` }),
            ui.barra(v.pontos - v.de, Math.max(1, v.ate - v.de), 'Vínculo até o próximo nível', `${v.pontos} XP de vínculo. ${faixa}`),
            el('p', { class: 'meta', texto: `${v.pontos} XP de vínculo. ${faixa}` }),
            el('p', { class: 'dica', texto: 'Todo XP que você ganha com este companheiro ativo soma ao vínculo dele. Cada nível paga uma recompensa.' }))),
        el('h3', { class: 'jogo2-h3', texto: 'Recompensas do vínculo' }), premios);
      cartaoAtivo.classList.add('jogo2-ativo');

      const todos = el('ul', { class: 'jogo2-pets', 'aria-label': 'Todos os companheiros' }, d.companheiros.map((p) => {
        const acao = p.ativo ? el('p', { class: 'jogo2-marca-ativo', texto: 'Ativo' })
          : p.liberado ? ui.botao('Escolher', { pequeno: true, aria: `Escolher ${p.nome}`, onclick: () => escolher(p) }) : null;
        return el('li', { class: 'jogo2-pet-cartao' + (p.ativo ? ' jogo2-pet-cartao--ativo' : '') },
          desenhoDoPet(p),
          el('div', { class: 'jogo2-pet-cartao__texto' },
            el('p', { class: 'jogo2-nome', texto: p.nome + (p.novo ? ' (novo)' : '') }),
            el('p', { class: 'jogo2-detalhe', texto: p.liberado ? `${p.elemento_nome} · vínculo ${p.vinculo.nivel}/${p.vinculo.maximo}` : `Bloqueado: ${p.como}` })),
          acao);
      }));
      raiz.replaceChildren(cartaoAtivo, ui.cartao('Companheiros', el('p', { class: 'meta', texto: 'Cada um se libera por uma conquista do jogo; waifus e husbandos só saem da Gacha.' }), todos));
      const h = raiz.querySelector('.jogo2-ativo h2');
      if (h) h.setAttribute('tabindex', '-1');
    }

    carregar();
  }

  Kheiron.area({
    id: 'jogo',
    abas: [
      { id: 'equipamento', titulo: 'Equipamento', ordem: 30, montar: montarEquipamento },
      { id: 'expedicao', titulo: 'Expedição', ordem: 40, montar: montarExpedicao },
      { id: 'companheiros', titulo: 'Companheiros', ordem: 60, montar: montarCompanheiros },
    ],
  });
})();
