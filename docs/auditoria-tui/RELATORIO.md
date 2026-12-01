# Auditoria da TUI do J.A.R.V.I.S — Design + Acessibilidade

> **Data:** 01/12/2026 · **Branch:** `DEV` (`a22257e`) · **Escopo:** `frontend/` inteiro (app, widgets, 12 telas, `jarvis.tcss`)
> **Método:**
> - leitura do código;
> - **renderização real** das telas com o Textual (`run_test` → SVG → PNG via Edge) em três tamanhos: **120×36** (uso normal), **80×24** (terminal padrão) e **60×18** (equivale a zoom de 200 %);
> - contraste calculado pela fórmula WCAG 2.1 a partir das variáveis `$j-*`;
> - testes de teclado com o Pilot do Textual.
>
> **Limitações:**
> - As capturas foram feitas sem serviços (sem Ollama, Obsidian, telemetria nem microfone). Os estados "vazios" mostrados são exatamente o que o usuário vê quando um deles está fora.
> - **Não houve teste com leitor de tela real** (NVDA/Narrador). A seção de leitor de tela é uma análise do texto que o terminal expõe.

---

## Notas

| Avaliação | Nota |
|---|---:|
| Design (usabilidade, hierarquia, consistência, estética) | **72 / 100** |
| Acessibilidade (WCAG 2.1 AA adaptada a terminal) | **48 / 100** |
| **Combinada** (design 60 % + acessibilidade 40 %) | **≈ 62 / 100** |

**Resumo:**
- A identidade visual é forte e coerente: retrô 16-bit, paleta azul/ciano bem controlada e estados de modo (Chat / Copilot / Crítico) que se leem de longe.
- A engenharia de UI é exemplar: cores só como variáveis e pixel-art como lógica pura e testada.
- O que derruba a nota:
  - **a interface não reflui**: a 80×24 já quebra e a 60×18 o `/config` fica inutilizável;
  - **itens "desligados" e vazios usam cores quase invisíveis** (contraste de 1,2:1);
  - **Shift+Tab dentro do diálogo de ação crítica troca o modo da tela de trás e liga a voz** (confirmado em teste);
  - **erros só aparecem em toasts de cerca de 5 s**;
  - a paleta Ctrl+K, que é a porta de entrada do app, tem a leitura quebrada.

---

# Parte 1 — Avaliação de design

### Nota detalhada

| Dimensão | Peso | Nota | Pontos |
|---|---:|---:|---:|
| Identidade visual e estética | 15 | 9,0 | 13,5 |
| Hierarquia visual | 15 | 7,0 | 10,5 |
| Usabilidade e fluxos | 20 | 7,0 | 14,0 |
| Consistência | 10 | 7,0 | 7,0 |
| Responsividade (terminais pequenos) | 10 | 4,5 | 4,5 |
| Acessibilidade (visão rápida; detalhe na Parte 2) | 15 | 5,5 | 8,25 |
| Feedback e estados vazios | 10 | 5,5 | 5,5 |
| Engenharia de UI (tokens, testes, regras) | 5 | 9,5 | 4,75 |
| **Total** | **100** | | **≈ 72** |

## 1. Primeira impressão (2 segundos)

![Chat](img/02_chat_resposta_120x36.png)

- **O olho vai primeiro** para a barra azul do topo (marca + selo `CHAT`) e depois para o input com borda dupla ciano. É a ordem certa: o modo atual e o lugar de digitar são o que mais importa.
- **Reação:** parece um "terminal de HUD", o que combina com a proposta JARVIS. É escuro, calmo e sem ruído.
- **O propósito fica claro:** o placeholder `Fale com o JARVIS… (Ctrl+K menu)` já ensina o atalho principal.
- **Ponto fraco:** o filete esquerdo do log (`border-left: outer`) aparece **tracejado**. Parece um defeito de renderização, não um detalhe de design.

## 2. Usabilidade

