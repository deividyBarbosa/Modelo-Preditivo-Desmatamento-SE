import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss

from src.config import ANO_FIM_TREINO, DADOS_PROCESSADOS, RAIZ, SEMENTE

SAIDA = RAIZ / "reports" / "checkin4"
RELATORIOS_3 = RAIZ / "reports" / "checkin3"
REAMOSTRAS = 500


def carregar():
    tabela = pd.read_parquet(DADOS_PROCESSADOS / "tabela_celula_ano.parquet")
    pred = pd.read_parquet(DADOS_PROCESSADOS / "checkin3" / "predicoes.parquet")
    pred = pred[pred["cenario"].eq("temporal") & pred["modelo"].eq("random_forest")]
    teste = pred[["cell_id", "ano", "probabilidade", "predicao"]].merge(
        tabela, on=["cell_id", "ano"], validate="one_to_one"
    )

    chirps = pd.read_parquet(DADOS_PROCESSADOS / "chirps_celula_ano.parquet")
    chuva = chirps[chirps["ano"] <= ANO_FIM_TREINO].groupby("cell_id")["precip_mm"].mean()
    teste["chuva_media"] = teste["cell_id"].map(chuva)

    grupos = pd.read_csv(RELATORIOS_3 / "municipios_grupos.csv").set_index("code_muni")["grupo"]
    teste["grupo_geografico"] = teste["code_muni"].map(grupos)
    celulas = teste.groupby("code_muni")["cell_id"].nunique()
    cortes = celulas.quantile([1 / 3, 2 / 3]).to_numpy()
    teste["celulas_municipio"] = teste["code_muni"].map(celulas)
    return teste, cortes


def definir_grupos(t, cortes):
    return {
        "Chuva média da célula": [
            ("menos de 700 mm", t["chuva_media"] < 700),
            ("700 a 1100 mm", t["chuva_media"].between(700, 1100)),
            ("mais de 1100 mm", t["chuva_media"] > 1100),
        ],
        "Supressão nos 3 anos anteriores": [
            ("sem histórico", t["anos_sup_3a"] == 0),
            ("com histórico", t["anos_sup_3a"] > 0),
        ],
        "Vegetação nativa na célula": [
            ("10% a 25%", t["veg_t1"] < 0.25),
            ("25% a 50%", (t["veg_t1"] >= 0.25) & (t["veg_t1"] < 0.50)),
            ("50% ou mais", t["veg_t1"] >= 0.50),
        ],
        "Tamanho do município (células)": [
            ("pequeno", t["celulas_municipio"] <= cortes[0]),
            ("médio", (t["celulas_municipio"] > cortes[0]) & (t["celulas_municipio"] <= cortes[1])),
            ("grande", t["celulas_municipio"] > cortes[1]),
        ],
        "Unidade de Conservação": [
            ("fora de UC", t["frac_uc"] <= 0.5),
            ("dentro de UC", t["frac_uc"] > 0.5),
        ],
        "Grupo geográfico": [(f"grupo {g}", t["grupo_geografico"] == g) for g in range(1, 6)],
    }


def medidas(y, prob, pred):
    positivos, negativos = (y == 1).sum(), (y == 0).sum()
    vp, fp = ((pred == 1) & (y == 1)).sum(), ((pred == 1) & (y == 0)).sum()
    ap = average_precision_score(y, prob) if positivos else np.nan
    return dict(
        recall=vp / positivos if positivos else np.nan,
        precisao=vp / (vp + fp) if vp + fp else np.nan,
        falso_positivo=fp / negativos if negativos else np.nan,
        ap=ap,
        ap_sobre_prevalencia=ap / y.mean() if positivos else np.nan,
    )


def intervalo(parte, rng):
    blocos = [
        (g["alvo"].to_numpy(), g["probabilidade"].to_numpy(), g["predicao"].to_numpy())
        for _, g in parte.groupby("code_muni")
    ]
    valores = []
    for _ in range(REAMOSTRAS):
        escolha = rng.integers(0, len(blocos), len(blocos))
        y, prob, pred = (np.concatenate([blocos[i][k] for i in escolha]) for k in range(3))
        if y.sum() == 0:
            continue
        m = medidas(y, prob, pred)
        valores.append((m["recall"], m["ap_sobre_prevalencia"]))
    baixo, alto = np.percentile(np.array(valores), [2.5, 97.5], axis=0)
    return dict(recall_min=baixo[0], recall_max=alto[0], razao_min=baixo[1], razao_max=alto[1])


