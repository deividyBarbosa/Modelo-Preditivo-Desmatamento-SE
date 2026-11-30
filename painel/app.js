const $ = s => document.querySelector(s);
const number = (v, n = 0) => Number(v).toLocaleString('en-US', {minimumFractionDigits: n, maximumFractionDigits: n, useGrouping: false});
const NOMES = {
  veg_t1: 'Vegetação nativa (ano anterior)',
  sup_media_3a: 'Supressão média (3 anos)',
  anos_sup_3a: 'Anos com supressão (3 anos)',
  viz_sup_t1: 'Supressão nos vizinhos (ano anterior)',
  precip_t1: 'Precipitação (ano anterior)',
  precip_imputada_t1: 'Precipitação imputada',
  declividade_graus: 'Declividade',
  elevacao_m: 'Elevação',
  dist_estrada_m: 'Distância à estrada',
  frac_uc: 'Fração em UC',
  frac_uc_integral: 'Fração em UC de proteção integral',
  dist_uc_m: 'Distância à UC',
  dist_uc_integral_m: 'Distância à UC de proteção integral',
};
const estado = {dados: null, modo: 'escore', ordem: {col: 'nome', dir: 1}, busca: '', selecionado: null};

function color(value) {
  if (value === null) return '#dedede';
  const a = [237, 244, 234], b = [36, 107, 69];
  return `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * Math.min(1, Math.max(0, value)))).join(',')})`;
}
const valor = m => m[estado.modo];
const semAcento = t => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
const el = (tag, texto, classe) => {
  const e = document.createElement(tag);
  if (texto !== undefined) e.textContent = texto;
  if (classe) e.className = classe;
  return e;
};

function select(m, scroll) {
  estado.selecionado = m.codigo;
  document.querySelectorAll('[data-code]').forEach(e => e.classList.toggle('selected', Number(e.dataset.code) === m.codigo));
  const taxa = m.taxa === null ? 'indisponível' : number(m.taxa * 100, 1) + '%';
  const escore = m.escore === null ? 'indisponível' : number(m.escore, 3);
  $('#selecao').textContent = `${m.nome} · ${number(m.celulas)} células · ${number(m.positivos)} positivos · taxa observada ${taxa} · escore ${escore}`;
  if (scroll) {
    const tr = document.querySelector(`tr[data-code="${m.codigo}"]`);
    if (tr) tr.scrollIntoView({block: 'nearest', behavior: 'smooth'});
  }
}

function pintarMapa() {
  document.querySelectorAll('#mapa path').forEach(p => {
    const m = estado.dados.municipios.find(x => x.codigo === Number(p.dataset.code));
    p.setAttribute('fill', color(valor(m)));
    p.querySelector('title').textContent = `${m.nome}: ${valor(m) === null ? 'sem dados' : number(valor(m), 3)}`;
  });
  $('#legenda').textContent = estado.modo === 'escore' ? 'Escore médio previsto' : 'Taxa observada de supressão (fração de células)';
}

function desenharTabela() {
  const {col, dir} = estado.ordem;
  const termo = semAcento(estado.busca);
  const linhas = estado.dados.municipios
    .filter(m => semAcento(m.nome).includes(termo))
    .sort((a, b) => {
      const x = a[col], y = b[col];
      if (x === null && y === null) return 0;
      if (x === null) return 1;
      if (y === null) return -1;
      return (typeof x === 'string' ? x.localeCompare(y, 'pt-BR') : x - y) * dir;
    });
  const corpo = $('#tabela');
  corpo.replaceChildren();
  if (!linhas.length) {
    const tr = el('tr'), td = el('td', 'Nenhum município encontrado.');
    td.colSpan = 5;
    tr.append(td);
    corpo.append(tr);
  }
  linhas.forEach(m => {
    const tr = el('tr');
    tr.dataset.code = m.codigo;
    tr.tabIndex = 0;
    tr.onclick = () => select(m, false);
    tr.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); select(m, false); } };
    [m.nome, number(m.celulas), number(m.positivos),
     m.taxa === null ? '—' : number(m.taxa * 100, 1) + '%',
     m.escore === null ? '—' : number(m.escore, 3)].forEach(v => tr.append(el('td', v)));
    if (m.codigo === estado.selecionado) tr.classList.add('selected');
    corpo.append(tr);
  });
  document.querySelectorAll('#tab-municipios th').forEach(th => {
    th.setAttribute('aria-sort', th.dataset.col === col ? (dir === 1 ? 'ascending' : 'descending') : 'none');
  });
}

