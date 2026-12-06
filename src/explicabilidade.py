import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import partial_dependence

from src.avaliar_baseline import FEATURES, PARAMETROS
from src.config import ANO_FIM_TREINO, ANOS_TESTE, DADOS_PROCESSADOS, RAIZ, SEMENTE

SAIDA = RAIZ / "reports" / "checkin4"
AMOSTRA_DEPENDENCIA = 3000
ANO_EXEMPLO = 2024
EXEMPLOS = [("Lagarto", "acerto"), ("Poço Redondo", "erro")]
NOMES = {
    "veg_t1": "Vegetação nativa (ano anterior)",
    "sup_media_3a": "Supressão média (3 anos)",
    "anos_sup_3a": "Anos com supressão (3 anos)",
    "viz_sup_t1": "Supressão nos vizinhos (ano anterior)",
    "precip_t1": "Precipitação (ano anterior)",
    "precip_imputada_t1": "Precipitação imputada",
    "declividade_graus": "Declividade",
    "elevacao_m": "Elevação",
    "dist_estrada_m": "Distância à estrada",
    "frac_uc": "Fração em UC",
    "frac_uc_integral": "Fração em UC de proteção integral",
    "dist_uc_m": "Distância à UC",
    "dist_uc_integral_m": "Distância à UC de proteção integral",
}
DEPENDENCIA = [
    ("viz_sup_t1", 100, "% da área dos vizinhos suprimida"),
    ("sup_media_3a", 100, "% da área suprimida por ano"),
    ("veg_t1", 100, "% da célula com vegetação nativa"),
    ("anos_sup_3a", 1, "anos com supressão (0 a 3)"),
]


def dependencia_parcial(modelo, teste):
    amostra = teste[FEATURES].sample(AMOSTRA_DEPENDENCIA, random_state=SEMENTE).astype("float64")
    fig, eixos = plt.subplots(2, 2, figsize=(10, 7), dpi=200)
    linhas = []
    for ax, (variavel, escala, rotulo) in zip(eixos.ravel(), DEPENDENCIA):
        r = partial_dependence(modelo, amostra, features=[variavel], grid_resolution=30, kind="average")
        grade, media = r["grid_values"][0] * escala, r["average"][0]
        linhas += [dict(variavel=variavel, valor=float(g), escore_medio=float(m)) for g, m in zip(grade, media)]
        ax.plot(grade, media, color="#246b45", linewidth=1.8, marker="o" if len(grade) < 8 else None)
        decis = np.quantile(amostra[variavel] * escala, np.arange(0.1, 1.0, 0.1))
        ax.plot(
            decis, np.full(len(decis), 0.02), "|", color="#6b746c", markersize=9, transform=ax.get_xaxis_transform()
        )
        if variavel == "anos_sup_3a":
            ax.set_xticks([0, 1, 2, 3])
        ax.set_title(NOMES[variavel], fontsize=10)
        ax.set_xlabel(rotulo, fontsize=8.5)
        ax.set_ylabel("Escore médio previsto", fontsize=8.5)
        ax.tick_params(labelsize=8)
        ax.grid(alpha=0.25)
        for lado in ("top", "right"):
            ax.spines[lado].set_visible(False)
    fig.suptitle("Dependência parcial: escore médio ao variar uma variável (traços = decis dos dados)", fontsize=10)
    fig.tight_layout()
    fig.savefig(SAIDA / "explicabilidade_dependencia.png", facecolor="white")
    plt.close(fig)
    pd.DataFrame(linhas).to_csv(SAIDA / "explicabilidade_dependencia.csv", index=False)
    return pd.DataFrame(linhas)


def contribuicoes(modelo, dados):
    matriz = dados.to_numpy(dtype=np.float32)
    total = np.zeros(matriz.shape)
    base = 0.0
    for arvore in modelo.estimators_:
        t = arvore.tree_
        valores = t.value[:, 0, :]
        prob = valores[:, 1] / valores.sum(axis=1)
        internos = np.flatnonzero(t.children_left != -1)
        filhos = np.concatenate([t.children_left[internos], t.children_right[internos]])
        pais = np.concatenate([internos, internos])
        ganho = sparse.csr_matrix(
            (prob[filhos] - prob[pais], (filhos, t.feature[pais])), shape=(t.node_count, matriz.shape[1])
        )
        total += (arvore.decision_path(matriz) @ ganho).toarray()
        base += prob[0]
    n = len(modelo.estimators_)
    return base / n, total / n


def explicar_municipios(modelo, teste, escore):
    base, contrib = contribuicoes(modelo, teste[FEATURES])
    assert np.allclose(base + contrib.sum(axis=1), escore, atol=1e-8), "a decomposição não fecha com o escore"
    c = pd.DataFrame(contrib, columns=FEATURES, index=teste.index)
    c[["ano", "name_muni"]] = teste[["ano", "name_muni"]]

    linhas = []
    for ano, parte in c.groupby("ano"):
        media_estado = parte[FEATURES].mean()
        for nome, grupo in parte.groupby("name_muni"):
            t = teste.loc[grupo.index]
            diferenca = grupo[FEATURES].mean() - media_estado
            linhas.append(
                dict(
                    ano=ano,
                    municipio=nome,
                    celulas=len(grupo),
                    escore=float(escore[teste.index.get_indexer(grupo.index)].mean()),
                    escore_estado=float(base + media_estado.sum()),
                    taxa_observada=float(t["alvo"].mean()),
                    taxa_estado=float(teste.loc[parte.index, "alvo"].mean()),
                    **diferenca.to_dict(),
                )
            )
    tabela = pd.DataFrame(linhas)
    tabela.to_csv(SAIDA / "explicabilidade_municipios.csv", index=False)
    return tabela