| # | Achado | Severidade | Recomendação |
|---|---|---|---|
| U1 | **A paleta Ctrl+K quebra a descrição para a coluna 0.** Fica difícil ver onde começa cada comando, e a paleta é o único mapa de comandos (não existe `/help`). | 🔴 Crítico | Colunas de largura fixa com `…` (`no_wrap`) e a descrição completa numa linha de detalhe para o item destacado. |
| U2 | **A dica `↑↓ navega · Enter executa · Esc fecha` some** porque a lista estoura o `max-height: 80%`. | 🟡 Moderado | `#palette-hint { dock: bottom; }` e lista com `max-height: 1fr`. |
| U3 | **A palavra `comandos` se repete em toda linha** e empurra a descrição (é a causa do U1). | 🟡 Moderado | Agrupar por categoria com um cabeçalho. |
| U4 | **Sair e Limpar não aparecem em lugar nenhum.** `Esc` e `Ctrl+L` estão com `show=False`. | 🟡 Moderado | Mostrar `esc Sair` quando o input estiver vazio e sem stream, e incluir as duas ações na paleta. |
| U5 | **No ConfirmScreen, o botão destrutivo é o mais chamativo** (`▶ s · Encerrar`, vermelho cheio), enquanto o foco padrão está no `Manter`. | 🟡 Moderado | Passar o `▶` e um realce forte para o botão seguro que está com foco. |
| U6 | **No `/config`, o rodapé não mostra `↑↓`/`←→` enquanto o foco está no menu.** | 🟢 Menor | Dica fixa no `#cfg-head`. |
| U7 | **Save slots:** a busca fica colada no rodapé e, com poucas sessões, a tela fica 90 % vazia. | 🟢 Menor | Busca no topo e uma mensagem de estado raso. |
| U8 | **`/skills`:** só 8 dos 30 cartuchos cabem em 120×36, e não há busca. | 🟢 Menor | Busca com `/` e modo compacto. |

## 3. Hierarquia visual

- **O que chama o olho:** topo → input → cabeçalhos `você ›` / `jarvis ›`. ✅
- ✅ Os papéis se distinguem por cor **e** por texto, e os blocos de código se destacam bem.
- ⚠️ `[  OK  ] Sistemas online.`: o padding do `code_inline` separa os colchetes do texto.
- ⚠️ **`/status`:** a orb decorativa (8 linhas) ganha da informação útil. Saúde e perímetro ficam no fim e somem em 80×24.
- ⚠️ **`/config`:** o menu tem borda dupla ciano mesmo sem foco, então parece haver duas áreas "ativas". O topo também repete a seção (`VOZ` duas vezes).

## 4. Consistência

| Elemento | Problema | Recomendação |
|---|---|---|
| Campos de busca | Existem 4 estilos e 3 posições diferentes (`/vault`, save slots, `/log`, paleta). | Criar um componente único `SearchBar`, sempre no topo do corpo. |
| Bordas | `round`, `double`, `outer`, `tall` e `dashed` são usados sem regra. | `round` = contêiner; `double` = só o elemento com foco; `outer` = filete de modo. |
| Menu do `/config` | `↻`, `⇄` e `⚙` têm largura diferente, e os nomes desalinham 1 coluna. | Reservar 2 colunas fixas para o ícone. |
| Plural | Aparece "**1 sessões**" (`save_slots.py:157`). | Tratar singular e plural. |
| Cartuchos | A categoria se repete dentro da própria seção. | Trocar por "Chat + Copilot" / "só voz". |
| Idioma | As categorias aparecem em inglês numa interface em pt-BR. | Usar rótulos de exibição em pt-BR. |
| Selos de estado | Há 4 jeitos de dizer "ligado". | Usar um selo único `● ON` / `○ OFF`. |

## 5. Responsividade, feedback e estados vazios

