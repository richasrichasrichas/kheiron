/* Aplica o tema guardado antes de a página desenhar (sem piscar). A escolha é gravada por views/sistema.js. */
(() => {
  document.documentElement.dataset.tema = document.documentElement.dataset.tema || 'caderno'; // padrão quando nada foi escolhido
  try {
    const a = JSON.parse(localStorage.getItem('kheiron-aparencia') || 'null');
    if (!a || !a.tokens) return;
    const raiz = document.documentElement;
    for (const [nome, cor] of Object.entries(a.tokens)) raiz.style.setProperty(nome, cor);
    if (a.fonte_css) raiz.style.setProperty('--k-fonte', a.fonte_css);
    if (a.config) {
      raiz.style.fontSize = `${a.config.texto}%`;
      raiz.dataset.densidade = a.config.densidade;
      raiz.dataset.tema = a.config.tema || 'caderno';
    }
  } catch (e) { /* guardado torto: o servidor aplica depois */ }
})();
