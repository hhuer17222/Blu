# Blu — mod de 7SU-R (v1.2.23)

Mod do fangame **7SU-R** (RPG Maker 2003). Este repositório guarda **apenas os
arquivos novos/alterados** e as ferramentas usadas para gerá-los; o jogo base
não é incluído.

## Estrutura

```
tools/charset_builder.py   gerador de CharSets no estilo do jogo
sprites/specs/*.json       definição de cada personagem (cabeça em ASCII + cores)
sprites/CharSet/*.png      CharSets prontos para copiar para a pasta CharSet/ do jogo
sprites/preview/*.png      prévias ampliadas (não vão para o jogo)
```

## Como os sprites são feitos

Os sprites de mapa do 7SU-R seguem um padrão bem fixo:

| Item | Valor |
|---|---|
| Folha (CharSet) | 288×256, PNG indexado (≤256 cores) |
| Personagens por folha | 8 (4 colunas × 2 linhas) |
| Quadro | 24×32 px, 3 quadros de passo × 4 direções |
| Ordem das linhas | cima, direita, baixo, esquerda |
| Cor transparente | índice 0 da paleta, `#0189FF` (azul) |
| Estilo | chibi ~12×16 px, contorno preto `#010101`, 1–2 tons por cor |

O `charset_builder.py` pega um **corpo base de um CharSet do próprio jogo**
(garantindo proporção, ciclo de caminhada e contorno idênticos), troca as
cores de roupa/sapato e desenha por cima uma **cabeça nova** definida em ASCII
para 3 direções (a esquerda é o espelho da direita). Nos quadros de passo ele
detecta o "balanço" da cabeça do corpo base e move a cabeça nova junto.

### Formato do spec (`sprites/specs/*.json`)

- `base`: `sheet` (arquivo em `CharSet/` do jogo) e `slot` (0–7).
- `recolor`: cor do corpo base → cor nova (hex).
- `colors`: letra → cor usada nos desenhos ASCII.
- `head.up/right/down`: 32 linhas × 24 caracteres. `.` mantém o pixel do
  corpo base, `_` apaga (transparente), qualquer outra letra pinta com a cor
  correspondente.

### Gerar

```bash
python3 tools/charset_builder.py sprites/specs/akane.json \
  --game "/caminho/para/7SU-R v1.2.23" \
  --out sprites/CharSet/Akane.png --preview sprites/preview/Akane_x4.png
```

Até 8 specs podem ser passados de uma vez para preencher uma folha inteira.

## Instalar no jogo

1. Copie os PNGs de `sprites/CharSet/` para a pasta `CharSet/` do jogo.
2. No RPG Maker 2003 (ou editando o banco de dados via EasyRPG `lcf2xml`),
   aponte o gráfico do herói/evento desejado para a nova folha e o slot.

## Personagens

| Arquivo | Slot | Descrição |
|---|---|---|
| `Akane.png` | 0 | Exemplo original: garota ruiva de rabo de cavalo, uniforme verde-azulado (base: `Part4.png` slot 6) |
