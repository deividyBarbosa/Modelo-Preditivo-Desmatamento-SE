"""Mapa e tabela das previsões salvas. Execute: python -m src.painel."""

import argparse
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import sqlite3
from urllib.parse import parse_qs, urlparse
import webbrowser

import pandas as pd
from shapely import from_wkb

from src.config import ANOS_TESTE, DADOS_PROCESSADOS, DADOS_RAW, RAIZ

MALHA = DADOS_RAW / "municipios_se.gpkg"
PREDICOES = DADOS_PROCESSADOS / "checkin3" / "predicoes.parquet"
RELATORIOS = RAIZ / "reports" / "checkin3"
RELATORIOS_4 = RAIZ / "reports" / "checkin4"
METRICAS = ["average_precision", "recall", "precisao", "f1"]
MODELOS = [("random_forest", "Random Forest"),
           ("persistencia", "Apenas repetir o que aconteceu no ano anterior"),
           ("trivial", "Trivial (prevalência histórica)")]
MIN_CELULAS_CORRELACAO = 10
NIVEIS = ["baixo", "médio", "alto"]


def numero(valor):
    return None if pd.isna(valor) else float(valor)


def ler_opcional(nome, pasta=RELATORIOS, **opcoes):
    caminho = pasta / nome
    return pd.read_csv(caminho, **opcoes) if caminho.exists() else None


def resumo_parametros():
    variacao = ler_opcional("variacao_hiperparametros.csv", RELATORIOS_4, keep_default_na=False)
    if variacao is None:
        return None
    linhas = [dict(parametro=r.parametro, valor=str(r.valor), ap=float(r.average_precision),
                   delta_ap=float(r.delta_ap), recall=float(r.recall), precisao=float(r.precisao),
                   f1=float(r.f1), segundos=float(r.segundos)) for r in variacao.itertuples()]
    resultado = dict(linhas=linhas, melhor=int(variacao["average_precision"].idxmax()), ruido=None, teste=[])
    ruido = ler_opcional("variacao_ruido.csv", RELATORIOS_4)
    if ruido is not None:
        resultado["ruido"] = float(ruido["ruido_ap_sementes"].iloc[0])
    teste = ler_opcional("variacao_teste_final.csv", RELATORIOS_4, keep_default_na=False)
    if teste is not None:
        resultado["teste"] = [dict(parametro=r.parametro, valor=str(r.valor), ap=float(r.average_precision),
                                   recall=float(r.recall), precisao=float(r.precisao), f1=float(r.f1))
                              for r in teste.itertuples()]
    return resultado


@lru_cache(maxsize=1)
def ler_mapa(modificacao):
    with sqlite3.connect(MALHA.resolve().as_uri() + "?mode=ro", uri=True) as con:
        tabela, crs = con.execute("select table_name,srs_id from gpkg_contents").fetchone()
        if crs != 31984:
            raise ValueError("A malha precisa estar em EPSG:31984.")
        coluna = con.execute("select column_name from gpkg_geometry_columns").fetchone()[0]
        registros = con.execute(f'SELECT code_muni,name_muni,"{coluna}" FROM "{tabela}"').fetchall()
    municipios, limites = [], []
    for codigo, nome, blob in registros:
        offset = 8 + {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(blob[3] >> 1) & 7]
        geometria = from_wkb(blob[offset:]).simplify(150, preserve_topology=True)
        poligonos = geometria.geoms if geometria.geom_type == "MultiPolygon" else [geometria]
        partes = []
        for poligono in poligonos:
            for anel in [poligono.exterior, *poligono.interiors]:
                pontos = [(x / 1000, -y / 1000) for x, y in anel.coords]
                limites.extend(pontos)
                partes.append("M" + "L".join(f"{x:.3f},{y:.3f}" for x, y in pontos) + "Z")
        municipios.append(dict(codigo=int(codigo), nome=nome, caminho=" ".join(partes)))
    xs, ys = zip(*limites)
    return municipios, [min(xs)-5, min(ys)-5, max(xs)-min(xs)+10, max(ys)-min(ys)+10]


@lru_cache(maxsize=1)
def ler_predicoes(modificacao):
    df = pd.read_parquet(PREDICOES)
    return df[df.cenario.eq("temporal") & df.modelo.eq("random_forest")]


def explicacoes(ano):
    tabela = ler_opcional("explicabilidade_municipios.csv", RELATORIOS_4)
    if tabela is None:
        return {}
    fixas = {"ano", "municipio", "celulas", "escore", "escore_estado", "taxa_observada", "taxa_estado"}
    variaveis = [c for c in tabela.columns if c not in fixas]
    return {r["municipio"]: dict(escore_estado=float(r["escore_estado"]),
                                 efeitos={v: float(r[v]) for v in variaveis})
            for r in tabela[tabela["ano"] == ano].to_dict("records")}


def niveis_de_atencao(resumo):
    amostra = resumo[resumo.celulas >= MIN_CELULAS_CORRELACAO]
    posicao = amostra.escore.rank(method="first")
    nivel = pd.qcut(posicao, len(NIVEIS), labels=NIVEIS).astype(str)
    ordem = amostra.escore.rank(ascending=False, method="min").astype(int)
    return nivel.to_dict(), ordem.to_dict()