function desenharMapa() {
  const d = estado.dados, mapa = $('#mapa');
  mapa.setAttribute('viewBox', d.viewbox.join(' '));
  mapa.replaceChildren();
  d.municipios.forEach(m => {
    const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    p.setAttribute('d', m.caminho);
    p.dataset.code = m.codigo;
    p.setAttribute('tabindex', '0');
    p.setAttribute('role', 'button');
    p.setAttribute('aria-label', m.nome);
    p.append(document.createElementNS('http://www.w3.org/2000/svg', 'title'));
    p.onclick = () => select(m, true);
    p.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); select(m, true); } };
    mapa.append(p);
  });
  pintarMapa();
}

function textoCorrelacao() {
  const d = estado.dados;
  $('#correlacao').textContent = d.correlacao === null ? '' :
    `Correlação entre escore e taxa observada (Spearman): ${number(d.correlacao, 2)} · ${d.municipios_correlacao} municípios com pelo menos ${d.celulas_minimas} células.`;
}

async function carregarAno() {
  $('#ano').disabled = true;
  $('#erro').hidden = true;
  try {
    const r = await fetch(`/api/painel?ano=${$('#ano').value}`), d = await r.json();
    if (!r.ok) throw Error(d.erro);
    estado.dados = d;
    estado.selecionado = null;
    $('#selecao').textContent = 'Clique em um município para localizar na tabela.';
    desenharMapa();
    desenharTabela();
    textoCorrelacao();
  } catch (e) {
    $('#erro').textContent = e.message || 'Não foi possível carregar os resultados.';
    $('#erro').hidden = false;
  } finally {
    $('#ano').disabled = false;
  }
}

function desenharMetricas(r) {
  const corpo = $('#metricas');
  corpo.replaceChildren();
  const campos = ['average_precision', 'recall', 'precisao', 'f1'];
  const melhor = campos.map(c => Math.max(...r.modelos.map(m => m[c])));
  r.modelos.forEach(m => {
    const tr = el('tr');
    tr.append(el('td', m.nome));
    campos.forEach((c, i) => {
      const td = el('td', number(m[c], 3));
      if (m[c] === melhor[i]) td.className = 'melhor';
      tr.append(td);
    });
    corpo.append(tr);
  });
  $('#nota-metricas').textContent = `${number(r.linhas)} células-ano no teste · prevalência de ${number(r.prevalencia * 100, 1)}% · o limiar de decisão é o padrão do modelo (0.5). Em negrito, o melhor de cada coluna.`;
  $('#modelo').hidden = false;
}

function desenharVariaveis(r) {
  if (!r.importancia) return;
  const caixa = $('#barras');
  caixa.replaceChildren();
  const maximo = Math.max(...r.importancia.map(v => v.queda_ap), 1e-9);
  r.importancia.forEach(v => {
    const linha = el('div', undefined, 'barra');
    const trilho = el('div', undefined, 'trilho'), preench = el('div');
    preench.style.width = `${Math.max(0, v.queda_ap) / maximo * 100}%`;
    trilho.append(preench);
    linha.append(el('span', NOMES[v.variavel] || v.variavel, 'rotulo'), trilho, el('span', number(v.queda_ap, 3), 'valor'));
    caixa.append(linha);
  });
  if (r.ablacao) {
    const queda = r.ablacao.completo - r.ablacao.sem_vizinhanca;
    $('#ablacao').textContent = `Teste sem a supressão dos vizinhos: o AP cai de ${number(r.ablacao.completo, 3)} para ${number(r.ablacao.sem_vizinhanca, 3)} (−${number(queda, 3)}), média de ${r.ablacao.sementes} sementes. Resumir o entorno em um único número já traz ganho, sem usar o grid completo.`;
    $('#ablacao').hidden = false;
  }
  $('#variaveis').hidden = false;
}

