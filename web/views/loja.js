/* Kheiron web, área Loja. Veja web/CONTRATO.md. */
(() => {
  'use strict';
  const { el, ui } = Kheiron;
  Kheiron.area({
    id: 'loja', titulo: 'Loja', ordem: 3,
    abas: [{ id: 'visao', titulo: 'Visão geral', montar(raiz) { raiz.append(ui.cartao('Loja', ui.vazio('Em construção.'))); } }],
  });
})();
