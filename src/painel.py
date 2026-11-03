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


def painel(ano):
    if ano not in ANOS_TESTE:
        raise ValueError("Escolha 2023 ou 2024.")
    municipios, viewbox = ler_mapa(MALHA.stat().st_mtime_ns)
    df = ler_predicoes(PREDICOES.stat().st_mtime_ns)
    resumo = df[df.ano.eq(ano)].groupby("code_muni").agg(
        celulas=("cell_id", "size"), escore=("probabilidade", "mean"),
    )
    linhas = []
    for municipio in municipios:
        codigo = municipio["codigo"]
        r = resumo.loc[codigo] if codigo in resumo.index else None
        linhas.append(dict(**municipio, celulas=int(r.celulas) if r is not None else 0,
                           escore=float(r.escore) if r is not None else None))
    return dict(ano=ano, viewbox=viewbox, municipios=sorted(linhas, key=lambda r: r["nome"]))


class Servidor(BaseHTTPRequestHandler):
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
