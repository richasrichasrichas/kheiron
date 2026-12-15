/* Kheiron web, área Pessoas: Pessoas (corações, contatos, presentes, aniversários) e Hábitos.
   Dados de pessoas são sensíveis e do usuário: tudo entra por textContent. */
(() => {
  'use strict';
  const { el, svg, api, pedir, avisar, mostrarGanho, ui, datas } = Kheiron;
  const SVG = 'http://www.w3.org/2000/svg';

  const estado = { circulo: '', aberta: null, perfil: null, lista: null };

  /* ---------- pedaços comuns ---------- */
  function coracao(cheio) {
    const s = document.createElementNS(SVG, 'svg');
    s.setAttribute('viewBox', '0 0 24 24');
    s.setAttribute('aria-hidden', 'true');
    s.setAttribute('class', 'pessoas-coracao' + (cheio ? ' pessoas-coracao--cheio' : ''));
    const p = document.createElementNS(SVG, 'path');
    p.setAttribute('d', 'M12 20.500S3 15.200 3 9.200C3 6.500 5 4.500 7.400 4.500c1.800 0 3.400 1 4.600 2.700 1.200-1.700 2.800-2.700 4.600-2.700C19 4.500 21 6.500 21 9.200c0 6-9 11.300-9 11.300z');
    s.append(p);
    return s;
  }

  function coracoes(n, maximo) {
    const caixa = el('span', { class: 'pessoas-coracoes', role: 'img', 'aria-label': `${n} de ${maximo} corações` });
    for (let i = 0; i < maximo; i++) caixa.append(coracao(i < n));
    return caixa;
  }

  function textarea(rotulo, valor, o = {}) {
    const id = Kheiron.novoId('area');
    const t = el('textarea', { id, class: 'campo', rows: o.linhas || 3, maxlength: o.max, placeholder: o.placeholder });
    t.value = valor || '';
    return { raiz: el('div', { class: 'grupo' }, el('label', { class: 'rotulo', for: id, texto: rotulo }), t), input: t };
  }

  const opcoesDe = (lista, vazio) => [...(vazio ? [['', vazio]] : []), ...lista.map((o) => [o.chave, o.nome])];

  // refaz o desenho e devolve o foco ao controle que estava ativo (marcado com data-foco)
  function comFoco(fn) {
    const antes = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.foco : null;
    return Promise.resolve(fn()).then(() => {
      if (antes) { const novo = document.querySelector(`[data-foco="${antes}"]`); if (novo) novo.focus({ preventScroll: true }); }
    });
  }

  /* ================= PESSOAS ================= */
  async function montarPessoas(raiz) {
    const ctx = { raiz, vivo: true };
    const cabecalho = el('div', { class: 'pessoas-topo' });
    const corpo = el('div', { class: 'pessoas-layout' });
    raiz.append(cabecalho, corpo);

    async function carregarLista() {
      const q = estado.circulo ? '?circulo=' + encodeURIComponent(estado.circulo) : '';
      const dados = await pedir('/api/pessoas/lista' + q);
      if (dados && ctx.vivo) estado.lista = dados;
      return dados;
    }

    async function carregarPerfil() {
      if (!estado.aberta) { estado.perfil = null; return true; }
      const dados = await pedir('/api/pessoas/perfil?id=' + encodeURIComponent(estado.aberta));
      if (!dados) { estado.aberta = null; estado.perfil = null; return false; }
      estado.perfil = dados.pessoa;
      return true;
    }

    async function recarregar() {
      if (!(await carregarLista())) return;
      await carregarPerfil();
      if (ctx.vivo) desenhar();
    }

    async function abrir(id) {
      estado.aberta = id;
      await carregarPerfil();
      desenhar();
      window.scrollTo(0, 0);
      const t = corpo.querySelector('.pessoas-painel h2');
      if (t) { t.tabIndex = -1; t.focus({ preventScroll: true }); }
    }

    async function contato(p, acao) {
      const dados = await pedir('/api/pessoas/contato', { id: p.id, acao });
      if (!dados) return;
      mostrarGanho(dados);
      await comFoco(recarregar);
    }

    async function desfazer(p) {
      if (!(await pedir('/api/pessoas/desfazer', { id: p.id }))) return;
      await comFoco(recarregar);
    }

    /* ---- lista ---- */
    function cartaoDaPessoa(p) {
      const dias = p.falou_hoje ? 'Vocês já se falaram hoje' : p.dias_sem_contato ? `Sem contato há ${p.dias_sem_contato} dia(s)` : 'Cadastro de hoje';
      const detalhes = [el('span', { texto: dias })];
      if (p.esfriando && !p.falou_hoje) detalhes.push(el('span', { class: 'pessoas-selo', texto: 'esfriando' }));
      if (p.aniversario_em === 0) detalhes.push(el('span', { class: 'destaque', texto: 'aniversário hoje: afeto em dobro' }));
      else if (p.aniversario) detalhes.push(el('span', { texto: `aniversário ${p.aniversario}` + (p.aniversario_em <= 30 ? ` (em ${p.aniversario_em} dias)` : '') }));
      const feitas = p.acoes.filter((a) => a.feito).length;
      return el('li', { class: 'pessoas-cartao' + (p.id === estado.aberta ? ' pessoas-cartao--aberta' : '') + (p.esfriando && !p.falou_hoje ? ' pessoas-cartao--fria' : '') },
        el('div', { class: 'pessoas-cartao__topo' },
          el('button', { type: 'button', class: 'pessoas-nome', texto: p.nome, 'data-foco': 'nome-' + p.id, 'aria-label': `Abrir o perfil de ${p.nome}`, onclick: () => abrir(p.id) }),
          coracoes(p.coracoes, p.maximo)),
        el('p', { class: 'pessoas-sub', texto: [p.laco_nome, p.circulo_nome, p.fase].filter(Boolean).join(' · ') }),
        el('p', { class: 'pessoas-detalhes' }, ...detalhes),
        p.personalidade ? el('p', { class: 'pessoas-trecho', texto: 'Personalidade: ' + p.personalidade }) : null,
        p.gostos ? el('p', { class: 'pessoas-trecho', texto: 'Gosta de: ' + p.gostos }) : null,
        ...(p.comentarios || []).map((c) => el('p', { class: 'pessoas-trecho', texto: '› ' + c })),
        el('div', { class: 'pessoas-acoes', role: 'group', 'aria-label': `Registrar contato com ${p.nome}` },
          p.acoes.map((a) => el('button', {
            type: 'button', class: 'btn btn--secondary btn--pequeno' + (a.feito ? ' pessoas-feito' : ''), disabled: a.feito,
            'data-foco': `acao-${p.id}-${a.chave}`, title: `+${a.afeto} de afeto, quest ${a.quest}`,
            'aria-label': a.feito ? `${a.nome} já registrado hoje` : `${a.nome} com ${p.nome}: mais ${a.afeto} de afeto`,
            texto: (a.feito ? '✓ ' : '') + a.nome, onclick: () => contato(p, a.chave),
          })),
          feitas ? ui.botao('Desfazer', { pequeno: true, aria: `Desfazer o que foi marcado hoje com ${p.nome}`, onclick: () => desfazer(p) }) : null));
    }

    function filtro(dados) {
      if (dados.total < 2) return null;
      const s = ui.seletor({ rotulo: 'Círculo', valor: estado.circulo,
        opcoes: [['', 'Todos os círculos'], ...dados.circulos.map((c) => [c.chave, c.nome]), ['sem', 'Sem círculo']] });
      s.select.addEventListener('change', async () => { estado.circulo = s.select.value; await recarregar(); });
      return s.raiz;
    }

    function colunaDaLista(dados) {
      const col = el('div', { class: 'pessoas-lista' });
      if (dados.avisos.length) {
        col.append(ui.cartao('Avisos', el('ul', { class: 'pessoas-avisos' }, dados.avisos.map((t) => el('li', { texto: t })))));
      }
      const f = filtro(dados);
      if (f) col.append(f);
      if (!dados.pessoas.length) {
        col.append(ui.vazio(dados.total ? 'Ninguém nesse círculo.' : 'Ninguém aqui ainda. Cadastre quem você quer cuidar.'));
      } else {
        col.append(el('ul', { class: 'pessoas-itens' }, dados.pessoas.map(cartaoDaPessoa)));
      }
      return col;
    }

    /* ---- nova pessoa e cadastro em lote ---- */
    function formularioNovo(dados) {
      const nome = ui.campo({ rotulo: 'Nome', maxlength: 60, obrigatorio: true });
      const laco = ui.seletor({ rotulo: 'Laço', opcoes: opcoesDe(dados.lacos), valor: 'amigo' });
      const circulo = ui.seletor({ rotulo: 'Círculo', opcoes: opcoesDe(dados.circulos, '(nenhum)'), valor: dados.circulos.some((c) => c.chave === estado.circulo) ? estado.circulo : '' });
      const inicial = (c) => (dados.lacos.find((l) => l.chave === c) || {}).iniciais ?? 3;
      const cor = ui.campo({ rotulo: 'Corações para começar', tipo: 'number', min: 0, max: 10, step: 1, valor: inicial('amigo') });
      const dica = el('p', { class: 'dica', texto: (dados.lacos.find((l) => l.chave === 'amigo') || {}).descricao });
      laco.select.addEventListener('change', () => {
        cor.input.value = inicial(laco.select.value);
        dica.textContent = (dados.lacos.find((l) => l.chave === laco.select.value) || {}).descricao || '';
      });
      const form = el('form', { class: 'formulario', novalidate: true, onsubmit: async (ev) => {
        ev.preventDefault();
        if (!nome.input.value.trim()) { avisar('Dê um nome para cadastrar.', 'erro'); nome.input.focus(); return; }
        const r = await pedir('/api/pessoas/criar', { nome: nome.input.value, laco: laco.select.value, circulo: circulo.select.value, coracoes: Number(cor.input.value) });
        if (!r) return;
        estado.aberta = r.pessoa.id;
        await recarregar();
        window.scrollTo(0, 0);
      } }, nome.raiz, laco.raiz, dica, circulo.raiz, cor.raiz, ui.botao('Adicionar', { primario: true, tipo: 'submit' }));
      return ui.cartao('Nova pessoa', form);
    }

    function cadastroEmLote(dados) {
      const nomes = textarea('Nomes (separe por vírgula)', '', { linhas: 2, max: 600, placeholder: 'Ana, Bia, Caio' });
      const areaDosPapeis = el('div', { class: 'pessoas-papeis' });
      let pendentes = [];
      const buscar = ui.botao('Ver quem é novo', { onclick: async () => {
        const r = await pedir('/api/pessoas/novas?nomes=' + encodeURIComponent(nomes.input.value));
        if (!r) return;
        pendentes = r.novas.map((n) => ({
          nome: n, laco: ui.seletor({ rotulo: `O que ${n} é pra você?`, opcoes: opcoesDe(dados.lacos), valor: 'amigo' }),
          circulo: ui.seletor({ rotulo: `De onde vocês se conhecem?`, opcoes: opcoesDe(dados.circulos, '(não sei / nenhum)'), valor: '' }),
        }));
        areaDosPapeis.replaceChildren();
        if (!pendentes.length) { areaDosPapeis.append(ui.vazio('Todos esses já estão em Pessoas.')); return; }
        areaDosPapeis.append(...pendentes.map((p) => el('div', { class: 'pessoas-papel' }, el('p', { class: 'pessoas-papel__nome', texto: p.nome }), p.laco.raiz, p.circulo.raiz)),
          ui.botao('Cadastrar ' + (pendentes.length === 1 ? 'essa pessoa' : `essas ${pendentes.length} pessoas`), { onclick: async () => {
            const r2 = await pedir('/api/pessoas/cadastrar', { pessoas: pendentes.map((p) => ({ nome: p.nome, laco: p.laco.select.value, circulo: p.circulo.select.value })) });
            if (!r2) return;
            for (const t of r2.avisos || []) avisar(t);
            await recarregar();
          } }));
      } });
      return ui.cartao('Cadastrar vários de uma vez', nomes.raiz, buscar, areaDosPapeis);
    }

    /* ---- perfil ---- */
    function painelDoPerfil(dados, p) {
      const campos = {};
      const txt = (chave, rotulo, o = {}) => { const c = ui.campo({ rotulo, valor: p[chave] || '', maxlength: o.max || 120, placeholder: o.dica }); campos[chave] = c.input; return c.raiz; };
      const area = (chave, rotulo, o = {}) => { const c = textarea(rotulo, p[chave], { max: o.max, linhas: o.linhas }); campos[chave] = c.input; return c.raiz; };
      const laco = ui.seletor({ rotulo: 'Laço', opcoes: opcoesDe(dados.lacos), valor: p.laco });
      const circulo = ui.seletor({ rotulo: 'Círculo (trabalho, faculdade, vida...)', opcoes: opcoesDe(dados.circulos, '(nenhum)'), valor: p.circulo });
      const dicaLaco = el('p', { class: 'dica', texto: (dados.lacos.find((l) => l.chave === p.laco) || {}).descricao });
      laco.select.addEventListener('change', () => { dicaLaco.textContent = (dados.lacos.find((l) => l.chave === laco.select.value) || {}).descricao || ''; });

      const preferencias = { gostos: {}, desgostos: {} };
      const bloco = (lado, titulo, valores) => el('details', { class: 'pessoas-pref', open: lado === 'gostos' },
        el('summary', { texto: titulo }),
        el('div', { class: 'pessoas-pref__campos' }, dados.categorias.map((c) => {
          const campo = ui.campo({ rotulo: c.nome, valor: valores[c.chave] || '', placeholder: c.exemplo, maxlength: 200 });
          preferencias[lado][c.chave] = campo.input;
          return campo.raiz;
        })));

      const form = el('form', { class: 'formulario pessoas-form', novalidate: true, onsubmit: async (ev) => {
        ev.preventDefault();
        const corpo = { id: p.id, laco: laco.select.value, circulo: circulo.select.value, gostos: {}, desgostos: {} };
        for (const [k, c] of Object.entries(campos)) corpo[k] = c.value;
        for (const lado of ['gostos', 'desgostos']) for (const [k, c] of Object.entries(preferencias[lado])) corpo[lado][k] = c.value;
        const r = await pedir('/api/pessoas/editar', corpo);
        if (!r) return;
        avisar('Perfil salvo.');
        await comFoco(recarregar);
      } },
        txt('nome', 'Como você chama', { max: 60 }), txt('nome_completo', 'Nome completo'),
        laco.raiz, dicaLaco, circulo.raiz, txt('aniversario', 'Aniversário (dia/mês)', { max: 10, dica: '07/03' }),
        area('contatos', 'Contatos (um por linha)', { max: 1000 }),
        txt('personalidade', 'Personalidade percebida', { max: 200, dica: 'tímida, intensa, brincalhona' }),
        area('observacoes', 'Observações importantes', { max: 2000, linhas: 4 }),
        bloco('gostos', 'Gostos', p.gostos_por_categoria), bloco('desgostos', 'Desgostos', p.desgostos_por_categoria),
        ui.botao('Salvar', { primario: true, tipo: 'submit' }));

      const topo = el('div', { class: 'pessoas-perfil__topo' },
        ui.botao('Voltar à lista', { pequeno: true, onclick: () => { estado.aberta = estado.perfil = null; desenhar(); } }),
        el('div', null,
          el('h2', { class: 'h2 pessoas-perfil__nome', texto: p.nome }),
          el('p', { class: 'pessoas-sub', texto: [p.laco_nome, p.circulo_nome, p.fase].filter(Boolean).join(' · ') + ` · ${p.afeto} de ${p.afeto_maximo} pontos de afeto` })),
        coracoes(p.coracoes, p.maximo));

      const remover = el('div', { class: 'pessoas-remover' },
        ui.confirmar('Remover pessoa', `Remover ${p.nome}? Os corações se perdem; o XP já ganho fica.`, async () => {
          const r = await pedir('/api/pessoas/apagar', { id: p.id });
          if (!r) return;
          for (const t of r.avisos || []) avisar(t);
          estado.aberta = estado.perfil = null;
          await recarregar();
        }));

      return el('div', { class: 'pessoas-painel' }, ui.cartao(null, topo), ui.cartao('Dados e preferências', form), presentes(p), remover);
    }

    function presentes(p) {
      const lista = p.presentes.length
        ? el('ul', { class: 'pessoas-presentes' }, p.presentes.map((x) => el('li', null,
          el('span', { class: 'pessoas-presentes__ideia', texto: x.ideia }),
          x.link ? el('a', { class: 'btn btn--secondary btn--pequeno', href: x.link, target: '_blank', rel: 'noopener noreferrer', texto: 'Abrir', 'aria-label': `Abrir o link de ${x.ideia}` }) : null,
          ui.botao('Apagar', { pequeno: true, aria: `Apagar a ideia ${x.ideia}`, onclick: async () => {
            if (await pedir('/api/pessoas/presente/apagar', { id: p.id, indice: x.indice })) await recarregar();
          } }))))
        : ui.vazio('Nenhuma ideia ainda.');
      const ideia = ui.campo({ rotulo: 'Ideia de presente', maxlength: 120 });
      const link = ui.campo({ rotulo: 'Link (opcional)', maxlength: 300, placeholder: 'loja.com/produto' });
      const form = el('form', { class: 'formulario', novalidate: true, onsubmit: async (ev) => {
        ev.preventDefault();
        if (await pedir('/api/pessoas/presente', { id: p.id, ideia: ideia.input.value, link: link.input.value })) await recarregar();
      } }, ideia.raiz, link.raiz, ui.botao('Anotar ideia', { tipo: 'submit' }));
      return ui.cartao('Ideias de presente', lista, form);
    }

    function painelVazio(dados) {
      return el('div', { class: 'pessoas-painel' }, formularioNovo(dados), cadastroEmLote(dados),
        el('p', { class: 'dica', texto: 'Toque no nome de alguém para abrir o perfil.' }));
    }

    function desenhar() {
      const dados = estado.lista;
      if (!dados) return;
      const aberto = Boolean(estado.perfil);
      corpo.className = 'pessoas-layout' + (aberto ? ' pessoas-layout--aberto' : '');
      corpo.replaceChildren(colunaDaLista(dados), aberto ? painelDoPerfil(dados, estado.perfil) : painelVazio(dados));
    }

    if (!(await carregarLista())) return;
    await carregarPerfil();
    if (ctx.vivo) desenhar();
    return () => { ctx.vivo = false; };
  }

  /* ================= HÁBITOS ================= */
  async function montarHabitos(raiz) {
    const ctx = { vivo: true, editando: null, dados: null };
    const novo = el('div', { class: 'habitos-novo' });
    const lista = el('div', { class: 'habitos-lista' });
    raiz.append(el('div', { class: 'habitos-layout' }, lista, novo));

    async function recarregar() {
      const dados = await pedir('/api/habitos');
      if (!dados || !ctx.vivo) return;
      ctx.dados = dados;
      desenhar();
    }

    const rende = (h) => `+${h.xp} XP · +${h.moedas} moedas` + (h.skill_nome ? ` · ${h.skill_nome}` : '');

    function tira(h) {
      // duas fileiras de 15 dias (a de baixo é a mais recente): cabe no celular sem encolher demais
      const q = 14, g = 4, porLinha = 15, linhas = Math.ceil(h.dias.length / porLinha);
      const largura = porLinha * (q + g) - g, altura = linhas * (q + g) - g;
      const s = document.createElementNS(SVG, 'svg');
      const feitos = h.dias.filter((d) => d.estado === 'feito').length;
      s.setAttribute('viewBox', `0 0 ${largura} ${altura}`);
      s.setAttribute('class', 'habitos-tira');
      s.setAttribute('role', 'img');
      s.setAttribute('aria-label', `Últimos ${h.dias.length} dias: ${feitos} feitos. Sequência ${h.sequencia}, recorde ${h.recorde}.`);
      h.dias.forEach((d, n) => {
        const r = document.createElementNS(SVG, 'rect');
        r.setAttribute('x', (n % porLinha) * (q + g)); r.setAttribute('y', Math.floor(n / porLinha) * (q + g));
        r.setAttribute('width', q); r.setAttribute('height', q); r.setAttribute('rx', 3);
        r.setAttribute('class', 'habitos-dia habitos-dia--' + d.estado);
        const t = document.createElementNS(SVG, 'title');
        t.textContent = `${datas.br(d.dia)}: ${{ feito: 'feito', perdido: 'perdido', descanso: 'descanso', hoje: 'hoje', antes: 'antes do hábito' }[d.estado]}`;
        r.append(t);
        s.append(r);
      });
      return s;
    }

    async function marcar(h) {
      const r = await pedir('/api/habitos/marcar', { id: h.id });
      if (!r) return;
      mostrarGanho(r);
      await comFoco(recarregar);
    }

    function formularioDeEdicao(h, dados) {
      const titulo = ui.campo({ rotulo: 'Nome do hábito', valor: h.titulo, maxlength: 120 });
      const dif = ui.seletor({ rotulo: 'Dificuldade', opcoes: dados.dificuldades.map((d) => [d.chave, `${d.nome} (${d.xp} XP)`]), valor: h.dificuldade });
      const skill = ui.seletor({ rotulo: 'Skill', opcoes: opcoesDe(dados.skills, '(nenhuma)'), valor: h.skill });
      return el('form', { class: 'formulario habitos-edicao', novalidate: true, onsubmit: async (ev) => {
        ev.preventDefault();
        const r = await pedir('/api/habitos/editar', { id: h.id, titulo: titulo.input.value, dificuldade: dif.select.value, skill: skill.select.value });
        if (!r) return;
        ctx.editando = null;
        avisar('Hábito salvo.');
        await recarregar();
      } }, titulo.raiz, dif.raiz, skill.raiz,
        ui.linha(ui.botao('Salvar hábito', { tipo: 'submit' }), ui.botao('Cancelar', { onclick: () => { ctx.editando = null; desenhar(); } })));
    }

    function cartaoDoHabito(h, dados) {
      const editando = ctx.editando === h.id;
      return el('li', { class: 'habitos-item' },
        el('div', { class: 'habitos-item__topo' },
          el('div', { class: 'habitos-item__titulo' },
            el('h3', { class: 'habitos-nome', texto: h.titulo }),
            el('p', { class: 'habitos-sub', texto: `sequência ${h.sequencia} · recorde ${h.recorde}` }),
            el('p', { class: 'habitos-sub', texto: 'Rende ' + rende(h) })),
          ui.botao(h.feito_hoje ? 'Desfazer hoje' : 'Concluir hoje', { primario: false, classe: h.feito_hoje ? 'habitos-feito' : '', aria: `${h.feito_hoje ? 'Desfazer' : 'Concluir hoje'}: ${h.titulo}`, onclick: () => marcar(h) })),
        tira(h),
        editando ? formularioDeEdicao(h, dados) : ui.linha(
          ui.botao('Editar', { pequeno: true, aria: `Editar ${h.titulo}`, onclick: () => { ctx.editando = h.id; desenhar(); } }),
          ui.confirmar('Apagar', `Apagar “${h.titulo}”?`, async () => {
            if (await pedir('/api/habitos/apagar', { id: h.id })) { avisar('Hábito apagado.'); await recarregar(); }
          })));
    }

    function formularioNovo(dados) {
      const titulo = ui.campo({ rotulo: 'Nome do hábito', maxlength: 120, placeholder: 'alongar por 10 minutos' });
      const dif = ui.seletor({ rotulo: 'Dificuldade', opcoes: dados.dificuldades.map((d) => [d.chave, `${d.nome} (${d.xp} XP, ${d.moedas} moedas)`]), valor: 'facil' });
      const skill = ui.seletor({ rotulo: 'Skill', opcoes: opcoesDe(dados.skills, '(nenhuma)'), valor: '' });
      const form = el('form', { class: 'formulario', novalidate: true, onsubmit: async (ev) => {
        ev.preventDefault();
        if (!titulo.input.value.trim()) { avisar('Dê um nome ao hábito.', 'erro'); titulo.input.focus(); return; }
        if (!(await pedir('/api/habitos/criar', { titulo: titulo.input.value, dificuldade: dif.select.value, skill: skill.select.value }))) return;
        avisar('Hábito criado.');
        await recarregar();
      } }, titulo.raiz, dif.raiz, skill.raiz, ui.botao('Criar hábito', { primario: true, tipo: 'submit' }));
      return ui.cartao('Novo hábito', form, el('p', { class: 'dica', texto: 'Um hábito é uma quest que se repete todo dia. Cada dia feito rende o XP da dificuldade e aumenta a sequência.' }));
    }

    function desenhar() {
      const dados = ctx.dados;
      lista.replaceChildren(ui.cartao('Hábitos, últimos 30 dias', dados.habitos.length
        ? el('ul', { class: 'habitos-itens' }, dados.habitos.map((h) => cartaoDoHabito(h, dados)))
        : ui.vazio('Nenhum hábito ainda. Crie o primeiro ao lado.')));
      novo.replaceChildren(formularioNovo(dados));
    }

    await recarregar();
    return () => { ctx.vivo = false; };
  }

  Kheiron.area({
    id: 'pessoas', titulo: 'Pessoas', ordem: 5,
    abas: [
      { id: 'pessoas', titulo: 'Pessoas', ordem: 10, montar: montarPessoas },
      { id: 'habitos', titulo: 'Hábitos', ordem: 20, montar: montarHabitos },
    ],
  });
})();
