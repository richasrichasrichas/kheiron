/* Kheiron web, área Leitura: metas por período, sessões de leitura e a fila de livros e artigos. Veja web/CONTRATO.md.
   Título, autor e link são do usuário: tudo entra por textContent, e o link só vira <a> se for http(s). */
(() => {
  'use strict';
  const { el, pedir, avisar, ui, datas } = Kheiron;

  const nomeDe = (lista, chave) => (lista.find(([c]) => c === chave) || [chave, chave])[1];
  const rotuloDoTexto = (i) => `${i.tipo_nome}: ${i.titulo}`;

  /* Monta uma aba: baixa os dados, desenha e redesenha depois de cada ação (o estado novo vem do servidor). */
  function aba(desenhar) {
    return async (raiz) => {
      let vivo = true;
      const corpo = el('div', { class: 'leituras' });
      raiz.append(corpo);
      async function carregar(dados) {
        const novos = dados || await pedir('/api/leituras');
        if (!novos || !vivo) return null;
        corpo.replaceChildren(...desenhar(novos, agir));
        return novos;
      }
      // agir(rota, corpo, aviso, foco): faz o pedido, redesenha com a resposta e devolve o foco a um seletor
      async function agir(rota, enviado, aviso, foco) {
        const dados = await pedir(rota, enviado);
        if (!dados) return false;
        if (aviso) avisar(aviso);
        await carregar(dados);
        if (foco) { const alvo = corpo.querySelector(foco); if (alvo) alvo.focus({ preventScroll: true }); }
        return true;
      }
      await carregar();
      return () => { vivo = false; };
    };
  }

  /* ---------- metas e sessões ---------- */
  function desenharMetas(d, agir) {
    const metas = d.metas.length
      ? el('ul', { class: 'leituras-metas' }, d.metas.map((m) => el('li', { class: 'leituras-meta' },
        el('div', { class: 'leituras-meta__topo' },
          el('p', { class: 'leituras-meta__texto', texto: m.texto }),
          el('span', { class: 'leituras-meta__pct' + (m.completa ? ' leituras-ok' : ''), texto: m.completa ? 'meta batida' : `${m.pct}%` }),
          ui.confirmar('Apagar', 'Apagar a meta?', () => agir('/api/leituras/meta/apagar', { id: m.id }, 'Meta apagada.', '#leituras-novameta select'),
            { aria: `Apagar a meta ${m.texto}` })),
        ui.barra(Math.min(m.feito, m.alvo), m.alvo, m.texto, `${m.feito} de ${m.alvo}, ${m.pct}%`))))
      : ui.vazio('Nenhuma meta ainda. Crie uma abaixo: por dia, semana ou mês, em páginas, minutos ou textos concluídos.');

    const periodo = ui.seletor({ rotulo: 'Período', opcoes: d.periodos, valor: 'dia' });
    const unidade = ui.seletor({ rotulo: 'Unidade', opcoes: d.unidades, valor: 'paginas' });
    const alvo = ui.campo({ rotulo: 'Alvo', tipo: 'number', min: 1, max: 100000, step: 1, placeholder: '20', obrigatorio: true });
    alvo.input.inputMode = 'numeric';
    const formMeta = el('form', { class: 'formulario', id: 'leituras-novameta', onsubmit: async (ev) => {
      ev.preventDefault();
      await agir('/api/leituras/meta', { periodo: periodo.select.value, unidade: unidade.select.value, alvo: alvo.input.value }, 'Meta criada.');
    } }, el('div', { class: 'leituras-campos' }, periodo.raiz, unidade.raiz, alvo.raiz),
    ui.botao('Criar meta', { tipo: 'submit' }));

    const abertos = d.itens.filter((i) => i.estado !== 'lido');
    const item = ui.seletor({ rotulo: 'Texto', opcoes: abertos.map((i) => [i.id, rotuloDoTexto(i)]) });
    const quando = ui.campo({ rotulo: 'Dia', tipo: 'date', valor: d.hoje, max: d.hoje, obrigatorio: true });
    const paginas = ui.campo({ rotulo: 'Páginas lidas', tipo: 'number', min: 0, max: 5000, step: 1 });
    const minutos = ui.campo({ rotulo: 'Minutos', tipo: 'number', min: 0, max: 1440, step: 1 });
    const ate = ui.campo({ rotulo: 'Parei na página', tipo: 'number', min: 0, max: 20000, step: 1, dica: 'Em vez de contar as páginas lidas.' });
    for (const c of [paginas, minutos, ate]) c.input.inputMode = 'numeric';
    const concluiu = ui.caixa({ rotulo: 'Concluí este texto' });
    const formSessao = el('form', { class: 'formulario', onsubmit: async (ev) => {
      ev.preventDefault();
      await agir('/api/leituras/sessao', {
        item: item.select.value, dia: quando.input.value, paginas: paginas.input.value, minutos: minutos.input.value,
        ate: ate.input.value, concluiu: concluiu.input.checked,
      }, 'Leitura anotada.', '#leituras-sessao select');
    }, id: 'leituras-sessao' }, abertos.length
      ? el('div', { class: 'leituras-campos' }, item.raiz, quando.raiz, paginas.raiz, minutos.raiz, ate.raiz)
      : ui.vazio('Cadastre um livro ou artigo na aba Fila para anotar a leitura.'),
    abertos.length ? concluiu.raiz : null,
    abertos.length ? ui.botao('Anotar leitura', { primario: true, tipo: 'submit' }) : null);

    const recentes = d.sessoes.length
      ? el('ul', { class: 'leituras-sessoes' }, d.sessoes.map((s) => {
        const partes = [s.paginas ? `${s.paginas} pág.` : '', s.minutos ? `${s.minutos} min` : ''].filter(Boolean).join(' · ') || 'texto concluído';
        return el('li', { class: 'leituras-sessao' },
          el('span', { class: 'leituras-sessao__dia', texto: datas.br(s.dia).slice(0, 5) }),
          el('span', { class: 'leituras-sessao__texto', texto: `${s.titulo || 'texto removido'} · ${partes}` }),
          ui.confirmar('Apagar', 'Apagar a sessão?', () => agir('/api/leituras/sessao/apagar', { id: s.id }, 'Sessão apagada.'),
            { aria: `Apagar a sessão de ${datas.br(s.dia)}: ${s.titulo}` }));
      }))
      : ui.vazio('Nenhuma sessão anotada.');

    return [
      ui.grade(ui.cartao('Metas no período atual', metas, el('p', { class: 'dica' }, 'A semana vai de segunda a domingo; o mês é o mês civil.')),
        ui.cartao('Nova meta', formMeta)),
      ui.grade(ui.cartao('Anotar leitura', formSessao), ui.cartao('Últimas sessões', recentes)),
    ];
  }

  /* ---------- fila ---------- */
  function desenharFila(d, agir) {
    const tipo = ui.seletor({ rotulo: 'Tipo', opcoes: d.tipos, valor: 'livro' });
    const titulo = ui.campo({ rotulo: 'Título', maxlength: 200, obrigatorio: true });
    const autor = ui.campo({ rotulo: 'Autor (opcional)', maxlength: 120 });
    const url = ui.campo({ rotulo: 'Link (opcional)', tipo: 'url', maxlength: 500, placeholder: 'https://' });
    const paginas = ui.campo({ rotulo: 'Total de páginas (opcional)', tipo: 'number', min: 1, max: 20000, step: 1 });
    paginas.input.inputMode = 'numeric';
    const form = el('form', { class: 'formulario', id: 'leituras-novotexto', onsubmit: async (ev) => {
      ev.preventDefault();
      await agir('/api/leituras/texto', {
        tipo: tipo.select.value, titulo: titulo.input.value, autor: autor.input.value, url: url.input.value, paginas: paginas.input.value,
      }, 'Texto na fila.', '#leituras-novotexto input[type="text"]');
    } }, el('div', { class: 'leituras-campos' }, tipo.raiz, titulo.raiz, autor.raiz, url.raiz, paginas.raiz),
    ui.botao('Pôr na fila', { primario: true, tipo: 'submit' }));

    const abertos = d.itens.filter((i) => i.estado !== 'lido');
    const lidos = d.itens.filter((i) => i.estado === 'lido');

    function linha(i, posicao) {
      const nome = i.titulo;
      const foco = (acao) => `[data-id="${i.id}"][data-acao="${acao}"]`;
      const botao = (texto, acao, aria, corpo, aviso, desabilitado) => {
        const b = ui.botao(texto, { pequeno: true, aria, desabilitado, onclick: () => agir(corpo[0], corpo[1], aviso, desabilitado ? null : foco(acao)) });
        b.dataset.id = i.id;
        b.dataset.acao = acao;
        return b;
      };
      const destino = /^https?:\/\//.test(i.url)
        ? el('a', { href: i.url, target: '_blank', rel: 'noopener noreferrer', texto: i.titulo }) : el('span', { texto: i.titulo });
      const detalhe = [i.tipo_nome, i.autor, nomeDe([['fila', 'na fila'], ['lendo', 'lendo'], ['lido', 'lido']], i.estado),
        i.estado === 'lido' && i.lido_em ? `em ${datas.br(i.lido_em)}` : ''].filter(Boolean).join(' · ');
      const andamento = i.paginas
        ? el('div', { class: 'leituras-item__andamento' },
          el('span', { class: 'leituras-item__pag', texto: `página ${i.pagina_atual} de ${i.paginas}` }),
          ui.barra(i.pagina_atual, i.paginas, `Andamento de ${nome}`, `página ${i.pagina_atual} de ${i.paginas}`))
        : (i.pagina_atual ? el('span', { class: 'leituras-item__pag', texto: `página ${i.pagina_atual}` }) : null);
      const acoes = i.estado === 'lido'
        ? [botao('Reabrir', 'reabrir', `Reabrir ${nome}`, ['/api/leituras/estado', { id: i.id, estado: 'lendo' }], 'Texto reaberto.')]
        : [botao('Subir', 'sobe', `Subir na fila: ${nome}`, ['/api/leituras/mover', { id: i.id, passo: -1 }], null, posicao === 0),
          botao('Descer', 'desce', `Descer na fila: ${nome}`, ['/api/leituras/mover', { id: i.id, passo: 1 }], null, posicao === abertos.length - 1),
          i.estado === 'fila' ? botao('Começar', 'comecar', `Começar a ler ${nome}`, ['/api/leituras/estado', { id: i.id, estado: 'lendo' }], 'Lendo.') : null,
          botao('Concluir', 'concluir', `Marcar ${nome} como lido`, ['/api/leituras/estado', { id: i.id, estado: 'lido' }], 'Lido: conta 1 texto nas metas.')];
      return el('li', { class: 'leituras-item' },
        el('div', { class: 'leituras-item__texto' }, el('p', { class: 'leituras-item__titulo' }, destino), el('p', { class: 'leituras-item__detalhe', texto: detalhe }), andamento,
          ...(i.comentarios || []).map((c) => el('p', { class: 'leituras-item__detalhe', texto: '› ' + c }))),
        el('div', { class: 'leituras-item__acoes' }, ...acoes,
          ui.confirmar('Apagar', 'Apagar o texto e as sessões dele?', () => agir('/api/leituras/apagar', { id: i.id }, 'Texto apagado.'), { aria: `Apagar ${nome}` })));
    }

    const nota = d.nota.restam
      ? el('p', { class: 'dica', texto: `Na frente da sua lista há ${d.nota.restam} texto(s) da nota do Obsidian, que só é lida aqui. Próximo: ${d.nota.proximos[0]}.` })
      : null;
    return [
      ui.grade(
        ui.cartao('Fila de leitura', nota, abertos.length ? el('ol', { class: 'leituras-itens' }, abertos.map(linha)) : ui.vazio('A fila está vazia.')),
        ui.cartao('Novo texto', form)),
      lidos.length ? ui.cartao('Lidos', el('ul', { class: 'leituras-itens' }, lidos.map(linha))) : null,
    ].filter(Boolean);
  }

  Kheiron.area({
    id: 'leituras', titulo: 'Leitura', ordem: 5.6,
    abas: [
      { id: 'metas', titulo: 'Metas', ordem: 10, montar: aba(desenharMetas) },
      { id: 'fila', titulo: 'Fila', ordem: 20, montar: aba(desenharFila) },
    ],
  });
})();
