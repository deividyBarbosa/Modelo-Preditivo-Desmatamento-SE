# Modelo de risco de desmatamento em Sergipe

## Abrir a tela

Na raiz do projeto:

```powershell
.\.venv\Scripts\python.exe -m src.painel --porta 8503
```

O navegador abre com **desempenho dos modelos, mapa, tabela por município, importância das variáveis e download dos dados em JSON**. Para fechar, pressione `Ctrl+C` no terminal. Depois de atualizar o código (`git pull`), feche e abra o painel de novo: o servidor não recarrega o código sozinho.

**Primeira vez nesta máquina?** Prepare o ambiente antes. A avaliação do Check-in 3 foi executada com **Python 3.14.7**, e o ambiente foi reproduzido com **Python 3.13.12** e as mesmas versões de bibliotecas, que estão fixadas em `requirements.txt`:

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Use o Python 3.13 ou mais novo. Se `python --version` mostrar uma versão mais antiga (como 3.10), crie o ambiente com o executável do Python 3.13 (por exemplo, `C:\caminho\para\python313\python.exe -m venv .venv`): o scikit-learn 1.9.1 não instala nas versões antigas. As versões fixadas importam: com o scikit-learn 1.2.2, o mesmo Random Forest, com a mesma tabela e a mesma semente, deu recall de 0,364 no teste temporal, contra 0,527 com a 1.9.1. O AP quase não mudou (0,557 e 0,558).

**Os dados necessários para a tela estão incluídos no repositório:**

- `data/raw/municipios_se.gpkg`
- `data/processed/checkin3/predicoes.parquet`

Depois do pull e da instalação das dependências, o painel usa as previsões já salvas, sem precisar receber outros arquivos, carregar o modelo ou treinar novamente. Os demais dados de extração e treinamento continuam sendo compartilhados separadamente.

## Sobre o projeto

Baseline do Check-in 3: classificação de supressão por célula de 1 km e ano, com Random Forest e comparação com dois preditores simples: o trivial (prevalência histórica) e a persistência (prevê supressão se houve no ano anterior). A avaliação usa corte temporal e cinco rodadas com grupos geográficos de municípios inteiros. Há ainda uma ablação da variável de vizinhança e a importância das variáveis, usadas para responder se o grid agrega informação ao modelo.

## Preparação

Execute os comandos na raiz do repositório, com Python e as dependências instaladas:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Para refazer a avaliação, além do ambiente instalado, são necessários:

- `data/processed/tabela_celula_ano.parquet`: tabela célula-ano, gerada por `src.montar_tabela` (ver "Reconstruir a tabela") ou recebida da equipe.
- `data/raw/municipios_se.gpkg`: malha municipal em EPSG:31984 (incluída no repositório).
- `data/raw/mapbiomas_frac_celula_ano.parquet`: necessário para o baseline de persistência e para reproduzir a revisão da tabela.

Os arquivos de `data/` fora das exceções do `.gitignore` não vão no Git e são compartilhados separadamente.

## Execução

Para abrir a tela simples de demonstração no navegador:

```powershell
.\.venv\Scripts\python.exe -m src.painel
```

A tela tem três abas:

- **Mapa:** aviso de interpretação, três indicadores, mapa por nível de atenção (baixo, médio, alto) ou pelo que aconteceu, tabela com busca e a explicação do município selecionado em frases.
- **Confiabilidade do modelo:** acertos em linguagem simples, comparação com a repetição do ano anterior, onde o modelo falha (viés).
- **Detalhes técnicos:** métricas dos três modelos, resultados por município, decomposição do escore, importância das variáveis, dependência parcial, viés por grupo e variação dos parâmetros.

O nível de atenção divide em três terços os municípios com pelo menos 10 células, pela ordem do escore médio. Filtro de ano (2023 ou 2024) e botão "Baixar dados (JSON)". Os dados vêm de `reports/checkin3/` e `reports/checkin4/`; se os arquivos opcionais faltarem, a seção correspondente não aparece. Cada aba tem endereço próprio (`#mapa`, `#confiabilidade`, `#tecnico`).

O escore é a média, por município, da saída do Random Forest nas células elegíveis, calculada a partir das previsões temporais já salvas em `data/processed/checkin3/predicoes.parquet`. A página não inicia treinamento nem nova inferência. Encerre com `Ctrl+C` no terminal. O endereço padrão é `http://127.0.0.1:8501`; para usar outra porta, acrescente `--porta 8502`.

Para reproduzir a avaliação pelo terminal:

```powershell
python -m src.revisar_checkin3
python -m src.avaliar_baseline --preparar
python -m src.avaliar_baseline
python -m src.verificar_resultados
python -m src.demonstrar_prototipo --ano 2024 --limite 5
python -m src.relatar_checkin3
```

`--preparar` grava o protocolo e os cinco grupos sem ajustar modelos. A execução completa treina um modelo temporal e cinco modelos espaciais, todos com a mesma configuração, sem tuning. Executar novamente substitui os relatórios e o modelo temporal. A demonstração carrega esse modelo e faz inferência em linhas do ano escolhido, sem novo treinamento.

O script de revisão também mantém, como comparação histórica, o sorteio municipal inicial; essa proposta foi substituída pela avaliação em cinco grupos. O protocolo efetivo está em `reports/checkin3/protocolo.json`.

Comparações adicionais, que não alteram os arquivos da avaliação acima:

```powershell
python -m src.baseline_persistencia
python -m src.ablacao_vizinhanca
python -m src.importancia_variaveis
python -m src.correlacao_escore_taxa
python -m src.variacao_hiperparametros
python -m src.testar_vazamento
python -m src.explicabilidade
python -m src.vies
```

