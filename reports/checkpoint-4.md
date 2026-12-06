# Checkpoint 4 – Resultados Consolidados, Viés, Explicabilidade e Interface (Desmatamento SE)

Dec 3, 2026 · IA

## Contexto

O projeto estima onde a vegetação nativa de Sergipe tem maior risco de ser suprimida em um ano, usando séries históricas do MapBiomas. A unidade de análise é a célula de 1 km × 1 km, e o risco é agregado por município.

Este checkpoint consolida os resultados, analisa viés e explicabilidade, apresenta a interface e registra os ajustes finais. Desde o Checkpoint 3 foram acrescentados:

- a variação dos parâmetros do Random Forest, sugerida pelo professor;
- um teste automatizado de vazamento temporal;
- a análise de explicabilidade e a análise de viés;
- as seções correspondentes no painel.

Em resumo: o Random Forest ordena as células por risco melhor que as regras simples (AP de 0.558, contra 0.456 da persistência), limitar a complexidade das árvores o melhora (AP de 0.584), e ele quase não antecipa supressão em lugares sem histórico recente (recall de 0.104).

## Decisões fixas

| Parâmetro | Valor |
|---|---|
| Unidade espacial | Célula de 1 km × 1 km em EPSG:31984 (SIRGAS 2000 / UTM 24S) |
| Alvo | 1 se algum pixel da célula for supressão (códigos 4 ou 6 do MapBiomas, Coleção 11) no ano |
| Elegibilidade | Vegetação nativa (códigos 2 e 3) ≥ 10% da célula no ano anterior |
| Variáveis | 13, apenas com dados de anos ≤ t-1 |
| Treino e teste | 1990–2022 e 2023–2024, com avaliação espacial por grupos de municípios inteiros |
| Modelo oficial | Random Forest, 100 árvores, `class_weight="balanced"`, `random_state=42` |
| Métricas principais | AP (área sob a curva precisão-recall) e recall da classe positiva |

## Fontes de dados

| Fonte | O que fornece | Formato / acesso | Período | Papel no projeto |
|---|---|---|---|---|
| MapBiomas Desmatamento e Vegetação Secundária (Col. 11) | Código por pixel e ano | Raster 30 m; Earth Engine | 1987–2025 | Alvo, elegibilidade e histórico |
| IBGE (`geobr`) | Limites dos 75 municípios | Vetor | Atual | Grid e agregação |
| CHIRPS | Precipitação diária | Raster 5566 m; Earth Engine | 1981 em diante | Soma anual |
| SRTM | Elevação | Raster 30 m; Earth Engine | Estático | Elevação e declividade |
| OpenStreetMap | Malha viária | Extrato do Geofabrik (02/11/2026) | Atual | Distância à estrada |
| CNUC/MMA | Unidades de Conservação | Shapefile (2025-08) | Atual | Dentro de UC e distância |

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

A tabela tem 787745 linhas (22507 células × 35 anos) antes do filtro de elegibilidade e 437939 depois. A prevalência do alvo é de 34.95% (153070 positivos). Lacunas tratadas: a célula 20230 não tem dado no MapBiomas e foi removida; 466 células costeiras não têm nenhum valor de CHIRPS e outras 50 têm valor em apenas 2 dos 39 anos. Cada lacuna recebeu o valor da célula mais próxima no mesmo ano, com indicador de imputação (20024 linhas, 2.3%).

## Resultados consolidados

O baseline trivial prevê a prevalência do treino. O de persistência prevê supressão em t se houve em t-1.

Teste temporal (22950 células-ano, prevalência de 35.4%):

| Modelo | AP | Recall | Precisão | F1 |
|---|---|---|---|---|
| Trivial | 0.354 | 0.000 | 0.000 | 0.000 |
| Persistência | 0.456 | 0.527 | 0.547 | 0.537 |
| Random Forest oficial | 0.558 | 0.527 | 0.544 | 0.535 |
| Random Forest com `min_samples_leaf` = 50 | **0.584** | **0.647** | 0.527 | **0.581** |

Cinco rodadas espaciais, com municípios inteiros fora do treino (AP, modelo oficial):

