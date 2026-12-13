/* Kheiron web: a vista única (hoje, calendário, ciclo de estudo e jogo).
   Todo texto que vem do servidor entra por textContent: os títulos das tarefas são do usuário. */
(() => {
  'use strict';

  const MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
  const DIFICULDADES = { facil: 'fácil', media: 'média', dificil: 'difícil', epica: 'épica' };
  const SVG = 'http://www.w3.org/2000/svg';

  const estado = { dia: null, dados: null, vista: null, meses: {}, menu: null, confirmando: null, pedido: 0, enviando: false };

  const $ = (seletor) => document.querySelector(seletor);

  function el(tag, props, ...filhos) {
    const no = document.createElement(tag);
    for (const [chave, valor] of Object.entries(props || {})) {
      if (valor === false || valor == null) continue;
      if (chave === 'class') no.className = valor;
      else if (chave === 'texto') no.textContent = valor;
      else if (chave.startsWith('on')) no.addEventListener(chave.slice(2), valor);
      else no.setAttribute(chave, valor === true ? '' : valor);
    }
    for (const filho of filhos.flat()) {
      if (filho == null || filho === false) continue;
      no.append(filho);
    }
    return no;
  }

  function svg(forma, atributos) {
    const raiz = document.createElementNS(SVG, 'svg');
    raiz.setAttribute('viewBox', '0 0 24 24');
    raiz.setAttribute('aria-hidden', 'true');
    for (const [tag, d] of forma) {
      const parte = document.createElementNS(SVG, tag);
      for (const [k, v] of Object.entries(d)) parte.setAttribute(k, v);
      raiz.append(parte);
    }
    for (const [k, v] of Object.entries(atributos || {})) raiz.setAttribute(k, v);
    return raiz;
  }

  const iconeEsquerda = () => svg([['path', { d: 'M15 5l-7 7 7 7' }]]);
  const iconeDireita = () => svg([['path', { d: 'M9 5l7 7-7 7' }]]);
  const iconeCheck = () => svg([['path', { d: 'M5 12.500l4.500 4.500L19 7.500' }]]);
  const iconeMais = () => svg([['circle', { cx: 5, cy: 12, r: 1.600, fill: 'currentColor', stroke: 'none' }], ['circle', { cx: 12, cy: 12, r: 1.600, fill: 'currentColor', stroke: 'none' }], ['circle', { cx: 19, cy: 12, r: 1.600, fill: 'currentColor', stroke: 'none' }]]);

  function seloSvg(tipo) {
    const raiz = document.createElementNS(SVG, 'svg');
    raiz.setAttribute('viewBox', '0 0 12 12');
    raiz.setAttribute('aria-hidden', 'true');
    raiz.setAttribute('class', 'selo selo--' + tipo);
    const circulo = document.createElementNS(SVG, 'circle');
    circulo.setAttribute('cx', 6); circulo.setAttribute('cy', 6); circulo.setAttribute('r', 4.5);
    if (tipo === 'parcial') {
      circulo.setAttribute('class', 'selo__aro');
      const metade = document.createElementNS(SVG, 'path');
      metade.setAttribute('d', 'M6 1.5a4.5 4.5 0 0 1 0 9z');
      raiz.append(circulo, metade);
    } else {
      raiz.append(circulo);
    }
    return raiz;
  }

  /* datas: sempre ISO local, sem passar por fuso */
  const doisDigitos = (n) => String(n).padStart(2, '0');
  const paraIso = (d) => `${d.getFullYear()}-${doisDigitos(d.getMonth() + 1)}-${doisDigitos(d.getDate())}`;
  const deIso = (iso) => { const [a, m, d] = iso.split('-').map(Number); return new Date(a, m - 1, d); };
  const somarDias = (iso, n) => { const d = deIso(iso); d.setDate(d.getDate() + n); return paraIso(d); };
  const mesDe = (iso) => iso.slice(0, 7);
  const somarMeses = (ym, n) => { const [a, m] = ym.split('-').map(Number); const d = new Date(a, m - 1 + n, 1); return paraIso(d).slice(0, 7); };

  /* rede */
  async function api(caminho, corpo) {
    let resposta;
    try {
      resposta = await fetch(caminho, {
        method: corpo ? 'POST' : 'GET',
        credentials: 'same-origin',
        headers: corpo ? { 'Content-Type': 'application/json' } : undefined,
        body: corpo ? JSON.stringify(corpo) : undefined,
      });
    } catch (e) {
      mostrarFaixa('Não consegui falar com o Kheiron. O computador está ligado e o servidor aberto?');
      throw e;
    }
    if (resposta.status === 401) {
      mostrarFaixa('Sem acesso. Abra de novo o link completo que o comando "kheiron --web" imprime: ele traz o token.');
      throw new Error('sem acesso');
    }
    let dados = {};
    try { dados = await resposta.json(); } catch (e) { /* corpo vazio */ }
    return { ok: resposta.ok, status: resposta.status, dados };
  }

  function mostrarFaixa(texto) {
    const faixa = $('#faixa-erro');
    faixa.textContent = texto;
    faixa.hidden = false;
  }
  const esconderFaixa = () => { $('#faixa-erro').hidden = true; };

  /* avisos que somem sozinhos (região aria-live) */
  function avisar(texto, tipo) {
    const regiao = $('#avisos');
    const no = el('p', { class: 'aviso' + (tipo ? ' aviso--' + tipo : ''), texto, role: tipo === 'erro' ? 'alert' : null });
    regiao.append(no);
    requestAnimationFrame(() => requestAnimationFrame(() => no.classList.add('aviso--visivel')));
    setTimeout(() => {
      no.classList.remove('aviso--visivel');
      setTimeout(() => no.remove(), 300);
    }, tipo === 'erro' ? 8000 : 5000);
  }

  /* carregar */
  async function carregar(dia, opcoes) {
    const numero = ++estado.pedido;
    const { ok, dados } = await api(dia ? '/api/dia?d=' + encodeURIComponent(dia) : '/api/dia');
    if (numero !== estado.pedido) return;
    if (!ok) { avisar(dados.erro || 'Não consegui carregar o dia.', 'erro'); return; }
    esconderFaixa();
    const mudouDeDia = estado.dia !== dados.dia;
    estado.dia = dados.dia;
    estado.dados = dados;
    estado.meses[mesDe(dados.dia)] = dados.mes;
    if (!estado.vista || (opcoes && opcoes.seguirMes) || mudouDeDia && mesDe(dados.dia) !== estado.vista && !(opcoes && opcoes.manterVista)) {
      estado.vista = mesDe(dados.dia);
    }
    if (mudouDeDia) { estado.menu = null; estado.confirmando = null; }
    desenhar();
    if (!estado.meses[estado.vista]) carregarMes(estado.vista);
  }

  async function carregarMes(ym) {
    const { ok, dados } = await api('/api/dia?d=' + ym + '-01');
    if (!ok) return;
    estado.meses[ym] = dados.mes;
    if (estado.vista === ym) desenharCalendario();
  }

  async function agir(id, novo) {
    const { ok, dados } = await api('/api/estado', { id, dia: estado.dia, estado: novo });
    if (!ok) { avisar(dados.erro || 'Não deu para fazer isso.', 'erro'); return; }
    if (dados.ganho) {
      const g = dados.ganho;
      const partes = [`+${g.xp} XP`, `+${g.moedas} moedas`];
      if (g.combo > 1) partes.push(`combo ×${g.combo}`);
      avisar((g.critico ? 'CRÍTICO! ' : '') + partes.join(' · '), 'ganho');
    }
    for (const texto of dados.avisos || []) avisar(texto);
    estado.menu = null;
    await carregar(estado.dia, { manterVista: true });
  }

  async function apagar(id) {
    const { ok, dados } = await api('/api/apagar', { id, dia: estado.dia });
    if (!ok) { avisar(dados.erro || 'Não deu para apagar.', 'erro'); return; }
    avisar('Tarefa apagada.');
    estado.menu = estado.confirmando = null;
    await carregar(estado.dia, { manterVista: true });
  }

  async function adicionar(evento) {
    evento.preventDefault();
    const campo = $('#nova-texto');
    const texto = campo.value.trim();
    if (!texto || estado.enviando) { campo.focus(); return; }
    estado.enviando = true;
    try {
      const { ok, dados } = await api('/api/tarefas', { dia: estado.dia, texto });
      if (!ok) { avisar(dados.erro || 'Não deu para adicionar.', 'erro'); return; }
      campo.value = '';
      avisar('Tarefa adicionada.');
      await carregar(estado.dia, { manterVista: true });
    } finally {
      estado.enviando = false;
      campo.focus();
    }
  }

  /* desenho */
  function desenhar() {
    desenharNav();
    desenharHoje();
    desenharCalendario();
    desenharCiclo();
    desenharJogo();
  }

  function definirBarra(barra, valor, maximo) {
    const fracao = maximo > 0 ? Math.max(0, Math.min(1, valor / maximo)) : 0;
    barra.style.setProperty('--p', String(fracao));
    barra.setAttribute('aria-valuenow', String(Math.round(fracao * 100)));
  }

  function desenharNav() {
    const j = estado.dados.jogador;
    $('#nav-nivel-texto').textContent = `Nível ${j.nivel}`;
    definirBarra($('#nav-barra'), j.no_nivel, j.do_nivel);
    $('#nav-barra').setAttribute('aria-valuetext', `${j.no_nivel} de ${j.do_nivel} XP`);
    const dias = j.sequencia === 1 ? '1 dia' : `${j.sequencia} dias`;
    const seq = $('#nav-sequencia');
    seq.setAttribute('aria-label', `Sequência: ${dias}`);
    seq.replaceChildren(el('span', { class: 'nav__prefixo', texto: 'Sequência: ', 'aria-hidden': 'true' }), el('span', { 'aria-hidden': 'true', texto: dias }));
  }

  function textoDaTarefa(t) {
    const detalhes = [];
    if (t.hora) detalhes.push(el('span', { texto: t.hora }));
    if (t.tipo === 'evento') detalhes.push(el('span', { texto: 'evento' }));
    if (t.tipo === 'nota') detalhes.push(el('span', { texto: 'nota' }));
    if (t.tipo === 'tarefa') {
      if (t.rotina) detalhes.push(el('span', { texto: 'rotina' }));
      else if (t.dificuldade) detalhes.push(el('span', { texto: DIFICULDADES[t.dificuldade] || t.dificuldade }));
      if (t.xp > 0) detalhes.push(el('span', { texto: `${t.xp} XP` }));
      if (t.skill) detalhes.push(el('span', { texto: t.skill }));
    }
    if (t.prioridade) detalhes.push(el('span', { class: 'destaque', texto: 'prioridade' }));
    if (t.repete) detalhes.push(el('span', { texto: 'repete' }));
    if (t.externo) detalhes.push(el('span', { texto: 'do Google Agenda' }));
    if (t.estado === 'cancelado') detalhes.push(el('span', { texto: 'cancelada' }));
    if (t.estado === 'migrado') detalhes.push(el('span', { texto: 'migrada' }));
    return detalhes;
  }

  function linhaDaTarefa(t) {
    const feita = t.estado === 'feito';
    const encerrada = t.estado === 'cancelado' || t.estado === 'migrado';
    const ehTarefa = t.tipo === 'tarefa' && !t.externo;

    let marca;
    if (ehTarefa) {
      marca = el('button', {
        type: 'button', class: 'tarefa__marca', role: 'checkbox', 'aria-checked': String(feita),
        'aria-label': `Concluir: ${t.titulo}`, onclick: () => agir(t.id, 'feito'),
      }, el('span', { class: 'caixa' }, iconeCheck()));
    } else {
      marca = el('span', { class: 'tarefa__marca tarefa__marca--' + t.tipo, disabled: true },
        el('span', { class: 'tarefa__ponto' }));
    }

    const aberto = estado.menu === t.id;
    const botaoMais = t.externo ? null : el('button', {
      type: 'button', class: 'btn btn--secondary btn--icone tarefa__mais', 'aria-expanded': String(aberto),
      'aria-controls': 'acoes-' + t.id, 'aria-label': `Ações: ${t.titulo}`,
      onclick: () => { estado.menu = aberto ? null : t.id; estado.confirmando = null; desenharHoje(); foco(`[data-mais="${t.id}"]`); },
      'data-mais': t.id,
    }, iconeMais());

    const li = el('li', { class: 'tarefa' + (feita ? ' tarefa--feita' : '') + (encerrada ? ' tarefa--encerrada' : ''), 'data-id': t.id },
      marca,
      el('div', { class: 'tarefa__corpo' },
        el('p', { class: 'tarefa__titulo', texto: t.titulo }),
        el('p', { class: 'tarefa__detalhes' }, textoDaTarefa(t))),
      botaoMais);

    if (aberto && !t.externo) {
      if (estado.confirmando === t.id) {
        li.append(el('div', { class: 'confirma', id: 'acoes-' + t.id },
          el('p', { texto: t.repete ? `Apagar “${t.titulo}” e todas as repetições?` : `Apagar “${t.titulo}”?` }),
          el('button', { type: 'button', class: 'btn btn--secondary btn--pequeno', onclick: () => apagar(t.id), 'data-confirmar': t.id, texto: 'Sim, apagar' }),
          el('button', { type: 'button', class: 'btn btn--secondary btn--pequeno', onclick: () => { estado.confirmando = null; desenharHoje(); foco(`[data-mais="${t.id}"]`); }, texto: 'Não apagar' })));
      } else {
        const botao = (texto, acao) => el('button', { type: 'button', class: 'btn btn--secondary btn--pequeno', onclick: acao, texto });
        const podeEstado = t.tipo === 'tarefa';
        li.append(el('div', { class: 'acoes', id: 'acoes-' + t.id },
          botao(t.prioridade ? 'Tirar prioridade' : 'Prioridade', () => agir(t.id, 'prioridade')),
          podeEstado && botao('Migrar', () => agir(t.id, 'migrado')),
          podeEstado && botao(t.estado === 'cancelado' ? 'Reabrir' : 'Cancelar', () => agir(t.id, 'cancelado')),
          botao('Apagar', () => { estado.confirmando = t.id; desenharHoje(); foco(`[data-confirmar="${t.id}"]`); })));
      }
    }
    return li;
  }

  function foco(seletor) {
    requestAnimationFrame(() => { const alvo = document.querySelector(seletor); if (alvo) alvo.focus(); });
  }

  function desenharHoje() {
    const d = estado.dados;
    $('#titulo-dia').textContent = d.titulo;
    document.title = `${d.titulo} · Kheiron`;
    const { feitas, total } = d.resumo;
    $('#resumo').textContent = total === 0 ? 'Nenhuma tarefa com XP neste dia.' : `${feitas} de ${total} ${total === 1 ? 'feita' : 'feitas'}`;
    $('#dia-hoje').disabled = d.dia === d.hoje;
    const lista = $('#tarefas');
    lista.replaceChildren(...d.tarefas.map(linhaDaTarefa));
    $('#vazio').hidden = d.tarefas.length > 0;
    lista.hidden = d.tarefas.length === 0;
  }

  function desenharCalendario() {
    const ym = estado.vista;
    const [ano, mes] = ym.split('-').map(Number);
    $('#cal-mes').textContent = `${MESES[mes - 1]} de ${ano}`;
    const dadosDoMes = estado.meses[ym] || {};
    const primeiro = new Date(ano, mes - 1, 1);
    const dias = new Date(ano, mes, 0).getDate();
    const celulas = [];
    for (let i = 0; i < primeiro.getDay(); i++) celulas.push(el('span', { class: 'cal__dia cal__dia--vazio', 'aria-hidden': 'true' }));
    for (let n = 1; n <= dias; n++) {
      const iso = `${ym}-${doisDigitos(n)}`;
      const info = dadosDoMes[iso] || {};
      const hoje = iso === estado.dados.hoje;
      const aberto = iso === estado.dia;
      const rotulo = [`${n} de ${MESES[mes - 1]}`];
      if (hoje) rotulo.push('hoje');
      if (info.tem) rotulo.push('com compromissos');
      if (info.selo === 'seguiu') rotulo.push('plano seguido');
      if (info.selo === 'parcial') rotulo.push('plano seguido em parte');
      celulas.push(el('button', {
        type: 'button', class: 'cal__dia' + (info.tem ? ' cal__dia--tem' : '') + (hoje ? ' cal__dia--hoje' : '') + (aberto ? ' cal__dia--aberto' : ''),
        'aria-label': rotulo.join(', '), 'aria-pressed': String(aberto), onclick: () => carregar(iso, { seguirMes: false }),
      }, el('span', { class: 'cal__num', texto: String(n), 'aria-hidden': 'true' }),
        el('span', { class: 'cal__selo', 'aria-hidden': 'true' }, info.selo ? seloSvg(info.selo) : null)));
    }
    $('#cal-grade').replaceChildren(...celulas);
  }

  function desenharCiclo() {
    const c = estado.dados.ciclo;
    $('#ciclo-meta').textContent = c.completo ? `Ciclo ${c.numero} completo. O próximo começa amanhã.`
      : (c.frentes.length ? `Ciclo ${c.numero}` : 'Nenhuma frente ativa. Cadastre no app, em Configurações, aba Estudo.');
    $('#ciclo-lista').replaceChildren(...c.frentes.map((f) => {
      const barra = el('div', { class: 'barra barra--cheia', role: 'progressbar', 'aria-label': `Progresso de ${f.nome}`, 'aria-valuemin': '0', 'aria-valuemax': '100' },
        el('span', { class: 'barra__preenchida' }));
      definirBarra(barra, Math.min(f.feitos, f.meta), f.meta);
      barra.setAttribute('aria-valuetext', `${Math.min(f.feitos, f.meta)} de ${f.meta} blocos`);
      return el('li', { class: 'frente' },
        el('div', { class: 'frente__topo' },
          el('p', { class: 'frente__nome' }, f.nome, f.nome === c.proxima ? el('span', { class: 'frente__proxima', texto: 'próxima frente' }) : null),
          el('p', { class: 'frente__conta', texto: `${Math.min(f.feitos, f.meta)}/${f.meta}` })),
        barra);
    }));
  }

  function desenharJogo() {
    const j = estado.dados.jogador;
    const par = (nome, valor, unidade, largo) => el('div', { class: largo ? 'jogo__largo' : null },
      el('dt', { texto: nome }), el('dd', null, valor, unidade ? el('span', { class: 'jogo__unidade', texto: ' ' + unidade }) : null));
    const barra = el('div', { class: 'barra', role: 'progressbar', 'aria-label': 'XP neste nível', 'aria-valuemin': '0', 'aria-valuemax': '100' }, el('span', { class: 'barra__preenchida' }));
    definirBarra(barra, j.no_nivel, j.do_nivel);
    const nivel = par('Nível', String(j.nivel), `${j.no_nivel} de ${j.do_nivel} XP`, true);
    nivel.append(barra);
    $('#jogo').replaceChildren(
      nivel,
      par('XP hoje', String(j.xp_hoje)),
      par('Sequência', String(j.sequencia), j.sequencia === 1 ? 'dia' : 'dias'),
      par('Moedas', String(j.moedas)),
      par('Cristais', String(j.cristais)));
  }

  /* ligações fixas */
  function iniciar() {
    $('#dia-anterior').append(iconeEsquerda());
    $('#dia-proximo').append(iconeDireita());
    $('#mes-anterior').append(iconeEsquerda());
    $('#mes-proximo').append(iconeDireita());
    $('#dia-anterior').addEventListener('click', () => carregar(somarDias(estado.dia, -1)));
    $('#dia-proximo').addEventListener('click', () => carregar(somarDias(estado.dia, 1)));
    $('#dia-hoje').addEventListener('click', () => carregar(estado.dados.hoje));
    $('#mes-anterior').addEventListener('click', () => { estado.vista = somarMeses(estado.vista, -1); desenharCalendario(); if (!estado.meses[estado.vista]) carregarMes(estado.vista); });
    $('#mes-proximo').addEventListener('click', () => { estado.vista = somarMeses(estado.vista, 1); desenharCalendario(); if (!estado.meses[estado.vista]) carregarMes(estado.vista); });
    $('#form-nova').addEventListener('submit', adicionar);
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && estado.menu) {
        const id = estado.menu;
        estado.menu = estado.confirmando = null;
        desenharHoje();
        foco(`[data-mais="${id}"]`);
      }
    });
    const recarregar = () => { if (estado.dia && !document.hidden) carregar(estado.dia, { manterVista: true }).catch(() => {}); };
    document.addEventListener('visibilitychange', recarregar);
    setInterval(recarregar, 30000);
    carregar(null).catch(() => {});  // sem data: o servidor diz qual é hoje
  }

  iniciar();
})();
