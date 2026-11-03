# Comparação das propostas de avaliação

Data: 3 de novembro de 2026. Nenhum modelo foi treinado nesta comparação. A proposta anterior não foi aprovada nem aplicada ao treinamento. Posteriormente, o usuário aprovou a recomendação revisada abaixo; sua implementação está documentada em `checkin3/registro.md` e `checkin3/protocolo.json`.

## Evidências da base

O comando `python -m src.comparar_divisoes` gera `reports/comparacao_divisoes.json`. A análise não seleciona divisões com base em alvos ou métricas de 2023–2024.

- Há 414.989 linhas em 1990–2022 e 22.950 em 2023–2024.
- O sorteio inicial reserva 15 dos 75 municípios, mas apenas 54.202 linhas históricas (13,1%) e 3.285 linhas futuras (14,3%). Percentual de municípios não equivale a percentual de amostras.
- Nos 100 sorteios com sementes 0 a 99, os 15 municípios reservados contêm entre 36.733 e 134.364 linhas históricas. Essa variação mostra desequilíbrio de tamanho, não variação comprovada de desempenho: nenhum modelo foi ajustado.
- Na semente 42, uma exclusão exploratória do treino a até 1,5 km dos centroides das células históricas reservadas retira mais 13.744 linhas. Restam 347.043.
- Exclusões exploratórias a até 5 km e 10 km retiram, respectivamente, mais 56.338 e 117.727 linhas, deixando 304.449 e 243.060.

Essas distâncias são entre centroides de células elegíveis históricas, não entre limites municipais. Os raios não foram estimados por autocorrelação. São diagnósticos de custo amostral, não raios recomendados nem garantias de independência. Não se deve igualar a resolução nominal do CHIRPS ao alcance da autocorrelação.

## Comparação

| Proposta | Vantagem | Limitação |
|---|---|---|
| Sorteio único de 15 municípios | Simples, reproduzível e preserva municípios inteiros | Resultado depende de uma seleção; grupos têm tamanhos diferentes; fronteiras não afastam células próximas; retira histórico do ajuste do modelo principal |
| Sorteio municipal com exclusão por distância | Impõe separação entre células de treino e das áreas reservadas | Perde mais dados e exige justificar o raio; municípios dispersos criam muitas fronteiras; distância sozinha não comprova independência |
| Teste em uma região contígua | Avalia transferência para uma região inteira | A região escolhida pode ter ambiente diferente; uma região só não representa todo o estado; fronteiras continuam próximas sem exclusão |
| Teste temporal com todo o estado | Usa todo o histórico e responde à previsão de anos futuros em Sergipe | Não mede transferência para municípios ausentes do ajuste; sozinho não cumpre a avaliação espacial planejada |
| Teste temporal completo mais avaliação espacial em cinco rodadas | Separa as duas perguntas, usa todos os municípios na avaliação espacial e reduz a dependência de um único sorteio | Requer seis ajustes de cada modelo (um temporal e cinco espaciais); grupos geográficos e eventual exclusão ainda precisam ser definidos; blocos podem induzir extrapolação ambiental |

Separação de grupos não é sinônimo de independência espacial. A documentação do scikit-learn garante a ausência do mesmo grupo em treino e validação, não distância entre grupos: [validação de dados agrupados](https://scikit-learn.org/stable/modules/cross_validation.html#cross-validation-iterators-for-grouped-data).

Roberts et al. discutem o risco de subestimar erros ao ignorar dependência espacial e temporal e o risco oposto de criar extrapolação excessiva com blocos. A escolha deve corresponder ao objetivo da previsão: [artigo de 2017](https://doi.org/10.1111/ecog.02881).

## Recomendação revisada

Esta é uma proposta de protocolo, não evidência de melhor desempenho.

1. **Avaliação temporal principal:** ajustar em 1990–2022 com os 75 municípios e avaliar 2023–2024 em todo o estado. São 414.989 linhas históricas e 22.950 futuras. Essa avaliação responde se o modelo prevê anos futuros no território com histórico disponível.
2. **Avaliação espacial e temporal complementar:** definir cinco grupos geográficos de municípios inteiros, usando apenas geometria e, para evitar desequilíbrio extremo, volumes históricos até 2022. Em cada rodada, ajustar com 1990–2022 de quatro grupos e avaliar apenas 2023–2024 do quinto. Cada município participa do teste espacial uma vez. A regra geográfica concreta e os grupos devem ser publicados antes dos ajustes; não estão definidos por este documento. Não usar `GroupKFold` municipal como substituto automático de blocos geográficos.
3. **Resultados separados:** reportar métricas temporais, métricas espaciais por grupo e métricas calculadas sobre todas as predições espaciais fora do treino, além da variação entre grupos. As métricas agrupadas e a média das métricas por grupo respondem a ponderações diferentes e devem ser identificadas. As rodadas compartilham dados de treino; sua dispersão não é um intervalo de confiança baseado em amostras independentes.
4. **Distância:** antes de afirmar generalização para áreas afastadas, analisar a escala espacial com dados anteriores a 2023. Uma análise de sensibilidade com exclusão por distância pode ser um complemento; não fixar 5 km apenas por conveniência ou pela resolução da chuva. Sem essa etapa, descrever o resultado como transferência entre grupos geográficos, sem afirmar independência espacial completa.
5. **Proteção do teste:** fixar features, limiar, métricas e configurações antes da avaliação final. Se houver tuning, usar cortes temporais anteriores a 2023 com agrupamento espacial apropriado; não escolher grupos, raios ou modelos pelas métricas finais de 2023–2024. O histórico de features em t-1 pode ser usado se disponível no cenário anual; isso não equivale a ajustar o modelo com os alvos do grupo reservado. Features espaciais e imputação ainda precisam de auditoria para sustentar essa disponibilidade.

Cinco rodadas são uma proposta prática nova, não uma obrigação documental. Esse protocolo preserva a exigência de avaliar tempo e municípios fora do ajuste, sem reservar permanentemente 15 municípios para o modelo temporal. Não afirma que as seis estimativas medem o mesmo cenário de uso.

Para uma entrega mais curta, o sorteio municipal com resultados temporais e espaciais separados continua utilizável como baseline, desde que a dependência da seleção e a proximidade das fronteiras sejam declaradas. Não apresentá-lo como prova de independência espacial.
