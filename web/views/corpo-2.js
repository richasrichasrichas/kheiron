/* Kheiron web: abas Dieta e Medidas da área Corpo (corpo-2). Veja web/CONTRATO.md.
   Todo texto que vem do servidor entra por textContent. Medidas do corpo não rendem XP nem moedas (regra do app). */
(() => {
  'use strict';
  const { el, ui, pedir, avisar, datas } = Kheiron;
  const SVGNS = 'http://www.w3.org/2000/svg';

  /* ---------- utilitários ---------- */
  const fmt = (n, casas = 1) => (n == null ? '' : String(Math.round(n * 10 ** casas) / 10 ** casas).replace('.', ','));
  const ehHoje = (iso) => iso === datas.hoje();
  const rotuloDia = (iso) => (ehHoje(iso) ? 'hoje' : datas.br(iso));
  const numeroDeTexto = (t) => { const n = parseFloat(String(t).trim().replace(',', '.')); return Number.isFinite(n) ? n : 0; };

  function no(tag, atributos, ...filhos) {
    const n = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(atributos || {})) n.setAttribute(k, String(v));
    for (const f of filhos) n.append(f);
    return n;
  }

  function campoNumero(o) {
    const c = ui.campo({ ...o, tipo: 'text', maxlength: 12 });
    c.input.setAttribute('inputmode', 'decimal');
    return c;
  }

  // Tabela equivalente do gráfico, para leitor de tela e para quem quer os números.
  function tabelaEquivalente(titulo, cabecalho, linhas) {
    return el('details', { class: 'corpo2-tabela' },
      el('summary', { texto: titulo }),
      el('div', { class: 'corpo2-rolagem' },
        el('table', { class: 'corpo2-tab' },
          el('thead', null, el('tr', null, cabecalho.map((c) => el('th', { scope: 'col', texto: c })))),
          el('tbody', null, linhas.map((l) => el('tr', null, l.map((c) => el('td', { texto: String(c) }))))))));
  }

  function legenda(itens) {
    return el('ul', { class: 'corpo2-legenda' }, itens.map(([classe, texto]) =>
      el('li', null, el('span', { class: 'corpo2-chave corpo2-chave--' + classe, 'aria-hidden': 'true' }), texto)));
  }

  /* ---------- gráfico: peso ao longo do tempo (pontos, tendência e meta) ---------- */
  function graficoDoPeso(serie, meta) {
    if (serie.length < 2) return ui.vazio('O gráfico aparece com duas pesagens ou mais.');
    const L = 480, A = 220, mx = 12, my = 16;
    const pesos = serie.flatMap((p) => [p.peso, p.tendencia]);
    let lo = Math.min(...pesos), hi = Math.max(...pesos);
    if (hi - lo < 1) { lo -= 0.5; hi += 0.5; }
    const pad = (hi - lo) * 0.08; lo -= pad; hi += pad;
    // a meta só entra no desenho se couber perto dos dados; fora disso vai só no texto
    const metaNoGrafico = meta && meta >= lo - (hi - lo) && meta <= hi + (hi - lo);
    if (metaNoGrafico) { lo = Math.min(lo, meta - pad); hi = Math.max(hi, meta + pad); }
    const t0 = datas.deIso(serie[0].dia).getTime(), t1 = datas.deIso(serie[serie.length - 1].dia).getTime();
    const X = (p) => mx + (t1 === t0 ? 0 : (datas.deIso(p.dia).getTime() - t0) / (t1 - t0)) * (L - 2 * mx);
    const Y = (v) => A - my - ((v - lo) / (hi - lo)) * (A - 2 * my);
    const linha = (campo) => serie.map((p, i) => `${i ? 'L' : 'M'}${X(p).toFixed(1)} ${Y(p[campo]).toFixed(1)}`).join('');
    const primeiro = serie[0], ultimo = serie[serie.length - 1];
    const descricao = `Peso de ${datas.br(primeiro.dia)} a ${datas.br(ultimo.dia)}: de ${fmt(primeiro.peso)} para ${fmt(ultimo.peso)} kg, `
      + `tendência ${fmt(ultimo.tendencia)} kg, mínimo ${fmt(Math.min(...serie.map((p) => p.peso)))} e máximo ${fmt(Math.max(...serie.map((p) => p.peso)))} kg`
      + (meta ? `, meta ${fmt(meta)} kg.` : '.');
    const g = no('svg', { viewBox: `0 0 ${L} ${A}`, class: 'corpo2-svg', role: 'img', 'aria-label': descricao });
    for (let i = 0; i <= 3; i++) {
      const y = my + (i / 3) * (A - 2 * my);
      g.append(no('line', { x1: 0, x2: L, y1: y, y2: y, class: 'corpo2-grade' }));
    }
    if (metaNoGrafico) g.append(no('line', { x1: 0, x2: L, y1: Y(meta), y2: Y(meta), class: 'corpo2-meta-linha' }));
    g.append(no('path', { d: linha('peso'), class: 'corpo2-peso-linha' }));
    for (const p of serie) g.append(no('circle', { cx: X(p), cy: Y(p.peso), r: 3.5, class: 'corpo2-peso-ponto' }));
    g.append(no('path', { d: linha('tendencia'), class: 'corpo2-tendencia' }));
    const eixo = el('div', { class: 'corpo2-eixo', 'aria-hidden': 'true' },
      el('span', { texto: datas.br(primeiro.dia) }), el('span', { texto: `${fmt(Math.min(...serie.map((p) => p.peso)))} a ${fmt(Math.max(...serie.map((p) => p.peso)))} kg` }), el('span', { texto: datas.br(ultimo.dia) }));
    const ultimas = serie.slice(-30).reverse();
    return el('figure', { class: 'corpo2-figura' }, g, eixo,
      legenda([['peso', 'Pesagem'], ['tendencia', 'Tendência (média móvel)'], ...(metaNoGrafico ? [['meta', `Meta ${fmt(meta)} kg`]] : [])]),
      meta && !metaNoGrafico ? el('p', { class: 'dica', texto: `Meta de ${fmt(meta)} kg, fora da faixa do gráfico.` }) : null,
      tabelaEquivalente('Ver os pesos em tabela (até 30 últimos)', ['Dia', 'Peso (kg)', 'Tendência (kg)'],
        ultimas.map((p) => [datas.br(p.dia), fmt(p.peso), fmt(p.tendencia)])));
  }

  /* ---------- gráfico: calorias por dia ---------- */
  function graficoDeCalorias(dias, meta) {
    const L = 480, A = 200, folga = 8;
    const maximo = Math.max(meta * 1.1, ...dias.map((d) => d.kcal), 1);
    const larg = (L - 2 * folga) / dias.length;
    const Y = (v) => A - 4 - (v / maximo) * (A - 12);
    const total = dias.filter((d) => d.kcal > 0);
    const media = total.length ? Math.round(total.reduce((s, d) => s + d.kcal, 0) / total.length) : 0;
    const g = no('svg', { viewBox: `0 0 ${L} ${A}`, class: 'corpo2-svg', role: 'img',
      'aria-label': `Calorias por dia nos últimos ${dias.length} dias; ${total.length} dias com registro, média de ${media} kcal, meta de ${fmt(meta, 0)} kcal.` });
    dias.forEach((d, i) => {
      if (!d.kcal) return;
      const x = folga + i * larg + larg * 0.15, h = A - 4 - Y(d.kcal);
      g.append(no('rect', { x, y: Y(d.kcal), width: larg * 0.7, height: h, rx: 3, class: d.kcal > meta ? 'corpo2-barra corpo2-barra--acima' : 'corpo2-barra' }));
    });
    g.append(no('line', { x1: 0, x2: L, y1: Y(meta), y2: Y(meta), class: 'corpo2-meta-linha' }));
    return el('figure', { class: 'corpo2-figura' }, g,
      el('div', { class: 'corpo2-eixo', 'aria-hidden': 'true' }, el('span', { texto: datas.br(dias[0].dia) }), el('span', { texto: `meta ${fmt(meta, 0)} kcal` }), el('span', { texto: datas.br(dias[dias.length - 1].dia) })),
      legenda([['barra', 'Dentro da meta'], ['acima', 'Acima da meta'], ['meta', 'Meta de calorias']]),
      tabelaEquivalente('Ver as calorias em tabela', ['Dia', 'Calorias (kcal)', 'Proteína (g)', 'Carboidrato (g)', 'Gordura (g)'],
        dias.slice().reverse().map((d) => [datas.br(d.dia), fmt(d.kcal, 0), fmt(d.proteina), fmt(d.carbo), fmt(d.gordura)])));
  }

  /* ---------- gráfico: macros do dia (de onde vêm as calorias) ---------- */
  function graficoDeMacros(totais) {
    const kp = totais.proteina * 4, kc = totais.carbo * 4, kg = totais.gordura * 9, soma = kp + kc + kg;
    if (!soma) return ui.vazio('Sem macros neste dia. Anote uma refeição com proteína, carboidrato ou gordura.');
    const pct = (v) => Math.round((v / soma) * 100);
    const g = no('svg', { viewBox: '0 0 100 14', class: 'corpo2-svg corpo2-svg--macros', role: 'img', preserveAspectRatio: 'none',
      'aria-label': `Calorias dos macros: proteína ${pct(kp)}%, carboidrato ${pct(kc)}%, gordura ${pct(kg)}%.` });
    let x = 0;
    for (const [v, c] of [[kp, 'prot'], [kc, 'carbo'], [kg, 'gord']]) {
      const w = (v / soma) * 100;
      if (w) g.append(no('rect', { x, y: 0, width: w, height: 14, class: 'corpo2-macro corpo2-macro--' + c }));
      x += w;
    }
    return el('figure', { class: 'corpo2-figura' }, g,
      legenda([['prot', `Proteína ${pct(kp)}% (${fmt(totais.proteina)} g)`], ['carbo', `Carboidrato ${pct(kc)}% (${fmt(totais.carbo)} g)`],
        ['gord', `Gordura ${pct(kg)}% (${fmt(totais.gordura)} g)`]]));
  }

  /* ================================================================== DIETA ================================================================== */
  async function montarDieta(raiz) {
    const estado = { dia: datas.hoje(), dados: null, alimento: null, achados: [], busca: 0, temporizador: null };
    const dados0 = await pedir('/api/corpo/dieta');
    if (!dados0) return;
    estado.dados = dados0;
    estado.dia = dados0.dia;

    const topo = el('div', { class: 'corpo2-pilha' });
    const blocoForm = el('div', { class: 'corpo2-pilha' });
    const blocoMetas = el('div', { class: 'corpo2-pilha' });
    raiz.append(topo, blocoForm, blocoMetas);

    async function acao(caminho, corpo, ok) {
      const dados = await pedir(caminho, { dia: estado.dia, ...corpo });
      if (!dados) return null;
      estado.dados = dados;
      desenharTopo(); desenharMetas();
      if (ok) avisar(ok);
      return dados;
    }
    async function irParaDia(iso) {
      const dados = await pedir('/api/corpo/dieta?d=' + encodeURIComponent(iso));
      if (!dados) return;
      estado.dia = dados.dia; estado.dados = dados;
      desenharTopo(); desenharMetas();
    }

    /* --- o dia: navegação, barras, água, refeições, gráficos --- */
    function desenharTopo() {
      const d = estado.dados, nutrientes = d.nutrientes;
      const nav = el('div', { class: 'corpo2-nav' },
        ui.botao('Dia anterior', { pequeno: true, onclick: () => irParaDia(datas.somarDias(estado.dia, -1)) }),
        el('p', { class: 'corpo2-nav__dia', 'aria-live': 'polite', texto: ehHoje(estado.dia) ? 'Hoje, ' + datas.br(estado.dia) : datas.br(estado.dia) }),
        ui.botao('Próximo dia', { pequeno: true, desabilitado: estado.dia >= d.hoje, onclick: () => irParaDia(datas.somarDias(estado.dia, 1)) }),
        ehHoje(estado.dia) ? null : ui.botao('Ir para hoje', { pequeno: true, onclick: () => irParaDia(d.hoje) }));

      const barras = el('div', { class: 'corpo2-nutrientes' }, nutrientes.map(([chave, nome, unidade]) => {
        const v = d.totais[chave], m = d.metas[chave];
        const texto = `${fmt(v)} de ${fmt(m)} ${unidade}`;
        return el('div', { class: 'corpo2-nutriente' },
          el('div', { class: 'corpo2-nutriente__topo' }, el('span', { class: 'corpo2-nutriente__nome', texto: nome }), el('span', { class: 'corpo2-nutriente__valor', texto })),
          ui.barra(v, m, nome, texto));
      }));
      const acima = d.totais.kcal > d.metas.kcal ? el('p', { class: 'meta', texto: `${fmt(d.totais.kcal - d.metas.kcal)} kcal acima da meta deste dia.` }) : null;

      const copos = el('div', { class: 'corpo2-agua' },
        el('p', { class: 'corpo2-agua__conta', texto: `${d.agua} de ${d.meta_de_agua} copos` }),
        ui.botao('Mais um copo', { pequeno: true, onclick: () => acao('/api/corpo/dieta/agua', { copos: 1 }) }),
        ui.botao('Tirar um copo', { pequeno: true, desabilitado: d.agua <= 0, onclick: () => acao('/api/corpo/dieta/agua', { copos: -1 }) }));
      const tracos = el('div', { class: 'corpo2-copos', role: 'img', 'aria-label': `${d.agua} copos de água de uma meta de ${d.meta_de_agua}` },
        Array.from({ length: Math.max(d.meta_de_agua, d.agua) }, (_, i) => el('span', { class: 'corpo2-copo' + (i < d.agua ? ' corpo2-copo--cheio' : '') })));

      const lista = d.refeicoes.length
        ? el('ul', { class: 'corpo2-refeicoes' }, d.refeicoes.map((r) => {
          const numeros = r.kcal ? `${fmt(r.kcal, 0)} kcal · P ${fmt(r.proteina)} · C ${fmt(r.carbo)} · G ${fmt(r.gordura)} · F ${fmt(r.fibras)}` : 'sem números';
          return el('li', { class: 'corpo2-refeicao' },
            el('div', { class: 'corpo2-refeicao__corpo' },
              el('p', { class: 'corpo2-refeicao__nome', texto: `${r.nome}: ${r.texto || 'sem descrição'}` }),
              el('p', { class: 'corpo2-refeicao__meta', texto: `${numeros} · qualidade ${r.qualidade} de 5` })),
            ui.confirmar('Apagar', 'Apagar esta refeição?', () => acao('/api/corpo/dieta/apagar', { indice: r.indice }, 'Refeição apagada.')));
        }))
        : ui.vazio('Nenhuma refeição anotada neste dia.');

      const r = d.resumo;
      const semana = ui.pares([
        ['Dias com registro (7 dias)', `${r.dias_com_registro} de 7`], ['Dias com água na meta', `${r.dias_na_meta} de 7`],
        ['Calorias médias', r.kcal_media == null ? 'sem dados' : `${r.kcal_media} kcal`], ['Qualidade média', r.qualidade == null ? 'sem dados' : `${fmt(r.qualidade)} de 5`]]);

      topo.replaceChildren(
        ui.cartao('Dieta', nav, barras, acima, copos, tracos),
        ui.grade(
          ui.cartao('Refeições do dia', lista),
          ui.cartao('Última semana', semana)),
        ui.grade(
          ui.cartao('Calorias por dia', graficoDeCalorias(d.dias, d.metas.kcal)),
          ui.cartao('Macros do dia', graficoDeMacros(d.totais))));
    }

    /* --- anotar uma refeição, com busca na TACO --- */
    const hora = new Date().getHours();
    const tipoPadrao = hora < 10 ? 'cafe' : hora < 14 ? 'almoco' : hora < 18 ? 'lanche' : hora < 22 ? 'jantar' : 'ceia';
    const tipo = ui.seletor({ rotulo: 'Refeição', opcoes: estado.dados.tipos, valor: tipoPadrao });
    const qualidade = ui.seletor({ rotulo: 'Qualidade, de 1 a 5', opcoes: [[1, '1, longe do que eu queria'], [2, '2'], [3, '3'], [4, '4'], [5, '5, bem como eu queria']], valor: 3 });
    const texto = ui.campo({ rotulo: 'O que você comeu', placeholder: 'A busca preenche; você pode escrever', maxlength: 200 });
    const num = {};
    const gradeNum = el('div', { class: 'corpo2-numeros' }, estado.dados.nutrientes.map(([chave, nome, unidade]) => {
      num[chave] = campoNumero({ rotulo: `${nome} (${unidade})`, dica: chave === 'kcal' ? 'Vazio: calcula pelos macros.' : null });
      return num[chave].raiz;
    }));

    const busca = ui.campo({ rotulo: 'Buscar alimento (TACO e os seus)', placeholder: 'arroz, frango grelhado, banana...', maxlength: 80 });
    busca.input.setAttribute('type', 'search');
    busca.input.setAttribute('aria-controls', 'corpo2-achados');
    const achados = el('ul', { class: 'corpo2-achados', id: 'corpo2-achados', 'aria-label': 'Alimentos encontrados' });
    const recado = el('p', { class: 'dica', role: 'status', texto: '' });
    const gramas = campoNumero({ rotulo: 'Quantidade (g ou ml)', valor: '100' });
    const porcoes = el('div', { class: 'corpo2-porcoes', role: 'group', 'aria-label': 'Porções comuns' },
      [50, 100, 150, 200, 300].map((g) => ui.botao(`${g} g`, { pequeno: true, onclick: () => { gramas.input.value = String(g); } })));
    const somar = ui.botao('Somar à refeição', { desabilitado: true, onclick: somarPorcao });
    const apagarAlimento = el('span', { class: 'corpo2-apagar-alimento' });

    function desenharAchados() {
      achados.replaceChildren(...estado.achados.map((a) => {
        const marcado = estado.alimento && estado.alimento.nome === a.nome && estado.alimento.origem === a.origem;
        return el('li', null, el('button', { type: 'button', class: 'corpo2-achado' + (marcado ? ' corpo2-achado--marcado' : ''), 'aria-pressed': String(!!marcado),
          onclick: () => escolher(a) },
        el('span', { class: 'corpo2-achado__nome', texto: a.nome }),
        el('span', { class: 'corpo2-achado__meta', texto: `${fmt(a.kcal)} kcal por 100 g${a.origem === 'meu' ? ' · meu' : ''}` })));
      }));
    }
    function escolher(a) {
      estado.alimento = a;
      somar.disabled = false;
      desenharAchados();
      apagarAlimento.replaceChildren(a.origem === 'meu'
        ? ui.confirmar('Apagar este alimento meu', `Apagar "${a.nome}"?`, async () => {
          const r = await pedir('/api/corpo/alimentos/apagar', { nome: a.nome });
          if (!r) return;
          avisar('Alimento apagado.'); estado.alimento = null; somar.disabled = true; apagarAlimento.replaceChildren(); buscar(); desenharTopo();
        }) : '');
      recado.textContent = `${a.nome}: ${fmt(a.kcal)} kcal, P ${fmt(a.proteina)}, C ${fmt(a.carbo)}, G ${fmt(a.gordura)}, F ${fmt(a.fibras)} por 100 g.`;
    }
    async function buscar() {
      const q = busca.input.value.trim();
      const n = ++estado.busca;
      if (!q) { estado.achados = []; desenharAchados(); recado.textContent = ''; return; }
      const dados = await pedir('/api/corpo/alimentos?q=' + encodeURIComponent(q));
      if (!dados || n !== estado.busca) return;
      estado.achados = dados.alimentos;
      desenharAchados();
      recado.textContent = dados.alimentos.length ? `${dados.alimentos.length} resultado(s). Escolha um.` : 'Não achei na TACO nem entre os seus: crie o alimento abaixo.';
    }
    busca.input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); clearTimeout(estado.temporizador); buscar(); } });
    gramas.input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); somarPorcao(); } });
    busca.input.addEventListener('input', () => { clearTimeout(estado.temporizador); estado.temporizador = setTimeout(buscar, 250); });
    async function somarPorcao() {
      const a = estado.alimento;
      if (!a) return;
      const r = await pedir('/api/corpo/alimentos/porcao', { nome: a.nome, origem: a.origem, gramas: gramas.input.value });
      if (!r) return;
      for (const [chave] of estado.dados.nutrientes) num[chave].input.value = fmt(numeroDeTexto(num[chave].input.value) + r.porcao[chave]);
      const antes = texto.input.value.trim();
      texto.input.value = ((antes ? antes + '; ' : '') + `${a.nome} ${fmt(r.gramas)} g`).slice(0, 200);
      recado.textContent = `Somado: ${fmt(r.porcao.kcal)} kcal. Busque outro alimento ou registre a refeição.`;
    }

    /* alimento seu */
    const novoNome = ui.campo({ rotulo: 'Nome do alimento', placeholder: 'Marmita da firma, whey sabor baunilha', maxlength: 80 });
    const novoNum = {};
    const novoGrade = el('div', { class: 'corpo2-numeros' }, estado.dados.nutrientes.map(([chave, nome, unidade]) => {
      novoNum[chave] = campoNumero({ rotulo: `${nome} (${unidade}) em 100 g` });
      return novoNum[chave].raiz;
    }));
    const criar = el('details', { class: 'corpo2-criar' },
      el('summary', { texto: 'Não está na tabela? Criar meu alimento' }),
      el('form', { class: 'corpo2-form', onsubmit: async (e) => {
        e.preventDefault();
        const corpo = { nome: novoNome.input.value };
        for (const c of Object.keys(novoNum)) corpo[c] = novoNum[c].input.value;
        const r = await pedir('/api/corpo/alimentos', corpo);
        if (!r) return;
        avisar('Alimento salvo: ' + r.alimento.nome);
        novoNome.input.value = ''; for (const c of Object.values(novoNum)) c.input.value = '';
        criar.open = false;
        busca.input.value = r.alimento.nome;
        await buscar();
        if (estado.achados.length) escolher(estado.achados[0]);
        desenharTopo();
      } }, novoNome.raiz, novoGrade, ui.botao('Salvar alimento (valores por 100 g)', { tipo: 'submit' })));

    const formRefeicao = el('form', { class: 'corpo2-form', onsubmit: async (e) => {
      e.preventDefault();
      const corpo = { refeicao: tipo.select.value, texto: texto.input.value, qualidade: Number(qualidade.select.value) };
      for (const c of Object.keys(num)) corpo[c] = num[c].input.value;
      const dados = await acao('/api/corpo/dieta/refeicao', corpo, 'Refeição registrada.');
      if (!dados) return;
      texto.input.value = ''; for (const c of Object.values(num)) c.input.value = '';
    } },
    el('div', { class: 'corpo2-duas' }, tipo.raiz, qualidade.raiz),
    el('fieldset', { class: 'corpo2-busca' }, el('legend', { texto: 'Buscar na tabela TACO' }), busca.raiz, recado, achados,
      el('div', { class: 'corpo2-duas' }, gramas.raiz, porcoes), el('div', { class: 'corpo2-linha' }, somar, apagarAlimento)),
    texto.raiz, gradeNum,
    ui.botao('Registrar refeição', { primario: true, tipo: 'submit' }));
    // O formulário de criar alimento é um <form> próprio: fica fora do de registrar (form não aninha).
    blocoForm.append(ui.cartao('Anotar uma refeição', formRefeicao), ui.cartao('Alimento que não está na tabela', criar));

    /* --- metas --- */
    function desenharMetas() {
      const d = estado.dados;
      const campos = {};
      const form = el('form', { class: 'corpo2-form', onsubmit: async (e) => {
        e.preventDefault();
        const corpo = {}; for (const c of Object.keys(campos)) corpo[c] = campos[c].input.value;
        await acao('/api/corpo/dieta/metas', corpo, 'Metas guardadas.');
      } },
      el('div', { class: 'corpo2-numeros' }, d.nutrientes.map(([chave, nome, unidade]) => {
        campos[chave] = campoNumero({ rotulo: `Meta de ${nome.toLowerCase()} (${unidade})`, valor: fmt(d.metas[chave]) });
        return campos[chave].raiz;
      })),
      ui.botao('Guardar metas', { tipo: 'submit' }));
      let alvo;
      if (d.alvo) {
        const a = d.alvo;
        alvo = el('div', { class: 'corpo2-alvo' },
          el('p', { texto: `Pelo seu corpo: ${a.kcal} kcal por dia (${a.ajuste > 0 ? '+' : ''}${a.ajuste} sobre o gasto de ${d.gasto_estimado} kcal). Proteína ${a.proteina} g, gordura ${a.gordura} g, carboidrato ${a.carbo} g.` }),
          ...a.avisos.map((t) => el('p', { class: 'meta', texto: t })),
          ui.botao('Usar o alvo do corpo nas metas', { onclick: () => acao('/api/corpo/dieta/metas/alvo', {}, 'Metas atualizadas com o alvo do corpo.') }));
      } else {
        alvo = el('p', { class: 'meta', texto: 'Para calcular as metas pelo corpo, preencha o perfil e registre o peso na aba Medidas.' });
      }
      blocoMetas.replaceChildren(ui.cartao('Metas diárias', form, alvo,
        el('p', { class: 'dica', texto: `A meta de água (${d.meta_de_agua} copos) fica em Ajustes. Calorias e macros são estimativas: use como referência, não como regra.` })));
    }

    desenharTopo(); desenharMetas();
    return () => clearTimeout(estado.temporizador);
  }

  /* ================================================================== MEDIDAS ================================================================== */
  async function montarMedidas(raiz) {
    const estado = { dados: await pedir('/api/corpo/medidas'), dia: datas.hoje() };
    if (!estado.dados) return;
    const painel = el('div', { class: 'corpo2-raiz' });
    let abas;
    const recarregarAba = () => { const b = abas && abas.querySelector('[aria-selected="true"]'); if (b) b.click(); };
    const irParaAba = (n) => { const b = abas.querySelectorAll('[role="tab"]')[n]; if (b) b.click(); };

    async function enviar(caminho, corpo, ok) {
      const dados = await pedir(caminho, corpo);
      if (!dados) return null;
      estado.dados = dados;
      if (ok) avisar(ok);
      return dados;
    }

    /* --- resultados --- */
    function resultados(r) {
      const d = estado.dados, c = d.composicao, g = d.gasto;
      const peso = ui.cartao('Peso', ...d.linhas.map((t) => el('p', { class: 'corpo2-linha-texto', texto: t })),
        d.aviso ? el('p', { class: 'corpo2-aviso', role: 'note', texto: d.aviso }) : null,
        graficoDoPeso(d.serie, d.perfil.meta));

      const linhasComp = [];
      if (c.imc != null) linhasComp.push(['IMC', fmt(c.imc)]);
      if (c.rcq != null) linhasComp.push(['Cintura/quadril', fmt(c.rcq, 2)]);
      if (c.rce != null) linhasComp.push(['Cintura/altura', fmt(c.rce, 2)]);
      c.estimativas.forEach((e) => linhasComp.push([`Gordura por ${e.metodo}`, `${fmt(e.valor)}%${e.usada ? ' (usada)' : ''}`]));
      if (c.gordura) {
        linhasComp.push(['Massa gorda', `${fmt(c.massa_gorda)} kg`], ['Massa magra', `${fmt(c.massa_magra)} kg`]);
        if (c.ffmi != null) linhasComp.push(['FFMI', fmt(c.ffmi)]);
      }
      const composicao = ui.cartao('Composição corporal', linhasComp.length ? ui.pares(linhasComp)
        : ui.vazio('Registre as medidas na aba Registrar.'),
      c.rcq != null || c.rce != null ? el('p', { class: 'dica', texto: `Referências de menor risco: cintura/quadril abaixo de ${fmt(c.rcq_referencia, 2)}; cintura/altura abaixo de 0,50.` }) : null,
      c.gordura || !d.historico.length ? null : el('p', { class: 'dica', texto: 'Para estimar a gordura: meça cintura e pescoço (e quadril, se mulher), as dobras cutâneas, ou informe o % de uma bioimpedância.' }));

      const ini = g.inicial;
      const gasto = ui.cartao('Gasto calórico',
        ini ? el('p', { texto: `Inicial (fórmula): TMB ${ini.tmb} kcal (${ini.metodo}) x ${fmt(ini.fator, 3)} de atividade = ${ini.gasto} kcal por dia.` })
          : el('p', { class: 'meta', texto: 'Para o gasto inicial, preencha sexo, nascimento e altura na aba Perfil e registre o peso.' }),
        g.real ? el('p', { texto: `Real, pelo balanço dos últimos ${g.janela} dias: ${g.real} kcal (comeu em média ${g.kcal_media} kcal e o peso mudou ${g.kg_por_semana > 0 ? '+' : ''}${fmt(g.kg_por_semana, 2)} kg por semana).` }) : null,
        g.estimado ? el('p', { class: 'corpo2-destaque', texto: `Estimativa atual: ${g.estimado} kcal por dia, confiança ${Math.round(g.confianca * 100)}%.` }) : null,
        g.motivo ? el('p', { class: 'meta', texto: g.motivo }) : null,
        el('div', { class: 'corpo2-progresso' },
          [['Dias de dieta completos', g.dias_dieta, 21], ['Pesagens', g.pesagens, 10]].map(([nome, v, m]) =>
            el('div', null, el('p', { class: 'corpo2-nutriente__topo' }, el('span', { texto: nome }), el('span', { texto: `${v} de ${m}` })), ui.barra(Math.min(v, m), m, nome, `${v} de ${m}`)))),
        g.evolucao.length >= 2 ? el('p', { class: 'meta', texto: 'Evolução semanal: ' + g.evolucao.map((e) => `${datas.br(e.dia).slice(0, 5)} ${e.kcal}`).join(' · ') }) : null);

      let alvo;
      if (d.alvo) {
        const a = d.alvo;
        alvo = ui.cartao('Meta calórica',
          el('p', { class: 'corpo2-destaque', texto: `${d.objetivo_texto}: ${a.kcal} kcal por dia (${a.ajuste > 0 ? '+' : ''}${a.ajuste} sobre o gasto).` }),
          el('p', { texto: `Proteína ${a.proteina} g (2 g por kg), gordura ${a.gordura} g, carboidrato ${a.carbo} g.` }),
          ...a.avisos.map((t) => el('p', { class: 'meta', texto: t })),
          ui.botao('Aplicar às metas da dieta', { primario: true, onclick: async () => { if (await enviar('/api/corpo/medidas/alvo', {}, 'Metas da dieta atualizadas com este alvo.')) recarregarAba(); } }));
      } else {
        alvo = ui.cartao('Meta calórica', ui.vazio('Aparece quando houver um gasto estimado.'));
      }
      r.append(el('div', { class: 'corpo2-pilha' }, peso, ui.grade(composicao, gasto), alvo),
        el('p', { class: 'dica', texto: 'As fórmulas são estimativas e o peso oscila com água e sal: olhe a tendência. Medidas do corpo não rendem recompensa no jogo, de propósito.' }));
    }

    /* --- registrar --- */
    function registrar(r) {
      const d = estado.dados, reg = d.registro || {};
      const dia = ui.campo({ rotulo: 'Dia', tipo: 'date', valor: d.dia, max: d.hoje, obrigatorio: true });
      dia.input.addEventListener('change', async () => {
        if (!dia.input.value) return;
        const novo = await pedir('/api/corpo/medidas?d=' + encodeURIComponent(dia.input.value));
        if (novo) { estado.dados = novo; recarregarAba(); } else dia.input.value = d.dia;
      });
      const campos = {};
      const um = (chave, nome, unidade, dica) => { campos[chave] = campoNumero({ rotulo: `${nome} (${unidade})`, valor: reg[chave] != null ? fmt(reg[chave]) : '', dica }); return campos[chave].raiz; };
      const principais = el('div', { class: 'corpo2-numeros' }, um('peso', 'Peso', 'kg', 'Obrigatório.'), um('gordura', 'Gordura medida', '%'), um('cintura', 'Cintura', 'cm'));
      const fita = el('div', { class: 'corpo2-numeros' }, d.opcoes.medidas.map(([c, n, u]) => um(c, n, u)));
      const dobras = el('div', { class: 'corpo2-numeros' }, d.opcoes.dobras.map(([c, n]) => um('dobra_' + c, n, 'mm')));
      const form = el('form', { class: 'corpo2-form', onsubmit: async (e) => {
        e.preventDefault();
        const corpo = { dia: dia.input.value };
        for (const [c, f] of Object.entries(campos)) corpo[c] = f.input.value;
        const dados = await enviar('/api/corpo/medidas', corpo, `Medidas de ${rotuloDia(corpo.dia)} registradas.`);
        if (dados) recarregarAba();
      } },
      el('p', { class: 'dica', texto: 'Registre o que tiver: só o peso é obrigatório. As medidas anteriores continuam valendo para as contas até você anotar de novo. Fita sempre na mesma hora e no mesmo ponto.' }),
      dia.raiz, principais,
      el('h3', { class: 'corpo2-sub', texto: 'Fita métrica' }), fita,
      el('h3', { class: 'corpo2-sub', texto: 'Dobras cutâneas' }), dobras,
      ui.botao(d.registro ? `Atualizar medidas de ${rotuloDia(d.dia)}` : `Registrar medidas de ${rotuloDia(d.dia)}`, { primario: true, tipo: 'submit' }));
      r.append(ui.cartao('Registrar medidas', form));
    }

    /* --- histórico --- */
    function historico(r) {
      const h = estado.dados.historico;
      if (!h.length) { r.append(ui.cartao('Histórico', ui.vazio('Nenhum registro ainda.'))); return; }
      const extra = (x) => { const n = Object.keys(x).filter((k) => !['dia', 'peso', 'gordura', 'cintura'].includes(k)).length; return n ? `${n} outras` : ''; };
      const linhas = h.map((x) => el('tr', null,
        el('th', { scope: 'row', texto: datas.br(x.dia) }),
        el('td', { class: 'corpo2-acoes' },
          ui.botao('Editar', { pequeno: true, aria: `Editar o registro de ${datas.br(x.dia)}`, onclick: async () => {
            const dados = await pedir('/api/corpo/medidas?d=' + x.dia);
            if (dados) { estado.dados = dados; irParaAba(1); }
          } }),
          ui.confirmar('Apagar', `Apagar ${datas.br(x.dia)}?`, async () => {
            if (await enviar('/api/corpo/medidas/apagar', { dia: x.dia }, 'Registro apagado.')) recarregarAba();
          })),
        el('td', { texto: fmt(x.peso) }), el('td', { texto: x.gordura != null ? fmt(x.gordura) : '' }), el('td', { texto: x.cintura != null ? fmt(x.cintura) : '' }),
        el('td', { texto: extra(x) })));
      r.append(ui.cartao('Histórico por dia',
        el('div', { class: 'corpo2-rolagem' }, el('table', { class: 'corpo2-tab' },
          el('thead', null, el('tr', null, ['Dia', 'Ações', 'Peso (kg)', 'Gordura (%)', 'Cintura (cm)', 'Mais'].map((t) => el('th', { scope: 'col', texto: t })))),
          el('tbody', null, linhas))),
        h.length >= 120 ? el('p', { class: 'dica', texto: 'Mostrando os 120 registros mais recentes.' }) : null));
    }

    /* --- perfil --- */
    function perfil(r) {
      const d = estado.dados, p = d.perfil, o = d.opcoes;
      const altura = campoNumero({ rotulo: 'Altura (cm)', valor: p.altura != null ? fmt(p.altura) : '' });
      const meta = campoNumero({ rotulo: 'Peso-meta (kg)', valor: p.meta != null ? fmt(p.meta) : '', dica: 'Vazio apaga a meta.' });
      const sexo = ui.seletor({ rotulo: 'Sexo biológico (as fórmulas pedem)', opcoes: [['', 'Escolha'], ['m', 'Masculino'], ['f', 'Feminino']], valor: p.sexo });
      const nasc = ui.campo({ rotulo: 'Nascimento', tipo: 'date', valor: p.nascimento, max: d.hoje });
      const atividade = ui.seletor({ rotulo: 'Nível de atividade', opcoes: o.atividades, valor: p.atividade });
      const objetivo = ui.seletor({ rotulo: 'Objetivo', opcoes: o.objetivos, valor: p.objetivo });
      const ritmo = campoNumero({ rotulo: 'Ritmo (% do peso por semana)', valor: fmt(p.ritmo), dica: 'De 0,1 a 1. A perda é limitada a 25% de déficit.' });
      const form = el('form', { class: 'corpo2-form', onsubmit: async (e) => {
        e.preventDefault();
        const dados = await enviar('/api/corpo/perfil', { altura: altura.input.value, meta: meta.input.value, sexo: sexo.select.value, nascimento: nasc.input.value,
          atividade: atividade.select.value, objetivo: objetivo.select.value, ritmo: ritmo.input.value }, 'Perfil salvo.');
        if (dados) recarregarAba();
      } },
      el('div', { class: 'corpo2-numeros corpo2-numeros--largo' }, altura.raiz, meta.raiz, sexo.raiz, nasc.raiz, atividade.raiz, objetivo.raiz, ritmo.raiz),
      el('p', { class: 'dica', texto: 'O nível de atividade só vale para o gasto inicial: depois o gasto real, medido por peso e dieta, assume.' }),
      ui.botao('Salvar perfil', { primario: true, tipo: 'submit' }));
      r.append(ui.cartao('Perfil', form));
    }

    abas = ui.abas([
      { id: 'resultados', titulo: 'Resultados', montar: resultados },
      { id: 'registrar', titulo: 'Registrar', montar: registrar },
      { id: 'historico', titulo: 'Histórico', montar: historico },
      { id: 'perfil', titulo: 'Perfil', montar: perfil },
    ]);
    painel.append(abas);
    raiz.append(painel);
  }

  Kheiron.area({
    id: 'corpo',
    abas: [
      { id: 'dieta', titulo: 'Dieta', ordem: 30, montar: montarDieta },
      { id: 'medidas', titulo: 'Medidas', ordem: 40, montar: montarMedidas },
    ],
  });
})();
