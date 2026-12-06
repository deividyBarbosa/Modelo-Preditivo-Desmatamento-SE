# Entrega do protótipo de risco de desmatamento em Sergipe

O protótipo avalia retrospectivamente o risco de supressão de vegetação em células de 1 km × 1 km de Sergipe e apresenta os resultados por município. A configuração aprovada para a entrega é o Random Forest do Check-in 3. O mapa e a tabela de desempenho principal usam os resultados dessa configuração. O gráfico do Check-in 4 apresenta a comparação experimental de parâmetros.

## Como apresentar o projeto

Na raiz do repositório, com o ambiente virtual já preparado no Linux, execute o comando abaixo.

```bash
.venv/bin/python -m src.painel --porta 8503
```

O painel abre em `http://127.0.0.1:8503`. Selecione 2023 ou 2024, clique em um município e alterne entre **Escore** e **Taxa observada**. O escore é a média das saídas do modelo nas células elegíveis. A taxa observada é a parcela dessas células onde o MapBiomas registrou alguma supressão. Use **Baixar dados (JSON)** para exportar o ano que está na tela. Para encerrar, pressione Ctrl+C no terminal.

Use o comando a seguir para demonstrar o modelo salvo no terminal.

```bash
.venv/bin/python -m src.demonstrar_prototipo --ano 2024 --limite 5
```

Esse comando usa a tabela célula-ano e o arquivo `data/processed/checkin3/random_forest_temporal.joblib`. Ele mostra o município, a célula, o escore e a classe prevista para cinco exemplos de 2024.

Na apresentação, comece pelo mapa, escolha 2024 e clique em Ilha das Flores. O município tem 32 células elegíveis, das quais 24 registraram supressão. A taxa observada é 75% e o escore médio é 0,533. Em seguida, mostre a tabela de desempenho, que reúne 2023 e 2024, e explique que o modelo conseguiu ordenar o risco melhor que a persistência. Na demonstração de terminal, a célula 4 de Poço Verde retorna escore 0,49 e classe 0, e a célula 8 retorna escore 0,52 e classe 1.

## Dados de entrada e configuração

Cada linha representa uma célula em um ano. Ela é elegível quando tinha pelo menos 10% de vegetação nativa no ano anterior. O alvo vale 1 se houver algum pixel de supressão no ano avaliado e 0 nos demais casos. A avaliação mede a ocorrência de supressão por célula. A área suprimida em hectares fica fora das entradas do modelo.

| Fonte | Entradas do modelo |
|---|---|
| MapBiomas | Vegetação nativa e supressão média dos vizinhos no ano anterior. Média e número de anos com supressão na própria célula nos três anos anteriores. |
| CHIRPS | Chuva do ano anterior e indicador de preenchimento por uma célula próxima. |
| SRTM | Elevação e declividade. |
| OpenStreetMap | Distância à estrada mais próxima entre as vias selecionadas. |
| CNUC | Fração da célula em unidades de conservação e distância às unidades, com medidas específicas para as de proteção integral. |

O modelo usa 13 variáveis, 100 árvores, pesos de classe balanceados e semente 42. O protocolo registra os demais parâmetros, entre eles profundidade sem limite, uma observação mínima por folha e seleção de variáveis por raiz quadrada a cada divisão. O modelo atribui classe 1 a escores acima de 0,5. [Configuração completa](checkin3/protocolo.json)

## Como o modelo foi avaliado

O teste temporal ajustou o modelo com dados de 1990 a 2022 e avaliou 22.950 linhas de 2023 e 2024. Na avaliação espacial e temporal, cada uma das cinco rodadas reservou um grupo inteiro de municípios para o teste. As referências são a regra trivial, que atribui um escore histórico constante, e a persistência, que repete o evento observado no ano anterior.

| Cenário | Modelo | AP | Recall | Precisão | F1 |
|---|---|---:|---:|---:|---:|
| Temporal | Trivial | 0,354 | 0,000 | 0,000 | 0,000 |
| Temporal | Persistência | 0,456 | 0,527 | 0,547 | 0,537 |
| Temporal | Random Forest | 0,558 | 0,527 | 0,544 | 0,535 |
| Espacial agregado | Random Forest | 0,546 | 0,496 | 0,550 | 0,522 |

A AP sintetiza a qualidade da ordenação dos casos por risco. O recall é a parcela de casos observados que o modelo sinalizou. A precisão é a parcela dos alertas que correspondeu a casos observados. O F1 combina precisão e recall. No teste temporal, o Random Forest teve AP maior que a persistência. Com o limiar de 0,5, os dois tiveram F1 semelhante.

| Grupo reservado | Linhas de teste | AP do Random Forest | AP da persistência | AP do trivial |
|---|---:|---:|---:|---:|
| 1 | 4.989 | 0,617 | 0,526 | 0,425 |
| 2 | 4.679 | 0,404 | 0,317 | 0,217 |
| 3 | 4.214 | 0,620 | 0,544 | 0,441 |
| 4 | 3.881 | 0,520 | 0,449 | 0,384 |
| 5 | 5.187 | 0,475 | 0,405 | 0,316 |

O resultado espacial agregado reúne as previsões dos cinco grupos, cada uma produzida por um modelo treinado nos outros quatro. Como municípios de grupos diferentes podem fazer divisa, células próximas podem aparecer em lados diferentes da divisão. [Métricas oficiais](checkin3/metricas.csv) · [Métricas da persistência](checkin3/metricas_persistencia.csv)