| Grupo | Random Forest | Persistência | Trivial |
|---|---|---|---|
| 1 | 0.617 | 0.526 | 0.425 |
| 2 | 0.404 | 0.317 | 0.217 |
| 3 | 0.620 | 0.544 | 0.441 |
| 4 | 0.520 | 0.449 | 0.384 |
| 5 | 0.475 | 0.405 | 0.316 |

- O Random Forest oficial tem AP maior que os dois baselines em todos os cenários.
- No limiar de 0.5, o modelo oficial empata com a persistência no teste temporal. Com `min_samples_leaf` = 50, o F1 passa a superá-la (0.581 contra 0.537).
- A versão com `min_samples_leaf` = 50 foi avaliada apenas no teste temporal. Explicabilidade, viés e painel usam o modelo oficial.

Por município (71 com pelo menos 10 células), o escore médio acompanha a taxa observada: correlação de Spearman de 0.71 em 2023 e 0.74 em 2024. No topo da lista a coincidência é menor: só 4 dos 10 municípios de maior escore estão entre os 10 de maior taxa.

![Escore previsto e taxa observada por município](checkin3/correlacao_escore_taxa.png)

## Variação dos parâmetros do Random Forest

Cada parâmetro foi variado um por vez em torno da configuração oficial. A escolha usou treino em 1990–2019 e validação em 2020–2022; o teste de 2023–2024 foi usado uma única vez, só para a configuração oficial e para a vencedora. O ruído entre duas sementes foi de 0.0005 de AP. No teste, a configuração oficial desta rodada deu AP 0.556 e F1 0.538 (a vencedora, 0.584 e 0.581); a pequena diferença para 0.558 e 0.535 da tabela de resultados vem da ordem das linhas no treino.

| Parâmetro | Valor | AP (validação) | Variação do AP | Recall | F1 |
|---|---|---|---|---|---|
| referência | 100 árvores, balanced | 0.5149 | 0.0000 | 0.4463 | 0.4830 |
| n_estimators | 50 | 0.5063 | -0.0086 | 0.4363 | 0.4743 |
| n_estimators | 200 | 0.5187 | +0.0038 | 0.4480 | 0.4839 |
| n_estimators | 300 | 0.5208 | +0.0059 | 0.4499 | 0.4857 |
| max_depth | 5 | 0.5313 | +0.0164 | 0.6001 | 0.5440 |
| max_depth | 10 | 0.5383 | +0.0234 | 0.5727 | 0.5387 |
| max_depth | 20 | 0.5352 | +0.0203 | 0.5209 | 0.5212 |
| min_samples_leaf | 5 | 0.5312 | +0.0163 | 0.5123 | 0.5155 |
| min_samples_leaf | 20 | 0.5383 | +0.0234 | 0.5529 | 0.5331 |
| min_samples_leaf | 50 | **0.5402** | **+0.0253** | 0.5668 | 0.5378 |
| max_features | 0.5 | 0.5134 | -0.0015 | 0.4416 | 0.4792 |
| criterion | entropy | 0.5158 | +0.0009 | 0.4503 | 0.4846 |
| class_weight | None | 0.5166 | +0.0017 | 0.3004 | 0.3949 |
| class_weight | balanced_subsample | 0.5146 | -0.0003 | 0.2741 | 0.3737 |

![AP e recall na validação por variação de parâmetro](checkin4/variacao_hiperparametros.png)

- Limitar a complexidade das árvores (`max_depth` ou `min_samples_leaf`) é o que mais ajuda: a configuração padrão se ajusta demais ao treino.
- O peso das classes quase não muda o AP. Ele desloca o equilíbrio entre recall e precisão: sem ele, o recall cai de 0.446 para 0.300.
- Combinações de parâmetros não foram testadas.

## Validação do pipeline

- **Teste automatizado de vazamento** (`src/testar_vazamento.py`): embaralha os dados brutos a partir de um ano T (2000 e 2023) e confirma que nenhuma variável, linha elegível ou alvo anterior muda, enquanto as linhas de T+1 mudam. Também confere as variáveis estáticas, a divisão temporal e 5000 linhas contra os dados brutos. As 6 verificações passam.
- Quatro vazamentos injetados de propósito (vegetação, histórico, vizinhos e chuva do próprio ano) foram todos detectados.
- A tabela é reconstruída com conteúdo idêntico ao usado na avaliação.
- As 13 verificações da revisão dos dados e as 21 dos resultados do Checkpoint 3 passaram.
- As versões das bibliotecas estão fixadas: com uma versão antiga do scikit-learn, o mesmo modelo deu recall de 0.364 em vez de 0.527.

