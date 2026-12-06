# Análise de viés do Random Forest

## O que foi analisado

A pergunta é se o modelo erra de forma sistemática em algum tipo de lugar. Foram usadas as previsões oficiais do teste de 2023–2024 (22950 células-ano, 75 municípios), com o limiar padrão de 0.5, sem treinar nada de novo.

- **Recall:** fração dos eventos de supressão que o modelo aponta.
- **Falso positivo:** fração das células sem supressão que o modelo aponta mesmo assim.
- **AP dividido pela prevalência:** quanto o ranking é melhor que o acaso dentro do grupo. O AP sozinho não pode ser comparado entre grupos com prevalências diferentes.
- **Intervalo de 95%:** reamostragem de municípios inteiros (500 vezes), porque células vizinhas não são independentes.

Código: `src/vies.py`.

## Resultados por grupo

| Grupo | Células-ano | Prevalência | Recall (intervalo) | Falso positivo | AP / prevalência |
|---|---|---|---|---|---|
| Todo o teste | 22950 | 35.4% | 0.527 (0.472 a 0.575) | 0.242 | 1.58 |
| Sem supressão nos 3 anos anteriores | 9290 | 20.2% | **0.104** (0.077 a 0.135) | 0.059 | 1.36 |
| Com supressão nos 3 anos anteriores | 13660 | 45.8% | 0.653 (0.598 a 0.701) | 0.426 | 1.33 |
| Chuva média abaixo de 700 mm | 6704 | 42.4% | 0.515 (0.488 a 0.539) | 0.279 | 1.39 |
| Chuva média de 700 a 1100 mm | 7764 | 41.8% | 0.653 (0.571 a 0.691) | 0.390 | 1.42 |
| Chuva média acima de 1100 mm | 8482 | 24.0% | **0.341** (0.280 a 0.397) | 0.116 | 1.83 |
| Dentro de UC | 557 | 23.0% | **0.328** (0.209 a 0.373) | 0.058 | 2.32 |
| Fora de UC | 22393 | 35.7% | 0.530 (0.466 a 0.575) | 0.248 | 1.56 |
| Vegetação nativa de 10% a 25% | 8885 | 27.8% | 0.397 (0.345 a 0.447) | 0.206 | 1.55 |
| Vegetação nativa de 25% a 50% | 7177 | 38.0% | 0.597 (0.544 a 0.642) | 0.291 | 1.52 |
| Vegetação nativa de 50% ou mais | 6888 | 42.5% | 0.571 (0.504 a 0.636) | 0.246 | 1.50 |
| Grupo geográfico 2 | 4679 | 21.7% | **0.344** (0.268 a 0.406) | 0.128 | 1.80 |
| Grupo geográfico 1 | 4989 | 42.5% | 0.662 (0.540 a 0.707) | 0.342 | 1.47 |

![Desempenho por grupo](vies_grupos.png)

Todos os grupos, inclusive por tamanho do município, estão em `vies_grupos.csv`.

## O que os dados mostram

### 1. O modelo quase não enxerga supressão nova

É o viés mais forte. Em células sem supressão nos três anos anteriores, o modelo aponta só **1 em cada 10** eventos (recall 0.104), contra 65% nas células com histórico. Essas células ainda têm supressão em 20.2% dos casos. Para fiscalização, isso significa que o mapa serve para acompanhar onde a pressão já existe, **não para descobrir frentes novas**.

### 2. Um limiar único prejudica os grupos onde a supressão é menos comum

Áreas mais chuvosas, células dentro de UC e o grupo geográfico 2 têm recall bem menor (0.33 a 0.34), junto com menor prevalência e menos falsos positivos. Nesses grupos o ranking não é pior que o geral (AP / prevalência até maior). O problema está no corte de 0.5: os escores ali são mais baixos e poucos ultrapassam o limiar.

### 3. O mesmo escore não significa o mesmo risco em todo lugar

![Calibração por faixa de chuva](vies_calibracao.png)

Nas faixas intermediárias de escore, células de áreas secas (menos de 700 mm) tiveram mais supressão do que células chuvosas com o mesmo escore. Perto de 0.55, a taxa observada foi de cerca de 50% nas secas e 39% nas chuvosas. Comparar escores entre regiões pode, portanto, subestimar o risco relativo das áreas secas.

No total, o escore médio (0.411) é maior que a taxa observada (35.4%), efeito esperado do peso `balanced`. O Brier score do modelo é 0.206, contra 0.229 de prever sempre a prevalência.

### 4. Municípios

Em 2024, os mais subestimados entre os de maior taxa foram Canindé de São Francisco (4º pela taxa, 35º pelo escore) e Poço Redondo (2º e 27º), ambos grandes e de pouca chuva. Em 2023, porém, os casos mais extremos foram municípios chuvosos e pequenos, como Carmópolis (2º e 67º). **Não há um padrão regional estável** nos dois anos, e não se pode afirmar que o modelo subestima o sertão como um todo: o recall das áreas secas (0.515) é próximo do geral.

Entre os superestimados de 2024 estão Nossa Senhora Aparecida, Feira Nova, Pedra Mole, Poço Verde e São Miguel do Aleixo, com taxa observada de 8% a 18% e escores entre 0.40 e 0.46.

### 5. Tamanho do município

Municípios pequenos têm recall um pouco menor (0.459 contra 0.544 nos grandes), mas os intervalos se sobrepõem. **Não é conclusivo.**

## Fontes de viés nos dados

Estas são limitações conhecidas dos dados. O efeito de cada uma sobre os erros **não foi medido** aqui.

- O mapa só cobre células com vegetação nativa ≥ 10% no ano anterior. Municípios com pouca vegetação aparecem com poucas células e médias instáveis.
- O alvo vem de classificação automática de satélite. Na Caatinga, a vegetação seca pode ser confundida com área antrópica.
- O alvo é "qualquer pixel de supressão": um evento pequeno pesa igual a um grande.
- A versão do CNUC usada não traz as APAs maiores de Sergipe.
- Estradas, UCs e relevo são retratos atuais aplicados a todos os anos.
- Parte das células costeiras tem precipitação preenchida pelo vizinho mais próximo.

## Consequências e o que fazer

| Risco de uso | Mitigação possível (não testada) |
|---|---|
| Fiscalização concentrada onde já há histórico | Reservar parte do esforço para áreas sem histórico, com outra fonte de alerta (como o MapBiomas Alerta) |
| Áreas chuvosas e UCs parecem seguras | Usar o ranking dentro de cada região, ou limiares por região escolhidos em anos anteriores a 2023 |
| Escore lido como probabilidade | Calibrar o escore e apresentar como prioridade relativa |
| Comparação entre regiões distorcida | Calibrar por faixa de chuva e revisar os municípios subestimados |

O modelo deve apoiar a priorização, nunca decidir sozinho sobre uma área ou um responsável.

## Limitações desta análise

- Os grupos se sobrepõem (histórico, chuva e vegetação são relacionados) e foram examinados um por vez.
- As faixas de chuva são uma aproximação do clima, não os biomas oficiais.
- O grupo dentro de UC é pequeno (557 células-ano em 15 municípios).
- A análise usa o teste de 2023–2024: nenhum ajuste do modelo deve ser escolhido a partir destes resultados.
- Foi analisado o modelo oficial, não a versão com `min_samples_leaf` = 50.