- `baseline_persistencia` prevê supressão no ano *t* se houve supressão em *t-1*, nos mesmos cenários e grupos da avaliação. Grava `reports/checkin3/metricas_persistencia.csv`.
- `ablacao_vizinhanca` treina o Random Forest temporal com e sem `viz_sup_t1` (supressão média dos 8 vizinhos no ano anterior), com duas sementes. Grava `ablacao_vizinhanca.csv`.
- `importancia_variaveis` calcula a queda no AP ao embaralhar cada variável no teste (5 repetições). Grava `importancia_variaveis.csv`.
- `correlacao_escore_taxa` compara o escore médio e a taxa observada por município. Grava o gráfico e as tabelas `correlacao_*` em `reports/checkin3/`.
- `variacao_hiperparametros` varia um parâmetro do Random Forest por vez, escolhe pela validação em 2020–2022 e avalia no teste apenas a referência e a melhor variação. Grava `reports/checkin4/`.
- `explicabilidade` gera a dependência parcial das quatro variáveis principais e a decomposição do escore por município. Grava `reports/checkin4/explicabilidade*` (texto em `explicabilidade.md`).
- `vies` mede recall, falso positivo, AP e calibração por grupo no teste, com intervalos por reamostragem de municípios. Grava `reports/checkin4/vies*` (texto em `vies.md`).
- `testar_vazamento` roda 6 verificações e termina com código 1 se alguma falhar. Toda feature nova precisa ser cadastrada nele, senão o teste falha.

## Reconstruir a tabela

A tabela célula-ano é produzida por `src.montar_tabela` a partir de cinco intermediários. Ordem de execução, na raiz do repositório:

```powershell
python -m src.gerar_grid
python -m src.extrair_mapbiomas --projeto SEU_PROJETO_GEE
python -m src.extrair_chirps --projeto SEU_PROJETO_GEE
python -m src.preencher_chirps
python -m src.extrair_srtm --projeto SEU_PROJETO_GEE
python -m src.extrair_osm
python -m src.extrair_cnuc
python -m src.montar_tabela
```

Antes de começar:

- **Earth Engine:** conta e projeto registrados, e autenticação com `python -c "import ee; ee.Authenticate()"`. `SEU_PROJETO_GEE` é o **ID** do projeto, não o nome exibido. `extrair_mapbiomas` é a etapa mais demorada.
- **OSM:** baixe o extrato do Geofabrik (`https://download.geofabrik.de/south-america/brazil/nordeste-latest.osm.pbf`, cerca de 445 MB) para `data/raw/osm_geofabrik/nordeste-latest.osm.pbf`.
- **CNUC:** baixe o shapefile de agosto de 2025 (`https://dados.mma.gov.br/dataset/44b6dc8a-dc82-4a84-8d95-1b0da7c85dac/resource/6ba9a557-87e8-4882-acb7-b3e0f0ea192d/download/shp_cnuc_2025_08.zip`) para `data/raw/cnuc_2025_08/shp_cnuc_2025_08.zip`. O servidor do MMA pode ser lento.

| Etapa | Saída |
|---|---|
| `gerar_grid` | `data/raw/municipios_se.gpkg`, `data/processed/grid_1km.gpkg` |
| `extrair_mapbiomas` | `data/raw/mapbiomas_frac_celula_ano.parquet` |
| `extrair_chirps` | `data/raw/chirps_celula_ano.parquet` |
| `preencher_chirps` | `data/processed/chirps_celula_ano.parquet` |
| `extrair_srtm` | `data/raw/srtm_celula.parquet` |
| `extrair_osm` | `data/raw/osm_estradas.gpkg`, `data/processed/dist_estrada.parquet` |
| `extrair_cnuc` | `data/processed/uc_celula.parquet` |
| `montar_tabela` | `data/processed/tabela_celula_ano.parquet` |

A tabela usada na avaliação do Check-in 3 tem SHA-256 `68fcff57d925ce7642ad201efb9ee4c8f26bdf010e3a0a8983d8633b6064bcea`, igual ao registrado em `reports/checkin3/protocolo.json`. `montar_tabela` recria uma tabela de conteúdo idêntico a partir dos intermediários, mas o hash do arquivo pode mudar com a versão do `pyarrow`.

## Saídas

- `reports/checkin3/`: protocolo, municípios por grupo, métricas, mapa dos grupos, curvas PR, matrizes de confusão e registro do ambiente de execução.
- `data/processed/checkin3/predicoes.parquet`: predições individuais incluídas no Git para a tela funcionar após o pull.
- `data/processed/checkin3/random_forest_temporal.joblib`: modelo temporal ignorado pelo Git; necessário somente para demonstrar nova inferência no terminal.
- [Registro do Check-in 3](reports/checkin3/registro.md): método, resultados, limitações e roteiro da demonstração.

As métricas espaciais e temporais medem cenários diferentes e são apresentadas separadamente. Os escores não foram calibrados como probabilidades operacionais. A avaliação é retrospectiva: não demonstra que todos os produtos históricos estariam disponíveis em tempo real, especialmente considerando a confirmação temporal do MapBiomas. A tabela usada na avaliação foi gerada por `src/montar_tabela.py` a partir dos intermediários descritos em "Reconstruir a tabela". O vazamento temporal é verificado por `python -m src.testar_vazamento`, que embaralha os dados brutos a partir de um ano T e confirma que nenhuma variável das linhas até T muda, e que recalcula 5000 linhas a partir do MapBiomas e do CHIRPS brutos. Estradas, UCs e relevo são retratos atuais aplicados a todos os anos.
