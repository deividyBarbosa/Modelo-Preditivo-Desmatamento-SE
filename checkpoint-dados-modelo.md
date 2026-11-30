# Checkpoint - Modelo de Risco de Desmatamento em Sergipe

## 1. Fonte de dados

### 1.1 Núcleo de dados

| Fonte | Uso no projeto | Acesso |
|---|---|---|
| **MapBiomas — Coleção 11, Desmatamento e Vegetação Secundária (1987–2025)** | Fonte única para a variável-alvo (códigos 4 e 6 = supressão) **e** para o estado de vegetação por célula-ano (códigos 2 e 3 = vegetação nativa presente), usado tanto na elegibilidade quanto nas features de histórico | Google Earth Engine, asset `projects/mapbiomas-public/assets/brazil/lulc/collection11/mapbiomas_brazil_collection11_deforestation_secondary_vegetation_v5` (imagem multibanda, 1 banda/ano, 30 m) |
| **IBGE — Malha Municipal** | Limites dos 75 municípios de Sergipe, para o grid, agregação e mapa final | Pacote `geobr` (`read_municipality(code_muni="SE")`); retorna geometria em SIRGAS2000/EPSG:4674 |
| **SRTM** | Elevação e declividade por célula | GEE `USGS/SRTMGL1_003`, 30 m, imagem estática (declividade via `ee.Terrain.slope`) |
| **OpenStreetMap** | Distância a estradas por célula | Extrato do Geofabrik (`nordeste-latest.osm.pbf`, versão de 02/11/2026), lido com `pyogrio`; a consulta por `osmnx` (Overpass) foi tentada primeiro e falhou por sobrecarga do servidor público. Vias consideradas: rodovias, vias urbanas, `service` e `track`; caminhos de pedestre excluídos. Só existe o estado atual da malha, sem histórico |
| **CHIRPS** | Precipitação anual por célula | GEE `UCSB-CHG/CHIRPS/DAILY`, resolução de 5.566 m, diário desde 1981 (agregar para soma anual) |
| **CNUC/MMA — Unidades de Conservação** | Distância a UC ou flag "dentro de UC" | Shapefile em dados.mma.gov.br, atualizado periodicamente (versão usada: 2025-08, polígonos); só existe o retrato atual, sem série histórica. Nessa versão constam 16 UCs de Sergipe e não localizamos as APAs maiores do estado (como a do Litoral Sul e a da Foz do Rio São Francisco), então a feature cobre sobretudo proteção integral e RPPNs: 595 células (2,6%) têm alguma UC |

**Simplificação relevante:** o asset de Desmatamento e Vegetação Secundária já classifica cada pixel, em cada ano, em 7 códigos (1=Antrópico, 2=Vegetação Primária, 3=Vegetação Secundária, 4=Supressão de Vegetação Primária, 5=Recuperação, 6=Supressão de Vegetação Secundária, 7=Outras transições). Isso elimina a necessidade de baixar a coleção de Cobertura e Uso da Terra separadamente só para calcular a fração de vegetação nativa por célula — uma fonte a menos no pipeline.

**Decisão de projeção:** o `geobr` devolve geometrias em graus (EPSG:4674). Para montar um grid de exatamente 1×1 km, todas as camadas vetoriais (malha municipal, OSM, CNUC) são reprojetadas para **SIRGAS 2000 / UTM 24S (EPSG:31984)** antes de qualquer cálculo de grid, distância ou área.

### 1.2 Fontes avaliadas e descartadas

