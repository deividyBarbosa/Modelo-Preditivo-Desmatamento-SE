# Explicabilidade do Random Forest

## O que foi analisado

O modelo explicado é o Random Forest oficial do Check-in 3 (parâmetros padrão e `class_weight="balanced"`), treinado em 1990–2022. As previsões reproduzidas para o teste de 2023–2024 são idênticas às salvas e mostradas no painel.

A análise tem três níveis:

1. **Quais variáveis importam** para o acerto: importância por embaralhamento (Check-in 3).
2. **Como o escore muda** quando uma variável muda: dependência parcial.
3. **Por que um município recebe o escore que recebe:** decomposição do escore.

Código: `src/explicabilidade.py`.

## 1. Quais variáveis importam

Queda no AP ao embaralhar cada variável no teste: supressão nos vizinhos 0.061, supressão média em 3 anos 0.047, vegetação nativa 0.024 e anos com supressão 0.010. As demais ficam em 0.004 ou menos, várias próximas de zero ou negativas.

## 2. Como o escore muda (dependência parcial)

![Dependência parcial das quatro variáveis principais](explicabilidade_dependencia.png)

| Variável | De | Para | Escore médio |
|---|---|---|---|
| Supressão nos vizinhos (ano anterior) | 0% | 3.2% | 0.317 a 0.554 |
| Supressão média (3 anos) | 0% | 3.3% | 0.354 a 0.526 |
| Anos com supressão (3 anos) | 0 | 3 | 0.371 a 0.469 |
| Vegetação nativa (ano anterior) | 11% | 91% | 0.371 a 0.448 (máximo 0.460 perto de 75%) |

- **Pressão no entorno e no passado aumenta o risco** de forma quase contínua. A subida é mais forte nos primeiros valores: já a diferença entre não ter e ter pouca supressão pesa muito.
- **Vegetação nativa** aumenta o risco até cerca de 50% da célula e depois quase estabiliza, com leve queda acima de 80%. Há mais o que suprimir quando há mais vegetação, mas células quase intactas tendem a estar em áreas menos pressionadas. Essa segunda parte é uma hipótese, não algo medido.

## 3. Por que um município recebe esse escore

O escore de cada célula foi decomposto somando a variação que cada variável provoca ao longo do caminho em cada árvore. A soma reproduz o escore exatamente. Para o município, calculamos a média das suas células e comparamos com a média do estado no mesmo ano.

![Decomposição do escore de Lagarto e Poço Redondo](explicabilidade_municipios.png)

| 2024 | Lagarto | Poço Redondo | Estado |
|---|---|---|---|
| Escore médio | 0.570 | 0.448 | 0.413 |
| Taxa observada | 48.5% | 61.2% | 34.0% |
| Supressão nos vizinhos (ano anterior) | 1.56% | 1.27% | 0.91% |
| Supressão média (3 anos) | 1.42% | 1.12% | 0.88% |
| Precipitação (ano anterior) | 948 mm | 380 mm | 943 mm |

**Lagarto, um caso em que o modelo acerta a direção.** O escore fica bem acima da média do estado, assim como a taxa observada. O que mais puxa para cima é o entorno (+0.059), seguido pelo histórico da própria célula (+0.026 na média e +0.020 nos anos com supressão) e pela precipitação (+0.023).

**Poço Redondo, um caso em que o modelo erra.** A taxa observada foi a segunda maior do estado entre os municípios com pelo menos 10 células, mas o escore ficou pouco acima da média. O histórico recente, só um pouco acima do estado, puxa para cima (+0.029 dos vizinhos e +0.014 da média), e a distância à UC de proteção integral (-0.016) e a chuva muito baixa no ano anterior (-0.012) puxam para baixo. A taxa subiu de 47.1% em 2023 para 61.2% em 2024, uma alta que o histórico até 2023 não antecipava.

Os valores de todos os municípios, nos dois anos de teste, estão em `explicabilidade_municipios.csv`.

## O que isso diz sobre o modelo

- O modelo é, antes de tudo, um modelo de **continuidade da pressão**: onde houve supressão recente, perto ou na própria célula, ele aponta mais risco.
- Por isso tende a **não antecipar mudanças**: um aumento brusco, como o de Poço Redondo, não está no histórico que ele usa.
- Precipitação, elevação e distância à UC **movem escores individuais**, mas quase não melhoram o acerto no teste. Isso sugere que parte desses efeitos identifica lugares específicos, em vez de uma relação que se repete. A melhora obtida ao limitar a complexidade das árvores (`min_samples_leaf` = 50) é compatível com essa leitura.

## Cuidados na interpretação

- Os efeitos descrevem **como o modelo decide**, não o que causa o desmatamento.
- A dependência parcial varia uma variável e mantém as outras. Como as três variáveis de histórico são correlacionadas, algumas combinações avaliadas são pouco realistas.
- A decomposição por caminho tende a favorecer variáveis contínuas com muitos valores possíveis, como precipitação, elevação e distâncias. Por isso os efeitos dessas variáveis devem ser lidos junto com a importância por embaralhamento.
- Os escores não são probabilidades calibradas: compare municípios entre si, não o escore com a taxa observada em valor absoluto.
- Foram detalhados dois municípios, escolhidos para ilustrar um acerto e um erro, e não como amostra representativa.
