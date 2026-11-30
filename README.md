# Blu — mod de 7SU-R (v1.2.23)

Mod do fangame **7SU-R** (RPG Maker 2000 v1.61, sem patches). Este repositório guarda **apenas os
arquivos novos/alterados** e as ferramentas usadas para gerá-los; o jogo base
não é incluído.

## Recursos do mod

### Grupo visível na batalha (estilo Persona 2)

![HUD em batalha](docs/hud-easyrpg.png)

- Retrato de cada membro do grupo (rosto do próprio jogo) com barras de HP e SP,
  dois de cada lado da tela, deixando o centro para os inimigos.
- Quem perdeu HP é empurrado para fora com tom vermelho e volta deslizando;
  quem está nocauteado fica cinza; HP baixo deixa a barra vermelha.
- O protagonista usa o rosto escolhido pelo jogador (interruptor 359 + variável 28).
- Atualiza no início da batalha e no começo de cada turno. O RPG Maker 2000 só
  roda cada página de evento de batalha uma vez por turno, então não é a cada golpe.
- Ordem dos retratos: o RM2000 não informa "quem está no espaço N do grupo";
  o protagonista vem primeiro e os demais seguem a ordem de ID dos heróis.

**Requer EasyRPG Player.** O `RPG_RT.exe` (RPG Maker 2000) não desenha imagens
durante batalhas. O mod inclui um `EasyRPG.ini` que liga os comandos de imagem
do RPG Maker 2003 no EasyRPG. No `RPG_RT.exe` o jogo continua funcionando,
só sem o painel.

## Estrutura

```
tools/build_mod.sh         monta o mod completo a partir do jogo original
tools/battle_hud.py        painel do grupo em batalha (gera imagens + eventos)
tools/shot.sh              roda o EasyRPG sem tela (Xvfb) e tira prints para teste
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

## Montar o mod

Precisa do `lcf2xml` da [liblcf](https://github.com/EasyRPG/liblcf) (EasyRPG):

```bash
git clone --depth 1 https://github.com/EasyRPG/liblcf.git
```

```bash
cmake -S liblcf -B liblcf/build -DCMAKE_BUILD_TYPE=Release -DLIBLCF_ENABLE_TESTS=OFF
```

```bash
cmake --build liblcf/build -j8
```

Depois, a partir de uma cópia **intacta** do 7SU-R v1.2.23:

```bash
tools/build_mod.sh "/caminho/7SU-R v1.2.23" out liblcf/build/lcf2xml
```

Gera `out/game/` (jogo já modificado) e `out/blu-mod-patch.zip` (só os
arquivos novos/alterados: `RPG_RT.ldb`, `EasyRPG.ini`, `Picture/hud_*.png`,
CharSets). Para instalar, extraia o zip por cima da pasta do jogo (faça backup
do `RPG_RT.ldb` original) e abra com o EasyRPG Player.

O mod altera o banco de dados com IDs novos, sem mexer nos existentes:
variáveis 3341–3373, interruptor 1301, eventos comuns 202 (HUD Update) e
203 (HUD Cleanup), imagens 38–49 e duas páginas novas no fim de cada grupo
de inimigos.

## Sprites novos

Copie os PNGs de `sprites/CharSet/` para a pasta `CharSet/` do jogo e aponte o
gráfico do herói/evento desejado para a nova folha e o slot.

## Personagens

| Arquivo | Slot | Descrição |
|---|---|---|
| `Akane.png` | 0 | Exemplo original: garota ruiva de rabo de cavalo, uniforme verde-azulado (base: `Part4.png` slot 6) |