| Fonte | Motivo da exclusão |
|---|---|
| INMET (estações meteorológicas) | Redundante com CHIRPS; maior taxa de falhas/lacunas |
| FUNAI/INCRA (terras indígenas e quilombolas) | Pouquíssima variação em Sergipe — o modelo não aprenderia sinal útil |
| SICAR/CAR (imóveis rurais, Reserva Legal) | Download e pré-processamento pesados para o ganho esperado no baseline |
| IBGE SIDRA (PIB, PAM, PPM) | Dado por município, replicado entre células — não discrimina no nível de grid; candidato a uma fase 2 |
| INPE BDQueimadas (focos de calor) | Variam por célula/ano, mas exigem tratamento adicional; candidato a incluir se sobrar tempo |
| MapBiomas Alerta / PRODES / Atlas da Mata Atlântica | Cobertura temporal limitada ou parcial para os biomas de Sergipe; reservados para verificação pontual, não para o pipeline principal |

## 2. Unidade de análise

- **Grid de células de 1×1 km** cobrindo Sergipe (22.508 células), em vez de uma linha por município.
- **Justificativa:** o produto MapBiomas de supressão é indicativo na escala de propriedade rural; a célula de 1 km é maior que uma propriedade média, reduzindo esse ruído. Municípios inteiros (~750 linhas em 10 anos) dariam amostra pequena demais para Random Forest/XGBoost.
- **Agregação para entrega:** o risco previsto por célula é agregado (média/percentil) para o nível municipal no mapa final, mantendo o escopo municipal do projeto.
- **Teste de sensibilidade (opcional):** agregar o grid de 1 km para 5×5 km e comparar desempenho, como resultado adicional para a apresentação.

## 3. Definição da variável-alvo

- **Fonte:** produto oficial de Desmatamento e Vegetação Secundária do MapBiomas (Coleção 11), não derivado manualmente das transições de cobertura.
- **Vegetação nativa considerada (classe agregada "Natural" usada pelo próprio MapBiomas):** formação florestal, floresta alagável, formação savânica, mangue, restinga arbórea, campo alagado e área pantanosa, formação campestre e restinga herbácea.
- **Variável-alvo (baseline):** binária por célula-ano — 1 se a célula tem algum pixel com código 4 (Supressão de Vegetação Primária) ou 6 (Supressão de Vegetação Secundária) naquele ano, 0 caso contrário.
- **Alvo secundário (opcional/fase 2):** área suprimida por célula-ano (contagem de pixels com código 4/6 × 900 m²), como alvo de regressão ou peso na avaliação.
- **Universo de células elegíveis no ano *t*:** células com fração de área classificada como vegetação nativa (códigos 2 ou 3 no asset de desmatamento) **≥ 10%** no ano anterior.
- **Janela temporal do treino/teste:** dados de 1987–2025 disponíveis na fonte (1987 é o primeiro ano da série de desmatamento, já que 1985–1986 servem de validação inicial); 2025 é excluído porque usa critério de persistência reduzido (sem ano de confirmação seguinte) e limiar de área variável por bioma.
- **Critério de persistência (já aplicado pelo MapBiomas, não precisa ser replicado):** janela de 4 anos — natural em *t-1* e *t-2*, antrópico mantido em *t+1* — o que já filtra o ruído de classificação pixel a pixel.

## 4. Features por célula-ano (proposta)

| Categoria | Feature | Fonte | Variação temporal |
|---|---|---|---|
| Cobertura/histórico | Fração de vegetação nativa na célula | MapBiomas Desmatamento e Vegetação Secundária (códigos 2/3) | Anual |
| Cobertura/histórico | Taxa de perda histórica (anos anteriores) | MapBiomas Supressão | Anual |
| Cobertura/histórico | Supressão em células vizinhas | MapBiomas Supressão | Anual |
| Clima | Precipitação anual | CHIRPS | Anual |
| Terreno | Elevação | SRTM | Estática |
| Terreno | Declividade | SRTM | Estática |
| Pressão humana | Distância à estrada mais próxima | OpenStreetMap | Estática (dado atual) |
| Proteção | Distância a Unidade de Conservação / flag dentro de UC | CNUC/MMA | Estática (dado atual) |

**Observação para o checkpoint:** apenas cobertura/histórico e precipitação variam por ano; as demais features são "fotografias" aplicadas retroativamente. A janela de modelagem é 1990–2024. Não foi demonstrado que estradas e UCs permaneceram constantes nesse período; essa limitação deve ser declarada explicitamente.

