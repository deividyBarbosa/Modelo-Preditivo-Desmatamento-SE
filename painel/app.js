const $ = (s) => document.querySelector(s);
const number = (v, n = 0) =>
  Number(v).toLocaleString("en-US", { minimumFractionDigits: n, maximumFractionDigits: n, useGrouping: false });
const NOMES = {
  veg_t1: "Vegetação nativa (ano anterior)",
  sup_media_3a: "Retirada média (3 anos)",
  anos_sup_3a: "Anos com retirada (3 anos)",
  viz_sup_t1: "Retirada nos vizinhos (ano anterior)",
  precip_t1: "Precipitação (ano anterior)",
  precip_imputada_t1: "Precipitação imputada",
  declividade_graus: "Declividade",
  elevacao_m: "Elevação",
  dist_estrada_m: "Distância à estrada",
  frac_uc: "Fração em UC",
  frac_uc_integral: "Fração em UC de proteção integral",
  dist_uc_m: "Distância à UC",
  dist_uc_integral_m: "Distância à UC de proteção integral",
};
const FATORES_SIMPLES = {
  viz_sup_t1: "a retirada nas áreas vizinhas no ano anterior",
  sup_media_3a: "a extensão da retirada nas próprias áreas nos três anos anteriores",
  anos_sup_3a: "a repetição da retirada ao longo dos três anos anteriores",
  veg_t1: "a quantidade de vegetação nativa existente",
};
const UNIDADES = {
  viz_sup_t1: "% da área dos vizinhos com retirada",
  sup_media_3a: "% da área com retirada por ano",
  veg_t1: "% da célula com vegetação nativa",
  anos_sup_3a: "anos com retirada (0 a 3)",
};
const NIVEIS = {
  baixo: { cor: "#fee9a0", rotulo: "Baixo", ordem: 1 },
  médio: { cor: "#f28e2b", rotulo: "Médio", ordem: 2 },
  alto: { cor: "#a50f15", rotulo: "Alto", ordem: 3 },
};
const SEM_NIVEL = { cor: "#d9d9d9", rotulo: "Poucos dados", ordem: null };
const TAXA_MAXIMA = 0.7;
const CORES_TAXA = [
  [255, 243, 191],
  [242, 142, 43],
  [139, 10, 20],
];
const GRUPOS_SIMPLES = [
  ["Todos", "teste completo", "Todas as áreas"],
  ["Supressão nos 3 anos anteriores", "com histórico", "Onde houve retirada recente"],
  ["Supressão nos 3 anos anteriores", "sem histórico", "Onde não houve retirada recente"],
  ["Chuva média da célula", "mais de 1100 mm", "Áreas mais chuvosas"],
  ["Unidade de Conservação", "dentro de UC", "Dentro de Unidades de Conservação"],
];
const ABAS = ["mapa", "confiabilidade", "tecnico"];
const EXEMPLO_INICIAL = "Lagarto";
const MAIORES_EFEITOS = 7;
const MIN_EFEITO = 0.003;
const estado = {
  dados: null,
  resumo: null,
  modo: "nivel",
  busca: "",
  selecionado: null,
  ordem: { "tab-simples": { col: "ordemNivel", dir: -1 }, "tab-completa": { col: "nome", dir: 1 } },
};

const el = (tag, texto, classe) => {
  const e = document.createElement(tag);
  if (texto !== undefined) e.textContent = texto;
  if (classe) e.className = classe;
  return e;
};
const semAcento = (t) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const nivelDe = (m) => NIVEIS[m.nivel] || SEM_NIVEL;
const porcento = (v, n = 0) => (v === null ? "—" : number(v * 100, n) + "%");
const emDez = (v) => `${Math.round(v * 10)} em 10`;

function corTaxa(v) {
  if (v === null) return SEM_NIVEL.cor;
  const p = Math.min(1, Math.max(0, v / TAXA_MAXIMA)) * (CORES_TAXA.length - 1);
  const i = Math.min(Math.floor(p), CORES_TAXA.length - 2),
    f = p - i;
  return `rgb(${CORES_TAXA[i].map((c, k) => Math.round(c + (CORES_TAXA[i + 1][k] - c) * f)).join(",")})`;
}

