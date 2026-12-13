/* Kheiron web: o casco. Cuida de rota (#/area/aba), nav, avisos, rede e dos blocos de interface que as áreas
   dividem. Cada área mora em views/<area>.js e se registra com Kheiron.area({...}); veja web/CONTRATO.md.
   Todo texto que vem do servidor entra por textContent: títulos e notas são do usuário. */
(() => {
  'use strict';

  const K = window.Kheiron = { areas: [], jogador: null, rota: { area: null, aba: null } };
  const SVG = 'http://www.w3.org/2000/svg';
  const $ = (seletor) => document.querySelector(seletor);

  /* ---------- DOM ---------- */
  function el(tag, props, ...filhos) {
    const no = document.createElement(tag);
    for (const [chave, valor] of Object.entries(props || {})) {
      if (valor === false || valor == null) continue;
      if (chave === 'class') no.className = valor;
      else if (chave === 'texto') no.textContent = valor;
      else if (chave === 'valor') no.value = valor;
      else if (chave.startsWith('on')) no.addEventListener(chave.slice(2), valor);
      else no.setAttribute(chave, valor === true ? '' : valor);
    }
    for (const filho of filhos.flat(Infinity)) {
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

  /* ---------- datas: sempre ISO local, sem passar por fuso ---------- */
  const doisDigitos = (n) => String(n).padStart(2, '0');
  const paraIso = (d) => `${d.getFullYear()}-${doisDigitos(d.getMonth() + 1)}-${doisDigitos(d.getDate())}`;
  const deIso = (iso) => { const [a, m, d] = iso.split('-').map(Number); return new Date(a, m - 1, d); };
  K.datas = {
    MESES: ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'],
    DIAS: ['domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado'],
    doisDigitos, paraIso, deIso,
    hoje: () => paraIso(new Date()),
    somarDias: (iso, n) => { const d = deIso(iso); d.setDate(d.getDate() + n); return paraIso(d); },
    mesDe: (iso) => iso.slice(0, 7),
    somarMeses: (ym, n) => { const [a, m] = ym.split('-').map(Number); return paraIso(new Date(a, m - 1 + n, 1)).slice(0, 7); },
    // '2026-12-13' -> '13/12/2026'
    br: (iso) => { const [a, m, d] = iso.split('-'); return `${d}/${m}/${a}`; },
  };

  /* ---------- rede ---------- */
  const faixa = {
    mostrar(texto) { const f = $('#faixa-erro'); f.textContent = texto; f.hidden = false; },
    esconder() { $('#faixa-erro').hidden = true; },
  };

  // { ok, status, dados }; só lança se não houver rede ou acesso
  async function api(caminho, corpo) {
    let resposta;
    try {
      resposta = await fetch(caminho, {
        method: corpo === undefined ? 'GET' : 'POST',
        credentials: 'same-origin',
        headers: corpo === undefined ? undefined : { 'Content-Type': 'application/json' },
        body: corpo === undefined ? undefined : JSON.stringify(corpo),
      });
    } catch (e) {
      faixa.mostrar('Não consegui falar com o Kheiron. O computador está ligado e o servidor aberto?');
      throw e;
    }
    if (resposta.status === 401) {
      faixa.mostrar('Sem acesso. Abra de novo o link completo que o comando "kheiron --web" imprime: ele traz o token.');
      throw new Error('sem acesso');
    }
    let dados = {};
    try { dados = await resposta.json(); } catch (e) { /* corpo vazio */ }
    if (resposta.ok) faixa.esconder();
    return { ok: resposta.ok, status: resposta.status, dados };
  }

  // Atalho para a maioria dos casos: devolve os dados, ou null depois de mostrar o erro num aviso.
  async function pedir(caminho, corpo, mensagemDeErro) {
    try {
      const { ok, dados } = await api(caminho, corpo);
      if (!ok) { avisar((dados && dados.erro) || mensagemDeErro || 'Não deu certo.', 'erro'); return null; }
      return dados;
    } catch (e) {
      return null;
    }
  }

  /* ---------- avisos (região aria-live) ---------- */
  function avisar(texto, tipo) {
    const no = el('p', { class: 'aviso' + (tipo ? ' aviso--' + tipo : ''), texto, role: tipo === 'erro' ? 'alert' : null });
    $('#avisos').append(no);
    requestAnimationFrame(() => requestAnimationFrame(() => no.classList.add('aviso--visivel')));
    setTimeout(() => { no.classList.remove('aviso--visivel'); setTimeout(() => no.remove(), 300); }, tipo === 'erro' ? 8000 : 5000);
  }

  // Resposta de uma ação que rendeu XP: { ganho, avisos } como o servidor devolve.
  function mostrarGanho(dados) {
    if (dados.ganho) {
      const g = dados.ganho;
      const partes = [`+${g.xp} XP`, `+${g.moedas} moedas`];
      if (g.combo > 1) partes.push(`combo ×${g.combo}`);
      avisar((g.critico ? 'CRÍTICO! ' : '') + partes.join(' · '), 'ganho');
    }
    for (const texto of dados.avisos || []) avisar(texto);
    K.recarregarJogador();
  }

  /* ---------- jogador na barra de cima ---------- */
  function definirBarra(barra, valor, maximo) {
    const fracao = maximo > 0 ? Math.max(0, Math.min(1, valor / maximo)) : 0;
    barra.style.setProperty('--p', String(fracao));
    barra.setAttribute('aria-valuenow', String(Math.round(fracao * 100)));
  }

  K.atualizarJogador = (j) => {
    if (!j) return;
    K.jogador = j;
    $('#nav-nivel-texto').textContent = `Nível ${j.nivel}`;
    definirBarra($('#nav-barra'), j.no_nivel, j.do_nivel);
    $('#nav-barra').setAttribute('aria-valuetext', `${j.no_nivel} de ${j.do_nivel} XP`);
    const dias = j.sequencia === 1 ? '1 dia' : `${j.sequencia} dias`;
    const seq = $('#nav-sequencia');
    seq.setAttribute('aria-label', `Sequência: ${dias}`);
    $('#nav-moedas').textContent = `${j.moedas} moedas · ${j.cristais} cristais`;
    $('#nav-moedas').setAttribute('aria-label', `${j.moedas} moedas e ${j.cristais} cristais`);
    seq.replaceChildren(el('span', { class: 'nav__prefixo', texto: 'Sequência: ', 'aria-hidden': 'true' }), el('span', { 'aria-hidden': 'true', texto: dias }));
  };
  K.recarregarJogador = async () => {
    try { const { ok, dados } = await api('/api/jogador'); if (ok) K.atualizarJogador(dados); } catch (e) { /* a faixa de erro já avisou */ }
  };

  /* ---------- blocos de interface que todas as áreas usam ---------- */
  let contador = 0;
  const novoId = (prefixo) => `${prefixo || 'k'}-${++contador}`;
  const ui = {
    definirBarra,
    // botao('Salvar', { primario, pequeno, onclick, tipo:'submit', aria, desabilitado })
    botao(texto, o = {}) {
      return el('button', {
        type: o.tipo || 'button', texto, onclick: o.onclick, disabled: o.desabilitado, 'aria-label': o.aria,
        class: ['btn', o.primario ? 'btn--primary' : 'btn--secondary', o.pequeno && 'btn--pequeno', o.classe].filter(Boolean).join(' '),
      });
    },
    // cartao('Título', ...filhos) -> <section class="cartao"><h2>…
    cartao(titulo, ...filhos) {
      const id = novoId('cartao');
      return el('section', { class: 'cartao', 'aria-labelledby': id }, titulo ? el('h2', { class: 'h2', id, texto: titulo }) : null, ...filhos);
    },
    // campo({ rotulo, tipo, valor, dica, nome, placeholder, min, max, step, maxlength, obrigatorio }) -> { raiz, input }
    campo(o = {}) {
      const id = novoId('campo');
      const input = el('input', {
        id, class: 'campo', type: o.tipo || 'text', name: o.nome, placeholder: o.placeholder, min: o.min, max: o.max, step: o.step,
        maxlength: o.maxlength, required: o.obrigatorio, autocomplete: 'off', 'aria-describedby': o.dica ? id + '-d' : null,
      });
      if (o.valor != null) input.value = o.valor;
      const raiz = el('div', { class: 'grupo' }, o.rotulo ? el('label', { class: 'rotulo', for: id, texto: o.rotulo }) : null, input,
        o.dica ? el('p', { class: 'dica', id: id + '-d', texto: o.dica }) : null);
      return { raiz, input };
    },
    // seletor({ rotulo, opcoes: [[valor, texto], ...], valor }) -> { raiz, select }
    seletor(o = {}) {
      const id = novoId('sel');
      const select = el('select', { id, class: 'campo', name: o.nome }, (o.opcoes || []).map(([v, t]) => el('option', { value: v, texto: t })));
      if (o.valor != null) select.value = o.valor;
      return { raiz: el('div', { class: 'grupo' }, o.rotulo ? el('label', { class: 'rotulo', for: id, texto: o.rotulo }) : null, select), select };
    },
    // caixa({ rotulo, marcada, onchange }) -> { raiz, input }
    caixa(o = {}) {
      const id = novoId('chk');
      const input = el('input', { id, type: 'checkbox', class: 'caixa-marca', checked: o.marcada, onchange: o.onchange });
      return { raiz: el('div', { class: 'grupo grupo--linha' }, input, el('label', { for: id, texto: o.rotulo })), input };
    },
    barra(valor, maximo, rotulo, valortexto) {
      const b = el('div', { class: 'barra barra--cheia', role: 'progressbar', 'aria-label': rotulo || 'Progresso', 'aria-valuemin': '0', 'aria-valuemax': '100' }, el('span', { class: 'barra__preenchida' }));
      definirBarra(b, valor, maximo);
      if (valortexto) b.setAttribute('aria-valuetext', valortexto);
      return b;
    },
    vazio: (texto) => el('p', { class: 'vazio', texto }),
    // pares([['Nível', '3'], ...]) -> <dl class="pares">
    pares(lista) { return el('dl', { class: 'pares' }, lista.map(([n, v]) => el('div', null, el('dt', { texto: n }), el('dd', { texto: String(v) })))); },
    // grade(...filhos): colunas que se ajustam à largura (cartões lado a lado no PC, empilhados no celular)
    grade: (...filhos) => el('div', { class: 'grade-cartoes' }, ...filhos),
    // linha de ações lado a lado
    linha: (...filhos) => el('div', { class: 'linha-acoes' }, ...filhos),
    // Botão que pede um segundo toque antes de agir (sem confirm()): confirmar('Apagar', 'Apagar mesmo?', () => ...)
    // o.aria = rótulo acessível do botão (ex.: 'Apagar a tarefa X'); o.classe = classes extras
    confirmar(texto, pergunta, aoConfirmar, o = {}) {
      const raiz = el('span', { class: 'confirmar' });
      const inicial = () => {
        raiz.replaceChildren(ui.botao(texto, { pequeno: true, classe: o.classe, aria: o.aria, onclick: () => {
          const sim = ui.botao('Sim', { pequeno: true, onclick: () => { inicial(); aoConfirmar(); } });
          raiz.replaceChildren(el('span', { class: 'confirmar__pergunta', texto: pergunta }), sim,
            ui.botao('Não', { pequeno: true, onclick: () => { inicial(); botaoInicial().focus(); } }));
          sim.focus();
        } }));
      };
      const botaoInicial = () => raiz.querySelector('button');
      inicial();
      return raiz;
    },
    // abas internas de uma aba (ex.: dentro de Corpo): abas([{ id, titulo, montar(raiz) }]) -> elemento
    abas(lista, inicial) {
      const raiz = el('div', { class: 'subabas' });
      const barra = el('div', { class: 'abas abas--interna', role: 'tablist' });
      const painel = el('div', { class: 'subabas__painel', role: 'tabpanel' });
      let limpar = null;
      const botoes = lista.map((a) => {
        const b = el('button', { type: 'button', role: 'tab', class: 'abas__aba', texto: a.titulo, 'aria-selected': 'false', onclick: () => abrir(a.id) });
        barra.append(b);
        return b;
      });
      function abrir(id) {
        if (limpar) { try { limpar(); } catch (e) { /* já saiu */ } limpar = null; }
        lista.forEach((a, n) => botoes[n].setAttribute('aria-selected', String(a.id === id)));
        painel.replaceChildren();
        const alvo = lista.find((a) => a.id === id) || lista[0];
        limpar = alvo.montar(painel) || null;
      }
      raiz.append(barra, painel);
      abrir(inicial || lista[0].id);
      return raiz;
    },
  };
  K.ui = ui;
  Object.assign(K, { el, svg, api, pedir, avisar, faixa, mostrarGanho, novoId });

  /* ---------- áreas e rota ---------- */
  // Kheiron.area({ id, titulo, ordem, abas: [{ id, titulo, ordem, montar(raiz, ctx) -> função de limpeza opcional }] })
  // Vários arquivos podem contribuir para a mesma área: as abas se juntam (mesmo id de aba = a mais nova vence) e a
  // área fica com o título e a ordem de quem os trouxe primeiro. A ordem das abas é `ordem` (padrão 50), depois a de chegada.
  K.area = (def) => {
    const antes = K.areas.find((a) => a.id === def.id);
    const abas = [...(antes ? antes.abas.filter((a) => !(def.abas || []).some((n) => n.id === a.id)) : []), ...(def.abas || [])];
    const juntada = { ...(antes || {}), ...def, abas: abas.map((a, n) => ({ ...a, _n: n })).sort((x, y) => ((x.ordem ?? 50) - (y.ordem ?? 50)) || (x._n - y._n)) };
    if (antes) { juntada.titulo = antes.titulo || def.titulo; juntada.ordem = antes.ordem ?? def.ordem; }
    K.areas = K.areas.filter((a) => a.id !== def.id).concat(juntada).sort((a, b) => (a.ordem || 99) - (b.ordem || 99));
  };

  let limpezaAtual = null;
  const rotaDe = () => {
    const [area, aba] = (location.hash.replace(/^#\/?/, '') || 'hoje').split('/');
    return { area, aba };
  };

  function desenharNav() {
    const links = (classe) => K.areas.map((a) => el('a', { class: classe, href: `#/${a.id}`, texto: a.titulo, 'data-area': a.id,
      'aria-current': K.rota.area === a.id ? 'page' : null, onclick: fecharFolha }));
    $('#nav-areas').replaceChildren(...links('nav__link'));
    $('#folha-links').replaceChildren(...links('folha__link'));
  }

  function fecharFolha() {
    $('#folha').hidden = true;
    $('#nav-menu').setAttribute('aria-expanded', 'false');
    document.body.classList.remove('folha-aberta');
  }

  async function mostrarRota() {
    if (limpezaAtual) { try { limpezaAtual(); } catch (e) { /* a área já saiu */ } limpezaAtual = null; }
    const { area: idArea, aba: idAba } = rotaDe();
    const area = K.areas.find((a) => a.id === idArea) || K.areas[0];
    if (!area) return;
    const aba = area.abas.find((a) => a.id === idAba) || area.abas[0];
    K.rota = { area: area.id, aba: aba.id };
    desenharNav();
    document.title = `${area.titulo}${area.abas.length > 1 ? ' · ' + aba.titulo : ''} · Kheiron`;

    const painel = el('div', { class: 'painel-aba', id: 'painel-aba', role: area.abas.length > 1 ? 'tabpanel' : null });
    const topo = area.abas.length > 1 ? el('div', { class: 'abas', role: 'tablist', 'aria-label': `Seções de ${area.titulo}` },
      area.abas.map((a) => el('a', { class: 'abas__aba', role: 'tab', href: `#/${area.id}/${a.id}`, texto: a.titulo, 'aria-selected': String(a.id === aba.id) }))) : null;
    $('#area').replaceChildren(...[topo, painel].filter(Boolean));
    $('#area').dataset.area = area.id;
    avisarRolagemDasAbas(topo);
    try {
      limpezaAtual = (await aba.montar(painel, { area, aba })) || null;
    } catch (erro) {
      console.error(erro);
      painel.replaceChildren(ui.cartao('Algo falhou nesta tela', el('p', { class: 'meta', texto: `${erro && erro.message || erro}` })));
    }
  }

  // Barra de abas mais larga que a tela (celular): esmaece a borda direita enquanto houver mais abas para ver
  function avisarRolagemDasAbas(barra) {
    if (!barra) return;
    const atual = barra.querySelector('[aria-selected="true"]');
    if (atual) atual.scrollIntoView({ inline: 'center', block: 'nearest' });
    const marcar = () => barra.classList.toggle('abas--mais', barra.scrollWidth - barra.clientWidth - barra.scrollLeft > 8);
    barra.addEventListener('scroll', marcar, { passive: true });
    requestAnimationFrame(marcar);
  }

  K.irPara = (area, aba) => { location.hash = `#/${area}${aba ? '/' + aba : ''}`; };

  K.iniciar = () => {
    $('#nav-menu').addEventListener('click', () => {
      const abrir = $('#folha').hidden;
      $('#folha').hidden = !abrir;
      $('#nav-menu').setAttribute('aria-expanded', String(abrir));
      document.body.classList.toggle('folha-aberta', abrir);
      if (abrir) $('#folha-fechar').focus();
    });
    $('#folha-fechar').addEventListener('click', () => { fecharFolha(); $('#nav-menu').focus(); });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !$('#folha').hidden) { fecharFolha(); $('#nav-menu').focus(); } });
    window.addEventListener('hashchange', () => { mostrarRota(); $('#conteudo').focus({ preventScroll: true }); window.scrollTo(0, 0); });
    K.recarregarJogador();
    setInterval(() => { if (!document.hidden) K.recarregarJogador(); }, 60000);
    mostrarRota();
  };
})();
