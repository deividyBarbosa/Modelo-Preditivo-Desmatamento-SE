# Revisão e proposta de avaliação do Check-in 3

Data: 3 de novembro de 2026. Status: proposta histórica substituída pela avaliação temporal completa e cinco rodadas espaciais, aprovada pelo usuário. O conteúdo abaixo preserva a comparação inicial, não o protocolo em execução. Consulte `checkin3/registro.md` e `checkin3/protocolo.json`.

## Base disponível e validação

A tabela recebida `data/processed/tabela_celula_ano.parquet` tem 437.939 linhas, 16.769 células distintas, 75 municípios e anos de 1990 a 2024. Não há nulos nem duplicatas de célula/ano.

O comando `python -m src.revisar_checkin3` reproduz a revisão e grava `reports/revisao_checkin3.json`, incluindo o SHA-256 da tabela. Requer as dependências do projeto instaladas. As 13 verificações passaram na execução desta data, incluindo correspondência com o MapBiomas bruto para alvo, vegetação em t-1, média e contagem de anos com supressão em t-3 a t-1, e seleção exata de linhas elegíveis com vegetação ≥ 10% em t-1.

Isso não constitui validação integral da construção da tabela: não foi recebido o script original de montagem. A vizinhança, a imputação da chuva e as camadas estáticas ainda não foram reconstituídas nesta revisão. Os intermediários processados de CHIRPS, OSM e CNUC não estão presentes separadamente, embora suas colunas estejam na tabela recebida.

## Proposta espacial e temporal

O planejamento exige reservar municípios inteiros, mas não define quantidade nem seleção. Propõe-se reservar 20% dos municípios (15 de 75), por sorteio sem reposição, com códigos ordenados e `numpy.random.default_rng(42)`. O percentual é uma proposta nova, não um requisito documental. A semente 42 já consta em `src/config.py`.

A escolha usa apenas os identificadores municipais presentes até 2022, sem consultar alvos ou desempenho do período de teste. Não garante representatividade de biomas, área ou prevalência. Os 20% se referem ao número de municípios, não ao número de linhas.

| Grupo | Anos | Municípios | Linhas | Uso proposto |
|---|---|---:|---:|---|
| Treino | 1990–2022 | 60 não reservados | 360.787 | Ajustar o modelo |
| Teste temporal | 2023–2024 | Os mesmos 60 | 19.665 | Avaliar anos futuros em território conhecido |
| Teste espacial e temporal | 2023–2024 | 15 reservados | 3.285 | Avaliar anos futuros em municípios fora do ajuste |
| Histórico reservado | 1990–2022 | Os 15 reservados | 54.202 | Não usar para ajustar o modelo |

Municípios reservados propostos: Barra dos Coqueiros, Boquim, Carmópolis, Itabi, Maruim, Neópolis, Pacatuba, Poço Verde, Riachão do Dantas, Santo Amaro das Brotas, São Domingos, São Francisco, Siriri, Tomar do Geru e Umbaúba. Os códigos estão no relatório JSON.

Os dois testes devem ser apresentados separadamente. Municípios distintos ainda podem conter células vizinhas: essa divisão não elimina toda autocorrelação espacial. Não se propõe buffer espacial nesta primeira versão. O histórico anterior ao ano previsto continua disponível para construir features observacionais; isso é diferente de usar as linhas dos municípios reservados para ajustar o modelo.

## Etapa seguinte, após decisão da divisão

Treinar o Random Forest com `class_weight="balanced"` e comparar com um baseline trivial, conforme o planejamento. Definir explicitamente a lista de preditores: `alvo_area_ha` deriva do evento do próprio ano e não pode entrar como feature. Identificadores, município e coordenadas também exigem uma decisão explícita antes do ajuste. As features anuais devem usar apenas dados anteriores ao ano previsto.

Reportar as métricas previstas na seção 6.4 do planejamento, com os resultados dos dois testes separados. Antes da implementação, registrar a convenção numérica da AUC-PR e o limiar de classificação. Não escolher configurações pelos resultados dos conjuntos de teste.

No treino candidato, 35,27% das linhas são positivas; portanto, a hipótese documental de evento muito raro não se confirmou nessa tabela com esse alvo e essa elegibilidade. O tratamento `balanced` permanece o baseline planejado; sua utilidade será avaliada pelas métricas.
