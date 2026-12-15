# Suporte de parede para violão

Suporte de parede impresso em 3D para um **violão clássico Di Giorgio Tarrega**, com um protetor redondo de parede.
O violão fica pendurado **na vertical** pela mão (headstock), e a parte de cima do corpo encosta num protetor
revestido de EVA.

Status (13/12/2026): **pronto para imprimir**. Falta só confirmar a largura real do nut (pestana); veja "Pendências".

## Arquivos

| Arquivo | O que é |
|---|---|
| `suporte-violao.sc` | Modelo paramétrico do suporte (SolidCraft). **Fonte principal.** |
| `suporte-violao.step` / `.3mf` | Exportações do suporte (o 3MF está deitado na face da parede). |
| `protetor.sc` / `.3mf` | Protetor redondo de parede (fonte e 3MF de impressão). |
| `impressao.sc` | Mesa de impressão: as duas peças **linkadas** (não copiadas), deitadas e posicionadas. |
| `impressao.3mf` | **Arquivo para o fatiador**: as duas peças na mesa. |
| `impressao-suporte.stl`, `impressao-protetor.stl` | As mesmas peças em STL separado, na orientação de impressão. |
| `ferramentas/violao.py` | Gera um violão clássico simplificado (medidas **estimadas**) para simular o encaixe no SolidCraft. |

Se mudar `suporte-violao.sc` ou `protetor.sc`, abra `impressao.sc` (os links atualizam) e reexporte `impressao.3mf`.

## Eixos do modelo (suporte e protetor)

- Parede no plano **Y = 0**; a peça cresce para **+Y** (para fora da parede).
- **Z para cima**; X é a largura.

## Suporte: parâmetros (`suporte-violao.sc`)

| Parâmetro | Valor | Significado |
|---|---|---|
| `pw` × `ph` × `pt` | 60 × 110 × 6 | placa de parede (cantos R6) |
| `hs` | 80 | distância entre os 2 furos (z = ±40) |
| `screw_d` / `cs_d` | 4,5 / 9 | parafuso, escareado a 90° |
| `sw` | 30 | largura da haste (mesma espessura dos braços) |
| `Ls` | **63** | comprimento da haste até o início do "Y" (era 25 até a v4; aumentado para o violão ficar vertical) |
| `gap` | **56** | vão entre os braços = nut estimado (52) + 4 |
| `arm_w` | 15 | largura de cada braço (U externo ⌀86, mesmo centro do vão R28) |
| `t` | 15 | espessura dos braços |
| `Ly` | 75 | comprimento do braço inclinado |
| `a` | 15° | inclinação dos braços para cima |
| `bridge` | 20 | trecho sólido entre a haste e o fundo do vão |
| `ext` | 5 | extensão do braço sobre a haste (evita uma lasca fina na junção) |
| `edge_r` | 2 | arredondamento suave das bordas |

Arredondamentos: raiz da haste R8, junção haste/Y R5, curva de cima R30, curva de baixo R45 e bordas R2.

## Protetor: parâmetros (`protetor.sc`)

Disco ⌀`pd` = 40, profundidade `bd` = 15 mm, borda da frente R5 (`edge_r`) e **1 parafuso central** escareado ⌀4,5/⌀9.
Recebe EVA de ~2,5–3 mm na frente. Se o EVA for mais grosso, reduza `bd` na mesma medida.

## Instalação (medidas da simulação)

- O protetor fica **centrado no suporte, ~375 mm abaixo dele** (50 mm abaixo de onde começa o corpo do violão).
- Na simulação, o fundo do violão fica a **18 mm da parede** e a 0,5 mm do EVA, a ponta da mão a ~53 mm da parede,
  e não há interferência entre violão, suporte, parede e protetor.
- Medidas da simulação: nut a ~20 mm acima do centro da placa e o fundo do braço do violão a ~10 mm do fundo do vão.
  O braço simulado tem perfil quase plano; um braço real (em "C") entra mais fundo, então confira a folga do protetor
  ao montar.
- Física: o centro de massa do violão fica um pouco mais perto da parede que o ponto de apoio. Pendurado livre, ele tende
  a afastar a base ~2–4°. Então o protetor pode não encostar sempre; ele funciona como batente.