## Explicabilidade

**Quais variáveis importam** (queda no AP ao embaralhar cada uma): supressão nos vizinhos 0.061, supressão média em 3 anos 0.047, vegetação nativa 0.024, anos com supressão 0.010. As demais ficam em 0.004 ou menos. Retirar a variável de vizinhança reduz o AP de 0.556 para 0.516, o que mostra que o resumo do grid agrega informação.

**Como o escore muda:** o risco sobe com a supressão no entorno (escore médio de 0.317 a 0.554) e no passado da própria célula (0.354 a 0.526). Com vegetação nativa, sobe até cerca de 50% da célula e depois quase estabiliza.

![Dependência parcial das quatro variáveis principais](checkin4/explicabilidade_dependencia.png)

**Por que um município recebe seu escore:** o escore foi decomposto pelo caminho em cada árvore, e a soma dos efeitos reproduz o escore exatamente.

![Decomposição do escore de Lagarto e Poço Redondo](checkin4/explicabilidade_municipios.png)

- Em **Lagarto**, o modelo acerta a direção: escore 0.570 contra 0.413 do estado, com 48.5% de células com supressão. O que mais pesa é a supressão nos vizinhos.
- Em **Poço Redondo**, ele erra: a taxa foi a segunda maior (61.2%), mas o escore ficou em 0.448. O histórico recente era pouco acima da média, e a taxa subiu de 47.1% em 2023 para 61.2% em 2024.

O modelo é, antes de tudo, um modelo de continuidade da pressão. Os efeitos descrevem como ele decide, e não a causa do desmatamento. Precipitação, elevação e distâncias movem escores individuais, mas quase não melhoram o acerto no teste.

## Análise de viés

Foram comparados recall, falso positivo e AP dividido pela prevalência entre grupos, no teste de 2023–2024, com intervalos de 95% obtidos reamostrando municípios inteiros.

| Grupo | Células-ano | Prevalência | Recall | Falso positivo |
|---|---|---|---|---|
| Todo o teste | 22950 | 35.4% | 0.527 | 0.242 |
| Sem supressão nos 3 anos anteriores | 9290 | 20.2% | **0.104** | 0.059 |
| Com supressão nos 3 anos anteriores | 13660 | 45.8% | 0.653 | 0.426 |
| Chuva média acima de 1100 mm | 8482 | 24.0% | **0.341** | 0.116 |
| Dentro de UC | 557 | 23.0% | **0.328** | 0.058 |
| Grupo geográfico 2 | 4679 | 21.7% | **0.344** | 0.128 |

![Recall por grupo](checkin4/vies_recall.png)

- **O modelo quase não enxerga supressão nova:** em células sem histórico, aponta 1 em cada 10 eventos.
- **Um limiar único prejudica os grupos em que a supressão é menos comum.** Neles o ranking não é pior; os escores é que ficam abaixo de 0.5.
- **O mesmo escore não significa o mesmo risco:** perto de 0.55, houve supressão em cerca de 50% das células secas e em 39% das chuvosas.
- **Não há padrão regional estável nos municípios:** Poço Redondo e Canindé de São Francisco foram subestimados em 2024, mas em 2023 os casos mais extremos eram municípios chuvosos.

![Calibração por faixa de chuva](checkin4/vies_calibracao.png)

**Fontes de viés nos dados** (efeito não medido): o mapa só cobre células com vegetação nativa ≥ 10%; a classificação por satélite pode confundir a Caatinga seca com área antrópica; o alvo trata um pixel e uma grande área da mesma forma; as APAs maiores de Sergipe não constam na versão usada do CNUC; estradas, UCs e relevo são retratos atuais.

**Uso responsável:** o mapa serve para priorizar onde a pressão já existe, não para descobrir frentes novas, e não deve decidir sozinho sobre uma área ou um responsável. Como mitigações, ainda não testadas: calibrar os escores, comparar prioridades dentro de cada região e complementar com alertas externos (como o MapBiomas Alerta) nas áreas sem histórico.

