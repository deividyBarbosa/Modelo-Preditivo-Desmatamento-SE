# Checkpoint 3 – Protótipo, Primeiras Métricas e Validação do Pipeline (Desmatamento SE)

Nov 4, 2026 · IA

## Contexto

O projeto estima onde a vegetação nativa de Sergipe tem maior risco de ser suprimida em um ano, usando séries históricas do MapBiomas. Desde o Checkpoint 2, o pipeline foi construído de ponta a ponta: da extração dos dados à avaliação de um Random Forest contra dois baselines simples, com um painel para demonstrar os resultados.

Este checkpoint cobre os três itens pedidos: o protótipo em execução, as primeiras métricas de avaliação e a validação do pipeline.

A unidade de análise é a célula de 1 km × 1 km, e o risco previsto é agregado por município no mapa final. A comparação com o PRODES e com o MapBiomas Alerta ficou fora do pipeline principal, reservada para verificações pontuais, conforme o Checkpoint 2.

## Decisões fixas

| Parâmetro | Valor |
|---|---|
| Unidade espacial | Célula de 1 km × 1 km em EPSG:31984 (SIRGAS 2000 / UTM 24S) |
| Alvo | 1 se algum pixel da célula for supressão (códigos 4 ou 6 do MapBiomas, Coleção 11) no ano |
| Elegibilidade | Vegetação nativa (códigos 2 e 3) ≥ 10% da célula no ano anterior |
| Variáveis | Apenas dados de anos ≤ t-1 |
| Período da tabela | 1990–2024 (2025 fora da modelagem) |
| Treino e teste | 1990–2022 e 2023–2024, com avaliação espacial por grupos de municípios inteiros |
| Modelo | Random Forest, `class_weight="balanced"`, `random_state=42`, sem tuning |
| Métricas principais | AP (área sob a curva precisão-recall) e recall da classe positiva |

## Fontes de dados

Todas as fontes são abertas e gratuitas. O MapBiomas Desmatamento e Vegetação Secundária é a fonte única do alvo e do histórico de vegetação.

| Fonte | O que fornece | Formato / acesso | Período | Papel no projeto |
|---|---|---|---|---|
| MapBiomas Desmatamento e Vegetação Secundária (Col. 11) | Código por pixel e ano: 2 e 3 vegetação nativa, 4 e 6 supressão | Raster 30 m; Google Earth Engine | 1987–2025 | Alvo, elegibilidade e histórico |
| IBGE (`geobr`) | Limites de Sergipe e dos 75 municípios | Vetor, EPSG:4674 | Atual | Recorte, grid e agregação |
| CHIRPS | Precipitação diária | Raster 5566 m; Earth Engine | 1981 em diante | Variável anual (soma por ano) |
| SRTM | Elevação | Raster 30 m; Earth Engine | Estático | Elevação e declividade |
| OpenStreetMap | Malha viária | Extrato do Geofabrik (02/11/2026) | Atual | Distância à estrada |
| CNUC/MMA | Unidades de Conservação | Shapefile (versão 2025-08) | Atual | Dentro de UC e distância à UC |

Observação: só cobertura, histórico e precipitação variam por ano. Relevo, estradas e UCs são retratos do presente aplicados a todos os anos, e essa limitação é declarada.

## Como a tabela foi construída

```mermaid
flowchart LR
    A[geobr<br/>75 municípios] --> B[Grid de 1 km<br/>22508 células]
    B --> C[MapBiomas, CHIRPS,<br/>SRTM, OSM, CNUC]
    C --> D[Tabela célula-ano<br/>1990–2024]
    D --> E[Filtro de<br/>elegibilidade]
    E --> F[Treino 1990–2022<br/>Teste 2023–2024]
    F --> G[Random Forest<br/>e baselines]
    G --> H[Painel por<br/>município]
```

