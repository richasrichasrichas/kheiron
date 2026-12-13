/* Kheiron web, área Jogo. Veja web/CONTRATO.md. */
(() => {
  'use strict';
  const { el, ui } = Kheiron;
  Kheiron.area({
    id: 'jogo', titulo: 'Jogo', ordem: 2,
    abas: [{ id: 'visao', titulo: 'Visão geral', montar(raiz) { raiz.append(ui.cartao('Jogo', ui.vazio('Em construção.'))); } }],
  });
})();