const corMapa = (m) => (estado.modo === "nivel" ? nivelDe(m).cor : m.celulas ? corTaxa(m.taxa) : SEM_NIVEL.cor);

function select(m, scroll) {
  estado.selecionado = m.codigo;
  document
    .querySelectorAll("[data-code]")
    .forEach((e) => e.classList.toggle("selected", Number(e.dataset.code) === m.codigo));
  desenharFicha(m);
  desenharExplicacao(m);
  if (scroll) {
    const tr = document.querySelector(`#tab-simples tr[data-code="${m.codigo}"]`);
    if (tr) tr.scrollIntoView({ block: "nearest" });
  }
}

function desenharFicha(m) {
  const nivel = nivelDe(m);
  $("#ficha-nome").textContent = `${m.nome} em ${estado.dados.ano}`;
  const selo = el("span", nivel.rotulo, "selo");
  selo.style.background = nivel.cor;
  selo.style.color = m.nivel === "alto" ? "#fff" : "#222";
  const posicao = m.posicao
    ? ` ${m.posicao}º de ${estado.dados.municipios_correlacao} municípios na ordem de atenção.`
    : ` Menos de ${estado.dados.celulas_minimas} áreas com vegetação nativa: não é comparado com os demais.`;
  $("#ficha-nivel").replaceChildren("Nível de atenção: ", selo, posicao);
  $("#ficha-fato").textContent =
    m.taxa === null
      ? "Sem áreas com vegetação nativa suficiente neste ano."
      : `O que de fato aconteceu: houve alguma retirada em ${porcento(m.taxa)} das ${number(m.celulas)} áreas com vegetação nativa.`;

  let texto = "";
  if (m.explicacao) {
    const efeitos = Object.keys(FATORES_SIMPLES).map((v) => [v, m.explicacao.efeitos[v]]);
    const lista = (filtro) =>
      efeitos
        .filter(filtro)
        .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
        .slice(0, 2)
        .map(([v]) => FATORES_SIMPLES[v])
        .join(" e ");
    const sobe = lista(([, x]) => x >= MIN_EFEITO),
      desce = lista(([, x]) => x <= -MIN_EFEITO);
    if (sobe) texto += `O que mais elevou o resultado: ${sobe}. `;
    if (desce) texto += `O que mais reduziu: ${desce}.`;
    if (!sobe && !desce) texto = "Os fatores de histórico e vegetação ficaram próximos da média do estado.";
  }
  $("#ficha-fatores").textContent = texto;
  $("#ficha").hidden = false;
}

function pintarMapa() {
  document.querySelectorAll("#mapa path").forEach((p) => {
    const m = estado.dados.municipios.find((x) => x.codigo === Number(p.dataset.code));
    p.setAttribute("fill", corMapa(m));
    p.querySelector("title").textContent =
      estado.modo === "nivel"
        ? `${m.nome}: atenção ${nivelDe(m).rotulo.toLowerCase()}`
        : `${m.nome}: retirada em ${porcento(m.taxa)} das áreas`;
  });
  const legenda = $("#legenda");
  legenda.replaceChildren();
  const item = (cor, texto) => {
    const s = el("span", undefined, "item"),
      q = el("i");
    q.style.background = cor;
    s.append(q, texto);
    legenda.append(s);
  };
  if (estado.modo === "nivel") {
    Object.values(NIVEIS).forEach((n) => item(n.cor, n.rotulo));
  } else {
    const faixa = el("span", undefined, "faixa");
    faixa.style.background = `linear-gradient(to right,${CORES_TAXA.map((c) => `rgb(${c.join(",")})`).join(",")})`;
    legenda.append(el("span", "0%"), faixa, el("span", `${number(TAXA_MAXIMA * 100)}% ou mais`));
  }
  item(SEM_NIVEL.cor, SEM_NIVEL.rotulo);
}

function celulasDaLinha(id, m) {
  if (id === "tab-simples") {
    const nivel = nivelDe(m),
      td = el("td"),
      selo = el("span", nivel.rotulo, "selo");
    selo.style.background = nivel.cor;
    selo.style.color = m.nivel === "alto" ? "#fff" : "#222";
    td.append(selo);
    return [el("td", m.nome), td, el("td", porcento(m.taxa))];
  }
  return [
    m.nome,
    number(m.celulas),
    number(m.positivos),
    porcento(m.taxa, 1),
    m.escore === null ? "—" : number(m.escore, 3),
  ].map((v) => el("td", v));
}