### 4.1 Features efetivamente usadas (13)

| Feature | Definição |
|---|---|
| `veg_t1` | Fração de vegetação nativa (códigos 2 e 3) em *t-1* |
| `sup_media_3a` | Média da fração suprimida (códigos 4 e 6) nos anos *t-1* a *t-3* |
| `anos_sup_3a` | Número de anos, entre *t-1* e *t-3*, com algum pixel de supressão |
| `viz_sup_t1` | Média da fração suprimida nos 8 vizinhos em *t-1* |
| `precip_t1`, `precip_imputada_t1` | Precipitação anual em *t-1* e indicador de que foi imputada |
| `elevacao_m`, `declividade_graus` | SRTM, média por célula (elevação negativa limitada a 0) |
| `dist_estrada_m` | Distância do centroide à via mais próxima |
| `frac_uc`, `frac_uc_integral`, `dist_uc_m`, `dist_uc_integral_m` | Fração da célula em UC (qualquer / proteção integral) e distância à UC mais próxima |

Fora das features: `alvo`, `alvo_area_ha` (derivam do próprio ano *t*), ano, identificador da célula, município e coordenadas.

## 5. Estratégia de limpeza e pré-processamento

### 5.1 Parâmetros decididos

| Parâmetro | Valor |
|---|---|
| Limiar mínimo de vegetação nativa por célula (elegibilidade) | 10% da área da célula |
| Janela de anos para a feature de histórico de perda | 3 anos anteriores |
| Primeiro ano com features completas | 1990 (1987 + 3 anos de histórico necessário) |
| Corte treino/teste | Treino: 1990–2022 · Teste: 2023–2024 |
| Sistema de coordenadas de trabalho | SIRGAS 2000 / UTM 24S (EPSG:31984) |

### 5.2 Pipeline de construção do dataset

1. **Preparar a malha de referência.** Baixar o limite de Sergipe e dos 75 municípios via `geobr`, reprojetar de EPSG:4674 para EPSG:31984.
2. **Gerar o grid.** Criar grid regular de 1×1 km sobre o limite do estado (já em EPSG:31984); manter apenas células que interceptam o território (~22.000 células), com um identificador único por célula e o município correspondente.
3. **Extrair o asset de Desmatamento e Vegetação Secundária por célula-ano.** Para cada ano de 1987 a 2024, usar `reduceRegions` (Earth Engine) com o grid como geometria, calculando por célula: fração de pixels em cada um dos 7 códigos. Isso gera, numa única passada, tanto o histórico de vegetação (códigos 2/3) quanto os eventos de supressão (códigos 4/6).
4. **Extrair CHIRPS.** Somar a precipitação diária por ano civil, depois agregar por célula com `reduceRegions`. Gera uma tabela (célula, ano, precipitação_anual).
5. **Extrair camadas estáticas.** SRTM (elevação, declividade) via `reduceRegions` sem dimensão de tempo. OSM (distância à estrada mais próxima) e CNUC (distância à UC mais próxima / flag dentro de UC) calculados uma vez em EPSG:31984 e replicados para todos os anos.
6. **Montar a tabela célula-ano.** Fazer o join de todas as camadas por (célula, ano). Resultado esperado: ~22.000 células × 35 anos (1990–2024) ≈ 770.000 linhas antes do filtro de elegibilidade. Resultado obtido: 22.507 células × 35 anos = 787.745 linhas; a célula 20230 (Barra dos Coqueiros) ficou de fora por não ter nenhum pixel válido no MapBiomas. Após o filtro de elegibilidade (passo 9) restam 437.939 linhas (55,6%).
7. **Calcular a variável-alvo e a elegibilidade** diretamente das frações de código 2/3/4/6 extraídas no passo 3, como definido na Seção 3.
8. **Calcular as features de histórico** (taxa de supressão nos 3 anos anteriores da própria célula; supressão nas células vizinhas no ano anterior, via join espacial com os 8 vizinhos do grid).
9. **Aplicar o filtro de elegibilidade** (vegetação nativa ≥ 10% no ano anterior), removendo linhas fora do critério.
10. **Tratar valores ausentes.**
    - SRTM teve cobertura completa na extração documentada. CHIRPS apresentou lacunas costeiras; conforme o relatório da Unidade 1, elas foram preenchidas com o valor da célula com dado mais próxima, no mesmo ano, e marcadas por `precip_imputada`. Na tabela de modelagem, a precipitação e sua marcação são defasadas para t-1. Números da extração: 450 células sem nenhum valor e 16 com valor ausente em alguns anos (624 linhas nulas além das células sem valor); 217 das 450 têm vegetação nativa ≥ 10% em algum ano (manguezal e restinga), por isso não foram removidas. Após o preenchimento, 20.024 das 877.812 linhas (2,3%) são imputadas.
    - A elevação do SRTM tem 3 células ligeiramente negativas (até −11,6 m, ruído em mangue e estuário); o valor é limitado a 0 na montagem da tabela.
    - Distância a estrada/UC ausente (célula sem nenhuma via ou UC num raio grande) não é dado faltante: deve receber um valor alto explícito (ex.: distância máxima observada no estado), não ser tratada como NaN. Na prática, nenhuma célula ficou sem valor: as vias do OSM foram lidas com 5 km de margem em torno do estado (distância máxima de 4,4 km) e as UCs com 100 km de margem.
    - Qualquer célula com dado realmente ausente após esses tratamentos é documentada e removida, justificando o volume no checkpoint.
