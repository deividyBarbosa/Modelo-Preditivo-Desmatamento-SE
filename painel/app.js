const $ = s => document.querySelector(s);
const number = (v,n=0) => Number(v).toLocaleString('pt-BR',{minimumFractionDigits:n,maximumFractionDigits:n});
function color(value){
  if(value===null)return '#dedede';
  const a=[237,244,234],b=[36,107,69];
  return `rgb(${a.map((v,i)=>Math.round(v+(b[i]-v)*value)).join(',')})`;
}
function select(m,scroll){
  document.querySelectorAll('[data-code]').forEach(el=>el.classList.toggle('selected',Number(el.dataset.code)===m.codigo));
  $('#selecao').textContent=`${m.nome} · ${number(m.celulas)} células · escore ${m.escore===null?'indisponível':number(m.escore,3)}`;
  if(scroll)document.querySelector(`tr[data-code="${m.codigo}"]`).scrollIntoView({block:'nearest',behavior:'smooth'});
}
async function load(){
  $('#ano').disabled=true;$('#erro').hidden=true;
  try{
    const response=await fetch(`/api/painel?ano=${$('#ano').value}`),data=await response.json();
    if(!response.ok)throw Error(data.erro);
    $('#mapa').setAttribute('viewBox',data.viewbox.join(' '));$('#mapa').replaceChildren();$('#tabela').replaceChildren();
    $('#selecao').textContent='Clique em um município para localizar na tabela.';
    data.municipios.forEach(m=>{
      const p=document.createElementNS('http://www.w3.org/2000/svg','path');p.setAttribute('d',m.caminho);p.setAttribute('fill',color(m.escore));p.dataset.code=m.codigo;p.setAttribute('tabindex','0');p.setAttribute('role','button');p.setAttribute('aria-label',m.nome);
      const title=document.createElementNS('http://www.w3.org/2000/svg','title');title.textContent=`${m.nome}: ${m.escore===null?'sem dados':number(m.escore,3)}`;p.append(title);p.onclick=()=>select(m,true);p.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select(m,true);}};$('#mapa').append(p);
      const tr=document.createElement('tr');tr.dataset.code=m.codigo;tr.tabIndex=0;tr.onclick=()=>select(m,false);tr.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select(m,false);}};
      [m.nome,number(m.celulas),m.escore===null?'—':number(m.escore,3)].forEach(v=>{const td=document.createElement('td');td.textContent=v;tr.append(td);});$('#tabela').append(tr);
    });
  }catch(e){$('#erro').textContent=e.message||'Não foi possível carregar os resultados.';$('#erro').hidden=false;}
  finally{$('#ano').disabled=false;}
}
$('#ano').onchange=load;
load();