function desenharTabela(id) {
  const { col, dir } = estado.ordem[id];
  const termo = id === "tab-simples" ? semAcento(estado.busca) : "";
  const valor = (m) => (col === "ordemNivel" ? (m.nivel ? m.escore : null) : m[col]);
  const linhas = estado.dados.municipios
    .filter((m) => semAcento(m.nome).includes(termo))
    .sort((a, b) => {
      const x = valor(a),
        y = valor(b);
      if (x === null && y === null) return 0;
      if (x === null) return 1;
      if (y === null) return -1;
      return (typeof x === "string" ? x.localeCompare(y, "pt-BR") : x - y) * dir;
    });
  const corpo = $(`#${id} tbody`);
  corpo.replaceChildren();
  if (!linhas.length) {
    const tr = el("tr"),
      td = el("td", "Nenhum município encontrado.");
    td.colSpan = 5;
    tr.append(td);
    corpo.append(tr);
  }
  linhas.forEach((m) => {
    const tr = el("tr");
    tr.dataset.code = m.codigo;
    tr.tabIndex = 0;
    tr.onclick = () => select(m, false);
    tr.onkeydown = (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        select(m, false);
      }
    };
    tr.append(...celulasDaLinha(id, m));
    if (m.codigo === estado.selecionado) tr.classList.add("selected");
    corpo.append(tr);
  });
  document.querySelectorAll(`#${id} th`).forEach((th) => {
    th.setAttribute("aria-sort", th.dataset.col === col ? (dir === 1 ? "ascending" : "descending") : "none");
  });
}

function desenharMapa() {
  const d = estado.dados,
    mapa = $("#mapa");
  mapa.setAttribute("viewBox", d.viewbox.join(" "));
  mapa.replaceChildren();
  d.municipios.forEach((m) => {
    const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
    p.setAttribute("d", m.caminho);
    p.dataset.code = m.codigo;
    p.setAttribute("tabindex", "0");
    p.setAttribute("role", "button");
    p.setAttribute("aria-label", m.nome);
    p.append(document.createElementNS("http://www.w3.org/2000/svg", "title"));
    p.onclick = () => select(m, true);
    p.onkeydown = (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        select(m, true);
      }
    };
    mapa.append(p);
  });
  pintarMapa();
}

function desenharCartoesAno() {
  const d = estado.dados;
  const comparados = d.municipios.filter((m) => m.nivel);
  const soma = (campo) => d.municipios.reduce((s, m) => s + m[campo], 0);
  $("#cartao-fato").textContent = porcento(soma("positivos") / soma("celulas"));
  $("#cartao-fato-texto").textContent = `das áreas com vegetação nativa tiveram alguma retirada em ${d.ano}`;
  const maior = comparados.find((m) => m.posicao === 1);
  $("#cartao-maior").textContent = maior ? maior.nome : "—";
}

function textoCorrelacao() {
  const d = estado.dados;
  $("#correlacao").textContent =
    d.correlacao === null
      ? ""
      : `Correlação entre o escore e o que de fato aconteceu (Spearman) em ${d.ano}: ${number(d.correlacao, 2)}, em ${d.municipios_correlacao} municípios com pelo menos ${d.celulas_minimas} células.`;
}