| Tela | Problema |
|---|---|
| `/skills` (80×24) | Os nomes saem cortados (`AUDIO_CONTR`), categoria e estado colidem (`automatiOFF`) e o rodapé perde o `Voltar`. |
| `/status` (80×24) | Saúde, perímetro e limiar somem. |
| `/config` (80×24) | O texto de ajuda é cortado no meio da palavra, sem `…`. |
| `/vault` vazio | A árvore fica em branco e o topo mostra `0 itens na raiz`, sem explicar que o Obsidian está fora. |
| `/status` vazio | Os medidores mostram `0%`, sem distinguir zero de verdade de "sem dado". |
| `/log` | Linhas longas quebram para baixo da hora; a coluna do módulo é larga demais; a timeline vazia ocupa 5 linhas. |
| Copilot | O estado, a frase e o VU ficam **alinhados à esquerda do grupo**, não centralizados sob a orb ([captura](img/12_copilot_120x36.png)). O `align` centraliza o grupo e os rótulos usam `width: auto`. |

## 6. O que funciona bem

- **Identidade forte e coesa:** orb pixel-art, cartuchos, CRT ao sair e scanline no boot. Dá personalidade sem cair no kitsch.
- **Estados de modo visíveis à distância:** azul no Chat, ciano no Copilot e vermelho no crítico, mudando topo, filete, input e espectro juntos.
- **Variáveis de cor de verdade:** 100 % das cores ficam em `$j-*`, então as correções deste relatório são baratas.
- **Topo e linha de status repetidos em todas as telas cheias** (`JarvisScreen`), o que deixa a navegação previsível.
- **Confirmação crítica com prazo visível** e o padrão seguro já selecionado.
- **Animação com propósito:** só a orb anima, e só quando o JARVIS está pensando ou respondendo.
- **Lógica pura e testável** em `orb.py`, `sprites.py` e `commands.py`. Foi assim que esta auditoria conseguiu renderizar tudo.

---

# Parte 2 — Auditoria de acessibilidade (WCAG 2.1 AA)

**Padrão:** WCAG 2.1 AA, adaptado a app de terminal · **Data:** 01/12/2026

Alguns critérios web não se aplicam diretamente a um terminal:
- **2.5.5** (tamanho de alvo de toque);
- **1.1.1** (texto alternativo de imagem). A pixel-art foi avaliada como "conteúdo não textual" e passa quando há texto ao lado.

Num terminal, o leitor de tela lê o **buffer de texto** do Windows Terminal (via UIA), não uma árvore de acessibilidade. O Textual não expõe papéis nem nomes de componentes.

### Resumo

**Achados:** 17 · **Críticos:** 4 · **Maiores:** 7 · **Menores:** 6

### Nota de acessibilidade

| Princípio | Peso | Nota | Pontos |
|---|---:|---:|---:|
| Perceptível (contraste, cor, reflow) | 35 | 4,0 | 14,0 |
| Operável (teclado, foco, tempo) | 35 | 5,0 | 17,5 |
| Compreensível (erros, rótulos, previsibilidade) | 20 | 5,0 | 10,0 |
| Robusto (leitor de tela, temas) | 10 | 6,5 | 6,5 |
| **Total** | **100** | | **48** |

## Perceptível

