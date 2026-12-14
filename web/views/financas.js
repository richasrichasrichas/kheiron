/* Kheiron web, área Finanças: o mês escolhido (totais, despesas por categoria, formulário e lançamentos).
   Dinheiro é sensível e a descrição é do usuário: tudo entra por textContent. */
(() => {
  'use strict';
  const { el, pedir, avisar, ui, datas } = Kheiron;

  let mesAberto = null; // 'AAAA-MM'; fica ao trocar de área, como no app

  async function montar(raiz) {
    let mes = mesAberto || datas.mesDe(datas.hoje());
    let vivo = true;
    let pedidoAtual = 0;

    const titulo = el('h1', { class: 'titulo financas-titulo', 'aria-live': 'polite' });
    const topo = el('div', { class: 'financas-topo' },
      ui.botao('‹', { aria: 'Mês anterior', classe: 'btn--icone', onclick: () => irPara(datas.somarMeses(mes, -1)) }),
      titulo,
      ui.botao('›', { aria: 'Próximo mês', classe: 'btn--icone', onclick: () => irPara(datas.somarMeses(mes, 1)) }));
    const totais = el('dl', { class: 'financas-totais' });
    const categorias = el('div');
    const lista = el('div');

    /* ---- formulário: fica de pé entre um lançamento e outro ---- */
    const tipo = ui.seletor({ rotulo: 'Tipo' });
    const categoria = ui.seletor({ rotulo: 'Categoria' });
    const descricao = ui.campo({ rotulo: 'Descrição', maxlength: 120, obrigatorio: true });
    const valor = ui.campo({ rotulo: 'Valor', placeholder: '25,90', maxlength: 20, obrigatorio: true });
    valor.input.inputMode = 'decimal';
    const quando = ui.campo({ rotulo: 'Data', tipo: 'date', obrigatorio: true });
    const fixo = ui.caixa({ rotulo: 'Repete todo mês' });
    let tipos = [];
    const trocarCategorias = () => {
      const t = tipos.find((x) => x.chave === tipo.select.value);
      categoria.select.replaceChildren(...(t ? t.categorias : []).map((c) => el('option', { value: c, texto: c })));
    };
    tipo.select.addEventListener('change', trocarCategorias);
    const adicionar = ui.botao('Adicionar', { primario: true, tipo: 'submit' });
    const form = el('form', { class: 'formulario', onsubmit: anotar },
      el('div', { class: 'financas-campos' }, tipo.raiz, categoria.raiz, valor.raiz, quando.raiz),
      descricao.raiz, fixo.raiz, adicionar);

    const dataPadrao = () => (datas.mesDe(datas.hoje()) === mes ? datas.hoje() : mes + '-01');

    async function carregar() {
      const numero = ++pedidoAtual;
      const dados = await pedir('/api/financas/mes?m=' + mes);
      if (!dados || !vivo || numero !== pedidoAtual) return false;
      if (!tipos.length) {
        tipos = dados.tipos;
        tipo.select.replaceChildren(...tipos.map((t) => el('option', { value: t.chave, texto: t.nome })));
        trocarCategorias();
      }
      desenhar(dados);
      return true;
    }

    async function irPara(novo) {
      mes = mesAberto = novo;
      quando.input.value = dataPadrao();
      await carregar();
    }

    async function anotar(evento) {
      evento.preventDefault();
      adicionar.disabled = true;
      const dados = await pedir('/api/financas/anotar', {
        tipo: tipo.select.value, categoria: categoria.select.value, descricao: descricao.input.value,
        valor: valor.input.value, dia: quando.input.value, fixo: fixo.input.checked,
      });
      adicionar.disabled = false;
      if (!dados) return;
      avisar('Lançamento anotado.');
      const dia = quando.input.value;
      descricao.input.value = '';
      valor.input.value = '';
      fixo.input.checked = false;
      mes = mesAberto = dados.mes;
      quando.input.value = dia;
      await carregar();
      descricao.input.focus({ preventScroll: true });
    }

    async function remover(rota, corpo) {
      if (!(await pedir(rota, corpo))) return;
      await carregar();
      titulo.focus({ preventScroll: true });
    }

    function linha(item) {
      const de = `“${item.descricao}”`;
      return el('li', { class: 'financas-item' },
        el('span', { class: 'financas-item__dia', texto: datas.br(item.quando).slice(0, 5) }),
        el('div', { class: 'financas-item__texto' },
          el('p', { class: 'financas-item__descricao', texto: item.descricao }),
          el('p', { class: 'financas-item__detalhe', texto: item.categoria + (item.fixo ? ' · repete todo mês' : '') })),
        el('span', { class: 'financas-item__valor' + (item.tipo === 'despesa' ? ' financas-negativo' : ''), texto: item.texto }),
        el('div', { class: 'financas-item__acoes' },
          item.fixo ? ui.confirmar('Encerrar', 'Encerrar a partir deste mês?',
            () => remover('/api/financas/encerrar', { id: item.id, m: mes }), { aria: `Encerrar ${de} a partir deste mês` }) : null,
          ui.confirmar('Apagar', item.fixo ? 'Apagar de todos os meses?' : 'Apagar mesmo?',
            () => remover('/api/financas/apagar', { id: item.id }), { aria: `Apagar ${de}` })));
    }

    function desenhar(dados) {
      const [ano, numero] = dados.mes.split('-').map(Number);
      const nome = datas.MESES[numero - 1];
      titulo.textContent = `${nome[0].toUpperCase()}${nome.slice(1)} de ${ano}`;
      totais.replaceChildren(...dados.totais.map((t) => el('div', null, el('dt', { texto: t.nome }),
        el('dd', { class: t.negativo ? 'financas-negativo' : null, texto: t.texto }))));

      const maior = Math.max(0, ...dados.categorias.map((c) => c.valor));
      categorias.replaceChildren(...(dados.categorias.length ? [ui.cartao('Despesas por categoria',
        el('ul', { class: 'financas-categorias' }, dados.categorias.map((c) => el('li', null,
          el('div', { class: 'financas-categoria__topo' }, el('span', { texto: c.nome }), el('span', { texto: c.texto })),
          ui.barra(c.valor, maior, c.nome, c.texto)))))] : []));

      lista.replaceChildren(ui.cartao('Lançamentos', dados.itens.length
        ? el('ul', { class: 'financas-itens' }, dados.itens.map(linha))
        : ui.vazio('Nada lançado neste mês.')));
    }

    titulo.tabIndex = -1;
    quando.input.value = dataPadrao();
    raiz.append(topo, totais, el('div', { class: 'financas-layout' },
      el('div', { class: 'financas-coluna' }, ui.cartao('Novo lançamento', form), categorias),
      lista));
    await carregar();
    return () => { vivo = false; };
  }

  Kheiron.area({ id: 'financas', titulo: 'Finanças', ordem: 5.5, abas: [{ id: 'mes', titulo: 'Mês', montar }] });
})();