function desenharExplicacao(m) {
  if (!m || !m.explicacao) {
    $("#explica").hidden = true;
    return;
  }
  const { efeitos, escore_estado } = m.explicacao;
  const ordenados = Object.entries(efeitos).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
  const linhas = ordenados.slice(0, MAIORES_EFEITOS).map(([v, x]) => [NOMES[v] || v, x]);
  const resto = ordenados.slice(MAIORES_EFEITOS);
  if (resto.length) linhas.push([`Demais variáveis (${resto.length})`, resto.reduce((s, [, x]) => s + x, 0)]);
  const maximo = Math.max(...linhas.map(([, x]) => Math.abs(x)), 1e-9);
  const caixa = $("#efeitos");
  caixa.replaceChildren();
  linhas.forEach(([nome, x]) => {
    const linha = el("div", undefined, "barra divergente");
    const trilho = el("div", undefined, "trilho"),
      barra = el("div", undefined, x >= 0 ? "sobe" : "desce");
    const largura = (Math.abs(x) / maximo) * 50;
    barra.style.width = `${largura}%`;
    barra.style.left = `${x >= 0 ? 50 : 50 - largura}%`;
    trilho.append(barra);
    linha.append(
      el("span", nome, "rotulo"),
      trilho,
      el("span", (x > 0 ? "+" : x < 0 ? "-" : "") + number(Math.abs(x), 3), "valor"),
    );
    caixa.append(linha);
  });
  $("#explica-titulo").textContent = `Por que ${m.nome} recebe este escore (${estado.dados.ano})`;
  $("#explica-resumo").textContent =
    `Escore ${number(m.escore, 3)} · média do estado ${number(escore_estado, 3)} · o que de fato aconteceu: ${porcento(m.taxa, 1)}`;
  $("#explica").hidden = false;
}

