/* Kheiron web, área Hoje: o dia aberto, o calendário com os selos do plano, o ciclo de estudo e o jogo.
   Todo texto que vem do servidor entra por textContent: os títulos das tarefas são do usuário. */
(() => {
  'use strict';
  const { el, svg, api, pedir, avisar, faixa, datas, ui } = Kheiron;
  const { MESES, doisDigitos, somarDias, mesDe, somarMeses } = datas;
  const DIFICULDADES = { facil: 'fácil', media: 'média', dificil: 'difícil', epica: 'épica' };
  const SVG = 'http://www.w3.org/2000/svg';
  const estado = {
    dia: null, dados: null, vista: null, meses: {}, menu: null, confirmando: null, pedido: 0, enviando: false,
    extras: null, painel: null, editando: null, edicao: null, rolagem: 0, foco: null, focoTimer: null, embalo: false,
  };
  let diaPedido = null;  // a aba Semana deixa aqui o dia que a aba Dia deve abrir
  const $ = (seletor) => document.querySelector(seletor);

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

  /* carregar */
  async function carregar(dia, opcoes) {
    const numero = ++estado.pedido;
    const { ok, dados } = await api(dia ? '/api/dia?d=' + encodeURIComponent(dia) : '/api/dia');
    if (numero !== estado.pedido) return;
    if (!ok) { avisar(dados.erro || 'Não consegui carregar o dia.', 'erro'); return; }
    faixa.esconder();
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
    carregarExtras(numero).catch(() => {});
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
      const { ok, dados } = await api('/api/hoje/nova', {
        dia: estado.dia, texto, skill: $('#nova-skill').value, repete: $('#nova-repete').value,
      });
      if (!ok) { avisar(dados.erro || 'Não deu para adicionar.', 'erro'); return; }
      campo.value = '';
      $('#nova-skill').value = 'auto';
      $('#nova-repete').value = 'nao';
      avisar(dados.recado || (dados.data ? `Tarefa adicionada para ${datas.br(dados.data)}.` : 'Tarefa adicionada.'));
      await carregar(estado.dia, { manterVista: true });
    } finally {
      estado.enviando = false;
      campo.focus();
    }
  }

  /* desenho */
  function desenhar() {
    Kheiron.atualizarJogador(estado.dados.jogador);
    desenharHoje();
    desenharCalendario();
    desenharCiclo();
    desenharJogo();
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
    if (t.estado === 'falhou') detalhes.push(el('span', { texto: '⊗ falhada' }));
    return detalhes;
  }

  function linhaDaTarefa(t) {
    const feita = t.estado === 'feito';
    const encerrada = t.estado === 'cancelado' || t.estado === 'migrado' || t.estado === 'falhou';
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
        t.grupo ? el('span', { class: 'tarefa__grupo tarefa__grupo--' + t.grupo, texto: t.nome_do_grupo,
          title: (t.grupo === 'projeto' ? 'Projeto: ' : 'Tag: ') + t.nome_do_grupo }) : null,
        el('p', { class: 'tarefa__titulo', texto: t.grupo ? t.texto : t.titulo }),
        t.leitura ? el('p', { class: 'tarefa__detalhes' }, '→ ', /^https?:/.test(t.leitura.url)
          ? el('a', { href: t.leitura.url, target: '_blank', rel: 'noopener noreferrer', texto: t.leitura.titulo })
          : t.leitura.titulo) : null,
        el('p', { class: 'tarefa__detalhes' }, textoDaTarefa(t))),
      botaoMais);

    if (estado.editando === t.id && !t.externo) {
      li.append(formularioDeEdicao(t));
    } else if (aberto && !t.externo) {
      if (estado.confirmando === t.id) {
        li.append(el('div', { class: 'confirma', id: 'acoes-' + t.id },
          el('p', { texto: t.repete ? `Apagar “${t.titulo}” e todas as repetições?` : `Apagar “${t.titulo}”?` }),
          el('button', { type: 'button', class: 'btn btn--secondary btn--pequeno', onclick: () => apagar(t.id), 'data-confirmar': t.id, texto: 'Sim, apagar' }),
          el('button', { type: 'button', class: 'btn btn--secondary btn--pequeno', onclick: () => { estado.confirmando = null; desenharHoje(); foco(`[data-mais="${t.id}"]`); }, texto: 'Não apagar' })));
      } else {
        const botao = (texto, acao) => el('button', { type: 'button', class: 'btn btn--secondary btn--pequeno', onclick: acao, texto });
        const podeEstado = t.tipo === 'tarefa';
        li.append(el('div', { class: 'acoes', id: 'acoes-' + t.id },
          botao('Editar', () => abrirEdicao(t)),
          podeEstado && botao('Dificuldade: ' + (t.rotina ? 'rotina' : (DIFICULDADES[t.dificuldade] || 'fácil')), () => ciclarDificuldade(t)),
          podeEstado && botao('Focar 5 min', () => iniciarFoco(t.titulo)),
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
    if (d.leitura) $('#resumo').textContent += ` · ${d.leitura}`;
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
      Kheiron.ui.definirBarra(barra, Math.min(f.feitos, f.meta), f.meta);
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
    Kheiron.ui.definirBarra(barra, j.no_nivel, j.do_nivel);
    const nivel = par('Nível', String(j.nivel), `${j.no_nivel} de ${j.do_nivel} XP`, true);
    nivel.append(barra);
    $('#jogo').replaceChildren(
      nivel,
      par('XP hoje', String(j.xp_hoje)),
      par('Sequência', String(j.sequencia), j.sequencia === 1 ? 'dia' : 'dias'),
      par('Moedas', String(j.moedas)),
      par('Cristais', String(j.cristais)));
  }

  /* ---------- ações novas da aba Dia ---------- */
  const opcoes = (lista) => lista.map(([valor, texto]) => el('option', { value: valor, texto }));

  async function ciclarDificuldade(t) {
    const d = await pedir('/api/hoje/dificuldade', { id: t.id, dia: estado.dia });
    if (!d) return;
    avisar('Dificuldade: ' + (DIFICULDADES[d.dificuldade] || d.dificuldade) + '.');
    estado.menu = null;
    await carregar(estado.dia, { manterVista: true });
  }

  async function abrirEdicao(t) {
    const d = await pedir('/api/hoje/editar?id=' + encodeURIComponent(t.id));
    if (!d) return;
    estado.editando = t.id;
    estado.edicao = { texto: d.texto, skill: d.skill, repete: d.repete };
    estado.menu = estado.confirmando = null;
    desenharHoje();
    foco('[data-edit="texto"]');
  }

  function cancelarEdicao() {
    const id = estado.editando;
    estado.editando = estado.edicao = null;
    desenharHoje();
    if (id) foco(`[data-mais="${id}"]`);
  }

  async function salvarEdicao(t) {
    const e = estado.edicao;
    if (!e.texto.trim()) { avisar('Escreva a tarefa.', 'erro'); foco('[data-edit="texto"]'); return; }
    const d = await pedir('/api/hoje/editar', { id: t.id, texto: e.texto, skill: e.skill, repete: e.repete });
    if (!d) return;
    avisar('Tarefa salva.');
    estado.editando = estado.edicao = null;
    await carregar(estado.dia, { manterVista: true });
    foco(`[data-mais="${t.id}"]`);
  }

  function formularioDeEdicao(t) {
    const x = estado.extras || { skills: [], repeticoes: [['nao', 'Uma vez']] };
    const e = estado.edicao;
    const texto = ui.campo({ rotulo: 'Editar tarefa', valor: e.texto, maxlength: 200,
      dica: 'Mesma escrita do campo de nova tarefa: * prioridade, - nota, 14:30 hora, !media dificuldade, #skill.' });
    texto.input.setAttribute('data-edit', 'texto');
    texto.input.addEventListener('input', () => { e.texto = texto.input.value; });
    const skill = ui.seletor({ rotulo: 'Skill', opcoes: [['auto', 'Sem skill (ou a do texto)'], ...x.skills], valor: e.skill });
    skill.select.addEventListener('change', () => { e.skill = skill.select.value; });
    const repete = ui.seletor({ rotulo: 'Repetição', opcoes: x.repeticoes, valor: e.repete });
    repete.select.addEventListener('change', () => { e.repete = repete.select.value; });
    return el('form', { class: 'formulario hoje-edicao', onsubmit: (ev) => { ev.preventDefault(); salvarEdicao(t); } },
      texto.raiz,
      el('div', { class: 'hoje-opcoes' }, skill.raiz, repete.raiz),
      ui.linha(ui.botao('Salvar', { tipo: 'submit', pequeno: true }), ui.botao('Cancelar', { pequeno: true, onclick: cancelarEdicao })));
  }

  /* extras: lembretes, pendências, próximos dias, foco */
  async function carregarExtras(numero) {
    const dados = await pedir('/api/hoje/extras?d=' + encodeURIComponent(estado.dia));
    if (!dados || (numero !== undefined && numero !== estado.pedido) || !$('#hoje-pend')) return;
    estado.extras = dados;
    preencherOpcoes();
    desenharExtras();
    sincronizarFoco(dados.foco);
  }

  function preencherOpcoes() {
    const x = estado.extras;
    const skill = $('#nova-skill'), repete = $('#nova-repete');
    const vs = skill.value, vr = repete.value;
    skill.replaceChildren(...opcoes([['auto', 'Automática'], ['nenhuma', 'Sem skill'], ...x.skills]));
    repete.replaceChildren(...opcoes(x.repeticoes));
    skill.value = vs || 'auto';
    repete.value = vr || 'nao';
  }

  function desenharExtras() {
    const x = estado.extras;
    const lem = $('#hoje-lembretes');
    lem.hidden = x.lembretes.length === 0;
    lem.replaceChildren(...x.lembretes.map((t) => el('p', { class: 'hoje-lembrete' }, el('span', { class: 'hoje-lembrete__rotulo', texto: 'Não esqueça · ' }), t)));

    $('#hoje-pend').hidden = x.pendencias.length === 0;
    $('#hoje-pend-meta').textContent = x.pendencias.length === 1 ? '1 tarefa ficou para trás.' : `${x.pendencias.length} tarefas ficaram para trás.`;
    $('#hoje-pend-lista').replaceChildren(...x.pendencias.map((p) => el('li', { class: 'hoje-linha' },
      el('div', { class: 'hoje-linha__texto' },
        el('p', { class: 'hoje-linha__titulo', texto: p.titulo }),
        el('p', { class: 'hoje-linha__meta', texto: p.curta })),
      ui.botao('Trazer', { pequeno: true, aria: `Trazer para hoje: ${p.titulo}`, onclick: () => trazer(p) }))));

    const notas = x.anotacoes || [];
    $('#hoje-notas').hidden = notas.length === 0;
    $('#hoje-notas-lista').replaceChildren(...notas.map((a) => el('li', { class: 'hoje-linha' },
      el('div', { class: 'hoje-linha__texto' },
        el('p', { class: 'hoje-linha__titulo', texto: a.texto }),
        el('p', { class: 'hoje-linha__meta', texto: [a.projeto && `Projeto ${a.projeto}`, datas.br(a.dia)].filter(Boolean).join(' · ') })),
      ui.botao('Tarefa', { pequeno: true, aria: `Levar para o campo: ${a.texto}`, onclick: () => usarAnotacao(a, true) }),
      ui.botao('Apagar', { pequeno: true, aria: `Apagar a anotação: ${a.texto}`, onclick: () => usarAnotacao(a, false) }))));

    $('#hoje-prox-titulo').textContent = `Próximos ${x.dias_a_frente} dias`;
    $('#hoje-prox-vazio').hidden = x.proximos.length > 0;
    $('#hoje-prox-lista').hidden = x.proximos.length === 0;
    $('#hoje-prox-lista').replaceChildren(...x.proximos.map((p) => el('li', null,
      el('button', { type: 'button', class: 'hoje-proximo', onclick: () => carregar(p.dia, { seguirMes: true }),
        'aria-label': `${p.titulo}, ${p.curta}${p.hora ? ' às ' + p.hora : ''}. Abrir o dia.` },
        el('span', { class: 'hoje-proximo__quando', texto: p.curta + (p.hora ? ' ' + p.hora : '') }),
        el('span', { class: 'hoje-proximo__titulo', texto: p.titulo })))));
  }

  async function usarAnotacao(a, paraOCampo) {
    const { ok, dados } = await api('/api/hoje/anotacao/apagar', { id: a.id });
    if (!ok) { avisar(dados.erro || 'Não deu para mexer na anotação.', 'erro'); return; }
    if (paraOCampo) {
      const campo = $('#nova-texto');
      campo.value = a.projeto ? `${a.projeto}: ${a.texto}` : a.texto;
      campo.focus();
      avisar('No campo: ajuste e dê Enter para virar tarefa.');
    } else avisar('Anotação apagada.');
    await carregarExtras();
  }

  async function trazer(p) {
    const { ok, dados } = await api('/api/estado', { id: p.id, dia: p.dia, estado: 'migrado' });
    if (!ok) { avisar(dados.erro || 'Não deu para trazer.', 'erro'); return; }
    avisar('Trazida para hoje.');
    await carregar(estado.dia, { manterVista: true });
  }

  async function trazerTodas() {
    const d = await pedir('/api/hoje/migrar-pendentes', {});
    if (!d) return;
    avisar(d.migradas === 1 ? '1 tarefa trazida para hoje.' : `${d.migradas} tarefas trazidas para hoje.`);
    await carregar(estado.dia, { manterVista: true });
  }

  /* foco de 5 minutos: o servidor guarda o começo, o navegador só conta */
  function sincronizarFoco(f) {
    clearInterval(estado.focoTimer);
    estado.focoTimer = null;
    estado.foco = f.ativo ? { fim: Date.now() + f.resta * 1000, nome: f.nome } : null;
    estado.embalo = f.embalo;
    if (estado.foco) estado.focoTimer = setInterval(tiqueDoFoco, 500);
    desenharFoco();
    if (estado.foco && f.resta <= 0) tiqueDoFoco();
  }

  function desenharFoco() {
    const botao = $('#hoje-foco-botao'), texto = $('#hoje-foco-texto');
    if (!botao) return;
    botao.textContent = estado.foco ? 'Parar o foco' : 'Começar · 5 min';
    const f = estado.foco;
    if (f) {
      const resta = Math.max(0, Math.ceil((f.fim - Date.now()) / 1000));
      texto.textContent = `${Math.floor(resta / 60)}:${String(resta % 60).padStart(2, '0')} em “${f.nome.slice(0, 40)}”`;
    } else if (estado.embalo) {
      texto.textContent = 'Você arrancou! Conclua algo nos próximos 30 min e ganhe combo.';
    } else {
      texto.textContent = '';
    }
    texto.hidden = !texto.textContent;
  }

  function tiqueDoFoco() {
    if (!estado.foco) return;
    if (estado.foco.fim - Date.now() > 0) { desenharFoco(); return; }
    clearInterval(estado.focoTimer);
    estado.focoTimer = null;
    concluirFoco(true);
  }

  async function concluirFoco(tentarDeNovo) {
    const { ok, status, dados } = await api('/api/hoje/foco/concluir', {});
    if (!ok && status === 409 && tentarDeNovo) { setTimeout(() => concluirFoco(false), 3000); return; }
    estado.foco = null;
    if (!ok) { avisar(dados.erro || 'Não deu para fechar o foco.', 'erro'); desenharFoco(); return; }
    estado.embalo = true;
    for (const texto of dados.avisos || []) avisar(texto, 'ganho');
    desenharFoco();
  }

  async function iniciarFoco(nome) {
    const d = await pedir('/api/hoje/foco/iniciar', { nome });
    if (!d) return;
    estado.menu = null;
    desenharHoje();
    sincronizarFoco({ ativo: true, resta: d.resta, nome: d.nome, embalo: false });
  }

  async function alternarFoco() {
    if (estado.foco) {
      await pedir('/api/hoje/foco/parar', {});
      sincronizarFoco({ ativo: false, resta: 0, nome: '', embalo: false });
      avisar('Sem problema. Quando der, tente de novo.');
      return;
    }
    await iniciarFoco('qualquer tarefa');
  }

  /* painéis: sugerir tarefas, atividade do dia, novo evento */
  function marcarBotoes() {
    document.querySelectorAll('[data-painel]').forEach((b) => b.setAttribute('aria-expanded', String(b.dataset.painel === estado.painel)));
  }

  function fecharPainel() {
    const nome = estado.painel;
    estado.painel = null;
    $('#hoje-painel').replaceChildren();
    marcarBotoes();
    if (nome) foco(`[data-painel="${nome}"]`);
  }

  function alternarPainel(nome) {
    if (estado.painel === nome) { fecharPainel(); return; }
    estado.painel = nome;
    estado.rolagem = 0;
    desenharPainel();
  }

  async function desenharPainel() {
    const alvo = $('#hoje-painel');
    const nome = estado.painel;
    marcarBotoes();
    if (!nome) { alvo.replaceChildren(); return; }
    const cartao = nome === 'gerador' ? await painelDoGerador() : nome === 'atividade' ? painelDaAtividade() : painelDoEvento();
    if (estado.painel !== nome || !$('#hoje-painel')) return;
    if (!cartao) { estado.painel = null; marcarBotoes(); alvo.replaceChildren(); return; }
    alvo.replaceChildren(cartao);
  }

  async function painelDoGerador() {
    const d = await pedir(`/api/hoje/gerador?d=${encodeURIComponent(estado.dia)}&rolagem=${estado.rolagem}`);
    if (!d) return null;
    const quando = d.dia === estado.dados.hoje ? 'hoje' : datas.br(d.dia).slice(0, 5);
    const lista = d.sugestoes.length
      ? el('ul', { class: 'hoje-sugestoes' }, d.sugestoes.map((s, i) => el('li', null,
        el('button', { type: 'button', class: 'btn btn--secondary hoje-sugestao', onclick: () => aceitarSugestao(i) },
          el('span', { class: 'hoje-sugestao__titulo', texto: s.titulo }),
          el('span', { class: 'hoje-sugestao__meta', texto: `${s.marca} · ${s.skill} · ${s.motivo}` })))))
      : ui.vazio('Nenhuma sugestão agora. Tente sortear outras.');
    return ui.cartao('Sugerir tarefas', el('p', { class: 'meta', texto: `Clique para anotar em ${quando}.` }), lista,
      ui.linha(ui.botao('Sortear outras', { onclick: () => { estado.rolagem++; desenharPainel(); } }), ui.botao('Fechar', { onclick: fecharPainel })));
  }

  async function aceitarSugestao(indice) {
    const r = await pedir('/api/hoje/gerador/aceitar', { dia: estado.dia, rolagem: estado.rolagem, indice });
    if (!r) { desenharPainel(); return; }
    avisar('Tarefa anotada.');
    await carregar(r.dia, { manterVista: r.dia === estado.dia, seguirMes: r.dia !== estado.dia });
    desenharPainel();
  }

  function painelDaAtividade() {
    const a = estado.extras && estado.extras.atividade;
    if (!a) return null;
    return ui.cartao('Atividade do dia',
      el('p', { class: 'meta', texto: 'Atividade de hoje · ' + (a.seria ? 'séria' : 'leve') }),
      el('p', { class: 'hoje-atividade', texto: a.titulo }),
      ui.linha(ui.botao(a.ja_esta ? 'Já está no dia' : 'Anotar em hoje', { desabilitado: a.ja_esta, onclick: aceitarAtividade }),
        ui.botao('Fechar', { onclick: fecharPainel })));
  }

  async function aceitarAtividade() {
    const d = await pedir('/api/hoje/atividade/aceitar', {});
    if (!d) return;
    avisar('Atividade anotada em hoje.');
    await carregar(estado.dados.hoje, { seguirMes: true });
    await carregarExtras();
    desenharPainel();
  }

  function painelDoEvento() {
    const x = estado.extras;
    if (!x) return null;
    const titulo = ui.campo({ rotulo: 'Nome do evento', placeholder: 'ex.: confraternização da turma', maxlength: 200, obrigatorio: true });
    const data = ui.campo({ rotulo: 'Data', tipo: 'date', valor: estado.dia, obrigatorio: true });
    const hora = ui.campo({ rotulo: 'Hora (opcional)', placeholder: '19:00', maxlength: 10 });
    const ocasiao = ui.seletor({ rotulo: 'Ocasião (o traje)', opcoes: [['', 'Não definida'], ...x.ocasioes] });
    const antes = ui.seletor({ rotulo: 'Avisar', opcoes: x.avisos_antes.map(([d, n]) => [String(d), n.charAt(0).toUpperCase() + n.slice(1)]), valor: '0' });
    ocasiao.select.addEventListener('change', () => {  // ocasião mais formal pede mais tempo de preparo
      const dias = x.ocasioes_avisar[ocasiao.select.value];
      if (dias !== undefined) antes.select.value = String(dias);
    });
    const ano = ui.caixa({ rotulo: 'Repetir todo ano' });
    const marcas = x.pessoas.map((nome) => ({ nome, caixa: ui.caixa({ rotulo: nome }) }));
    const outras = ui.campo({ rotulo: 'Outras pessoas', placeholder: 'separe por vírgula', maxlength: 300 });
    async function enviar() {
      const corpo = {
        titulo: titulo.input.value, data: data.input.value, hora: hora.input.value, ocasiao: ocasiao.select.value,
        pessoas: marcas.filter((m) => m.caixa.input.checked).map((m) => m.nome), outras: outras.input.value,
        repete: ano.input.checked ? 'ano' : '', avisar: Number(antes.select.value),
      };
      const r = await pedir('/api/hoje/evento', corpo);
      if (!r) return;
      avisar(`Marcado: ${corpo.titulo.trim()} em ${datas.br(r.dia).slice(0, 5)}.`);
      for (const texto of r.avisos || []) avisar(texto);
      estado.painel = null;
      $('#hoje-painel').replaceChildren();
      marcarBotoes();
      await carregar(r.dia, { seguirMes: true });
      foco('[data-painel="evento"]');
    }
    return ui.cartao('Marcar evento', el('form', { class: 'formulario hoje-evento', onsubmit: (ev) => { ev.preventDefault(); enviar(); } },
      titulo.raiz,
      el('div', { class: 'hoje-opcoes' }, data.raiz, hora.raiz),
      el('div', { class: 'hoje-opcoes' }, ocasiao.raiz, antes.raiz),
      ano.raiz,
      marcas.length ? el('fieldset', { class: 'hoje-pessoas' }, el('legend', { class: 'rotulo', texto: 'Quem estará lá' }), marcas.map((m) => m.caixa.raiz)) : null,
      outras.raiz,
      ui.linha(ui.botao('Marcar', { tipo: 'submit' }), ui.botao('Fechar', { onclick: fecharPainel }))));
  }

  function construirFerramentas() {
    const botaoDePainel = (nome, texto) => el('button', { type: 'button', class: 'btn btn--secondary', 'data-painel': nome, 'aria-expanded': 'false',
      'aria-controls': 'hoje-painel', onclick: () => alternarPainel(nome), texto });
    return [
      el('div', { class: 'hoje-lembretes', id: 'hoje-lembretes', hidden: true }),
      el('div', { class: 'hoje-ferramentas', role: 'group', 'aria-label': 'Ferramentas do dia' },
        el('button', { type: 'button', class: 'btn btn--secondary', id: 'hoje-foco-botao', onclick: alternarFoco, texto: 'Começar · 5 min' }),
        botaoDePainel('gerador', 'Sugerir tarefas'), botaoDePainel('atividade', 'Atividade do dia'), botaoDePainel('evento', 'Marcar evento')),
      el('p', { class: 'hoje-foco', id: 'hoje-foco-texto', role: 'timer', hidden: true }),
      el('div', { id: 'hoje-painel', class: 'hoje-painel' }),
    ];
  }

  function construirCartoes() {
    const pend = el('section', { class: 'cartao', id: 'hoje-pend', 'aria-labelledby': 'hoje-pend-titulo', hidden: true },
      el('h2', { class: 'h2', id: 'hoje-pend-titulo', texto: 'Pendências' }),
      el('p', { class: 'meta', id: 'hoje-pend-meta' }),
      el('ul', { class: 'hoje-linhas', id: 'hoje-pend-lista' }),
      ui.botao('Trazer todas para hoje', { onclick: trazerTodas }));
    const notas = el('section', { class: 'cartao', id: 'hoje-notas', 'aria-labelledby': 'hoje-notas-titulo', hidden: true },
      el('h2', { class: 'h2', id: 'hoje-notas-titulo', texto: 'Para organizar' }),
      el('p', { class: 'meta', texto: 'Anotado com “> texto” no campo. “> PROJETO: texto” comenta um projeto.' }),
      el('ul', { class: 'hoje-linhas', id: 'hoje-notas-lista' }));
    const prox = el('section', { class: 'cartao', 'aria-labelledby': 'hoje-prox-titulo' },
      el('h2', { class: 'h2', id: 'hoje-prox-titulo', texto: 'Próximos 14 dias' }),
      el('ul', { class: 'hoje-linhas', id: 'hoje-prox-lista', hidden: true }),
      el('p', { class: 'vazio', id: 'hoje-prox-vazio', texto: 'Nada marcado à frente.' }));
    return [pend, notas, prox];
  }

  /* ligações fixas */
  function montar(raiz) {
    estado.dia = estado.dados = estado.vista = estado.menu = estado.confirmando = null;
    estado.meses = {}; estado.pedido = 0; estado.enviando = false;
    estado.extras = estado.painel = estado.editando = estado.edicao = estado.foco = estado.focoTimer = null;
    estado.rolagem = 0; estado.embalo = false;
    raiz.append(document.getElementById('tpl-hoje').content.cloneNode(true));
    $('#resumo').after(...construirFerramentas());
    $('#titulo-ciclo').closest('section').before(...construirCartoes());
    // nova tarefa: skill e repetição (as opções completas chegam com os extras)
    const novaLinha = $('#form-nova .novo__linha');
    novaLinha.after(el('div', { class: 'hoje-opcoes hoje-opcoes--nova' },
      el('div', { class: 'grupo' }, el('label', { class: 'rotulo', for: 'nova-skill', texto: 'Skill' }),
        el('select', { class: 'campo', id: 'nova-skill' }, opcoes([['auto', 'Automática']]))),
      el('div', { class: 'grupo' }, el('label', { class: 'rotulo', for: 'nova-repete', texto: 'Repetição' }),
        el('select', { class: 'campo', id: 'nova-repete' }, opcoes([['nao', 'Uma vez']])))));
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
    const aoTeclar = (e) => {
      if (e.key === 'Escape' && estado.editando) { cancelarEdicao(); return; }
      if (e.key === 'Escape' && estado.menu) {
        const id = estado.menu;
        estado.menu = estado.confirmando = null;
        desenharHoje();
        foco(`[data-mais="${id}"]`);
      }
    };
    const recarregar = () => { if (estado.dia && !document.hidden && !estado.editando && estado.painel !== 'evento') carregar(estado.dia, { manterVista: true }).catch(() => {}); };
    document.addEventListener('keydown', aoTeclar);
    document.addEventListener('visibilitychange', recarregar);
    const relogio = setInterval(recarregar, 30000);
    const abrir = diaPedido;
    diaPedido = null;
    carregar(abrir).catch(() => {});  // sem data: o servidor diz qual é hoje
    return () => {  // ao sair da aba: solta o que prendeu no documento
      document.removeEventListener('keydown', aoTeclar);
      document.removeEventListener('visibilitychange', recarregar);
      clearInterval(relogio);
      clearInterval(estado.focoTimer);
      estado.pedido++;
    };
  }

  /* ---------- Planejar (manhã) e Balanço (20h) ---------- */
  const SELOS = { seguiu: 'Plano seguido', parcial: 'Plano seguido em parte', '': 'Sem selo' };
  const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;

  function seletorDeHumor(humores, inicial, aoMudar) {
    const nome = Kheiron.novoId('humor');
    return el('fieldset', { class: 'hoje-humor' },
      el('legend', { class: 'rotulo', texto: 'Humor' }),
      el('div', { class: 'hoje-humor__opcoes' }, humores.map((h, n) => {
        const input = el('input', { type: 'radio', name: nome, value: String(n + 1), class: 'so-leitor', checked: n + 1 === inicial });
        input.addEventListener('change', () => aoMudar(n + 1));
        return el('label', { class: 'hoje-humor__op' }, input, el('span', { texto: h }));
      })));
  }

  // Lista de itens "texto + categoria" com campo para acrescentar; `itens` é alterado no lugar.
  function editorDeItens(categorias, itens, aoMudar, placeholder) {
    const nomes = Object.fromEntries(categorias.map(([c, n]) => [c, n.split(' (')[0]]));
    const texto = ui.campo({ rotulo: 'Item', placeholder, maxlength: 200 });
    const categoria = ui.seletor({ rotulo: 'Categoria', opcoes: categorias, valor: 'relevante' });
    const lista = el('ul', { class: 'hoje-itens', 'aria-label': 'Itens' });
    function desenhar() {
      lista.hidden = itens.length === 0;
      lista.replaceChildren(...itens.map(([t, c], n) => el('li', { class: 'hoje-item' },
        el('span', { class: 'hoje-item__cat', texto: nomes[c] || c }),
        el('span', { class: 'hoje-item__texto', texto: t }),
        ui.botao('Remover', { pequeno: true, aria: `Remover: ${t}`, onclick: () => { itens.splice(n, 1); desenhar(); aoMudar(); texto.input.focus(); } }))));
    }
    function adicionar() {
      const t = texto.input.value.trim();
      if (!t) { texto.input.focus(); return false; }
      itens.push([t.slice(0, 200), categoria.select.value]);
      texto.input.value = '';
      desenhar();
      aoMudar();
      texto.input.focus();
      return true;
    }
    texto.input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); adicionar(); } });
    desenhar();
    return {
      desenhar, adicionar, pendente: () => texto.input.value.trim(),
      raiz: el('div', { class: 'hoje-editor' },
        el('div', { class: 'hoje-editor__linha' }, texto.raiz, categoria.raiz, ui.botao('Adicionar', { onclick: adicionar })), lista),
    };
  }

  function montarDiario(modo) {
    return async function (raiz) {
      let vivo = true;
      let resultado = null;
      const rascunho = { humor: 3, frase: '', itens: null };

      async function carregarTudo() {
        const d = await pedir(modo.rota);
        if (!d || !vivo) return;
        Kheiron.recarregarJogador();
        const anterior = d.feito || {};
        rascunho.humor = anterior.humor || 3;
        rascunho.frase = anterior[modo.campo] || anterior.como_foi || anterior.intencao || '';
        rascunho.itens = modo.propostas ? d.propostas.map((p) => [...p]) : [];
        desenhar(d);
      }

      function desenhar(d) {
        let rolagem = 0;
        const itens = rascunho.itens;
        const limites = el('p', { class: 'hoje-limites', role: 'status' });
        const editor = editorDeItens(d.categorias, itens, atualizarLimites, modo.exemplo);
        function atualizarLimites() {
          const comXp = itens.filter(([, c]) => c !== 'rotina').length;
          const importantes = itens.filter(([, c]) => c === 'importante').length;
          let texto, passou;
          if (modo.propostas) {
            texto = `${comXp} de ${d.limites.planejado} quests com XP · ${importantes} de ${d.limites.importantes} importantes`;
            passou = comXp > d.limites.planejado || importantes > d.limites.importantes;
            if (passou) texto += ' · o que passar do limite vira média ou rotina';
          } else {
            const cabem = Math.max(0, d.limites.retroativo - d.lancadas);
            texto = `${comXp} quests com XP · cabem ${cabem} hoje (${d.lancadas} já lançadas) · importante: até ${d.limites.importante}`;
            passou = comXp > cabem || importantes > d.limites.importante;
            if (passou) texto += ' · o que passar do limite vira média ou nota';
          }
          limites.textContent = texto;
          limites.classList.toggle('hoje-limites--passou', passou);
        }
        atualizarLimites();

        const frase = el('textarea', { class: 'campo', rows: '3', maxlength: '500', id: 'hoje-frase' });
        frase.value = rascunho.frase;
        frase.addEventListener('input', () => { rascunho.frase = frase.value; });

        const ideias = el('div', { class: 'hoje-ideias' });
        async function gerarIdeias(focar) {
          const r = await pedir('/api/hoje/ideias', { rolagem, itens });
          if (!r || !vivo) return;
          ideias.replaceChildren(
            el('p', { class: 'meta', texto: r.ideias.length ? 'Clique numa ideia para pôr no plano.' : 'Sem ideias novas agora.' }),
            r.ideias.length ? el('ul', { class: 'hoje-sugestoes' }, r.ideias.map((x) => el('li', null,
              el('button', { type: 'button', class: 'btn btn--secondary hoje-sugestao', onclick: () => { itens.push([x.titulo, x.categoria]); editor.desenhar(); atualizarLimites(); gerarIdeias(true); } },
                el('span', { class: 'hoje-sugestao__titulo', texto: `+ ${x.titulo}` }),
                el('span', { class: 'hoje-sugestao__meta', texto: `${x.skill} · ${x.motivo}` }))))) : null,
            ui.botao('Outras ideias', { onclick: () => { rolagem++; gerarIdeias(true); } }));
          if (focar) { const alvo = ideias.querySelector('.hoje-sugestao') || ideias.querySelector('.btn'); if (alvo) alvo.focus(); }
        }

        const aviso = el('p', { class: 'hoje-aviso', role: 'status' });
        const salvarBotao = ui.botao(modo.botao, { primario: true, tipo: 'submit' });
        async function salvar() {
          if (editor.pendente()) editor.adicionar();
          salvarBotao.disabled = true;
          aviso.textContent = '';
          try {
            const r = await pedir(modo.rota, { humor: rascunho.humor, [modo.campo]: rascunho.frase, itens });
            if (!r || !vivo) return;
            Kheiron.mostrarGanho(r);
            avisar(modo.salvo);
            resultado = r;
            await carregarTudo();
            window.scrollTo(0, 0);
          } finally {
            salvarBotao.disabled = false;
          }
        }
        async function depois(acao) {
          const r = await pedir('/api/hoje/adiar', { tipo: modo.tipo, acao });
          if (!r) return;
          avisar(acao === 'adiar' ? 'Combinado: pergunto de novo em 30 minutos.' : 'Tudo bem, hoje não.');
          Kheiron.irPara('hoje', 'dia');
        }

        const feito = d.feito;
        raiz.replaceChildren(
          el('div', { class: 'hoje-diario' },
            el('h1', { class: 'titulo', texto: modo.titulo }),
            el('p', { class: 'resumo', texto: `${d.titulo}. ${modo.pergunta(d.feitas)}` }),
            resultado ? cartaoDeResultado(resultado, modo, d) : null,
            feito ? el('p', { class: 'hoje-nota', texto: modo.jaFeito(feito) }) : null,
            modo.lembretes && d.lembretes.length ? el('div', { class: 'hoje-lembretes' }, d.lembretes.map((t) => el('p', { class: 'hoje-lembrete' }, el('span', { class: 'hoje-lembrete__rotulo', texto: 'Não esqueça · ' }), t))) : null,
            modo.selo ? cartaoDoSelo(d) : null,
            el('form', { class: 'formulario hoje-form', onsubmit: (ev) => { ev.preventDefault(); salvar(); } },
              seletorDeHumor(d.humores, rascunho.humor, (n) => { rascunho.humor = n; }),
              el('div', { class: 'grupo' }, el('label', { class: 'rotulo', for: 'hoje-frase', texto: modo.perguntaFrase }), frase),
              el('div', { class: 'hoje-secao' },
                el('h2', { class: 'h2', texto: modo.secao }),
                el('p', { class: 'dica', texto: d.regras }),
                modo.propostas ? el('p', { class: 'dica', texto: 'Já vieram sugestões do ciclo de estudo e da atividade do dia. Tire o que não quiser.' }) : null,
                limites, editor.raiz),
              modo.propostas ? el('div', { class: 'hoje-secao' }, ui.botao('Gerar ideias de tarefas', { onclick: () => gerarIdeias(true) }), ideias) : null,
              aviso,
              ui.linha(salvarBotao, ui.botao('Depois (30 min)', { onclick: () => depois('adiar') }), ui.botao('Hoje não', { onclick: () => depois('dispensar') })))));
      }

      await carregarTudo();
      return () => { vivo = false; };
    };
  }

  function cartaoDoSelo(d) {
    const texto = !d.planejou ? 'Você não planejou de manhã, então o dia não tem selo.'
      : d.selo === 'seguiu' ? 'Você seguiu o plano de hoje: tudo o que planejou foi feito.'
        : d.selo === 'parcial' ? 'Você seguiu o plano em parte: algumas tarefas planejadas ainda estão por fazer.'
          : 'Ainda nada do plano foi feito.';
    return el('div', { class: 'hoje-selo' }, d.selo ? seloSvg(d.selo) : null,
      el('p', null, el('span', { class: 'hoje-selo__nome', texto: SELOS[d.selo || ''] + '. ' }), texto));
  }

  function cartaoDeResultado(r, modo, d) {
    const partes = [modo.resultado(r)];
    return ui.cartao(modo.salvo,
      el('p', { texto: partes[0] }),
      r.selo !== undefined && modo.selo ? el('p', { class: 'meta', texto: `Selo do dia: ${SELOS[r.selo || ''].toLowerCase()}.` }) : null,
      (r.avisos || []).length ? el('ul', { class: 'hoje-avisos' }, r.avisos.map((t) => el('li', { texto: t }))) : null,
      ui.linha(el('a', { class: 'btn btn--secondary', href: '#/hoje/dia', texto: 'Ver o dia' })));
  }

  const MODO_PLANEJAR = {
    tipo: 'planejar', rota: '/api/hoje/planejar', titulo: 'Como vai ser o dia?', campo: 'intencao', botao: 'Planejar o dia',
    salvo: 'Dia planejado.', propostas: true, lembretes: true, selo: false,
    pergunta: (n) => `Já há ${plural(n, 'item feito', 'itens feitos')} hoje. Como você acordou?`,
    perguntaFrase: 'Em uma frase: qual é a intenção do dia?', secao: 'O que você planeja fazer hoje?',
    exemplo: 'ex.: estudar topografia !dificil #geografia',
    jaFeito: (f) => `Você já planejou hoje (humor ${f.humor} de 5). O que acrescentar agora entra no plano; o que já está na agenda não duplica.`,
    resultado: (r) => r.criadas ? `${plural(r.criadas, 'tarefa entrou', 'tarefas entraram')} na agenda de hoje.` : 'Nada novo entrou na agenda.',
  };
  const MODO_BALANCO = {
    tipo: 'balanco', rota: '/api/hoje/balanco', titulo: 'Como foi o dia?', campo: 'como_foi', botao: 'Salvar o dia',
    salvo: 'Dia salvo.', propostas: false, lembretes: false, selo: true,
    pergunta: (n) => `${plural(n, 'item feito', 'itens feitos')} hoje. Marque o humor e lance o que não anotou.`,
    perguntaFrase: 'Em uma frase: o que marcou o dia?', secao: 'O que ficou de fora?',
    exemplo: 'ex.: li o capítulo 3 de Topografia #geografia',
    jaFeito: (f) => `Você já respondeu o balanço de hoje (humor ${f.humor} de 5). Salvar de novo lança só o que ainda não foi feito.`,
    resultado: (r) => r.criadas ? `${plural(r.criadas, 'item lançado', 'itens lançados')} no dia.` : 'Nada novo foi lançado.',
  };

  /* ---------- Semana ---------- */
  async function montarSemana(raiz) {
    let vivo = true;
    async function carregarSemana(dia) {
      const d = await pedir('/api/hoje/semana' + (dia ? '?d=' + encodeURIComponent(dia) : ''));
      if (!d || !vivo) return;
      const dias = d.dias.map((x) => {
        const nome = x.nome.charAt(0).toUpperCase() + x.nome.slice(1);
        const detalhes = [];
        if (x.humor) detalhes.push('humor ' + d.humores[x.humor - 1].toLowerCase());
        if (x.planejou) detalhes.push('planejado');
        if (x.balanco) detalhes.push('balanço feito');
        return el('li', null, el('button', {
          type: 'button', class: 'hoje-semana__dia' + (x.hoje ? ' hoje-semana__dia--hoje' : ''),
          'aria-label': `${nome}, ${x.curta.slice(4)}: ${x.feitas} de ${x.total} tarefas feitas. ${SELOS[x.selo || ''].toLowerCase()}. Abrir o dia.`,
          onclick: () => { diaPedido = x.dia; Kheiron.irPara('hoje', 'dia'); },
        },
          el('span', { class: 'hoje-semana__nome', texto: x.hoje ? nome + ' · hoje' : nome }),
          el('span', { class: 'hoje-semana__data', texto: x.curta.slice(4) }),
          el('span', { class: 'hoje-semana__conta', texto: x.total ? `${x.feitas} de ${x.total}` : 'sem tarefas' }),
          ui.barra(x.feitas, x.total, `Tarefas de ${nome}`, `${x.feitas} de ${x.total}`),
          el('span', { class: 'hoje-semana__selo' }, x.selo ? seloSvg(x.selo) : null, el('span', { texto: SELOS[x.selo || ''].toLowerCase() })),
          detalhes.length ? el('span', { class: 'hoje-semana__extra', texto: detalhes.join(' · ') }) : null));
      });
      const eHoje = d.dias.some((x) => x.hoje);
      raiz.replaceChildren(
        el('h1', { class: 'titulo', texto: 'Semana' }),
        el('p', { class: 'resumo hoje-resumo', texto: `${datas.br(d.inicio).slice(0, 5)} a ${datas.br(d.fim).slice(0, 5)} · ${d.feitas} de ${d.total} tarefas feitas` }),
        el('div', { class: 'navdia', role: 'group', 'aria-label': 'Trocar de semana' },
          ui.botao('', { aria: 'Semana anterior', classe: 'btn--icone', onclick: () => carregarSemana(d.anterior) }),
          ui.botao('Esta semana', { desabilitado: eHoje, onclick: () => carregarSemana(d.hoje) }),
          ui.botao('', { aria: 'Próxima semana', classe: 'btn--icone', onclick: () => carregarSemana(d.proxima) })),
        el('ul', { class: 'hoje-semana', 'aria-label': 'Dias da semana' }, dias),
        el('p', { class: 'dica', texto: 'O selo mostra se o plano da manhã foi seguido. Toque num dia para abri-lo.' }));
      const [antes, , depois] = raiz.querySelectorAll('.navdia .btn');
      antes.append(iconeEsquerda());
      depois.append(iconeDireita());
    }
    await carregarSemana(null);
    return () => { vivo = false; };
  }

  Kheiron.area({
    id: 'hoje', titulo: 'Hoje', ordem: 1,
    abas: [
      { id: 'dia', titulo: 'Dia', ordem: 10, montar },
      { id: 'planejar', titulo: 'Planejar', ordem: 20, montar: montarDiario(MODO_PLANEJAR) },
      { id: 'balanco', titulo: 'Balanço', ordem: 30, montar: montarDiario(MODO_BALANCO) },
      { id: 'semana', titulo: 'Semana', ordem: 40, montar: montarSemana },
    ],
  });
})();
