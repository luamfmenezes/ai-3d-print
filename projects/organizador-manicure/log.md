# Log do processo: organizador de manicure

Modelo: **Claude Opus 5.5** (`claude-opus-5-5`), Claude Code, 2026-12-15. Tarefa: a partir de um scan com vários itens,
modelar os itens em low-poly com medidas reais e propor ≥5 formas de organizar. Este log existe para melhorar o repo
e para comparar com outro modelo fazendo a mesma tarefa.

## Linha do tempo (resumo)
1. Li as skills `how-to-handle-measures` e `sketchboard`; conferi board (localhost:4747) e SolidCraft (porta 7878) no ar.
2. `generate_preview_from_mesh.py` no USDZ → só vistas sombreadas sem cor: dava para ver a mesa (~1 m) mas não os itens.
3. Descompactei o USDZ: tem `texgen_0.jpeg` (8k) → os itens aparecem bem na textura, mas sem escala.
4. Escrevi `build/scan_topview.py`: usdcat → .usda, parse de pontos/faces/UV, RANSAC do plano da mesa, rotaciona para
   Z-up, rasteriza vista de cima **com textura** em 0.25 mm/px com grade de 10 mm + mapa de altura. Isso resolveu:
   todas as medidas em planta saíram da imagem com ±2 mm.
5. Gerador Python (`build/gen.py`) → JSON de batch. Itens primeiro (`itens.sc`), depois as 6 propostas num design só.
6. `inspect.interference` achou 12 sobreposições reais (pinças não cabiam nos copos de P3/P5) → corrigi para 2 fileiras.
7. Renders por proposta com câmera apontada (`screenshot camera`), folha montada com PIL, tudo no board `main`.

## O que funcionou bem
- **Vista de cima texturizada e em escala do scan.** De longe a coisa mais útil. Para objetos pequenos sobre uma mesa,
  o mesh é ruim (12k triângulos para 1 m²) mas a textura é ótima. Vale virar ferramenta do repo
  (`tools/helpers/scan_topview.py`, ver "Sugestões").
- **Plano da mesa por RANSAC + SVD**: deixa a vista realmente ortogonal; alturas relativas à mesa ficam corretas.
- **Gerar os batches por script** em vez de digitar comandos: as 6 propostas são ~180 passos; mudar uma folga é editar
  uma linha e rodar de novo. O script também documenta o layout (cada bolso tem nome).
- **Itens dentro de cada proposta + `inspect.interference`**: pegou um erro real de layout que no render passava
  despercebido (pinças sobrepostas parecem só "apertadas"). Recomendo sempre: modelar o conteúdo junto da caixa.
- `solid.box` com `operation: cut` + `targets` para bolsos: rápido e nunca corta os itens por engano.
- Alicate como polilinha em plano `{origin, x_dir, y_dir}`: mesmo perfil serve deitado e em pé, só muda o plano.
- `expect: {bodies}` no batch: confirma o resultado sem outra chamada.

## O que não funcionou tão bem
- **Resposta do `batch` é enorme** mesmo com `verbose:false` (1 item por passo; ~180 passos ≈ 60 KB no contexto).
  Contorno: rodar pelo `sc.mjs call batch` no Bash e filtrar o JSON com Python. Sugestão: o `sc.mjs` ganhar um modo
  `--summary` (ok, erro, expectation, só os últimos N resultados).
- `python3 -I` (recomendado para dados baixados) desliga o site-packages do usuário → sem numpy. Usei python normal
  com o script fora da pasta dos dados.
- `generate_preview_from_mesh.py` ignora textura: para scans de objetos pequenos não serve para medir.
- Altura de peças finas (< 10 mm) no scan não é confiável (mesh suaviza). Usei valores típicos e marquei como estimado.
- Loop de screenshots no zsh: `set -- $spec` não divide palavras no zsh → falha silenciosa. Usar função com argumentos.
- `file.new` / comandos que trocam de tab via bridge: "requires the design tab to be active". Para editar o outro tab
  usei `timeline.redefine` em vez de recriar.
