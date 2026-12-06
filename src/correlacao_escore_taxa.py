import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import ANOS_TESTE, DADOS_PROCESSADOS, RAIZ

MIN_CELULAS = 10
TOPO = 10
RELATORIOS = RAIZ / "reports" / "checkin3"


def por_municipio(predicoes: pd.DataFrame, nomes: pd.Series, ano: int) -> pd.DataFrame:
    parte = predicoes[predicoes["ano"] == ano]
    resumo = parte.groupby("code_muni").agg(
        celulas=("cell_id", "size"),
        positivos=("alvo", "sum"),
        taxa_observada=("alvo", "mean"),
        escore_medio=("probabilidade", "mean"),
    )
    resumo = resumo[resumo["celulas"] >= MIN_CELULAS].copy()
    resumo.insert(0, "municipio", resumo.index.map(nomes))
    resumo["posicao_escore"] = resumo["escore_medio"].rank(ascending=False, method="min").astype(int)
    resumo["posicao_taxa"] = resumo["taxa_observada"].rank(ascending=False, method="min").astype(int)
    resumo.insert(0, "ano", ano)
    return resumo.reset_index()


def main() -> None:
    predicoes = pd.read_parquet(DADOS_PROCESSADOS / "checkin3" / "predicoes.parquet")
    predicoes = predicoes[predicoes["cenario"].eq("temporal") & predicoes["modelo"].eq("random_forest")]
    tabela = pd.read_parquet(DADOS_PROCESSADOS / "tabela_celula_ano.parquet", columns=["code_muni", "name_muni"])
    nomes = tabela.drop_duplicates("code_muni").set_index("code_muni")["name_muni"]

    anos = sorted(ANOS_TESTE)
    tabelas = [por_municipio(predicoes, nomes, ano) for ano in anos]
    todas = pd.concat(tabelas, ignore_index=True)
    todas.to_csv(RELATORIOS / "correlacao_escore_taxa.csv", index=False)

    resumo = []
    for ano, t in zip(anos, tabelas):
        topo_escore = set(t.nsmallest(TOPO, "posicao_escore")["code_muni"])
        topo_taxa = set(t.nsmallest(TOPO, "posicao_taxa")["code_muni"])
        resumo.append(
            dict(
                ano=ano,
                municipios=len(t),
                spearman=t["escore_medio"].corr(t["taxa_observada"], method="spearman"),
                pearson=t["escore_medio"].corr(t["taxa_observada"]),
                coincidencia_topo=len(topo_escore & topo_taxa),
            )
        )
    resumo = pd.DataFrame(resumo)
    resumo.to_csv(RELATORIOS / "correlacao_resumo.csv", index=False)
    print(resumo.round(3).to_string(index=False))

    fig, eixos = plt.subplots(1, 2, figsize=(10, 4.6), dpi=200, sharex=True, sharey=True)
    for ax, ano, t, r in zip(eixos, anos, tabelas, resumo.itertuples()):
        ax.scatter(
            t["escore_medio"],
            t["taxa_observada"],
            s=np.sqrt(t["celulas"]) * 5,
            color="#246b45",
            alpha=0.55,
            edgecolor="white",
            linewidth=0.6,
        )
        coef = np.polyfit(t["escore_medio"], t["taxa_observada"], 1)
        xs = np.linspace(t["escore_medio"].min(), t["escore_medio"].max(), 50)
        ax.plot(xs, np.polyval(coef, xs), color="#1d2a22", linestyle="--", linewidth=1)
        for _, linha in t.nlargest(4, "celulas").iterrows():
            ax.annotate(
                linha["municipio"],
                (linha["escore_medio"], linha["taxa_observada"]),
                xytext=(5, 5),
                textcoords="offset points",
                fontsize=7,
                color="#1d2a22",
            )
        ax.set_title(f"{ano}", fontsize=11)
        ax.set_xlabel("Escore médio previsto (Random Forest)")
        rho = f"{r.spearman:.2f}"
        ax.text(
            0.04,
            0.95,
            f"Spearman = {rho}\n{r.municipios} municípios",
            transform=ax.transAxes,
            va="top",
            fontsize=9,
            bbox=dict(boxstyle="round", facecolor="white", edgecolor="#c9d1ca"),
        )
        ax.grid(alpha=0.25)
        for lado in ("top", "right"):
            ax.spines[lado].set_visible(False)
    eixos[0].set_ylabel("Taxa observada de supressão")
    fig.suptitle("Escore previsto e taxa observada por município (tamanho do ponto = número de células)", fontsize=10)
    fig.tight_layout()
    fig.savefig(RELATORIOS / "correlacao_escore_taxa.png", facecolor="white")
    plt.close(fig)
    print("Salvo correlacao_escore_taxa.png, correlacao_escore_taxa.csv e correlacao_resumo.csv")


if __name__ == "__main__":
    main()