function graficoLinha(d) {
  const ns = "http://www.w3.org/2000/svg",
    svg = document.createElementNS(ns, "svg");
  const largura = 460,
    altura = 230,
    e = 46,
    dir = 12,
    topo = 10,
    base = altura - 38;
  const xs = d.pontos.map((p) => p[0]),
    ys = d.pontos.map((p) => p[1]);
  const x0 = Math.min(...xs),
    x1 = Math.max(...xs),
    y0 = Math.min(...ys) - 0.005,
    y1 = Math.max(...ys) + 0.005;
  const x = (v) => e + ((v - x0) / (x1 - x0)) * (largura - e - dir);
  const y = (v) => base - ((v - y0) / (y1 - y0)) * (base - topo);
  svg.setAttribute("viewBox", `0 0 ${largura} ${altura}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", NOMES[d.variavel] || d.variavel);
  const no = (tag, attrs, texto) => {
    const n = document.createElementNS(ns, tag);
    Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v));
    if (texto !== undefined) n.textContent = texto;
    svg.append(n);
  };
  const casas = d.variavel === "anos_sup_3a" || d.variavel === "veg_t1" ? 0 : 1;
  const marcas = d.variavel === "anos_sup_3a" ? xs : [0, 1, 2, 3, 4].map((i) => x0 + ((x1 - x0) * i) / 4);
  [0, 1, 2, 3].forEach((i) => {
    const v = y0 + ((y1 - y0) * i) / 3;
    no("line", { x1: e, x2: largura - dir, y1: y(v), y2: y(v), stroke: "#e7ebe6" });
    no("text", { x: e - 6, y: y(v) + 4, "text-anchor": "end", "font-size": 11, fill: "#6b746c" }, number(v, 2));
  });
  marcas.forEach((v) =>
    no("text", { x: x(v), y: base + 15, "text-anchor": "middle", "font-size": 11, fill: "#6b746c" }, number(v, casas)),
  );
  no("polyline", {
    points: d.pontos.map((p) => `${x(p[0])},${y(p[1])}`).join(" "),
    fill: "none",
    stroke: "#3f5c6b",
    "stroke-width": 2,
  });
  if (d.variavel === "anos_sup_3a")
    d.pontos.forEach((p) => no("circle", { cx: x(p[0]), cy: y(p[1]), r: 3.5, fill: "#3f5c6b" }));
  no(
    "text",
    { x: (e + largura - dir) / 2, y: altura - 6, "text-anchor": "middle", "font-size": 11, fill: "#58675b" },
    UNIDADES[d.variavel] || "",
  );
  return svg;
}

function desenharDependencia(r) {
  if (!r.dependencia) return;
  const caixa = $("#graficos-dependencia");
  caixa.replaceChildren();
  r.dependencia.forEach((d) => {
    const figura = el("figure");
    figura.append(el("figcaption", NOMES[d.variavel] || d.variavel), graficoLinha(d));
    caixa.append(figura);
  });
  $("#dependencia").hidden = false;
}

async function carregarAno() {
  $("#ano").disabled = true;
  $("#erro").hidden = true;
  try {
    const r = await fetch(`/api/painel?ano=${$("#ano").value}`),
      d = await r.json();
    if (!r.ok) throw Error(d.erro);
    estado.dados = d;
    desenharMapa();
    desenharTabela("tab-simples");
    desenharTabela("tab-completa");
    desenharCartoesAno();
    textoCorrelacao();
    const inicial =
      d.municipios.find((m) => m.codigo === estado.selecionado) || d.municipios.find((m) => m.nome === EXEMPLO_INICIAL);
    if (inicial) select(inicial, false);
  } catch (e) {
    $("#erro").textContent = e.message || "Não foi possível carregar os resultados.";
    $("#erro").hidden = false;
  } finally {
    $("#ano").disabled = false;
  }
}

function desenharConfiabilidade(r) {
  const rf = r.modelos.find((m) => m.nome === "Random Forest");
  const persistencia = r.modelos.find((m) => m.nome.startsWith("Apenas repetir"));
  const alertas = Math.round(rf.precisao * 10),
    apontadas = Math.round(rf.recall * 10);
  $("#cartao-acerto").textContent = `${alertas} em 10`;
  $("#cartao-acerto-texto").textContent = `De cada 10 alertas, cerca de ${alertas} se confirmaram (2023 e 2024)`;
  $("#conf-recall").textContent = `${apontadas} em 10`;
  $("#conf-recall-texto").textContent = `De cada 10 áreas onde houve retirada, o sistema apontou cerca de ${apontadas}`;
  $("#conf-precisao").textContent = `${alertas} em 10`;
  $("#conf-precisao-texto").textContent = `De cada 10 alertas, cerca de ${alertas} se confirmaram`;
  if (persistencia) {
    const ordena = rf.average_precision > persistencia.average_precision;
    const empata =
      Math.abs(rf.recall - persistencia.recall) < 0.02 && Math.abs(rf.precisao - persistencia.precisao) < 0.02;
    $("#conf-comparacao").textContent =
      `Comparado a apenas repetir o que aconteceu no ano anterior, o modelo ${ordena ? "ordena melhor as áreas por prioridade" : "não ordena melhor as áreas"}${empata ? ", mas, ao decidir apenas entre sim e não, os dois acertam praticamente o mesmo" : ""}.`;
  }
  if (!r.vies) return;
  const caixa = $("#conf-grupos");
  caixa.replaceChildren();
  GRUPOS_SIMPLES.forEach(([dimensao, grupo, rotulo]) => {
    const g = r.vies.find((v) => v.dimensao === dimensao && v.grupo === grupo);
    if (!g) return;
    const linha = el("div", undefined, "barra simples");
    const trilho = el("div", undefined, "trilho"),
      preench = el("div");
    preench.style.width = `${g.recall * 100}%`;
    trilho.append(preench);
    linha.append(el("span", rotulo, "rotulo"), trilho, el("span", emDez(g.recall), "valor"));
    caixa.append(linha);
  });
  const corpo = $("#tab-vies tbody");
  corpo.replaceChildren();
  r.vies.forEach((g) => {
    const tr = el("tr");
    [
      g.dimensao.replace("Supressão", "Retirada"),
      g.grupo,
      number(g.linhas),
      porcento(g.prevalencia, 1),
      number(g.recall, 3),
      `${number(g.recall_min, 3)} a ${number(g.recall_max, 3)}`,
      number(g.falso_positivo, 3),
      number(g.precisao, 3),
    ].forEach((v) => tr.append(el("td", v)));
    corpo.append(tr);
  });
  $("#vies").hidden = false;
}

function desenharMetricas(r) {
  const corpo = $("#metricas");
  corpo.replaceChildren();
  const campos = ["average_precision", "recall", "precisao", "f1"];
  const melhor = campos.map((c) => Math.max(...r.modelos.map((m) => m[c])));
  r.modelos.forEach((m) => {
    const tr = el("tr");
    tr.append(el("td", m.nome));
    campos.forEach((c, i) => {
      const td = el("td", number(m[c], 3));
      if (m[c] === melhor[i]) td.className = "melhor";
      tr.append(td);
    });
    corpo.append(tr);
  });
  $("#nota-metricas").textContent =
    `${number(r.linhas)} células-ano no teste · prevalência de ${number(r.prevalencia * 100, 1)}% · o limiar de decisão é o padrão do modelo (0.5). Em negrito, o melhor de cada coluna.`;
  $("#modelo").hidden = false;
}

function desenharVariaveis(r) {
  if (!r.importancia) return;
  const caixa = $("#barras");
  caixa.replaceChildren();
  const maximo = Math.max(...r.importancia.map((v) => v.queda_ap), 1e-9);
  r.importancia.forEach((v) => {
    const linha = el("div", undefined, "barra");
    const trilho = el("div", undefined, "trilho"),
      preench = el("div");
    preench.style.width = `${(Math.max(0, v.queda_ap) / maximo) * 100}%`;
    trilho.append(preench);
    linha.append(
      el("span", NOMES[v.variavel] || v.variavel, "rotulo"),
      trilho,
      el("span", number(v.queda_ap, 3), "valor"),
    );
    caixa.append(linha);
  });
  if (r.ablacao) {
    const queda = r.ablacao.completo - r.ablacao.sem_vizinhanca;
    $("#ablacao").textContent =
      `Teste sem a retirada dos vizinhos: o AP cai de ${number(r.ablacao.completo, 3)} para ${number(r.ablacao.sem_vizinhanca, 3)} (−${number(queda, 3)}), média de ${r.ablacao.sementes} sementes. Resumir o entorno em um único número já traz ganho, sem usar o grid completo.`;
    $("#ablacao").hidden = false;
  }
  $("#variaveis").hidden = false;
}

function baixarJson() {
  if (!estado.dados) return;
  const { viewbox, municipios, ...resto } = estado.dados;
  const conteudo = {
    gerado_em: new Date().toISOString(),
    descricao:
      "Previsões do Random Forest (cenário temporal, teste 2023-2024) agregadas por município. Escore = média da saída do modelo nas células elegíveis; taxa = fração das células elegíveis com retirada observada; nivel = terço do ranking de escore entre os municípios com células suficientes.",
    ...resto,
    municipios: municipios.map(({ caminho, ...m }) => m),
    modelo: estado.resumo,
  };
  const url = URL.createObjectURL(new Blob([JSON.stringify(conteudo, null, 2)], { type: "application/json" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = `desmatamento-se-${estado.dados.ano}.json`;
  document.body.append(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function sinal(v) {
  return (v > 0 ? "+" : v < 0 ? "-" : "") + number(Math.abs(v), 4);
}

function graficoParametros(p) {
  const svg = $("#grafico-param"),
    ns = "http://www.w3.org/2000/svg";
  svg.replaceChildren();
  const linhas = p.linhas,
    ref = linhas[0],
    n = linhas.length;
  const esquerda = 215,
    direita = 25,
    topo = 14,
    alt = 24,
    largura = 760,
    base = topo + n * alt;
  const ruido = p.ruido || 0;
  const minimo = Math.min(...linhas.map((l) => l.ap), ref.ap - ruido) - 0.002;
  const maximo = Math.max(...linhas.map((l) => l.ap), ref.ap + ruido) + 0.002;
  const x = (v) => esquerda + ((v - minimo) / (maximo - minimo)) * (largura - esquerda - direita);
  svg.setAttribute("viewBox", `0 0 ${largura} ${base + 34}`);
  const no = (tag, attrs, texto) => {
    const e = document.createElementNS(ns, tag);
    Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v));
    if (texto !== undefined) e.textContent = texto;
    svg.append(e);
    return e;
  };
  const passo = 0.005;
  for (let v = Math.ceil(minimo / passo) * passo; v <= maximo; v += passo) {
    no("line", { x1: x(v), x2: x(v), y1: topo, y2: base, stroke: "#e7ebe6" });
    no("text", { x: x(v), y: base + 16, "text-anchor": "middle", "font-size": 11, fill: "#6b746c" }, number(v, 3));
  }
  if (ruido)
    no("rect", {
      x: x(ref.ap - ruido),
      y: topo,
      width: x(ref.ap + ruido) - x(ref.ap - ruido),
      height: n * alt,
      fill: "#b45309",
      opacity: 0.15,
    });
  no("line", { x1: x(ref.ap), x2: x(ref.ap), y1: topo, y2: base, stroke: "#b45309", "stroke-dasharray": "4 3" });
  linhas.forEach((l, i) => {
    const y = topo + i * alt + alt / 2;
    const rotulo = l.parametro === "referência" ? "referência (padrão)" : `${l.parametro} = ${l.valor}`;
    const destaque = i === p.melhor;
    no(
      "text",
      {
        x: esquerda - 10,
        y: y + 4,
        "text-anchor": "end",
        "font-size": 12,
        fill: "#27322b",
        "font-weight": destaque ? 700 : 400,
      },
      rotulo,
    );
    const ponto = no("circle", { cx: x(l.ap), cy: y, r: destaque ? 6 : 4.5, fill: i === 0 ? "#b45309" : "#3f5c6b" });
    const titulo = document.createElementNS(ns, "title");
    titulo.textContent = `${rotulo}: AP ${number(l.ap, 4)}`;
    ponto.append(titulo);
  });
}

function desenharParametros(r) {
  const p = r.parametros;
  if (!p) return;
  graficoParametros(p);
  const corpo = $("#corpo-param");
  corpo.replaceChildren();
  p.linhas.forEach((l, i) => {
    const tr = el("tr");
    if (i === p.melhor) tr.className = "melhor-linha";
    [
      l.parametro,
      l.valor,
      number(l.ap, 4),
      i === 0 ? "—" : sinal(l.delta_ap),
      number(l.recall, 4),
      number(l.precisao, 4),
      number(l.f1, 4),
    ].forEach((v) => tr.append(el("td", v)));
    corpo.append(tr);
  });
  $("#legenda-param").textContent =
    `Ponto laranja: configuração padrão. Faixa laranja: ruído entre duas sementes (${number(p.ruido || 0, 4)} de AP). Em negrito, a variação com maior AP na validação.`;
  if (p.teste.length > 1) {
    const [a, b] = p.teste;
    const f = (t) => `AP ${number(t.ap, 3)} · recall ${number(t.recall, 3)} · F1 ${number(t.f1, 3)}`;
    $("#teste-param").textContent =
      `Teste (2023–2024), avaliado uma única vez para os dois modelos: padrão com ${f(a)}; ${b.parametro} = ${b.valor} com ${f(b)}.`;
    $("#teste-param").hidden = false;
  }
  $("#parametros").hidden = false;
}

async function carregarResumo() {
  try {
    const r = await fetch("/api/resumo"),
      d = await r.json();
    if (!r.ok) throw Error(d.erro);
    estado.resumo = d;
    desenharConfiabilidade(d);
    desenharMetricas(d);
    desenharVariaveis(d);
    desenharParametros(d);
    desenharDependencia(d);
  } catch (e) {
    console.error(e);
  }
}

function abrirAba(nome) {
  const aba = ABAS.includes(nome) ? nome : ABAS[0];
  ABAS.forEach((a) => {
    $(`#painel-${a}`).hidden = a !== aba;
    $(`#aba-${a}`).setAttribute("aria-selected", String(a === aba));
  });
}