11. **Verificar duplicidade e consistência.** Checar que cada (célula, ano) aparece uma única vez e que a soma das frações de código por célula-ano fecha em 100%.
12. **Padronizar tipos e unidades** numa tabela final única: hectares/m² para área, mm/ano para precipitação, metros para distâncias, graus para declividade.
13. **Dividir treino/teste** conforme o protocolo aprovado do Check-in 3: avaliação temporal com todos os municípios (treino 1990–2022, teste 2023–2024) e avaliação espacial e temporal complementar em cinco rodadas. Em cada rodada, ajustar com 1990–2022 de quatro grupos geográficos e testar 2023–2024 do quinto, mantendo municípios inteiros. Ver detalhes e limites no registro em `reports/checkin3/registro.md`.

### 5.3 Cuidados específicos

- **Vazamento temporal:** as features anuais de uma linha (célula, ano *t*) devem usar apenas anos ≤ *t-1*. A extração por ano não aplica essa defasagem automaticamente: ela precisa ser feita na montagem da tabela. A revisão compara as defasagens de vegetação e histórico ao MapBiomas bruto. Na montagem da tabela, uma amostra de 2.000 linhas foi recalculada a partir dos dados brutos (alvo, vegetação, histórico de 3 anos, precipitação e vizinhos) sem divergências; o teste automatizado `src/testar_vazamento.py` embaralha os dados brutos do MapBiomas e do CHIRPS a partir de um ano T (T = 2000 e 2023) e confirma que as variáveis e o conjunto de linhas elegíveis até T não mudam, enquanto as de T+1 mudam; também confere as variáveis estáticas, a divisão temporal e 5000 linhas contra os dados brutos. Quatro vazamentos injetados de propósito (vegetação, histórico, vizinhos e chuva no ano t) foram todos detectados. Estradas e UCs atuais têm a limitação histórica já declarada. A confirmação temporal do MapBiomas também limita a interpretação como previsão em tempo real; o experimento é retrospectivo.
- **Desbalanceamento de classes:** a expectativa inicial era de evento raro; a prevalência medida depois do passo 9 foi de **34,95%** (153.070 positivos em 437.939 linhas), então o desbalanceamento é moderado e o `class_weight="balanced"` tem efeito menor do que o previsto. Os dados não foram alterados na limpeza; qualquer balanceamento entra na modelagem. Como a definição é "qualquer pixel de supressão" (mediana de 19 pixels por célula positiva), a prevalência depende do critério: exigir ≥ 10 pixels (0,9 ha) daria ~28%, ≥ 20 pixels (1,8 ha) ~17% e ≥ 50 pixels (4,5 ha) ~5,7%. A definição do checkpoint foi mantida; a área mínima fica como análise de sensibilidade.
- **Persistência da supressão:** a chance de supressão em *t* é de 53,6% quando houve supressão em *t-1* e de 25,4% quando não houve. Por isso a persistência é um baseline exigente (Seção 6.6).
- **Autocorrelação espacial:** células vizinhas são muito parecidas; por isso a separação espacial no split (passo 13) é tão importante quanto a temporal.
- **Escala de propriedade:** o próprio MapBiomas avisa que eventos de desmatamento são indicativos na escala de propriedade rural — argumento a favor da célula de 1 km ser adequada e não excessivamente fina para esse produto.

