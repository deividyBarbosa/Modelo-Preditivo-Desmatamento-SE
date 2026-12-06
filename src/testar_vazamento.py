import sys
import time

import numpy as np
import pandas as pd

from src.avaliar_baseline import FEATURES
from src.config import ANO_FIM_TREINO, ANO_INICIO_FEATURES, ANOS_TESTE, DADOS_PROCESSADOS, SEMENTE
from src.montar_tabela import ANO_FIM, carregar, construir

DEPENDEM_MAPBIOMAS = ["veg_t1", "sup_media_3a", "anos_sup_3a", "viz_sup_t1"]
DEPENDEM_CHIRPS = ["precip_t1", "precip_imputada_t1"]
ESTATICAS = [
    "elevacao_m",
    "declividade_graus",
    "dist_estrada_m",
    "frac_uc",
    "frac_uc_integral",
    "dist_uc_m",
    "dist_uc_integral_m",
]
PROIBIDAS = ["alvo", "alvo_area_ha", "ano", "cell_id", "code_muni", "name_muni", "x", "y"]
ANOS_PERTURBACAO = (2000, 2023)
MINIMO_MUDANCA = 0.01
AMOSTRA = 5000
TOLERANCIA = 1e-5


def embaralhar_a_partir(df, colunas, ano_t, rng):
    df = df.copy()
    anos = df["ano"].to_numpy()
    for ano in np.unique(anos[anos >= ano_t]):
        pos = np.flatnonzero(anos == ano)
        perm = rng.permutation(len(pos))
        for coluna in colunas:
            j = df.columns.get_loc(coluna)
            df.iloc[pos, j] = df.iloc[pos, j].to_numpy()[perm]
    return df


def indexar(tabela, ano_max=None, ano_min=None):
    t = tabela
    if ano_max is not None:
        t = t[t["ano"] <= ano_max]
    if ano_min is not None:
        t = t[t["ano"] >= ano_min]
    return t.set_index(["cell_id", "ano"]).sort_index()


def diferencas(a, b, colunas):
    return {c: int((a[c].to_numpy() != b[c].to_numpy()).sum()) for c in colunas}


def checar_perturbacao(original, perturbada, ano_t, dependentes, outras):
    antes_o, antes_p = indexar(original, ano_max=ano_t), indexar(perturbada, ano_max=ano_t)
    assert antes_o.index.equals(antes_p.index), f"T={ano_t}: o conjunto de linhas elegíveis até T mudou"
    mudou = {c: n for c, n in diferencas(antes_o, antes_p, dependentes + outras).items() if n}
    assert not mudou, f"T={ano_t}: variáveis de linhas até T mudaram ao alterar dados de T em diante: {mudou}"

    alvo_o = indexar(original, ano_max=ano_t - 1)["alvo"]
    alvo_p = indexar(perturbada, ano_max=ano_t - 1)["alvo"]
    assert alvo_o.equals(alvo_p), f"T={ano_t}: o alvo de anos anteriores a T mudou"

    seguinte_o, seguinte_p = (
        indexar(original, ano_min=ano_t + 1, ano_max=ano_t + 1),
        indexar(perturbada, ano_min=ano_t + 1, ano_max=ano_t + 1),
    )
    comum = seguinte_o.index.intersection(seguinte_p.index)
    mudancas = diferencas(seguinte_o.loc[comum], seguinte_p.loc[comum], dependentes)
    maior = max(mudancas.values()) / max(len(comum), 1)
    assert (
        maior >= MINIMO_MUDANCA
    ), f"T={ano_t}: a perturbação quase não alterou o ano T+1 ({maior:.2%}); o teste não teria poder de detectar vazamento"
    return f"T={ano_t}: {len(antes_o)} linhas até T idênticas; {maior:.0%} das linhas de T+1 mudaram (poder do teste)"


def verificar_features_conhecidas(ctx):
    conhecidas = set(DEPENDEM_MAPBIOMAS + DEPENDEM_CHIRPS + ESTATICAS)
    novas = sorted(set(FEATURES) - conhecidas)
    assert not novas, f"features sem teste de vazamento (cadastre em DEPENDEM_* ou ESTATICAS): {novas}"
    proibidas = sorted(set(FEATURES) & set(PROIBIDAS))
    assert not proibidas, f"colunas proibidas entre as features: {proibidas}"
    return f"{len(FEATURES)} features, todas classificadas e sem colunas proibidas"


def verificar_divisao_temporal(ctx):
    tabela = ctx["oficial"]
    assert ANO_FIM_TREINO < min(ANOS_TESTE), "o treino alcança os anos de teste"
    assert tabela["ano"].min() >= ANO_INICIO_FEATURES and tabela["ano"].max() <= ANO_FIM, "anos fora de 1990-2024"
    treino = set(tabela.loc[tabela["ano"] <= ANO_FIM_TREINO, "ano"])
    teste = set(tabela.loc[tabela["ano"].isin(ANOS_TESTE), "ano"])
    assert not treino & teste, "anos compartilhados entre treino e teste"
    return f"treino até {ANO_FIM_TREINO}, teste {min(ANOS_TESTE)}-{max(ANOS_TESTE)}, sem sobreposição"


