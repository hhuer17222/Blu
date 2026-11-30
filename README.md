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

### Nova aparência: NEET girl (opção 5)

| Escolha de aparência | Cena da rota do Jotaro |
|---|---|
| ![](docs/neet-escolha.png) | ![](docs/neet-cena.png) |

- Na escolha de aparência (Abdul no começo e salão da Aya), para garotas,
  "Chubby" virou **More... → Chubby / Shut-in**. Shut-in define a variável 28
  ("Player Graphic") como 5.
- Todos os 327 pontos do jogo que trocam gráfico pela aparência 3 ganharam uma
  versão para a 5 (roupas, banho, fantasias, epílogo adulto, quase morte,
  foto em grupo, rostos nas mensagens...).
- **Cenas** (inglês, como o resto do jogo), disparadas pelos eventos do próprio jogo:
  - *Hotel Stay*: noites ímpares = cena de romance; pares = uma de 12 cenas de
    "perdedora" (Joseph, Polnareff, Abdul, Iggy, garçom, karaokê, foto,
    ligação para casa, monólogos...).
  - Romance com **Jotaro ou Kakyoin**: em cada cena vale quem tem mais pontos de
    amizade (e está no grupo). 4 cenas para cada.
  - Confissão na noite antes da batalha final (ou no menu pré-batalha final).
  - Valentine próprio: chocolate "de obrigação" para todos, especial para o par.
  - Epílogo próprio, que muda conforme a confissão (e se o Kakyoin sobreviveu).
  - Conversas com os Cruzados: 1 em 3 vira uma conversa especial da NEET
    (3 versões por personagem, sorteadas).
  - Fome/sede: 1 em 3 rende uma fala extra dela.
  - **Chefes** (38 grupos): fala no começo da luta contra os delinquentes da
    escola, Tower of Gray, Polnareff (2 lutas), Kakyoin controlado, Dark Blue
    Moon, Forever, Wheel of Fortune, Ebony Devil, Rubber Soul, J. Geil, Empress,
    Justice/Enya, Lovers e a revanche contra Steely Dan, Cameo, Midler, The Sun,
    Death 13, Geb, Anubis, Mariah, Alessi, D'Arby (Atum), Pet Shop, Vanilla Ice,
    Hol Horse, DIO, os inimigos originais Joey e Vins, e os secretos Kira,
    Diavolo e Araki. The Sun, Death 13 e D'Arby têm mais uma fala com 50% de HP.
  - **Cutscenes** (23 momentos): enfermaria da escola, "por que você quer vir
    com a gente?", dormir na casa dos Joestar e a manhã seguinte, os médicos
    da Holly, a colegial gamer, o quarto (uniforme, "slacking"), o avião, o
    plano do navio, os 3 dias de mar, as roupas de banho do Polnareff, o
    ônibus para Varanasi, Calcutá, o presente do Kakyoin em Karachi, as
    mansões e os camelos da Arábia, o submarino, o Iggy, a revelação do
    Egito, as compras em Edfu, o café do D'Arby e o pôquer.
  - **Eventos**: cerejas do Kakyoin, cigarro do Jotaro, comida do Tonio,
    mal-estar e voltar ao uniforme.

| Sprites de mapa | Luta contra The Sun |
|---|---|
| ![](docs/neet-sprites.png) | ![](docs/neet-sun.png) |
- Arte derivada da garota "Short" do jogo (`tools/neet_assets.py`): rosto
  com 6 expressões, figura e foto; sprites de mapa redesenhados quadro a
  quadro (antena de cabelo, mechas soltas, moletom cinza com cordões, capuz
  nas costas) nas 12 variantes de roupa.
  `tools/ai_to_sprite.py` converte ilustração de IA para o estilo do jogo.

### Novo Stand jogável: Cream (Vanilla Ice)

| Escolha do Stand | Contra o Vanilla Ice |
|---|---|
| ![](docs/cream-escolha.png) | ![](docs/cream-vanilla.png) |

