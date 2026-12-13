/* Kheiron web, área Corpo. Veja web/CONTRATO.md. */
(() => {
  'use strict';
  const { el, ui } = Kheiron;
  Kheiron.area({
    id: 'corpo', titulo: 'Corpo', ordem: 4,
    abas: [{ id: 'visao', titulo: 'Visão geral', montar(raiz) { raiz.append(ui.cartao('Corpo', ui.vazio('Em construção.'))); } }],
  });
})();