ABAS.forEach((a) => {
  $(`#aba-${a}`).onclick = () => {
    history.replaceState(null, "", `#${a}`);
    abrirAba(a);
  };
});
window.addEventListener("hashchange", () => abrirAba(location.hash.slice(1)));
$("#ano").onchange = carregarAno;
$("#baixar").onclick = baixarJson;
document.querySelectorAll('input[name="modo"]').forEach((i) => {
  i.onchange = () => {
    estado.modo = i.value;
    if (estado.dados) pintarMapa();
  };
});
$("#busca").oninput = (e) => {
  estado.busca = e.target.value;
  if (estado.dados) desenharTabela("tab-simples");
};
["tab-simples", "tab-completa"].forEach((id) => {
  document.querySelectorAll(`#${id} th`).forEach((th) => {
    th.tabIndex = 0;
    const ordenar = () => {
      const col = th.dataset.col,
        atual = estado.ordem[id];
      estado.ordem[id] = { col, dir: atual.col === col ? -atual.dir : col === "nome" ? 1 : -1 };
      if (estado.dados) desenharTabela(id);
    };
    th.onclick = ordenar;
    th.onkeydown = (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        ordenar();
      }
    };
  });
});
abrirAba(location.hash.slice(1));
carregarAno();
carregarResumo();