def por_grupo(t, cortes):
    rng = np.random.default_rng(SEMENTE)
    linhas = []
    for dimensao, grupos in [("Todos", [("teste completo", t["alvo"] >= 0)])] + list(definir_grupos(t, cortes).items()):
        for nome, filtro in grupos:
            parte = t[filtro]
            y, prob, pred = (parte[c].to_numpy() for c in ("alvo", "probabilidade", "predicao"))
            linhas.append(
                dict(
                    dimensao=dimensao,
                    grupo=nome,
                    linhas=len(parte),
                    municipios=parte["code_muni"].nunique(),
                    prevalencia=y.mean(),
                    escore_medio=prob.mean(),
                    previstos_positivos=pred.mean(),
                    **medidas(y, prob, pred),
                    **intervalo(parte, rng),
                )
            )
    return pd.DataFrame(linhas)


def grafico_grupos(res):
    geral = res.iloc[0]
    corpo = res.iloc[1:].iloc[::-1].reset_index(drop=True)
    rotulos = [f"{d}: {g}" for d, g in zip(corpo["dimensao"], corpo["grupo"])]
    fig, eixos = plt.subplots(1, 3, figsize=(13, 7), dpi=200, sharey=True)
    paineis = [
        ("recall", "recall_min", "recall_max", "Recall"),
        ("falso_positivo", None, None, "Taxa de falso positivo"),
        ("ap_sobre_prevalencia", "razao_min", "razao_max", "AP dividido pela prevalência"),
    ]
    for ax, (coluna, minimo, maximo, titulo) in zip(eixos, paineis):
        y = np.arange(len(corpo))
        if minimo:
            ax.hlines(y, corpo[minimo], corpo[maximo], color="#9bb5a5", linewidth=2.2)
        ax.scatter(corpo[coluna], y, color="#246b45", s=30, zorder=3)
        ax.axvline(geral[coluna], color="#b45309", linestyle="--", linewidth=1)
        ax.set_title(titulo, fontsize=10)
        ax.set_yticks(y)
        ax.set_yticklabels(rotulos, fontsize=8)
        ax.tick_params(axis="x", labelsize=8)
        ax.grid(axis="x", alpha=0.25)
        for lado in ("top", "right"):
            ax.spines[lado].set_visible(False)
    fig.suptitle(
        "Desempenho por grupo no teste 2023–2024 (laranja = todo o teste; barras = intervalo de 95% reamostrando municípios)",
        fontsize=10,
    )
    fig.tight_layout()
    fig.savefig(SAIDA / "vies_grupos.png", facecolor="white")
    plt.close(fig)


def grafico_recall(res):
    geral = res.iloc[0]
    dimensoes = [
        "Supressão nos 3 anos anteriores",
        "Chuva média da célula",
        "Unidade de Conservação",
        "Vegetação nativa na célula",
        "Grupo geográfico",
    ]
    corpo = pd.concat([res[res["dimensao"] == d] for d in dimensoes]).iloc[::-1].reset_index(drop=True)
    y = np.arange(len(corpo))
    fig, ax = plt.subplots(figsize=(7.5, 5.6), dpi=200)
    ax.hlines(y, corpo["recall_min"], corpo["recall_max"], color="#9bb5a5", linewidth=2.4)
    ax.scatter(corpo["recall"], y, color="#246b45", s=30, zorder=3)
    ax.axvline(geral["recall"], color="#b45309", linestyle="--", linewidth=1)
    ax.set_yticks(y)
    ax.set_yticklabels([f"{d}: {g}" for d, g in zip(corpo["dimensao"], corpo["grupo"])], fontsize=8)
    ax.set_xlabel("Recall (laranja = todo o teste; barras = intervalo de 95%)", fontsize=8.5)
    ax.tick_params(axis="x", labelsize=8)
    ax.grid(axis="x", alpha=0.25)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    fig.tight_layout()
    fig.savefig(SAIDA / "vies_recall.png", facecolor="white")
    plt.close(fig)