- Renders por proposta mostram pedaços das vizinhas (espaçamento 260 mm). Melhor: esconder os outros corpos
  ou espaçar mais (400 mm), ou um design por proposta.
- Volumes "sólidos" de P1/P2/P3/P5 são altos (blocos maciços): para comparar tempo de impressão de verdade, seria melhor
  fatiar (OrcaSlicer CLI) cada proposta. Não fiz nesta fase.

## Validação das medidas no board (2ª rodada, pedida pelo usuário)
- Desenhei cada medida (linhas A–I) sobre a vista de cima do scan com `mark_image.py` + lista J–N das alturas.
- **Achou um erro meu**: alicate 111 mm, não 107. Na 1ª leitura o recorte da vista terminava em y=-330 e cortava a
  ponta do cabo. Lição: antes de medir, conferir que o recorte contém o objeto inteiro (margem de 10–20 mm).
- Desenhar a medida em cima da imagem obriga a fixar pontos exatos — mais rigoroso do que "ler de olho na grade".
  Deveria ser o passo padrão logo após medir, não só quando o usuário pede.
- `mark_image.py` sobrepõe etiquetas quando as linhas são próximas: separar em 2 imagens resolveu.

## v1: 4 versões de P2 e P3 (pedido: "mais profissionais", arredondamentos, fechado, aberto)
- Antes de gerar, testei os passos arriscados num `batch` com `dry_run: true` (retângulo arredondado + filete na borda +
  bolso + filete côncavo no fundo + corte inclinado num plano YZ). Tudo passou → gerei as 8 com confiança. Muito barato.
- Um lote por versão (8 lotes) em vez de um gigante: uma falha (filete de P3A) não desfez as outras. Script runner no zsh
  que só imprime ok/erro/contagem de corpos: o contexto ficou limpo (lição do v0).
- Falha 1: filete na borda da frente de P3 depois de unir o bloco → "o arredondamento sai da face": a cadeia tangente
  passava pela junção. Correção: arredondar a bandeja **antes** de unir o bloco. Regra geral: arredondar cada sólido
  antes das uniões que criam cantos internos.
- Falha 2 (pega pela interferência, não pela imagem): raio de canto do bolso vs folga. Com folga c por lado, o canto do
  item fica livre só se R ≤ c·√2/(√2−1) ≈ 3,4·c (c=1,5 → R ≤ 5,1). R6 invadiu. Vale pôr essa fórmula na skill.
- O fundo arredondado (filete côncavo) também come a folga: bolso precisa de folga ≥ R do fundo.
- Item exatamente encostado numa face inclinada gera sobreposição numérica (0,04 mm³): erguer 0,2 mm.
- `file.new` sem `new_tab` troca o `document_id` do tab → o runner precisou do id novo (`document.list`).
- Itens inclinados: o mesmo truque do alicate (polígono num plano `{origin,x_dir,y_dir}`) serve para qualquer caixa
  girada; `yz_prism` + `tilt_rect` resolveram lixa, grampos e pinças a 15°.

## v2: P2A desmontável (5 versões)
- Pedido "limpa o contexto": não dá para eu limpar a minha conversa (`/clear` é do usuário); interpretei como limpar o
  espaço de trabalho (P2A sozinha em `p2a.sc`, apaguei o .sc das outras v1 e os JSON delas, fechei os tabs antigos) e
  avisei. README/log garantem que um `/clear` não perde nada.
- Cada versão gerada duas vezes no mesmo lote: montada com itens (para interferência) e explodida sem itens (para
  render). Nomes da cópia explodida trocados por substituição de texto no JSON ("D1 " → "D1x ").
- `inspect.interference` = 0 não basta para peças que precisam soltar: rodar `inspect.clearance` nos pares que encaixam.
  Pegou 2 contatos de 0 mm no D4 (emenda e topo da cauda) que travariam/apoiariam duplo. Regra: toda face que desliza
  precisa de folga explícita.