- **Como pegar:** no início, logo depois das explicações do Steel, aparece
  "...From somewhere in the dark, something is calling you." → **Answer it**
  → escolha a dificuldade → na cartomante, "Please select a Stand range" →
  **???** → Yes. (No jogo original a escolha manual de Stand só aparecia depois
  de zerar 2 vezes; o mod oferece o caminho do Cream já na primeira jogada.
  Quem já zerou 2 vezes usa o "skip personality evaluation" normal.)
- É um herói novo (82) montado a partir da protagonista do Red Garland
  (personalidade fria/distante): os ~170 pontos do jogo que dependem do Stand
  ganharam uma versão do Cream, com nome, golpes, animações e sprite trocados.
  O sprite de mapa é o Cream do próprio jogo (`jojo-stand4`, slot 0) e aparece
  nas cutscenes do Stand (o despertar no quarto, Rubber Soul, Brain Stem/Lovers,
  Torre do Relógio, escada do DIO, finais...). 20 páginas de evento ligadas ao
  Stand e 5 eventos em que o Red Garland era o padrão também foram cobertos.
- **Nome padrão "Utsuro"** ("vazio"). Atributos = média do Red Garland (Power S)
  com o Hino (Special S) e defesa 15% menor (nv. 50: ATK 198, DEF 95, SPI 268,
  AGI 238). Comparado aos outros 17 Stands, o Cream fica com 5 golpes que
  ignoram defesa (o Hino tem 9) e o único Requiem que acerta todos, por isso
  sem K.O.
- **Ride: voar dentro do vazio** (nível 5, o mesmo golpe "Ride" do Howlin'
  Wolf e do Wildhearts). A usuária entra no Cream, que vira a esfera do vazio
  (quadros do próprio jogo) e voa por cima de tudo, como o dirigível; o botão
  de ação pergunta se quer sair.

  ![Ride](docs/cream-ride.png)
- **Combate.** Neste jogo o alcance de um golpe é um atributo (Short, Middle,
  Long) e cada inimigo resiste diferente a cada um; os socos aplicam
  "Blowback". O Cream foi redesenhado em cima disso:

  | Nível | Golpe | Efeito |
  |---|---|---|
  | 1 | Void Bite | Short; causa Bleeding |
  | 3 | Cream | Short; **ignora defesa**; Weak |
  | 6 | Devour | Short; **absorve o HP** causado |
  | 8 | Cream II | Short; ignora defesa; Fear + Weak |
  | 5 | Ride | voa dentro do vazio (ver acima) |
  | 12 | **Into the Void** (novo) | esconde-se no vazio: estado "Void", recupera 15% HP/turno por 3 turnos |
  | 15 | Cream III | Short; ignora defesa; Fear + Weak + Bleeding |
  | 19 | Spit Out | **Middle**; arremessa o que o vazio engoliu |
  | 20 | Annihilate | Short; ignora defesa; 130 de poder |
  | 30 | Void Charge | **Long** (viaja pelo vazio); Fear |
  | 50 | Event Horizon | o "Requiem": poder 60, ignora defesa, Fear + Weak + Bleeding em **todos os inimigos** |

  As técnicas extras do Badge of Honor (sorteio de golpes) também valem para
  o Cream. Vazio ≥ 70: no início de algumas lutas o Cream ataca sozinho
  (fúria/Berserk).
- **O Vazio** (0–100): cresce a cada noite e a cada batalha e muda com
  escolhas. Libera 6 cenas noturnas (o Stand faminto, o aviso do Abdul, o
  Kakyoin, o Jotaro e a porta do banheiro, o sonho com a voz dourada do DIO, o
  Polnareff); nas outras noites há 6 cenas leves (a chave do quarto, as
  cerejas do Kakyoin, o gel do Polnareff, o Iggy dormindo ao lado do vazio...).
  Também decide o epílogo.
