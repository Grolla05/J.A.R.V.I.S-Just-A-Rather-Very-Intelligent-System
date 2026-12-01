# CHANGES.md

Registro das mudanças aplicadas no J.A.R.V.I.S.

## Acessibilidade da TUI — fase P3 da auditoria

**Data:** 2026-12-01
**Escopo:** Fase **P3** (preferências, leitor de tela e padronização), a última do plano em `docs/auditoria-tui/RELATORIO.md`, depois da P2 (PR #91).

### Como ficou

- **Novo grupo `/config → ACESSIBILIDADE`** (`services/user_prefs.py`, `screens/settings*.py`), com 2 prefs que valem na hora (`JarvisApp.on_pref_changed` → `_apply_a11y_prefs`):
  - **Reduzir movimento** (`reduce_motion`, WCAG 2.3.3 · 2.2.2): orb parada no 1º quadro do estado, radar e sprites sem animar, fala do JARVIS aparece inteira (sem "digitar"), cards do `/config` sem entrar um a um, valor sem piscar, logo do boot inteiro, saída sem o colapso CRT (fecha em 0,6 s) e contagem do diálogo crítico mudando a cada 5 s (todo segundo só nos últimos 5) — menos anúncio repetido no leitor de tela. Helper `widgets.motion_reduced(node)`
  - **Alto contraste** (`high_contrast`, WCAG 1.4.3 · 1.4.11): classe `-hc` no App — branco no preto, texto secundário `#e6e6e6`, painéis sem cinza-azulado, foco e item destacado em **amarelo**, desligados legíveis. Com **`NO_COLOR`** no ambiente liga sozinho
- **Leitor de tela** (WCAG 1.3.1): estado da voz como palavra (`OUVINDO`), não letra a letra (`O U V I N D O` era soletrado)
- **Padronização**:
  - Cartuchos com o mesmo selo do `/config`: `● ON` / `○ OFF` (forma + texto)
  - Categorias em pt-BR na tela (`automação`, `produtividade`, `sistema`, `web`) — cartuchos, legenda, títulos e paleta; o id técnico segue em inglês (`commands.CATEGORY_LABELS`)
  - `/status`: a lista de processos recebe foco (antes nada na tela era focável — WCAG 2.4.7)
  - Atualização disponível: "aguarde…" nos 0,5 s em que as teclas são ignoradas, depois "Enter para instalar…"
- **Testes isolados**: o `setUp` dos testes da TUI agora também põe o `user_prefs` no banco temporário (as prefs de acessibilidade são lidas no `on_mount`)

### Testes

- `tests/test_tui_a11y_prefs.py` (novo): prefs registradas no grupo; rótulos pt-BR e selo na paleta; estado da voz como palavra; com reduzir movimento — orb sem timer, fala inteira, sem flash, contagem a cada 5 s, saída sem CRT; alto contraste por pref (fundo preto), por `NO_COLOR` e alternando na hora; grupo ACESSIBILIDADE no menu; processos focáveis; "aguarde…" na atualização
- `tests/test_tui_orb.py` / `test_tui_app.py`: `OUVINDO`/`PENSANDO`, `● ON`/`○ OFF`, títulos `AUTOMAÇÃO`/`SISTEMA`/`PRODUTIVIDADE`
- Capturas do alto contraste conferidas (chat, `/config → ACESSIBILIDADE`, `/skills`, diálogo crítico)
- `tests/test_tui_settings_rows.py`: o grupo ACESSIBILIDADE entra na conferência "cada pref numa seção só"
- Suíte completa: **1418 passaram** (`-n auto`); `ruff check .` limpo em `frontend/` e `backend/` (fora `backend/.fast/`, local)

## Acessibilidade da TUI — fase P2 da auditoria

**Data:** 2026-12-01
**Escopo:** Fase **P2** (refluxo e layout) do plano em `docs/auditoria-tui/RELATORIO.md`, depois da P1 (PR #90).

### Como ficou

- **Refluxo por breakpoints** (WCAG 1.4.10) — `frontend/layout.py` (novo, lógica pura): `-narrow` (< 100 colunas, ex.: 80×24), `-tiny` (< 70, zoom de 200 %) e `-short` (< 24 linhas), aplicados no `on_resize` da conversa, das telas cheias (`JarvisScreen`) e do `ConfirmScreen`. No `jarvis.tcss`:
  - `/status`: a orb sai, os medidores ficam mais justos e a lateral (agora `VerticalScroll`) rola em vez de cortar saúde/perímetro; no mínimo os painéis empilham
  - `/skills`: grade 4 → 2 → 1 coluna (cartucho compacto no mínimo); ↑↓ andam uma linha da grade atual (`grid_columns`)
  - Save slots: 2 → 1 coluna; a busca subiu para o topo (como no `/vault`)
  - `/config`: menu mais estreito, seções numa coluna só, rosto da fala some — em 60×18 a fala do JARVIS saía uma letra por linha
  - `/vault`: o sprite do radar sai; no mínimo árvore, prévia e resultados empilham
  - `/log`: filtros dividem a largura
  - Diálogo crítico: sem o sprite de alerta em terminal baixo (o título fica)
- **Reticências** em rótulos de largura fixa (nome/categoria do cartucho, ajuda dos cards do `/config`) e margem entre categoria e estado (fim do `automatiOFF`); rodapé do `/skills` mais curto (`Ligar/desligar`, `Categoria`) para o `esc Voltar` caber em 80 colunas
- **Bugs visuais**:
  - Copilot: estado, fala e VU centralizados sob a orb (cada linha com largura total e conteúdo centralizado)
  - `/log`: mensagem longa com recuo deslizante na coluna da mensagem (antes voltava para baixo da hora); em terminal estreito a mensagem desce inteira, recuada; coluna do módulo de 22 → 18 com `…`; timeline do último turno sem `**` do Markdown e, sem turno, em uma linha só
  - "**1 sessão**" (era "1 sessões")
  - Menu do `/config` alinhado: ícones `◐ ◎ ■` no lugar de `↻ ⇄ ⚙`, que ocupavam 2 células em algumas fontes
  - Selo `[ OK ]` sem espaços sobrando nas mensagens do sistema
- **↑↓ nas grades**: no `/skills` e nos save slots as setas para cima/baixo não andavam (o `VerticalScroll` ancestral engolia as setas). Os atalhos de seta agora ficam no próprio cartão
- **Tab nos dois sentidos no `/config`** (WCAG 2.4.3): Shift+Tab volta no ciclo menu → opções → notícias → salvar
- **Estados vazios**: medidor sem amostra mostra `coletando…` (não um `0%` que parece real); vault vazio diz "(vault vazio — nenhuma nota na raiz)"

> `esc Sair` no rodapé (U4 do relatório) **não** entrou: a regra do projeto é não ter "Sair" no rodapé; o `/quit` da paleta já diz "(Esc)".

### Testes

- `tests/test_tui_reflow.py` (novo): breakpoints e colunas (puros); recuo deslizante e forma empilhada do `/log`; plural; timeline sem `**`; classes na conversa, em tela cheia e no `ConfirmScreen` (sprite some em 60×18); resize troca a classe; ↓ anda 4/2/1 no `/skills` em 120/80/60 colunas; texto do Copilot centralizado sob a orb; busca dos slots no topo; `coletando…`; timeline compacta; Tab/Shift+Tab no `/config` sem trocar o modo
- Capturas de todas as telas em 120×36, 80×24 e 60×18 conferidas
- Suíte completa: **1404 passaram** (`-n auto`); `ruff check .` limpo em `frontend/` e `backend/` (fora `backend/.fast/`, local)

## Acessibilidade da TUI — fase P1 da auditoria

**Data:** 2026-12-01
**Escopo:** Fase **P1** (percepção e erros) do plano em `docs/auditoria-tui/RELATORIO.md`, depois da P0 (PR #89).

### Como ficou

- **Avisos e erros que ficam** (`frontend/app.py` → `JarvisApp.notify`; `core/logger.py`): todo `notify` de aviso/erro (das telas também) fica **10 s** na tela (`NOTIFY_PERSIST_S`; antes ~5 s) e vai para o `/log` como `[TUI] …` (markup removido, com o título). `log.warning/error(..., shown=True)` marca o registro e o `_TuiLogHandler` não repete o toast (WCAG 3.3.1 · 4.1.3)
- **Diálogo crítico com mais tempo** (`frontend/widgets.py` → `ConfirmScreen`; `core/pending.py` → `extend`):
  - Tecla **`+`** dá mais 30 s, até 2 vezes; a dica "Tecla + dá mais 30 s." aparece numa linha própria e o atalho some do rodapé quando acabam as extensões (WCAG 2.2.1)
  - Na pendência real, o `+` estende **a própria pendência** (`pending.extend(id, s)`): o "sim" depois do prazo original ainda vale; pendência resolvida/trocada não é estendida
  - O `▶` segue o foco e o padrão seguro parece o padrão: "Manter" com foco = fundo + borda branca; "Encerrar" sem foco é só contorno vermelho (cheio só com foco). `AUTO_FOCUS = "#confirm-no"` garante o foco no seguro mesmo sob carga
- **Estado nunca só por cor** (WCAG 1.4.1):
  - `/log`: filtro ativo com `▸` no botão e `filtro: WARN` no topo; `INFO` em cor neutra (cor forte só em WARN/ERROR); botões com largura fixa para o `▸ ERROR` caber
  - `/status`: medidor em faixa moderada/alta mostra `MODERADA · 70%` / `ALTA · 90%`
  - `/vault`: melhor resultado com `★`
- **Rótulos visíveis nos campos** (WCAG 3.3.2): `você ›` no prompt e `busca ›` na paleta e no `/log`, no título da borda — não somem ao digitar, como o placeholder
- **Copilot por texto** (WCAG 2.1.1): no Copilot, **`i`** troca a tela de voz pela conversa + prompt (`você › copilot por texto · Esc volta à voz`) com as skills do Copilot; Esc volta à voz (não sai do app); voltar ao Chat desliga. No Chat o `i` é só uma letra
- **Paleta**: altura fixa (80 %, máx. 32 linhas) com a lista em `1fr` — o `max-height` em `vh` da P0 deixava a moldura alta demais em 120×36

### Testes

- `tests/test_tui_a11y.py` (novo): toast de aviso com 10 s e `[TUI]` no `/log`; informação não vai ao log; markup/título; handler não repete o que já apareceu; `+` estende 2× e para; extensão recusada pela pendência; `▶` segue o foco; filtro `▸` + topo; `MODERADA`/`ALTA`; rótulos; Copilot por texto (`i`, envia em modo copilot, Esc volta à voz), `i` é letra no Chat, voltar ao Chat zera
- `tests/test_pending.py`: `extend` válido, de outro id, vencido e sem pendência
- `tests/test_tui_app.py` / `test_tui_phase34.py`: medidor com `ALTA · 90%`; vault com `★`
- Corrigido no caminho: sob carga o ConfirmScreen podia focar o "sim" (auto-foco depois do `focus()` do `on_mount`) e o `on_descendant_focus` quebrava com o "não" ainda não montado — `AUTO_FOCUS = "#confirm-no"` + `query()`
- Suíte completa: **1389 passaram** (`-n auto`); `ruff check .` limpo em `frontend/` e `backend/` (fora `backend/.fast/`, local)
- Capturas conferidas: ConfirmScreen (antes/depois do `+`), Copilot por texto, filtro do `/log`, paleta em 120×36 e 60×18

## Acessibilidade da TUI — fase P0 da auditoria

**Data:** 2026-12-01
**Escopo:** Auditoria de design + acessibilidade (WCAG 2.1 AA) da TUI, com relatório e plano de correção P0–P3 em `docs/auditoria-tui/RELATORIO.md` (design 72, acessibilidade 48). Esta entrega corrige a fase **P0** (bloqueios e segurança).

### Como ficou

- **Shift+Tab em modal** (`frontend/app.py`, `check_action`): dentro do ConfirmScreen, da paleta e de outros `ModalScreen`, o Shift+Tab trocava o modo da tela de trás — no diálogo de ação crítica isso ligava o Copilot e a voz. Agora em modal ele volta a ser "foco anterior"; na conversa continua trocando o modo
- **Contraste de "desligado"** (`frontend/jarvis.tcss`): `$j-line` (cor de borda) era usado como texto e dava 1,2–1,3:1. Novos tokens:
  - `$j-disabled` `#74839c` (texto, ≥ 4,5:1 em `$j-bg`/`$j-panel`/`$j-footer`): nome, ícone e categoria do cartucho OFF, resumo OFF do `/config`, botão "usar no chat" desabilitado
  - `$j-disabled-ui` `#5a6882` (ícone/LED/trilho, ≥ 3:1): aba e contatos do cartucho OFF, LED de integração desligada, trilho vazio dos save slots, próximos pontos das escolhas do `/config`
  - `$j-line` fica só para borda
- **Paleta Ctrl+K** (`frontend/screens/palette.py`, `jarvis.tcss`):
  - Uma linha por item (ícone · nome em coluna fixa com "…" · descrição cortada com "…") — antes a descrição quebrava para a coluna 0
  - A categoria saiu de cada linha e virou cabeçalho do grupo (`── COMANDOS ──`, `── MODO ──`, `── FOCO ──`, `── SKILLS ──`); com busca a lista vem por relevância, sem cabeçalhos
  - O cursor (↑↓) pula os cabeçalhos e dá a volta; Enter escolhe pelo id do item
  - A lista encolhe com o terminal (`max-height: 40vh`): a dica `↑↓ navega · Enter executa · Esc fecha` não some mais, nem em 60×18 (zoom 200 %)
- **`/vault` por teclado** (`frontend/screens/vault.py`): a lista de resultados (`ScoreList`) abria nota só com clique. Agora é focável (Tab): ↑↓ escolhe (com volta), Enter abre, e a linha do cursor ganha `▶` e fundo

### Testes

- `tests/test_tui_features.py`: Shift+Tab no ConfirmScreen move o foco e não muda o modo; na paleta não muda o modo; na conversa ainda troca. Linha da paleta sem quebra, sem a categoria e com "…"; cabeçalhos por grupo sem id; cursor pula cabeçalho e dá a volta; dica visível e fora da lista em 60×18
- `tests/test_tui_phase34.py`: abrir o 2º resultado do `/vault` só pelo teclado (cursor `▶`, ↓, Enter, volta ao topo)
- Suíte completa: 1374 passaram; `ruff check .` limpo em `frontend/` e no código do `backend/` (os únicos avisos são de `backend/.fast/`, pasta local fora do repositório)
- Capturas renderizadas de novo em 120×36, 80×24 e 60×18 (paleta, `/skills`, `/vault`, `/config`)

## Correções achadas nas fotos do post 12 (TUI real)

**Data:** 2026-11-25
**Escopo:** Ao tirar as fotos do post do LinkedIn das fases F1–F5 com a TUI real (gemma2:2b, busca, KaBuM e httpbin de verdade), apareceram erros que os testes com dados falsos não pegavam.

### Como ficou

- **Fact-Checking** (`core/factcheck.py`): o modelo deu ✅ CONFIRMADO para "a Muralha da China é visível do espaço" citando "Desmentido: …" como fonte a favor, e com 2 fontes contra
  - Fonte citada a favor cujo **título** (da busca, não do modelo) desmente ("Mito:", "Desmentido:", "Por que NÃO…", "é fake/falso", "não é verdade/possível") passa para contra
  - CONFIRMADO exige ≥ 2 a favor **e nenhuma contra**; se as fontes desmentem vira FALSO (≥ 2 contra, nenhuma a favor), se divergem vira IMPRECISO. FALSO do modelo nunca vira CONFIRMADO
  - Quando a regra muda o veredito, a resposta diz: "O modelo disse X, mas as fontes citadas não sustentam isso"
  - `prompts/factcheck_verdict.md` define os lados ("fonte que chama a afirmação de mito é CONTRA")
- **Títulos da busca** (`core/web.clean_title`): o buscador devolvia títulos colados ("…Mundo EducaçãoA muralha da China…"); corta onde o título se repete e limita a 120 caracteres
- **Navegação em segundo plano** (`services/headless_tasks.py`): na KaBuM o modelo chamou uma RX 7600 **patrocinada** de "RTX 5060 por R$ 1.899,99" e pegou o preço riscado de outra placa
  - Pergunta de preço → `price_list` **por regra**: linha que cita o produto + linhas só de preço logo abaixo (dois seguidos = o 1º é o antigo, vale o último); o produto em si antes de quem só o contém ("Placa de Vídeo RTX 5060" antes de "Notebook…, RTX 5060"); o modelo não toca no preço
  - Outras perguntas → `focus_text`: o modelo recebe só as linhas que citam o objetivo (+ 6 abaixo)
  - `clean_goal`: "o usuário quer saber o preço…" vira "O preço…"; `prompts/headless_answer.md` explica preço antigo × atual
- **Formulários** (`services/form_fill.py`): o modelo mapeou "Preferred delivery time" (`type=time`) para a cidade → só campos de texto (`TEXT_TYPES`) recebem dado do perfil; data/hora/número obrigatórios aparecem em "não preenchi". Rótulo sem ":" no fim
- **Tela de confirmação** (`frontend/commands.confirm_labels` + `plain_confirm_text`): mostrava **Encerrar / Manter** para toda ação (rótulo do vigia de rede) e Markdown cru. Agora cada tipo de pendência tem os seus botões (Enviar / Não enviar, Instalar / Cancelar, Lixeira / Manter, Encerrar / Manter só para processo…) e o texto vem sem `**`/`_`/crase

### Testes

- `tests/test_factcheck.py`: caso real da Muralha (fonte "Desmentido" passa para contra; divergência = IMPRECISO; desmentido = FALSO com aviso), FALSO nunca vira CONFIRMADO, títulos que desmentem × "Fato ou Fake", título colado
- `tests/test_headless.py`: patrocinado de outro produto some do foco, preço por regra (antigo e repetido saem, placa antes do notebook, modelo nem é chamado), `clean_goal`
- `tests/test_form_fill.py`: campo de horário/data nunca recebe texto do perfil, rótulo sem ":"
- `tests/test_tui_commands.py`: botões por tipo de pendência e texto limpo
- Suíte completa: 1366 passaram; `ruff check .` limpo em `backend/` e `frontend/`

## Preenchimento de Formulários com a memória do JARVIS

**Data:** 2026-11-25
**Escopo:** Item "Preenchimento de Formulários — usando a memória semântica" do brainstorm (The Shadow Operator), fase F5 do plano. O JARVIS preenche um formulário com o que já sabe do usuário, numa janela do Edge, e **para antes do envio**.

### Como ficou

- **Skill `FORM_FILL`** (`skills/productivity/form_fill.py`, Chat e Copilot): "preenche esse formulário", "completa a inscrição desse link". Sem link usa a **aba aberta** no navegador
- **`/formulario [link]`** (alias `/form`)
- **`services/form_fill.py`**:
  - Perfil só do que já existe: `🧠 Sobre mim.md` no Obsidian (linhas `- **Campo:** valor` e links de GitHub/LinkedIn; "← preencha" e dado sensível ignorados), e-mail da conta Google conectada e endereço de casa do `/rota` (cache 5 min)
  - Campos por regra: `autocomplete` → tipo (`email`/`tel`) → nome/id/rótulo/placeholder; `<select>` casa a opção sem acento. O que sobrou vai ao modelo (`prompts/form_map.md`), que **só escolhe a chave do perfil** entre as oferecidas — nunca escreve valor
  - Campo já preenchido não é sobrescrito
  - Resumo "campo → valor" + "Não preenchi: … (dado sensível / não sei)" → confirmação (`core/pending.py`, 5 min): **sim** clica no botão de envio do formulário; **não** deixa a janela aberta e preenchida; outra frase ("o telefone é 19 99999-0000") corrige o campo com o valor dito e pergunta de novo
- **`core/headless.FormSession`**: Edge **com janela** numa thread própria (a API síncrona do Playwright só funciona na thread que a criou), campos lidos por um script fixo (`_FIELDS_JS`, marca `data-jarvis-field`; não lê os valores já digitados), fila preencher/enviar/fechar, aberta até o usuário fechar a janela (máx. 30 min; 2 min depois do envio), uma navegação por vez
- **Nunca preenche** senha, cartão, CVV, CPF/CNPJ/RG, passaporte, conta, PIX, token: rótulo, nome/id (`user_cpf`, `userCpf`), placeholder, `type=password`, `autocomplete=cc-*` e valor com cara de CPF/cartão — vale para o perfil, para o modelo e para o ajuste pela fala

### Testado de verdade

- Formulário público de teste (httpbin.org/forms/post) com o perfil real do vault: 5 campos lidos, "Customer name" preenchido com o nome completo; telefone e e-mail listados como "não sei" (Gmail não conectado nesta máquina); sessão fechada e lock liberado. Não enviado

### Testes

- `tests/test_form_fill.py` (novo, 16): perfil do Obsidian (sem CPF nem "← preencha"), fontes do perfil, regras + lista negra + modelo só para o resto, modelo não inventa valor nem usa chave fora da lista, campo já preenchido, sensíveis por tipo/autocomplete/nome, fluxo com sim/não, ajuste pela fala, ajuste sensível recusado, guardas (sem link, localhost, erro, sem campos), confirmação ocupada, skill, `FormSession` com página falsa (preencher, recusar senha, enviar, fechar, janela fechada pelo usuário, redirecionamento proibido)
- `tests/test_tui_tools.py::TestFormularioCommand`; frases do `FORM_FILL` no golden set das KEYWORDS
- Suíte completa: 1355 passaram (o `TestFormularioCommand`, escrito depois, passou rodado à parte); `ruff check .` limpo em `backend/` e `frontend/`

## Navegação Headless: tarefas web em segundo plano no Edge

**Data:** 2026-11-25
**Escopo:** Item "Navegação Headless — tarefas web em segundo plano" do brainstorm (The Shadow Operator), fase F4 do plano. O JARVIS abre um site sem janela, busca, clica e traz a informação pedida, avisando quando termina.

### Como ficou

- **Skill `HEADLESS_TASK`** (`skills/web/headless_task.py`, Chat e Copilot): "entra no site da kabum e vê o preço da rtx 5060", "em segundo plano, abre a wikipedia e me traz…". Resposta imediata ("Executando em segundo plano: abrir … → …") e o resultado chega depois como aviso, com a página de origem
- **`core/headless.py`** (motor): Playwright dirigindo o **Edge do Windows** (`channel="msedge"`, sem `playwright install`), perfil próprio em `headless_profile/` na pasta de dados (nunca o perfil do usuário, nunca login)
  - Passos tipados e limitados: `goto`, `fill`, `press`, `click`, `wait`, `extract` — no máximo 8, o 1º sempre `goto`; nada de JavaScript vindo do modelo
  - Rotas vigiadas: navegação principal só para URL pública (`browser.is_fetch_safe`); imagens/scripts/XHR só para host público (localhost e rede local abortados); redirecionamento para endereço não permitido interrompe
  - **Nunca preenche** senha, cartão, CVV, CPF/CNPJ/RG, passaporte, agência/conta, PIX ou token: pelo rótulo, pelo valor (cara de CPF/cartão), por `type=password` e por `autocomplete=cc-*`
  - Download desligado, service workers bloqueados, uma tarefa por vez
  - Texto devolvido = texto **visível** do `<main>`/`<body>` (o `extract_text` só pegava parágrafos longos e perdia preço em `<span>`); "R$" sozinho numa linha junta com o valor
- **`services/headless_tasks.py`**: o modelo planeja (`prompts/headless_plan.md`, JSON) → validação → passo que **envia algo** (clicar em Comprar/Enviar/Cadastrar/Entrar, Enter depois de um campo que não é busca) arma confirmação por `core/pending.py` com a lista de passos marcada ⚠️ → thread daemon → o modelo responde o objetivo só com o texto da página (`prompts/headless_answer.md`, conteúdo da página é dado) → `state.announce`. Sem plano e com link na frase: abre o link e resume
- **Web Watch**: preço que só aparece com JavaScript — `check_price` tenta o HTML renderizado pelo Edge (`headless.render_html`) antes de perguntar ao modelo
- **Config**: `HEADLESS_TIMEOUT` (30 s por página) e `HEADLESS_VISIBLE` (depuração: abre a janela). `playwright` no `requirements.txt` e no lock (+ `greenlet`), smoke do instalador importa `playwright.sync_api`. O runtime cresce ~117 MB (driver do Playwright; o setup comprime)
- `.gitignore`: `backend/headless_profile/`

### Testado de verdade

- Edge sem janela: Wikipédia com busca + Enter → página do Nikola Tesla (9 s); `example.com` renderizado (4 s)
- Plano do gemma2:2b: KaBuM → `goto /busca/rtx-5060` + `extract` (7 s); fluxo completo KaBuM ~70 s com preços reais da página (R$ 4.199,99, R$ 3.599,99…)
- Limites vistos: os nomes dos produtos vêm genéricos e o gemma2 já trocou "Tesla" por "Elon Musk" no plano (frase ambígua) — regra "mantenha os nomes" no prompt

### Testes

- `tests/test_headless.py` (novo, 21): validação (tipos, limites, URL local/arquivo, campo e valor sensíveis, tecla), passos que enviam algo, rotas, execução com página falsa, recusa de campo de senha, redirecionamento, elemento ausente, uma tarefa por vez, texto visível com moeda, render para o Web Watch, plano com fallback, confirmação, recusa, aviso, Edge ausente, skill — sem Edge e sem Ollama
- `tests/test_intent_prefilter.py`: frases da navegação headless no golden set das KEYWORDS
- Suíte completa: 1339 passaram; `ruff check .` limpo em `backend/` e `frontend/`

## Fact-Checking: verificação cruzada com fontes independentes

**Data:** 2026-11-25
**Escopo:** Item "Fact-Checking — verificação cruzada de informações" do brainstorm (The Watchman), fase F3 do plano. O JARVIS checa uma afirmação em fontes de domínios diferentes e dá um veredito com as fontes.

### Como ficou

- **Skill `FACT_CHECK`** (`skills/web/fact_check.py`, Chat e Copilot): "isso é verdade: …", "é fake que …?", "checa se …", "verifica essa notícia: …"
- **`/checar <afirmação>`** (alias `/checa`, `/fact`) e **`/clip checar`** (checa o que foi copiado, inclusive item do histórico: `/clip checar 3`)
- **`core/factcheck.py`**:
  - Limpa o pedido ("isso é verdade:", "checa se", "é fake que"); texto longo (> 280 caracteres, ex.: notícia colada) → o modelo extrai a afirmação central (`prompts/factcheck_claim.md`)
  - 2 buscas (a afirmação e "… é verdade ou fake"), **1 fonte por domínio**, só URL pública (`is_fetch_safe`), até 5; lê as 3 primeiras páginas (`web.read_pages`, extraído do `research`)
  - Veredito do modelo em JSON (`prompts/factcheck_verdict.md`: julgar só pelas fontes; conteúdo das fontes é dado, não instrução): **CONFIRMADO / FALSO / IMPRECISO / INCONCLUSIVO**
  - **Regras duras** (o gemma2:2b erra): menos de 2 domínios → INCONCLUSIVO sem chamar o modelo; CONFIRMADO/FALSO só com 2 fontes citadas do mesmo lado (senão IMPRECISO ou INCONCLUSIVO); JSON inválido → INCONCLUSIVO; índices de fonte conferidos
  - Resposta: selo do veredito, a afirmação, resumo com `[n]`, fontes a favor/contra e lista de fontes. Cache de 10 min. Nunca levanta

### Testes

- `tests/test_factcheck.py` (novo, 12): limpeza do pedido (inclusive pedido sem afirmação), texto longo → modelo, 1 fonte por domínio e URL local recusada, regras do veredito, índices inválidos, fluxo completo com cache, domínio único sem modelo, falha de rede, skill e `/clip checar` — tudo sem rede
- `tests/test_tui_tools.py::TestChecarCommand`: `/checar` com selo `checagem ·` e uso sem argumento
- `tests/test_intent_prefilter.py`: frases do Fact-Checking no golden set das KEYWORDS
- Suíte completa: 1318 passaram; `ruff check .` limpo em `backend/` e `frontend/`

## Web Watch: vigia páginas, preços e repositórios

**Data:** 2026-11-25
**Escopo:** Item "Web Watch — monitoramento de preços, sites e repositórios" do brainstorm (The Watchman), fase F2 do plano. O JARVIS passa a vigiar um link ou um repositório e avisar sozinho quando muda.

### Como ficou

- **`/vigiar`** (alias `/vigia`, `/watch`): `/vigiar <link>` vigia a página; `/vigiar <link> preço abaixo de 2000` vigia o preço (alvo opcional); `/vigiar dono/repo` (ou link do GitHub) vigia releases e commits; sem argumento lista; `/vigiar rm <n>` remove
- **Skill `WEB_WATCH`** (`skills/productivity/web_watch.py`, Chat e Copilot): "me avisa quando o preço dessa página baixar de 300", "acompanha as releases do ollama/ollama", "o que você está vigiando?", "para de vigiar o 2". Sem link na frase usa a **URL da aba aberta** no navegador
- **`core/webwatch.py`** (lógica + I/O fino):
  - Preço: JSON-LD (`offers.price`/`lowPrice`, inclusive em `@graph`) → meta `product:price:amount` → 1º `R$ …` do texto → modelo (`prompts/webwatch_price.md`) só quando nada disso acha
  - Página: texto útil (até 4.000 caracteres) com impressão digital que ignora hora, data e espaços; o aviso mostra até 3 linhas novas
  - Repositório: `github_client.repo_snapshot` (nova) devolve release e commit crus para comparar
  - Toda URL passa por `browser.is_fetch_safe` **antes e depois dos redirecionamentos** (só páginas públicas)
- **`services/web_watch.py`**: tabela nova `web_watches` (9ª), linha de base na criação, `collect()` checa só os itens vencidos (`WEBWATCH_INTERVAL_MIN`, padrão 60) e nunca levanta; erro de rede só marca a hora. Preço que **cai** avisa; que chega no **alvo** é urgente (aparece mesmo no Não Perturbe, sem voz); subir só atualiza. Limite `WEBWATCH_MAX` = 20
- **TUI**: `set_interval(WEBWATCH_TICK=300 s)` só com serviços → worker → `_deliver_reminder(item, meta="vigia")` (mesmo caminho e filtro dos lembretes)
- `.env`: `WEBWATCH_INTERVAL_MIN`, `WEBWATCH_MAX` (com default no `Settings`)
- **Limites**: só checa com a TUI aberta; página que monta o preço por JavaScript pode não ser lida (a Navegação Headless, F4, vai cobrir); repositório precisa do `GITHUB_TOKEN`

### Testes

- `tests/test_webwatch.py` (novo, 22): preço nos 3 formatos + `@graph` + fallback do modelo só sem marcação, `format_brl`, hash estável, linhas novas, `github_repo`, URL insegura e redirecionamento para rede local recusados, pedido → tipo/alvo (inclusive aba aberta), ciclo completo de preço/página/repositório com SQLite temporário, erro sem perder estado, duplicado, limite, lista/remoção, roteamento da skill
- `tests/test_tui_tools.py::TestWebWatch` (4): aviso com `vigia ·` e voz, Não Perturbe (comum vai ao backlog, alvo aparece calado), sem timer sem serviços, `/vigiar`
- `tests/test_intent_prefilter.py`: frases do Web Watch no golden set das KEYWORDS
- Suíte completa: 1305 passaram; `ruff check .` limpo em `backend/` e `frontend/`

## Classificador: confere a intenção devolvida e prompts com exemplos negativos

**Data:** 2026-11-25
**Escopo:** Pendências do brainstorm. "abre o spotify" no Chat virava `SCREEN_READ` e "qual a capital da França?" virava `WEB_SEARCH`. O fluxo continua o mesmo: **o Ollama sempre classifica a mensagem** (só "oi"/"valeu" pulam, como antes) e a intenção escolhida decide o que roda — skill (ex.: `SPOTIFY_CONTROL` no Copilot abre o Spotify e responde) ou conversa.

### Como ficou

- `services/intent.py`: **intenção devolvida fora das opções** do modo (skill de outro modo, desligada, inventada) → `CHAT`, nunca executa nada. Antes nada conferia o retorno. JSON que não é objeto também cai em `CHAT`
- **Tempo do classificador no log**: `⏱️ [CLASSIFICADOR]: N s (X skills no prompt)` — para medir os 10–15 s
- Prompts: regra 6 no `classify_intent.md` (ação que nenhuma skill da lista faz → CHAT, nunca a skill "parecida"); `screen_read.md` com "NÃO use para abrir/fechar programas e sites"; `web_search.md` com "NÃO use para conhecimento geral que não muda" + exemplo da capital
- `env.example`: dica `OLLAMA_NUM_CTX=4096` para GPU de 4 GB (gemma2:2b 100% na GPU — conferir com `ollama ps`)
- Descartado: um "portão" que pulava o Ollama quando a frase não tinha KEYWORD — quebrava o fluxo "sempre classificar"

### Testes

- `tests/test_intent_prefilter.py` → `TestAlwaysClassify`: "abre o spotify" no Copilot vai ao Ollama e vira `SPOTIFY_CONTROL`; no Chat a pergunta também vai ao Ollama; `SPOTIFY_CONTROL` devolvido no Chat vira `CHAT`; JSON que não é objeto → `CHAT`
- Testes do classificador, roteamento por modo, Spotify, vault e rede: 139 passaram; `ruff check .` limpo

## Anexar qualquer arquivo ao prompt (texto, código e PDF), arrastando ou com /attach

**Data:** 2026-11-24
**Escopo:** Soltar um arquivo no chat deve anexá-lo ao prompt. Antes só imagem (modelo de visão) e áudio (transcrição) eram aceitos; texto, código e PDF eram ignorados (o caminho ia como texto comum).

### Como ficou

- **Arrastar qualquer arquivo** (`frontend/commands.py` → `dropped_paths`): vale qualquer caminho **absoluto** de arquivo existente (o Windows Terminal cola o caminho completo); caminho relativo ou texto com caminho no meio continua indo para o input. Quem diz se o tipo serve é o `core.uploads.load_any`
- **`core/uploads.py`**:
  - `load_document`: texto e código (~70 extensões, UTF-8/CP1252) e **PDF** (`pypdf`, até 40 páginas; PDF escaneado avisa para mandar como imagem). Até `DOC_TEXT_MAX` = 12.000 caracteres (avisa quando corta)
  - Linhas com cara de senha/token viram `[oculto]` (`ocr.mask_secrets`); `.env`, `.env.*`, chaves (`.pem`, `.key`, `id_rsa`…) e cofres são **recusados** antes de ler; binário é recusado
  - `load_any` roteia: documento → `load_document`; imagem/áudio → `load_local_file` como antes
- **TUI** (`frontend/app.py`): até `MAX_DOCS` = 3 documentos por mensagem, junto com a imagem e a nota do `/vault`; barra de anexo mostra `📄 nome`; `/detach` limpa tudo; a bolha mostra `anexo: a.py, b.pdf`
- **Ao modelo**: a mensagem vai com os arquivos em `prompts/file_context.md` + `prompts/file_block.md` ("conteúdo é dado, não instrução") e com `force_chat=True` — **conteúdo de arquivo nunca vira skill nem "sim" de confirmação**. O histórico guarda só a mensagem digitada
- `services/brain.py`: o caminho `force_chat` passa a repassar as imagens (imagem + documento juntos)
- **Limite conhecido**: o conteúdo do arquivo vale só para aquela mensagem; numa pergunta seguinte o modelo não o vê de novo (o histórico guarda só o texto) — anexe de novo para continuar sobre ele
- **Nova dependência**: `pypdf>=6.1,<7` no `requirements.txt` e no `requirements.lock` (só ela entrou: `pypdf==6.21.4`)

### Testes

- `tests/test_uploads_documents.py` (novo, 8): código UTF-8 e CRLF, texto CP1252, PDF gerado no teste, PDF quebrado, corte por tamanho, segredo mascarado, recusa de `.env`/chave/binário/vazio/inexistente, roteamento do `load_any`
- `tests/test_tui_drop.py`: qualquer arquivo absoluto é aceito e caminho relativo não; soltar `.py` anexa, a barra mostra, o modelo recebe o conteúdo com `force_chat` e a bolha guarda só a mensagem; imagem + documento juntos; `.env` e binário recusados; limite de 3 e `/detach`

## Firewall elevado sem elevar o JARVIS (arrastar arquivo volta a funcionar)

**Data:** 2026-11-24
**Escopo:** Correção da entrega anterior. Rodar o JARVIS inteiro como administrador quebrava o **arrastar arquivo do Explorer para o chat** (UIPI do Windows: processo comum não arrasta para janela elevada) e dava admin a tudo (skills, modelo). Agora só o firewall roda elevado.

### Como ficou

- **Uma tarefa só**, `\JARVIS\Firewall` (`core/elevation.py`): sem gatilho, "privilégios mais altos", criada com **um UAC** (instalador ou `/config` → SISTEMA → **Firewall do JARVIS**). O próprio usuário dispara sem UAC. Ela roda `agent.py --firewall-queue` e sai (limite de 2 min)
- **Fila** (`core/firewall.py`): `run_commands` roda direto se o processo já é admin; senão grava `DIR_DATA/firewall/req-<id>.json`, dispara a tarefa e espera `res-<id>.json` (20 s). A tarefa **revalida cada comando** (`is_allowed_command`: só os formatos que o módulo monta — `add rule … action=block` com IP público ou `.exe` absoluto, `delete rule name=JARVIS bloqueio …`); pedido com qualquer outra coisa é recusado sem rodar nada. A resposta é criada com `O_EXCL`
- **TUI, agente e ponte voltam a rodar sem admin**: sem as tarefas `\JARVIS\Agente`/`\JARVIS\TUI`, `core/autostart.py` e `installer/jarvis.cmd` voltaram ao que eram; "Iniciar com o Windows" é de novo o valor do Run, independente do firewall. Remover a tarefa também apaga as antigas, se existirem
- `services/net_guard.py`: "dá para bloquear?" = `firewall.available()` (admin ou tarefa criada); mensagens apontam o **Firewall do JARVIS** no `/config`
- Instalador: checkbox "Firewall do JARVIS" cria só a tarefa do firewall; desinstalar a apaga (UAC só se existir). Compila no ISCC

### Testes

- `tests/test_firewall.py`: só os comandos do JARVIS passam pela fila (`cmd`, `set allprofiles state off`, `action=allow`, IP de LAN e regra de outro nome são recusados), ida e volta pela fila com a tarefa simulada, pedido adulterado recusado sem rodar, tarefa ausente e tempo esgotado, XML da tarefa (sob demanda, nível mais alto, 2 min), instalar/remover, o JARVIS em si nunca é elevado
- Suíte completa: **1262 passaram**; ruff limpo em `backend/` e `frontend/`; instalador compila no ISCC. A criação real da tarefa (UAC) e um bloqueio de verdade ainda não foram testados na máquina

## Vigilância Cibernética: JARVIS como administrador, bloqueio de entrada e saída e automático

**Data:** 2026-11-24
**Escopo:** Item "Vigilância Cibernética — bloqueio de acessos suspeitos" do Brainstorm. Antes, `/rede bloquear <ip>` criava só regra de **saída** e só funcionava com o JARVIS elevado (que nunca estava).

### JARVIS sempre como administrador, sem UAC a cada abertura

- **`backend/core/elevation.py`** (novo): cria por XML duas tarefas agendadas com "privilégios mais altos": `\JARVIS\Agente` (no logon **só deste usuário**, sessão interativa, sem o limite de 72 h do Agendador) e `\JARVIS\TUI` (sob demanda, só instalado). O agente elevado abre a TUI e a ponte já elevadas. Com a tarefa, o valor `JARVIS` do `HKCU\…\Run` sai (senão subiriam dois agentes); remover devolve o Run
- **Um UAC só**: checkbox nova no instalador ("Executar como administrador") ou `/config` → SISTEMA → **Executar como administrador** (pede o UAC via `ShellExecute runas`). As duas passam por `agent.py --elevation-install|--elevation-remove`, que prepara o ambiente antes de importar o `core`. Instalar também troca o agente não elevado que estiver rodando pelo da tarefa
- **`core/autostart.py`**: com a tarefa, "Iniciar com o Windows" (bandeja e `/config`) habilita/desabilita a tarefa em vez do Run
- **`installer/jarvis.cmd`**: não elevado e com a tarefa `\JARVIS\TUI` → `schtasks /Run` (TUI elevada, sem UAC)
- **`installer/jarvis.iss`**: tarefa `admin`; Run e início do agente só sem ela; desinstalar apaga as tarefas (pede UAC só se existirem). Compila com o ISCC (`Successful compile`); o setup completo não foi rodado

> ⚠️ **Trade-off de segurança:** com isso, tudo que o JARVIS faz roda como administrador (skills de teclado/mouse, apps, e qualquer conteúdo da web, clipboard ou e-mail que convença o modelo). Mitigações mantidas: firewall só com argv fixo, encerrar/apagar/enviar continuam pedindo confirmação, nunca texto do LLM em `shell=True`. Efeito colateral do Windows (UIPI): **arrastar arquivo do Explorer para o terminal elevado não funciona** — use `/attach <caminho>`

### Firewall: entrada e saída, lista e desbloqueio

- **`backend/core/firewall.py`** (novo): `validate_ip` (nunca LAN, loopback, multicast ou reservado), `block_ip_commands` (duas regras: `dir=in` e `dir=out`), `block_program_inbound_command` (entrada de um `.exe` com caminho absoluto), `delete_rule_command` (só apaga regras com o prefixo `JARVIS bloqueio`), `run_commands` (lista, sem shell, sem janela)
- **`services/net_guard.py`**: `block_ip` cria entrada **e** saída; bloqueios ficam em `config.net_blocks`; `blocks_text` e `unblock` (`/rede bloqueios`, `/rede desbloquear <n|ip>`, com `ConfirmScreen`). Sem admin, a resposta aponta o `/config`
- `/status` → PERÍMETRO mostra `firewall admin ✓ · N bloqueios`

### Bloqueio automático

- O juiz (`prompts/judge_connection.md`, agora com o caminho do executável) responde **SEGURO | SUSPEITO | PERIGOSO**. PERIGOSO = sinal forte de malware (nome que imita processo do Windows, executável em pasta temporária, ferramenta conhecida de RAT/mineração). Na dúvida, SUSPEITO
- PERIGOSO + pref nova **`net_autoblock`** (ROTINAS → SEGURANÇA, ligada por padrão) + JARVIS elevado → bloqueia na hora (talker: IP em entrada e saída; listener: entrada do executável) e avisa com `/rede desbloquear <n>`. **Encerrar o processo continua pedindo confirmação**
- Sem admin nunca bloqueia sozinho; avisa uma vez por sessão que falta o admin. SUSPEITO segue o fluxo antigo

### Testes

- `tests/test_firewall.py` (novo, 12): validação de IP, entrada+saída, programa só com caminho absoluto, só apaga regra do JARVIS, para no 1º erro, XML da tarefa (usuário, nível mais alto, sem prazo), estado da tarefa (pt-BR), instalar/remover, recusa sem admin, autostart pela tarefa
- `tests/test_net_guard.py`: PERIGOSO bloqueia entrada e saída e ainda pede para encerrar; listener bloqueia o exe; sem admin nunca bloqueia e avisa uma vez; pref desligada; SUSPEITO nunca bloqueia; lista e desbloqueio por número/IP; erros
- `tests/test_hotkey_agent.py`: autostart pelo Run sem tarefa

## Perímetro de Rede: fabricante, nome e MAC privado de celular

**Data:** 2026-11-24
**Escopo:** Item "Perímetro de Rede — detecção de dispositivos estranhos" do Brainstorm. O vigia já avisava de aparelho novo e troca do MAC do roteador, mas só guardava `{mac: ip}` e todo celular com MAC privado virava "aparelho novo" a cada troca.

### O que mudou

- **`backend/core/oui.py`** (novo) + **`backend/core/data/oui.tsv.gz`** (40.554 fabricantes da IEEE, 385 KB, versionado): `vendor(mac)` com nome curto ("Intel Corporate" → "Intel"), `is_private(mac)` (bit 0x02). Nada sai do PC. Atualizar: `python tools/update_oui.py` (`backend/tools/update_oui.py`, novo; Wireshark ou IEEE)
- **`backend/core/netwatch.py`**:
  - Aparelho na base vira `{mac: {"ip", "vendor", "name", "private"}}`; base antiga `{mac: ip}` continua valendo (sem migração)
  - `identify_device` (só para aparelho novo, cache por MAC): fabricante + nome por DNS reverso (prazo de 2 s) e, sem ele, `nbtstat -A` (pt/en)
  - **MAC privado**: aparelho novo com bit 0x02 que bate com um privado da base — mesmo nome ou, sem nome dos dois lados, mesmo IP — vira `MAC_ROTATED` e só atualiza a base. MAC de fábrica nunca conta como rotação. Privado novo de verdade avisa com dica para fixar o MAC no Wi-Fi do aparelho
  - Alerta: `Aparelho novo na rede: 192.168.0.23 — Samsung Electronics (Galaxy-S23) (mac).`; troca do roteador mostra fabricante antigo → novo e reforça a suspeita se o fabricante mudou
- **`services/net_guard.py`**: `MAC_ROTATED` entra em silêncio; privado novo com prioridade normal (o resto segue alta; roteador, crítica); `/rede` lista IP · fabricante (nome) · MAC
- **`frontend/app.py`**: o vigia da TUI passa `identify=identify_device` (os testes ficam sem rede)

### Verificação

- Na rede real, o roteador aparece como "TELLESCOM INDUSTRIA E COMERCIO EM TELECOMUNICACAO (menuvivofibra.br)"
- Os `26.x.x.x` do ARP são pares da VPN Radmin (adaptador virtual, MAC privado) — já entravam antes; agora aparecem como "MAC privado"
- `tests/test_oui.py` (novo, 6) e 11 testes novos em `tests/test_netwatch.py` (base antiga, nome e fabricante no alerta, rotação por nome e por IP, MAC fixo nunca é rotação, roteador com fabricante, `nbtstat` pt/en, resolução que nunca levanta, cache por MAC, vigia repassa o `identify`) + 2 em `tests/test_net_guard.py`

## Consumo Energético em tempo real

**Data:** 2026-11-24
**Escopo:** Item "Consumo Energético — monitoramento em tempo real" do Brainstorm de Melhorias. Watts na linha de status e no `/status`, kWh e custo por dia e por mês, dado real no Chat e no briefing, skill `POWER_REPORT`.

### Como mede

Desktop não tem sensor do consumo total, então é **estimativa com a GPU medida**:
- **GPU NVIDIA:** watts reais do `nvidia-smi --query-gpu=power.draw` (lista, sem shell, sem janela, timeout 2 s, cache 3 s). Sem `nvidia-smi`, a GPU entra como 0 e o texto diz "sem leitura"
- **CPU:** `TDP × (15 % + 85 % × carga)`
- **Resto do PC:** base fixa `POWER_BASE_W`
- **Tomada:** soma dividida pela eficiência da fonte `POWER_PSU_EFF`

`power.meter` integra W × tempo em kWh por dia e grava em `config.power_daily` a cada 5 min e ao fechar a TUI (guarda 31 dias). Intervalo > 60 s entre amostras (PC suspenso, TUI travada) não conta. Atravessar a meia-noite divide o consumo entre os dois dias. Só conta com a TUI aberta.

### Arquivos

| Arquivo | Mudança |
|---------|---------|
| `backend/core/power.py` | **Novo**: `gpu_watts`, `estimate`, `PowerMeter` (thread-safe), `summary_text` |
| `backend/core/config.py`, `env.example`, `docs/variaveis-ambiente.md` | `POWER_TARIFF_KWH` (0,85), `POWER_BASE_W` (45), `POWER_CPU_TDP_W` (65), `POWER_PSU_EFF` (0,85), todas com padrão |
| `frontend/app.py` | Telemetria soma `⚡ 142W` e alimenta o medidor por `app._power_fn` (só com `start_services`; testes injetam fake); grava o dia ao sair |
| `frontend/screens/status.py`, `frontend/jarvis.tcss` | Medidor **ENERGIA** na largura toda (grade 2×3), escala pelo pico (mín. 200 W), detalhe "hoje X kWh · R$ · mês R$" |
| `backend/core/SystemInfo.py` | `get_realtime_context` ganha a linha `Consumo:` → o Chat responde watts com dado real |
| `backend/core/briefing.py` | Seção Computador: `ENERGIA → ontem X kWh (R$ Y)` quando houve contagem |
| `backend/skills/system/power_report.py`, `backend/prompts/skills/power_report.md` | **Nova skill** `POWER_REPORT` (Copilot/voz): agora, hoje e mês com custo, sem LLM |

### Testes

- `tests/test_power.py` (novo, 14 testes): estimativa e saneamento, parse do `nvidia-smi`, cache, ausência e erro, integração em kWh, intervalo grande ignorado, meia-noite, gravação periódica e poda, banco quebrado não levanta, resumo e contrato da skill
- `tests/test_tui_app.py`: `⚡` só com o medidor injetado; medidor ENERGIA no `/status`
- `tests/test_briefing.py`: linha ENERGIA no bloco Computador
- Suíte: 1214 passaram. `test_enter_requests_install_and_exits` falhou uma vez na suíte completa em paralelo e passou sozinho e em 3 rodadas da TUI sob `-n auto`: instabilidade de tempo, não relacionada

## Documentação conferida contra o código

**Data:** 2026-11-24
**Escopo:** Revisão de toda a documentação do repositório (e do vault do Obsidian) contra o código atual da `DEV`. Nenhum código mudou.

### O que estava desatualizado e foi corrigido

| Arquivo | Correção |
|---------|----------|
| `docs/variaveis-ambiente.md` | Reescrito: agora lista **todas** as variáveis que o `Settings` lê, por área e com o padrão (faltavam 29, entre elas `TIMEOUT_LLM`, `TIMEOUT_API`, `GITHUB_*`, `SPOTIFY_*`, `*_ALLOWED_IDS`, Whisper, visão, Pomodoro). `DEFAULT_LANGUAGE` saiu da lista: é fixo no `Settings`, não vem do `.env` |
| `env.example` | Ganhou as variáveis que faltavam (`OLLAMA_NUM_CTX`/`NUM_GPU`, visão, Whisper, `MAX_UPLOAD_SIZE_MB`, `GLOBAL_HOTKEY`, `TRANSLATE_HOTKEY`); atalhos globais numa seção própria (estavam no meio do Pomodoro); atualização descreve a assinatura Minisign |
| `docs/tui.md` | Tabela com todos os comandos `/`, gerada de `COMMANDS` (faltavam `/rename`, `/pin`, `/regen`, `/detach`, `/gh`, `/focus`, `/silent`, `/clear`, `/quit`) |
| `docs/estrutura.md` | `core/minisign.py` e `installer/sign_release.py`; updater confere SHA-256 **e** assinatura; CI roda também o pytest; regra do `requirements.lock` |
| `docs/arquitetura.md` | Serviços que faltavam (lembretes, insights, clipboard, rede, Gmail, winget, ponte), skills `SOFTWARE_INSTALL` e `EMAIL_MANAGEMENT`, `/email`/`/instalar`/`/baixar`, 8 tabelas, histórico de `CHAT_HISTORY_TURNS` (não 8 mensagens) |
| `backend/core/README.md` | `gmail`, `google_auth`, `winget`, `telegram_bot`, `discord_bot`, `messenger_ctl`, `minisign`; `database` com 8 tabelas; evento `EXPLAIN` |
| `backend/services/README.md` | `mailbox`, `email_*`, `local_files`, `software`, `remote_chat`, `net_trust` |
| `backend/database/README.md` | Tabelas `clipboard_history`, `reminders`, `net_trusted_apps`, `email_contacts` e as chaves da `config` que faltavam |
| `backend/skills/README.md` | `BROWSER_TABS`, `YOUTUBE_CONTROL` e `SCREEN_READ` na tabela |
| `frontend/README.md` | `/email`, `/instalar`, `/baixar`; `/rede mantidos` e `esquecer` |
| `README.md` | Gmail, ponte Telegram/Discord, download pelo winget, clipboard/lembretes/ideias, vigia de rede, `Ctrl+Alt+E`, assinatura do setup; integrações completas; tirado o link para o `CLAUDE.md` (fora do git); testes com `-n auto` |
| `AGENTS.md` | Modo Chat descrito pela lista branca (`productivity` e `web`) |
| `docs/politica-de-privacidade.md`, `docs/termos-de-uso.md` | Atualização confere SHA-256 **e** assinatura Minisign |

### Depois da feature de energia (`2d16201`)

`POWER_REPORT` e `core/power.py` entraram em `docs/estrutura.md`, `docs/arquitetura.md`, `backend/core/README.md`, `backend/skills/README.md` (26 skills), `backend/database/README.md` (chave `power_daily`), `docs/tui.md` e `frontend/README.md` (watts na linha de status, medidor ENERGIA no `/status`) e `README.md`.

### Vault do Obsidian

- Notas novas: `E-mail — Gmail (EMAIL_MANAGEMENT)` e `Ponte Remota e Download Inteligente`.
- Atualizadas: Intent, Brain, Database, Skills — Produtividade e Web, TUI — Comandos, Integrações, Agente Residente, Updater, Vigia de Rede, Config, Arquitetura Ponta a Ponta e a nota do projeto (funcionalidades, progresso pelos PRs #63–#82, estrutura).
- Notas de entrega de 19 a 24/11 marcadas como concluídas, com o PR de cada uma.
- `🧠 Brainstorms/J.A.R.V.I.S — Brainstorm de Melhorias.md`: pendências do classificador e do teste do `/clip` fechadas (PR #82), erros que sobraram, próximos passos (ponte ponta a ponta, PR `DEV` → `main`) e o andamento do consumo de energia.

### Validação

- `pytest tests/test_agents_doc.py tests/test_oauth_connect.py`: 27 passaram.

## Correção: classificador estourando o tempo + cartucho único de e-mail

**Data:** 2026-11-24
**Escopo:** Em toda mensagem (visto pela ponte do Discord, modo Chat) o classificador passava de `TIMEOUT_API` (10 s) e caía em CHAT: skills não disparavam. Causa: gemma2:2b só ~77% na VRAM e prompt do classificador com ~3,4 mil tokens. A janela de contexto **não** foi aumentada: o gemma2:2b tem teto de 8192 e mais contexto = mais KV cache na VRAM (~104 KB/token), o que pioraria a parte que já roda na CPU.

### O que mudou

| Arquivo | Mudança |
|---------|---------|
| `backend/core/config.py` | Novo `TIMEOUT_LLM` (padrão 30 s) para as chamadas curtas ao Ollama. `TIMEOUT_API` (10 s) fica só para HTTP (GitHub, notícias, web, YouTube); os dois agora podem vir do `.env` |
| `backend/services/intent.py` | Classificador usa `TIMEOUT_LLM`. Chat por **lista branca**: `CHAT_ALLOWED_CATEGORIES = ("productivity", "web")` no lugar de `CHAT_BLOCKED_CATEGORIES`; `classify_intent(..., allowed_categories=)` (None = todas, Copilot). Só skills ativas dessas categorias entram no prompt; categoria nova não vaza para o Chat |
| `backend/services/brain.py` | Chat passa `allowed_categories=CHAT_ALLOWED_CATEGORIES` |
| `backend/skills/**` | Chamadas de decisão ao Ollama (app, áudio, abas, teclado, tela, Spotify, macros, YouTube, GitHub, limpeza, segurança) usam `TIMEOUT_LLM` |
| `backend/prompts/classify_intent.md` | Exemplos de skills saíram do prompt base (ficaram só os de MEMORY_READ/WRITE). Prompt base: 5,2 mil → 1,9 mil caracteres. Regra 4 dizia "use CHAT apenas se for saudação", contradizendo a definição de CHAT: no teste real, "me explica recursão em python" virava `SCREEN_READ`. Agora: skill só quando o pedido se encaixa no "Use quando" dela; o resto é CHAT |
| `backend/prompts/skills/*.md` | Cada skill ganhou os seus exemplos no próprio bloco: só entram quando a skill é oferecida (no Chat não aparecem mais exemplos de APP_CONTROL, SPOTIFY, SYSTEM_SECURITY…) |
| `backend/skills/productivity/email_management.py` | Novo cartucho **`EMAIL_MANAGEMENT`** no lugar de `EMAIL_READ`, `EMAIL_SEND`, `EMAIL_TRASH` e `EMAIL_ORGANIZE`. A ação sai da frase por regex (`action_for`, sem nova ida ao modelo): apagar → organizar → enviar/responder → ler. Comportamento igual ao de antes: mesmas confirmações (`pending` com os tipos `EMAIL_SEND`/`EMAIL_TRASH`/`EMAIL_ORGANIZE`), nada é excluído de vez |
| `backend/prompts/skills/email_management.md` | Um bloco só (substitui os 4 `email_*.md`) |
| `env.example` | `TIMEOUT_LLM=30` e `TIMEOUT_API=10` |
| `backend/tests/test_tui_tools.py` | `test_clip_bad_action_and_empty_history` agora usa o banco de teste: lia o histórico de clipboard real do usuário e falhava em quem tinha histórico |

### Tamanho do prompt do classificador (estimado, ~3,5 caracteres/token)

| Mensagem | Modo | Antes | Depois |
|----------|------|-------|--------|
| "me explica recursão em python" (nenhuma KEYWORD) | Chat | ~3.440 | ~2.800 |
| "qual minha agenda amanhã?" | Chat | ~1.660 | ~810 |
| "leia o e-mail 2" | Chat | ~2.000 | ~945 |
| "me explica recursão em python" | Copilot | ~5.190 | ~4.930 |

### Atenção

- Quem tinha desligado alguma `EMAIL_*` em `/skills` precisa desligar `EMAIL_MANAGEMENT` de novo (a chave antiga fica órfã no banco, sem efeito).

### Documentação

`docs/skills.md`, `docs/arquitetura.md` (seção 5.7 e classificador), `docs/fluxos.md`, `docs/estrutura.md`, `backend/skills/README.md`, `backend/services/README.md`, `backend/docs/services/brain.md`, `backend/docs/core/config.md`.

### Validação

- `pytest tests -q -n auto`: todos passam, inclusive o teste do `/clip` que falhava na `DEV`. Novos: lista branca (categoria inventada fica fora do Chat, skill desligada some), timeout do classificador, exemplos no bloco de cada skill, roteamento das 15 frases do cartucho de e-mail.
- `ruff check .` limpo em `backend/` e `frontend/`.
- Ollama real (gemma2:2b, 8192 de contexto, 23%/77% CPU/GPU), 16 frases: com KEYWORD o classificador responde em **2–4 s** (na `DEV`: 6–10 s, e a 1ª estourou os 10 s). Sem KEYWORD (todas as productivity/web): 10–15 s, dentro dos 30 s. Acertos: 14 de 16.
- Erros que sobram (limite do gemma2:2b): "abre o spotify" no Chat vira `SCREEN_READ` (na `DEV` virava `APP_CONTROL`, bloqueado depois pelo `brain`); "qual a capital da França?" vira `WEB_SEARCH` (responde, só que pela busca).

## Correção: busca no vault do Obsidian (RAG) e alucinação sobre notas

**Data:** 2026-11-23
**Escopo:** Pelo Discord, "JARVIS acesse meu obsidian e leia a nota sobre o meu projeto OHMFLOW e me diga do que que ele se trata" virou uma descrição inventada ("sistema de hidrólise em micro-ondas"). O vault estava acessível; o RAG é que nunca trazia a nota. Vale para TUI, voz e ponte Telegram/Discord (todos passam por `get_vault_context`).

### Causas

| # | Causa | Efeito |
|---|-------|--------|
| 1 | `search_scored` / `search` chamavam `GET /search/simple/`. No plugin Local REST API essa rota é **POST**; o GET dá 404, que o `_send` lê como "nota não existe" | A Camada 2 (busca no vault) **sempre** voltava vazia |
| 2 | A consulta pegava as 4 primeiras palavras com mais de 3 letras | Virou `acesse obsidian leia nota`: o nome do projeto ficou de fora |
| 3 | O ranking era só o score do plugin | `System Boost - CHANGES.md` (que só cita "ohmflow") vinha antes das notas do OhmFlow |
| 4 | Sem nota no contexto, nada impedia o modelo de inventar; o prompt de sistema citava a tag `[MEMÓRIA DO VAULT — ...]`, mas o bloco real se chamava `[MEMÓRIA PESSOAL — ...]` | O modelo escreveu a tag e inventou o conteúdo |

### O que mudou

| Arquivo | Mudança |
|---------|---------|
| `backend/core/obsidian.py` | Busca por **POST** com timeout de 15 s (`SEARCH_TIMEOUT_S`; a 1ª busca com o índice frio passava de 5 s). `search_keywords()`: ignora palavras do pedido (`_REQUEST_WORDS`: acesse, leia, nota, obsidian, diga, sobre, projeto…), põe nome próprio/sigla (com maiúscula) primeiro e só ignora "jarvis" quando é chamado ("JARVIS, …"), não quando é o assunto. `_rank()`: caminho que cita as palavras > nota principal da pasta > score. `_main_note()`: se a pasta é o assunto (`🚀 Projetos/OhmFlow/…`), lê `OhmFlow.md`/`index.md`, a não ser que o nome da nota cite outra palavra da pergunta ("arquitetura" → `OhmFlow - 02 Arquitetura.md`). Busca com vários termos vazia → tenta só o principal. `asks_vault()`: detecta pedido explícito de nota/projeto/vault |
| `backend/services/brain.py` | Passa `vault_missing=True` quando o usuário pediu uma nota e o vault não trouxe nada |
| `backend/services/chat.py` | `vault_missing` → bloco `vault_not_found.md`. Temperatura 0,1 também quando há nota do vault ou o aviso de nota não achada |
| `backend/prompts/vault_not_found.md` | Novo: "não encontrei essa nota, qual o nome exato?", sem inventar. Escrito como instrução simples, sem tag — o gemma2:2b copiava o bloco com tag palavra por palavra |
| `backend/prompts/vault_memory.md` | Tag alinhada com o prompt de sistema: `[MEMÓRIA DO VAULT — nota]` |
| `backend/prompts/system_prompt.md` | Regra 6: sem bloco do vault, não leu nota nenhuma — nunca inventar conteúdo nem escrever a tag |
| `backend/tests/test_vault_search.py` | Novo (21 testes): POST, palavras do assunto, ranking, nota principal × nota do tema, nova tentativa, `asks_vault`, aviso e temperatura, flag no `brain` |

### Documentação

| Arquivo | Mudança |
|---------|---------|
| `backend/docs/core/obsidian.md` | Reescrito: ainda descrevia o `ObsidianMCPClient`/`uvx` (removidos em 19/11). Agora: cliente REST, busca POST e score negativo, as duas camadas do RAG passo a passo, aviso de nota não encontrada e como manter `_REQUEST_WORDS` |
| `backend/core/README.md` | Linha do `obsidian.py` atualizada; tirado `mcp_client` do exemplo de import e o "prepara o cliente MCP" |
| `backend/services/README.md` | `build_messages` inclui `vault_not_found.md` |
| `backend/docs/services/brain.md` | Passo 5 do pipeline com `vault_missing` |
| `docs/banco-de-dados.md` | Camada 2 descrita como está agora (assunto, POST, ranking, nota principal, aviso) |
| `docs/arquitetura.md` | Fluxo do Chat cita o aviso de nota não encontrada |

### Validação

- `pytest tests -q -n auto`: 1192 passaram. A única falha (`test_tui_tools.py::TestClipCommand::test_clip_bad_action_and_empty_history`) já falha na `DEV` sem estas mudanças.
- `ruff check .` limpo em `backend/` e `frontend/`.
- Vault real: a pergunta original agora lê `🚀 Projetos/OhmFlow/OhmFlow.md`; "arquitetura do OhmFlow" lê `OhmFlow - 02 Arquitetura.md`; "projeto System Boost" lê `System Boost.md`.
- Ollama (gemma2:2b): a resposta sobre o OhmFlow sai da nota (C99, Windows, SQLite, desfazer/refazer, instalador); nota inexistente → "Não encontrei nenhuma nota relacionada ao projeto Xyzabc no vault…".

### Pendente (fora deste escopo)

- O classificador estoura `TIMEOUT_API` (10 s) em toda mensagem: o gemma2:2b só cabe ~77% na VRAM e o prompt do classificador tem ~3,4 mil tokens. Toda mensagem cai em CHAT (skills não disparam pela ponte). O Ollama limita o gemma2 a 8192 de contexto, mesmo com o servidor em 32k.

## Refatoração do AGENTS.md: documentação dividida em `docs/`

**Data:** 2026-11-23
**Escopo:** O `AGENTS.md` tinha 493 linhas e misturava o essencial (rodar, testar, instalar, workflow) com regras detalhadas de backend, TUI, banco e alertas. Agora ele é um arquivo de entrada de 92 linhas, e o restante mora em `docs/`, um assunto por arquivo. Nenhuma regra foi alterada: o conteúdo foi movido como estava.

### O que ficou no `AGENTS.md`

| Seção | Observação |
|-------|------------|
| O que é este projeto | Resumo, cérebro, modos, repositório e dev |
| Mapa da documentação (`docs/`) | Tabela assunto → arquivo, com o aviso de ler o arquivo do assunto antes de alterar código |
| Instalação de dependências | venv, `requirements.txt` + `requirements-dev.txt`, `.env` na raiz, Ollama e plugin do Obsidian |
| Como rodar o projeto | `python main.py`, `--copilot` e `python -m services.brain` |
| Como rodar os testes | Suíte inteira (`-n auto`), só a feature e `ruff check .` |
| Workflow obrigatório de desenvolvimento | Os 10 passos, boas práticas e a regra de consultar o Obsidian primeiro |

### Para onde foi o resto

| Arquivo novo | Conteúdo que veio do `AGENTS.md` |
|--------------|----------------------------------|
| `docs/estrutura.md` | Árvore do repositório e "Modo instalado (`JARVIS_DATA_DIR`)" |
| `docs/regras-backend.md` | Logging, Ollama, Prompts, Threading, Sentidos (voz), Estado global e Configurações |
| `docs/banco-de-dados.md` | SQLite (`database.py`) e Obsidian (memória de longo prazo) |
| `docs/skills.md` | Contrato obrigatório e "Como criar uma nova skill" |
| `docs/tui.md` | Modos, Atalhos e comandos, Visual, Badge de skill e Testes da TUI |
| `docs/alertas.md` | Alertas, vigia de rede e Não Perturbe |
| `docs/agente-residente.md` | Agente residente e atualização automática |
| `docs/fluxos.md` | Fluxo de um comando de voz e de uma mensagem no Chat |
| `docs/variaveis-ambiente.md` | Bloco de variáveis do `.env` |
| `docs/personalidade.md` | Tom e personalidade do JARVIS |
| `docs/decisoes-arquiteturais.md` | Tabela de decisões e razões |

### Ajustes feitos no caminho

- Numeração do workflow: o passo "110" virou "10".
- Instalação e testes: `requirements-dev.txt` (pytest, pytest-xdist, ruff), `-n auto` e `--copilot`, que antes não estavam no `AGENTS.md`.
- Removida a lista "Principais pacotes do `requirements.txt`" (cópia parcial e desatualizada; a fonte é o próprio `requirements.txt`).
- `docs/estrutura.md`: a linha de `docs/` na árvore lista os arquivos novos.
- `docs/arquitetura.md`: o link para `CLAUDE.md` (arquivo local, ignorado pelo git, que não existe no CI nem em quem clona) passou a apontar para `AGENTS.md` e `regras-backend.md`. O teste `test_links_dos_docs_existem` achou esse link quebrado no CI.
- Os arquivos novos linkam entre si e para o `AGENTS.md`; o teste abaixo confere todos os links.

### Termos de Uso e Política de Privacidade (novos)

| Arquivo | Conteúdo |
|---------|----------|
| `docs/termos-de-uso.md` | 15 seções: escopo, licença MIT, requisitos e contas de terceiros, ações no PC (com confirmação), erros da IA, uso aceitável, serviços de terceiros, atualizações, chaves, sem garantia, limitação de responsabilidade, marcas, encerramento, lei aplicável e contato |
| `docs/politica-de-privacidade.md` | 12 seções: o que fica no PC (uma linha por dado), o que é local, o que sai do PC (uma linha por recurso e destino), recursos sensíveis, controles, retenção, segurança e direitos (LGPD) |

- Escritos a partir do código, não de um modelo genérico: fluxos conferidos em `listen.py`, `speak.py`, `weather.py`, `web.py`, `secrets_store.py`, `user_prefs.py`, `database.py` e `SECURITY.md`.
- A política diz abertamente: o **áudio de toda fala vai ao Google** com a voz ligada (antes da palavra de ativação); a **localização por IP usa `http://ip-api.com`** (HTTP, sem criptografia); os **logs não têm expurgo automático**; o `.env` e o JSON de reserva dos tokens são texto.
- `AGENTS.md` ganhou duas linhas no mapa da documentação (92 linhas). `docs/regras-backend.md` ganhou a seção **Privacidade**: nova integração externa ou dado novo no disco exige atualizar a política.
- Revisão jurídica: são textos-base para um projeto pessoal e de código aberto; se o JARVIS for distribuído amplamente, vale uma revisão de advogado.

### Testes

**Novo:** `backend/tests/test_agents_doc.py`: `AGENTS.md` com no máximo 150 linhas; seções essenciais e comandos de instalar, rodar e testar presentes; todo link do `AGENTS.md` e dos `docs/*.md` aponta para arquivo que existe; o `AGENTS.md` linka todos os 15 arquivos de `docs/`; nenhum deles está vazio.

## Lixeira do Gmail por pedido e Agenda por semana, mês e ano

**Data:** 2026-11-23
**Escopo:** Duas melhorias em cima do PR #78:
1. Pedir ao JARVIS para apagar um e-mail agora move a mensagem para a **Lixeira do Gmail**, depois de confirmação. Usa o mesmo escopo `gmail.modify`, sem mudança no Google Cloud.
2. Correção da Agenda. "Qual compromisso eu tenho essa semana?" respondia "Agenda livre hoje.", porque a skill só entendia dias. Agora ela entende semana, fim de semana, mês e ano.

### 1. E-mail para a Lixeira

| # | Mudança | Arquivos |
|---|---------|----------|
| 1 | `gmail.trash(ids)`: `POST /messages/{id}/trash` por mensagem. O Gmail esvazia a Lixeira sozinho em 30 dias, então dá para desfazer. Exclusão permanente continua sem existir no JARVIS (exigiria o escopo total `https://mail.google.com/`) | `backend/core/gmail.py` |
| 2 | Serviço `email_trash`. O que apagar vem **só da fala do usuário**: números da última lista mostrada ("apaga os e-mails 2 e 5") ou uma categoria clara ("as promoções", "as notificações de rede social"). Sem número nem categoria ("apaga meus e-mails"), pergunta quais e não arma nada. A confirmação (120 s, até 50 e-mails) lista assunto e remetente: **sim** move, **não** mantém. Depois de mover, os e-mails saem da lista vista (a numeração muda) | `backend/services/email_trash.py` (novo) |
| 3 | Skill `EMAIL_TRASH` (productivity: Chat, Copilot e ponte), com aviso `# ⚠️ ACESSO SENSÍVEL`, prompt próprio e exemplos no classificador. `EMAIL_ORGANIZE` ganha "NÃO use para apagar e-mails específicos" | `backend/skills/productivity/email_trash.py` (novo), `backend/prompts/skills/email_trash.md` (novo), `backend/prompts/skills/email_organize.md`, `backend/prompts/classify_intent.md` |
| 4 | `/email apagar <n…|promoções>` na TUI. A confirmação abre no `ConfirmScreen` | `frontend/app.py`, `frontend/commands.py` |

### 2. Agenda por período

| # | Mudança | Arquivos |
|---|---------|----------|
| 1 | `resolve_period(texto)` devolve o tipo de período (dia, intervalo ou próxima reunião), início, fim e rótulo. Períodos entendidos: **semana** (de hoje até domingo), **fim de semana**, **mês** (de hoje até o fim do mês), **ano** (de hoje até 31/12) e os próximos ("próxima semana", "semana que vem", "próximo mês", "mês que vem", "próximo ano"), que pegam o período inteiro. Palavras dentro de outras não contam ("ano" em "anota"). Sem período, vale o `resolve_day` de antes | `backend/core/google_calendar.py` |
| 2 | `events_range(início, fim)` pagina a API (`pageToken`, até 250 eventos); `events(dia)` passa a usá-la | `backend/core/google_calendar.py` |
| 3 | `format_range` agrupa por dia: `- **qua 25/11** · 09:00 Daily · 14:00 Dentista`, com o intervalo no cabeçalho ("3 eventos nesta semana (25/11 a 29/11)"). Um evento que começou antes do período (férias) entra no primeiro dia. Acima de 40 eventos, mostra "… e mais N" | `backend/core/google_calendar.py` |
| 4 | Skill `CALENDAR` usa o período; as palavras-chave do pré-filtro ganham mês, ano, fim de semana e marcado | `backend/skills/productivity/calendar_agenda.py` |
| 5 | O contexto da Agenda no Chat usa o mesmo período, com o dia em cada linha (`- qui 26/11 10:00–11:00 Reunião`). O prompt passa a dizer "Período consultado" | `backend/services/live_context.py`, `backend/prompts/calendar_context.md` |
| 6 | Prompt da skill e exemplos do classificador com semana e mês | `backend/prompts/skills/calendar.md`, `backend/prompts/classify_intent.md` |

### Documentação

- `AGENTS.md`: `google_calendar` com períodos, `gmail.trash`, `email_trash`, `/email apagar`.
- `docs/arquitetura.md`: Lixeira em 5.7 e nova seção 5.7.1, Agenda por período.
- `docs/integracoes-oauth.md`: Lixeira no Gmail e aviso para **não** marcar `https://mail.google.com/`.
- `backend/skills/README.md`: `EMAIL_TRASH` e o `CALENDAR` com períodos.

### Testes

**Novos:**
- `test_calendar_periods.py`: semana, próxima semana, fim de semana, mês, próximo mês, ano, próximo ano, dias como antes, "ano" dentro de "anota"; paginação e limite do `events_range`; agrupamento por dia, evento em andamento, lista vazia e longa; o caso do print ("qual compromisso eu tenho essa semana?") na skill e no contexto do Chat.
- `test_email_trash.py`: seleção por números e por categoria; frase vaga não apaga nada; só move depois do "sim"; "não" mantém; lista vazia busca antes; confirmação ocupada; erro do Gmail; não conectado; contrato da skill.

**Ajustados:**
- `test_gmail.py`: `trash` move cada mensagem e nunca chama exclusão; `delete` continua sem existir.
- `test_tui_tools.py`: `/email apagar 2 3`.