| # | Achado | Critério WCAG | Severidade | Recomendação |
|---|---|---|---|---|
| A1 | Texto de itens "desligados" em `$j-line`: contraste de **1,29:1** no fundo e **1,20:1** no painel. Afeta o cartucho OFF (aba, ponto e contatos), o resumo OFF do `/config`, o botão "usar no chat" desabilitado e a barra vazia dos save slots (`jarvis.tcss:430-432, 590, 553, 518`). Com tudo desligado, o `/skills` vira um conjunto de silhuetas. | 1.4.3 Contraste | 🔴 Crítico | Criar o token `$j-disabled` (≈ `#6b7a93`, ≥ 4,5:1) para texto. `$j-line` fica só para bordas. |
| A2 | O LED da integração desligada (`$j-orb-ring-dim`) tem **1,55:1** (`jarvis.tcss:651`). | 1.4.11 Contraste não textual | 🔴 Crítico | Criar `$j-disabled-ui` (≈ `#4a5872`, ≥ 3:1) para ícones e LEDs. |
| A8 | **Estado comunicado só por cor:** filtro ativo do `/log` (`log.py:217`), nível MODERADA/ALTA do medidor, que só muda a cor do valor (`status.py:178`), melhor resultado do vault (`jarvis.tcss:566`) e cor da categoria nos cartuchos. | 1.4.1 Uso de cor | 🟡 Maior | Acrescentar texto ou forma: `▸ INFO` no filtro e o nome dele no topo, `MODERADA`/`ALTA` ao lado do valor, `★` no melhor resultado. |
| A9 | **Reflow:** em 80×24 surgem cortes e colisões. Em **60×18 (zoom de 200 %)**, o `/config` fica inutilizável: a fala do JARVIS sai uma letra por linha e as opções somem. O diálogo crítico perde o topo e o título (ver capturas abaixo). | 1.4.10 Refluxo | 🟡 Maior | Breakpoints por largura (`-narrow` < 100 col, `-tiny` < 70) e `ellipsis` em rótulos de largura fixa. |
| A15 | No `/log`, `INFO` em ciano negrito pesa o mesmo que `ERROR`. O que é grave não se destaca. | 1.4.1 (ênfase) | 🟢 Menor | `INFO` em `$j-text-soft`; cor forte só em `WARN` e `ERROR`. |

| `/config` a 200 % | Diálogo crítico a 200 % |
|---|---|
| ![config 60x18](img/07_config_60x18.png) | ![confirm 60x18](img/11_confirm_60x18.png) |

## Operável

| # | Achado | Critério WCAG | Severidade | Recomendação |
|---|---|---|---|---|
| A3 | **Shift+Tab dentro de modal troca o modo da tela de trás.** O binding global `shift+tab` → `toggle_mode` tem `priority=True` (`app.py:134`), e `check_action` (`app.py:504-510`) só o bloqueia em `JarvisScreen`/`UpdateScreen`. **Confirmado no Pilot:** com o ConfirmScreen aberto, Shift+Tab mudou `app.mode` de `chat` para `copilot` (o que **liga a voz**) e o foco não andou para trás. Em telas cheias como o `/config`, o foco reverso funciona. | 2.1.1 Teclado · 2.4.3 Ordem do foco · 3.2.1 Previsível | 🔴 Crítico | Negar `toggle_mode` quando `app.screen` for um `ModalScreen`, para o Textual voltar ao `focus_previous`. |
| A4 | **Os resultados do `/vault` só abrem com o mouse.** `ScoreList` não é focável e só reage a clique (`vault.py:47, 85-87`). Pelo teclado, só abre o 1º resultado, de forma automática (`vault.py:215`). | 2.1.1 Teclado | 🔴 Crítico | Tornar o `ScoreList` focável, com ↑↓ e Enter e foco visível. |
| A5 | **O ConfirmScreen expira em 30 s** e não dá para estender nem pausar (`widgets.py:28, 487-491`). O padrão "não" é seguro, mas quem lê ou digita devagar perde a decisão. | 2.2.1 Tempo ajustável | 🟡 Maior | Tecla `+` adiciona 30 s (até 2 vezes), anunciada na dica. |
| A11 | **O `/config` assume o Tab.** O ciclo é próprio e só anda para frente (menu → opções → notícias → salvar); em INTEGRAÇÕES ele só alterna entre duas áreas (`settings.py:95, 392-415`). | 2.4.3 Ordem do foco | 🟡 Maior | Tab e Shift+Tab nos dois sentidos, incluindo os cards de integração. |
| A7 | **O Copilot é só por voz:** o input e o log ficam escondidos (`app.py:489, 493`), e as entradas da paleta que preenchem o input exigem o modo Chat (`app.py:611`). Quem não pode falar, ou está em ambiente ruidoso, não consegue usar o modo. | 2.1.1 (modalidade de entrada) | 🟡 Maior | Tecla `i` mostra o input por um turno dentro do Copilot. |
| A16 | **O `/status` não tem nada focável** (só `Esc` e `p`). Não é possível navegar pela lista de processos. | 2.4.7 Foco visível | 🟢 Menor | Tornar a lista de processos focável (o que também prepara a ação "encerrar"). |
| A12 | **Não há preferência de "reduzir movimento".** O texto do JARVIS digita a 8 fps, os cards do `/config` entram um a um, o selo pisca, o CRT anima ao sair e a orb anima enquanto pensa (`settings_rows.py:108-111`, `settings.py:43`, `shutdown.py:16-17`). | 2.3.3 (AAA) · 2.2.2 Pausar | 🟢 Menor | Pref `reduce_motion` que desliga todos esses efeitos. |

