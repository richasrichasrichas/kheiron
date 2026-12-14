/* Kheiron web, área Ajustes (abas: Geral, Aparência, Estudo, Programas, Registro, Ajuda, Sistema). Veja web/CONTRATO.md.
   Este arquivo também aplica a aparência escolhida (tema, destaque, fonte, densidade, texto) à página toda assim que carrega:
   primeiro do localStorage (sem piscar), depois do servidor. Programas: só listar e abrir; criar/editar fica no app. */
(() => {
  'use strict';
  const { el, ui, pedir, avisar, api } = Kheiron;
  const CHAVE = 'kheiron-aparencia';

  /* ---------- aparência: vale para a página toda ---------- */
  function aplicarAparencia(a) {
    if (!a || !a.tokens) return;
    const raiz = document.documentElement;
    for (const [nome, cor] of Object.entries(a.tokens)) raiz.style.setProperty(nome, cor);
    if (a.fonte_css) raiz.style.setProperty('--k-fonte', a.fonte_css);
    raiz.style.fontSize = `${a.config.texto}%`;
    raiz.dataset.densidade = a.config.densidade;
    raiz.dataset.tema = a.config.tema || 'caderno';
    try {
      localStorage.setItem(CHAVE, JSON.stringify({ tokens: a.tokens, fonte_css: a.fonte_css, config: { texto: a.config.texto, densidade: a.config.densidade, tema: a.config.tema } }));
    } catch (e) { /* armazenamento bloqueado: o servidor vale */ }
  }
  Kheiron.aplicarAparencia = aplicarAparencia;

  try {
    const guardada = JSON.parse(localStorage.getItem(CHAVE) || 'null');
    if (guardada) aplicarAparencia(guardada);
  } catch (e) { /* guardado torto: ignora */ }
  api('/api/sistema/aparencia').then(({ ok, dados }) => { if (ok) aplicarAparencia(dados); }).catch(() => {});

  /* ---------- pequenos blocos ---------- */
  const nota = (texto) => el('p', { class: 'dica', texto });
  const NOTA_SEM_TRAVAS = 'O modo sem travas e o modo debug existem só no aplicativo do computador, por segurança: não dá para ligá-los por aqui.';

  // Marca de ocupado para impedir toque duplo enquanto o servidor responde.
  async function enviando(botao, fazer) {
    if (botao) botao.disabled = true;
    try { return await fazer(); } finally { if (botao) botao.disabled = false; }
  }

  /* ---------- Geral ---------- */
  async function montarGeral(raiz) {
    const d = await pedir('/api/sistema/ajustes');
    if (!d) return;
    const status = el('p', { class: 'meta', role: 'status', 'aria-live': 'polite' });

    const interruptor = (rotulo, chave, atual, dica) => {
      const c = ui.caixa({ rotulo, marcada: atual, onchange: async () => {
        c.input.disabled = true;
        const r = await pedir('/api/sistema/ajustes', { [chave]: c.input.checked });
        c.input.disabled = false;
        if (r) { c.input.checked = !!r[chave]; status.textContent = 'Salvo.'; } else c.input.checked = !c.input.checked;
      } });
      return el('div', { class: 'sis-interruptor' }, c.raiz, dica ? el('p', { class: 'dica sis-dica-caixa', texto: dica }) : null);
    };

    const agua = ui.campo({ rotulo: 'Meta de água por dia (copos)', tipo: 'number', valor: d.meta_agua, min: 1, max: 20, step: 1, obrigatorio: true });
    const deitar = ui.campo({ rotulo: 'Hora de deitar', tipo: 'time', valor: d.deitar, obrigatorio: true });
    const acordar = ui.campo({ rotulo: 'Hora de acordar', tipo: 'time', valor: d.acordar, obrigatorio: true });
    const alvo = ui.campo({ rotulo: 'Meta de sono (horas)', tipo: 'number', valor: String(d.alvo_horas), min: 4, max: 12, step: 0.5, obrigatorio: true, dica: 'Entre 4 e 12 horas.' });
    const salvar = ui.botao('Salvar metas e sono', { primario: true, tipo: 'submit' });
    const form = el('form', { class: 'formulario sis-form-largo', novalidate: true, onsubmit: async (e) => {
      e.preventDefault();
      const r = await enviando(salvar, () => pedir('/api/sistema/ajustes', {
        meta_agua: Number(agua.input.value), deitar: deitar.input.value, acordar: acordar.input.value, alvo_horas: Number(String(alvo.input.value).replace(',', '.')) }));
      if (r) { status.textContent = 'Metas e sono salvos.'; avisar('Metas e sono salvos.'); }
    } }, el('div', { class: 'sis-campos' }, agua.raiz, deitar.raiz, acordar.raiz, alvo.raiz), ui.linha(salvar));

    raiz.append(ui.grade(
      ui.cartao('Jogo e avisos',
        interruptor('Tocar um som curto ao concluir uma quest', 'som', d.som),
        interruptor('Mostrar o companheiro na tela principal do app', 'pet', d.pet),
        interruptor('Avisos de cobrança às 8h, 12h, 18h e 22h', 'cobranca', d.cobranca, 'Liga o timer do systemd do computador.'),
        status),
      ui.cartao('Metas e sono', form),
      ui.cartao('Fica só no aplicativo', nota(NOTA_SEM_TRAVAS))));
  }

  /* ---------- Aparência ---------- */
  async function montarAparencia(raiz) {
    let d = await pedir('/api/sistema/aparencia');
    if (!d) return;
    const rotulosTexto = Object.fromEntries(d.escalas.map((e) => [e, `${e}%`]));
    const NOME_FONTE = { Inter: 'Inter', Sistema: 'Sistema', Serifada: 'Serifada', 'Monoespaçada': 'Monoespaçada' };
    const grupo = el('div', { class: 'sis-temas', role: 'radiogroup', 'aria-label': 'Tema' });
    const selAcento = ui.seletor({ rotulo: 'Cor de destaque', opcoes: d.acentos.map((a) => [a.id, a.nome]), valor: d.config.acento });
    const selFonte = ui.seletor({ rotulo: 'Fonte', opcoes: d.fontes.map((f) => [f.id, NOME_FONTE[f.id] || f.id]), valor: d.config.fonte });
    const selDens = ui.seletor({ rotulo: 'Densidade', opcoes: d.densidades.map((x) => [x.id, x.nome]), valor: d.config.densidade });
    const selTexto = ui.seletor({ rotulo: 'Tamanho do texto', opcoes: d.escalas.map((e) => [String(e), rotulosTexto[e]]), valor: String(d.config.texto) });

    function desenharTemas() {
      grupo.replaceChildren(...d.temas.map((t) => {
        const ativo = d.config.tema === t.id;
        const b = el('button', { type: 'button', class: 'sis-tema', role: 'radio', 'aria-checked': String(ativo), onclick: () => mudar({ tema: t.id }) },
          el('span', { class: 'sis-tema__amostra', 'aria-hidden': 'true' }, el('span', { class: 'sis-tema__tinta' }), el('span', { class: 'sis-tema__tinta sis-tema__tinta--curta' }), el('span', { class: 'sis-tema__acento' })),
          el('span', { class: 'sis-tema__nome', texto: t.nome }));
        const amostra = b.firstChild;
        amostra.style.setProperty('--a-bg', t.tokens['--bg']);
        amostra.style.setProperty('--a-tinta', t.tokens['--tinta']);
        amostra.style.setProperty('--a-acento', t.tokens['--acento']);
        amostra.style.setProperty('--a-linha', t.tokens['--linha-forte']);
        return b;
      }));
    }

    async function mudar(parte) {
      const novo = await pedir('/api/sistema/aparencia', parte);
      if (!novo) { sincronizar(); return; }
      d = novo;
      aplicarAparencia(d);
      sincronizar();
      status.textContent = 'Aparência salva.';
    }
    function sincronizar() {
      desenharTemas();
      selAcento.select.value = d.config.acento; selFonte.select.value = d.config.fonte;
      selDens.select.value = d.config.densidade; selTexto.select.value = String(d.config.texto);
    }
    selAcento.select.addEventListener('change', () => mudar({ acento: selAcento.select.value }));
    selFonte.select.addEventListener('change', () => mudar({ fonte: selFonte.select.value }));
    selDens.select.addEventListener('change', () => mudar({ densidade: selDens.select.value }));
    selTexto.select.addEventListener('change', () => mudar({ texto: Number(selTexto.select.value) }));
    const status = el('p', { class: 'meta', role: 'status', 'aria-live': 'polite' });
    const restaurar = ui.botao('Restaurar a aparência padrão', { onclick: async () => {
      const novo = await pedir('/api/sistema/aparencia/restaurar', {});
      if (novo) { d = novo; aplicarAparencia(d); sincronizar(); status.textContent = 'Aparência padrão restaurada.'; }
    } });
    desenharTemas();
    raiz.append(ui.grade(
      ui.cartao('Tema', grupo, nota('Os seis temas do aplicativo. A escolha vale para a página toda e também para o app do computador.')),
      ui.cartao('Ajustes', el('div', { class: 'sis-campos sis-campos--col' }, selAcento.raiz, selFonte.raiz, selDens.raiz, selTexto.raiz),
        ui.linha(restaurar), status,
        nota('A transparência da janela só existe no aplicativo do computador.'))));
  }

  /* ---------- Estudo ---------- */
  async function montarEstudo(raiz) {
    let d = await pedir('/api/sistema/estudo');
    if (!d) return;
    let frentes = d.frentes.map((f) => ({ ...f }));
    const status = el('p', { class: 'meta', role: 'status', 'aria-live': 'polite' });
    const lista = el('ul', { class: 'sis-frentes' });
    const resumo = el('p', { class: 'meta' });
    const progresso = el('div', { class: 'frentes' });

    function desenharProgresso() {
      resumo.textContent = d.resumo;
      progresso.replaceChildren(...(d.ciclo.frentes.length ? d.ciclo.frentes.map((f) => el('div', null,
        el('div', { class: 'frente__topo' }, el('span', { class: 'frente__nome', texto: f.nome }), el('span', { class: 'frente__conta', texto: `${Math.min(f.feitos, f.meta)}/${f.meta}` })),
        ui.barra(Math.min(f.feitos, f.meta), f.meta, `${f.nome}: ${Math.min(f.feitos, f.meta)} de ${f.meta} blocos`)))
        : [ui.vazio('Nenhuma frente ativa.')]));
    }

    function mover(n, delta) { [frentes[n], frentes[n + delta]] = [frentes[n + delta], frentes[n]]; desenharLista(); }

    function desenharLista() {
      lista.replaceChildren(...(frentes.length ? frentes.map((f, n) => {
        const nome = ui.campo({ rotulo: 'Nome da frente', valor: f.nome, maxlength: 60 });
        nome.input.addEventListener('input', () => { f.nome = nome.input.value; });
        const blocos = ui.campo({ rotulo: 'Blocos por ciclo', tipo: 'number', valor: f.blocos, min: 1, max: 99, step: 1 });
        blocos.input.addEventListener('input', () => { f.blocos = Number(blocos.input.value); });
        const prog = ui.seletor({ rotulo: 'Programa ligado', opcoes: [['', 'sem programa'], ...d.programas.map((p) => [p, p])], valor: f.programa || '' });
        prog.select.addEventListener('change', () => { f.programa = prog.select.value; });
        const ativa = ui.caixa({ rotulo: 'Ativa (desmarque para pausar)', marcada: f.ativa, onchange: () => { f.ativa = ativa.input.checked; } });
        const acima = ui.botao('Subir', { pequeno: true, desabilitado: n === 0, aria: `Subir ${f.nome || 'a frente'}`, onclick: () => mover(n, -1) });
        const abaixo = ui.botao('Descer', { pequeno: true, desabilitado: n === frentes.length - 1, aria: `Descer ${f.nome || 'a frente'}`, onclick: () => mover(n, 1) });
        const tirar = ui.confirmar('Tirar', 'Tirar esta frente?', () => { frentes.splice(n, 1); desenharLista(); });
        return el('li', { class: 'sis-frente' },
          el('div', { class: 'sis-campos' }, nome.raiz, blocos.raiz, prog.select.parentNode),
          ativa.raiz, ui.linha(acima, abaixo, tirar));
      }) : [el('li', null, ui.vazio('Nenhuma frente. Adicione uma abaixo.'))]));
    }

    const novoNome = ui.campo({ rotulo: 'Nova frente', placeholder: 'ex.: Cálculo II', maxlength: 60 });
    const novoBlocos = ui.campo({ rotulo: 'Blocos por ciclo', tipo: 'number', valor: 4, min: 1, max: 99, step: 1 });
    const adicionar = ui.botao('Adicionar à lista', { onclick: () => {
      const nome = novoNome.input.value.trim();
      if (!nome) { avisar('Escreva o nome da frente.', 'erro'); novoNome.input.focus(); return; }
      frentes.push({ nome, blocos: Number(novoBlocos.input.value) || 1, ativa: true, programa: '' });
      novoNome.input.value = '';
      desenharLista();
    } });
    const salvar = ui.botao('Salvar frentes', { primario: true, tipo: 'submit' });
    const form = el('form', { class: 'formulario sis-form-largo', novalidate: true, onsubmit: async (e) => {
      e.preventDefault();
      const r = await enviando(salvar, () => pedir('/api/sistema/estudo', { frentes }));
      if (r) { d = r; frentes = d.frentes.map((f) => ({ ...f })); desenharLista(); desenharProgresso(); avisar('Frentes salvas.'); status.textContent = 'Frentes salvas.'; }
    } }, lista, ui.linha(salvar), status);

    async function recomecar(novo) {
      const r = await pedir('/api/sistema/estudo/recomecar', { novo });
      if (r) { d = r; desenharProgresso(); avisar(r.aviso); }
    }

    desenharLista();
    desenharProgresso();
    raiz.append(ui.grade(
      ui.cartao('Ciclo de estudo', resumo, progresso,
        nota('Cada tarefa concluída cujo título começa com o nome da frente conta como um bloco. O ciclo fecha quando todas as frentes ativas batem a meta.'),
        ui.linha(ui.confirmar('Recomeçar a contagem hoje', 'Zerar os blocos deste ciclo?', () => recomecar(false)),
          ui.confirmar('Começar o próximo ciclo hoje', 'Zerar e passar ao próximo número?', () => recomecar(true)))),
      ui.cartao('Frentes', form,
        el('div', { class: 'sis-nova' }, novoNome.raiz, novoBlocos.raiz, adicionar))));
  }

  /* ---------- Programas: só listar e abrir ---------- */
  async function montarProgramas(raiz) {
    const d = await pedir('/api/sistema/programas');
    if (!d) return;
    const lista = d.programas.length ? el('ul', { class: 'sis-lista' }, d.programas.map((p) => {
      const b = ui.botao('Abrir no PC', { pequeno: true, aria: `Abrir ${p.nome} no computador`, onclick: async () => {
        const r = await enviando(b, () => pedir('/api/sistema/programas/abrir', { nome: p.nome }));
        if (r) avisar(r.aviso);
      } });
      return el('li', { class: 'sis-item' }, el('div', { class: 'sis-item__texto' }, el('span', { class: 'sis-item__nome', texto: p.nome }), el('span', { class: 'meta sis-item__meta', texto: p.tipo })), b);
    })) : ui.vazio('Nenhum atalho cadastrado ainda.');
    raiz.append(ui.grade(
      ui.cartao('Atalhos do computador', lista, nota('O botão abre o programa no computador onde o Kheiron roda, não neste aparelho.')),
      ui.cartao('Cadastro só no app', nota('Criar, editar e apagar atalhos só se faz no aplicativo do computador (Configurações, aba Programas). '
        + 'A página web não aceita comandos, de propósito: se alguém pegasse o link, não poderia mandar o computador rodar nada além do que você já cadastrou.'))));
  }

  /* ---------- Registro ---------- */
  function copiar(texto) {
    const plano = () => {
      const t = el('textarea', { 'aria-hidden': 'true', tabindex: '-1', class: 'sis-fora' });
      t.value = texto; document.body.append(t); t.select();
      let ok = false;
      try { ok = document.execCommand('copy'); } catch (e) { /* sem permissão */ }
      t.remove();
      return ok;
    };
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(texto).then(() => true, () => plano());
    return Promise.resolve(plano());
  }

  async function montarRegistro(raiz) {
    let d = await pedir('/api/sistema/registro');
    if (!d) return;
    const lista = el('ul', { class: 'sis-lista' });
    const tipo = ui.seletor({ rotulo: 'Tipo', opcoes: d.tipos.map((t) => [t, t.charAt(0).toUpperCase() + t.slice(1)]), valor: d.tipos[d.tipos.length - 1] });
    const texto = ui.campo({ rotulo: 'O que você notou ou quer melhorar?', maxlength: d.limite, obrigatorio: true });
    const anotar = ui.botao('Anotar', { primario: true, tipo: 'submit' });

    function desenhar() {
      lista.replaceChildren(...(d.itens.length ? d.itens.map((i) => {
        const marca = ui.caixa({ rotulo: 'Feito', marcada: i.feito, onchange: async () => {
          const r = await pedir('/api/sistema/registro/alternar', { id: i.id });
          if (r) d = r;
          desenhar();
        } });
        const quando = i.dia ? ` · ${Kheiron.datas.br(i.dia)}` : '';
        return el('li', { class: 'sis-item sis-item--registro' + (i.feito ? ' sis-item--feito' : '') },
          el('div', { class: 'sis-item__texto' },
            el('span', { class: 'meta sis-item__meta', texto: `${i.tipo.charAt(0).toUpperCase() + i.tipo.slice(1)}${quando}` }),
            el('span', { class: 'sis-item__nome sis-item__quebra', texto: i.texto })),
          el('div', { class: 'linha-acoes' }, marca.raiz,
            ui.botao('Copiar', { pequeno: true, aria: 'Copiar o texto', onclick: async () => avisar(await copiar(i.texto) ? 'Texto copiado.' : 'Não consegui copiar neste navegador.', null) }),
            ui.confirmar('Apagar', 'Apagar mesmo?', async () => {
              const r = await pedir('/api/sistema/registro/apagar', { id: i.id });
              if (r) { d = r; desenhar(); }
            })));
      }) : [el('li', null, ui.vazio('Nada anotado ainda.'))]));
    }
    desenhar();
    const form = el('form', { class: 'formulario', novalidate: true, onsubmit: async (e) => {
      e.preventDefault();
      if (!texto.input.value.trim()) { avisar('Escreva o que você notou ou quer melhorar.', 'erro'); texto.input.focus(); return; }
      const r = await enviando(anotar, () => pedir('/api/sistema/registro', { tipo: tipo.select.value, texto: texto.input.value }));
      if (r) { d = r; texto.input.value = ''; desenhar(); avisar('Anotado.'); }
    } }, tipo.raiz, texto.raiz, ui.linha(anotar));
    raiz.append(ui.grade(
      ui.cartao('Anotar', nota('Anote o que você sentiu usando o Kheiron e o que quer mudar. Fica só no seu computador.'), form),
      ui.cartao('Anotações', lista)));
  }

  /* ---------- Ajuda ---------- */
  async function montarAjuda(raiz) {
    const d = await pedir('/api/sistema/ajuda');
    if (!d) return;
    const assunto = (a) => ({ id: a.id, titulo: a.titulo, montar(painel) {
      painel.append(el('div', { class: 'sis-ajuda' }, a.secoes.map((s) => {
        const id = Kheiron.novoId('aj');
        return el('section', { class: 'sis-ajuda__secao', 'aria-labelledby': id },
          el('h3', { class: 'sis-ajuda__titulo', id, texto: s.titulo }),
          s.texto ? el('p', { class: 'sis-ajuda__texto', texto: s.texto }) : null,
          s.tabela ? el('div', { class: 'sis-tabela', tabindex: '0', role: 'region', 'aria-label': `Tabela: ${s.titulo}` },
            el('table', null,
              el('thead', null, el('tr', null, s.tabela.cabecalho.map((c) => el('th', { scope: 'col', texto: c })))),
              el('tbody', null, s.tabela.linhas.map((l) => el('tr', null, l.map((c, n) => el(n === 0 ? 'th' : 'td', { scope: n === 0 ? 'row' : null, texto: c }))))))) : null);
      })));
    } });
    raiz.append(ui.cartao('Regras do jogo e atalhos', nota('O mesmo texto da Ajuda do aplicativo.'), ui.abas(d.assuntos.map(assunto))));
  }

  /* ---------- Sistema ---------- */
  async function montarSistema(raiz) {
    const d = await pedir('/api/sistema/sistema');
    if (!d) return;
    const b = d.backups, g = d.google, s = d.servidor;
    const quando = b.ultimo ? `${Kheiron.datas.br(b.ultimo)} (${b.dias_desde_o_ultimo === 0 ? 'hoje' : b.dias_desde_o_ultimo === 1 ? 'ontem' : `há ${b.dias_desde_o_ultimo} dias`})` : 'nenhum ainda';
    raiz.append(ui.grade(
      ui.cartao('Backups', ui.pares([['Último', quando], ['Cópias guardadas', b.total]]),
        b.dias.length ? el('ul', { class: 'sis-dias', 'aria-label': 'Dias com backup' }, b.dias.map((x) => el('li', { texto: Kheiron.datas.br(x) }))) : ui.vazio('Ainda não há backups.'),
        nota(`Só leitura. ${b.regra.charAt(0).toUpperCase() + b.regra.slice(1)}.`)),
      ui.cartao('Onde ficam os dados',
        ui.pares([['Dados', d.dados.pasta], ['Backups', d.dados.backups]]),
        el('ul', { class: 'sis-arquivos' }, d.dados.arquivos.map((x) => el('li', null, el('code', { texto: x })))),
        nota('Tudo fica no computador onde o Kheiron roda. A página só lê e grava esses mesmos arquivos.')),
      ui.cartao('Google Agenda',
        ui.pares([['Situação', g.conectado ? 'Sincronizado' : 'Sem sincronização'], ['Itens', g.itens],
          ['Última leitura', g.atualizado ? `${Kheiron.datas.br(g.atualizado.slice(0, 10))} ${g.atualizado.slice(11)}` : 'nunca']]),
        nota(g.nota)),
      ui.cartao('Servidor e página web',
        ui.pares([['Python', s.python], ['Catálogo', s.catalogo], ['Áreas carregadas', `${s.areas.length - s.areas_com_erro.length} de ${s.areas.length}`], ['Rotas', s.rotas]]),
        s.areas_com_erro.length ? el('p', { class: 'sis-erro', role: 'alert', texto: `Com erro: ${s.areas_com_erro.join(', ')}.` }) : nota('Todas as áreas da página carregaram.'),
        nota(d.seguranca))));
  }

  Kheiron.area({
    id: 'sistema', titulo: 'Ajustes', ordem: 6,
    abas: [
      { id: 'geral', titulo: 'Geral', ordem: 10, montar: montarGeral },
      { id: 'aparencia', titulo: 'Aparência', ordem: 20, montar: montarAparencia },
      { id: 'estudo', titulo: 'Estudo', ordem: 30, montar: montarEstudo },
      { id: 'programas', titulo: 'Programas', ordem: 40, montar: montarProgramas },
      { id: 'registro', titulo: 'Registro', ordem: 50, montar: montarRegistro },
      { id: 'ajuda', titulo: 'Ajuda', ordem: 60, montar: montarAjuda },
      { id: 'sistema', titulo: 'Sistema', ordem: 70, montar: montarSistema },
    ],
  });
})();