## Interface

A interface é um painel local, que usa previsões já salvas, sem treinar nem inferir na hora:

```
.\.venv\Scripts\python.exe -m src.painel
```

![Painel, aba Mapa](checkin4/painel.png)

O painel foi organizado em duas camadas, para ser entendido por quem não é da área sem perder o conteúdo técnico:

| Aba | Pergunta que responde | Conteúdo |
|---|---|---|
| Mapa | Onde é mais preocupante? | Aviso de interpretação, três indicadores, mapa por nível de atenção (baixo, médio, alto) ou pelo que aconteceu, tabela com busca e explicação do município em frases |
| Confiabilidade do modelo | O modelo acerta? | Acertos em linguagem simples, comparação com a repetição do ano anterior, situações em que falha |
| Detalhes técnicos | Como foi feito? | Métricas, resultados por município, decomposição do escore, importância das variáveis, dependência parcial, viés por grupo e variação dos parâmetros |

No painel, o termo técnico "supressão" aparece como "retirada" de vegetação, para o público geral.

O nível de atenção divide em três terços os municípios com pelo menos 10 células, pela ordem do escore médio. É uma comparação entre eles, e não uma probabilidade. As cores vão do amarelo claro ao vermelho escuro, os termos técnicos têm uma explicação ao lado e os dados podem ser baixados em JSON.

**Prompts:** o projeto não usa modelos de linguagem nem prompts. A previsão é de um Random Forest sobre dados tabulares, e os textos da interface são frases prontas preenchidas com os números.

## Ajustes finais

- Painel reorganizado em três abas, com linguagem simples, cores de risco do amarelo ao vermelho e as análises de explicabilidade, viés e parâmetros.
- Correção no servidor do painel: em um navegador de teste, o mapa deixava de carregar em 6 de 10 aberturas, porque a conexão era interrompida; com a mudança para HTTP/1.1, foram 0 falhas em 10.
- Código formatado, sem mudança de lógica: o teste de vazamento continua passando.
- Versões das bibliotecas fixadas em `requirements.txt` e instruções de reprodução no `README.md`.

## Limitações

1. O teste é retrospectivo: a confirmação temporal do MapBiomas pode depender de anos posteriores.
2. Relevo, estradas e UCs são retratos atuais aplicados ao passado.
3. O CHIRPS tem pixel de 5.5 km, maior que a célula.
4. Municípios de grupos diferentes compartilham fronteiras; não se afirma independência espacial completa.
5. Os escores não são probabilidades calibradas.
6. A análise de viés examina um grupo por vez, e os grupos são relacionados entre si.
7. O teste de 2023–2024 já foi observado e não deve orientar novos ajustes.

## Próximos passos

- Avaliar a versão com `min_samples_leaf` = 50 nas rodadas espaciais e repetir nela o viés e a explicabilidade.
- Testar combinações de parâmetros, com validação em anos anteriores a 2023.
- Calibrar os escores e estudar limiares por região.
- Análise de sensibilidade do alvo com área mínima e do CHIRPS sem as linhas imputadas.
- Estimar a escala da autocorrelação espacial.
- Buscar uma fonte para as APAs de Sergipe.
- Botão para baixar a tabela por município em CSV.

## Referências

- [MapBiomas – Coleções e assets](https://brasil.mapbiomas.org/)
- [CHIRPS Daily no Earth Engine](https://developers.google.com/earth-engine/datasets/catalog/UCSB-CHG_CHIRPS_DAILY)
- [SRTM no Earth Engine](https://developers.google.com/earth-engine/datasets/catalog/USGS_SRTMGL1_003)
- [Extratos do OpenStreetMap – Geofabrik](https://download.geofabrik.de/south-america/brazil.html)
- [CNUC – Dados abertos do MMA](https://dados.mma.gov.br/dataset/unidadesdeconservacao)
- [RandomForestClassifier – scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestClassifier.html)
- [Partial dependence – scikit-learn](https://scikit-learn.org/stable/modules/partial_dependence.html)
- [Permutation importance – scikit-learn](https://scikit-learn.org/stable/modules/permutation_importance.html)
- [Roberts et al., 2017: validação de dados com estrutura espacial e temporal](https://doi.org/10.1111/ecog.02881)
