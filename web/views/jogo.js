/* Kheiron web, área Jogo (parte 1): Ficha, Skills/Estudos com a árvore de talentos e Conquistas. Veja web/CONTRATO.md.
   Todo texto que vem do servidor entra por textContent: talentos próprios e anotações são do usuário. */
(() => {
  'use strict';
  const { el, ui, pedir, avisar, datas } = Kheiron;
  const SVG = 'http://www.w3.org/2000/svg';

  const ESTADOS = {
    aprendido: 'aprendido', pronto: 'pronto para aprender', estudando: 'estudado, falta praticar',
    aberto: 'disponível', fechado: 'falta a base',
  };
  const ETAPAS = { estudar: 'estudar', praticar: 'praticar', aprender: 'aprender', revisar: 'revisar' };
  const numero = (n) => Number(n).toLocaleString('pt-BR');
  const plural = (n, um, varios) => `${numero(n)} ${n === 1 ? um : varios}`;

  function noSvg(tag, atributos) {
    const no = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(atributos || {})) no.setAttribute(k, v);
    return no;
  }

  function mostrarAvisos(dados) {
    for (const texto of (dados && dados.avisos) || []) avisar(texto);
    Kheiron.recarregarJogador();
  }

  /* ================================================================== Ficha */

  // O hexágono dos atributos (cópia do Radar do app): anéis a cada 5 pontos, de 10 a 30.
  function radar(atributos) {
    const L = 400, A = 310, cx = L / 2, cy = A / 2 + 4, maximo = 92;
    const raioDe = (v) => maximo * (0.25 + 0.75 * (Math.min(30, Math.max(10, v)) - 10) / 20);
    const ponto = (r, n) => {
      const ang = -Math.PI / 2 + 2 * Math.PI * n / atributos.length;
      return [cx + r * Math.cos(ang), cy + r * Math.sin(ang)];
    };
    const poligono = (raios) => raios.map((r, n) => ponto(r, n).map((x) => x.toFixed(1)).join(',')).join(' ');
    const descricao = 'Atributos: ' + atributos.map((a) => `${a.nome} ${a.valor}`).join(', ') + ' (de 10 a 30).';
    const raiz = noSvg('svg', { viewBox: `0 0 ${L} ${A}`, class: 'jogo-radar__svg', role: 'img', 'aria-label': descricao });
    for (const v of [30, 25, 20, 15, 10]) {
      raiz.append(noSvg('polygon', { points: poligono(atributos.map(() => raioDe(v))), class: v === 30 ? 'jogo-radar__aro jogo-radar__aro--fora' : 'jogo-radar__aro' }));
    }
    atributos.forEach((_, n) => {
      const [x, y] = ponto(maximo, n);
      raiz.append(noSvg('line', { x1: cx, y1: cy, x2: x.toFixed(1), y2: y.toFixed(1), class: 'jogo-radar__eixo' }));
    });
    raiz.append(noSvg('polygon', { points: poligono(atributos.map((a) => raioDe(a.valor))), class: 'jogo-radar__forma' }));
    atributos.forEach((a, n) => {
      const [x, y] = ponto(raioDe(a.valor), n);
      raiz.append(noSvg('circle', { cx: x.toFixed(1), cy: y.toFixed(1), r: 4, class: 'jogo-radar__ponto' }));
      const [tx, ty] = ponto(maximo + 22, n);
      const lado = Math.cos(-Math.PI / 2 + 2 * Math.PI * n / atributos.length);
      const ancora = lado > 0.2 ? 'start' : lado < -0.2 ? 'end' : 'middle';
      const texto = noSvg('text', { x: tx.toFixed(1), y: ty.toFixed(1), 'text-anchor': ancora, class: 'jogo-radar__texto' });
      const valor = noSvg('tspan', { class: 'jogo-radar__valor', x: tx.toFixed(1), dy: '-0.2em' });
      valor.textContent = String(a.valor);
      const nome = noSvg('tspan', { class: 'jogo-radar__nome', x: tx.toFixed(1), dy: '1.2em' });
      nome.textContent = a.nome;
      texto.append(valor, nome);
      raiz.append(texto);
    });
    const tabela = el('table', { class: 'jogo-tabela' },
      el('caption', { class: 'so-leitor', texto: 'Atributos (de 10 a 30)' }),
      el('thead', null, el('tr', null, el('th', { scope: 'col', texto: 'Atributo' }), el('th', { scope: 'col', texto: 'Valor' }))),
      el('tbody', null, atributos.map((a) => el('tr', null, el('th', { scope: 'row', texto: a.nome }), el('td', { texto: String(a.valor) })))));
    return el('div', { class: 'jogo-radar' }, raiz, tabela);
  }

  function cartaoPersonagem(f) {
    const xp = ui.barra(f.no_nivel, f.do_nivel, 'XP até o próximo nível', `${f.no_nivel} de ${f.do_nivel} XP`);
    return ui.cartao(f.titulo,
      el('p', { class: 'jogo-sub', texto: `Nível ${f.nivel} · ${f.skill_do_job ? f.skill_do_job + ' dá o grau' : 'sem arma, sem job'}` }),
      el('div', { class: 'jogo-xp' }, el('p', { class: 'jogo-xp__texto', texto: `${numero(f.no_nivel)} de ${numero(f.do_nivel)} XP para o nível ${f.nivel + 1}` }), xp),
      ui.pares([
        ['Moedas', numero(f.moedas)], ['Cristais', numero(f.cristais)], ['Fichas', numero(f.fichas)],
        ['Sequência', plural(f.sequencia, 'dia', 'dias')], ['Recorde', plural(f.recorde, 'dia', 'dias')],
        ['Quests feitas', numero(f.feitas)],
      ]),
      el('p', { class: 'jogo-linha', texto: `Pilares: ${f.resumo_pilares}` }),
      f.proximo_grau ? el('p', { class: 'jogo-linha', texto: `Próximo grau: ${f.proximo_grau}` }) : null,
      el('p', { class: 'jogo-linha', texto: `Conquistas: ${f.conquistas.ganhas} de ${f.conquistas.total}` }));
  }

  function cartaoChefe(c) {
    if (!c) return ui.cartao('Chefe', ui.vazio('Nenhum chefe no caminho por enquanto.'));
    return ui.cartao('Chefe',
      el('p', { class: 'jogo-destaque', texto: c.nome }),
      el('p', { class: 'jogo-sub', texto: `“${c.fala}”` }),
      c.derrotado ? el('p', { class: 'jogo-linha jogo-ok', texto: 'Derrotado. O saque já entrou nas moedas.' }) : el('div', { class: 'jogo-xp' },
        el('p', { class: 'jogo-xp__texto', texto: `${numero(c.resta)} de ${numero(c.vida)} de vida` }),
        ui.barra(c.resta, c.vida, `Vida do chefe ${c.nome}`, `${c.resta} de ${c.vida}`)),
      ui.pares([['Andar', c.andar], ['Fraco contra', c.fraqueza]]),
      el('p', { class: 'dica', texto: 'Quest da skill fraca do chefe causa o dobro de dano.' }));
  }

  function cartaoDia(f, redesenhar) {
    const ativa = f.bencao.ativa;
    const lista = el('div', { class: 'jogo-bencaos', role: 'group', 'aria-label': 'Bênção do dia' },
      f.bencao.opcoes.map((b) => ui.botao(b.texto + (ativa === b.id ? ' (ativa)' : ''), {
        classe: 'jogo-bencao' + (ativa === b.id ? ' jogo-bencao--ativa' : ''), desabilitado: Boolean(ativa),
        onclick: async () => {
          const dados = await pedir('/api/jogo/bencao', { id: b.id });
          if (!dados) return;
          mostrarAvisos(dados);
          redesenhar(dados.ficha);
        },
      })));
    return ui.cartao('Hoje',
      el('h3', { class: 'jogo-h3', texto: 'Bênção do dia' }),
      el('p', { class: 'jogo-sub', texto: ativa ? 'Escolhida: vale até a meia-noite.' : 'Escolha uma; vale até a meia-noite.' }),
      lista,
      el('h3', { class: 'jogo-h3', texto: 'Skill da semana' }),
      el('p', null, el('a', { class: 'link', href: `#/jogo/skills/${f.semana.id}`, texto: f.semana.nome }), ` rende +${f.semana.bonus}% de XP.`),
      el('h3', { class: 'jogo-h3', texto: 'Ferrugem' }),
      f.alertas.length ? el('ul', { class: 'jogo-alertas' }, f.alertas.map((t) => el('li', { texto: t })))
        : el('p', { class: 'jogo-sub', texto: 'Nenhuma skill enferrujando.' }));
  }

  async function montarFicha(raiz) {
    const dados = await pedir('/api/jogo/ficha');
    if (!dados) return;
    const desenhar = (f) => {
      raiz.replaceChildren(
        el('h1', { class: 'so-leitor', texto: 'Ficha' }),
        ui.grade(cartaoPersonagem(f), ui.cartao('Atributos', radar(f.atributos),
          el('p', { class: 'dica', texto: 'Atributos sobem com o XP das quests de cada skill e com o equipamento (máximo 30).' }))),
        ui.grade(cartaoChefe(f.chefe), cartaoDia(f, desenhar)));
    };
    desenhar(dados);
  }

  /* ================================================================== Skills e Estudos */

  function celula(s) {
    const partes = [`nível ${s.nivel}/99`, s.patente !== '—' ? s.patente : 'sem patente'];
    // como os alertas do app: avisa quando está enferrujando ou a até 2 dias de começar
    const avisoTxt = s.enferrujando ? `Enferrujando: −${numero(s.perdido)} XP`
      : s.enferruja_em && s.enferruja_em <= 3 ? `Começa a enferrujar em ${plural(s.enferruja_em, 'dia', 'dias')}` : '';
    const barra = ui.barra(s.no_nivel, s.do_nivel, `XP de ${s.nome}`,
      s.nivel < 99 ? `${s.no_nivel} de ${s.do_nivel} XP; faltam ${s.falta} para o nível ${s.nivel + 1}` : 'nível máximo');
    return el('li', { class: 'jogo-skill' },
      el('a', { class: 'jogo-skill__link', href: `#/jogo/skills/${s.id}` },
        el('span', { class: 'jogo-skill__topo' },
          el('span', { class: 'jogo-skill__nome', texto: s.nome }),
          s.semana ? el('span', { class: 'jogo-marca', texto: 'da semana' }) : null,
          el('span', { class: 'jogo-skill__nivel', texto: String(s.nivel) })),
        barra,
        el('span', { class: 'jogo-skill__detalhes' },
          el('span', { texto: partes.join(' · ') }),
          el('span', { texto: `${s.talentos.feitos}/${s.talentos.total} talentos` })),
        avisoTxt ? el('span', { class: 'jogo-skill__aviso', texto: avisoTxt }) : null));
  }

  function listaDeSkills(dados, tipo) {
    const grupos = dados.grupos.filter((g) => g.tipo === tipo);
    const total = dados.totais[tipo];
    return el('div', { class: 'jogo-skills' },
      el('p', { class: 'meta', texto: `Nível total ${total.nivel} de ${total.maximo} · abra uma skill para ver a árvore de talentos.` }),
      el('div', { class: 'jogo-colunas' }, grupos.map((g) => ui.cartao(g.nome, el('ul', { class: 'jogo-skill-lista' }, g.skills.map(celula))))));
  }

  async function montarSkills(raiz) {
    const partes = location.hash.replace(/^#\/?/, '').split('/');
    const escolhida = partes[2] ? decodeURIComponent(partes[2]) : '';
    if (escolhida) return montarArvore(raiz, escolhida, partes[3] ? decodeURIComponent(partes[3]) : '');
    const dados = await pedir('/api/jogo/skills');
    if (!dados) return;
    const filtro = sessionStorage.getItem('jogo-skills-grupo') || 'eixos';
    raiz.append(
      el('h1', { class: 'so-leitor', texto: 'Skills' }),
      el('div', { class: 'jogo-resumo' },
        el('p', { class: 'jogo-sub', texto: `Skill da semana: ${dados.semana.nome} (+${dados.semana.bonus}% de XP).` }),
        dados.alertas.length ? el('ul', { class: 'jogo-alertas' }, dados.alertas.map((t) => el('li', { texto: t }))) : null),
      ui.abas([
        { id: 'eixos', titulo: 'Eixos', montar(p) { sessionStorage.setItem('jogo-skills-grupo', 'eixos'); p.append(listaDeSkills(dados, 'eixos')); } },
        { id: 'estudos', titulo: 'Estudos', montar(p) { sessionStorage.setItem('jogo-skills-grupo', 'estudos'); p.append(listaDeSkills(dados, 'estudos')); } },
      ], filtro));
  }

  /* ---------- árvore de talentos (a JanelaDaSkill do app) ---------- */

  async function montarArvore(raiz, skill, pedido) {
    const estado = { dados: null, escolhido: pedido || null, filtro: 'todos' };
    const dados = await pedir('/api/jogo/skill?s=' + encodeURIComponent(skill));
    if (!dados) {
      raiz.append(el('p', null, el('a', { class: 'link', href: '#/jogo/skills', texto: 'Voltar às skills' })));
      return;
    }
    const topo = el('div', { class: 'jogo-arvore__topo' });
    const lista = el('ul', { class: 'jogo-arvore__lista', 'aria-label': 'Talentos' });
    const rolagem = el('div', { class: 'jogo-arvore__rolagem', tabindex: '0', role: 'region', 'aria-label': 'Árvore de talentos' }, lista);
    const painel = el('div', { class: 'jogo-arvore__painel', 'aria-live': 'polite' });
    const extras = el('div', { class: 'jogo-arvore__extras' });
    const filtros = el('div', { class: 'jogo-arvore__filtros' });
    raiz.append(
      el('p', null, el('a', { class: 'link', href: '#/jogo/skills', texto: '← Todas as skills' })),
      topo, filtros,
      el('div', { class: 'jogo-arvore' }, el('div', { class: 'jogo-arvore__esq' }, rolagem), painel),
      extras);

    const talento = (nome) => estado.dados.talentos.find((t) => t.nome === nome);

    function escolherPadrao() {
      if (estado.escolhido && talento(estado.escolhido)) return;
      const t = estado.dados.talentos;
      const abertos = t.filter((x) => ['aberto', 'estudando', 'pronto'].includes(x.estado));
      const essenciais = abertos.filter((x) => !x.opcional);
      estado.escolhido = (essenciais[0] || abertos[0] || t[0] || {}).nome || null;
    }

    function desenharTopo() {
      const d = estado.dados;
      topo.replaceChildren(
        el('h1', { class: 'jogo-h1', texto: d.nome }),
        el('p', { class: 'jogo-sub', texto: `Nível ${d.nivel}/99 · ${d.patente !== '—' ? d.patente : 'sem patente'}` }),
        ui.pares([
          ['Talentos', `${d.contagem.feitos} de ${d.contagem.total}`],
          ['Pontos livres', `${Math.max(0, d.pontos.livres)}`],
          ['Ganhos / gastos', `${d.pontos.ganhos} / ${d.pontos.gastos}`],
        ]),
        ui.barra(d.contagem.feitos, d.contagem.total, 'Talentos aprendidos', `${d.contagem.feitos} de ${d.contagem.total}`),
        el('p', { class: 'dica', texto: `Cada nível da skill acima do 1 dá ${d.pontos.por_nivel} pontos de talento. Talento mais fundo na árvore custa mais.` }));
    }

    function desenharFiltros() {
      const d = estado.dados;
      const sel = ui.seletor({ rotulo: 'Mostrar', valor: estado.filtro, opcoes: [
        ['todos', 'Todos'], ['disponiveis', 'Disponíveis agora'], ['aprendidos', 'Aprendidos'], ['meus', 'Os meus'],
      ] });
      sel.select.addEventListener('change', () => { estado.filtro = sel.select.value; desenharLista(); });
      const partes = [sel.raiz];
      if (d.espinha.length) {
        const nivel = ui.seletor({ rotulo: 'Ir para o nível', opcoes: [['', 'Escolha…'], ...d.espinha.map((n) => [n, n])] });
        nivel.select.addEventListener('change', () => {
          if (!nivel.select.value) return;
          estado.filtro = 'todos'; sel.select.value = 'todos';
          escolher(nivel.select.value, true);
        });
        partes.push(nivel.raiz);
      }
      filtros.replaceChildren(...partes);
    }

    function passaFiltro(t) {
      if (estado.filtro === 'disponiveis') return ['aberto', 'estudando', 'pronto'].includes(t.estado);
      if (estado.filtro === 'aprendidos') return t.estado === 'aprendido';
      if (estado.filtro === 'meus') return t.meu;
      return true;
    }

    function desenharLista() {
      const visiveis = estado.dados.talentos.filter(passaFiltro);
      const plano = estado.filtro !== 'todos';
      lista.replaceChildren(...visiveis.map((t) => el('li', {
        class: `jogo-no jogo-no--${t.estado}${t.marco ? ' jogo-no--marco' : ''}`, style: `--col: ${plano ? 0 : Math.min(t.coluna, 6)}`,
      }, el('button', {
        type: 'button', class: 'jogo-no__botao', 'data-nome': t.nome, 'aria-current': t.nome === estado.escolhido ? 'true' : null,
        onclick: () => escolher(t.nome),
      },
      el('span', { class: 'jogo-no__marca', 'aria-hidden': 'true' }),
      el('span', { class: 'jogo-no__nome', texto: t.nome.replace(' (opcional)', '') }),
      el('span', { class: 'jogo-no__estado', texto: ESTADOS[t.estado] + (t.opcional ? ' · opcional' : '') + (t.meu ? ' · seu' : '') })))));
      if (!visiveis.length) lista.append(el('li', null, ui.vazio('Nada aqui com esse filtro.')));
    }

    function escolher(nome, rolar) {
      estado.escolhido = nome;
      for (const b of lista.querySelectorAll('.jogo-no__botao')) {
        if (b.dataset.nome === nome) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current');
      }
      desenharPainel();
      desenharExtras();
      // no celular o painel fica acima da árvore: leva até ele para mostrar o talento escolhido
      if (!rolar && window.matchMedia('(max-width: 899px)').matches) painel.scrollIntoView({ block: 'start' });
      if (rolar) {
        const alvo = [...lista.querySelectorAll('.jogo-no__botao')].find((b) => b.dataset.nome === nome);
        if (alvo) { rolagem.scrollTop = alvo.offsetTop - rolagem.offsetTop - 8; alvo.focus({ preventScroll: true }); }
      }
    }

    async function agir(caminho, corpo) {
      const dados = await pedir(caminho, { skill, ...corpo });
      if (!dados) return false;
      mostrarAvisos(dados);
      const topoDaLista = rolagem.scrollTop;
      estado.dados = dados.skill;
      escolherPadrao();
      desenharTopo(); desenharLista(); desenharPainel(); desenharExtras();
      rolagem.scrollTop = topoDaLista;
      return true;
    }

    function desenharPainel() {
      const t = talento(estado.escolhido);
      if (!t) { painel.replaceChildren(ui.cartao('Talento', ui.vazio('Esta árvore ainda não tem talentos. Crie o primeiro abaixo.'))); return; }
      const d = estado.dados;
      const livres = Math.max(0, d.pontos.livres);
      const partes = [];
      if (t.fase) partes.push(el('p', { class: 'jogo-sub', texto: t.fase }));
      if (t.texto) partes.push(el('p', { texto: t.texto }));
      if (t.objetivo) partes.push(el('p', { class: 'jogo-linha', texto: 'Marco: ' + t.objetivo }));
      if (t.leitura) partes.push(el('p', { class: 'jogo-sub', texto: 'Leitura: ' + t.leitura }));
      if (t.estado === 'aprendido') {
        partes.push(el('p', { class: 'jogo-ok', texto: `Aprendido em ${datas.br(t.aprendido_em)}.` + (t.revisoes ? ` Revisado ${plural(t.revisoes, 'vez', 'vezes')}.` : '') }));
        if (t.revisao_vencida) partes.push(el('p', { class: 'jogo-aviso', texto: 'Revisão vencida: vale revisar hoje.' }));
      } else {
        partes.push(el('p', { class: 'jogo-sub', texto: {
          pronto: 'Estudado e praticado: falta só pagar o ponto.', estudando: 'Estudado: falta praticar para aprender.',
          aberto: 'Disponível: falta estudar e praticar.', fechado: 'Fechado: falta a base.' }[t.estado] }));
        partes.push(el('p', { class: 'jogo-linha', texto: `Custa ${plural(t.custo, 'ponto', 'pontos')} de talento${t.estado === 'fechado' ? ' com as bases que faltam' : ''}; você tem ${livres}.` }));
      }
      if (t.pede.length) {
        partes.push(el('p', { class: 'jogo-rotulo', texto: 'Se apoia em' }), el('ul', { class: 'jogo-relacoes' }, t.pede.map((p) => {
          const base = talento(p);
          return el('li', null, el('button', { type: 'button', class: 'jogo-relacao', onclick: () => escolher(p, true) },
            el('span', { texto: p }), el('span', { class: 'jogo-sub', texto: base ? ' · ' + ESTADOS[base.estado] : '' })));
        })));
      }
      if (t.libera.length) {
        partes.push(el('p', { class: 'jogo-rotulo', texto: 'Serve de base para' }), el('ul', { class: 'jogo-relacoes' }, t.libera.slice(0, 12).map((p) => el('li', null,
          el('button', { type: 'button', class: 'jogo-relacao', onclick: () => escolher(p, true), texto: p })))));
        if (t.libera.length > 12) partes.push(el('p', { class: 'jogo-sub', texto: `e mais ${t.libera.length - 12}.` }));
      }

      // ações: o botão preenchido é a ação principal do talento escolhido
      const acoes = [];
      if (t.estado === 'aprendido') {
        if (t.tarefa) acoes.push(ui.botao(t.tarefa_hoje ? 'Revisão já está na agenda de hoje' : 'Revisar hoje (pôr na agenda)', {
          primario: true, desabilitado: t.tarefa_hoje, onclick: () => agir('/api/jogo/skill/tarefa', { talento: t.nome }) }));
        acoes.push(t.presos.length ? null : ui.confirmar('Esquecer', 'Esquecer e devolver o ponto?', () => agir('/api/jogo/skill/esquecer', { talento: t.nome })));
      } else {
        const fechado = t.estado === 'fechado';
        acoes.push(ui.botao(`${fechado ? 'Já sei até aqui' : 'Aprender'} (${plural(t.custo, 'ponto', 'pontos')})`, {
          primario: true, desabilitado: livres < t.custo,
          onclick: () => agir('/api/jogo/skill/aprender', { talento: t.nome, com_a_base: fechado }) }));
        if (t.tarefa) acoes.push(ui.botao(t.tarefa_hoje ? 'Já na agenda de hoje' : `Pôr na agenda: ${ETAPAS[t.etapa]}`, {
          desabilitado: t.tarefa_hoje, onclick: () => agir('/api/jogo/skill/tarefa', { talento: t.nome }) }));
      }
      if (t.meu) acoes.push(ui.confirmar('Apagar talento', 'Apagar mesmo?', () => agir('/api/jogo/skill/remover', { talento: t.nome })));
      const notas = [];
      if (t.tarefa) notas.push(el('p', { class: 'dica', texto: `Tarefa: ${t.tarefa}` }));
      if (livres < t.custo && t.estado !== 'aprendido') notas.push(el('p', { class: 'dica', texto: `Faltam pontos: cada nível novo da skill dá ${d.pontos.por_nivel}. Estudar e praticar já deixa o talento pronto para pagar depois.` }));
      if (t.presos.length) notas.push(el('p', { class: 'dica', texto: 'Para esquecer, antes esqueça: ' + t.presos.join('; ') }));

      const cartoes = [ui.cartao(t.nome.replace(' (opcional)', '') + (t.opcional ? ' (opcional)' : ''), ...partes, ui.linha(...acoes.filter(Boolean)), ...notas)];
      if (t.meu) cartoes.push(formularioDeNota(t));
      painel.replaceChildren(...cartoes);
    }

    function formularioDeNota(t) {
      const objetivo = ui.campo({ rotulo: 'Objetivo (o que é saber isso)', valor: t.texto, maxlength: 600 });
      const leitura = ui.campo({ rotulo: 'Leitura ou material', valor: t.leitura, maxlength: 600, dica: 'A leitura aparece na tarefa de estudar.' });
      const form = el('form', { class: 'formulario jogo-form', onsubmit: (ev) => {
        ev.preventDefault();
        agir('/api/jogo/skill/nota', { talento: t.nome, texto: objetivo.input.value, leitura: leitura.input.value });
      } }, objetivo.raiz, leitura.raiz, ui.linha(ui.botao('Salvar anotação', { tipo: 'submit' })));
      return ui.cartao('Anotação', form);
    }

    function desenharExtras() {
      const d = estado.dados;
      const nome = ui.campo({ rotulo: 'Nome do talento', placeholder: 'algo seu', maxlength: 120 });
      const apoio = ui.caixa({ rotulo: estado.escolhido ? `Apoiado em “${estado.escolhido}”` : 'Apoiado no escolhido', marcada: Boolean(estado.escolhido) });
      if (!estado.escolhido) apoio.input.disabled = true;
      const novo = el('form', { class: 'formulario jogo-form', onsubmit: async (ev) => {
        ev.preventDefault();
        const texto = nome.input.value.trim();
        if (!texto) { avisar('Escreva o talento.', 'erro'); nome.input.focus(); return; }
        if (await agir('/api/jogo/skill/talento', { texto, pede: apoio.input.checked ? estado.escolhido : '' })) {
          estado.escolhido = texto.split(/\s+/).join(' ');
          desenharLista(); desenharPainel(); desenharExtras();
          escolher(estado.escolhido, true);
        }
      } }, nome.raiz, apoio.raiz, ui.linha(ui.botao('Adicionar', { tipo: 'submit' })));

      const link = ui.campo({ rotulo: 'Meu link', valor: d.link, placeholder: 'curso, livro, playlist…', maxlength: 500, tipo: 'url' });
      link.input.type = 'text';
      link.input.setAttribute('inputmode', 'url');
      const formLink = el('form', { class: 'formulario jogo-form', onsubmit: (ev) => {
        ev.preventDefault();
        agir('/api/jogo/skill/link', { link: link.input.value });
      } }, link.raiz, ui.linha(ui.botao('Salvar link', { tipo: 'submit' })));
      const enderecos = [['Roadmap original', d.fonte], ['Abrir o meu link', d.link]].filter(([, u]) => /^https?:\/\//i.test(u || ''));

      extras.replaceChildren(ui.grade(
        ui.cartao('Novo talento', novo),
        ui.cartao('Links', enderecos.length ? el('ul', { class: 'jogo-links' }, enderecos.map(([t, u]) => el('li', null,
          el('a', { class: 'link', href: u, target: '_blank', rel: 'noopener noreferrer', texto: t })))) : null, formLink),
        ui.cartao('Últimas quests', d.ultimas.length ? el('ul', { class: 'jogo-ultimas' }, d.ultimas.map((r) => el('li', null,
          el('span', { class: 'jogo-sub', texto: datas.br(r.dia).slice(0, 5) + ' · ' }), el('span', { texto: r.titulo }))))
          : ui.vazio('Nenhuma quest desta skill ainda.'))));
    }

    estado.dados = dados;
    document.title = `${dados.nome} · Skills · Kheiron`;
    escolherPadrao();
    desenharTopo(); desenharFiltros(); desenharLista(); desenharPainel(); desenharExtras();
    if (pedido) escolher(estado.escolhido, true);
  }

  /* ================================================================== Conquistas e enciclopédia */

  function cartaConquista(c, aoUsar) {
    return el('li', { class: 'jogo-conquista' + (c.tem ? ' jogo-conquista--tem' : '') },
      el('div', { class: 'jogo-conquista__topo' },
        el('span', { class: 'jogo-conquista__nome', texto: c.nome }),
        el('span', { class: c.tem ? 'jogo-marca' : 'jogo-sub', texto: c.tem ? 'ganha' : `${numero(c.atual)}/${numero(c.meta)}` })),
      el('p', { class: 'jogo-sub', texto: c.como }),
      c.tem ? null : ui.barra(c.atual, c.meta, `Progresso de ${c.nome}`, `${c.atual} de ${c.meta}`),
      el('p', { class: 'jogo-conquista__premio', texto: `◈ ${numero(c.moedas)} · título “${c.titulo}”` }),
      c.tem ? botaoDeTitulo(c, aoUsar) : null);
  }

  function botaoDeTitulo(c, aoUsar) {
    const b = ui.botao(c.usando ? 'Tirar o título' : 'Usar o título', { pequeno: true, aria: `${c.usando ? 'Tirar' : 'Usar'} o título “${c.titulo}”`, onclick: () => aoUsar(c.nome) });
    b.dataset.conquista = c.nome;
    return b;
  }

  function verbetes(lista, marca) {
    return el('ul', { class: 'jogo-verbetes' }, lista.map((v) => el('li', { class: 'jogo-verbete' + (v.visto ? '' : ' jogo-verbete--oculto') },
      el('div', { class: 'jogo-conquista__topo' },
        el('span', { class: 'jogo-conquista__nome', texto: v.visto ? v.nome : '???' }),
        el('span', { class: 'jogo-sub', texto: marca(v) })),
      el('p', { class: 'jogo-sub', texto: v.visto ? v.texto : 'Ainda não descoberto.' }))));
  }

  async function montarConquistas(raiz) {
    let dados = await pedir('/api/jogo/conquistas');
    if (!dados) return;
    let filtro = 'todas';
    const topo = el('div');
    const corpo = el('div');
    async function usar(nome) {
      const r = await pedir('/api/jogo/titulo', { nome });
      if (!r) return;
      mostrarAvisos(r);
      dados = r.conquistas;
      desenharTopo();
      corpo.replaceChildren(listaDeConquistas());
      const alvo = [...corpo.querySelectorAll('button[data-conquista]')].find((b) => b.dataset.conquista === nome);
      if (alvo) alvo.focus();
    }
    function desenharTopo() {
      topo.replaceChildren(ui.pares([
        ['Conquistas', `${dados.ganhas} de ${dados.total}`], ['Recompensas', `◈ ${numero(dados.recompensas)}`], ['Você é', dados.titulo],
      ]));
    }
    function listaDeConquistas() {
      const sel = ui.seletor({ rotulo: 'Mostrar', valor: filtro, opcoes: [['todas', 'Todas'], ['ganhas', 'Ganhas'], ['faltam', 'A ganhar']] });
      sel.select.addEventListener('change', () => { filtro = sel.select.value; corpo.replaceChildren(listaDeConquistas()); corpo.querySelector('select').focus(); });
      return el('div', { class: 'jogo-conquistas' }, el('div', { class: 'jogo-arvore__filtros' }, sel.raiz),
        dados.categorias.map((cat) => {
          const itens = cat.itens.filter((c) => filtro === 'todas' || (filtro === 'ganhas') === c.tem);
          return ui.cartao(`${cat.nome} · ${cat.ganhas}/${cat.total}`,
            itens.length ? el('ul', { class: 'jogo-conquista-lista' }, itens.map((c) => cartaConquista(c, usar))) : ui.vazio('Nada aqui.'));
        }));
    }
    desenharTopo();
    const b = dados.bestiario;
    const o = dados.objetos;
    const prateleira = (titulo, itens, total, vazio) => el('div', { class: 'jogo-prateleira' },
      el('h3', { class: 'jogo-h3', texto: `${titulo} · ${itens.length} de ${total}` }),
      itens.length ? el('ul', { class: 'jogo-verbetes' }, itens.map((i) => el('li', { class: 'jogo-verbete' },
        el('span', { class: 'jogo-conquista__nome', texto: typeof i === 'string' ? i : i.nome }),
        typeof i === 'string' ? null : el('p', { class: 'jogo-sub', texto: i.texto })))) : el('p', { class: 'jogo-sub', texto: vazio }));
    raiz.append(el('h1', { class: 'so-leitor', texto: 'Conquistas' }), topo, ui.abas([
      { id: 'conquistas', titulo: 'Conquistas', montar(p) { corpo.replaceChildren(listaDeConquistas()); p.append(corpo); } },
      { id: 'bestiario', titulo: 'Bestiário', montar(p) {
        p.append(ui.cartao(`${b.vistos} de ${b.chefes.length} chefes · ${b.derrotados} derrotados`,
          verbetes(b.chefes.map((c) => ({ ...c, texto: `“${c.fala}” Fraco contra ${c.fraqueza}.` })),
            (c) => (c.visto ? `${c.vitorias} vitória${c.vitorias === 1 ? '' : 's'} · ${c.mortes} morte${c.mortes === 1 ? '' : 's'}` : c.fraqueza))));
      } },
      { id: 'eventos', titulo: 'Eventos', montar(p) {
        p.append(ui.cartao(`${dados.eventos.filter((e) => e.visto).length} de ${dados.eventos.length} eventos`,
          el('p', { class: 'dica', texto: 'Um dia entra aqui dois dias depois, quando fecha.' }),
          verbetes(dados.eventos, (e) => (e.visto ? `${e.vezes}×` : ''))));
      } },
      { id: 'lugares', titulo: 'Lugares', montar(p) {
        p.append(ui.grade(
          ui.cartao(`Salas · ${dados.salas.filter((s) => s.visto).length} de ${dados.salas.length}`,
            verbetes(dados.salas, (s) => [s.vezes ? `${s.vezes}×` : '', s.hoje ? 'hoje' : ''].filter(Boolean).join(' · '))),
          ui.cartao(`Masmorras · ${dados.masmorras.filter((m) => m.visto).length} de ${dados.masmorras.length}`,
            verbetes(dados.masmorras, (m) => `andares ${m.andares}`))));
      } },
      { id: 'objetos', titulo: 'Objetos', montar(p) {
        p.append(ui.cartao('Objetos obtidos',
          prateleira('Equipamento', o.equipamento, o.total_equipamento, 'Nenhuma peça ainda.'),
          prateleira('Bênçãos', o.bencaos, o.total_bencaos, 'Nenhuma bênção ainda: elas vêm dos baús.'),
          prateleira('Suprimentos', o.suprimentos, o.total_suprimentos, 'Nenhum suprimento ainda.')));
      } },
    ]));
  }

  Kheiron.area({
    id: 'jogo', titulo: 'Jogo', ordem: 2,
    abas: [
      { id: 'ficha', titulo: 'Ficha', ordem: 10, montar: montarFicha },
      { id: 'skills', titulo: 'Skills', ordem: 20, montar: montarSkills },
      { id: 'conquistas', titulo: 'Conquistas', ordem: 50, montar: montarConquistas },
    ],
  });
})();
