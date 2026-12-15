# Organizador de manicure

Caixa/organizador impresso para: pinças (6), lixa de unha, grampos no saquinho, alicate de cutícula e esmalte.
Fase atual: **v3 — P2A ampliada (3 alicates, 5 lixas, 3 saquinhos) cortada em 3 fatias por 2 planos XZ no meio dos
vãos; 5 encaixes (E1–E5)** em `p2a-cortes.sc`. Aguardando o usuário escolher um para detalhar, fatiar e imprimir.

Board: `main` (scan, itens, folha de propostas, perguntas abertas).

## Arquivos
| Arquivo | O que é |
|---|---|
| `itens.sc` | Os 5 tipos de item em low-poly (10 corpos), com medidas do scan |
| `propostas.sc` | v0: P1–P6 lado a lado (X = k·260 mm), cada uma com a caixa + os itens encaixados (alicate ainda 107) |
| `p2a.sc` | v1 escolhida: P2A sozinha (as outras versões v1 foram apagadas a pedido; `build/gen2.py` ainda as gera) |
| `p2a-cortes.sc` | v3: E1–E5 montadas com itens (linha y=0, X = k·260) e explodidas sem itens (linha y=220) |
| `build/gen4.py` | Gera `build/v3_E1..E5.json` (um batch por versão, montada + explodida; usa helpers do gen2) |
| `build/gen3.py` | v2 (apagada): gerava `build/v2_D1..D5.json`; mantido como histórico |
| `build/gen2.py` | Gera `build/v1_<versão>.json`, um batch por versão |
| `build/gen.py` | Gera `build/itens.json` e `build/propostas.json` (batches do SolidCraft). Medidas e folgas ficam no topo |
| `build/scan_topview.py` | Lê o USDZ do Scaniverse (via `usdcat` → .usda), ajusta o plano da mesa, faz vista de cima texturizada em escala mm + mapa de altura |
| `renders/scan_topo_mm.png` | Vista de cima do scan com grade de 10 mm (fonte das medidas) |
| `renders/itens_iso.png`, `renders/P1..P6.png`, `renders/propostas_sheet.png` | Renders v0 |
| `renders/v1/P2A..P3D.png`, `renders/v1/v1_sheet.png` | Renders v1 (histórico) |
| `renders/v2/` | Renders v2 (histórico) |
| `renders/v3/E1..E5_cima/baixo.png`, `renders/v3/v3_todas.png` | Renders v3: montado + explodido, vista de cima e de baixo |
| `renders/validacao_medidas_1/2.png` | Medidas desenhadas sobre o scan (validadas pelo usuário) |
| `log.md` | O que funcionou / não funcionou neste processo (para melhorar o repo e comparar modelos) |

Reconstruir: `python3 build/gen.py`, abrir um design novo no SolidCraft e rodar `batch {"path": ".../build/propostas.json"}`.

## Medidas (itens)
Fonte: scan Scaniverse `tools/sketchboard/boards/main/uploads/20261215-152836-Scaniverse_2026-12-15_152726.usdz`
(metros, Y-up, textura 8k). Comprimentos/larguras lidos na vista de cima texturizada (±2 mm); alturas do mapa de altura
(o mesh é liso demais para peças finas: alturas < 10 mm são estimativa).

| Item | Medida usada (mm) | Fonte | Estimado? |
|---|---|---|---|
| Lixa | 175 × 19 × 4 | scan 173 × 19 ; espessura típica | validado pelo usuário |
| Pinça (×6) | 95 × 10, deitada 6 alto (hastes abertas), em pé 8 de espessura | scan 89–94 | validado |
| Esmalte | corpo 26 × 26 × 45 + tampa Ø16 × 20 = 65 total (furo 30×30 R6) | scan ~28 de lado, 64 de altura | validado |
| Grampos (saquinho) | 92 × 48 × 10 | scan 92 × 46–48 × 9.8 | validado |
| Alicate de cutícula | **111** comprimento, 85 aberto (mola), 12 espessura, cabeça 16–22 | scan 111 × 85 (v0 usava 107, corrigido na v1) | validado |

Folga padrão por lado: **1.5 mm** (bolso = item + 3).