- **Inimigos**: Vanilla Ice (reconhece o "dom do DIO", mais se o Abdul morreu),
  DIO (tenta recrutá-la) e mais 13 chefes reagem ao Cream (Hol Horse, Rubber
  Soul, D'Arby, Death 13, Geb, Pet Shop, The Sun, Lovers, Dark Blue Moon...).
- **História** (11 momentos): as chamas do Abdul evitam o Cream; ela reconhece
  o Cream do Vanilla Ice quando nem chama nem faro o detectam; o juramento do
  Polnareff; os escombros ("ele não sabe que há dois"); o Iggy sangrando; a
  escada e o quarto do DIO (mudam com o Vazio); o caminho de traição; a luta
  no Tiger Balm Garden; "por que você quer vir com a gente?".
- 1 em 3 conversas com os Cruzados é sobre o Cream (2 versões por personagem).
- **Finais do Cream**: *Aliada do DIO* (desceu a escada), *Event Horizon*
  (Vazio ≥ 80 e aceitou o sussurro: some dentro do Cream), *A voz dourada*
  (Vazio ≥ 80), *Turno da noite* (40–79, apaga coisas para a Fundação
  Speedwagon) e *Paz oca* (< 40); mais desfechos se o Abdul sobreviveu ou o
  Kakyoin morreu. Com a aparência NEET, o epílogo dela vem primeiro.
- **Correções de história**: falas herdadas do Red Garland reescritas (soco no
  Rubber Soul → mordida do Cream, "braços" → boca, Red Burst/Gleam/Gale → Void
  Burst/Gleam/Gale, o grito do Stand → silêncio) e o Steel explica, na cena
  inicial, que existe outro Cream servindo o DIO.

### Extras

- **Baú no quarto inicial** (ao lado do pé da cama) com **99 Badges of Honor**.
  Usar uma pelo menu de itens ensina uma técnica de Stand extra sorteada.
  Abre uma vez só (interruptor 1302).

## Estrutura

```
tools/build_mod.sh         monta o mod completo a partir do jogo original
tools/battle_hud.py        painel do grupo em batalha (gera imagens + eventos)
tools/neet_assets.py       arte da NEET girl (derivada da garota "Short")
tools/neet_mod.py          opção de aparência 5 + cenas + romance
tools/ai_to_sprite.py      converte ilustração de IA para pixel art do jogo
tools/cream_assets.py      carta e tabela de golpes do Cream
tools/cream_mod.py         Cream como Stand jogável (herói 82) + Vazio + cenas
tools/extras_mod.py        extras (baú com 99 Badges of Honor no quarto inicial)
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
arquivos novos/alterados: `RPG_RT.ldb`, os mapas alterados, `EasyRPG.ini`,
imagens do painel e da NEET, CharSets). Para instalar, extraia o zip por cima da pasta do jogo (faça backup
do `RPG_RT.ldb` original) e abra com o EasyRPG Player.

O mod usa IDs novos, depois dos existentes: herói 82 (Cream), golpes 701–714,
estado 71 (Void), variáveis 3341–3351 (NEET), 3352–3359 (Cream) e 3360–3392 (painel),
interruptor 1301, eventos comuns 202–205 (NEET Confession, Night, Valentine,
Future), 206–207 (Cream Night, Future) e 208–209 (HUD Update/Cleanup), imagens 38–49, duas
páginas no fim de cada grupo de inimigos. Eventos originais alterados:
Hotel Stay (164), Pre-Decisive Battle (84), Valentine (19), Future (39),
Talk with X (86–91), Got Hungry/Thirsty (59/60), Cherry (106), Jotaro's
cigarette (63), Tonio's Food (147), Feeling Sickly (131), Change into Uniform
(43), mais páginas novas em 38 grupos de chefes e falas em 23 cutscenes.

## Sprites novos

Copie os PNGs de `sprites/CharSet/` para a pasta `CharSet/` do jogo e aponte o
gráfico do herói/evento desejado para a nova folha e o slot.

## Personagens

| Arquivo | Slot | Descrição |
|---|---|---|
| `Akane.png` | 0 | Exemplo original: garota ruiva de rabo de cavalo, uniforme verde-azulado (base: `Part4.png` slot 6) |