1. Recorte pelos limites de Sergipe (IBGE, via `geobr`) e reprojeção para EPSG:31984.
2. Grid regular de 1 km sobre o estado: 22508 células, cada uma com o município de maior sobreposição.
3. MapBiomas: fração de pixels em cada um dos 7 códigos, por célula e ano, com `reduceRegions` no Earth Engine. Resultado: 877773 linhas (22507 células × 39 anos), sem duplicatas e com as frações somando 100%.
4. CHIRPS: precipitação diária somada por ano civil e média por célula. O produto cobre só áreas continentais: 450 células costeiras ficaram sem valor e 16 com valor parcial. Cada lacuna recebeu o valor da célula mais próxima no mesmo ano, e as 20024 linhas preenchidas (2.3%) ficam marcadas em `precip_imputada`.
5. Camadas estáticas: elevação e declividade (SRTM), distância do centroide à via mais próxima (OSM) e fração da célula em UC e distância à UC mais próxima (CNUC).
6. Tabela célula-ano: 22507 células × 35 anos (1990–2024) = 787745 linhas.
7. Alvo e elegibilidade: após o filtro (vegetação nativa ≥ 10% em t-1), restam 437939 linhas (55.6%).
8. Variáveis de histórico: média e contagem de supressão nos 3 anos anteriores da própria célula e supressão média dos 8 vizinhos no ano anterior.
9. Valores ausentes: a célula 20230 (Barra dos Coqueiros) não tem nenhum pixel válido no MapBiomas e foi removida. Três elevações ligeiramente negativas foram limitadas a 0. Nenhuma variável ficou com valor nulo.
10. Sem vazamento: toda variável anual usa informação até t-1, e a precipitação é defasada para t-1 na montagem.
11. Desbalanceamento: a prevalência do alvo é de 34.95% (153070 positivos), muito acima do esperado para um evento raro. Os dados não foram alterados, e o `class_weight="balanced"` foi mantido por ser o baseline planejado.

Observação: a definição "qualquer pixel de supressão" gera prevalência alta porque uma célula positiva tem mediana de 19 pixels suprimidos. Exigir uma área mínima reduziria a prevalência (≥ 10 pixels: cerca de 28%; ≥ 20 pixels: 17%; ≥ 50 pixels: 5.7%). A definição do Checkpoint 2 foi mantida, e a área mínima fica como análise de sensibilidade.

## Variáveis explicativas

São 13 variáveis, todas com dados de t-1 ou anteriores:

| Grupo | Variáveis |
|---|---|
| Cobertura e histórico | `veg_t1`, `sup_media_3a`, `anos_sup_3a`, `viz_sup_t1` |
| Clima | `precip_t1`, `precip_imputada_t1` |
| Terreno | `elevacao_m`, `declividade_graus` |
| Pressão humana | `dist_estrada_m` |
| Proteção | `frac_uc`, `frac_uc_integral`, `dist_uc_m`, `dist_uc_integral_m` |

Ficam fora das variáveis o alvo, a área suprimida do próprio ano (que seria vazamento direto), o ano, o identificador da célula, o município e as coordenadas.

## Modelos comparados

| Modelo | Ideia | Por que usar |
|---|---|---|
| Trivial | Prevê a prevalência aprendida no treino | Piso mínimo: se o modelo não supera, não aprendeu nada |
| Persistência | Prevê supressão em t se houve supressão em t-1 | Piso exigente: a chance de supressão é de 53.6% depois de um ano com supressão e de 25.4% sem ela |
| Random Forest | 100 árvores, `class_weight="balanced"`, sem tuning | Captura relações não lineares e dá a importância das variáveis |

**Parâmetros do Random Forest.** Todos os hiperparâmetros são os padrões do scikit-learn, exceto o peso das classes. Não houve variação de parâmetros nem busca (tuning) nesta etapa.

| Parâmetro | Valor | Observação |
|---|---|---|
| Número de árvores (`n_estimators`) | 100 | Padrão |
| Critério de divisão (`criterion`) | gini | Padrão |
| Profundidade máxima (`max_depth`) | None | Padrão (sem limite) |
| Mínimo para dividir um nó (`min_samples_split`) | 2 | Padrão |
| Mínimo por folha (`min_samples_leaf`) | 1 | Padrão |
| Variáveis consideradas por divisão (`max_features`) | sqrt | Padrão |
| Amostragem com reposição (`bootstrap`) | True | Padrão |
| Peso das classes (`class_weight`) | balanced | **Única mudança em relação ao padrão** |
| Semente (`random_state`) | 42 | Reprodutibilidade |
| Processamento paralelo (`n_jobs`) | 2 | Não altera o modelo |