## Propostas (todas cabem na mesa 220×220 da Ender-3 V3 KE)
| # | Estilo | Tamanho (mm) | Volume sólido | Prós | Contras |
|---|---|---|---|---|---|
| P1 | Bandeja com rebaixos, tudo deitado; esmalte em pé num furo de 14 | 195×186×16 | 289 cm³ | vê tudo de uma vez, baixa, cabe em gaveta | ocupa quase a mesa toda; bloco maciço (ocar por baixo) |
| P2 | Tudo em pé (porta-lápis), 3 furos de esmalte | 173×53×60 | 276 cm³ | menor área, pega rápido | lixa fica 118 mm pra fora; alicate em pé precisa de fenda de 88 |
| P3 | Degraus: alicate + grampos deitados na frente, lixa/pinças/2 esmaltes em pé atrás | 150×154×55 | 330 cm³ | equilíbrio: itens largos deitados, finos em pé | mais complexa; bloco traseiro maciço |
| P4 | Estojo com tampa (paredes 2.4, divisórias), tudo deitado | 190×183×33 (+tampa) | 139 + 107 cm³ | fechado (pó), portátil, imprime rápido | maior; tudo deitado = esmalte deitado |
| P5 | Redondo Ø118, tudo em pé | Ø118×60 | 476 cm³ | bonito, compacto, gira | mais material; pinças em 2 fileiras |
| P6 | Modular: 5 caixinhas soltas | maior 92×114×20 | ~95 cm³ total | flexível, imprime peça por peça, menos material | escorrega se não estiver numa gaveta |

Checagens feitas: `inspect.interference` em `propostas.sc` → **0 sobreposições** (71 corpos). A 1ª rodada achou 12: as 6
pinças em pé não cabiam lado a lado nos copos de 40/36 mm de P3/P5 → agora 2 fileiras de 3.

## v3: P2A cortada no meio dos vãos (`p2a-cortes.sc`)
Bloco 187×83×62 (era 177×58), cantos R10, borda R3 (aplicada antes do corte). Dois cortes paralelos ao plano XZ (verde):
**y=20** (meio da fileira da frente, y 5–35) e **y=58** (meio da de trás, y 38–78) → 3 fatias Frente / Meio / Trás; abrir
expõe metade de cada bolso para limpar.

| Bolso | Tamanho (mm) | Piso | Cabe |
|---|---|---|---|
| Alicates | 88×40 | 12 | **3 alicates** em pé (espaçados 12,5) |
| Lixas | 22×40 | 12 | **5 lixas** (passo 8) |
| Grampos | 51×40 | 12 | 3 saquinhos |
| Pinças | 64×24 | 12 | 6 pinças |
| Esmaltes | 3 × 30×30 | 32 | 3 esmaltes |

| Versão | Encaixe | Peças | Tamanho (mm) | Notas |
|---|---|---|---|---|
| E1 Ímãs | ímãs 6×3 (furos Ø6,2×3,2 nas duas faces; 3 no corte 1, 2 no corte 2) + pinos Ø4 nas laterais (furo Ø4,4) | 3 + 10 ímãs | 187×83×62 | abre puxando; mais simples de usar; precisa comprar ímãs |
| E2 Bandeja | fatias soltas dentro de uma bandeja com aba de 10 (folga 0,3) | 4 | 192×88×64 | encaixe "de baixo"; sem nada no corte |
| E3 Cauda | 4 caudas de andorinha no piso (macho no Meio, fêmea aberta embaixo com tampa de 2); folga 0,29 / emendas 0,2 | 3 | 187×83×62 | Frente e Trás saem para cima; nada visível por fora |
| E4 Trilhos | 2 trilhos T soltos em canais T sob as 3 fatias (folga 0,3); desliza as fatias em Y | 5 | 187×83×62 | encaixe de baixo; fatias alinhadas pelos trilhos |
| E5 Base + anel | bandeja com aba de 6 + anel de 2,2 que entra num degrau de 2,5×8 em volta do topo | 5 | 192×88×64 | encaixe de baixo **e** de cima (como pedido "um embaixo e outro"); anel esconde as emendas |

Checagens: 5 lotes ok (140 corpos), `inspect.interference` → **0**; `inspect.clearance` nas peças que encaixam: contatos
de 0 mm só de apoio (fatias no corte do E1, fatias na bandeja, flange do trilho, anel no degrau); emendas do E3 0,2;
folgas laterais 0,29–0,3. Todas cabem na mesa 220×220.

## v2: P2A desmontável (apagada; histórico)
Base: P2A (177×58×62, cantos R10, borda R3, bolsos arredondados). Folgas: peças que encaixam soltas 0,4 mm/lado,
copos 0,3, cauda de andorinha 0,25 normal, emenda 0,2.

| Versão | Como desmonta | Peças | Tamanho (mm) | Notas |
|---|---|---|---|---|
| D1 Cuba + rack | cuba lisa (parede 2) + rack que sai inteiro: tampa vazada de 4, espinha, 2 laterais, piso de 3, pedestais | 2 | 177×58×62 | cuba sem cantos internos = lava fácil; rack aberto enxágua fácil |
| D2 Copos | bloco + 7 copos de parede 1,2 pendurados por uma aba de 1,2 num rebaixo (fica rente ao topo) | 8 | 192×67×62 | tira só o copo sujo; bloco fica 15/9 mm maior |
| D3 Manga + base | manga sem fundo levanta da base; base tem ressalto de 5 e pedestais que entram nos furos | 2 | 181×62×65 | a sujeira fica na base plana; manga é só um tubo |
| D4 Módulos | frente (pinças + esmaltes) desce sobre 2 caudas de andorinha da peça de trás (alicate, lixa, grampos); tampa de 4 mm esconde o encaixe | 2 | 177×69×62 | cada módulo vai inteiro na pia; encaixe pode prender se a impressão sair larga |
| D5 Casca + inserto | casca lisa + inserto de copos de 1,6 pendurados numa placa de 3 | 2 | 177×58×62 | parecida com D1, mas copos fechados (sujeira fica no copo, não na casca) |