function baixarJson() {
  if (!estado.dados) return;
  const {viewbox, municipios, ...resto} = estado.dados;
  const conteudo = {
    gerado_em: new Date().toISOString(),
    descricao: 'Previsões do Random Forest (cenário temporal, teste 2023-2024) agregadas por município. Escore = média da saída do modelo nas células elegíveis; taxa = fração das células elegíveis com supressão observada.',
    ...resto,
    municipios: municipios.map(({caminho, ...m}) => m),
    modelo: estado.resumo,
  };
  const url = URL.createObjectURL(new Blob([JSON.stringify(conteudo, null, 2)], {type: 'application/json'}));
  const a = document.createElement('a');
  a.href = url;
  a.download = `desmatamento-se-${estado.dados.ano}.json`;
  document.body.append(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function sinal(v) {
  return (v > 0 ? '+' : v < 0 ? '-' : '') + number(Math.abs(v), 4);
}

function graficoParametros(p) {
  const svg = $('#grafico-param'), ns = 'http://www.w3.org/2000/svg';
  svg.replaceChildren();
  const linhas = p.linhas, ref = linhas[0], n = linhas.length;
  const esquerda = 215, direita = 25, topo = 14, alt = 24, largura = 760, base = topo + n * alt;
  const ruido = p.ruido || 0;
  const minimo = Math.min(...linhas.map(l => l.ap), ref.ap - ruido) - 0.002;
  const maximo = Math.max(...linhas.map(l => l.ap), ref.ap + ruido) + 0.002;
  const x = v => esquerda + (v - minimo) / (maximo - minimo) * (largura - esquerda - direita);
  svg.setAttribute('viewBox', `0 0 ${largura} ${base + 34}`);
  const no = (tag, attrs, texto) => {
    const e = document.createElementNS(ns, tag);
    Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v));
    if (texto !== undefined) e.textContent = texto;
    svg.append(e);
    return e;
  };
  const passo = 0.005;
  for (let v = Math.ceil(minimo / passo) * passo; v <= maximo; v += passo) {
    no('line', {x1: x(v), x2: x(v), y1: topo, y2: base, stroke: '#e7ebe6'});
    no('text', {x: x(v), y: base + 16, 'text-anchor': 'middle', 'font-size': 11, fill: '#6b746c'}, number(v, 3));
  }
  if (ruido) no('rect', {x: x(ref.ap - ruido), y: topo, width: x(ref.ap + ruido) - x(ref.ap - ruido), height: n * alt, fill: '#b45309', opacity: .15});
  no('line', {x1: x(ref.ap), x2: x(ref.ap), y1: topo, y2: base, stroke: '#b45309', 'stroke-dasharray': '4 3'});
  linhas.forEach((l, i) => {
    const y = topo + i * alt + alt / 2;
    const rotulo = l.parametro === 'referência' ? 'referência (padrão)' : `${l.parametro} = ${l.valor}`;
    const destaque = i === p.melhor;
    no('text', {x: esquerda - 10, y: y + 4, 'text-anchor': 'end', 'font-size': 12, fill: '#27322b', 'font-weight': destaque ? 700 : 400}, rotulo);
    const ponto = no('circle', {cx: x(l.ap), cy: y, r: destaque ? 6 : 4.5, fill: i === 0 ? '#b45309' : '#246b45'});
    const titulo = document.createElementNS(ns, 'title');
    titulo.textContent = `${rotulo}: AP ${number(l.ap, 4)}`;
    ponto.append(titulo);
  });
}

function desenharParametros(r) {
  const p = r.parametros;
  if (!p) return;
  graficoParametros(p);
  const corpo = $('#corpo-param');
  corpo.replaceChildren();
  p.linhas.forEach((l, i) => {
    const tr = el('tr');
    if (i === p.melhor) tr.className = 'melhor-linha';
    const rotulo = l.parametro === 'referência' ? 'referência' : l.parametro;
    [rotulo, l.valor, number(l.ap, 4), i === 0 ? '—' : sinal(l.delta_ap), number(l.recall, 4), number(l.precisao, 4), number(l.f1, 4)]
      .forEach(v => tr.append(el('td', v)));
    corpo.append(tr);
  });
  $('#legenda-param').textContent = `Ponto laranja: configuração padrão. Faixa laranja: ruído entre duas sementes (${number(p.ruido || 0, 4)} de AP). Em negrito, a variação com maior AP na validação.`;
  if (p.teste.length > 1) {
    const [a, b] = p.teste;
    const f = t => `AP ${number(t.ap, 3)} · recall ${number(t.recall, 3)} · F1 ${number(t.f1, 3)}`;
    $('#teste-param').textContent = `Teste (2023–2024), avaliado uma única vez para os dois modelos: padrão com ${f(a)}; ${b.parametro} = ${b.valor} com ${f(b)}.`;
    $('#teste-param').hidden = false;
  }
  $('#parametros').hidden = false;
}

async function carregarResumo() {
  try {
    const r = await fetch('/api/resumo'), d = await r.json();
    if (!r.ok) throw Error(d.erro);
    estado.resumo = d;
    desenharMetricas(d);
    desenharVariaveis(d);
    desenharParametros(d);
  } catch (e) {
    console.error(e);
  }
}

$('#ano').onchange = carregarAno;
$('#baixar').onclick = baixarJson;
document.querySelectorAll('input[name="modo"]').forEach(i => {
  i.onchange = () => { estado.modo = i.value; if (estado.dados) pintarMapa(); };
});
$('#busca').oninput = e => { estado.busca = e.target.value; if (estado.dados) desenharTabela(); };
document.querySelectorAll('#tab-municipios th').forEach(th => {
  th.tabIndex = 0;
  const ordenar = () => {
    const col = th.dataset.col;
    estado.ordem = {col, dir: estado.ordem.col === col ? -estado.ordem.dir : (col === 'nome' ? 1 : -1)};
    if (estado.dados) desenharTabela();
  };
  th.onclick = ordenar;
  th.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); ordenar(); } };
});
carregarAno();
carregarResumo();
