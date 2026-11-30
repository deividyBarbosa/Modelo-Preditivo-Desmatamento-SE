# Variação dos parâmetros do Random Forest

## Método

O Check-in 3 usou os parâmetros padrão do scikit-learn, exceto `class_weight="balanced"`, sem variação. Aqui cada parâmetro foi variado **um por vez** em torno dessa configuração de referência, para medir o efeito isolado de cada um.

- **Seleção:** treino em 1990–2019 (379450 linhas) e validação em 2020–2022 (35539 linhas). O teste de 2023–2024 não participou da escolha.
- **Teste:** o ajuste final foi treinado em 1990–2022 e avaliado em 2023–2024 (22950 linhas) **uma única vez**, apenas para a referência e para a variação com maior AP na validação.
- **Ruído entre sementes:** a referência foi treinada com duas sementes (42 e 7). O AP mudou 0.0005, então diferenças acima de cerca de 0.002 não são efeito do sorteio.
- **Métricas:** AP (principal), recall, precisão e F1. Recall, precisão e F1 usam o limiar padrão de 0.5.

Código: `src/variacao_hiperparametros.py`. Dados: `variacao_hiperparametros.csv`, `variacao_teste_final.csv` e `variacao_ruido.csv`.

## Resultados na validação (2020–2022)

| Parâmetro | Valor | AP | Variação do AP | Recall | Precisão | F1 | Tempo (s) |
|---|---|---|---|---|---|---|---|
| referência | padrão (100 árvores, balanced) | 0.5149 | 0.0000 | 0.4463 | 0.5263 | 0.4830 | 28 |
| n_estimators | 50 | 0.5063 | -0.0086 | 0.4363 | 0.5195 | 0.4743 | 13 |
| n_estimators | 200 | 0.5187 | +0.0038 | 0.4480 | 0.5260 | 0.4839 | 60 |
| n_estimators | 300 | 0.5208 | +0.0059 | 0.4499 | 0.5277 | 0.4857 | 81 |
| max_depth | 5 | 0.5313 | +0.0164 | 0.6001 | 0.4975 | 0.5440 | 8 |
| max_depth | 10 | 0.5383 | +0.0234 | 0.5727 | 0.5085 | 0.5387 | 13 |
| max_depth | 20 | 0.5352 | +0.0203 | 0.5209 | 0.5214 | 0.5212 | 19 |
| min_samples_leaf | 5 | 0.5312 | +0.0163 | 0.5123 | 0.5186 | 0.5155 | 21 |
| min_samples_leaf | 20 | 0.5383 | +0.0234 | 0.5529 | 0.5147 | 0.5331 | 20 |
| **min_samples_leaf** | **50** | **0.5402** | **+0.0253** | 0.5668 | 0.5116 | 0.5378 | 17 |
| max_features | 0.5 | 0.5134 | -0.0015 | 0.4416 | 0.5237 | 0.4792 | 38 |
| criterion | entropy | 0.5158 | +0.0009 | 0.4503 | 0.5246 | 0.4846 | 32 |
| class_weight | None | 0.5166 | +0.0017 | 0.3004 | 0.5762 | 0.3949 | 22 |
| class_weight | balanced_subsample | 0.5146 | -0.0003 | 0.2741 | 0.5872 | 0.3737 | 23 |

![AP e recall na validação, por variação de parâmetro](variacao_hiperparametros.png)

## Resultado no teste (2023–2024), só dois modelos

| Modelo | AP | Recall | Precisão | F1 | Acurácia |
|---|---|---|---|---|---|
| Referência (padrão, balanced) | 0.5561 | 0.5273 | 0.5501 | 0.5385 | 0.6799 |
| `min_samples_leaf` = 50 (melhor na validação) | **0.5844** | 0.6472 | 0.5269 | 0.5809 | 0.6693 |

A configuração escolhida só pela validação melhorou também no teste: o AP subiu 0.028 e o F1 subiu 0.042.

## Leitura

- **Controlar a complexidade das árvores é o que mais ajuda.** `max_depth` (5, 10 ou 20) e `min_samples_leaf` (5, 20 ou 50) elevaram o AP em 0.016 a 0.025, muito acima do ruído de 0.0005. A configuração padrão, com árvores sem limite de profundidade e folhas de uma observação, se ajusta demais ao treino.
- **Número de árvores:** 50 piora (-0.009). 200 e 300 melhoram pouco (+0.004 e +0.006) e custam de 2 a 3 vezes mais tempo.
- **`max_features` e `criterion`** não mudam o resultado de forma relevante.
- **Peso das classes:** o AP praticamente não muda, mas o recall cai de 0.446 para 0.300 sem o `balanced`, e a precisão sobe de 0.526 para 0.576. O peso não melhora a capacidade de ordenar as células por risco: ele desloca o equilíbrio entre recall e precisão no limiar de 0.5. Sem ele, o modelo prevê menos positivos, mas não passa a prever "não" sempre.
- **Contra a persistência:** com `min_samples_leaf` = 50, o F1 no teste (0.581) passa o da regra de persistência (0.537). Com os parâmetros padrão os dois empatavam.
- **Tempo:** a melhor configuração também é a mais rápida entre as de AP alto (17 s).

## Limitações

- As variações foram feitas **uma por vez**. Combinações (por exemplo, `min_samples_leaf` = 50 com 300 árvores) não foram testadas e podem render mais.
- O melhor valor foi escolhido entre 13 variações numa única divisão temporal; isso favorece levemente o resultado de validação. O teste confirmou o ganho, mas é uma medida única.
- A configuração de referência continua sendo o baseline oficial do Check-in 3. A configuração com `min_samples_leaf` = 50 é uma melhoria proposta neste Check-in.
- O teste de 2023–2024 foi usado para dois modelos, escolhidos antes de olhá-lo. Novos ajustes precisam de nova validação em anos anteriores a 2023.