O peso `balanced` dá mais importância à classe positiva (supressão) no treino. Sem ele, o modelo tenderia a prever sempre a classe mais comum ("não desmatado"). Como a prevalência é de 35%, o efeito esperado é moderado, e uma versão sem peso não foi comparada.

**Por que treino em 1990–2022 e teste em 2023–2024.** O primeiro ano com todas as variáveis é 1990: a série do MapBiomas começa em 1987 e o histórico usa os 3 anos anteriores. O teste usa os dois anos mais recentes com alvo confirmado, para comparar a previsão com a realidade em anos que o modelo não viu, e o corte temporal impede que o futuro seja usado para prever o passado. O ano de 2025 ficou de fora porque o critério de persistência do MapBiomas exige um ano de confirmação que ainda não existe.

**Validação temporal:** treino em 1990–2022 (414989 linhas) e teste em 2023–2024 (22950 linhas), para todo o estado. Não há divisão aleatória por linha.

**Validação espacial:** cinco rodadas. Em cada uma, o modelo treina com o passado de quatro grupos de municípios e testa em 2023–2024 no quinto grupo, mantendo municípios inteiros. Os grupos usam os centroides municipais em UTM e o volume histórico de linhas, sem usar o resultado do teste para escolher. Não há faixa de exclusão entre grupos, então a divisão não garante independência entre células de fronteira.

**Métricas:** AP (principal), recall (principal), precisão e F1. A acurácia fica só como contraponto, porque um modelo que sempre diz "não" já teria acurácia alta.

## Resultados

Teste temporal (22950 células-ano, prevalência de 35.4%):

| Modelo | AP | Recall | Precisão | F1 |
|---|---|---|---|---|
| Trivial | 0.354 | 0.000 | 0.000 | 0.000 |
| Persistência | 0.456 | 0.527 | 0.547 | 0.537 |
| Random Forest | **0.558** | 0.527 | 0.544 | 0.535 |

Cinco rodadas espaciais (AP):

| Grupo | Random Forest | Persistência | Trivial |
|---|---|---|---|
| 1 | 0.617 | 0.526 | 0.425 |
| 2 | 0.404 | 0.317 | 0.217 |
| 3 | 0.620 | 0.544 | 0.441 |
| 4 | 0.520 | 0.449 | 0.384 |
| 5 | 0.475 | 0.405 | 0.316 |

Leitura dos resultados:

- O Random Forest ordena as células por risco melhor que os dois baselines em todos os cenários, ou seja, tem o maior AP.
- No limiar de 0.5, ele praticamente empata com a persistência no teste temporal (recall, precisão e F1), e nos grupos 2, 3 e 5 a persistência tem recall e F1 maiores.
- O valor do modelo está em priorizar áreas de maior risco, e não em classificar sim ou não melhor que a regra simples.
- Os escores não foram calibrados como probabilidades.
- Por município, o escore previsto acompanha a taxa observada de supressão (correlação de Spearman de 0.71 em 2023 e 0.74 em 2024), como detalhado na próxima seção.

## Correlação entre o escore e a taxa observada por município

Para cada município com pelo menos 10 células elegíveis (71 dos 75), comparamos o escore médio previsto pelo Random Forest com a taxa observada de supressão no ano (fração das células elegíveis com algum pixel de supressão). A correlação de Spearman mede se o **ranking** dos municípios pelo modelo se parece com o ranking real: quanto mais perto de 1, mais os dois rankings coincidem, e valores acima de 0.7 são considerados fortes.

![Escore previsto e taxa observada por município](checkin3/correlacao_escore_taxa.png)

| Ano | Municípios | Spearman | Pearson | Municípios que aparecem nos dois "top 10" |
|---|---|---|---|---|
| 2023 | 71 | 0.71 | 0.64 | 4 de 10 |
| 2024 | 71 | 0.74 | 0.70 | 4 de 10 |

Os 10 municípios com maior taxa observada em 2024, e onde o modelo os colocou:

| Município | Células | Taxa observada | Escore médio | Posição pelo escore (de 71) |
|---|---|---|---|---|
| Ilha das Flores | 32 | 0.750 | 0.533 | 6 |
| Poço Redondo | 623 | 0.612 | 0.448 | 27 |
| Brejo Grande | 133 | 0.571 | 0.509 | 12 |
| Canindé de São Francisco | 788 | 0.561 | 0.400 | 35 |
| Malhada dos Bois | 47 | 0.532 | 0.466 | 19 |
| Riachão do Dantas | 318 | 0.522 | 0.540 | 5 |
| Lagarto | 553 | 0.485 | 0.570 | 3 |
| Moita Bonita | 42 | 0.476 | 0.463 | 20 |
| São Domingos | 61 | 0.475 | 0.436 | 30 |
| Monte Alegre de Sergipe | 218 | 0.463 | 0.515 | 10 |

Leitura:

- O ranking geral dos municípios é bem reproduzido: a correlação passa de 0.7 nos dois anos.
- No topo da lista a coincidência é menor: só 4 dos 10 municípios de maior escore estão entre os 10 de maior taxa observada. Poço Redondo e Canindé de São Francisco, com mais de 600 células cada, têm taxa alta e escore baixo (27ª e 35ª posições pelo escore).
- Essa correlação compara médias municipais e não mede o acerto célula a célula, que é avaliado pelo AP e pelo recall.
- Municípios com poucas células (como Ilha das Flores) têm taxa mais instável, por isso o corte de 10 células.
- Os valores de cada município, nos dois anos, estão em `reports/checkin3/correlacao_escore_taxa.csv`.

## Resposta à dúvida do Checkpoint 2: valores, grid ou os dois

O Random Forest usa **valores tabulares por célula-ano**, com o grid resumido em uma única variável: a supressão média dos 8 vizinhos no ano anterior (`viz_sup_t1`). Os valores brutos de cada vizinho não entram como variáveis separadas, o que multiplicaria as colunas e o custo sem ganho claro, já que células vizinhas são muito parecidas. A dependência espacial é tratada na avaliação, separando municípios inteiros entre treino e teste.

Para medir se esse resumo do grid agrega informação, o modelo foi treinado com e sem `viz_sup_t1` (duas sementes, teste temporal):

| Versão | AP | Recall | Precisão | F1 |
|---|---|---|---|---|
| Completa (13 variáveis) | 0.556 | 0.528 | 0.549 | 0.538 |
| Sem `viz_sup_t1` (12 variáveis) | 0.516 | 0.502 | 0.512 | 0.507 |

A queda de cerca de 0.04 no AP é aproximadamente 20 vezes maior que a variação entre as sementes (~0.002). A importância das variáveis, medida pela queda no AP ao embaralhar cada uma no teste, aponta no mesmo sentido: `viz_sup_t1` 0.061, `sup_media_3a` 0.047, `veg_t1` 0.024 e `anos_sup_3a` 0.010. Precipitação, declividade, distância à estrada e fração em UC ficaram próximas de zero. O modelo se apoia no histórico de supressão e na vegetação restante.

## Validação do pipeline

- A tabela foi reconstruída do zero em ambiente limpo, com conteúdo idêntico ao da tabela usada na avaliação (SHA-256 `68fcff57d925ce7642ad201efb9ee4c8f26bdf010e3a0a8983d8633b6064bcea`, registrado em `reports/checkin3/protocolo.json`).
- Uma amostra de 2000 linhas foi recalculada a partir do MapBiomas e do CHIRPS brutos (alvo, vegetação em t-1, histórico de 3 anos, precipitação em t-1 e vizinhos), sem nenhuma divergência.
- A revisão dos dados passou nas 13 verificações (nulos, duplicatas, domínio do alvo e dos anos, continuidade anual, correspondência com o MapBiomas e conjunto exato de linhas elegíveis), e as 21 verificações dos resultados também passaram (cobertura e unicidade das predições, matrizes de confusão recalculadas e exclusão do alvo e dos identificadores das variáveis).
- Cada rodada espacial rejeita partições vazias, sem as duas classes ou com municípios compartilhados entre treino e teste.
- O ambiente foi reproduzido com as mesmas versões de bibliotecas da execução original. Com uma versão antiga do scikit-learn (1.2.2), o mesmo modelo deu recall de 0.364 em vez de 0.527, e o AP quase não mudou (0.557 e 0.558). Por isso as versões estão fixadas em `requirements.txt`, e o AP é a métrica mais estável.
- Ainda **não existe teste automatizado de vazamento temporal**: a conferência foi manual, em amostra.

