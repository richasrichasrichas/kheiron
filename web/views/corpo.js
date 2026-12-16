/* Kheiron web, área Corpo (parte 1): Treino e Sono. Veja web/CONTRATO.md.
   Todo texto do servidor entra por textContent (el com `texto`); nada de innerHTML. */
(() => {
  'use strict';
  const { el, ui, api, pedir, avisar, datas } = Kheiron;
  const NS = 'http://www.w3.org/2000/svg';

  /* ---------- utilidades ---------- */
  const fmt = (n, casas = 1) => Number(n).toLocaleString('pt-BR', { maximumFractionDigits: casas });
  const curto = (iso) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}`;
  const ESFORCOS = [['1', '1 · leve'], ['2', '2 · tranquilo'], ['3', '3 · moderado'], ['4', '4 · forte'], ['5', '5 · no limite']];
  const QUALIDADES = [['1', '1 · péssima'], ['2', '2 · ruim'], ['3', '3 · regular'], ['4', '4 · boa'], ['5', '5 · ótima']];

  function atrasar(fn, ms) {
    let t = null;
    const g = (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
    g.cancelar = () => clearTimeout(t);
    return g;
  }

  // Marca o campo (input/select) como numérico decimal no celular.
  const decimal = (campo) => { campo.input.setAttribute('inputmode', 'decimal'); return campo; };

  function areaDeTexto({ rotulo, dica, placeholder, linhas, maxlength }) {
    const id = Kheiron.novoId('texto');
    const caixa = el('textarea', { id, class: 'campo corpo-texto', rows: linhas || 5, maxlength, placeholder, 'aria-describedby': dica ? id + '-d' : null });
    const raiz = el('div', { class: 'grupo' }, el('label', { class: 'rotulo', for: id, texto: rotulo }), caixa,
      dica ? el('p', { class: 'dica', id: id + '-d', texto: dica }) : null);
    return { raiz, input: caixa };
  }

  async function enviar(botao, caminho, corpo) {
    botao.disabled = true;
    try { return await pedir(caminho, corpo); } finally { botao.disabled = false; }
  }

  /* ---------- gráficos em SVG (redesenham na largura real; texto alternativo e tabela equivalente) ---------- */
  function sv(tag, attrs, ...filhos) {
    const no = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) if (v != null) no.setAttribute(k, String(v));
    for (const f of filhos) if (f != null) no.append(f);
    return no;
  }
  const txt = (x, y, texto, attrs) => { const t = sv('text', { x, y, ...attrs }); t.textContent = texto; return t; };

  function redondo(v) {
    if (!(v > 0)) return 1;
    const p = 10 ** Math.floor(Math.log10(v));
    return [1, 2, 2.5, 5, 10].map((m) => m * p).find((m) => v <= m * 1.0001) || 10 * p;
  }

  // Mantém o desenho na largura do contêiner; devolve o contêiner.
  function responsivo(desenhar, limpezas) {
    const caixa = el('div', { class: 'corpo-grafico' });
    let ultima = 0;
    const pintar = () => {
      const w = Math.floor(caixa.clientWidth);
      if (w < 120 || w === ultima) return;
      ultima = w;
      caixa.replaceChildren(desenhar(w));
    };
    if (typeof ResizeObserver === 'function') {
      const ro = new ResizeObserver(pintar);
      ro.observe(caixa);
      limpezas.push(() => ro.disconnect());
    }
    requestAnimationFrame(pintar);
    return caixa;
  }

  function tabelaEquivalente(titulo, cabecalho, linhas) {
    const tabela = el('table', { class: 'corpo-tabela' },
      el('caption', { class: 'corpo-so-leitor', texto: titulo }),
      el('thead', null, el('tr', null, cabecalho.map((c) => el('th', { scope: 'col', texto: c })))),
      el('tbody', null, linhas.map((l) => el('tr', null, l.map((c, n) => el(n === 0 ? 'th' : 'td', { scope: n === 0 ? 'row' : null, texto: String(c) }))))));
    return el('details', { class: 'corpo-detalhes' }, el('summary', { texto: 'Ver os números' }), el('div', { class: 'corpo-rolagem' }, tabela));
  }

  // itens: [{rotulo, partes: [{valor, classe}], texto}]; linhaMeta: valor horizontal tracejado (opcional)
  function barras({ itens, aria, linhaMeta, max }, limpezas) {
    return responsivo((w) => {
      const H = 200, ml = 38, mr = 6, mt = 16, mb = 28;
      const pw = w - ml - mr, ph = H - mt - mb;
      const totais = itens.map((i) => i.partes.reduce((s, p) => s + p.valor, 0));
      const topo = max || redondo(Math.max(...totais, linhaMeta || 0, 0.0001));
      const y = (v) => mt + ph - (v / topo) * ph;
      const banda = pw / itens.length, largura = Math.min(banda * 0.72, 44);
      const passo = Math.max(1, Math.ceil(40 / banda));
      const s = sv('svg', { viewBox: `0 0 ${w} ${H}`, width: w, height: H, role: 'img', 'aria-label': aria, class: 'corpo-svg' });
      for (const v of [0, topo / 2, topo]) {
        s.append(sv('line', { x1: ml, x2: w - mr, y1: y(v), y2: y(v), class: 'corpo-svg__grade' }), txt(ml - 6, y(v) + 4, fmt(v), { 'text-anchor': 'end' }));
      }
      itens.forEach((item, n) => {
        const x = ml + banda * n + (banda - largura) / 2;
        let base = 0;
        for (const p of item.partes) {
          if (p.valor <= 0) continue;
          const alto = (p.valor / topo) * ph;
          s.append(sv('rect', { x, y: y(base + p.valor), width: largura, height: Math.max(1, alto), rx: 2, class: p.classe }));
          base += p.valor;
        }
        if (banda >= 34 && base > 0) s.append(txt(x + largura / 2, y(base) - 4, fmt(base), { 'text-anchor': 'middle', class: 'corpo-svg__valor' }));
        if (n === itens.length - 1 || (n % passo === 0 && itens.length - 1 - n >= passo)) s.append(txt(ml + banda * n + banda / 2, H - 8, item.rotulo, { 'text-anchor': 'middle' }));
      });
      if (linhaMeta) s.append(sv('line', { x1: ml, x2: w - mr, y1: y(linhaMeta), y2: y(linhaMeta), class: 'corpo-svg__meta' }));
      return s;
    }, limpezas);
  }

  // series: [{nome, classe, pontos: [valor]}]; rotulos: um por ponto
  function linhas({ rotulos, series, aria }, limpezas) {
    return responsivo((w) => {
      const H = 200, ml = 44, mr = 12, mt = 16, mb = 28;
      const pw = w - ml - mr, ph = H - mt - mb;
      const todos = series.flatMap((x) => x.pontos);
      const baixo = Math.min(...todos), alto = Math.max(...todos);
      const folga = (alto - baixo) * 0.15 || Math.max(1, alto * 0.1);
      const lo = Math.max(0, baixo - folga), hi = alto + folga;
      const px = (n) => ml + (rotulos.length === 1 ? pw / 2 : (pw * n) / (rotulos.length - 1));
      const py = (v) => mt + ph - ((v - lo) / (hi - lo)) * ph;
      const s = sv('svg', { viewBox: `0 0 ${w} ${H}`, width: w, height: H, role: 'img', 'aria-label': aria, class: 'corpo-svg' });
      for (const v of [lo, (lo + hi) / 2, hi]) s.append(sv('line', { x1: ml, x2: w - mr, y1: py(v), y2: py(v), class: 'corpo-svg__grade' }), txt(ml - 6, py(v) + 4, fmt(v, 0), { 'text-anchor': 'end' }));
      for (const serie of series) {
        s.append(sv('polyline', { points: serie.pontos.map((v, n) => `${px(n)},${py(v)}`).join(' '), class: serie.classe, fill: 'none' }));
        serie.pontos.forEach((v, n) => s.append(sv('circle', { cx: px(n), cy: py(v), r: 3.5, class: serie.classe + '-ponto' })));
      }
      const passo = Math.max(1, Math.ceil(rotulos.length / Math.max(1, Math.floor(pw / 56))));
      rotulos.forEach((r, n) => { if (n === rotulos.length - 1 || (n % passo === 0 && rotulos.length - 1 - n >= passo)) s.append(txt(px(n), H - 8, r, { 'text-anchor': n === 0 && rotulos.length > 1 ? 'start' : n === rotulos.length - 1 && rotulos.length > 1 ? 'end' : 'middle' })); });
      return s;
    }, limpezas);
  }

  const legenda = (lista) => el('ul', { class: 'corpo-legenda' }, lista.map(([classe, nome]) => el('li', null, el('span', { class: 'corpo-legenda__cor ' + classe, 'aria-hidden': 'true' }), nome)));

  /* ======================================================================================= TREINO */
  async function montarTreino(raiz) {
    const limpezas = [];
    const estado0 = await pedir('/api/corpo/treino');
    if (!estado0) return;
    const ctl = { estado: estado0, formularios: [] };
    const zonaForm = el('div'), zonaResumo = el('div');
    let subaba = 'aerobico';
    let exercicioDoGrafico = '';

    /* ---- modelos de treino ---- */
    function barraDeModelos(modalidade, { carregar, coletar, progressao }) {
      const caixa = el('div', { class: 'corpo-modelos' });
      const pintar = () => {
        const nomes = ctl.estado.modelos[modalidade];
        const escolha = ui.seletor({ rotulo: 'Modelos salvos', opcoes: [['', nomes.length ? 'Escolha um modelo' : 'Nenhum modelo salvo'], ...nomes.map((n) => [n, n])] });
        const modo = progressao ? ui.seletor({ rotulo: 'Ao carregar', opcoes: [['progressao', 'com progressão'], ['ultima', 'cargas da última vez'], ['modelo', 'como salvo']], valor: 'progressao' }) : null;
        const nomeNovo = ui.campo({ rotulo: 'Salvar o formulário como modelo', placeholder: 'Treino A, longão de domingo', maxlength: 40 });
        const aplicar = async (consulta) => {
          const r = await api(`/api/corpo/treino/modelo?modalidade=${modalidade}${consulta}`);
          if (!r.ok) { avisar(r.dados.erro || 'Não consegui carregar.', 'erro'); return; }
          carregar(r.dados.modelo);
        };
        const salvar = async (botao) => {
          const d = await enviar(botao, '/api/corpo/treino/modelo', { modalidade, nome: nomeNovo.input.value, ...coletar() });
          if (d) { avisar(d.mensagem); nomeNovo.input.value = ''; ctl.repintar(d.estado); }
        };
        const botaoSalvar = ui.botao('Salvar modelo', { pequeno: true, onclick: (e) => salvar(e.currentTarget) });
        nomeNovo.input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); salvar(botaoSalvar); } });
        caixa.replaceChildren(
          el('div', { class: 'corpo-linha-campos' }, escolha.raiz, modo && modo.raiz),
          ui.linha(
            ui.botao('Carregar', { pequeno: true, desabilitado: !nomes.length, onclick: () => {
              if (!escolha.select.value) { avisar('Escolha um modelo.', 'erro'); return; }
              aplicar(`&nome=${encodeURIComponent(escolha.select.value)}${modo ? '&modo=' + modo.select.value : ''}`);
            } }),
            ui.confirmar('Apagar modelo', 'Apagar mesmo?', async () => {
              if (!escolha.select.value) { avisar('Escolha um modelo.', 'erro'); return; }
              const d = await pedir('/api/corpo/treino/modelo/apagar', { modalidade, nome: escolha.select.value });
              if (d) { avisar(d.mensagem); ctl.repintar(d.estado); }
            }),
            ui.botao('Repetir o último', { pequeno: true, desabilitado: !ctl.estado.ultimo[modalidade], onclick: () => aplicar('') })),
          el('div', { class: 'corpo-linha-campos' }, nomeNovo.raiz, el('div', { class: 'corpo-alinhar-base' }, botaoSalvar)));
      };
      pintar();
      ctl.formularios.push(pintar);
      return caixa;
    }

    /* ---- aeróbico ---- */
    function formAerobico() {
      const dia = ui.campo({ rotulo: 'Dia', tipo: 'date', valor: ctl.estado.hoje, max: ctl.estado.hoje });
      const tipo = ui.seletor({ rotulo: 'Tipo', opcoes: ctl.estado.tipos.aerobico, valor: 'corrida' });
      const km = decimal(ui.campo({ rotulo: 'Distância (km)', placeholder: '5,2', maxlength: 8 }));
      const min = ui.campo({ rotulo: 'Minutos', tipo: 'number', min: 1, max: 600, step: 1, placeholder: '30' });
      const fc = ui.campo({ rotulo: 'Frequência cardíaca média (opcional)', tipo: 'number', min: 30, max: 230, step: 1 });
      const esf = ui.seletor({ rotulo: 'Esforço percebido', opcoes: ESFORCOS, valor: '3' });
      const nota = ui.campo({ rotulo: 'Nota (opcional)', placeholder: 'trilha, intervalado, chuva', maxlength: 200 });
      const previa = el('p', { class: 'corpo-previa', 'aria-live': 'polite' });
      const atualizar = atrasar(async () => {
        const d = await pedir('/api/corpo/treino/previa', { modalidade: 'aerobico', tipo: tipo.select.value, minutos: min.input.value, distancia: km.input.value });
        previa.textContent = d && d.linhas.length ? d.linhas.join(' · ') : '';
      }, 300);
      for (const c of [km.input, min.input, tipo.select]) c.addEventListener('input', atualizar);
      const botao = ui.botao('Registrar aeróbico', { primario: true, tipo: 'submit' });
      const form = el('form', { class: 'formulario corpo-form', novalidate: true, onsubmit: async (e) => {
        e.preventDefault();
        const d = await enviar(botao, '/api/corpo/treino/aerobico', { dia: dia.input.value || ctl.estado.hoje, tipo: tipo.select.value, distancia: km.input.value,
          minutos: min.input.value, fc_media: fc.input.value, intensidade: esf.select.value, nota: nota.input.value });
        if (!d) return;
        avisar(d.mensagem, 'ganho');
        for (const c of [km.input, min.input, fc.input, nota.input]) c.value = '';
        previa.textContent = '';
        ctl.repintar(d.estado);
      } },
      barraDeModelos('aerobico', {
        coletar: () => ({ tipo: tipo.select.value, distancia: km.input.value, minutos: min.input.value, fc_media: fc.input.value, intensidade: esf.select.value }),
        carregar: (m) => {
          tipo.select.value = m.tipo; km.input.value = m.distancia || ''; min.input.value = m.minutos || '';
          fc.input.value = m.fc_media || ''; esf.select.value = String(m.intensidade || 3); atualizar();
        } }),
      el('div', { class: 'corpo-linha-campos' }, dia.raiz, tipo.raiz), el('div', { class: 'corpo-linha-campos' }, km.raiz, min.raiz),
      el('div', { class: 'corpo-linha-campos' }, fc.raiz, esf.raiz), nota.raiz, previa, ui.linha(botao));
      limpezas.push(atualizar.cancelar);
      return form;
    }

    /* ---- força ---- */
    function formForca() {
      const dia = ui.campo({ rotulo: 'Dia', tipo: 'date', valor: ctl.estado.hoje, max: ctl.estado.hoje });
      const tipo = ui.seletor({ rotulo: 'Tipo', opcoes: ctl.estado.tipos.forca, valor: 'musculacao' });
      const min = ui.campo({ rotulo: 'Minutos', tipo: 'number', min: 1, max: 600, step: 1, placeholder: '50' });
      const esf = ui.seletor({ rotulo: 'Esforço percebido', opcoes: ESFORCOS, valor: '3' });
      const busca = ui.campo({ rotulo: 'Buscar na base de exercícios', placeholder: 'supino, agachamento, squat', maxlength: 60, dica: 'Escolha um resultado para acrescentá-lo à lista.' });
      busca.input.type = 'search';
      const achados = el('ul', { class: 'corpo-achados', 'aria-label': 'Exercícios encontrados' });
      const texto = areaDeTexto({ rotulo: 'Exercícios da sessão', linhas: 6, maxlength: 4000, placeholder: 'Supino 80kg 8x3\nBarra fixa 8x4',
        dica: 'Um por linha: nome, carga e repetições x séries. Sem carga vale o peso do corpo.' });
      const nota = ui.campo({ rotulo: 'Nota (opcional)', placeholder: 'treino A, ombro incomodando', maxlength: 200 });
      const previa = el('div', { class: 'corpo-previa', 'aria-live': 'polite' });

      let contagem = 0;
      const buscar = atrasar(async () => {
        const q = busca.input.value.trim();
        const minha = ++contagem;
        if (!q) { achados.replaceChildren(); return; }
        const r = await api('/api/corpo/treino/exercicios?q=' + encodeURIComponent(q) + '&limite=8');
        if (minha !== contagem || !r.ok) return;
        achados.replaceChildren(...(r.dados.itens.length ? r.dados.itens.map((e) => el('li', null, el('button', { type: 'button', class: 'corpo-achado', onclick: () => {
          const atual = texto.input.value;
          texto.input.value = atual + (atual && !atual.endsWith('\n') ? '\n' : '') + e.nome + ' ';
          texto.input.focus();
          atualizar();
        } }, el('span', { class: 'corpo-achado__nome', texto: e.nome }), el('span', { class: 'corpo-achado__info', texto: e.descricao + (e.sugestao ? ' · ' + e.sugestao : '') }))))
          : [el('li', { class: 'vazio', texto: 'Nada encontrado. Tente outro nome, em português ou inglês.' })]));
      }, 250);
      busca.input.addEventListener('input', buscar);

      const atualizar = atrasar(async () => {
        const d = await pedir('/api/corpo/treino/previa', { modalidade: 'forca', texto: texto.input.value });
        previa.replaceChildren();
        if (!d) return;
        if (d.aviso) previa.append(el('p', { class: 'corpo-alerta', texto: d.aviso }));
        for (const l of d.linhas) previa.append(el('p', { texto: l }));
      }, 400);
      texto.input.addEventListener('input', atualizar);

      const botao = ui.botao('Registrar força', { primario: true, tipo: 'submit' });
      const form = el('form', { class: 'formulario corpo-form', novalidate: true, onsubmit: async (e) => {
        e.preventDefault();
        const d = await enviar(botao, '/api/corpo/treino/forca', { dia: dia.input.value || ctl.estado.hoje, tipo: tipo.select.value, minutos: min.input.value,
          intensidade: esf.select.value, texto: texto.input.value, nota: nota.input.value });
        if (!d) return;
        avisar(d.mensagem, 'ganho');
        texto.input.value = ''; min.input.value = ''; nota.input.value = ''; previa.replaceChildren();
        ctl.repintar(d.estado);
      } },
      barraDeModelos('forca', {
        progressao: true,
        coletar: () => ({ tipo: tipo.select.value, texto: texto.input.value, minutos: min.input.value, intensidade: esf.select.value }),
        carregar: (m) => {
          tipo.select.value = m.tipo || 'musculacao'; texto.input.value = m.texto || ''; min.input.value = m.minutos || '';
          esf.select.value = String(m.intensidade || 3); atualizar();
        } }),
      el('div', { class: 'corpo-linha-campos' }, dia.raiz, tipo.raiz), el('div', { class: 'corpo-linha-campos' }, min.raiz, esf.raiz),
      busca.raiz, achados, texto.raiz, nota.raiz, previa, ui.linha(botao));
      limpezas.push(buscar.cancelar, atualizar.cancelar);
      return form;
    }

    zonaForm.append(ui.cartao('Registrar treino', ui.abas([
      { id: 'aerobico', titulo: 'Aeróbico', montar: (p) => { subaba = 'aerobico'; p.append(formAerobico()); } },
      { id: 'forca', titulo: 'Força', montar: (p) => { subaba = 'forca'; p.append(formForca()); } },
    ], subaba)));

    /* ---- resumo (tudo que muda depois de uma ação) ---- */
    function sessaoLinha(s, comData) {
      return el('li', { class: 'corpo-sessao' },
        el('div', { class: 'corpo-sessao__texto' }, el('p', { texto: (comData ? curto(s.dia) + ' · ' : '') + s.descricao }), s.nota ? el('p', { class: 'meta', texto: s.nota }) : null),
        ui.confirmar('Apagar', 'Apagar sessão?', async () => {
          const d = await pedir('/api/corpo/treino/apagar', { dia: s.dia, indice: s.indice });
          if (d) { avisar('Sessão apagada.'); ctl.repintar(d.estado); }
        }));
    }

    function cartaoSemana(e) {
      const w = e.semana;
      const razao = w.razao == null ? null : `${fmt(w.razao, 2)} (seguro: ${fmt(w.piso_carga)} a ${fmt(w.limite_carga)})`;
      return ui.cartao('Últimos 7 dias', ui.pares([
        ['Aeróbico', `${w.aerobico_min} min`], ['Distância', `${fmt(w.km)} km`], ['Dias de força', `${w.forca_dias} de ${w.meta_forca}`],
        ['Séries', w.series], ['Volume', `${fmt(w.volume, 0)} kg`], ['Carga máxima', `${fmt(w.carga_max)} kg`],
        ['Atividade (OMS)', `${w.equivalente_oms} de ${w.meta_oms} min`]]),
        el('p', { class: 'dica', texto: w.forca_meta ? 'Meta de força da semana batida.' : `Meta: ${w.meta_forca} dias de força por semana.` + (e.parado != null && e.parado > 0 ? ` Último treino há ${e.parado} dia(s).` : '') }),
        razao ? el('p', { class: 'dica', texto: 'Carga aguda/crônica: ' + razao }) : null,
        ...w.avisos.map((a) => el('p', { class: 'corpo-alerta', texto: a })));
    }

    function cartaoGrupos(e) {
      const [, maximo] = e.semana.faixa_series;
      const grupos = Object.entries(e.semana.por_grupo).sort((a, b) => b[1] - a[1]);
      return ui.cartao('Séries por grupo muscular', grupos.length
        ? el('ul', { class: 'corpo-grupos' }, grupos.map(([g, n]) => el('li', null, el('span', { texto: g }), ui.barra(Math.min(n, maximo), maximo, `Séries de ${g}`, `${n} séries`), el('span', { class: 'corpo-grupos__n', texto: String(n) }))))
        : ui.vazio('Sem séries nos últimos 7 dias.'),
        el('p', { class: 'dica', texto: `Faixa produtiva: ${e.semana.faixa_series[0]} a ${maximo} séries por grupo na semana.` }));
    }

    function cartaoSemanas(e) {
      const itens = e.semanas.map((s) => ({ rotulo: curto(s.fim), partes: [{ valor: s.aerobico, classe: 'corpo-cor-aerobico' }, { valor: s.forca, classe: 'corpo-cor-forca' }, { valor: s.outra, classe: 'corpo-cor-outra' }] }));
      const total = e.semanas.reduce((s, x) => s + x.minutos, 0);
      const aria = `Minutos treinados por semana, últimas ${e.semanas.length} semanas (cada barra termina no dia indicado): ` + e.semanas.map((s) => `${curto(s.fim)}, ${s.minutos} min`).join('; ') + '.';
      return ui.cartao('Minutos por semana', total ? el('div', null, barras({ itens, aria }, limpezas),
        legenda([['corpo-cor-aerobico', 'Aeróbico'], ['corpo-cor-forca', 'Força'], ['corpo-cor-outra', 'Outros']]),
        tabelaEquivalente('Minutos treinados por semana', ['Semana até', 'Aeróbico', 'Força', 'Outros', 'Total'], e.semanas.map((s) => [datas.br(s.fim), s.aerobico, s.forca, s.outra, s.minutos]))) : ui.vazio('Nenhum treino nas últimas semanas.'));
    }

    function cartaoEvolucao(e) {
      const alvo = el('div');
      const nomes = e.exercicios.map((x) => x.nome);
      if (!nomes.length) return ui.cartao('Evolução de carga', ui.vazio('Registre treinos de força para ver a evolução.'));
      const atual = nomes.includes(exercicioDoGrafico) ? exercicioDoGrafico : nomes[0];
      exercicioDoGrafico = atual;
      const escolha = ui.seletor({ rotulo: 'Exercício', opcoes: nomes.map((n) => [n, n]), valor: atual });
      let versao = 0;
      const pintar = async () => {
        exercicioDoGrafico = escolha.select.value;
        const minha = ++versao;
        const r = await pedir('/api/corpo/treino/evolucao?exercicio=' + encodeURIComponent(escolha.select.value));
        if (!r || minha !== versao) return;
        const pontos = r.pontos;
        if (!pontos.length) { alvo.replaceChildren(ui.vazio('Sem registros desse exercício.')); return; }
        const rot = pontos.map((p) => curto(p.dia));
        const aria = `Evolução de ${r.exercicio}: ` + pontos.map((p) => `${curto(p.dia)}, ${fmt(p.carga)} kg`).join('; ') + '.';
        alvo.replaceChildren(
          linhas({ rotulos: rot, aria, series: [{ nome: 'Carga', classe: 'corpo-linha-carga', pontos: pontos.map((p) => p.carga) },
            { nome: '1RM', classe: 'corpo-linha-rm', pontos: pontos.map((p) => p.e1rm) }] }, limpezas),
          legenda([['corpo-cor-carga', 'Maior carga (kg)'], ['corpo-cor-rm', '1RM estimado (kg)']]),
          tabelaEquivalente('Evolução de ' + r.exercicio, ['Dia', 'Maior carga (kg)', '1RM estimado (kg)', 'Volume (kg)'], pontos.map((p) => [datas.br(p.dia), fmt(p.carga), fmt(p.e1rm), fmt(p.volume, 0)])));
      };
      escolha.select.addEventListener('change', pintar);
      pintar();
      return ui.cartao('Evolução de carga', escolha.raiz, alvo);
    }

    function cartaoRecordes(e) {
      const aero = Object.values(e.recordes.aerobico);
      const forca = e.recordes.forca;
      if (!aero.length && !forca.length) return ui.cartao('Recordes', ui.vazio('Os recordes aparecem conforme você treina.'));
      return ui.cartao('Recordes',
        aero.length ? el('ul', { class: 'corpo-lista' }, aero.map((r) => el('li', { texto: `${r.nome}: maior distância ${fmt(r.maior.distancia)} km (${datas.br(r.maior.dia)})` + (r.ritmo ? `; melhor ritmo ${r.ritmo.texto} em ${fmt(r.ritmo.distancia)} km` : '') }))) : null,
        forca.length ? el('div', { class: 'corpo-rolagem' }, el('table', { class: 'corpo-tabela' },
          el('caption', { class: 'corpo-so-leitor', texto: 'Recordes de força por 1RM estimado' }),
          el('thead', null, el('tr', null, ['Exercício', '1RM estimado', 'Série', 'Dia'].map((c) => el('th', { scope: 'col', texto: c })))),
          el('tbody', null, forca.map((r) => el('tr', null, el('th', { scope: 'row', texto: r.nome }), el('td', { texto: `${fmt(r.e1rm)} kg` }), el('td', { texto: `${fmt(r.carga)} kg x ${r.reps}` }), el('td', { texto: datas.br(r.dia) })))))) : null);
    }

    function cartaoExercicios(e) {
      if (!e.exercicios.length) return null;
      return ui.cartao('Por exercício', el('div', { class: 'corpo-rolagem' }, el('table', { class: 'corpo-tabela' },
        el('caption', { class: 'corpo-so-leitor', texto: 'Resumo por exercício' }),
        el('thead', null, el('tr', null, ['Exercício', 'Carga máxima', '1RM', 'Volume total', 'Volume 7 dias', 'Séries', 'Última vez'].map((c) => el('th', { scope: 'col', texto: c })))),
        el('tbody', null, e.exercicios.map((r) => el('tr', null, el('th', { scope: 'row', texto: r.nome }), el('td', { texto: `${fmt(r.carga_max)} kg x ${r.reps_na_max}` }), el('td', { texto: r.e1rm ? `${fmt(r.e1rm)} kg` : '-' }),
          el('td', { texto: `${fmt(r.volume, 0)} kg` }), el('td', { texto: `${fmt(r.volume_semana, 0)} kg` }), el('td', { texto: String(r.series) }), el('td', { texto: datas.br(r.ultimo) })))))));
    }

    function pintarResumo() {
      const e = ctl.estado;
      const hoje = ui.cartao('Hoje', e.hoje_lista.length ? el('ul', { class: 'corpo-sessoes' }, e.hoje_lista.map((s) => sessaoLinha(s, false))) : ui.vazio('Nada registrado hoje.'));
      const recentes = ui.cartao('Recentes', e.recentes.length ? el('ul', { class: 'corpo-sessoes' }, e.recentes.slice(0, 10).map((s) => sessaoLinha(s, true))) : ui.vazio('Sem treinos anteriores.'));
      zonaResumo.replaceChildren(ui.grade(cartaoSemana(e), hoje, recentes, cartaoSemanas(e), cartaoGrupos(e), cartaoEvolucao(e), cartaoRecordes(e), cartaoExercicios(e) || ''));
    }
    ctl.repintar = (novo) => { ctl.estado = novo; pintarResumo(); ctl.formularios.forEach((f) => f()); };

    pintarResumo();
    raiz.append(el('div', { class: 'corpo-pilha' }, zonaForm, zonaResumo));
    return () => limpezas.forEach((f) => f());
  }

  /* ======================================================================================== SONO */
  async function montarSono(raiz) {
    const limpezas = [];
    const estado0 = await pedir('/api/corpo/sono');
    if (!estado0) return;
    const ctl = { estado: estado0 };
    const NOME_ESTADO = { bom: 'bom', regular: 'regular', ruim: 'ruim', sem_registro: 'sem registro hoje' };
    const NOME_CARGA = { plena: 'plena', leve: 'leve', recuperacao: 'recuperação' };

    /* ---- formulário da noite ---- */
    const m0 = ctl.estado.meta;
    const dia = ui.campo({ rotulo: 'Noite que terminou em', tipo: 'date', valor: ctl.estado.hoje, max: ctl.estado.hoje,
      min: ctl.estado.noites[0].dia, dica: 'Escolha um dia anterior para anotar ou corrigir uma noite (até 30 dias).' });
    const deitou = ui.campo({ rotulo: 'Deitou', tipo: 'time', valor: m0.deitar });
    const acordou = ui.campo({ rotulo: 'Acordou', tipo: 'time', valor: m0.acordar });
    const qualidade = ui.seletor({ rotulo: 'Qualidade do sono', opcoes: QUALIDADES, valor: '3' });
    const aviso = el('p', { class: 'corpo-previa', 'aria-live': 'polite' });
    const botao = ui.botao('Registrar noite', { primario: true, tipo: 'submit' });

    function preencher() {
      const n = ctl.estado.noites.find((x) => x.dia === dia.input.value);
      if (n && n.horas != null) {
        deitou.input.value = n.deitou; acordou.input.value = n.acordou; qualidade.select.value = String(n.qualidade);
        aviso.textContent = `Já há uma noite anotada nesse dia (${fmt(n.horas)} h). Registrar de novo substitui.`;
      } else {
        deitou.input.value = ctl.estado.meta.deitar; acordou.input.value = ctl.estado.meta.acordar; qualidade.select.value = '3';
        aviso.textContent = '';
      }
    }
    dia.input.addEventListener('change', preencher);

    const form = el('form', { class: 'formulario corpo-form', novalidate: true, onsubmit: async (e) => {
      e.preventDefault();
      const d = await enviar(botao, '/api/corpo/sono', { dia: dia.input.value || ctl.estado.hoje, deitou: deitou.input.value, acordou: acordou.input.value, qualidade: qualidade.select.value });
      if (!d) return;
      Kheiron.mostrarGanho(d);
      ctl.estado = d.estado;
      pintar();
      preencher();
    } }, dia.raiz, el('div', { class: 'corpo-linha-campos' }, deitou.raiz, acordou.raiz), qualidade.raiz, aviso, ui.linha(botao));

    /* ---- metas ---- */
    function cartaoMetas() {
      const m = ctl.estado.meta;
      const deitar = ui.campo({ rotulo: 'Hora de deitar', tipo: 'time', valor: m.deitar });
      const acordar = ui.campo({ rotulo: 'Hora de acordar', tipo: 'time', valor: m.acordar });
      const alvo = decimal(ui.campo({ rotulo: 'Meta de sono (horas)', valor: String(m.alvo_horas).replace('.', ','), maxlength: 5, dica: 'Entre 4 e 12 horas.' }));
      const salvar = ui.botao('Salvar metas', { tipo: 'submit' });
      return ui.cartao('Metas de sono', el('form', { class: 'formulario corpo-form', novalidate: true, onsubmit: async (e) => {
        e.preventDefault();
        const d = await enviar(salvar, '/api/corpo/sono/metas', { deitar: deitar.input.value, acordar: acordar.input.value, alvo_horas: alvo.input.value });
        if (!d) return;
        avisar(d.mensagem);
        ctl.estado = d.estado;
        pintar();
        preencher();
      } }, el('div', { class: 'corpo-linha-campos' }, deitar.raiz, acordar.raiz), alvo.raiz, ui.linha(salvar)));
    }

    /* ---- leitura ---- */
    const horasTxt = (v) => (v == null ? 'sem dados' : `${fmt(v)} h`);
    const min = (v) => `${fmt(Math.abs(v), 0)} min`;
    const NOME_RESULTADO = { vitoria: 'vitória', empate: 'empate', derrota: 'derrota' };

    function cartaoNumeros(p) {
      const n = p.numeros;
      const nota = (v) => (v == null ? 'sem dados' : `${fmt(v)} de 5`);
      const noite = (x) => (x ? `${fmt(x.horas)} h (${datas.br(x.dia)})` : 'sem dados');
      let atraso = 'sem dados';
      if (n.atraso_medio != null) atraso = Math.abs(n.atraso_medio) < 1 ? 'na hora da meta' : `${min(n.atraso_medio)} ${n.atraso_medio > 0 ? 'depois' : 'antes'} da meta de ${p.meta.deitar}`;
      return ui.cartao('Números do sono',
        el('p', { class: 'corpo-estado', texto: `Hoje: ${NOME_ESTADO[n.estado]} · carga ${NOME_CARGA[n.carga]}` }),
        ui.pares([
          ['Dívida de sono (7 dias)', `${fmt(n.divida)} h`],
          ['Média de 7 noites', horasTxt(n.media['7'])], ['Média de 14 noites', horasTxt(n.media['14'])], ['Média de 30 noites', horasTxt(n.media['30'])],
          ['Nota média, 7 noites', nota(n.nota_media['7'])], ['Nota média, 30 noites', nota(n.nota_media['30'])],
          ['Regularidade de deitar (14 noites)', n.regularidade == null ? 'sem dados' : `desvio de ${min(n.regularidade)}`],
          ['Atraso médio para deitar', atraso],
          ['Melhor noite do mês', noite(n.melhor)], ['Pior noite do mês', noite(n.pior)],
          ['Noites com 7 h ou mais (30 dias)', String(n.noites_7h)]]),
        el('p', { class: 'dica', texto: n.dica }));
    }

    function cartaoPartidas(p) {
      return ui.cartao('Partida da noite',
        p.partidas.length ? el('ul', { class: 'corpo-partidas' }, p.partidas.map((x) => el('li', { class: 'corpo-partida corpo-partida--' + x.resultado },
          el('span', { class: 'corpo-partida__dia', texto: curto(x.dia) }), el('span', { texto: NOME_RESULTADO[x.resultado] || x.resultado })))) : ui.vazio('Anote uma noite para ver a primeira partida.'),
        el('p', { class: 'dica', texto: `Vitória: dormir ${fmt(ctl.estado.horas_para_vencer, 0)} h ou mais e deitar perto da meta.` }),
        el('a', { class: 'corpo-link', href: '#/jogo/elo', texto: 'Ver elo geral' }));
    }

    // horas por noite em barras, nota (1 a 5) em pontos sobre cada barra, escala da nota à direita
    function cartaoGrafico(p) {
      const dias = p.grafico, com = dias.filter((n) => n.horas != null);
      if (!com.length) return ui.cartao('Horas e nota por noite', ui.vazio('Anote algumas noites para ver o gráfico.'));
      const alvo = p.meta.alvo_horas;
      const aria = 'Horas dormidas e nota nos últimos 30 dias, meta de ' + fmt(alvo) + ' horas. ' + com.map((n) => `${curto(n.dia)}, ${fmt(n.horas)} h, nota ${n.qualidade}`).join('; ') + '.';
      const grafico = responsivo((w) => {
        const H = 220, ml = 34, mr = 26, mt = 16, mb = 28;
        const pw = w - ml - mr, ph = H - mt - mb;
        const topo = Math.max(10, redondo(Math.max(...com.map((n) => n.horas), alvo)));
        const y = (v) => mt + ph - (v / topo) * ph, yn = (q) => mt + ph - ((q - 0.5) / 5) * ph;
        const banda = pw / dias.length, largura = Math.max(2, Math.min(banda * 0.7, 22));
        const passo = Math.max(1, Math.ceil(44 / banda));
        const s = sv('svg', { viewBox: `0 0 ${w} ${H}`, width: w, height: H, role: 'img', 'aria-label': aria, class: 'corpo-svg' });
        for (const v of [0, topo / 2, topo]) s.append(sv('line', { x1: ml, x2: w - mr, y1: y(v), y2: y(v), class: 'corpo-svg__grade' }), txt(ml - 6, y(v) + 4, fmt(v), { 'text-anchor': 'end' }));
        for (const q of [1, 3, 5]) s.append(txt(w - mr + 6, yn(q) + 4, String(q), { 'text-anchor': 'start', class: 'corpo-svg__nota' }));
        const pontos = [];
        dias.forEach((n, i) => {
          const cx = ml + banda * i + banda / 2;
          if (n.horas != null) {
            s.append(sv('rect', { x: cx - largura / 2, y: y(n.horas), width: largura, height: Math.max(1, (n.horas / topo) * ph), rx: 2, class: n.horas < 7 ? 'corpo-cor-curta' : 'corpo-cor-aerobico' }));
            pontos.push([cx, yn(n.qualidade)]);
          }
          if (i === dias.length - 1 || (i % passo === 0 && dias.length - 1 - i >= passo)) s.append(txt(cx, H - 8, curto(n.dia), { 'text-anchor': 'middle' }));
        });
        s.append(sv('line', { x1: ml, x2: w - mr, y1: y(alvo), y2: y(alvo), class: 'corpo-svg__meta' }));
        s.append(sv('polyline', { points: pontos.map((q) => q.join(',')).join(' '), class: 'corpo-linha-nota', fill: 'none' }));
        pontos.forEach(([cx, cy]) => s.append(sv('circle', { cx, cy, r: 3.5, class: 'corpo-linha-nota-ponto' })));
        return s;
      }, limpezas);
      return ui.cartao('Horas e nota por noite', grafico,
        legenda([['corpo-cor-aerobico', '7 h ou mais'], ['corpo-cor-curta', 'menos de 7 h'], ['corpo-cor-nota', 'nota de 1 a 5 (escala à direita)'], ['corpo-cor-meta', `meta de ${fmt(alvo)} h (tracejada)`]]),
        tabelaEquivalente('Horas e nota por noite', ['Dia', 'Deitou', 'Acordou', 'Horas', 'Nota'], p.log.filter((n) => dias.some((d) => d.dia === n.dia)).map((n) => [datas.br(n.dia), n.deitou, n.acordou, fmt(n.horas), `${n.qualidade}/5`])));
    }

    function cartaoLog(p) {
      return ui.cartao('Log de noites', p.log.length ? el('ul', { class: 'corpo-sessoes' }, p.log.map((n) => el('li', { class: 'corpo-sessao' },
        el('div', { class: 'corpo-sessao__texto' }, el('p', { texto: `${datas.br(n.dia)} · ${fmt(n.horas)} h · nota ${n.qualidade}/5` }), el('p', { class: 'meta', texto: `deitou às ${n.deitou}, acordou às ${n.acordou}` })),
        ui.linha(
          ui.botao('Corrigir', { pequeno: true, aria: `Corrigir a noite de ${datas.br(n.dia)}`, onclick: () => { dia.input.value = n.dia; preencher(); form.scrollIntoView({ block: 'center' }); deitou.input.focus(); } }),
          ui.confirmar('Apagar', 'Apagar mesmo?', async () => {
            const d = await pedir('/api/corpo/sono/apagar', { dia: n.dia });
            if (!d) return;
            avisar(d.mensagem);
            ctl.estado = d.estado;
            pintar();
            preencher();
          }, { aria: `Apagar a noite de ${datas.br(n.dia)}` }))))) : ui.vazio('Nenhuma noite anotada ainda.'));
    }

    const zona = el('div');
    function pintar() {
      const e = ctl.estado;
      zona.replaceChildren(ui.grade(cartaoNumeros(e.painel), cartaoPartidas(e.painel), cartaoGrafico(e.painel), cartaoLog(e.painel), cartaoMetas()));
    }
    pintar();
    preencher();
    raiz.append(el('div', { class: 'corpo-pilha' }, ui.cartao('Anotar a noite', form), zona));
    return () => limpezas.forEach((f) => f());
  }

  Kheiron.area({
    id: 'corpo', titulo: 'Corpo', ordem: 4,
    abas: [
      { id: 'treino', titulo: 'Treino', ordem: 10, montar: montarTreino },
      { id: 'sono', titulo: 'Sono', ordem: 20, montar: montarSono },
    ],
  });
})();