## 6. Modelo baseline

### 6.1 Definição

Baseline aqui significa a primeira versão honesta do pipeline ponta a ponta (dados → features → modelo → métrica), usada como referência para qualquer melhoria futura — não o modelo final do projeto.

### 6.2 Algoritmo

- **Random Forest**, com hiperparâmetros padrão ou quase padrão da biblioteca (`scikit-learn`), sem busca extensiva de hiperparâmetros nesta etapa.
- Escolhido antes do XGBoost por ter menos hiperparâmetros sensíveis, o que torna o número de referência mais "neutro" (menos decisões arbitrárias de configuração embutidas no resultado). O XGBoost fica para a próxima iteração, permitindo comparar quanto do ganho vem do algoritmo em si.

### 6.3 Tratamento do desbalanceamento

- **`class_weight="balanced"`**, sem alterar a distribuição real dos dados (sem undersampling nem oversampling/SMOTE nesta etapa).
- Justificativa: mantém o baseline como leitura fiel da prevalência real do problema, é simples de implementar e é prática padrão para esse tipo de tarefa. Undersampling/SMOTE ficam reservados como experimento futuro caso o recall fique baixo mesmo com o peso ajustado.

### 6.4 Métricas de avaliação

| Métrica | Papel |
|---|---|
| **AUC-PR (Precisão-Recall)** | Métrica principal — mais robusta que AUC-ROC para eventos raros como supressão de vegetação |
| **Recall (classe positiva)** | Métrica principal — mede quanto do desmatamento real o modelo deixa de capturar |
| Precisão (classe positiva) | Apoio — mede a taxa de falso alarme |
| F1-score | Apoio — resume precisão e recall num número só |
| Matriz de confusão | Apoio visual para a apresentação |
| Acurácia | Reportada só como contraponto pedagógico, não como métrica de decisão (enganosa com classes desbalanceadas) |

### 6.5 Protocolo de avaliação

- **Avaliação temporal:** treino em 1990–2022 e teste em 2023–2024 para todo o estado. **Avaliação espacial e temporal:** cinco rodadas, cada uma treinada no passado de quatro grupos e testada em 2023–2024 do grupo restante (Seção 5.2, passo 13). Os grupos usam centroides municipais em UTM e volumes históricos, sem escolher pela métrica de teste. Não há faixa de exclusão espacial; a divisão não garante independência entre células de fronteira.
- Reportar as métricas do baseline modelado lado a lado com um **baseline trivial** (prever sempre a classe majoritária, ou proporcional à prevalência histórica), para dar contexto de quanto o modelo real está aprendendo além do "chute" ingênuo.
- **Convenções do Check-in 3:** baseline trivial com `DummyClassifier(strategy="prior")`; Random Forest com 100 árvores, `class_weight="balanced"`, semente 42 e demais configurações explícitas no protocolo, sem tuning. AUC-PR trapezoidal e Average Precision são reportadas separadamente. As classes do Random Forest seguem `predict` (escore > 0,5 para classe 1; empate em 0,5 para classe 0).
- **Rastreabilidade:** comandos e arquivos de saída estão no `README.md`; protocolo, ambiente e resultados ficam em `reports/checkin3/`.
- **Ambiente fixado:** as versões de `requirements.txt` (entre elas scikit-learn 1.9.1), usadas no Check-in 3 com Python 3.14.7 e reproduzidas com Python 3.13.12. Com o scikit-learn 1.2.2, o mesmo modelo, a mesma tabela e a mesma semente deram recall de 0,364 no teste temporal, contra 0,527 com a 1.9.1; o AP quase não mudou (0,557 e 0,558). Recall, precisão e F1 dependem do limiar de 0,5 e, portanto, da versão da biblioteca; o AP é o resultado estável.

