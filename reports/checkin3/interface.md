# Interface local

Uma tela com mapa municipal de Sergipe, tabela e filtro de ano (2023/2024). Clique em um município para destacá-lo no mapa e na tabela.

Execute: `.\.venv\Scripts\python.exe -m src.painel`. O navegador abre automaticamente; `Ctrl+C` encerra o servidor.

O mapa usa a malha real de `data/raw/municipios_se.gpkg`, em EPSG:31984. As geometrias são simplificadas em 150 metros apenas para exibição. A cor e a tabela representam a média aritmética dos escores das células elegíveis de cada município e ano, usando somente as predições do Random Forest temporal em `data/processed/checkin3/predicoes.parquet`. Não se misturam modelos temporais e espaciais. Não é percentual de área desmatada nem probabilidade calibrada. Municípios sem células elegíveis aparecem sem escore, em cinza.

O filtro lê os dados salvos; não executa treinamento ou nova inferência. A demonstração de inferência continua disponível no terminal com `python -m src.demonstrar_prototipo`.

Arquivos: `src/painel.py`, `painel/index.html`, `painel/app.css` e `painel/app.js`. Não há bibliotecas externas de interface nem hospedagem. O servidor atende apenas em `127.0.0.1`.

Verificação: 75 municípios nos dois anos; a soma de células por município confere com as 11.560 predições temporais de 2023 e as 11.390 de 2024. A média municipal ponderada pela quantidade de células reproduz a média estadual dos escores, com tolerância de 1e-12.