## Compreensível

| # | Achado | Critério WCAG | Severidade | Recomendação |
|---|---|---|---|---|
| A6 | **Erros e mensagens de uso só aparecem em toast** de cerca de 5 s: são ~30 `notify(..., severity="warning"/"error")` sem `timeout`, em `app.py` (linhas 674–1521). Nada fica no `/log` nem no chat, e no Copilot nem o log está visível. | 3.3.1 Identificação de erro · 4.1.3 Mensagens de status · 2.2.1 | 🟡 Maior | Helper `app.warn()`: toast de 10 s **e** `log.warning`, para a mensagem aparecer no `/log`. |
| A10 | **Inputs só com placeholder, sem rótulo visível:** `#prompt` (`app.py:213`), `#palette-filter` (`palette.py:51`) e `#log-search` (`log.py:159`). O placeholder some assim que se digita. | 3.3.2 Rótulos | 🟡 Maior | Rótulo fixo (`você ›`, `busca ›`) com o componente `SearchBar`. |
| A17 | **O UpdateScreen ignora teclas nos primeiros 0,5 s** (`update.py:32, 66`). É de propósito, para evitar instalar sem querer. | 3.2.1 | 🟢 Menor | Manter, mas mostrar "aguarde…" nesse meio segundo. |

## Robusto / leitor de tela

| # | Achado | Critério WCAG | Severidade | Recomendação |
|---|---|---|---|---|
| A13 | O estado `O U V I N D O` é escrito letra a letra (`widgets.py:379-380`), e o leitor soletra. A pixel-art em meio-bloco (orb, alerta, rosto do `/config`) vira sequências de `▀▄█`, e as bordas viram "caixa de desenho" lidas em voz alta. | 1.3.1 Informação e relações | 🟢 Menor | Estado em texto normal (o espaçamento visual pode vir de `padding`) e opção de esconder sprites no modo de movimento reduzido. |
| A14 | **Não há tema de alto contraste nem tratamento de `NO_COLOR`** (sem `NO_COLOR` o Textual pinta tudo em cinza; só existe um comentário em `core/health.py:18`). | 1.4.3 (robustez) | 🟢 Menor | Pref `high_contrast` (classe `-hc`) e `NO_COLOR` aplicando automaticamente o `-hc` monocromático. |

### Contraste de cor

