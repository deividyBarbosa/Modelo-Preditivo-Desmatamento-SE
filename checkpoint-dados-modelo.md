# Checkpoint - Modelo de Risco de Desmatamento em Sergipe

## 1. Fonte de dados

### 1.1 Núcleo de dados

| Fonte | Uso no projeto | Acesso |
|---|---|---|
| **MapBiomas — Coleção 11, Desmatamento e Vegetação Secundária (1987–2025)** | Fonte única para a variável-alvo (códigos 4 e 6 = supressão) **e** para o estado de vegetação por célula-ano (códigos 2 e 3 = vegetação nativa presente), usado tanto na elegibilidade quanto nas features de histórico | Google Earth Engine, asset `projects/mapbiomas-public/assets/brazil/lulc/collection11/mapbiomas_brazil_collection11_deforestation_secondary_vegetation_v5` (imagem multibanda, 1 banda/ano, 30 m) |
| **IBGE — Malha Municipal** | Limites dos 75 municípios de Sergipe, para o grid, agregação e mapa final | Pacote `geobr` (`read_municipality(code_muni="SE")`); retorna geometria em SIRGAS2000/EPSG:4674 |
| **SRTM** | Elevação e declividade por célula | GEE `USGS/SRTMGL1_003`, 30 m, imagem estática (declividade via `ee.Terrain.slope`) |
| **OpenStreetMap** | Distância a estradas por célula | `osmnx` ou extrato Geofabrik; só existe o estado atual da malha, sem histórico |
| **CHIRPS** | Precipitação anual por célula | GEE `UCSB-CHG/CHIRPS/DAILY`, resolução de 5.566 m, diário desde 1981 (agregar para soma anual) |
| **CNUC/MMA — Unidades de Conservação** | Distância a UC ou flag "dentro de UC" | Shapefile em dados.mma.gov.br, atualizado periodicamente (última versão: 2025-08); só existe o retrato atual, sem série histórica |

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

- **Grid de células de 1×1 km** cobrindo Sergipe (~22.000 células), em vez de uma linha por município.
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
6. **Montar a tabela célula-ano.** Fazer o join de todas as camadas por (célula, ano). Resultado esperado: ~22.000 células × 35 anos (1990–2024) ≈ 770.000 linhas antes do filtro de elegibilidade.
7. **Calcular a variável-alvo e a elegibilidade** diretamente das frações de código 2/3/4/6 extraídas no passo 3, como definido na Seção 3.
8. **Calcular as features de histórico** (taxa de supressão nos 3 anos anteriores da própria célula; supressão nas células vizinhas no ano anterior, via join espacial com os 8 vizinhos do grid).
9. **Aplicar o filtro de elegibilidade** (vegetação nativa ≥ 10% no ano anterior), removendo linhas fora do critério.
10. **Tratar valores ausentes.**
    - SRTM teve cobertura completa na extração documentada. CHIRPS apresentou lacunas costeiras; conforme o relatório da Unidade 1, elas foram preenchidas com o valor da célula com dado mais próxima, no mesmo ano, e marcadas por `precip_imputada`. Na tabela de modelagem, a precipitação e sua marcação são defasadas para t-1.
    - Distância a estrada/UC ausente (célula sem nenhuma via ou UC num raio grande) não é dado faltante: deve receber um valor alto explícito (ex.: distância máxima observada no estado), não ser tratada como NaN.
    - Qualquer célula com dado realmente ausente após esses tratamentos é documentada e removida, justificando o volume no checkpoint.
11. **Verificar duplicidade e consistência.** Checar que cada (célula, ano) aparece uma única vez e que a soma das frações de código por célula-ano fecha em 100%.
12. **Padronizar tipos e unidades** numa tabela final única: hectares/m² para área, mm/ano para precipitação, metros para distâncias, graus para declividade.
13. **Dividir treino/teste** conforme o protocolo aprovado do Check-in 3: avaliação temporal com todos os municípios (treino 1990–2022, teste 2023–2024) e avaliação espacial e temporal complementar em cinco rodadas. Em cada rodada, ajustar com 1990–2022 de quatro grupos geográficos e testar 2023–2024 do quinto, mantendo municípios inteiros. Ver detalhes e limites no registro em `reports/checkin3/registro.md`.

### 5.3 Cuidados específicos

- **Vazamento temporal:** as features anuais de uma linha (célula, ano *t*) devem usar apenas anos ≤ *t-1*. A extração por ano não aplica essa defasagem automaticamente: ela precisa ser feita na montagem da tabela. A revisão compara as defasagens de vegetação e histórico ao MapBiomas bruto. Estradas e UCs atuais têm a limitação histórica já declarada. A confirmação temporal do MapBiomas também limita a interpretação como previsão em tempo real; o experimento é retrospectivo.
- **Desbalanceamento de classes:** supressão é evento raro por célula-ano; a proporção real só fica clara depois do passo 9. Se a prevalência de positivos ficar muito baixa (abaixo de ~3–5%), técnicas de balanceamento (class weights, undersampling da classe majoritária) entram na etapa de modelagem, não na de limpeza — os dados brutos não devem ser alterados artificialmente antes disso.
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

## 7. Trabalho futuro (fora do escopo deste checkpoint)

- Migrar/comparar com XGBoost, incluindo `scale_pos_weight` e tuning de hiperparâmetros.
- Testar undersampling/SMOTE caso o recall do baseline fique insatisfatório.
- Alvo de regressão (área suprimida) como resultado complementar.
- Teste de sensibilidade com grid de 5×5 km (Seção 2).
- Features de fase 2 descartadas na Seção 1.2 (SIDRA, BDQueimadas).
