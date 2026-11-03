# Registro do Check-in 3

## Entrega executada

Implementada e executada a avaliação aprovada pelo usuário: um baseline temporal em todo o estado e cinco rodadas espaciais e temporais com municípios inteiros. Cada um dos seis ajustes Random Forest foi acompanhado por um baseline trivial próprio. Há modelo salvo para demonstração de inferência via terminal, métricas reais da execução e verificações reproduzíveis.

Execução concluída em 2026-11-03T11:54:54.970368-03:00 (America/Sao_Paulo). O tempo registrado do ciclo de treinamento, avaliação e persistência foi de 203.3 segundos; esse tempo não inclui instalação, preparação dos grupos, geração final dos gráficos nem verificações posteriores. Não houve tuning, escolha por resultados de teste, alteração do alvo ou repetição de extrações.

## Dados e rastreabilidade

A tabela recebida tem 437,939 linhas, 16,769 células, 75 municípios e anos de 1990–2024. O ajuste temporal usa 414.989 linhas de 1990–2022; o teste contém 22.950 linhas de 2023–2024. O ano 2025 não foi usado na modelagem. O limiar de elegibilidade é vegetação nativa ≥ 10% em t-1, conforme decisão do usuário.

SHA-256 da tabela: `68fcff57d925ce7642ad201efb9ee4c8f26bdf010e3a0a8983d8633b6064bcea`. O protocolo registra também o hash da malha municipal, a lista de features, todos os parâmetros explicitamente escolhidos, a semente e a associação município/grupo. `execucao.json` registra o hash do script de avaliação e o ambiente. As extrações recebidas foram preservadas.

## Formação dos grupos

Usaram-se os centroides das geometrias municipais em EPSG:31984 e a quantidade de linhas elegíveis até 2022. A divisão é determinística: em cada etapa, ordenar os municípios pelo eixo de maior extensão (leste ou norte), com desempate por código; escolher o corte cujo volume histórico acumulado fique mais próximo da proporção necessária para os grupos restantes; repetir até formar cinco grupos.

Não se usaram alvos futuros, métricas, biomas presumidos ou sorteio para escolher os grupos. O balanceamento é pelo volume de linhas históricas, não por número de municípios nem por prevalência. Municípios inteiros permanecem em um único grupo. Os cortes por centroide não garantem contiguidade topológica, igualdade de área ou independência espacial. Não foi aplicada faixa de exclusão.

O protocolo, a lista dos 75 municípios e o mapa foram gravados antes do ajuste dos modelos. A proposta inicial de sortear 15 municípios foi substituída e permanece nos relatórios anteriores somente como histórico da decisão.

![Cinco grupos de municípios](grupos_espaciais.png)

## Preditores e configurações

Foram usados 13 preditores disponíveis na tabela: `veg_t1`, `sup_media_3a`, `anos_sup_3a`, `viz_sup_t1`, `precip_t1`, `precip_imputada_t1`, `declividade_graus`, `elevacao_m`, `dist_estrada_m`, `frac_uc`, `frac_uc_integral`, `dist_uc_m` e `dist_uc_integral_m`.

Não entraram como preditores `alvo`, `alvo_area_ha`, ano, identificador da célula, códigos/nomes municipais ou coordenadas. `alvo_area_ha` contém informação do evento previsto e seria vazamento direto. Coordenadas serviram à referência espacial, não ao classificador.

Random Forest: 100 árvores, `criterion="gini"`, `max_depth=None`, `min_samples_split=2`, `min_samples_leaf=1`, `max_features="sqrt"`, `bootstrap=True`, `class_weight="balanced"`, `random_state=42` e `n_jobs=2`. Não houve normalização, reamostragem ou ajuste de hiperparâmetros. Não se usaram os testes para escolher limiar: a classe é a retornada por `predict`, com escore > 0,5 para classe 1 e empate em 0,5 resolvido como classe 0.

O baseline trivial é `DummyClassifier(strategy="prior")`: atribui a cada linha a prevalência aprendida somente no respectivo treino e prevê a classe majoritária. Todos os treinos tiveram maioria negativa. As métricas de precisão, recall e F1 com denominador nulo usam zero explicitamente.

## Resultados obtidos

As duas medidas de área PR não são sinônimos. Reportam-se Average Precision (AP, média de precisão ponderada pelos incrementos de recall) e AUC-PR por integração trapezoidal, ambas definidas antes da execução. A comparação de ranking com o baseline constante deve dar atenção à AP, além do recall, sem interpretar a interpolação trapezoidal como evidência isolada de habilidade.