| Elemento | Frente | Fundo | Razão | Mínimo | Passa? |
|---|---|---|---:|---:|---|
| Texto principal | `#c9d6ea` | `#05080f` | 13,63 | 4,5 | ✅ |
| Destaque neon | `#00e5ff` | `#05080f` | 13,03 | 4,5 | ✅ |
| Texto secundário (muted) | `#8593ab` | `#05080f` | 6,45 | 4,5 | ✅ |
| Muted no painel | `#8593ab` | `#0b1220` | 6,03 | 4,5 | ✅ |
| Cabeçalho `você ›` | `#6aa8ff` | `#05080f` | 8,26 | 4,5 | ✅ |
| Topo (Chat) | `#ffffff` | `#1e6fd9` | 4,85 | 4,5 | ✅ (justo) |
| Topo (Copilot) | `#001018` | `#00e5ff` | 12,56 | 4,5 | ✅ |
| Botão Encerrar | `#ffffff` | `#c81e1e` | 5,74 | 4,5 | ✅ |
| Erro no painel | `#ff6b6b` | `#0b1220` | 6,75 | 4,5 | ✅ |
| Selo ● ON | `#86efac` | `#0f3d24` | 8,73 | 4,5 | ✅ |
| Selo ○ OFF | `#8593ab` | `#1a2436` | 5,01 | 4,5 | ✅ |
| Contatos do cartucho | `#8a6a1f` | `#0b1220` | 3,71 | 3,0 (UI) | ✅ só como UI |
| Barra dos save slots | `#1e6fd9` | `#05080f` | 4,13 | 3,0 (UI) | ✅ |
| **Texto OFF / desabilitado** | `#1a2436` | `#05080f` | **1,29** | 4,5 | ❌ |
| **Texto OFF no painel** | `#1a2436` | `#0b1220` | **1,20** | 4,5 | ❌ |
| **LED de integração off** | `#22324a` | `#05080f` | **1,55** | 3,0 | ❌ |

### Navegação por teclado

| Tela | Foco inicial | Tab | Enter/Espaço | Esc | Setas |
|---|---|---|---|---|---|
| Chat | `#prompt` | ⚠️ Shift+Tab troca o modo (é o atalho de modo) | envia | interrompe ou sai (CRT) | ↑ edita a última mensagem |
| Paleta Ctrl+K | filtro | ✅ até a lista; ❌ Shift+Tab troca o modo de trás | executa | fecha | ↑↓ |
| ConfirmScreen | `Manter` (seguro) ✅ | ✅ entre os botões; ❌ **Shift+Tab muda o modo de trás e liga a voz** | aciona | = não | — |
| `/status` | — (nada focável) | ❌ | — | volta | — (`p` pausa) |
| `/skills` | 1º cartucho | ✅ | liga/desliga | volta | ✅ grade (±1 / ±4) |
| `/log` | 1º filtro | ✅ | ativa o filtro | volta | rolagem; `f` filtro, `/` busca |
| `/vault` | busca | ✅ busca → árvore → botão | abre a nota | volta | ❌ **resultados só com o mouse** |
| `/config` | menu | ⚠️ ciclo próprio, só para frente | — | volta | ↑↓ escolhe, ←→ ajusta |
| Save slots | sessão atual | ✅ | carrega | volta | ✅ grade (±1 / ±2) |
| Boot / Atualização / Saída | — | — | Enter instala (atualização) | pula / adia / sai já | — |

**Armadilhas de foco:** nenhuma. Todas as telas fecham com Esc.

### Leitor de tela (análise do texto exposto)

| Elemento | Como é anunciado | Problema |
|---|---|---|
| Topo | "J.A.R.V.I.S CHAT como somo dois…" | Ok. O modo é anunciado como texto. |
| Mensagens | "você › 10:49 …" / "jarvis › …" | Ok. O papel é dito em texto. |
| Bloco de código | linhas de borda (`┌─ python`) e depois o código | Ruído das bordas antes do conteúdo. |
| Estado da voz | "O, U, V, I, N, D, O" | Soletrado (A13). |
| Orb / sprites | sequência de `▀▄█` | Ruído; não tem significado em texto. |
| Toast de erro | depende do leitor perceber a mudança na tela | Some em 5 s e não fica em nenhum histórico (A6). |
| Diálogo crítico | título, pergunta, "Expira em N s…" | Ok, mas a contagem que muda a cada segundo gera anúncios repetidos. |
| Linha de status | telemetria `▰▱` + atalhos | As barras de bloco viram ruído; os números ao lado ajudam. |

---

# Parte 3 — Plano de correção (em ordem de prioridade)

Ordem pensada por **risco e bloqueio primeiro**, depois **percepção**, **layout** e **polimento**. Cada fase cabe num PR próprio, seguindo o fluxo do projeto: testes, `CHANGES.md`, commit em pt-BR e revisão.