def verificar_estaticas_constantes(ctx):
    por_celula = ctx["oficial"].groupby("cell_id")[ESTATICAS].nunique(dropna=False)
    variam = [c for c in ESTATICAS if (por_celula[c] > 1).any()]
    assert not variam, f"variáveis estáticas que mudam ao longo dos anos: {variam}"
    return "as 7 variáveis estáticas têm um único valor por célula"


def verificar_defasagem_contra_bruto(ctx):
    tabela, mb, chirps = ctx["oficial"], ctx["dados"]["mb"], ctx["dados"]["chirps"]
    amostra = tabela.sample(AMOSTRA, random_state=SEMENTE)
    veg = (mb["c2"] + mb["c3"]).set_axis(pd.MultiIndex.from_frame(mb[["cell_id", "ano"]]))
    sup = (mb["c4"] + mb["c6"]).set_axis(pd.MultiIndex.from_frame(mb[["cell_id", "ano"]]))
    prec = chirps.set_index(["cell_id", "ano"])["precip_mm"]

    def buscar(serie, defasagem):
        chave = pd.MultiIndex.from_arrays([amostra["cell_id"].to_numpy(), amostra["ano"].to_numpy() - defasagem])
        return serie.reindex(chave).to_numpy()

    esperado = pd.DataFrame(
        {
            "veg_t1": buscar(veg, 1),
            "sup_media_3a": np.mean([buscar(sup, k) for k in (1, 2, 3)], axis=0),
            "anos_sup_3a": np.sum([buscar(sup, k) > 1e-9 for k in (1, 2, 3)], axis=0),
            "precip_t1": buscar(prec, 1),
        }
    )
    erros = {
        c: int(
            (
                np.abs(esperado[c].to_numpy() - amostra[c].to_numpy())
                > TOLERANCIA * np.maximum(1, np.abs(esperado[c].to_numpy()))
            ).sum()
        )
        for c in esperado.columns
    }
    assert not any(erros.values()), f"divergências contra o dado bruto em {AMOSTRA} linhas: {erros}"
    alvo = (buscar(sup, 0) > 1e-9).astype(int)
    assert (alvo == amostra["alvo"].to_numpy()).all(), "o alvo não corresponde à supressão do ano t"
    return f"{AMOSTRA} linhas recalculadas a partir do MapBiomas e do CHIRPS brutos, sem divergência"


def verificar_perturbacao_mapbiomas(ctx):
    saidas = []
    for ano_t in ANOS_PERTURBACAO:
        rng = np.random.default_rng(SEMENTE)
        dados = dict(ctx["dados"])
        dados["mb"] = embaralhar_a_partir(
            dados["mb"], ["c1", "c2", "c3", "c4", "c5", "c6", "c7", "c_outros"], ano_t, rng
        )
        perturbada = construir(**dados)["tabela"]
        saidas.append(
            checar_perturbacao(ctx["original"], perturbada, ano_t, DEPENDEM_MAPBIOMAS, DEPENDEM_CHIRPS + ESTATICAS)
        )
    return "; ".join(saidas)


def verificar_perturbacao_chirps(ctx):
    saidas = []
    for ano_t in ANOS_PERTURBACAO:
        rng = np.random.default_rng(SEMENTE)
        dados = dict(ctx["dados"])
        dados["chirps"] = embaralhar_a_partir(dados["chirps"], ["precip_mm", "precip_imputada"], ano_t, rng)
        perturbada = construir(**dados)["tabela"]
        saidas.append(
            checar_perturbacao(ctx["original"], perturbada, ano_t, DEPENDEM_CHIRPS, DEPENDEM_MAPBIOMAS + ESTATICAS)
        )
    return "; ".join(saidas)


VERIFICACOES = [
    ("features classificadas e sem colunas proibidas", verificar_features_conhecidas),
    ("divisão temporal sem sobreposição", verificar_divisao_temporal),
    ("variáveis estáticas constantes no tempo", verificar_estaticas_constantes),
    ("defasagem de t-1 confere com os dados brutos", verificar_defasagem_contra_bruto),
    ("perturbar o MapBiomas a partir de T não muda nada até T", verificar_perturbacao_mapbiomas),
    ("perturbar o CHIRPS a partir de T não muda nada até T", verificar_perturbacao_chirps),
]


def main() -> int:
    inicio = time.perf_counter()
    dados = carregar()
    original = construir(**dados)["tabela"]
    oficial = pd.read_parquet(DADOS_PROCESSADOS / "tabela_celula_ano.parquet")
    ctx = dict(dados=dados, original=original, oficial=oficial)

    falhas = 0
    for nome, funcao in VERIFICACOES:
        try:
            detalhe = funcao(ctx)
            print(f"[OK]    {nome}\n        {detalhe}", flush=True)
        except AssertionError as erro:
            falhas += 1
            print(f"[FALHA] {nome}\n        {erro}", flush=True)
    print(
        f"\n{len(VERIFICACOES) - falhas}/{len(VERIFICACOES)} verificações passaram em {time.perf_counter() - inicio:.0f}s"
    )
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