| Cenário | Modelo | AP | AUC-PR trapezoidal | Recall | Precisão | F1 | Acurácia |
|---|---|---:|---:|---:|---:|---:|---:|
| temporal | trivial | 0.3541 | 0.6771 | 0.0000 | 0.0000 | 0.0000 | 0.6459 |
| temporal | random_forest | 0.5579 | 0.5604 | 0.5268 | 0.5439 | 0.5352 | 0.6760 |
| espacial_agregado | trivial | 0.3107 | 0.3443 | 0.0000 | 0.0000 | 0.0000 | 0.6459 |
| espacial_agregado | random_forest | 0.5460 | 0.5489 | 0.4960 | 0.5499 | 0.5216 | 0.6778 |

No caso temporal, o baseline tem escore constante: sua AP é igual à prevalência do teste, mas a AUC trapezoidal é 0,6771 por interpolar entre os pontos extremos da curva. Isso não significa que ele discrimina os eventos: seu recall é zero. Esse efeito também explica a linha diagonal do baseline no gráfico temporal. Não ocultamos essa diferença de convenção.

No agregado espacial, as cinco probabilidades constantes dos baselines podem ser diferentes porque cada treino tem uma prevalência própria. A AP agregada trivial não precisa ser igual à prevalência global. As métricas agregadas são calculadas concatenando as predições de cada grupo fora do respectivo ajuste, não pela média das métricas dos grupos.

| Grupo espacial | Municípios | Linhas históricas reservadas | Linhas de teste | Prevalência teste | AP RF | AP trivial | Recall RF | F1 RF |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 13 | 83198 | 4989 | 0.4251 | 0.6174 | 0.4251 | 0.6365 | 0.6157 |
| 2 | 12 | 78323 | 4679 | 0.2171 | 0.4042 | 0.2171 | 0.3199 | 0.3821 |
| 3 | 6 | 83596 | 4214 | 0.4414 | 0.6200 | 0.4414 | 0.4919 | 0.5424 |
| 4 | 13 | 84718 | 3881 | 0.3837 | 0.5204 | 0.3837 | 0.5547 | 0.5266 |
| 5 | 31 | 85154 | 5187 | 0.3164 | 0.4747 | 0.3164 | 0.3748 | 0.4301 |

A média não ponderada da AP do Random Forest nos cinco grupos é 0.5273, com desvio padrão descritivo 0.0833. A média de recall é 0.4756. O arquivo `resumo_grupos.csv` contém média, desvio padrão descritivo, mínimo e máximo para todas as métricas. A dispersão entre cinco grupos não é um intervalo de confiança: os modelos compartilham parte dos dados de treino.

O Random Forest apresenta AP superior ao trivial em todos os grupos, mas não supera sua acurácia em todos eles. No grupo 2, por exemplo, o trivial tem acurácia 0,7829 e o Random Forest 0,7754; o trivial não identifica nenhum positivo. Isso sustenta a escolha documental de não usar acurácia como critério principal.

![Curvas PR e matrizes de confusão](avaliacao.png)

## Validação executada

- As 13 verificações da revisão dos dados passaram: ausência de nulos e duplicatas, domínio de alvo/anos, continuidade anual por célula no MapBiomas, correspondência do alvo, vegetação em t-1, média e contagem de supressão nos três anos anteriores e conjunto exato de linhas elegíveis.
- Cada rodada espacial rejeita partições vazias, partições sem duas classes e municípios compartilhados entre seu treino e seu teste.
- As 21 verificações posteriores passaram: 75 municípios únicos, cinco grupos, correspondência com o protocolo, cobertura e unicidade das predições, valores de probabilidade válidos, alvos alinhados à fonte, matrizes de confusão recalculadas e exclusão explícita de alvos/identificadores dos preditores.
- O modelo temporal salvo foi recarregado e reproduziu as classes e os escores das 22.950 linhas de teste (tolerância absoluta de 1e-12 para os escores).
- A demonstração carregou esse modelo e inferiu cinco células de 2024 sem reajustá-lo.

Esses resultados validam partes da tabela e a execução do pipeline de avaliação. Não equivalem à reconstrução e validação integral de todo o pipeline de extração e construção do dataset.

## Limitações para declarar na apresentação

