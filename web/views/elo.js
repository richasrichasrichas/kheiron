/* Kheiron web, área Jogo: aba Elo (o conjunto dos indicadores de desenvolvimento pessoal). Veja web/CONTRATO.md.
   Todo texto do servidor entra por textContent; nada de innerHTML. */
(() => {
  'use strict';
  const { el, ui, pedir } = Kheiron;
  const NS = 'http://www.w3.org/2000/svg';
  const fmt = (n, casas = 0) => Number(n).toLocaleString('pt-BR', { maximumFractionDigits: casas });
  const pct = (v) => `${fmt(v * 100)}%`;
  const BASE = { mundo: 'contra o mundo', meta: 'contra sua meta' };
  const DIVISOES = ['IV', 'III', 'II', 'I'];

  function sv(tag, attrs, ...filhos) {
    const no = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) no.setAttribute(k, String(v));
    for (const f of filhos) no.append(f);
    return no;
  }

  function brasao(painel) {
    const marca = sv('text', { x: 28, y: 36, 'text-anchor': 'middle' });
    marca.textContent = painel.posicao >= 24 ? 'M' : DIVISOES[painel.posicao % 4];
    return sv('svg', { viewBox: '0 0 56 62', width: 56, height: 62, 'aria-hidden': 'true', class: `elo-brasao elo-brasao--${painel.elo}` },
      sv('path', { d: 'M28 3 L50 10 L47 38 C45 52 35 57 28 59 C21 57 11 52 9 38 L6 10 Z' }), marca);
  }

  function cabecalho(p) {
    return ui.cartao('Seu elo',
      el('div', { class: 'elo-topo' }, brasao(p),
        el('div', null, el('p', { class: 'elo-nome', texto: `${p.nome} · ${p.pdl} PDL` }),
          el('p', { class: 'meta', texto: `Você está acima de ${pct(p.percentil)} da população mundial.` }))),
      el('p', { class: 'dica', texto: p.regra_da_noite }));
  }

  function cartaoIndicadores(p) {
    return ui.cartao('Indicadores', el('ul', { class: 'elo-lista' }, p.indicadores.map((i) => el('li', { class: 'elo-indicador' },
      el('div', { class: 'elo-indicador__linha' }, el('span', { class: 'elo-indicador__nome', texto: i.nome }), el('span', { class: 'elo-indicador__nota', texto: pct(i.nota) })),
      ui.barra(i.nota, 1, i.nome, `${pct(i.nota)} ${BASE[i.base] || ''}`),
      el('p', { class: 'meta', texto: `${BASE[i.base] || i.base} · ${i.detalhe}` })))));
  }

  function cartaoFraco(p) {
    if (!p.mais_fraco) return null;
    return ui.cartao('O que mais puxa para baixo',
      el('p', { class: 'elo-nome', texto: `${p.mais_fraco.nome} (${pct(p.mais_fraco.nota)})` }),
      el('p', { class: 'meta', texto: p.mais_fraco.detalhe }));
  }

  function cartaoProximo(p) {
    if (!p.proximo) return ui.cartao('Próximo elo', el('p', { texto: 'Você está no topo: Mestre.' }));
    const r = p.recompensa;
    const falta = Math.max(0, p.proximo.percentil - p.percentil);
    return ui.cartao('Próximo elo',
      el('p', { class: 'elo-nome', texto: p.proximo.nome }),
      el('p', { class: 'meta', texto: `Precisa de ${pct(p.proximo.percentil)} da população; faltam ${fmt(falta * 100, 1)} pontos percentuais.` }),
      r ? el('p', { texto: `Recompensa ao subir: ${r.cristais} cristais e ${r.fichas} fichas.` }) : null,
      p.proximo_elo ? el('p', { class: 'meta', texto: `Próxima liga: ${p.proximo_elo.nome}, a partir de ${pct(p.proximo_elo.percentil)}.` }) : null);
  }

  async function montarElo(raiz) {
    const p = await pedir('/api/elo');
    if (!p) return;
    if (!p.classificado) {
      raiz.append(ui.cartao('Elo geral', el('p', { texto: p.texto }), el('p', { class: 'dica', texto: p.regra_da_noite })));
      return;
    }
    raiz.append(el('div', { class: 'elo-pilha' }, cabecalho(p), ui.grade(cartaoIndicadores(p), cartaoFraco(p) || '', cartaoProximo(p)),
      el('a', { class: 'elo-link', href: '#/corpo/sono', texto: 'Ver sono: notas, dívida e log das noites' })));
  }

  Kheiron.area({ id: 'jogo', abas: [{ id: 'elo', titulo: 'Elo', ordem: 25, montar: montarElo }] });
})();