### 6.6 Resultados do baseline e comparações

**Teste temporal** (treino 1990–2022, teste 2023–2024, 22.950 células-ano, prevalência de 35,4%):

| Modelo | AP | Recall | Precisão | F1 |
|---|---|---|---|---|
| Trivial (prevalência histórica) | 0,354 | 0,000 | 0,000 | 0,000 |
| Persistência (supressão em *t-1*) | 0,456 | 0,527 | 0,547 | 0,537 |
| Random Forest | **0,558** | 0,527 | 0,544 | 0,535 |

**Cinco rodadas espaciais** (AP do Random Forest / persistência / trivial): grupo 1: 0,617 / 0,526 / 0,425; grupo 2: 0,404 / 0,317 / 0,217; grupo 3: 0,620 / 0,544 / 0,441; grupo 4: 0,520 / 0,449 / 0,384; grupo 5: 0,475 / 0,405 / 0,316. O AP agregado das cinco rodadas é 0,546 para o Random Forest.

**Leitura.** O Random Forest ordena as células por risco melhor que os dois baselines em todos os cenários (maior AP). Na decisão com limiar de 0,5, porém, ele praticamente empata com a persistência no teste temporal (recall, precisão e F1), e em alguns grupos espaciais a persistência tem recall e F1 maiores. O valor do modelo está em priorizar áreas, não em classificar sim ou não melhor que a regra simples. Os escores não foram calibrados como probabilidades.

**Ablação da vizinhança** (teste temporal, média de duas sementes): sem `viz_sup_t1`, o AP cai de 0,556 para 0,516 e o recall de 0,528 para 0,502. Resumir o entorno em uma única variável já agrega informação, sem usar o grid completo como features.

**Importância das variáveis** (queda no AP ao embaralhar cada variável no teste): `viz_sup_t1` 0,061; `sup_media_3a` 0,047; `veg_t1` 0,024; `anos_sup_3a` 0,010; `dist_uc_integral_m` 0,004; `dist_uc_m` 0,003. As demais (precipitação, declividade, distância à estrada, fração em UC) ficaram próximas de zero ou ligeiramente negativas. O modelo se apoia no histórico de supressão e na vegetação restante.

## 7. Trabalho futuro (fora do escopo deste checkpoint)

- Migrar/comparar com XGBoost, incluindo `scale_pos_weight` e tuning de hiperparâmetros.
- Testar undersampling/SMOTE caso o recall do baseline fique insatisfatório.
- Alvo de regressão (área suprimida) como resultado complementar.
- Teste de sensibilidade com grid de 5×5 km (Seção 2).
- Features de fase 2 descartadas na Seção 1.2 (SIDRA, BDQueimadas).
- Manter o teste de vazamento atualizado a cada feature nova (`src/testar_vazamento.py`).
- Análise de sensibilidade do alvo com área mínima (≥ 1 ha e ≥ 4,5 ha) e do CHIRPS sem as linhas imputadas.
- Escala da autocorrelação espacial e eventual faixa de exclusão entre grupos.
- Calibração dos escores do Random Forest.
- Fonte alternativa para as APAs de Sergipe, ausentes na versão do CNUC usada.
