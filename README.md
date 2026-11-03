# Modelo de risco de desmatamento em Sergipe

## Abrir a tela

Na raiz do projeto:

```powershell
.\.venv\Scripts\python.exe -m src.painel --porta 8503
```

O navegador abre com **mapa, tabela e filtro de ano**. Para fechar, pressione `Ctrl+C` no terminal.

**Primeira vez nesta máquina?** Prepare o ambiente antes:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**Os dados necessários para a tela estão incluídos no repositório:**

- `data/raw/municipios_se.gpkg`
- `data/processed/checkin3/predicoes.parquet`

Depois do pull e da instalação das dependências, o painel usa as previsões já salvas, sem precisar receber outros arquivos, carregar o modelo ou treinar novamente. Os demais dados de extração e treinamento continuam sendo compartilhados separadamente.

## Sobre o projeto

Baseline do Check-in 3: classificação de supressão por célula de 1 km e ano, com Random Forest e comparação com um preditor trivial. A avaliação usa corte temporal e cinco rodadas com grupos geográficos de municípios inteiros.

## Preparação

Execute os comandos na raiz do repositório, com Python e as dependências instaladas:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Para refazer a avaliação, além do ambiente instalado, são necessários:

- `data/processed/tabela_celula_ano.parquet`: tabela recebida da equipe.
- `data/raw/municipios_se.gpkg`: malha municipal em EPSG:31984.
- `data/raw/mapbiomas_frac_celula_ano.parquet`: necessário para reproduzir a revisão da tabela.

## Execução

Para abrir a tela simples de demonstração no navegador:

```powershell
.\.venv\Scripts\python.exe -m src.painel
```

A tela tem um mapa, uma tabela por município e um filtro de ano (2023 ou 2024). Mapa e tabela usam a média dos escores das células elegíveis, calculada a partir das previsões temporais já salvas em `data/processed/checkin3/predicoes.parquet`. Clique em um município para destacá-lo nos dois. A página não inicia treinamento nem nova inferência. Encerre com `Ctrl+C` no terminal. O endereço padrão é `http://127.0.0.1:8501`; para usar outra porta, acrescente `--porta 8502`.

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

## Saídas

- `reports/checkin3/`: protocolo, municípios por grupo, métricas, mapa dos grupos, curvas PR, matrizes de confusão e registro do ambiente de execução.
- `data/processed/checkin3/predicoes.parquet`: predições individuais incluídas no Git para a tela funcionar após o pull.
- `data/processed/checkin3/random_forest_temporal.joblib`: modelo temporal ignorado pelo Git; necessário somente para demonstrar nova inferência no terminal.
- [Registro do Check-in 3](reports/checkin3/registro.md): método, resultados, limitações e roteiro da demonstração.

As métricas espaciais e temporais medem cenários diferentes e são apresentadas separadamente. Os escores não foram calibrados como probabilidades operacionais. A avaliação é retrospectiva: não demonstra que todos os produtos históricos estariam disponíveis em tempo real, especialmente considerando a confirmação temporal do MapBiomas. O pipeline de construção da tabela recebida ainda não foi integralmente reproduzido.
