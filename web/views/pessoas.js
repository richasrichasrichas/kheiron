/* Kheiron web, área Pessoas. Veja web/CONTRATO.md. */
(() => {
  'use strict';
  const { el, ui } = Kheiron;
  Kheiron.area({
    id: 'pessoas', titulo: 'Pessoas', ordem: 5,
    abas: [{ id: 'visao', titulo: 'Visão geral', montar(raiz) { raiz.append(ui.cartao('Pessoas', ui.vazio('Em construção.'))); } }],
  });
})();
