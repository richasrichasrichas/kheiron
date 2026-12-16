<img src="web/icone.svg" alt="Selo do Kheiron" width="72" align="right">

# Kheiron

Agenda de tarefas com jogo para Linux (GTK 3). Cada tarefa feita rende XP e sobe uma de 32 skills; o app também acompanha sono,
treino, dieta e medidas do corpo. Seus dados ficam em arquivos no seu computador, sem conta e sem nuvem.

O nome vem de Quíron (Kheiron, em grego), o centauro que treinava heróis. Comecei porque lista de tarefas pura nunca funcionou
comigo: o que funciona é ver a coisa andar. Então o jogo só premia o que eu realmente fiz.

![A janela principal do Kheiron no tema Caderno: calendário, tarefas do dia, placar com XP e atalhos](docs/tela.png)

[O que tem](#o-que-tem) · [Instalar](#instalar) · [Começando](#começando) · [Fora do PC](#fora-do-pc) · [Sobre vício](#sobre-vício) · [Manual](docs/referencia.md)

## O que tem

- **O dia:** tarefas com dificuldade e skill (`estudar cálculo !m #matemática @int`), eventos, hábitos com sequência, e um botão
  que escolhe o que fazer agora quando você trava. Avisos às 8h, 12h, 18h e 22h, com um resumo de ontem pela manhã.
- **O jogo:** ficha, atributos, chefes, expedição, conquistas, passe, um gacha de companheiros e um bichinho no canto. Moedas só
  vêm de tarefas feitas.
- **O corpo:** sono, treino (880 exercícios e modelos salvos), dieta (tabela TACO) e antropometria com gasto calórico real.
- **As pessoas:** corações que sobem quando você registra contato e caem quando some. Aniversários e ideias de presente.
- **A leitura:** tarefas como "ler o texto da fila" mostram o próximo texto da nota `obras a referenciar` do Obsidian; concluir
  avança a fila, e o que já tem fichamento conta como lido.
- **O gerenciador de leituras (Ctrl+Y, aba Leitura na web):** cadastre livros e artigos (título, autor, link, total de páginas) na fila,
  com estados na fila, lendo e lido, e suba ou desça cada um. Defina metas por dia, semana (segunda a domingo) ou mês civil, em páginas,
  minutos ou textos concluídos, quantas quiser ao mesmo tempo. Anote sessões (páginas lidas ou "parei na página X", minutos) e veja
  feito/alvo de cada meta no período atual, a página atual de cada livro e um resumo na tela Hoje ("Leitura: 12/20 páginas hoje").
  Concluir um texto conta 1 nas metas de textos. Os cadastrados entram na fila da nota do Obsidian, depois dos textos dela: ao
  concluir a tarefa "ler o texto da fila" que consome um deles, ele passa a lido (desmarcar a tarefa o devolve). Os dados ficam em
  `~/.local/share/kheiron/biblioteca.json` (entra no backup diário); a nota do Obsidian segue só lida e `leituras.json` não mudou.
- **A organização de estudos (Ctrl+U, área Estudos na web):** plano semanal por frente do ciclo, disciplinas com tópicos, provas e média,
  revisões espaçadas de tópicos e uma sessão cronometrada (com pomodoro). Prova ou entrega em até 7 dias vira a próxima do ciclo, e as
  tarefas "Frente: revisar tópico" avançam a revisão ao concluir. O cronômetro não dá XP. Dados em `estudos.json` (entra no backup diário).
- **O dinheiro:** receitas, despesas e contas que repetem todo mês, com saldo e gastos por categoria (Ctrl+O). No app dá para importar
  o extrato do banco em OFX, CSV, Excel (.xlsx) ou PDF, lido do disco, sem rede (PDF pede o `pdftotext`).
- **Seu jeito:** nove temas (o padrão é o Caderno, de papel claro), cor de destaque, tamanho de texto, tudo em Configurações (Ctrl+,).
  A ideia visual é um caderno de herói: as skills e as árvores de talentos viram constelações, e a aba Céu da janela Skills mostra todas de uma vez ([captura](docs/ceu.png)).

## Instalar

```sh
git clone git@github.com:richasrichasrichas/kheiron.git ~/kheiron
~/kheiron/instalar.sh
```

Precisa de Python 3 com GTK 3 (`python-gobject`). O script cria os comandos `kheiron` e `kheiron-google` e liga os timers de
aviso e de sincronização com o Google Agenda. Pode rodar de novo sem estragar nada. Para desligar os avisos:
`systemctl --user disable --now kheiron-cobranca.timer`.

Os dados ficam em `~/.local/share/kheiron/`, com backup diário em `~/.local/share/kheiron-backups/`.

## Começando

1. Abra o Kheiron e escreva uma tarefa. 2. Conclua e veja o XP entrar. 3. Ctrl+F abre a ficha, Ctrl+S as skills, Ctrl+B os hábitos, Ctrl+T o treino,
Ctrl+M o corpo. Cada tela tem uma explicação curta na aba Ajuda.

## Fora do PC

Sou eu quem hospeda: o próprio PC serve uma página (`web/`) com quase tudo que o app faz (tarefas, jogo, loja, corpo, pessoas e ajustes), e o celular
acessa por uma rede privada (Tailscale), sem nuvem de terceiros e sem abrir porta no roteador.

```sh
kheiron --web                      # só neste PC: http://127.0.0.1:8765
kheiron --web --host tailscale     # no IP do Tailscale deste PC
systemctl --user enable --now kheiron-web.service   # sobe sozinho (usa o Tailscale)
```

O comando imprime um link com um token (`?t=...`). Abra esse link uma vez em cada aparelho: o token vira cookie e fica guardado
em `~/.local/share/kheiron/web_token` (só você lê). Sem ele nada abre. A página grava nos mesmos arquivos do app, e o app aberto
recarrega sozinho. Limite já sabido: com o PC desligado, a página não abre.

## Binário

`./compilar.sh` usa o [Nuitka](https://nuitka.net) para compilar o app em um só executável, `dist/kheiron` (ELF da arquitetura
desta máquina). Precisa de Python com PyGObject e pycairo, `gcc` e internet na primeira vez (baixa o Nuitka em `.venv-compilar/`).
O GTK continua sendo o do sistema onde o binário roda, e a biblioteca C de lá não pode ser mais antiga que a de onde compilou.
A instalação normal (`instalar.sh`) segue usando o script.

Para ARM (aarch64), o workflow `binario-arm` compila numa máquina ARM do GitHub a cada push na branch `binario`. O executável sai
em Actions → binario-arm → artefato `kheiron-aarch64`; depois de baixar, `chmod +x kheiron`. Pede glibc 2.39 ou mais nova.

## Em container

Para rodar o modo web em outra distribuição, no Windows ou no macOS, só com Docker (ou Podman):

```sh
docker compose up -d --build
docker compose logs kheiron        # mostra o token; abra http://127.0.0.1:8765/?t=TOKEN
```

Sem o Compose:

```sh
docker build -t kheiron .
docker run -d --name kheiron --init -p 127.0.0.1:8765:8765 -v kheiron:/dados kheiron
docker logs kheiron
```

Os dados ficam no volume `kheiron`, separados dos da instalação nativa. Para usar os mesmos (usuário de id 1000), troque em
`compose.yaml` o volume por `~/.local/share/kheiron:/dados/.local/share/kheiron`. A janela GTK, a barra e os avisos não entram.

## Sobre vício

O jogo é feito para envolver, e quem tem TDAH corre mais risco de uso problemático de jogos. Por isso não há ranking contra outras
pessoas, nem punição por noite mal dormida, e as medidas do corpo não rendem recompensa. Existe um **Modo sem travas**, desligado
por padrão, que tira o teto diário e liga "quase ganhou" falso e avisos de perda. Ele exige ler os riscos e digitar uma frase, e
eu não recomendo ligar. Detalhes na [referência](docs/referencia.md#modo-sem-travas-desligado-por-padrão).

## Para mexer no código

O código é um arquivo só, `bin/kheiron`; a página web fica em `web/` (HTML, CSS e JS puros, sem dependências). Os testes não tocam nos seus dados:

```sh
python3 -m unittest discover -s testes -p '*_test.py'   # tudo, incluindo a página web
python3 testes/kheiron_test.py                        # só as regras do app
```

`icones/gerar.py` desenha os ícones em SVG; `dados/` guarda a TACO e a base de exercícios (Free Exercise DB, domínio público).
O manual completo, por assunto, está em [docs/referencia.md](docs/referencia.md). O app se chamava `agenda` até 2026-12-12 e o
comando antigo continua funcionando.
