# Kheiron: referência

O manual por assunto, para consultar quando precisar. A visão geral e a instalação estão no [README](../README.md).

## Uso, em detalhe

`bin/kheiron` (Super+A no Hyprland). O timer `kheiron-cobranca` avisa às 8h, 12h, 18h e 22h e a cada 2h de uso,
e às 22h abre a janela se sobrar tarefa. Para desligar: `systemctl --user disable --now kheiron-cobranca.timer`.

Jogo no modelo do [Dungeons and Habits](https://github.com/richasrichasrichas/dungeons-and-habits):
`!m !d !e` define a dificuldade, `#redes` a skill, `@int` o atributo; Ctrl+F abre a ficha, Ctrl+S as skills, Ctrl+L a loja
(recompensas em `~/.local/share/kheiron/loja.json`).
A ficha abre num hexágono com os seis atributos e tem só três abas: Ficha, Equipamento e Conquistas.
As skills saíram dela para a janela **Skills** (botão Skills na fileira da tela inicial, logo depois de Ficha, ou Ctrl+S),
com as abas Céu (abre primeiro), Skills e Estudos.
32 skills treináveis (janela Skills, abas Skills e Estudos: exatas, natureza e humanas) no estilo RuneScape (níveis 1–99, mesma curva de XP, patentes).
O job vem do equipamento (estilo da arma × peso
da armadura, 36 combinações) e o nível da skill ligada a ele dá o grau.
Skill parada há 7 dias perde 2% por dia (piso: metade do máximo).
As conclusões ficam congeladas num histórico e só valem para hoje ou ontem; há backup diário
em `~/.local/share/kheiron-backups/` (mesmo disco). Testes: `python3 testes/kheiron_test.py`.
O botão ⋯ ao lado do campo abre um balão com o seletor de skill (a agenda lembra a da última tarefa igual ou adivinha pelo
título), o de repetição, a sintaxe do campo e a legenda dos sinais; um ponto em lacre no ⋯ avisa quando a skill ou a repetição
fogem do padrão. F2 edita.
Um nome com dois-pontos no começo vira etiqueta na lista do dia. **Em maiúsculas é projeto** ("ESTUDO DE CASO IPAM: entrega");
**o resto é tag de organização** ("Anki: revisar"). Um nome já escrito em maiúsculas segue sendo projeto em qualquer grafia.
O título salvo não muda.

O campo também aceita o prazo escrito. A tarefa vai para esse dia e a expressão sai do título:

- dia da semana: "próxima terça", "nessa quarta feira", "quinta que vem", "até sexta", "quarta-feira", "domingo";
- relativo: "hoje", "amanhã", "depois de amanhã", "daqui a 3 dias", "em duas semanas", "semana que vem" (a segunda-feira),
  "mês que vem", "no próximo fim de semana" (o sábado), "até o fim do mês";
- data: "dia 20", "20/12", "05/01/2027", "3 de março". Sem o ano, é a próxima vez que a data chega.

"Próxima" e "que vem" são a primeira ocorrência depois de hoje; os demais aceitam o próprio dia. Expressões que também são
palavras comuns (hoje, amanhã, datas, dia solto) só valem no começo ou no fim do texto, ou depois de "até", "para" e "pra";
depois de "de", ficam no título ("a comida de amanhã"). A legenda dos sinais também está na Ajuda (Agenda → Sinais da lista).
A lista do dia e a tarefa da barra seguem impacto e prazo: eventos com hora no topo; tarefas por pontos (prioridade +4, dificuldade 0 a 3, projeto +1, atrasada +3 e mais até 4 pelos dias, hora já passada +2, hora nas próximas 2 h +1), feitas e canceladas no fim. A dica da linha diz o porquê ("impacto 5 · atrasada 2 dias"); "Começar" sem linha selecionada usa a de maior pontuação.
O botão 🎲 (Ctrl+G) sugere tarefas prontas: a fraqueza do chefe, uma skill parada e uma nunca treinada.
Aprender um talento custa **pontos de talento**: cada nível de skill alcançado dá 2 para a árvore dela, e o custo vai de 1 a 3 conforme a profundidade (opcionais custam 1; esquecer devolve). Estudar e praticar são livres; sem ponto o talento fica "pronto" (tracejado) até você poder pagar.
Para cada skill sorteada, o 🎲 também pode propor uma etapa da árvore de talentos: **Estudar** (30 min e resumo, com a leitura do nível quando há),
depois **Praticar** (exercício concreto da família da skill) e, passado o prazo (1, 3, 7, 21 e 45 dias), **Revisar** o que já foi aprendido.
Concluir a tarefa avança sozinho o talento: estudar o deixa "estudando"; praticar, com as bases prontas, o marca como aprendido.
O andamento fica em `~/.local/share/kheiron/roadmaps.json` (campo `andamento`); marcar à mão na árvore continua valendo.
A janela Pessoas (Ctrl+R) é um dating sim de gente real: namorada, família e amigos têm corações que sobem com o
que você registra e caem sem contato; os dados ficam em `~/.local/share/kheiron/pessoas.json`, fora do repositório.
Clicar no nome abre o perfil: nome completo, aniversário, contatos, gostos e desgostos por categoria, observações e ideias de
presente com link.
Clicar numa skill abre a árvore de talentos dela (`bin/kheiron-roadmaps.json`, editável), desenhada como um **mapa de estrelas**:
cada conceito é uma estrela e as linhas ligam um talento às suas bases. O estado aparece no desenho: **aprendido**, **estudando**,
**pronto** (aro que pulsa), **aberto**, **fechado**, **opcional** e **escolhido**. As setas do teclado trocam o talento escolhido.
A barra de XP da skill é uma fileira de estrelas que se acendem. Cada conceito é base de outros. A de matemática segue as setas de github.com/talalalrawajfeh/mathematics-roadmap.
29 skills seguem o documento "Roadmaps de Conhecimento": uma espinha de 10 níveis (0 à fronteira), com os
tópicos como ramos, cada um desdobrado nos conceitos específicos (esses não vêm do documento), e o marco
de domínio e a leitura no painel. Os botões de 0 a 9 pulam entre os níveis. Idiomas tem a árvore geral e a de mandarim.
Matemática tem 7 marcos na espinha, de Pré-cálculo a Análise matemática.

**Céu** (primeira aba da janela Skills): as 32 skills como estrelas em seis constelações, **Ofício**, **Corpo e mente**, **Expressão**, **Exatas**,
**Natureza** e **Humanas**. O brilho segue o nível: contorno de 1 a 4, meia estrela de 5 a 9, estrela cheia com raios a partir do 10.
A linha contínua liga skills do mesmo grupo; a tracejada liga skills relacionadas (um talento de uma cita a outra) e acende
quando as duas têm nível 10 ou mais. Clicar numa estrela abre a árvore da skill. Captura em `docs/ceu.png`.
**Ciclo de estudo** (botão 🔁, `kheiron --ciclo`): conta os blocos concluídos de cada frente (tarefas que começam com o nome dela) e aponta a mais
atrasada; quando todas batem a meta, o ciclo seguinte começa no dia seguinte. Frentes e metas: `~/.local/share/kheiron/estudo.json` (`ciclo`).

**Estudos** (Ctrl+U, botão ao lado do 🔁 Ciclo; na web, a área Estudos): organiza o estudo em quatro abas, **Semana**, **Disciplinas**,
**Revisões** e **Sessão**. Uma disciplina é uma frente do ciclo (o nome é o mesmo). Tudo fica em `~/.local/share/kheiron/estudos.json`,
que entra no backup diário.
- **Semana:** grade de segunda a domingo com blocos (frente, início, minutos). "Preencher pelo ciclo" distribui os blocos de cada frente ativa
  de segunda a sexta (no máximo 2 por dia por frente, em sequência a partir das 8h) sem apagar o que você pôs. "Gerar tarefas da semana" cria,
  de hoje até domingo, uma tarefa `<Frente>: bloco de estudo` por bloco, no dia e hora dele, sem duplicar as que já existem.
- **Disciplinas:** tópicos (adicionar, renomear, apagar, ordenar) e avaliações (prova, entrega ou trabalho, com data, peso, nota e nota máxima).
  Mostra a média ponderada das notas lançadas e quanto falta na próxima para a média-alvo (padrão 7, `media_alvo`). Prova ou entrega sem nota
  em até 7 dias vira a próxima do ciclo (a mais próxima primeiro) e entra no aviso das 8h e no resumo da tela Hoje.
- **Revisões:** marcar um tópico como estudado agenda a revisão para o dia seguinte; cada revisão empurra a próxima pelos intervalos 1, 3, 7, 21
  e 45 dias, e desmarcar volta ao estado anterior. A lista traz as vencidas, da mais atrasada, e "Criar tarefas de revisão de hoje" gera
  `<Frente>: revisar <tópico>`. Concluir essa tarefa avança a revisão do tópico, desmarcar desfaz, e concluir `<Frente>: estudar <tópico>` marca
  o tópico como estudado. Limite: apagar a tarefa já concluída não desfaz a revisão. As vencidas também aparecem nos insights "Estudos e skills".
- **Sessão:** cronômetro com frente (e tópico, se quiser). Parar grava os minutos inteiros (descarta menos de 1 min; corta em 300 min). O modo
  pomodoro (foco e pausa configuráveis, 25/5 por padrão) só mostra a fase; o registro é o tempo total. O resumo compara os minutos da semana
  de cada frente com os planejados. O cronômetro não dá XP nem moedas: o jogo só premia tarefa feita. Ele roda no `estudos.json`, então GTK e
  web mostram o mesmo.

**Sono** (botão 🌙, `kheiron --sono`, ou `kheiron --sono 23:30 07:00 4` para anotar a noite com a qualidade de 1 a 5): calcula a dívida da semana e a
**carga do dia**, plena, leve (sem tarefas difíceis no 🎲) ou recuperação (só fáceis, revisão e cartões). Dormir 7 h ou mais conclui sozinha a quest
de saúde "Dormir bem", e noite abaixo de 6 h logo depois de aprender um talento adianta a revisão dele em 1 dia. Metas: `estudo.json` (`deitar`,
`acordar`, `alvo_horas`).

O aviso das 8h traz uma linha do ciclo e as do sono, separadas; o das 22h lembra a hora de deitar.
Dia de descanso (25 moedas) congela a ferrugem e a sequência e cala a cobrança.
Ctrl+B abre os hábitos (quests diárias) com sequência e quadro de 30 dias.
A loja tem catálogo, itens mágicos (descanso, poção de foco, selo; o preço sobe com o nível), relíquias e troféus por
requisito, e mochila na aba Personagem.
Ctrl+I: chefe a cada 5 andares; quests causam dano (dobro na skill fraca) e a vitória rende moedas.
Ctrl+E: expedição roguelike (vida, salas, bênçãos, morte); skills e moedas sobrevivem à morte.
Na expedição: porta sorteada por dia, habilidades de arma e peito (energia das quests), pacto semanal, mapa e diário narrado.
100 conquistas (dentro da aba Personagem) rendem moedas e títulos equipáveis.
Equipamento (aba da Ficha), inspirado em Stoneshard e Battle Brothers: 13 espaços,
famílias de arma com propriedades, itens amaldiçoados e bolsa com 2 suprimentos por expedição.
A loja tem um mercador com 8 peças sorteadas por dia.
A aba Ajuda explica cada tela.
Moedas compram coisas do jogo; cristais, ganhos só com quests, compram recompensas de verdade.
382 peças em cinco cores (branco, rosa, verde, azul e roxo, esta só de chefe), com armas para os jobs.
Conquistas traz bestiário e enciclopédia de eventos, objetos, salas e masmorras.
`kheiron --numeros` resume os registros; a base SQLite fica em `~/.local/share/kheiron/agenda.db`.

### Google Agenda (só leitura)

`bin/kheiron-google` traz aniversários, feriados e compromissos, ao ligar e a cada 30 min.
A rotina (o que se repete toda semana ou mais) é bloqueada.
Para conectar, uma vez:

1. Em <https://console.cloud.google.com>, crie um projeto e ative a **Google Calendar API**.
2. Em *Google Auth Platform*, preencha a identificação, público **Externo**, e **publique o app**
   (em modo de teste o acesso vence em 7 dias).
3. Em *Clientes*, crie um do tipo **App para computador** e baixe o JSON.
4. `kheiron-google --entrar ~/Downloads/client_secret_*.json` e autorize no navegador
   (no aviso de app não verificado: Avançado → continuar). Depois apague o JSON.

Desconectar: `kheiron-google --sair`. Token e eventos ficam em `~/.local/state/kheiron/`, fora do git.

## Ícones

**Ícone do app:** um selo de lacre com o "K de arqueiro", em referência a Quíron (o centauro, Sagitário). Fica em
`icones/app/kheiron.svg`. O `instalar.sh` instala o ícone no tema do usuário e cria o atalho do menu de aplicativos
(`br.local.kheiron.desktop`), e baixa a fonte **Fraunces** (OFL, Google Fonts) para `~/.local/share/fonts` se ela faltar. Sem
internet, os títulos do Caderno usam a serifada do sistema. A página web usa o mesmo selo (`web/icone.svg`).

**Ícones das marcas e itens:** o app não usa emoji: os botões e as marcas (coração, estrela, moeda, cristal, energia…) são imagens em `icones/*.svg`, no sépia do tema,
e cada arma, peça, escudo e suprimento tem o seu (`arma-<tipo>`, `escudo-<modelo>`, `slot-<espaço>`, `item-<suprimento>`).
Nos textos, `{coracao}` vira a imagem (`rotulo`/`Fila`); botões só de imagem usam `botao_de_icone` e mantêm a dica ao passar o mouse.
Para mudar ou acrescentar um ícone, edite `icones/gerar.py` e rode `python3 icones/gerar.py`.

## Tiers e raridades

Toda peça tem um tier de 1 a 10 (o degrau dela na família ocupa dois tiers vizinhos; a escolha é fixa por peça) e uma raridade
sorteada uma vez, com as chances do tier: no 1 quase tudo é branco (alguns rosa e verde), no 5 predominam verde e azul com pouco
branco e roxo médio, no 10 metade é roxa. O tier define os stats-base; a raridade multiplica golpe, defesa, cura e preço
(×1,0 / 1,1 / 1,2 / 1,35 / 1,5). O mercador só oferece o tier que as árvores de talento já alcançaram
(`TALENTOS_PARA_O_TIER`, soma dos talentos aprendidos). A dica do item mostra nome, raridade, tier, stats e valor de venda
(metade do preço; ainda não há venda no jogo). Os números ficam no topo de `bin/kheiron` (`PESOS_NOS_MARCOS`, `BONUS_DA_RARIDADE`).

Configurações (botão da engrenagem ou Ctrl+,) é uma janela própria; a Ajuda mudou da ficha para dentro dela.
A Loja tem janela e botão próprios na tela inicial (Ctrl+L) e a engrenagem de Configurações fica no canto superior direito.

## Balanço do dia

A partir das 20h, com a agenda aberta, aparece o pop-up "Como foi o dia?" (também em Ctrl+J): humor, uma frase sobre o dia e a lista
do que ficou de fora. Cada item tem categoria: **importante** vira uma quest difícil (no máximo 1 por dia), **relevante** uma média e
**rotina** só uma nota sem XP. O balanço lança no máximo 3 quests por dia e ignora o que já estava feito com o mesmo título, para
ações triviais não inflarem o XP. "Depois" adia 30 minutos e "Hoje não" dispensa até amanhã. As respostas ficam em
`~/.local/share/kheiron/diario.json`.

## Planejamento da manhã

Das 6h às 20h, na primeira vez do dia que a agenda estiver aberta, aparece "Como vai ser o dia?" (também em Ctrl+J): humor, a intenção
do dia e o que você planeja fazer. As categorias são as mesmas do balanço: **importante** (quest difícil, até 2), **relevante**
(média) e **rotina**. A rotina entra na agenda como tarefa normal, que dá para marcar como feita, mas não rende XP, moedas nem
cristais; o mesmo acontece com o que passar de 5 quests com XP no plano. Item com o mesmo título de algo que já está na agenda de
hoje não duplica. "Depois" adia 30 minutos e "Hoje não" dispensa. As respostas ficam em `diario.json`, na chave `manha`.

## Marcar evento rápido

O botão do calendário com "+" (ao lado do botão de hoje, abaixo do calendário, ou Ctrl+N) abre um balão para marcar confraternização,
jantar, reunião ou o que for em segundos: nome, dia (no calendário do balão), hora opcional, **quem estará lá** (as pessoas cadastradas
em Pessoas, mais nomes soltos separados por vírgula) e a **ocasião**, que é o traje esperado: casual, business casual, social (esporte
fino), formal ou black tie. Quanto mais formal, mais antecedência o aviso sugere (1 dia no casual, 1 semana no formal, 2 semanas no black
tie), para dar tempo de se preparar; dá para trocar. Também há "repetir todo ano". Ocasião e pessoas aparecem ao lado do evento na lista do
dia. Enquanto o evento estiver dentro da janela de aviso, ele aparece todo dia como "em N dias: ..." na notificação das 8h e no
planejamento da manhã.

Nomes digitados em "outras pessoas" que ainda não estão em Pessoas geram, depois de marcar, a pergunta "O que fulano é pra você?":
namorada, família, amizade, colega ou conhecido. Cada papel é um preset (`LACOS` e `CORACOES_INICIAIS` em `bin/kheiron`): corações
com que começa (5, 5, 3, 2, 1), dias sem contato que aguenta (2, 7, 14, 21, 30), pontos perdidos por dia e nomes das fases. A pessoa já
é cadastrada com isso e pode ser editada na janela Pessoas, que também passou a sugerir os corações iniciais pelo papel escolhido.

Cada pessoa também tem um **círculo**, de onde ela vem na sua vida: trabalho, faculdade, ensino médio, ensino fundamental, vida, família, hobby e grupos ou online. O
círculo é separado do laço (uma colega de trabalho pode virar amiga). Dá para escolher ao cadastrar, no perfil, ou na pergunta que
aparece para nomes novos do evento rápido. A lista de Pessoas ganhou um filtro por círculo (inclusive "sem círculo", para quem já
estava cadastrado antes).

No perfil, "Sobre" ganhou **Time do coração** e **Esporte favorito** (em Gostos e em Desgostos, para o time rival) e **Personalidade percebida**
(um campo só, como você enxerga a pessoa), que aparece também no card da lista.

## Estatísticas

O botão Estatísticas fica no canto superior direito, ao lado da engrenagem das Configurações (ou Ctrl+K), e abre uma janela própria (não fica mais nas
Configurações). Ali ficam os números que a agenda guarda, separados por categoria numa lista à esquerda: Geral,
Quests (por dificuldade e as últimas oito semanas), Atributos, Skills, Talentos, Expedição, Loja, Pessoas, Sono, Estudos, Agenda
e Conquistas. Tudo é calculado na hora a partir do histórico e dos arquivos em `~/.local/share/kheiron/`; nada novo é gravado.

Cada categoria com séries mostra os gráficos acima dos números (cairo, no tema sépia, com o valor ao passar o mouse): XP por dia
nos últimos 30 dias, XP por semana, quests por dificuldade, atributos, níveis das skills, talentos por skill, moedas, corações de
cada pessoa e horas de sono por noite. Categoria sem dados não mostra gráfico vazio.

### Insights

Abaixo das categorias de números, a janela Estatísticas tem seis áreas que leem esses números e dizem o que fazer com eles
(`insights()` em `bin/kheiron`): **Prioridades** (os alertas mais pesados de todas as áreas, em ordem), **Sono e energia**
(média, regularidade do horário de deitar, e o XP do dia depois de noite boa contra noite curta), **Constância** (dia da semana e
período do dia mais fortes, taxa de tarefas concluídas contra adiadas, ritmo desta semana contra a anterior), **Relacionamentos**
(quem está esfriando, círculos sem contato em 30 dias, aniversários próximos), **Equilíbrio** (XP por pilar Físico, Mental,
Espiritual e Criativo e o que está abandonado) e **Estudos e skills** (ferrugem, revisões vencidas, ciclo de estudo).
Cada leitura só sai com dados suficientes (6 noites de sono, 7 dias com quest, 10 quests no período); antes disso a área diz
quanto falta em vez de concluir algo sem base.

## Logs de sono, treino e dieta

O calendário não tem botões em cima: voltar para hoje é um ícone pequeno entre o mês e o ano, que só aparece quando o dia
mostrado não é hoje (Ctrl+H vale sempre); o evento rápido abre com Ctrl+N, num balão junto do campo, e "14:30 evento" no campo
também marca. Abaixo do calendário, em uma linha só e ocupando a largura toda, Do dia, Sono, Treino, Dieta e Corpo (os logs):

- **Sono**: abre a janela "Sono" (`JanelaAvulsa`, aba `sono`) com o formulário da noite no topo e, embaixo, os números (dívida da semana,
  carga do dia, média de 7/14/30 noites, nota média de 7 e 30, regularidade e atraso médio ao deitar nos últimos 14 dias, melhor e pior
  noite e noites com 7 h ou mais nos últimos 30 dias), a linha "Partida da noite" com o link "Ver elo geral", o gráfico de horas por noite
  com a nota em pontos e o log das noites (mais recente primeiro) com corrigir e apagar. Tudo vem de `painel_do_sono(sono, hoje, estudo, elo)`,
  uma função pura que devolve um dicionário serializável (a web usa a mesma).
- **Treino** (Ctrl+T): tipo (musculação, corrida, caminhada, esporte, alongamento ou yoga, outro), minutos, intensidade de 1 a 5 e uma
  nota. Mostra o resumo dos últimos 7 dias e há "Desfazer o último de hoje". Fica em `~/.local/share/kheiron/treino.json`.
- **Dieta** (Ctrl+D): contador de calorias, proteína, carboidrato, gordura e fibras do dia contra metas (padrão 2000 kcal, 120 g de
  proteína, 250 g de carbo, 65 g de gordura, 25 g de fibras; "Ajustar metas" muda). Cada refeição (café da manhã, almoço, lanche,
  jantar, ceia) leva a descrição, os números e uma nota de 1 a 5. Sem kcal mas com macros, a agenda calcula 4/4/9 kcal por grama de
  proteína/carbo/gordura. Também há contador de copos de água (meta 8). Fica em `~/.local/share/kheiron/dieta.json`.

**Busca na TACO:** o balão da dieta tem uma busca nos 591 alimentos da Tabela Brasileira de Composição de Alimentos (TACO, 4ª edição
ampliada e revisada, NEPA/UNICAMP, 2011; valores por 100 g, guardados em `dados/taco.json`). Escolha o alimento, ponha a quantidade
em gramas e "Somar à refeição": a descrição e os cinco números são preenchidos (dá para somar vários alimentos na mesma refeição e
ajustar à mão antes de registrar). A busca ignora acento e exige todas as palavras ("feijao carioca cozido"). Se o alimento não
existe na tabela, "Criar meu alimento" cadastra o seu por 100 g (sem calorias, a agenda calcula pelos macros); ele fica em
`~/.local/share/kheiron/alimentos.json`, aparece primeiro nas buscas e pode ser apagado. A TACO permite reprodução citando a fonte; a
conversão para CSV usada aqui vem do repositório isaquetdiniz/taco-api (licença MIT), conferida contra valores conhecidos da tabela.

Treino e Dieta têm categoria própria nas Estatísticas, com gráficos de minutos por semana, calorias por dia, macros de hoje e copos de água.
O "Sugerir" (Ctrl+G) voltou para o canto superior direito do painel de hoje.

O painel "Próximos 14 dias" (fica na coluna do calendário, abaixo dele; a ficha do personagem foi para o canto de baixo da coluna da direita) não mostra rotina: o que o planejamento marcou como rotina e o que se repete todo dia, semana ou mês (como o Anki
e a revisão da semana). Eles seguem aparecendo no próprio dia. Repetição anual (aniversários, datas fixas) não conta como rotina e continua nos próximos.
O painel tem a altura do que mostra, até cinco linhas (dali em diante rola); vazio, fica só o título "Nada à vista nos próximos
14 dias", e o espaço que sobra fica para o bichinho no canto.

Os sete botões das janelas (Ficha, Skills, Expedição, Hábitos, Pessoas, Loja e Passe), embaixo da barra de XP, são só ícone:
o nome e o atalho estão na dica. O Passe leva no canto, em lacre, o número de recompensas e missões prontas para resgatar, e o
andar da expedição está na dica do nível, junto da porta de hoje e do chefe.

O glossário do bullet journal (os símbolos de tarefa, feita, migrada...) fica no balão ⋯ ao lado do campo de entrada, junto com
as instruções de digitação, e na Ajuda. Avisos curtos (como "Editando: Enter salva, Esc desiste.") aparecem logo acima do campo e
somem em 5 segundos.

## Revisão da lógica do jogo

Feita com as lentes de sistemas, economia e QA (fronteiras, laços de realimentação, estratégias degeneradas). Os
testes `InvariantesDoJogo` travam o que está certo. O que ficou **em aberto** (decisões de balanço, não bugs):

- **Sem teto de XP por dia** para quests digitadas na hora nem para contatos em Pessoas (um clique por pessoa vale uma
  quest, até difícil). O balanço (3) e o planejamento (5) têm teto; o resto não.
- **Skill nível 99 (patente "Capa") é inalcançável:** a curva é exponencial (`300 · 2^(n/7)`); 100 XP/dia numa só
  skill dá nível ~64 em 3 anos e o 99 pede ~13 milhões de XP de skill.
- **Tiers 9 e 10 da loja não vendem nada** (só peças roxas, que caem de chefes); os talentos 100 e 130 que "liberam"
  esses tiers não abrem nada.
- **Expedição premia constância, não volume:** 1 quest fácil por dia já avança 1 andar/dia e nunca morre; 3 por dia
  quase não muda o andar. A dificuldade só pesa no dano ao chefe.
- Moedas podem ficar negativas se uma quest é desfeita depois de gastar (a loja só bloqueia compras novas).

## Embalo (dopamina do jogo)

- **Ganho na hora:** ao concluir, "+XP · +moedas · combo ×N" aparece na linha de moedas e some; a barra de XP pisca.
- **Crítico:** 12% de chance de a quest valer o dobro, no máximo 3 por dia; o sorteio é fixo por quest e dia (desfazer e
  refazer não rola de novo). Rotina e contatos de Pessoas não ganham bônus.
- **Combo:** cada conclusão a menos de 20 min da anterior soma +10% (teto ×1,5). Só vale para quest do próprio dia.
- **Começar · 5 min:** cinco minutos na tarefa selecionada; ao fim, a próxima conclusão em 30 min já entra com 2 elos de
  combo (uma vez). Não rende XP por si só, para não virar quest. A linha do botão só aparece quando o dia mostrado tem tarefa
  aberta, e a frase ao lado dele só fala durante o foco (a contagem) e logo depois ("Arrancou!").
- **Escudo de sequência:** um único dia perdido a cada 7 dias não quebra a sequência.
- **Teto em Pessoas:** só os 3 primeiros contatos do dia viram quest; os outros ainda somam afeto.
- Botões em `bin/kheiron`: `CRITICO_CHANCE`, `CRITICOS_POR_DIA`, `COMBO_*`, `ARRANCADA_*`, `ESCUDO_INTERVALO`,
  `LIMITE_CONTATOS_COM_XP`.

## Passe, missões e Gacha (Ctrl+P)

Janela "Passe e sorte" e botão "Passe" no painel (mostra quantas recompensas esperam). Tudo usa moedas, cristais e fichas
do jogo, ganhos com quests; nada aqui mexe com dinheiro de verdade.

- **Passe de temporada (mensal):** 30 degraus de 100 pontos; 1 XP = 1 ponto, missões somam. Moedas, cristais e fichas.
- **Missões:** 3 por dia (sorteadas pela data) e 1 por semana; resgatar rende pontos de passe, e as três do dia dão ficha.
- **Ficha do dia:** a primeira quest concluída do dia dá 1 ficha.
- **Skill da semana:** +25% de XP nas quests dela.
- **Gacha (a Loja, Ctrl+L):** substitui o mercador. Invocar x1 (90 moedas), x10 (810, a décima é verde ou melhor) ou usar uma ficha.
  Raridades 55/25/13/6/1%; a peça repetida vira cristais; garantia de azul a cada 10 sem azul; 6% de invocação extra
  de graça em cadeia (até 3); peças em destaque no dia pesam 3×. A revelação sai uma carta por vez.
  O Tigrinho foi tirado: o que fica da ideia é o "de novo!" e a quase-vitória, sem caça-níquel nem aposta.
- Ajustes: `PASSE_*`, `PESOS_DO_GIRO`, `CUSTO_DA_INVOCACAO`, `CHANCE_DE_EXTRA`, `GARANTIA_DE_AZUL` em `bin/kheiron`.

## Companheiros (bichinho no placar)

Um personagem chibi vive no placar da agenda: anda de um lado a outro, pisca, dorme de madrugada (23h às 6h), pula com
coração quando você ganha XP e abre a troca ao clique. Oito personagens originais, no estilo de gachas de anime (olhos
grandes, contorno, brilho e emblema de elemento, faíscas). Desbloqueio por marcos: nível, quests, sequência e chefes
(`PETS` em `bin/kheiron`). Desenhado com Cairo, sem imagens.
- **Waifus e husbandos:** 8 personagens humanos originais (4 waifus, 4 husbandos), só saem da Gacha. Cada invocação tem
  0,6% de render um de 5 estrelas (Selene, Ayame, Kaien, Alba) e 2,4% de 4 estrelas (Mirai, Hana, Ryo, Noir). Garantia de 5
  estrelas a cada 80 invocações sem um. Repetido vira 80 (4 estrelas) ou 400 (5 estrelas) cristais. O novo vira seu
  companheiro na hora; troque clicando no bichinho. Ajustes: `CHANCE_5`, `CHANCE_4`, `GARANTIA_5`.
- **Vínculo:** o XP que você ganha com um companheiro ativo sobe o vínculo dele (nível 1 com 40 XP, nível 10 com 2200).
  Cada nível paga cristais, e os níveis 3, 6 e 10 pagam 1 ficha. Ele comenta o que você faz num balão de fala e, de vez em
  quando, puxa conversa. Cada personagem tem o seu vínculo; ver na lista de troca.

## Recompensa com base em pesquisa (Pavlov, autodeterminação, SHARP-G-R)

- **Sinal sempre igual, na hora (condicionamento clássico):** toda quest concluída toca o mesmo som curto (o crítico, um
  arpejo mais alto), junto do ganho na tela e do pulo do companheiro. Dá para desligar no Passe.
- **Autonomia, competência e vínculo (teoria da autodeterminação):** bênção do dia que você escolhe (foco, sorte ou ouro),
  progresso sempre visível (passe, vínculo, barra de XP) e o companheiro que reage a você.
- **Fim do dia (segurança por desenho):** o SHARP-G-R lista "sem ponto final" e login repetido como fatores de risco. Por isso há
  "Dia completo" ao resgatar as 3 missões e um teto de 30 invocações por dia (`INVOCACOES_POR_DIA`).

## Elo geral (comparado com a média mundial)

O elo é **um só e geral**: a média das notas de todos os seus indicadores de desenvolvimento pessoal. Cada indicador só entra com
dados suficientes. Dois valem contra o mundo (percentil), os outros contra a sua meta (nota = feito ÷ alvo, no máximo 1):
- **Sono** (mundo; média de 14 dias, precisa de 3 noites): percentil numa curva normal de média 7,2 h e desvio 1,1 h.
- **Atividade** (mundo; semana, padrão OMS, precisa de algum treino nos últimos 28 dias): 31,3% do mundo fica abaixo de 150 min;
  acima disso o percentil sobe por um modelo exponencial (350 min já passa de 74%; 600, de 93%). É suposição de modelagem.
- **Constância** (meta): fração dos últimos 14 dias (ou dos dias desde o primeiro registro, mínimo 3) com ao menos uma quest concluída.
- **Hábitos** (meta): dias cumpridos dos hábitos diários nos últimos 14 (descanso não conta; precisa de 3 dias contados).
- **Estudos** (meta): com plano semanal, minutos de sessão na semana ÷ minutos planejados até hoje (por frente, sem passar do
  planejado); sem plano, blocos do ciclo nos últimos 7 dias ÷ a soma das metas de blocos (tratada como meta semanal). Cada revisão
  vencida (tópicos do `estudos.json` e talentos) desconta 0,05, até 0,30.
- **Leitura** (meta): média, entre as metas, de min(1, feito ÷ alvo) do último período completo (dia: média dos 7 dias completos
  anteriores; semana e mês: o anterior). Sem período completo com dados, vale o atual com o alvo na proporção do tempo decorrido.
- **Relações** (meta): fração das pessoas cujo contato está dentro do prazo do laço.
- **Alimentação** (meta): nos últimos 14 dias, metade da nota pela refeição registrada e metade pela água na meta (registro e
  hidratação, nunca déficit calórico; precisa de 3 dias com registro).
- **Finanças** (meta): no mês, receitas ÷ despesas (1 se as despesas cabem no que entrou); só com lançamentos no mês.

O percentil vira o elo: Ferro até 20%, Bronze 40%, Prata 60%, Ouro 75%, Platina 88%, Diamante 96%, Mestre acima disso. Cada elo
tem 4 divisões (IV a I) e o PDL é o avanço dentro da divisão. O elo sobe e desce com os seus dados recentes.
- **Promoção:** chegar pela primeira vez a uma divisão nova paga cristais; a um elo novo paga mais cristais e fichas. Cair e
  voltar não paga de novo (guarda o máximo).
- **Partida da noite:** ao registrar o sono, vitória (deitou na janela do seu elo e dormiu 7 h ou mais), empate ou derrota. A
  janela aperta com o elo (Ferro 60 min ... Mestre 5) e a vitória paga mais (10 moedas no Ferro, +6 por elo).
- **Onde ver:** brasão pequeno ao lado de "Nível N" na tela principal abre a janela "Elo geral" (aba `elo`): brasão, nome e PDL,
  frase geral ("Acima de X% da população mundial" só quando todos os indicadores são contra o mundo; com metas
  misturadas, "Nota geral X% · N contra o mundo, M contra a sua meta", chave `texto_geral`), cada indicador com barra, o que mais puxa para baixo (o de menor nota, com 2 indicadores ou mais), próxima posição (e o próximo elo, numa linha só quando coincidem) com a recompensa de promoção e a regra da noite. Dados em `painel_do_elo(hoje)`; o sono tem a janela própria
  ("Sono").
- Para somar um indicador novo, escreva uma função `_de_...` que devolva `_indicador(nome, nota, base, detalhe)` (ou None sem dados)
  e acrescente-a à lista em `indicadores()`. `dados_do_elo(hoje)` lê do disco o que elas usam.

## Comparativo com populações de referência (Estatísticas, categoria "Comparativo")

Compara o seu sono (média de 14 dias) e a sua atividade da semana com médias publicadas; não existe ranking de pessoas reais.
- **Mundo (sono):** média de 7,2 h, desvio de 1,1 h. Fonte: pesquisa em 20 países (Japão 6h18, França 7h52, média cerca de 7h15).
- **Atletas de elite:** 6,07 h medido por actigrafia (diziam dormir 7h16).
- **Militares em serviço:** 5,68 h em média (Rangers 5h24 e 4h12 em campo), de revisões sistemáticas do sono militar.
- **Atividade:** meta da OMS de 150 min por semana; 31,3% dos adultos do mundo não chegam a ela (Lancet Global Health, 2022).
  Treino moderado (intensidade 2 e 3) vale 1 min, vigoroso (4 e 5) vale 2, leve não conta.
- O percentil usa uma curva normal em volta da média (aproximação). As populações diferem em idade, rotina e método de medição.
  Os valores estão em `POPULACOES_DE_SONO`; troque se achar fontes melhores.

## Composição corporal (botão Corpo, Ctrl+M)

Registra peso, percentual de gordura e cintura (vírgula decimal vale; o do dia pode ser corrigido ou apagado) e o perfil (altura e
peso-meta). Dados em `~/.local/share/kheiron/corpo.json`.
- **Tendência:** média móvel exponencial do peso (cada pesagem puxa 10%), que alisa a oscilação de água e sal; variação em 7, 30 e 90 dias.
- **Leituras:** IMC (faixa de referência da OMS, com o aviso de que não distingue músculo de gordura), massa gorda e magra, razão
  cintura/altura (referência de 0,50) e, com meta, o tempo estimado no ritmo dos últimos 30 dias.
- **Aviso de cuidado:** se a tendência cai mais de 1% do peso por semana há 4 semanas, sugere conversar com médico ou nutricionista.
- Aparece em Estatísticas (categoria "Corpo", com o gráfico da tendência).
- **Não entra no elo geral nem paga recompensa por resultado:** premiar o número da balança empurra para restrição e culpa.
  Quem quiser pode somar como indicador em `indicadores()`, sabendo disso.

## Treino: aeróbico e força (botão Treino, Ctrl+T)

Janela com a leitura da semana à esquerda e, à direita, duas abas de registro com campos e pré-visualização próprios. Os dados
continuam em `treino.json` (sessões antigas seguem valendo).
- **Aeróbico** (corrida, caminhada, ciclismo, natação): distância, minutos, esforço de 1 a 5 e FC média opcional. Calcula o ritmo no
  formato do esporte (min/km, km/h ou min/100 m), a maior distância e o melhor ritmo (sessões de 3 km ou mais), e avisa quando
  a distância da semana passa de 10% sobre a anterior.
- **Força** (musculação, calistenia): um exercício por linha, no formato `Supino 80kg 8x3` (carga, repetições x séries) ou
  `Barra fixa 8x4` (peso do corpo). Conta **volume** (carga x repetições x séries), **séries**, **repetições**, **carga máxima**
  (a mais pesada já levantada em cada exercício), **1RM estimado** (Epley, até 12 repetições), séries por **grupo muscular** na
  semana (faixa produtiva de 10 a 20), **recordes** de 1RM com aviso na hora e a **próxima carga sugerida** (sobe 2,5 kg quando
  as repetições chegam a 10 ou mais; senão, uma repetição a mais).
- **Carga de treino** (minutos x esforço, das duas modalidades): razão entre a semana e a média de 28 dias. Acima de 1,5 avisa
  para segurar; abaixo de 0,8 avisa que ficou abaixo do seu normal. A meta de força é 2 dias por semana (OMS).
- Estatísticas, categoria "Treino": totais de cada modalidade, os 6 exercícios com mais volume e gráficos semanais de distância e volume.

## Base de exercícios

`dados/exercicios.json`: 880 exercícios do [Free Exercise DB](https://github.com/yuhonas/free-exercise-db) (domínio público, Unlicense),
reduzidos a nome (em inglês), músculo principal, equipamento, nível, categoria e músculos secundários. Sem instruções nem imagens.
- Na aba Força do Treino, a busca aceita inglês (`squat`) e português (`supino`, `agachamento`, `remada`, `barra fixa`... pelos
  sinônimos em `SINONIMOS_DE_EXERCICIO`); clicar num resultado acrescenta o nome ao treino. Alongamentos ficam fora da busca.
- O grupo muscular das séries vem da base quando o nome é igual ao de um exercício dela; senão, das palavras-chave do nome.
- Os nomes ficam em inglês porque a base é em inglês. Quem preferir pode digitar o nome em português à mão, que continua valendo.

## Modelos de treino

Nas abas Aeróbico e Força do Treino: monte o treino uma vez, dê um nome e use sempre (`modelos_de_treino.json`, em `~/.local/share/kheiron`).
- **Salvar como modelo:** guarda o que está no formulário (força: exercícios, tipo, minutos e esforço; aeróbico: tipo, distância, minutos,
  FC e esforço). Mesmo nome troca o modelo. **Apagar** tira o escolhido.
- **Carregar** (ou só escolher na lista) preenche o formulário. Na força há três modos: *como salvo*, *cargas da última vez* e
  *com progressão* (a próxima tentativa sugerida de cada exercício: +1 repetição, ou +2,5 kg quando chega a 10 repetições).
- **Repetir o último** preenche com a sessão mais recente da modalidade.
- Depois de carregar, é só ajustar o que mudou e registrar.

## Antropometria e gasto calórico real

O botão Corpo (Ctrl+M) agora tem três abas: Resultados, Medidas e Perfil.
- **Medidas:** peso (obrigatório), % de gordura medida, pescoço, ombros, tórax, braços, antebraço, cintura, abdômen, quadril, coxas,
  panturrilha e as 7 dobras cutâneas (tríceps, subescapular, peitoral, axilar, supra-ilíaca, abdominal, coxa). Vale o que você tiver;
  a medida mais recente de cada campo entra nas contas.
- **Composição:** IMC, cintura/quadril, cintura/altura e % de gordura por três métodos, usados nesta ordem de confiança: medida
  direta, dobras (Jackson-Pollock de 7 ou 3 dobras, com Siri) e fita (método da Marinha). Dá massa gorda, massa magra e FFMI.
- **Gasto inicial:** Katch-McArdle quando há massa magra, senão Mifflin-St Jeor, vezes o fator de atividade do Perfil.
- **Gasto real:** balanço de energia dos últimos 28 dias, ou seja, a média do que você comeu (da Dieta) menos o que o peso acumulou
  (inclinação da reta dos pesos x 7700 kcal/kg). Só entram dias de dieta com 800 kcal ou mais. Precisa de 5 pesagens em 10 dias ou
  mais e de 10 dias de dieta completos. A estimativa mistura a fórmula e a medida: a confiança sobe com os dias registrados
  (até 90%) e a medida passa a mandar. Resultado fora de 1000 a 6500 kcal é descartado como registro incompleto.
- **Meta calórica:** pelo objetivo (manter, perder ou ganhar, em % do peso por semana), com proteína de 2 g/kg. O déficit nunca passa
  de 25% do gasto nem fica abaixo de 1500 kcal (homem) ou 1200 kcal (mulher). Um botão aplica o alvo às metas da dieta.
- Não dá recompensa por resultado, de propósito.

## Configurações: ajustes rápidos e aparência

O botão de engrenagem (Ctrl+,) agora tem três abas.
- **Ajustes rápidos:** som ao concluir, companheiro visível, avisos de cobrança (liga e desliga o timer do systemd), meta de água
  (1 a 20 copos) e os horários de deitar, acordar e a meta de horas de sono.
- **Assinaturas:** na Constelação, as tarefas do dia são estrelas ligadas por uma linha (amarela no trecho cumprido), o XP é uma
  trilha de estrelas e o logo é o arco; no Vaso grego, a grega divide as seções e preenche a barra de XP, e o logo é o arqueiro.
  O logo aparece junto do nível (ou do nome, na web) e nos estados vazios.
- **Aparência:** nove temas: **Constelação** (noite azul, luz estelar, Space Grotesk), **Vaso grego** (preto de cerâmica,
  terracota, Cinzel), **Caderno** (o padrão: papel claro, tinta sépia, lacre, pontos de caderno e títulos em Fraunces) e os
  seis anteriores, marcados como (Legado) no fim da lista (Sépia, Grafite, Oceano, Floresta, Ameixa e Alto contraste), cor de destaque (Dourado, Âmbar, Rosa,
  Verde, Azul, Lilás), transparência da janela (55% a 100%), tamanho do texto (90% a 140%), fonte e densidade. Tudo muda na hora,
  sem reiniciar. No Caderno o app usa o tema GTK claro só para si (a variante clara do tema do sistema, se houver). Os outros temas trocam o matiz das cores da família sépia e mantêm o brilho de cada uma, então o contraste se preserva;
  raridades, vida e erro não mudam de cor. Os desenhos feitos à mão (radar, mapa, companheiro) continuam sépia.
  No Caderno, a tela principal fala a língua do papel: as barras de vida e de XP são desenhadas a caneta (vida em hachura
  vermelha com divisões em quartos; XP a tinta sépia com marcas de régua a cada 10% e a do meio maior; contorno a tinta,
  levemente irregular), os ícones saem a tinta com o miolo em tinta clarinha e o lacre fica só nos de destaque (prioridade,
  coração, chefe, relíquias e os itens do equipamento). Moeda, cristal e chama têm desenho próprio de carimbo em
  `icones/caderno/` (gerado por `icones/gerar.py`, como os outros). Trocar de tema redesenha na hora os ícones já na tela.
- **Ajuda:** as regras do jogo e os atalhos, como antes.
- **Debug:** aparece só com o *Modo debug* ligado (Ajustes rápidos, grupo Desenvolvimento). Tem um botão para cada janela e balão
  do app, e para testar notificação, sons, o efeito de ganho e o recado. Planejamento e Balanço abrem em prévia: não gravam nada.
- **Programas:** atalhos para abrir o Anki e outros aplicativos (ou endereços http/https/file) direto do Kheiron. Cada atalho é um
  nome e um comando (`anki`, `firefox https://exemplo.com`); o app lista os programas conhecidos que estão instalados para você
  adicionar com um clique. O botão Programas do topo do dia abre uma janela com os ícones deles (o do `.desktop` do
  programa, ou do tema de ícones); clicar abre em processo separado. Uma tarefa que cita o nome de um atalho ("revisar Anki")
  ganha um botão com o ícone dele na lista do dia. Ficam em `programas.json`.
  Na aba Estudo, cada frente pode ser ligada a um atalho, e o balão do ciclo ganha o botão "Abrir …".
- **Estudo:** as frentes do ciclo de estudo. Cada uma tem nome, blocos por ciclo, pausa (some da conta sem ser apagada) e ordem;
  dá para adicionar, apagar e recomeçar a contagem hoje (mantendo ou somando o número do ciclo). A contagem ignora caixa e acento
  ("calculo ii: lista 3" conta para "Cálculo II"). Fica em `estudo.json`; o balão do ciclo na tela inicial tem atalho para cá.
- **Registro:** caderno de impressões sobre o app e melhorias que você quer fazer nele. Escolha o tipo, escreva e marque como feito
  depois; as abertas ficam em cima. Fica em `~/.local/share/kheiron/registro.json`.

Fica em `~/.local/share/kheiron/config.json`. O tema Sépia com tudo no padrão gera exatamente o CSS original; o Caderno é derivado dele cor a cor.

## Modo sem travas (desligado por padrão)

Em Configurações, Ajustes rápidos. Retira o teto de 30 invocações por dia e liga duas encenações de pressão psicológica:
o "quase" falso na revelação da Gacha (um clarão de raridade maior antes de uma carta comum, e "Quase! Faltou pouco para Azul") e os
avisos de perda (sequência em risco depois das 18h, "salvou a sequência por pouco" depois das 21h). Cada recurso liga e desliga sozinho.

**Os riscos, sem enfeite:**
- O "quase" é o truque das caça-níqueis. Em laboratório, perder por pouco ativa os mesmos circuitos cerebrais de ganhar e aumenta a
  vontade de continuar, mesmo sendo desagradável
  ([Clark et al., 2009, Neuron](https://pmc.ncbi.nlm.nih.gov/articles/PMC2658737)). Aqui ele é teatro: a peça já foi sorteada.
- Sem teto, nada interrompe a sessão. Recompensa em momentos imprevisíveis é o padrão que mais faz o comportamento persistir.
- TDAH está associado a mais risco de uso problemático de jogos.
- O dano concreto é o jogo passar a mandar na rotina: tarefa só para ter ficha, sono e treino sacrificados.
- Aviso de perda faz agir por medo, não por querer, e corrói a motivação própria.
- Desligar é um clique, mas o hábito criado não desliga junto.

**Como funciona a trava do próprio modo:** ligar exige marcar que leu os riscos e escrever a frase `EU ASSUMO O RISCO`. Enquanto ligado
há uma faixa vermelha na tela principal, o contador de invocações e o gasto na Gacha ficam à vista, e a lista de sinais de alerta
aparece na tela de desligar.

**O que o modo não faz:** não existe dinheiro real no app, as chances da Gacha continuam as publicadas e o sorteio não é alterado
(há teste que prova que a mesma semente dá as mesmas peças com o modo ligado ou desligado). Só muda a apresentação e o limite.

## Página web (`kheiron --web`)

Servidor embutido (só biblioteca padrão do Python) com uma página de uma tela só, feita para o PC e para o celular. Quase tudo que o
app faz está lá, em seis áreas (a barra de cima; no celular, o botão Menu):

- **Hoje:** o dia (concluir, editar, prioridade, dificuldade, migrar, cancelar, apagar, foco de 5 min, pendências, próximos 14 dias,
  atividade do dia, sugestões de tarefas, evento rápido), Planejar (planejamento da manhã), Balanço (20h) e Semana. Calendário com selos.
- **Jogo:** Ficha (radar, bênção, chefe), Skills (as 32, com árvore de talentos), Equipamento, Expedição (mapa, baús, habilidades),
  Conquistas, Companheiros e Números (estatísticas e gráficos).
- **Loja:** Gacha, Mercador, Recompensas e Passe/missões. Só moeda do jogo.
- **Corpo:** Treino (aeróbico e força, modelos), Sono, Dieta (TACO) e Medidas.
- **Pessoas:** pessoas (corações, contatos, presentes, aniversários) e Hábitos.
- **Ajustes:** Geral, Aparência (os nove temas, Caderno por padrão), Estudo (ciclo), Programas (só abre os que já existem), Registro, Ajuda e Sistema.

Fica de fora, de propósito: o **Modo sem travas** e o Debug (só no app), e criar ou editar atalhos de Programas (seria rodar comando
no PC por link). Cadastro de pessoa nova a partir de um evento e a mochila da Ficha também ficaram só no app.

- **Visual:** a página abre no tema Caderno quando nada foi escolhido; as fontes Fraunces e Inter vêm de `web/fontes/` (OFL), sem depender da internet.
- **Instalar no celular:** abra o link no navegador e use "Adicionar à tela inicial" (há manifesto e ícone).
- **Opções:** `--host` (padrão `127.0.0.1`; `tailscale` usa o IP do Tailscale; `0.0.0.0` abre para a rede toda e avisa) e `--porta` (8765).
- **Acesso:** todo pedido exige o token de `~/.local/share/kheiron/web_token`, pelo cookie `kheiron` (SameSite=Strict, HttpOnly) ou pelo
  cabeçalho `X-Token`. O tráfego é HTTP puro; a cifra vem do Tailscale. Para trocar o token, apague o arquivo e reinicie.
- **Escrita:** o servidor lê e grava os mesmos arquivos do app a cada pedido, uma rota por vez. O app aberto percebe a gravação das
  tarefas em até 3 s e recarrega.
- **Código:** cada área tem `web/rotas/<area>.py`, `web/views/<area>.js` e `web/css/<area>.css`; o casco é `web/app.js`. O contrato
  para mexer está em `web/CONTRATO.md`. Para ver uma tela sem tocar nos seus dados:
  `python3 testes/web_visual.py --rota '#/corpo/treino' --semear --saida /tmp/x.png`. Testes: `python3 -m unittest discover -s testes -p '*_test.py'`.