## Limites de interpretação

- **Disponibilidade dos dados.** A previsão de 2024 usa informações referentes a 2023. A confirmação anual do MapBiomas pode depender de observações posteriores, e a disponibilidade de todas as entradas na data de uma previsão real ainda precisa ser validada.
- **Camadas estáticas.** Relevo, estradas e unidades de conservação mantêm os mesmos valores por célula no histórico. A evolução das estradas e das áreas protegidas ao longo dos anos ficou fora da reconstrução.
- **Escore municipal.** É a média dos escores das células elegíveis. Indica posição relativa de risco. A calibração como probabilidade ainda precisa ser verificada.
- **Taxa observada.** É a proporção de células elegíveis onde ocorreu supressão, independentemente de quantos hectares foram afetados em cada célula.

## Dados e reprodução

Para abrir o painel a partir do Git, a cópia já inclui `data/raw/municipios_se.gpkg`, `data/processed/checkin3/predicoes.parquet` e os relatórios que alimentam a tela. Para reproduzir a avaliação em outra máquina, solicite à equipe os dois Parquets abaixo e copie-os para os caminhos indicados. Eles foram fornecidos pela equipe para esta instalação. Quem também quiser executar a demonstração pode gerar o modelo treinando com a receita abaixo ou obter com a equipe o modelo oficial correspondente.

| Arquivo | SHA-256 verificado nesta cópia |
|---|---|
| `data/processed/tabela_celula_ano.parquet` | `68fcff57d925ce7642ad201efb9ee4c8f26bdf010e3a0a8983d8633b6064bcea` |
| `data/raw/mapbiomas_frac_celula_ano.parquet` | `52e8a26f9b76094c74a44d273cff3d3265934d92fb1ba6f720be79440fd0a37c` |

O hash da tabela célula-ano coincide com o protocolo oficial. O hash do MapBiomas identifica a cópia recebida. A revisão conferiu a tabela de 437.939 linhas e aprovou as 13 verificações, incluindo a definição do alvo, os dados de vegetação e o histórico de supressão.

Na raiz da cópia nova, com Python 3.13 instalado no Linux, crie o ambiente e instale as dependências. O README registra os comandos para Windows.

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Com os dois Parquets nas pastas indicadas, execute a revisão, prepare os grupos, treine os modelos, calcule a persistência e verifique os resultados. Use o último comando para conferir a inferência do modelo salvo.

```bash
.venv/bin/python -m src.revisar_checkin3
.venv/bin/python -m src.avaliar_baseline --preparar
.venv/bin/python -m src.avaliar_baseline
.venv/bin/python -m src.baseline_persistencia
.venv/bin/python -m src.verificar_resultados
.venv/bin/python -m src.demonstrar_prototipo --ano 2024 --limite 5
```

A execução grava resultados no projeto. Se você precisar preservar os relatórios de referência, execute em uma cópia separada com os mesmos dados. Nesta máquina, o ambiente usado foi Python 3.13.18 com scikit-learn 1.9.1.

## Verificações e dados adicionais

O comando de preparação reproduziu o protocolo e a lista dos cinco grupos de municípios. Os dois arquivos gerados coincidiram com os arquivos oficiais do Check-in 3.

O treinamento foi reexecutado em uma cópia separada. As métricas do Random Forest, da regra trivial e da persistência coincidiram com as de referência. O Parquet reproduzido também coincidiu com as previsões de referência, com tolerância numérica absoluta de 10⁻¹². As 21 verificações posteriores passaram, incluindo a reprodução dos escores pelo modelo salvo. A demonstração retornou cinco células de 2024 em Poço Verde.

O painel foi testado em uma cópia separada, criada a partir dos arquivos versionados, com um ambiente virtual novo. As dependências do `requirements.txt` foram instaladas a partir de pacotes em cache local. No navegador, passaram o carregamento das métricas e do mapa, o filtro de ano, a seleção de município, a alternância do indicador e o download JSON. O arquivo exportado continha os 75 municípios e os mesmos dados exibidos para 2023.

A grade e o relevo fornecidos foram conferidos contra a tabela oficial. A associação municipal, a elevação e a declividade coincidiram nas 16.769 células. A supressão nos vizinhos do ano anterior foi recalculada com a grade e o MapBiomas e coincidiu nas 437.939 linhas. Também passaram, em execução isolada, três verificações do teste de vazamento. As entradas excluem as colunas proibidas, treino e teste usam anos distintos e as sete variáveis estáticas mantêm um valor por célula.

A execução integral de `src.testar_vazamento` ainda requer `data/processed/chirps_celula_ano.parquet`, `data/processed/dist_estrada.parquet` e `data/processed/uc_celula.parquet`. A reconstrução e as verificações que dependem dela seguem pendentes. Os arquivos podem ser obtidos com a equipe ou gerados com a sequência do README. A avaliação de anos futuros exige uma rotina de inferência com histórico disponível na data da previsão.

## Referências

- [Instalação e reconstrução dos dados](../README.md)
- [Protocolo da avaliação](checkin3/protocolo.json)
- [Registro da avaliação e limitações](checkin3/registro.md)
- [Experimento de hiperparâmetros](checkin4/variacao_hiperparametros.md)