- Filete na borda de parede fina: R maior que a parede transforma a borda em meia-cana e baixa a altura (R ≤ parede − 0,5).
- Ao reaproveitar uma função de layout com um parâmetro de "gap", conferir onde ele é usado: o gap das fileiras também
  abria os vãos em X (D4 com 206 mm). A medida (`measure` com bbox) pegou na hora.
- Render explodido: câmera do lado oposto (yaw + π) esconde a fileira montada que fica na frente.
- `file.new` no tab muda o `document_id` → runner pega o id ativo via `document.list` automaticamente.

## v2 → v3: marcações do usuário não chegaram
- Usuário disse que marcou em vermelho/verde no board; `cli.mjs list` e scene.json não tinham nada novo (último PUT
  16:08). Em vez de adivinhar, perguntei com uma imagem de planos de corte A/B/C feita no SolidCraft (placas
  translúcidas sobre a P2A) — mais claro que desenhar setas numa foto.
- Sugestão: o board mostrar "salvo/desconectado" para o usuário perceber quando o desenho não sincronizou.

## v3: cortes no meio dos vãos (5 encaixes)
- Requisito ficou claro só na 3ª mensagem ("dois cortes no sentido do plano verde, no meio dos vãos"): a imagem de planos
  translúcidos A/B/C no board serviu de vocabulário comum (o usuário respondeu com "plano verde").
- `solid.split_body` com `keep_name_at` + `body_name` dá nomes previsíveis às fatias → dá para escrever os encaixes (cortes
  e joins por nome) no mesmo lote. Fazer o filete da borda **antes** do corte.
- Explodido: gerar o mesmo lote numa segunda linha (y=220), renomear por substituição de texto e `solid.move` por fatia.
- `expect.bodies` do batch conta o documento inteiro, não só o lote → passar o total acumulado (deu "mismatch" falso).
- `inspect.clearance` só lista pares com `clearance` > 0 (ex. 0.35) e `nearest`; sem isso volta vazio. Contatos de 0 mm
  de apoio (peça sobre bandeja, flange do trilho) aparecem como "near" e precisam ser lidos um a um.
- Câmera do screenshot: o `target` não cai no centro da imagem com yaw/pitch grandes; precisei de 2 tentativas para
  enquadrar cada versão. Vistas de baixo são necessárias para mostrar encaixes no piso (E3, E4).

## Sugestões para o repo
1. Promover `build/scan_topview.py` a `tools/helpers/scan_topview.py` (com `--crop`, `--grid`, `--res`) e citar na skill
   `how-to-handle-measures` seção 4: "scan de objetos sobre mesa → vista de cima texturizada".
2. `sc.mjs call ... --summary` para batches grandes.
3. Padrão de projeto "organizador": `build/gen.py` + itens em cada proposta + `inspect.interference` como critério.
4. Skill de medidas: tabela de medidas típicas de objetos comuns (lixa 178×19, esmalte ~26×26×65, etc.) para o caso
   em que o scan não resolve a espessura.

## Métricas para comparação
- v3: 5 versões, 140 corpos (inclui explodidas), 5 lotes ok de primeira, 0 reconstruções; interferência 0; folgas 0,2–0,3.
- v2: 5 versões desmontáveis, 82 corpos, 3 reconstruções completas (largura do D4, emenda, topo da cauda); interferência 0; folga mínima nas emendas 0,2.
- v1: 8 versões, 90 corpos, 8 lotes + 1 dry-run; falhas de construção 1 (filete); interferências 5 → 0.
- Itens modelados: 5 tipos / 10 corpos. Propostas: 6. Interferências finais: 0 (1ª rodada: 12).
- Perguntas ao usuário: 0 bloqueantes; 3 abertas no board (quantidades, onde fica, qual proposta).
- Chamadas SolidCraft: ~15 (2 batches grandes). Arquivos: itens.sc, propostas.sc, gen.py, scan_topview.py, renders.