## Protótipo em execução

O painel local mostra os resultados sem treinar nem inferir de novo:

```
.\.venv\Scripts\python.exe -m src.painel
```

- Desempenho do Random Forest, da persistência e do trivial no teste.
- Mapa de Sergipe por município, alternando entre o escore previsto e a taxa observada de supressão, com filtro de ano (2023 ou 2024).
- Tabela com células, positivos, taxa observada e escore por município, com busca e ordenação.
- Importância das variáveis e resultado da ablação da vizinhança.
- Botão para baixar os dados em JSON.

## Problemas encontrados e como foram resolvidos

| Problema | Causa | Resolução |
|---|---|---|
| Consulta ao OpenStreetMap interrompida | Servidor público do Overpass sem capacidade | Extrato do Geofabrik, lido localmente |
| CHIRPS sem valor em 450 células | Cobertura apenas continental | Valor da célula mais próxima, com indicador |
| Recall diferente entre computadores | Versões diferentes do scikit-learn | Versões fixadas em `requirements.txt` |
| Prevalência de 35% em vez de evento raro | A definição "qualquer pixel" captura muitos eventos | Definição mantida; sensibilidade por área mínima como trabalho futuro |
| Poucas UCs de Sergipe no CNUC | A versão 2025-08 não traz as APAs maiores do estado | Limitação declarada |

## Limitações

1. O teste é retrospectivo: a confirmação temporal do MapBiomas pode depender de anos posteriores, e não foi demonstrada a disponibilidade das variáveis no início de cada ano previsto.
2. Relevo, estradas e UCs são retratos atuais aplicados ao passado.
3. O CHIRPS tem pixel de 5.5 km, maior que a célula, e 2.3% das linhas têm precipitação imputada.
4. A feature de UC cobre sobretudo proteção integral e RPPNs, porque as APAs maiores de Sergipe não constam na versão usada do CNUC.
5. Municípios de grupos diferentes compartilham fronteiras, e a escala da autocorrelação espacial não foi estimada. Não se afirma independência espacial completa.
6. Os escores do Random Forest não são probabilidades calibradas.
7. O teste de 2023–2024 já foi observado e não deve ser reutilizado para ajustar hiperparâmetros.

## Próximos passos

- Tabela de resultados com variações dos hiperparâmetros do Random Forest (por exemplo, número de árvores, profundidade máxima, mínimo por folha e com ou sem `class_weight`), sugerida pelo professor, com validação feita em anos anteriores a 2023.
- Escrever o teste automatizado de vazamento temporal.
- Análise de sensibilidade do alvo com área mínima (≥ 1 ha e ≥ 4.5 ha) e do CHIRPS sem as linhas imputadas.
- Estimar a escala da autocorrelação espacial e avaliar uma faixa de exclusão entre grupos.
- Calibrar os escores do Random Forest.
- Comparar com outros modelos (regressão logística e XGBoost) e com agregação em células de 5 km.
- Buscar uma fonte para as APAs de Sergipe.
- Botão para baixar a tabela por município em CSV no painel.

## Referências

- [MapBiomas – Coleções e assets](https://brasil.mapbiomas.org/)
- [CHIRPS Daily no Earth Engine](https://developers.google.com/earth-engine/datasets/catalog/UCSB-CHG_CHIRPS_DAILY)
- [SRTM no Earth Engine](https://developers.google.com/earth-engine/datasets/catalog/USGS_SRTMGL1_003)
- [Extratos do OpenStreetMap – Geofabrik](https://download.geofabrik.de/south-america/brazil.html)
- [CNUC – Dados abertos do MMA](https://dados.mma.gov.br/dataset/unidadesdeconservacao)
- [RandomForestClassifier – scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestClassifier.html)
- [Average Precision – scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.average_precision_score.html)
- [Permutation importance – scikit-learn](https://scikit-learn.org/stable/modules/permutation_importance.html)
- [Roberts et al., 2017: validação de dados com estrutura espacial e temporal](https://doi.org/10.1111/ecog.02881)
