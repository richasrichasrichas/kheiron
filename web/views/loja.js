/* Kheiron web, área Loja: Gacha, Mercador, Recompensas e Passe. Veja web/CONTRATO.md.
   Tudo é moeda do jogo. O servidor valida saldo e limites; aqui o botão fica desligado enquanto o pedido está em voo
   (um duplo clique não manda dois pedidos) e, depois, a tela é redesenhada com o que o servidor devolveu. */
(() => {
  'use strict';
  const { el, ui, pedir, avisar } = Kheiron;
  const SVG = 'http://www.w3.org/2000/svg';
  const RARIDADES = ['branco', 'rosa', 'verde', 'azul', 'roxo'];

  /* ---------- peças desenhadas (SVG inline, decorativas: o texto ao lado diz a raridade) ---------- */
  function desenho(partes, classe) {
    const s = document.createElementNS(SVG, 'svg');
    s.setAttribute('viewBox', '0 0 32 32');
    s.setAttribute('aria-hidden', 'true');
    s.setAttribute('focusable', 'false');
    s.setAttribute('class', classe);
    for (const [tag, atributos] of partes) {
      const p = document.createElementNS(SVG, tag);
      for (const [k, v] of Object.entries(atributos)) p.setAttribute(k, v);
      s.append(p);
    }
    return s;
  }
  // a joia ganha mais facetas conforme a raridade, para não depender só da cor
  function joia(raridade) {
    const nivel = Math.max(0, RARIDADES.indexOf(raridade));
    const partes = [['path', { class: 'loja-joia__corpo', d: 'M16 3 L28 12 L16 29 L4 12 Z' }],
      ['path', { class: 'loja-joia__faceta', d: 'M4 12 L28 12' }]];
    if (nivel >= 1) partes.push(['path', { class: 'loja-joia__faceta', d: 'M16 3 L12 12 L16 29' }]);
    if (nivel >= 2) partes.push(['path', { class: 'loja-joia__faceta', d: 'M16 3 L20 12 L16 29' }]);
    if (nivel >= 3) partes.push(['path', { class: 'loja-joia__faceta', d: 'M10 7.5 L22 7.5' }]);
    if (nivel >= 4) partes.push(['circle', { class: 'loja-joia__brilho', cx: '24', cy: '6', r: '2' }]);
    return desenho(partes, `loja-joia loja-joia--${RARIDADES.includes(raridade) ? raridade : 'branco'}`);
  }
  function estrela(raridade, apagada) {
    return desenho([['path', { class: 'loja-joia__corpo', d: 'M16 3 L19.8 11.8 L29 12.6 L22 18.8 L24.1 28 L16 23.2 L7.9 28 L10 18.8 L3 12.6 L12.2 11.8 Z' }]],
      `loja-joia loja-joia--${raridade}${apagada ? ' loja-joia--apagada' : ''}`);
  }
  function selo(texto, classe) { return el('span', { class: 'loja-selo' + (classe ? ' ' + classe : ''), texto }); }

  /* ---------- comuns ---------- */
  const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;
  function saldo(s) {
    return el('dl', { class: 'loja-saldo', 'aria-label': 'Seu saldo' },
      el('div', null, el('dt', { texto: 'Moedas' }), el('dd', { texto: String(s.moedas) })),
      el('div', null, el('dt', { texto: 'Cristais' }), el('dd', { texto: String(s.cristais) })),
      el('div', null, el('dt', { texto: 'Fichas' }), el('dd', { texto: String(s.fichas) })));
  }
  const aviso = (texto) => el('p', { class: 'loja-aviso', texto });

  // Faz o pedido com o botão desligado; um segundo clique enquanto o primeiro está em voo é ignorado.
  let emVoo = false;
  async function agir(botao, caminho, corpo) {
    if (emVoo) return null;
    emVoo = true;
    const botoes = botao ? [botao] : [];
    for (const b of botoes) { b.disabled = true; b.setAttribute('aria-busy', 'true'); }
    try {
      const dados = await pedir(caminho, corpo);
      if (dados) Kheiron.recarregarJogador();
      return dados;
    } finally {
      emVoo = false;
      for (const b of botoes) { if (b.isConnected) { b.disabled = false; b.removeAttribute('aria-busy'); } }
    }
  }
  // Monta uma aba que se redesenha inteira depois de cada ação (recarregando do servidor).
  function aba(caminho, desenhar) {
    return async (raiz) => {
      const casca = el('div', { class: 'loja' });
      raiz.append(casca);
      const recarregar = async () => {
        const dados = await pedir(caminho);
        if (!dados) return;
        const foco = document.activeElement && document.activeElement.dataset && document.activeElement.dataset.foco;
        casca.replaceChildren(...desenhar(dados, recarregar).filter(Boolean));
        if (foco) { const alvo = casca.querySelector(`[data-foco="${CSS.escape(foco)}"]`); if (alvo && !alvo.disabled) alvo.focus(); }
      };
      await recarregar();
    };
  }
  const feito = async (botao, caminho, corpo, recarregar) => {
    const d = await agir(botao, caminho, corpo);
    if (d) { if (d.texto) avisar(d.texto, 'ganho'); await recarregar(); }
    return d;
  };

  /* ---------- Gacha ---------- */
  let ultimos = []; // a última invocação fica à vista ao voltar para a aba (até recarregar a página)

  function cartaDoResultado(r, n) {
    const ehPersonagem = r.tipo === 'personagem';
    const desenhoDa = ehPersonagem ? estrela(r.raridade.id) : joia(r.raridade.id);
    const marcas = [];
    if (ehPersonagem) marcas.push(selo(`${r.estrelas} estrelas`, 'loja-selo--forte'));
    else marcas.push(selo(r.raridade.nome, `loja-selo--${r.raridade.id}`));
    if (r.destaque) marcas.push(selo('destaque'));
    if (r.extra) marcas.push(selo('invocação extra'));
    if (r.vestida) marcas.push(selo('já vestida'));
    if (r.tipo === 'repetida' || (ehPersonagem && r.repetida)) marcas.push(selo(`+${r.cristais} cristais`));
    return el('li', { class: `loja-carta loja-carta--${r.raridade.id}${r.tipo === 'repetida' ? ' loja-carta--repetida' : ''}`, style: `--n:${n}` },
      desenhoDa,
      el('div', { class: 'loja-carta__texto' },
        el('p', { class: 'loja-carta__nome', texto: r.nome }),
        el('div', { class: 'loja-carta__selos' }, marcas),
        el('p', { class: 'loja-carta__detalhe', texto: (r.espaco ? r.espaco + ' · ' : '') + r.detalhe }),
        r.quase ? el('p', { class: 'loja-carta__quase', texto: `Quase! Faltou pouco para ${r.quase.nome}.` }) : null));
  }

  function resumoDaInvocacao(lista) {
    const novas = lista.filter((r) => r.tipo === 'peca').length;
    const pessoas = lista.filter((r) => r.tipo === 'personagem');
    const cristais = lista.reduce((s, r) => s + (r.cristais || 0), 0);
    const partes = [plural(novas, 'peça nova', 'peças novas')];
    if (pessoas.length) partes.push(pessoas.map((p) => p.nome).join(', '));
    if (cristais) partes.push(`${cristais} cristais de repetidas`);
    return `${plural(lista.length, 'resultado', 'resultados')}: ${partes.join(' · ')}.`;
  }

  function desenharGacha(g, recarregar) {
    const restantes = g.restantes == null ? Infinity : g.restantes;
    const botoes = [];
    const invocar = async (botao, modo) => {
      const d = await agir(botao, '/api/loja/invocar', { modo });
      if (!d) return;
      ultimos = d.resultados;
      avisar(resumoDaInvocacao(d.resultados), 'ganho');
      await recarregar();
      const res = document.getElementById('loja-resultados');
      if (res) res.focus({ preventScroll: false });
    };
    const um = ui.botao(`Invocar ×1 · ${g.custo.um} moedas`, { primario: true, desabilitado: g.saldo.moedas < g.custo.um || restantes < 1 });
    const dez = ui.botao(`Invocar ×10 · ${g.custo.dez_fichas ? `${plural(g.custo.dez_fichas, 'ficha', 'fichas')} + ` : ''}${g.custo.dez} moedas`, { desabilitado: g.saldo.moedas < g.custo.dez || restantes < 10 });
    const ficha = ui.botao(`Usar ficha (${g.saldo.fichas})`, { desabilitado: g.saldo.fichas < 1 || restantes < 1 });
    um.dataset.foco = 'um'; dez.dataset.foco = 'dez'; ficha.dataset.foco = 'ficha';
    um.addEventListener('click', () => invocar(um, 'um'));
    dez.addEventListener('click', () => invocar(dez, 'dez'));
    ficha.addEventListener('click', () => invocar(ficha, 'ficha'));
    botoes.push(um, dez, ficha);

    const contador = g.sem_teto
      ? el('p', { class: 'loja-alerta', texto: `Invocações de hoje: ${g.feitas_hoje} (sem teto). Gasto na Gacha até hoje: ${g.gasto_gacha} moedas.` })
      : el('p', { class: 'meta loja-meta', texto: `Invocações de hoje: ${g.feitas_hoje} de ${g.limite}. ` +
          (restantes < 1 ? 'A Gacha descansa até amanhã.' : 'O limite reinicia à meia-noite.') });
    const falta = g.saldo.moedas < g.custo.um && g.saldo.fichas < 1 && restantes >= 1
      ? el('p', { class: 'meta loja-meta', texto: `Faltam ${g.custo.um - g.saldo.moedas} moedas para uma invocação. Moedas vêm das quests.` }) : null;

    const invocacao = ui.cartao('Invocação',
      el('p', { class: 'loja-texto', texto: `Peças de equipamento caem ao acaso, até o tier ${g.tier} de ${g.tiers} (o das suas árvores de talento). Peça repetida vira cristais.` }),
      ui.linha(...botoes),
      el('p', { class: 'meta loja-meta', texto: 'No ×10, a décima vem verde ou melhor se nenhuma das nove vier.' }),
      contador, falta,
      el('p', { class: 'meta loja-meta', texto: `Garantia: azul ou melhor em até ${plural(g.garantia_azul_em, 'invocação', 'invocações')}. Invocações até agora: ${g.giros}.` }));

    const resultados = ultimos.length ? ui.cartao('Última invocação',
      el('p', { class: 'so-leitor', texto: resumoDaInvocacao(ultimos) }),
      el('ol', { class: 'loja-cartas', id: 'loja-resultados', tabindex: '-1', 'aria-label': 'Resultados da última invocação' },
        ultimos.map((r, n) => cartaDoResultado(r, n)))) : null;

    const chances = ui.cartao('Chances',
      el('ul', { class: 'loja-chances' }, g.pesos.map((p) => el('li', null, joia(p.id),
        el('span', { class: 'loja-chances__nome', texto: p.nome }), el('span', { class: 'loja-chances__valor', texto: `${p.peso}%` })))),
      el('p', { class: 'meta loja-meta', texto: 'Peças roxas são raras; as de chefe só caem de chefes.' }),
      el('h3', { class: 'loja-h3', texto: `Waifus e husbandos · ${g.personagens.tem} de ${g.personagens.total}` }),
      el('p', { class: 'loja-texto', texto: `Cada invocação tem ${fmt(g.personagens.chance5)}% de render um de 5 estrelas e ${fmt(g.personagens.chance4)}% de 4 estrelas. ` +
        `Garantia de 5 estrelas em até ${plural(g.personagens.garantia5_em, 'invocação', 'invocações')}. Só saem aqui e viram companheiros no placar.` }),
      el('ul', { class: 'loja-colecao', 'aria-label': 'Coleção de companheiros' }, g.personagens.lista.map((p) =>
        el('li', { class: 'loja-colecao__item' + (p.tem ? '' : ' loja-colecao__item--falta') },
          estrela(p.estrelas === 5 ? 'roxo' : 'azul', !p.tem),
          el('span', { texto: p.tem ? p.nome : '?' }),
          el('span', { class: 'so-leitor', texto: p.tem ? `, ${p.estrelas} estrelas${p.copias > 1 ? `, ${p.copias} cópias` : ''}` : `, ${p.estrelas} estrelas, ainda não saiu` }),
          el('span', { class: 'loja-colecao__estrelas', 'aria-hidden': 'true', texto: `${p.estrelas}★` })))));

    const destaque = ui.cartao('Em destaque hoje',
      el('p', { class: 'meta loja-meta', texto: `Pesam ×${g.peso_destaque} dentro da própria raridade e trocam à meia-noite.` }),
      el('ul', { class: 'loja-lista' }, g.destaque.map((d) => el('li', { class: 'loja-item' }, joia(d.raridade.id),
        el('div', { class: 'loja-item__texto' }, el('span', { class: 'loja-item__nome', texto: d.nome }),
          el('span', { class: 'loja-item__detalhe', texto: `${d.raridade.nome} · ${d.espaco}` }))))));

    return [el('div', { class: 'loja-topo' }, saldo(g.saldo)), el('div', { class: 'loja-coluna' }, invocacao, resultados, destaque),
      el('div', { class: 'loja-coluna' }, chances), aviso(g.aviso)];
  }
  const fmt = (n) => String(Number(n.toFixed(2))).replace('.', ',');

  /* ---------- Mercador ---------- */
  function desenharMercador(m, recarregar) {
    const cheia = m.bolsa.ocupados >= m.bolsa.total;
    const suprimentos = ui.cartao('Suprimentos',
      el('p', { class: 'loja-texto', texto: `Vão para a bolsa da Expedição. Bolsa: ${m.bolsa.ocupados} de ${m.bolsa.total} ocupados.` }),
      m.bolsa.itens.length ? el('p', { class: 'meta loja-meta', texto: 'Na bolsa: ' + m.bolsa.itens.join(', ') + '.' }) : null,
      cheia ? el('p', { class: 'loja-alerta', texto: 'A bolsa está cheia: use ou devolva um item na Expedição.' }) : null,
      el('ul', { class: 'loja-lista' }, m.suprimentos.map((s) => {
        const b = ui.botao(`${s.preco} moedas`, { pequeno: true, desabilitado: !s.pode, aria: `Comprar ${s.nome} por ${s.preco} moedas` });
        b.dataset.foco = 'sup-' + s.id;
        b.addEventListener('click', () => feito(b, '/api/loja/abastecer', { item: s.id }, recarregar));
        return el('li', { class: 'loja-item' }, el('div', { class: 'loja-item__texto' },
          el('span', { class: 'loja-item__nome', texto: s.nome }), el('span', { class: 'loja-item__detalhe', texto: s.efeito })), b);
      })));

    const desc = ui.botao(`${m.descanso.preco} moedas`, { pequeno: true, desabilitado: !m.descanso.pode, aria: `Comprar dia de descanso por ${m.descanso.preco} moedas` });
    desc.dataset.foco = 'descanso';
    desc.addEventListener('click', () => feito(desc, '/api/loja/magia', { item: 'descanso' }, recarregar));
    const pocao = ui.botao(m.pocao.ativa ? 'Ativa' : `${m.pocao.preco} moedas`, { pequeno: true, desabilitado: !m.pocao.pode, aria: m.pocao.ativa ? 'Poção de foco já ativa hoje' : `Comprar poção de foco por ${m.pocao.preco} moedas` });
    pocao.dataset.foco = 'pocao';
    pocao.addEventListener('click', () => feito(pocao, '/api/loja/magia', { item: 'pocao' }, recarregar));

    const seletor = ui.seletor({ rotulo: 'Skill do selo', valor: escolhaDoSelo || m.selo.sugerida,
      opcoes: m.selo.skills.map((s) => [s.id, s.nome + (s.selada ? ' (selada)' : '')]) });
    const botaoSelo = ui.botao('', { pequeno: true });
    botaoSelo.dataset.foco = 'selo';
    const atualizarSelo = () => {
      const s = m.selo.skills.find((x) => x.id === seletor.select.value) || m.selo.skills[0];
      escolhaDoSelo = s.id;
      botaoSelo.textContent = s.selada ? 'Selada' : `${s.preco} moedas`;
      botaoSelo.setAttribute('aria-label', s.selada ? `${s.nome} já está selada` : `Selar ${s.nome} por ${s.preco} moedas`);
      botaoSelo.disabled = !s.pode;
    };
    seletor.select.addEventListener('change', atualizarSelo);
    botaoSelo.addEventListener('click', () => feito(botaoSelo, '/api/loja/magia', { item: 'selo', skill: seletor.select.value }, recarregar));
    atualizarSelo();

    const coberto = m.descanso.coberto_ate ? ` Coberto até ${Kheiron.datas.br(m.descanso.coberto_ate).slice(0, 5)}.` : '';
    const magia = ui.cartao('Itens mágicos',
      el('ul', { class: 'loja-lista' },
        el('li', { class: 'loja-item' }, el('div', { class: 'loja-item__texto' }, el('span', { class: 'loja-item__nome', texto: 'Dia de descanso' }),
          el('span', { class: 'loja-item__detalhe', texto: 'Congela ferrugem e sequência, sem cobrança.' + coberto })), desc),
        el('li', { class: 'loja-item' }, el('div', { class: 'loja-item__texto' }, el('span', { class: 'loja-item__nome', texto: 'Poção de foco' }),
          el('span', { class: 'loja-item__detalhe', texto: m.pocao.ativa ? 'Ativa até a meia-noite.' : 'Dobra o XP de skill das quests de hoje.' })), pocao),
        el('li', { class: 'loja-item loja-item--selo' }, el('div', { class: 'loja-item__texto' }, el('span', { class: 'loja-item__nome', texto: 'Selo de preservação' }),
          el('span', { class: 'loja-item__detalhe', texto: `A skill escolhida não enferruja por ${m.selo.dias} dias.` })), el('div', { class: 'loja-selo-escolha' }, seletor.raiz, botaoSelo))),
      el('p', { class: 'meta loja-meta', texto: 'Os preços sobem 10% do valor base por nível: o selo segue a skill escolhida; descanso e poção, a sua skill mais alta.' }));

    return [el('div', { class: 'loja-topo' }, saldo(m.saldo)), el('div', { class: 'loja-coluna' }, suprimentos), el('div', { class: 'loja-coluna' }, magia), aviso(m.aviso)];
  }
  let escolhaDoSelo = null;

  /* ---------- Recompensas ---------- */
  let categoria = 'todos';
  function desenharRecompensas(r, recarregar) {
    const filtro = ui.seletor({ rotulo: 'Categoria', valor: categoria, opcoes: [['todos', 'Todas as categorias'], ...r.tipos] });
    const lista = el('ul', { class: 'loja-lista' });
    const preencher = () => {
      const itens = r.premios.filter((p) => categoria === 'todos' || p.tipo === categoria);
      lista.replaceChildren(...(itens.length ? itens.map((p) => {
        const detalhes = [categoria === 'todos' ? p.tipo_nome : null, p.bonus, p.falta, p.moeda === 'moedas' ? 'troféu do jogo' : null].filter(Boolean);
        const b = ui.botao(p.tem ? 'Seu' : `${p.custo} ${p.moeda}`, { pequeno: true, desabilitado: !p.pode,
          aria: p.tem ? `${p.titulo}: já é seu` : `Comprar ${p.titulo} por ${p.custo} ${p.moeda}` });
        b.dataset.foco = 'p-' + p.id;
        b.addEventListener('click', () => feito(b, '/api/loja/recompensas/comprar', { id: p.id }, recarregar));
        const tirar = ui.confirmar('Tirar', 'Tirar da loja?', async () => { await feito(null, '/api/loja/recompensas/tirar', { id: p.id }, recarregar); },
          { classe: 'loja-tirar' });
        tirar.querySelector('button').setAttribute('aria-label', `Tirar ${p.titulo} da loja`);
        return el('li', { class: 'loja-item loja-item--acoes' + (p.tem ? ' loja-item--seu' : '') },
          el('div', { class: 'loja-item__texto' }, el('span', { class: 'loja-item__nome', texto: p.titulo }),
            detalhes.length ? el('span', { class: 'loja-item__detalhe', texto: detalhes.join(' · ') }) : null),
          el('div', { class: 'loja-item__acoes' }, b, tirar));
      }) : [el('li', null, ui.vazio('Nada nessa categoria.'))]));
    };
    filtro.select.addEventListener('change', () => { categoria = filtro.select.value; preencher(); });
    preencher();

    const loja = ui.cartao('Recompensas',
      el('p', { class: 'loja-texto', texto: 'Cristais vêm das quests e compram as recompensas de verdade que você mesmo cria; os troféus do jogo custam moedas.' }),
      filtro.raiz, lista);

    const mochila = ui.cartao('Mochila',
      r.guardados.length ? el('ul', { class: 'loja-lista' }, r.guardados.map((g) => {
        const b = ui.botao('Usar', { pequeno: true, aria: `Usar ${g.titulo}` });
        b.dataset.foco = 'u-' + g.titulo;
        b.addEventListener('click', () => feito(b, '/api/loja/recompensas/usar', { titulo: g.titulo }, recarregar));
        return el('li', { class: 'loja-item' }, el('div', { class: 'loja-item__texto' },
          el('span', { class: 'loja-item__nome', texto: g.titulo }), el('span', { class: 'loja-item__detalhe', texto: `×${g.quantos} guardado${g.quantos > 1 ? 's' : ''}` })), b);
      })) : ui.vazio('Nada guardado para usar.'),
      el('h3', { class: 'loja-h3', texto: 'Relíquias e troféus' }),
      r.permanentes.length ? el('ul', { class: 'loja-tags' }, r.permanentes.map((t) => el('li', { texto: t }))) : el('p', { class: 'meta loja-meta', texto: 'Nenhum ainda.' }));

    const titulo = ui.campo({ rotulo: 'Nome da recompensa', maxlength: 80, obrigatorio: true, placeholder: 'Ex.: pizza de sexta' });
    const custo = ui.campo({ rotulo: 'Preço em cristais', tipo: 'number', valor: 50, min: 1, max: 100000, step: 5, obrigatorio: true });
    const tipo = ui.seletor({ rotulo: 'Categoria da nova', opcoes: r.tipos, valor: 'consumivel' });
    const atributo = ui.seletor({ rotulo: 'Bônus (só para equipamento)', opcoes: [['nenhum', 'Sem bônus'], ...r.atributos.map(([v, t]) => [v, `+1 ${t}`])] });
    const criar = ui.botao('Criar recompensa', { primario: true, tipo: 'submit' });
    const sincronizar = () => { atributo.select.disabled = tipo.select.value !== 'equipamento'; };
    tipo.select.addEventListener('change', sincronizar);
    sincronizar();
    const form = el('form', { class: 'formulario loja-form', novalidate: true }, titulo.raiz, custo.raiz,
      el('div', { class: 'loja-form__par' }, tipo.raiz, atributo.raiz), ui.linha(criar));
    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const nome = titulo.input.value.trim();
      const preco = Number(custo.input.value);
      if (!nome) { avisar('Dê um nome à recompensa.', 'erro'); titulo.input.focus(); return; }
      if (!Number.isInteger(preco) || preco < 1 || preco > 100000) { avisar('O preço vai de 1 a 100000 cristais.', 'erro'); custo.input.focus(); return; }
      const d = await agir(criar, '/api/loja/recompensas/criar', { titulo: nome, custo: preco, tipo: tipo.select.value, atributo: atributo.select.value });
      if (d) { avisar(d.texto, 'ganho'); await recarregar(); }
    });
    const nova = ui.cartao('Nova recompensa', form);

    return [el('div', { class: 'loja-topo' }, saldo(r.saldo)), el('div', { class: 'loja-coluna' }, loja), el('div', { class: 'loja-coluna' }, mochila, nova), aviso(r.aviso)];
  }

  /* ---------- Passe ---------- */
  function desenharPasse(p, recarregar) {
    const titulo = `Temporada de ${p.mes} · degrau ${p.nivel} de ${p.niveis}`;
    const tudo = p.pendentes ? ui.botao(`Resgatar ${plural(p.pendentes, 'recompensa', 'recompensas')}`, { primario: true }) : null;
    if (tudo) {
      tudo.dataset.foco = 'tudo';
      tudo.addEventListener('click', () => feito(tudo, '/api/loja/passe/resgatar', { todos: true }, recarregar));
    }
    const degraus = el('ol', { class: 'loja-degraus', 'aria-label': 'Degraus da temporada' }, p.degraus.map((g) => {
      const rotulo = g.estado === 'resgatado' ? 'resgatado' : g.texto;
      const leitura = `Degrau ${g.n}: ${g.texto}, ${g.estado === 'resgatado' ? 'já resgatado' : g.estado === 'pronto' ? 'pronto para resgatar' : 'ainda não alcançado'}`;
      const b = el('button', { type: 'button', class: `loja-degrau loja-degrau--${g.estado} loja-degrau--${g.tipo}`, disabled: g.estado !== 'pronto', 'aria-label': leitura },
        el('span', { class: 'loja-degrau__n', texto: String(g.n) }), el('span', { class: 'loja-degrau__premio', texto: rotulo }));
      b.dataset.foco = 'd' + g.n;
      if (g.estado === 'pronto') b.addEventListener('click', () => feito(b, '/api/loja/passe/resgatar', { n: g.n }, recarregar));
      return el('li', null, b);
    }));
    const temporada = ui.cartao(titulo,
      ui.barra(p.no_degrau, p.por_degrau, 'Progresso no degrau', `${p.no_degrau} de ${p.por_degrau} pontos`),
      el('p', { class: 'meta loja-meta loja-meta--perto', texto: `${p.pontos} pontos no mês: 1 XP = 1 ponto; missões somam. Cada degrau pede ${p.por_degrau}.` }),
      tudo ? ui.linha(tudo) : null, degraus,
      el('p', { class: 'meta loja-meta', texto: 'Moedas nos degraus comuns, 1 ficha a cada 3, 30 cristais a cada 5 e 3 fichas a cada 10.' }));

    const missoes = ui.cartao('Missões',
      el('p', { class: 'loja-texto', texto: `Resgate para ganhar pontos do passe: ${p.pontos_da_missao} por missão do dia (as três dão 1 ficha) e ${p.pontos_da_semanal} mais ${p.fichas_da_semanal} fichas pela da semana.` }),
      el('ul', { class: 'loja-lista' }, p.missoes.map((m) => {
        let acao;
        if (m.resgatada) acao = selo('resgatada');
        else if (m.feito >= m.meta) {
          acao = ui.botao('Resgatar', { pequeno: true, aria: `Resgatar a missão: ${m.texto}` });
          acao.dataset.foco = 'm-' + m.id;
          acao.addEventListener('click', () => feito(acao, '/api/loja/missao', { id: m.id }, recarregar));
        } else acao = el('span', { class: 'loja-item__detalhe', texto: `${m.feito}/${m.meta}` });
        return el('li', { class: 'loja-item' + (m.resgatada ? ' loja-item--seu' : '') },
          el('div', { class: 'loja-item__texto' },
            el('span', { class: 'loja-item__nome', texto: (m.semanal ? 'Semana: ' : '') + m.texto }),
            ui.barra(m.feito, m.meta, m.texto, `${m.feito} de ${m.meta}`)), acao);
      })),
      p.dia_completo ? el('p', { class: 'loja-texto', texto: 'Dia completo. Pode parar: o que sobrou fica para amanhã e a Gacha espera.' }) : null);

    const escolhida = p.bencao.escolhida;
    const bencao = ui.cartao('Bênção do dia',
      el('p', { class: 'loja-texto', texto: escolhida ? 'Escolhida. Vale até a meia-noite.' : 'Escolha uma; vale até a meia-noite.' }),
      el('div', { class: 'loja-bencaos' }, p.bencao.opcoes.map(([id, texto]) => {
        const b = ui.botao(texto + (escolhida === id ? ' (ativa)' : ''), { desabilitado: Boolean(escolhida), classe: escolhida === id ? 'loja-ativa' : null });
        b.dataset.foco = 'b-' + id;
        b.addEventListener('click', () => feito(b, '/api/loja/bencao', { id }, recarregar));
        return b;
      })),
      el('p', { class: 'meta loja-meta', texto: `Skill da semana: ${p.skill_semana.nome} (+${p.skill_semana.bonus}% de XP).` }),
      ui.caixa({ rotulo: 'Tocar um som curto ao concluir uma quest (no app)', marcada: p.som, onchange: async (ev) => {
        const caixa = ev.target;
        const d = await agir(caixa, '/api/loja/som', { ligado: caixa.checked });
        if (!d) caixa.checked = !caixa.checked;
      } }).raiz);

    const fichas = ui.cartao('Fichas',
      el('p', { class: 'loja-texto', texto: `Fichas vêm do passe, das missões e da primeira quest do dia${p.ficha_do_dia ? ' (a de hoje já veio)' : ''}. Gaste na Gacha.` }),
      el('a', { class: 'btn btn--secondary', href: '#/loja/gacha', texto: `Ir para a Gacha (${plural(p.saldo.fichas, 'ficha', 'fichas')})` }));

    return [el('div', { class: 'loja-topo' }, saldo(p.saldo)), el('div', { class: 'loja-coluna' }, temporada), el('div', { class: 'loja-coluna' }, missoes, bencao, fichas), aviso(p.aviso)];
  }

  Kheiron.area({
    id: 'loja', titulo: 'Loja', ordem: 3,
    abas: [
      { id: 'gacha', titulo: 'Gacha', ordem: 10, montar: aba('/api/loja/gacha', desenharGacha) },
      { id: 'mercador', titulo: 'Mercador', ordem: 20, montar: aba('/api/loja/mercador', desenharMercador) },
      { id: 'recompensas', titulo: 'Recompensas', ordem: 30, montar: aba('/api/loja/recompensas', desenharRecompensas) },
      { id: 'passe', titulo: 'Passe', ordem: 40, montar: aba('/api/loja/passe', desenharPasse) },
    ],
  });
})();