def calibracao(t, cortes):
    faixas = np.linspace(0, 1, 11)
    series = [("todo o teste", t["alvo"] >= 0)] + definir_grupos(t, cortes)["Chuva média da célula"]
    linhas = []
    fig, ax = plt.subplots(figsize=(7, 5.4), dpi=200)
    ax.plot([0, 1], [0, 1], color="#6b746c", linestyle=":", label="calibração perfeita")
    for (nome, filtro), cor in zip(series, ["#27322b", "#b45309", "#246b45", "#2563a8"]):
        parte = t[filtro]
        faixa = np.clip(np.digitize(parte["probabilidade"], faixas) - 1, 0, 9)
        r = parte.groupby(faixa).agg(
            escore=("probabilidade", "mean"), observado=("alvo", "mean"), linhas=("alvo", "size")
        )
        r = r[r["linhas"] >= 50]
        ax.plot(r["escore"], r["observado"], marker="o", markersize=4, color=cor, label=nome)
        linhas += [
            dict(serie=nome, escore_medio=a.escore, taxa_observada=a.observado, linhas=a.linhas) for a in r.itertuples()
        ]
    ax.set_xlabel("Escore médio na faixa")
    ax.set_ylabel("Taxa observada de supressão")
    ax.set_title("Calibração do escore, no total e por faixa de chuva", fontsize=10)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    fig.tight_layout()
    fig.savefig(SAIDA / "vies_calibracao.png", facecolor="white")
    plt.close(fig)
    pd.DataFrame(linhas).to_csv(SAIDA / "vies_calibracao.csv", index=False)
    return brier_score_loss(t["alvo"], t["probabilidade"]), brier_score_loss(
        t["alvo"], np.full(len(t), t["alvo"].mean())
    )


def municipios(t):
    r = (
        t.groupby(["ano", "code_muni", "name_muni"])
        .agg(
            celulas=("cell_id", "size"),
            taxa=("alvo", "mean"),
            escore=("probabilidade", "mean"),
            chuva=("chuva_media", "mean"),
        )
        .reset_index()
    )
    r = r[r["celulas"] >= 10].copy()
    r["posicao_taxa"] = r.groupby("ano")["taxa"].rank(ascending=False, method="min")
    r["posicao_escore"] = r.groupby("ano")["escore"].rank(ascending=False, method="min")
    r["subestimacao"] = r["posicao_escore"] - r["posicao_taxa"]
    r.to_csv(SAIDA / "vies_municipios.csv", index=False)
    return r


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    t, cortes = carregar()
    res = por_grupo(t, cortes)
    res.to_csv(SAIDA / "vies_grupos.csv", index=False)
    grafico_grupos(res)
    grafico_recall(res)
    brier, brier_ref = calibracao(t, cortes)
    m = municipios(t)

    colunas = [
        "dimensao",
        "grupo",
        "linhas",
        "municipios",
        "prevalencia",
        "escore_medio",
        "previstos_positivos",
        "recall",
        "recall_min",
        "recall_max",
        "precisao",
        "falso_positivo",
        "ap",
        "ap_sobre_prevalencia",
    ]
    print(res[colunas].round(3).to_string(index=False))
    print(f"\ncortes de tamanho (células por município): {cortes}")
    print(f"Brier do modelo: {brier:.4f} | Brier de prever a prevalência: {brier_ref:.4f}")
    print(f"escore médio {t['probabilidade'].mean():.3f} vs taxa observada {t['alvo'].mean():.3f}")
    for ano, g in m.groupby("ano"):
        print(f"\n{ano} - mais subestimados:")
        print(
            g.nlargest(5, "subestimacao")[
                ["name_muni", "celulas", "taxa", "escore", "chuva", "posicao_taxa", "posicao_escore"]
            ]
            .round(3)
            .to_string(index=False)
        )
        print(f"{ano} - mais superestimados:")
        print(
            g.nsmallest(5, "subestimacao")[
                ["name_muni", "celulas", "taxa", "escore", "chuva", "posicao_taxa", "posicao_escore"]
            ]
            .round(3)
            .to_string(index=False)
        )


if __name__ == "__main__":
    main()