### Status das correções (atualizado em 01/12/2026)

| Fase | Status | PR |
|---|---|---|
| P0 — bloqueios e segurança | ✅ feita | #89 (mergeado) |
| P1 — percepção e erros | ✅ feita | #90 (mergeado) |
| P2 — refluxo e layout | ✅ feita | #91 (mergeado) |
| P3 — preferências e polimento | ✅ feita (na `DEV`) | — |

**Diferenças em relação ao plano:**
- **Rótulos dos campos (8):** saíram no título da borda (`você ›`, `busca ›`), não num componente `SearchBar`.
- **`esc Sair` no rodapé (U4):** não entrou, porque a regra do projeto é não ter "Sair" no rodapé. O `/quit` da paleta já mostra "(Esc)".
- **Bordas por regra (18):** ficaram como estão.
- **Pendente:** o teste com leitor de tela real (NVDA/Narrador) continua manual.

### P0 — Bloqueios e segurança · ~1–2 dias

| # | Correção | Resolve | Arquivos | Teste |
|---|---|---|---|---|
| 1 | Negar `toggle_mode` quando `app.screen` for um `ModalScreen` (o Shift+Tab volta a ser foco reverso) | A3 | `frontend/app.py` (`check_action`) | Pilot: Shift+Tab no ConfirmScreen e na paleta não muda `app.mode` e move o foco |
| 2 | Tokens `$j-disabled` (texto, ≥ 4,5:1) e `$j-disabled-ui` (ícone/LED, ≥ 3:1); `$j-line` só para bordas | A1, A2 | `frontend/jarvis.tcss` | Recalcular o contraste dos tokens; renderizar `/skills` com tudo OFF |
| 3 | Paleta: colunas fixas com `…`, cabeçalho por categoria e dica fixa no rodapé | U1–U3 | `frontend/commands.py` (`entry_prompt`), `screens/palette.py`, `jarvis.tcss` | `test_tui_commands.py` (larguras/truncamento) e captura 120×36 e 80×24 |
| 4 | `ScoreList` focável (↑↓ e Enter) com foco visível | A4 | `frontend/screens/vault.py` | Pilot: abrir o 2º resultado só pelo teclado |

### P1 — Percepção e erros · ~2–3 dias

| # | Correção | Resolve | Arquivos |
|---|---|---|---|
| 5 | Helper `app.warn()`/`app.error()`: toast de 10 s **e** `log.warning` (aparece no `/log`); trocar os ~30 `notify` | A6 | `frontend/app.py`, `screens/*.py` |
| 6 | ConfirmScreen: tecla `+` dá mais 30 s (até 2 vezes); `▶` e realce forte no botão seguro com foco; Encerrar sem seta | A5, U5 | `frontend/widgets.py`, `jarvis.tcss` |
| 7 | Cor nunca sozinha: `▸` no filtro ativo e o nome dele no topo; `MODERADA`/`ALTA` no medidor; `★` no melhor resultado; `INFO` neutro | A8, A15 | `screens/log.py`, `screens/status.py`, `screens/vault.py`, `jarvis.tcss` |
| 8 | Componente `SearchBar` (rótulo fixo + input) usado na paleta, no `/log`, no `/vault` e nos save slots; rótulo `você ›` no prompt | A10, consistência da busca | `frontend/widgets.py`, telas de busca |
| 9 | Fallback de texto no Copilot: tecla `i` mostra o input por um turno | A7 | `frontend/app.py` |

### P2 — Reflow e layout · ~3–4 dias