def painel(ano):
    if ano not in ANOS_TESTE:
        raise ValueError("Escolha 2023 ou 2024.")
    municipios, viewbox = ler_mapa(MALHA.stat().st_mtime_ns)
    df = ler_predicoes(PREDICOES.stat().st_mtime_ns)
    resumo = df[df.ano.eq(ano)].groupby("code_muni").agg(
        celulas=("cell_id", "size"), escore=("probabilidade", "mean"),
        positivos=("alvo", "sum"), taxa=("alvo", "mean"),
    )
    explicacao = explicacoes(ano)
    nivel, ordem = niveis_de_atencao(resumo)
    linhas = []
    for municipio in municipios:
        codigo = municipio["codigo"]
        r = resumo.loc[codigo] if codigo in resumo.index else None
        linhas.append(dict(**municipio, celulas=int(r.celulas) if r is not None else 0,
                           escore=float(r.escore) if r is not None else None,
                           positivos=int(r.positivos) if r is not None else 0,
                           taxa=float(r.taxa) if r is not None else None,
                           explicacao=explicacao.get(municipio["nome"]),
                           nivel=nivel.get(codigo), posicao=ordem.get(codigo)))
    amostra = resumo[resumo.celulas >= MIN_CELULAS_CORRELACAO]
    correlacao = amostra.escore.corr(amostra.taxa, method="spearman") if len(amostra) > 2 else None
    return dict(ano=ano, viewbox=viewbox, municipios=sorted(linhas, key=lambda r: r["nome"]),
                correlacao=numero(correlacao), municipios_correlacao=int(len(amostra)),
                celulas_minimas=MIN_CELULAS_CORRELACAO)


def resumo_dependencia():
    tabela = ler_opcional("explicabilidade_dependencia.csv", RELATORIOS_4)
    if tabela is None:
        return None
    return [dict(variavel=nome, pontos=[[float(r.valor), float(r.escore_medio)] for r in grupo.itertuples()])
            for nome, grupo in tabela.groupby("variavel", sort=False)]


def resumo_vies():
    tabela = ler_opcional("vies_grupos.csv", RELATORIOS_4)
    if tabela is None:
        return None
    campos = ["prevalencia", "recall", "recall_min", "recall_max", "precisao", "falso_positivo"]
    return [dict(dimensao=r["dimensao"], grupo=r["grupo"], linhas=int(r["linhas"]),
                 **{c: numero(r[c]) for c in campos})
            for r in tabela.to_dict("records")]


def resumo_modelo():
    metricas = ler_opcional("metricas.csv")
    persistencia = ler_opcional("metricas_persistencia.csv")
    if metricas is None:
        raise FileNotFoundError("metricas.csv")
    tabela = pd.concat([metricas, persistencia]) if persistencia is not None else metricas
    tabela = tabela[tabela.cenario.eq("temporal")]
    modelos = []
    for chave, nome in MODELOS:
        linha = tabela[tabela.modelo.eq(chave)]
        if not linha.empty:
            modelos.append(dict(nome=nome, **{m: numero(linha.iloc[0][m]) for m in METRICAS}))
    base = tabela[tabela.modelo.eq("random_forest")].iloc[0]
    resultado = dict(modelos=modelos, linhas=int(base.linhas), prevalencia=float(base.prevalencia),
                     importancia=None, ablacao=None, parametros=resumo_parametros(),
                     dependencia=resumo_dependencia(), vies=resumo_vies())
    importancia = ler_opcional("importancia_variaveis.csv")
    if importancia is not None:
        resultado["importancia"] = [dict(variavel=r.variavel, queda_ap=float(r.queda_ap),
                                         desvio=float(r.desvio)) for r in importancia.itertuples()]
    ablacao = ler_opcional("ablacao_vizinhanca.csv")
    if ablacao is not None:
        medias = ablacao.groupby("variante")[METRICAS].mean()
        if {"completo", "sem_vizinhanca"} <= set(medias.index):
            resultado["ablacao"] = dict(
                completo=float(medias.loc["completo", "average_precision"]),
                sem_vizinhanca=float(medias.loc["sem_vizinhanca", "average_precision"]),
                sementes=int(ablacao.semente.nunique()))
    return resultado


class Servidor(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def responder(self, status, conteudo, tipo="application/json; charset=utf-8"):
        if not isinstance(conteudo, bytes):
            conteudo = json.dumps(conteudo, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(conteudo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(conteudo)

    def do_GET(self):
        url = urlparse(self.path)
        try:
            if url.path == "/api/painel":
                return self.responder(200, painel(int(parse_qs(url.query).get("ano", [2024])[0])))
            if url.path == "/api/resumo":
                return self.responder(200, resumo_modelo())
            arquivos = {"/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"),
                        "/app.js": ("app.js", "text/javascript")}
            if url.path == "/favicon.ico":
                return self.responder(204, b"", "image/x-icon")
            if url.path not in arquivos:
                return self.responder(404, {"erro": "Página não encontrada."})
            nome, tipo = arquivos[url.path]
            self.responder(200, (RAIZ / "painel" / nome).read_bytes(), tipo + "; charset=utf-8")
        except ValueError as erro:
            self.responder(400, {"erro": str(erro)})
        except FileNotFoundError:
            self.responder(503, {"erro": "Dados não encontrados. Confira os arquivos descritos no README."})
        except Exception as erro:
            print(erro, flush=True)
            self.responder(500, {"erro": "Não foi possível carregar os dados. Consulte o terminal."})

    def log_message(self, formato, *args):
        pass


class ServidorLocal(ThreadingHTTPServer):
    allow_reuse_address = False


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--porta", type=int, default=8501)
    ap.add_argument("--sem-abrir", action="store_true")
    args = ap.parse_args()
    servidor = ServidorLocal(("127.0.0.1", args.porta), Servidor)
    url = f"http://127.0.0.1:{args.porta}"
    print(f"{url} — Ctrl+C para encerrar.", flush=True)
    if not args.sem_abrir:
        webbrowser.open(url)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