## Impressão

- Material: **PETG** (PLA deforma com carga contínua).
- Orientação: as duas peças deitadas na face da parede, como já estão no `impressao.3mf`.
- Camada de 0,2 mm, **4 paredes**, 5 camadas no topo e no fundo, preenchimento de 40% gyroid. Não precisa de brim.
- **Suporte de impressão: só a partir da mesa, limite de 45–50°.** A única parte suspensa é a de baixo do arco do U,
  dos dois lados da haste (~520 mm², 45–70°). Essa face fica virada para a parede, então as marcas não aparecem.
- Resistência: com o violão (~1,6 kg), a raiz da haste recebe ~1,5 MPa, contra ~15–20 MPa de adesão entre camadas
  no PETG (margem perto de 10×). Nessa orientação as camadas ficam perpendiculares à flexão, que é a direção mais fraca,
  por isso as 4 paredes importam.
- Material estimado: ~80–100 g no total.
- Forre os braços com feltro ou EVA fino para proteger o verniz da mão.

## Pendências

1. **Medir a largura do nut do Tarrega.** O valor de 52 mm foi estimado. Use `gap` = nut + ~4 e reexporte.
2. Opcional: medir a espessura do corpo e o perfil do braço para refinar a posição do protetor.

## Histórico

- **v1**: placa, haste, braços em "Y" com vão de 56 (o esboço original tinha 32, estreito demais para um clássico).
- **v2–v3**: tirada a borda (lip), haste fina como os braços, raio externo do U igual ao interno, curva mais suave.
- **v4**: bordas suavizadas com R2. Cinco variantes de estilo foram testadas e descartadas.
- **Simulação 1** (violão + parede): com `Ls` = 25 o violão pendia inclinado ~4°, e a mão e o corpo ficavam a ~1 mm da parede.
- **v5**: violão vertical. `Ls` 25 → 63, mais o protetor de parede (primeiro um bloco 80×50 com 2 parafusos, depois
  um disco ⌀40 com 1 parafuso).
- Mesa de impressão montada e exportada. A simulação foi apagada; ela pode ser refeita com `ferramentas/violao.py`.

## Notas técnicas (SolidCraft)

- Abrir o app com porta de controle: `open -a SolidCraft --args --control 7878`. Ponte: `node sketchboard/sc.mjs call <tool> '<json>'`.
- Ao mudar `Ls`, o `SlotSketch` (`sketch.slot.overall`) pode recalcular para o **lado errado** do arco, e o rasgo corta
  os braços fora. Correção: `sketch.edit SlotSketch`, apagar as curvas e refazer
  `sketch.slot.overall {p0:[0,"pt + Ls + bridge"], p1:[0,"pt + Ls + 200 mm"], width:"gap"}`.
  Depois, refaça os pontos de seleção dos arredondamentos que falharem com `timeline.edit {feature, set:{edges:[...]}}`.
- Em `solid.hole`, o escareado vai **no nível de cima** dos parâmetros: `type:"countersink", cs_diameter, cs_angle`.
- Em `occurrence.move`, ângulo numérico é em **radianos**; use `"90 deg"`. A primeira ocorrência inserida precisa de `move_grounded:true`.
- Ao mudar parâmetros, as seleções de aresta dos arredondamentos podem se perder; teste antes com `batch` e `dry_run`.
- A marca de face de impressão (`body.print_face`) **não é salva no .sc**: marque de novo antes de exportar com
  `lay_on_print_faces`. O `impressao.sc` não precisa disso, porque as peças já estão giradas.

### Refazer a simulação

```bash
python3 ferramentas/violao.py build > /tmp/build.json      # violão no referencial local (nut na origem)
python3 ferramentas/violao.py place 0 112.5 20 > /tmp/place.json   # vertical, posição da v5
node ../sketchboard/sc.mjs call batch @/tmp/build.json      # num design novo com o suporte inserido
node ../sketchboard/sc.mjs call batch @/tmp/place.json
```

Parede: `solid.box` 1400×30×1600 com centro [0,−15,−450]. Protetor: inserir `protetor.sc` e mover para z = −355.
Depois, rodar `inspect.interference`.