Checagens: 5 lotes ok, timeline sem erros, `inspect.interference` 82 corpos → **0**; `inspect.clearance` nas peças que
encaixam: contato só de apoio (fundo/aba), emenda do D4 com 0,2 mm. Corrigido no caminho: borda R3 numa parede de 2 mm
virou meia-cana e baixou a casca 0,2 mm (→ R1,5); D4 saiu com 206 de largura (espaçamento aplicado em X também); emenda e
topo da cauda do D4 encostados (0 mm → 0,2 e 1 mm).

## v1: 4 versões de P2 e de P3 (apagadas; histórico)
| Versão | Estilo | Tamanho (mm) | Volume | Notas |
|---|---|---|---|---|
| P2A | Arredondado: bloco R10, borda R3, bolsos com cantos arredondados | 177×58×62 | 352 cm³ | o mais "produto"; maciço (infill) |
| P2B | Aberto: tubos de 1,6 mm, alturas por item (lixa 74, alicate 58, esmalte 30) numa base de 3 mm | 170×52×74 | 80 cm³ | o mais leve e rápido de imprimir; visual "skyline" |
| P2C | Fechado no topo: base oca (parede 2) + tampa vazada removível de 3 mm apoiada num ressalto; pedestais p/ pinças e esmaltes | 175×56×64 | 172 + 7 cm³ | topo limpo; 2 peças planas; fácil de limpar |
| P2D | Inclinado: alicate/lixa/grampos a 15° para trás, borda chanfrada 3 | 177×73×62 | 517 cm³ | pega mais fácil; mais fundo; mais material |
| P3A | Arredondado + entalhes para dedo (Ø26) na frente dos bolsos | 150×158×55 | 327 cm³ | entalhe ajuda a tirar o alicate e o saquinho |
| P3B | Aberto: bandeja de parede 1,8 + tubos atrás (lixa 75, pinças 60, esmaltes 32) | 150×155×75 | 95 cm³ | leve; o mais rápido |
| P3C | Fechado: tampa de 3 mm encaixada num rebaixo sobre a bandeja da frente, com puxador | 150×158×55 | 352 + 49 cm³ | protege alicate/grampos do pó |
| P3D | Inclinado: lixa e pinças a 15°, fundo dos bolsos da frente arredondado (R4) para o item deslizar | 166×176×55 | 469 cm³ | mais largo; o fundo arredondado pede bolsos 5,5 mm maiores |

Checagens: 8 lotes ok, timeline sem erros, `inspect.interference` com 90 corpos → **0 sobreposições**. A 1ª rodada achou 5:
cantos R6 dos bolsos de P3A/C invadiam os cantos do alicate (com 1,5 mm de folga o raio máximo é 5,1 → R4); o fundo
arredondado de P3D invadia o alicate e os grampos (bolsos 2 mm maiores); o alicate de P2D estava coplanar ao fundo
inclinado (erguido 0,2 mm). Tudo cabe na mesa 220×220.

## Em aberto
- Escolher E1–E5. "Tamanho em verde": as marcações nunca chegaram ao board; interpretado como o plano de corte verde.
- E1: confirmar ímãs disponíveis (6×3 mm assumido; furo 6,2×3,2).
- Alicate em pé com a ponta para baixo: conferir se a altura (111 + piso 12) incomoda; bolso pode ganhar divisórias.
- Antes de imprimir a escolhida: testar a folga com uma peça pequena (20 mm de cauda do E3, um trecho de trilho do E4).
- P2C: o ressalto que segura a tampa vazada é um balanço de 2,5 mm a 90° → na versão final, chanfro de 45° por baixo.
- Versões maciças (A, D): conferir tempo/filamento fatiando (infill 15%) antes de decidir; ocar se ficar pesado.
- Detalhes finais da escolhida: chanfro 0,6 na base (pé de elefante), chanfro/raio na boca dos furos, gravar nome.
- Quantos esmaltes (P2 tem 3 furos, P3 tem 2).

## Histórico
- v0 (2026-12-15): itens low-poly do scan, 6 propostas, checagem de interferência.
- v1 (2026-12-15): medidas validadas no board (alicate 107→111); usuário escolheu P2 e P3; 4 versões de cada.
- v2 (2026-12-15): usuário escolheu P2A; outras v1 apagadas; 5 versões desmontáveis para limpar (D1–D5).
- v3 (2026-12-15): v2 apagada; P2A ampliada (3 alicates, 5 lixas) cortada em 3 fatias no meio dos vãos; 5 encaixes E1–E5.