| # | Correção | Resolve | Arquivos |
|---|---|---|---|
| 10 | Breakpoints no `on_resize` (`-narrow` < 100 col, `-tiny` < 70): `/skills` em grade de 2 ou lista, `/status` sem orb e com saúde no topo, `/config` com menu recolhido em linha, ConfirmScreen sem sprite, rodapé com rótulos curtos | A9, design §5 | `screens/base.py`, `app.py`, `jarvis.tcss` |
| 11 | `text-overflow: ellipsis` + `text-wrap: nowrap` em todos os rótulos de largura fixa | A9 | `jarvis.tcss` |
| 12 | Bugs visuais: centralizar o Copilot, recuo deslizante no `/log` + coluna do módulo ≤ 18, "1 sessão", ícones do menu do `/config` com largura fixa, padding do `[ OK ]` | design §2, §4, §5 | `jarvis.tcss`, `screens/log.py`, `screens/save_slots.py`, `screens/settings*.py` |
| 13 | Tab e Shift+Tab nos dois sentidos no `/config`, incluindo os cards de integração | A11 | `screens/settings.py` |
| 14 | Estados vazios com causa: `/vault` diz que o Obsidian está fora; `/status` mostra "coletando…"; timeline do `/log` em 1 linha; `esc Sair` contextual | design §5, U4 | `screens/vault.py`, `screens/status.py`, `screens/log.py`, `app.py` |

### P3 — Polimento e preferências · ~2–3 dias

| # | Correção | Resolve | Arquivos |
|---|---|---|---|
| 15 | Pref `reduce_motion`: desliga a digitação, a revelação dos cards, o flash e o CRT, e deixa a orb parada | A12 | `backend/services/user_prefs.py`, `screens/settings*.py`, `widgets.py`, `screens/shutdown.py` |
| 16 | Pref `high_contrast` (classe `-hc`, tokens alternativos) e `NO_COLOR` aplicando o `-hc` automaticamente | A14 | `user_prefs.py`, `app.py`, `jarvis.tcss` |
| 17 | Estado da voz em texto normal ("Ouvindo"); sprites escondidos no `reduce_motion`; contagem do ConfirmScreen atualizada a cada 5 s | A13 | `widgets.py` |
| 18 | Consistência: selo único `● ON`/`○ OFF`, categorias em pt-BR, bordas por regra, foco do `/status` na lista de processos | design §4, A16 | `jarvis.tcss`, `screens/skills.py`, `screens/status.py` |
| 19 | Mostrar "aguarde…" nos 0,5 s em que o UpdateScreen ignora teclas | A17 | `screens/update.py` |

### Notas esperadas

| Depois de | Design | Acessibilidade | Combinada |
|---|---:|---:|---:|
| Hoje | 72 | 48 | 62 |
| P0 | 75 | 60 | 69 |
| P0 + P1 | 80 | 72 | 77 |
| P0 + P1 + P2 | 86 | 82 | 84 |
| Tudo (P0–P3) | 88 | 88 | 88 |

### Como verificar cada fase

- `cd backend && python -m pytest tests -q -n auto` e `ruff check .` em `backend/` **e** em `frontend/`.
- Novos testes Pilot: Shift+Tab em modal, `ScoreList` por teclado, `+` no ConfirmScreen, aviso aparecendo no `/log`, classes `-narrow`/`-tiny` no resize.
- Renderizar de novo as capturas em 120×36, 80×24 e 60×18 (o script desta auditoria) e recalcular o contraste dos tokens.
- **Manual (obrigatório antes de fechar a P3):** Narrador ou NVDA no Windows Terminal lendo o chat, o `/config` e o ConfirmScreen.

---

### Anexo — capturas

| | |
|---|---|
| ![status](img/04_status_120x36.png) | ![status 80](img/04_status_80x24.png) |
| ![skills](img/05_skills_120x36.png) | ![skills 80](img/05_skills_80x24.png) |
| ![config](img/07_config_120x36.png) | ![config 80](img/07_config_80x24.png) |
| ![paleta](img/09_paleta_120x36.png) | ![vault](img/08_vault_120x36.png) |
| ![log](img/06_log_120x36.png) | ![slots](img/10_sessoes_120x36.png) |
| ![confirm](img/11_confirm_120x36.png) | ![copilot](img/12_copilot_120x36.png) |
| ![chat 60](img/02_chat_resposta_60x18.png) | ![skills 60](img/05_skills_60x18.png) |