def grafico_municipios(tabela, teste):
    ano = tabela[tabela["ano"] == ANO_EXEMPLO]
    escolhidos = [ano[ano["municipio"] == nome].iloc[0] for nome, _ in EXEMPLOS]
    ordem = (
        pd.concat([e[FEATURES].astype(float).abs() for e in escolhidos], axis=1).max(axis=1).sort_values().index[-7:]
    )
    fig, eixos = plt.subplots(1, 2, figsize=(11, 4.6), dpi=200, sharey=True, sharex=True)
    for ax, linha, (nome, tipo) in zip(eixos, escolhidos, EXEMPLOS):
        valores = linha[ordem].astype(float)
        ax.barh(range(len(ordem)), valores, color=["#246b45" if v >= 0 else "#b45309" for v in valores])
        ax.axvline(0, color="#27322b", linewidth=0.8)
        ax.set_yticks(range(len(ordem)))
        ax.set_yticklabels([NOMES[f] for f in ordem], fontsize=8.5)
        ax.set_title(
            f"{nome} ({tipo})\nescore {linha['escore']:.3f} (estado {linha['escore_estado']:.3f}) · "
            f"observado {linha['taxa_observada']:.1%} (estado {linha['taxa_estado']:.1%})",
            fontsize=9,
        )
        ax.set_xlabel("Efeito no escore em relação à média do estado", fontsize=8.5)
        ax.tick_params(axis="x", labelsize=8)
        ax.grid(axis="x", alpha=0.25)
        for lado in ("top", "right"):
            ax.spines[lado].set_visible(False)
    fig.suptitle(f"Por que o município recebe esse escore ({ANO_EXEMPLO}): verde aumenta, laranja diminui", fontsize=10)
    fig.tight_layout()
    fig.savefig(SAIDA / "explicabilidade_municipios.png", facecolor="white")
    plt.close(fig)

    t = teste[teste["ano"] == ANO_EXEMPLO]
    valores = {"estado": t[FEATURES].astype(float).mean()}
    for nome, _ in EXEMPLOS:
        valores[nome] = t.loc[t["name_muni"] == nome, FEATURES].astype(float).mean()
    valores = pd.DataFrame(valores)
    valores.to_csv(SAIDA / "explicabilidade_valores_exemplos.csv", index_label="variavel")
    return valores


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    tabela = pd.read_parquet(DADOS_PROCESSADOS / "tabela_celula_ano.parquet")
    tabela = tabela.sort_values(["cell_id", "ano"]).reset_index(drop=True)
    treino = tabela[tabela["ano"] <= ANO_FIM_TREINO]
    teste = tabela[tabela["ano"].isin(ANOS_TESTE)]
    modelo = RandomForestClassifier(**{**PARAMETROS, "n_jobs": -1}).fit(treino[FEATURES], treino["alvo"])
    escore = modelo.predict_proba(teste[FEATURES])[:, 1]

    salvas = pd.read_parquet(DADOS_PROCESSADOS / "checkin3" / "predicoes.parquet")
    salvas = salvas[salvas["cenario"].eq("temporal") & salvas["modelo"].eq("random_forest")]
    unido = teste[["cell_id", "ano"]].assign(escore=escore).merge(salvas, on=["cell_id", "ano"])
    print(
        f"diferença máxima para as previsões salvas do Check-in 3: {(unido['escore'] - unido['probabilidade']).abs().max():.2e}"
    )

    dep = dependencia_parcial(modelo, teste)
    for variavel, grupo in dep.groupby("variavel", sort=False):
        print(
            f"{variavel}: escore {grupo['escore_medio'].iloc[0]:.3f} (valor {grupo['valor'].iloc[0]:.1f}) -> "
            f"{grupo['escore_medio'].iloc[-1]:.3f} (valor {grupo['valor'].iloc[-1]:.1f}) | "
            f"min {grupo['escore_medio'].min():.3f} max {grupo['escore_medio'].max():.3f}"
        )

    municipios = explicar_municipios(modelo, teste, escore)
    valores = grafico_municipios(municipios, teste)
    print("decomposição fecha com o escore: sim")
    for nome, _ in EXEMPLOS:
        linha = municipios[(municipios["ano"] == ANO_EXEMPLO) & (municipios["municipio"] == nome)].iloc[0]
        efeitos = linha[FEATURES].astype(float).sort_values(key=np.abs, ascending=False)
        print(
            f"\n{nome}: escore {linha['escore']:.3f} vs estado {linha['escore_estado']:.3f} | "
            f"observado {linha['taxa_observada']:.3f} vs {linha['taxa_estado']:.3f}"
        )
        print(efeitos.head(6).round(4).to_string())
    print("\nvalores médios das variáveis em 2024:")
    print(valores.round(4).to_string())


if __name__ == "__main__":
    main()