1. O script original de montagem da tabela não foi recebido. A definição exata de vizinhança, a imputação de precipitação e as camadas estáticas não foram reconstituídas nesta revisão. Os intermediários processados de chuva, estradas e UCs não vieram separadamente. Suas colunas estão na tabela recebida, mas sua construção não está integralmente auditada.
2. O teste é retrospectivo. Embora os campos anuais indiquem t-1, a confirmação temporal usada no produto MapBiomas pode depender de anos posteriores. Não foi demonstrada a disponibilidade operacional dessas features no início de cada ano previsto. O teste de 2024 usa as observações de 2023; isso representa previsão anual atualizada, não uma previsão de dois anos feita toda ao fim de 2022.
3. OSM e CNUC são fotografias aplicadas ao passado; não foi reconstruída sua evolução histórica.
4. Municípios de grupos diferentes podem compartilhar fronteiras e células próximas. A escala da autocorrelação não foi estimada, e não se afirma independência espacial completa.
5. Escores de Random Forest com pesos de classe não foram calibrados; a demonstração os apresenta como escores, sem afirmar probabilidades operacionais confiáveis.
6. O alvo é qualquer pixel de supressão na célula. Na tabela elegível, a prevalência positiva global é 34,95%, portanto a hipótese inicial de evento muito raro não se confirmou. O peso `balanced` foi mantido por ser o baseline planejado, não por ter sido demonstrado superior a uma versão sem peso.
7. Os testes finais não devem ser reutilizados para tuning. Melhorias futuras precisam de validação anterior a 2023 e registro de que estes resultados já foram observados.

## Como reproduzir e demonstrar

Na raiz do projeto, com os dados recebidos nos caminhos descritos no README:

```powershell
python -m pip install -r requirements.txt
python -m src.revisar_checkin3
python -m src.avaliar_baseline --preparar
python -m src.avaliar_baseline
python -m src.verificar_resultados
python -m src.demonstrar_prototipo --ano 2024 --limite 5
python -m src.relatar_checkin3
```

Para mostrar a inferência do protótipo já treinado no terminal, basta o comando `src.demonstrar_prototipo`. Ele lista célula, ano, município, escore e classe prevista. Os arquivos de modelo são locais e confiáveis do próprio projeto; não são entrada externa para a demonstração. Também há uma tela local com mapa, tabela municipal e filtro de ano: execute `.\.venv\Scripts\python.exe -m src.painel`. A tela agrega os escores das previsões temporais salvas, sem treinar ou executar nova inferência. Veja `interface.md`.

Roteiro sugerido para o Check-in 3: explicar alvo e elegibilidade; mostrar o mapa dos grupos e o protocolo; executar a demonstração sem treinar novamente; abrir a tabela de métricas e as matrizes; mostrar os relatórios das verificações; declarar as limitações de reconstrução e disponibilidade temporal.

## Arquivos e alterações

- `src/avaliar_baseline.py`: preparação dos grupos, protocolo, treinamentos, predições, métricas e gráficos.
- `src/demonstrar_prototipo.py`: inferência com o modelo temporal salvo.
- `src/verificar_resultados.py`: conferência das saídas e reprodução da inferência.
- `src/relatar_checkin3.py`: gera este registro e o resumo descritivo dos grupos a partir dos resultados.
- `src/revisar_checkin3.py` e `src/comparar_divisoes.py`: revisão da tabela e diagnóstico das propostas anteriores.
- `README.md`: instalação, entradas, execução e localização dos resultados.
- `checkpoint-dados-modelo.md`: elegibilidade ≥ 10%, fontes efetivamente usadas, lacunas do CHIRPS, janela temporal, cuidados com defasagem e protocolo aprovado.
- `requirements.txt`: declaração direta de `pyogrio`, `scipy`, `joblib` e `matplotlib`, além das dependências existentes.
- `reports/checkin3/`: protocolo, associação município/grupo, gráficos, métricas JSON/CSV, resumo, ambiente e verificações.
- `data/processed/checkin3/`: predições individuais incluídas no Git para a tela; modelo temporal (~258 MB) ignorado pelo Git. A malha `data/raw/municipios_se.gpkg` também está incluída para permitir abrir a tela após o pull. Os cinco modelos espaciais não foram persistidos; suas predições foram salvas e podem ser reproduzidas pelo comando completo.

Não foram feitos commit, push ou publicação. Os dados de entrada não foram alterados. Para executar neste atendimento, as bibliotecas de avaliação foram instaladas em uma pasta temporária, sem modificar o Python global. Para uso local, prefira o ambiente virtual documentado no README.

## Ambiente observado

Python 3.14.7. Versões efetivamente carregadas:

- numpy: 2.5.4
- pandas: 3.1.0
- pyarrow: 26.0.1
- scikit-learn: 1.9.1
- scipy: 1.18.1
- joblib: 1.6.0
- shapely: 2.2.0
- matplotlib: 3.11.2

`requirements.txt` declara dependências, mas não fixa o ambiente inteiro. As versões acima são um registro da execução, não um lockfile completo de todas as dependências transitivas.

## Referências técnicas

- [RandomForestClassifier](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestClassifier.html).
- [Average Precision e sua diferença em relação à interpolação trapezoidal](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.average_precision_score.html).
- [Validação com dados agrupados](https://scikit-learn.org/stable/modules/cross_validation.html#cross-validation-iterators-for-grouped-data).
- [Roberts et al., 2017: validação de dados com estrutura espacial e temporal](https://doi.org/10.1111/ecog.02881).
