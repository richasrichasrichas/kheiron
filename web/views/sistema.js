/* Kheiron web, área Ajustes. Veja web/CONTRATO.md. */
(() => {
  'use strict';
  const { el, ui } = Kheiron;
  Kheiron.area({
    id: 'sistema', titulo: 'Ajustes', ordem: 6,
    abas: [{ id: 'visao', titulo: 'Visão geral', montar(raiz) { raiz.append(ui.cartao('Ajustes', ui.vazio('Em construção.'))); } }],
  });
})();
