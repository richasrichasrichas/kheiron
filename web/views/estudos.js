/* Kheiron web, área Estudos: plano semanal, disciplinas e provas, revisões de tópicos e sessão cronometrada. Veja web/CONTRATO.md.
   Nomes de disciplina e tópico são do usuário: tudo entra por textContent. As regras ficam no servidor (funções do app). */
(() => {
  'use strict';
  const { el, pedir, avisar, ui, datas } = Kheiron;

  const dois = (n) => String(n).padStart(2, '0');
  const relogio = (s) => {
    s = Math.max(0, Math.floor(s));
    const h = Math.floor(s / 3600);
    return (h ? `${h}:` : '') + `${dois(Math.floor((s % 3600) / 60))}:${dois(s % 60)}`;
  };
  const min = (n) => (n >= 60 ? `${Math.floor(n / 60)} h${n % 60 ? ' ' + dois(n % 60) : ''}` : `${n} min`);
  const br = (iso) => (iso ? datas.br(iso).slice(0, 5) : '');
  const vazioNota = (n) => (n === null || n === undefined ? '' : String(n).replace('.', ','));

  /* Monta uma aba: baixa os dados, desenha e redesenha depois de cada ação (o estado novo vem do servidor). */
  function aba(desenhar) {
    return async (raiz) => {
      let vivo = true;
      const ctx = { timer: null };
      const corpo = el('div', { class: 'estudos' });
      raiz.append(corpo);
      const parar = () => { if (ctx.timer) { clearInterval(ctx.timer); ctx.timer = null; } };
      async function carregar(dados) {
        const novos = dados || await pedir('/api/estudos');
        if (!novos || !vivo) return null;
        parar();
        corpo.replaceChildren(...desenhar(novos, agir, ctx));
        return novos;
      }
      async function agir(rota, enviado, aviso, foco) {
        const dados = await pedir(rota, enviado);
        if (!dados) return false;
        if (aviso) avisar(typeof aviso === 'function' ? aviso(dados) : aviso);
        await carregar(dados);
        if (foco) { const alvo = corpo.querySelector(foco); if (alvo) alvo.focus({ preventScroll: true }); }
        return true;
      }
      await carregar();
      return () => { vivo = false; parar(); };
    };
  }

  const alertas = (d) => (d.alertas.length
    ? ui.cartao('Avaliações chegando', el('ul', { class: 'estudos-lista' }, d.alertas.map((t) => el('li', { texto: t })))) : null);

  /* ---------- semana ---------- */
  function desenharSemana(d, agir) {
    const dias = d.plano.map((p) => el('li', { class: 'estudos-dia' + (p.dia === (new Date().getDay() + 6) % 7 ? ' estudos-dia--hoje' : '') },
      el('h3', { class: 'estudos-dia__nome', texto: p.nome }),
      p.blocos.length
        ? el('ul', { class: 'estudos-lista' }, p.blocos.map((b) => el('li', { class: 'estudos-bloco' },
          el('span', { class: 'estudos-bloco__texto', texto: `${b.inicio} · ${b.frente} · ${min(b.minutos)}` }),
          ui.confirmar('Remover', 'Remover o bloco?', () => agir('/api/estudos/plano/remover', { dia_semana: p.dia, posicao: b.posicao }, 'Bloco removido.'),
            { aria: `Remover o bloco de ${b.frente} de ${p.nome} às ${b.inicio}` }))))
        : el('p', { class: 'dica', texto: 'livre' })));

    const dia = ui.seletor({ rotulo: 'Dia', opcoes: d.plano.map((p) => [p.dia, p.nome]), valor: (new Date().getDay() + 6) % 7 });
    const frente = d.frentes.length
      ? ui.seletor({ rotulo: 'Frente', opcoes: d.frentes.map((f) => [f, f]) })
      : ui.campo({ rotulo: 'Frente', maxlength: 80, obrigatorio: true });
    const inicio = ui.campo({ rotulo: 'Início', tipo: 'time', valor: '08:00', obrigatorio: true });
    const minutos = ui.campo({ rotulo: 'Minutos', tipo: 'number', valor: '50', min: 1, max: 1440, step: 1, obrigatorio: true });
    minutos.input.inputMode = 'numeric';
    const form = el('form', { class: 'formulario', id: 'estudos-novobloco', onsubmit: async (ev) => {
      ev.preventDefault();
      await agir('/api/estudos/plano/bloco', {
        dia_semana: Number(dia.select.value), frente: (frente.select || frente.input).value, inicio: inicio.input.value, minutos: minutos.input.value,
      }, 'Bloco no plano.', '#estudos-novobloco select');
    } }, el('div', { class: 'estudos-campos' }, dia.raiz, frente.raiz, inicio.raiz, minutos.raiz),
    ui.botao('Adicionar bloco', { primario: true, tipo: 'submit' }));

    const preencher = ui.botao('Preencher pelo ciclo', { onclick: () => agir('/api/estudos/plano/preencher', {}, (r) => (r.postos ? `${r.postos} bloco(s) no plano.` : 'Nada novo para preencher.')) });
    const gerar = ui.botao('Gerar tarefas da semana', { onclick: () => agir('/api/estudos/plano/gerar', {}, (r) => (r.criadas ? `${r.criadas} tarefa(s) criada(s) na agenda.` : 'As tarefas já estavam na agenda.')) });

    const resumo = d.semana.length
      ? el('ul', { class: 'estudos-lista' }, d.semana.map((s) => el('li', { class: 'estudos-resumo' },
        el('p', { class: 'estudos-resumo__texto', texto: `${s.frente}: ${min(s.feito)} de ${min(s.planejado)} planejados` }),
        s.planejado ? ui.barra(Math.min(s.feito, s.planejado), s.planejado, s.frente, `${min(s.feito)} de ${min(s.planejado)}`) : null)))
      : ui.vazio('Nada planejado nem estudado nesta semana.');

    return [
      alertas(d),
      ui.cartao('Plano da semana', el('ol', { class: 'estudos-semana' }, dias),
        ui.linha(preencher, gerar),
        el('p', { class: 'dica', texto: 'Preencher distribui os blocos das frentes ativas de segunda a sexta sem apagar o que já está. Gerar cria as tarefas de hoje até domingo.' })),
      ui.grade(ui.cartao('Novo bloco', form), ui.cartao('Feito × planejado (seg a dom)', resumo)),
    ].filter(Boolean);
  }

  /* ---------- disciplinas ---------- */
  function desenharDisciplinas(d, agir) {
    const cartoes = d.disciplinas.map((disc, n) => {
      const nome = disc.nome;
      const foco = (acao, id) => `[data-disc="${n}"][data-id="${id}"][data-acao="${acao}"]`;
      const botao = (texto, acao, id, aria, rota, corpo, aviso, off) => {
        const b = ui.botao(texto, { pequeno: true, aria, desabilitado: off, onclick: () => agir(rota, corpo, aviso, off ? null : foco(acao, id)) });
        b.dataset.disc = n; b.dataset.id = id; b.dataset.acao = acao;
        return b;
      };
      const topico = (t, i) => {
        const base = { disciplina: nome, id: t.id };
        const estado = t.estudado_em ? `estudado em ${br(t.estudado_em)} · ${t.revisoes} revisão(ões) · próxima ${br(t.proxima)}` : 'ainda não estudado';
        const renomear = el('form', { class: 'estudos-renomear', hidden: true, onsubmit: async (ev) => {
          ev.preventDefault();
          await agir('/api/estudos/topico/renomear', { ...base, nome: campo.input.value }, 'Tópico renomeado.');
        } });
        const campo = ui.campo({ rotulo: 'Novo nome', valor: t.nome, maxlength: 80, obrigatorio: true });
        renomear.append(campo.raiz, ui.botao('Salvar', { pequeno: true, tipo: 'submit' }));
        const abrir = ui.botao('Renomear', { pequeno: true, aria: `Renomear ${t.nome}`, onclick: () => { renomear.hidden = !renomear.hidden; if (!renomear.hidden) campo.input.focus(); } });
        return el('li', { class: 'estudos-topico' },
          el('div', { class: 'estudos-topico__texto' }, el('p', { class: 'estudos-topico__nome', texto: t.nome }), el('p', { class: 'estudos-detalhe', texto: estado })),
          el('div', { class: 'estudos-acoes' },
            botao(t.estudado_em ? 'Revisei' : 'Estudei', 'estado', t.id, `${t.estudado_em ? 'Revisei' : 'Estudei'} ${t.nome} hoje`,
              '/api/estudos/topico/estado', { ...base, acao: t.estudado_em ? 'revisar' : 'estudar' }, t.estudado_em ? 'Revisão anotada.' : 'Estudado: primeira revisão amanhã.'),
            t.pode_desfazer ? botao('Desfazer', 'desfazer', t.id, `Desfazer o último estudo de ${t.nome}`, '/api/estudos/topico/estado', { ...base, acao: 'desfazer' }, 'Desfeito.') : null,
            botao('Subir', 'sobe', t.id, `Subir ${t.nome}`, '/api/estudos/topico/mover', { ...base, passo: -1 }, null, i === 0),
            botao('Descer', 'desce', t.id, `Descer ${t.nome}`, '/api/estudos/topico/mover', { ...base, passo: 1 }, null, i === disc.topicos.length - 1),
            abrir,
            ui.confirmar('Apagar', 'Apagar o tópico?', () => agir('/api/estudos/topico/apagar', base, 'Tópico apagado.'), { aria: `Apagar ${t.nome}` })),
          renomear);
      };
      const novoTopico = ui.campo({ rotulo: 'Novo tópico', maxlength: 80, obrigatorio: true });
      const formTopico = el('form', { class: 'formulario estudos-linha-form', onsubmit: async (ev) => {
        ev.preventDefault();
        await agir('/api/estudos/topico', { disciplina: nome, nome: novoTopico.input.value }, 'Tópico adicionado.');
      } }, novoTopico.raiz, ui.botao('Adicionar tópico', { pequeno: true, tipo: 'submit' }));

      const avaliacao = (v) => {
        const base = { disciplina: nome, id: v.id };
        const nota = ui.campo({ rotulo: `Nota (de ${v.nota_max})`, valor: vazioNota(v.nota), tipo: 'text', maxlength: 8, dica: 'Deixe vazio para tirar a nota.' });
        nota.input.inputMode = 'decimal';
        const f = el('form', { class: 'estudos-nota', onsubmit: async (ev) => {
          ev.preventDefault();
          await agir('/api/estudos/avaliacao/editar', { ...base, nota: nota.input.value }, 'Nota salva.');
        } }, nota.raiz, ui.botao('Salvar nota', { pequeno: true, tipo: 'submit' }));
        return el('li', { class: 'estudos-avaliacao' },
          el('div', { class: 'estudos-topico__texto' },
            el('p', { class: 'estudos-topico__nome', texto: `${v.titulo} (${v.tipo})` }),
            el('p', { class: 'estudos-detalhe', texto: `${datas.br(v.dia)} · peso ${vazioNota(v.peso)}` })),
          f,
          ui.confirmar('Apagar', 'Apagar a avaliação?', () => agir('/api/estudos/avaliacao/apagar', base, 'Avaliação apagada.'), { aria: `Apagar ${v.titulo}` }));
      };
      const tipo = ui.seletor({ rotulo: 'Tipo', opcoes: d.tipos, valor: 'prova' });
      const titulo = ui.campo({ rotulo: 'Título', maxlength: 80, obrigatorio: true, placeholder: 'P1' });
      const data = ui.campo({ rotulo: 'Data', tipo: 'date', valor: d.hoje, obrigatorio: true });
      const peso = ui.campo({ rotulo: 'Peso', tipo: 'text', valor: '1', maxlength: 8 });
      const teto = ui.campo({ rotulo: 'Nota máxima', tipo: 'text', valor: '10', maxlength: 8 });
      peso.input.inputMode = teto.input.inputMode = 'decimal';
      const formAv = el('form', { class: 'formulario', onsubmit: async (ev) => {
        ev.preventDefault();
        await agir('/api/estudos/avaliacao', { disciplina: nome, tipo: tipo.select.value, titulo: titulo.input.value, data: data.input.value, peso: peso.input.value, nota_max: teto.input.value }, 'Avaliação marcada.');
      } }, el('div', { class: 'estudos-campos' }, tipo.raiz, titulo.raiz, data.raiz, peso.raiz, teto.raiz), ui.botao('Marcar avaliação', { pequeno: true, tipo: 'submit' }));

      return ui.cartao(nome,
        disc.media.texto ? el('p', { class: 'estudos-media', texto: disc.media.texto + '.' }) : null,
        disc.topicos.length ? el('ul', { class: 'estudos-lista' }, disc.topicos.map(topico)) : ui.vazio('Nenhum tópico ainda.'),
        formTopico,
        disc.avaliacoes.length ? el('ul', { class: 'estudos-lista' }, disc.avaliacoes.map(avaliacao)) : ui.vazio('Nenhuma prova ou entrega marcada.'),
        formAv);
    });

    const alvo = ui.campo({ rotulo: 'Média-alvo (0 a 10)', tipo: 'text', valor: vazioNota(d.config.media_alvo), maxlength: 6 });
    alvo.input.inputMode = 'decimal';
    const formAlvo = el('form', { class: 'formulario estudos-linha-form', onsubmit: async (ev) => {
      ev.preventDefault();
      await agir('/api/estudos/config', { media_alvo: alvo.input.value }, 'Média-alvo salva.');
    } }, alvo.raiz, ui.botao('Salvar', { pequeno: true, tipo: 'submit' }));

    return [alertas(d), ...(cartoes.length ? cartoes : [ui.vazio('Nenhuma disciplina: as frentes ativas do ciclo aparecem aqui.')]), ui.cartao('Média-alvo', formAlvo)].filter(Boolean);
  }

  /* ---------- revisões ---------- */
  function desenharRevisoes(d, agir) {
    const quando = (r) => (r.atraso > 0 ? `atrasada ${r.atraso} dia(s)` : 'vence hoje');
    const lista = d.revisoes.length
      ? el('ul', { class: 'estudos-lista' }, d.revisoes.map((r) => el('li', { class: 'estudos-topico' },
        el('div', { class: 'estudos-topico__texto' }, el('p', { class: 'estudos-topico__nome', texto: `${r.disciplina}: ${r.nome}` }),
          el('p', { class: 'estudos-detalhe', texto: `${quando(r)} · ${r.revisoes} revisão(ões)` })),
        el('div', { class: 'estudos-acoes' }, ui.botao('Revisei', { pequeno: true, aria: `Revisei ${r.nome} hoje`,
          onclick: () => agir('/api/estudos/topico/estado', { disciplina: r.disciplina, id: r.id, acao: 'revisar' }, 'Revisão anotada.') })))))
      : ui.vazio('Nenhuma revisão vencida. Marque tópicos como estudados na aba Disciplinas.');
    const tarefas = ui.botao('Criar tarefas de revisão de hoje', { primario: true, desabilitado: !d.revisoes.length,
      onclick: () => agir('/api/estudos/revisoes/tarefas', {}, (r) => (r.criadas ? `${r.criadas} tarefa(s) de revisão criada(s).` : 'As tarefas já estavam na agenda.')) });
    return [alertas(d), ui.cartao('Revisões vencidas', lista, tarefas,
      el('p', { class: 'dica', texto: 'Concluir a tarefa "Frente: revisar tópico" na agenda avança a revisão sozinho. Intervalos: 1, 3, 7, 21 e 45 dias.' }))].filter(Boolean);
  }

  /* ---------- sessão ---------- */
  function desenharSessao(d, agir, ctx) {
    const c = d.cronometro;
    let corpo;
    if (c) {
      const t0 = Date.now();
      const base = (new Date(d.agora).getTime() - new Date(c.inicio).getTime()) / 1000;
      const tempo = el('p', { class: 'estudos-tempo', role: 'timer', texto: '00:00' });
      const fase = el('p', { class: 'estudos-fase' });
      const cfg = d.config;
      const tique = () => {
        const passou = Math.max(0, base + (Date.now() - t0) / 1000);
        const foco = cfg.foco * 60, ciclo = foco + cfg.pausa * 60;
        const pos = passou % ciclo;
        const emFoco = pos < foco;
        tempo.textContent = relogio(passou);
        fase.textContent = `${emFoco ? 'Foco' : 'Pausa'}: faltam ${relogio((emFoco ? foco : ciclo) - pos)} · ciclo ${Math.floor(passou / ciclo) + 1}`;
        fase.classList.toggle('estudos-fase--pausa', !emFoco);
      };
      tique();
      ctx.timer = setInterval(tique, 1000);
      corpo = ui.cartao('Sessão em andamento',
        el('p', { class: 'estudos-topico__nome', texto: c.topico_nome ? `${c.frente}: ${c.topico_nome}` : c.frente }),
        tempo, fase,
        ui.botao('Parar e gravar', { primario: true, onclick: () => agir('/api/estudos/sessao/parar', {}, (r) => (r.sessao ? `Sessão de ${r.sessao.minutos} min gravada.` : 'Menos de 1 minuto: não gravei.')) }),
        el('p', { class: 'dica', texto: 'O pomodoro só mostra a fase; vale o tempo total. Sessões não dão XP nem moedas.' }));
    } else {
      const nomes = d.disciplinas.map((x) => x.nome);
      const frente = nomes.length ? ui.seletor({ rotulo: 'Frente', opcoes: nomes.map((n) => [n, n]) }) : ui.campo({ rotulo: 'Frente', maxlength: 80, obrigatorio: true });
      const topico = ui.seletor({ rotulo: 'Tópico (opcional)', opcoes: [['', 'nenhum']] });
      const atualizar = () => {
        const disc = d.disciplinas.find((x) => x.nome === (frente.select || frente.input).value);
        topico.select.replaceChildren(el('option', { value: '', texto: 'nenhum' }), ...(disc ? disc.topicos : []).map((t) => el('option', { value: t.id, texto: t.nome })));
      };
      if (frente.select) frente.select.addEventListener('change', atualizar);
      atualizar();
      const form = el('form', { class: 'formulario', onsubmit: async (ev) => {
        ev.preventDefault();
        await agir('/api/estudos/sessao/iniciar', { frente: (frente.select || frente.input).value, topico: topico.select.value }, 'Sessão iniciada.');
      } }, el('div', { class: 'estudos-campos' }, frente.raiz, topico.raiz), ui.botao('Iniciar sessão', { primario: true, tipo: 'submit' }));
      corpo = ui.cartao('Nova sessão', form);
    }

    const foco = ui.campo({ rotulo: 'Foco (min)', tipo: 'number', valor: String(d.config.foco), min: 1, max: 180, step: 1 });
    const pausa = ui.campo({ rotulo: 'Pausa (min)', tipo: 'number', valor: String(d.config.pausa), min: 1, max: 60, step: 1 });
    foco.input.inputMode = pausa.input.inputMode = 'numeric';
    const formPomo = el('form', { class: 'formulario', onsubmit: async (ev) => {
      ev.preventDefault();
      await agir('/api/estudos/config', { foco: foco.input.value, pausa: pausa.input.value }, 'Pomodoro ajustado.');
    } }, el('div', { class: 'estudos-campos' }, foco.raiz, pausa.raiz), ui.botao('Salvar ajuste', { pequeno: true, tipo: 'submit' }));

    const recentes = d.sessoes.length
      ? el('ul', { class: 'estudos-lista' }, d.sessoes.map((s) => el('li', { class: 'estudos-bloco' },
        el('span', { class: 'estudos-bloco__texto', texto: `${datas.br(s.inicio.slice(0, 10)).slice(0, 5)} ${s.inicio.slice(11, 16)} · ${s.frente} · ${min(s.minutos)}` }))))
      : ui.vazio('Nenhuma sessão gravada ainda.');
    return [corpo, ui.grade(ui.cartao('Pomodoro', formPomo), ui.cartao('Últimas sessões', recentes))];
  }

  Kheiron.area({
    id: 'estudos', titulo: 'Estudos', ordem: 5.7,
    abas: [
      { id: 'semana', titulo: 'Semana', ordem: 10, montar: aba(desenharSemana) },
      { id: 'disciplinas', titulo: 'Disciplinas', ordem: 20, montar: aba(desenharDisciplinas) },
      { id: 'revisoes', titulo: 'Revisões', ordem: 30, montar: aba(desenharRevisoes) },
      { id: 'sessao', titulo: 'Sessão', ordem: 40, montar: aba(desenharSessao) },
    ],
  });
})();
