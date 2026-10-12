"""Parametros fixos do projeto (ver checkpoint-dados-modelo.md)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DADOS_RAW = RAIZ / "data" / "raw"
DADOS_PROCESSADOS = RAIZ / "data" / "processed"

CRS_GEOBR = "EPSG:4674"      # SIRGAS 2000 (graus)
CRS_TRABALHO = "EPSG:31984"  # SIRGAS 2000 / UTM 24S (metros)
TAMANHO_CELULA_M = 1000

LIMIAR_VEGETACAO_NATIVA = 0.10
JANELA_HISTORICO_ANOS = 3
ANO_INICIO_FEATURES = 1990
ANO_FIM_TREINO = 2022
ANOS_TESTE = (2023, 2024)
SEMENTE = 42
