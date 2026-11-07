(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const data = JSON.parse(atob(el("data").content.textContent.trim()));
  const ctx = el("mesh").getContext("2d");
  const labels = {UNKNOWN:"Неизвестно",FACE:"Лицо",EYE:"Глаз",MOUTH:"Рот",HAND:"Кисть",
    JOINT:"Сустав",CLOTHING:"Одежда",ACCESSORY:"Аксессуар",BODY:"Тело",HAIR:"Волосы"};
  const classes = {PAIRED_TRIANGLE_CANDIDATE:"пара по треугольникам", TRIANGLE_MISMATCH:"вершины/сетка расходятся",
    PARTIAL:"частичное совпадение", UNMATCHED:"нет пары", CENTER_PLANE_ONLY:"в плоскости", AMBIGUOUS:"неоднозначно"};
  const options = (select, rows) => rows.forEach(([key,name]) => select.add(new Option(name,key)));
  const show = (key,text) => { el(key).textContent = text; };
  options(el("region"),data.regions.map((r,i)=>[String(i),r.id+" · "+r.faces+" тр."]));
  options(el("label"),data.labels.map(v=>[v,labels[v]]));
  let region=0, triangles=[], view="", selected=new Set(), decisions=[], sym=[], history=[];
  const pairs=data.axes.flatMap(ax=>ax.pairs.map(rs=>({axis:ax.axis,regions:rs})));
  options(el("pair"),pairs.length?pairs.map((v,i)=>[String(i),v.axis+" · "+v.regions.join(" ↔ ")]):[["","Нет полных пар"]]);
  el("addPair").disabled=!pairs.length;
  const st = data.stats, uniqueAxes=data.axes.map(ax=>ax.axis+": "+ax.pairs.length);
  const num=n=>n.toLocaleString("ru-RU");
  show("stats","Частей в GLB: "+num(st.parts)+" · Областей по индексам: "+num(data.regions.length)+" · Треугольников: "+num(st.indexed_triangles));
  show("drawnote","Клик выбирает видимую область. Показано "+data.draw.length+" из "+st.indexed_triangles+" треугольников. Это проекция; при спорном перекрытии выбор блокируется.");
  show("axes","Число полных пар по осям: "+uniqueAxes.join(" / ")+".");
  const measured=data.surface.flatMap(row=>row.candidates.filter(c=>c.off_plane_positions>0).map(c=>({...c,axis:row.axis,tol:row.tolerance_m})));
  measured.sort((a,b)=>b.matched_off_plane_positions-a.matched_off_plane_positions||b.off_plane_coverage-a.off_plane_coverage);
  const best=measured[0];
  show("surface",best&&best.reciprocal_pairs?
    "Больше всего совпадений по форме: "+best.axis+" = "+num(best.offset_m)+" м. Парных точек вне плоскости: "+
    num(best.matched_off_plane_positions)+" из "+num(best.off_plane_positions)+" ("+(best.off_plane_coverage*100).toLocaleString("ru-RU",{maximumFractionDigits:1})+
    "%). Допуск: "+(best.tol*1000).toLocaleString("ru-RU",{maximumSignificantDigits:3})+" мм. Эти пары не разрешают зеркалировать сетку.":
    "Для проверенных плоскостей подтверждённых пар точек нет либо измерение ограничено размером модели.");
  function xy(p,dir) {
    switch(dir) {
    case "back": return [-p[0],p[1],-p[2]];
    case "side": return [-p[2],p[1],p[0]];
    case "left": return [p[2],p[1],-p[0]];
    case "top": return [p[0],-p[2],p[1]];
    default:return p;
    }
  }
  function draw() {
    const c=el("mesh"), w=c.width,h=c.height,iso=el("isolate").checked;
    const dir=el("view").value,key=dir+":"+(iso?region:"all");
    if (view!==key) {
      view=key;
      const rows=data.draw.map((t,i)=>({t,i})).filter(({t})=>!iso||t[0]===region);
      let midx=0,midy=0,s=h*.90;
      if(iso&&rows.length){
        let lx=Infinity,hx=-Infinity,ly=Infinity,hy=-Infinity;
        for(const {t} of rows)for(const v of t.slice(2)){const [x,y]=xy(v,dir);lx=Math.min(lx,x);hx=Math.max(hx,x);ly=Math.min(ly,y);hy=Math.max(hy,y);}
        midx=(lx+hx)/2;midy=(ly+hy)/2;s=.9*Math.min(w/Math.max(1e-8,hx-lx),h/Math.max(1e-8,hy-ly));
      }
      triangles=rows.map(({t:[id,f,...ps],i})=>{
        const pts=ps.map(p=>xy(p,dir));
        return {id,f,mask:data.face_masks[i],z:pts.reduce((a,p)=>a+p[2],0),depths:pts.map(p=>p[2]),pts:pts.map(p=>[w/2+(p[0]-midx)*s,h/2-(p[1]-midy)*s])};
      }).sort((a,b)=>a.z-b.z||a.id-b.id||a.f-b.f);
    }
    ctx.clearRect(0,0,w,h);
    const axis=el("overlay").value, bit=axis?1<<("XYZ".indexOf(axis)):0;
    show("legend",bit?"Бирюзовый: треугольник нашёл отражение. Серый: соответствие не доказано.":"");
    for(const {id,f,pts,mask} of triangles){
      if(iso && id!==region)continue;
      const [[x,y],[u,v],[a,b]]=pts;
      const shade=((u-x)*(b-y)-(v-y)*(a-x))>0?47:38;
      ctx.fillStyle=id===region&&selected.has(f)?"#ffe97d":
        bit?(mask&bit?"#76e0bb":"#4a5664"):
        id===region?"hsl(162,43%,"+shade+"%)":"hsl("+((id*137+35)%360)+",33%,"+shade+"%)";
      ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(u,v);ctx.lineTo(a,b);ctx.closePath();ctx.fill();
      if(el("edges").checked){ctx.lineWidth=.6;ctx.strokeStyle="#0a1920";ctx.stroke();}
    }
    el("mesh").dataset.drawn=String(triangles.length);
    show("picked",el("faceMode").checked?selected.size+" отмечено":"Вся область");
  }
  function sync() {
    const r=data.regions[region];if(!r)return;
    el("region").value=String(region);
    show("measure",r.faces+" треугольников · граничных рёбер: "+r.boundary+" · неманифолдных рёбер: "+r.nonmanifold+
      " · UV: "+(r.uv?"есть":"нет")+" · материал: "+(r.material??"нет"));
    const guessed=r.hints.filter(h=>h.method==="SOURCE_NAME_TOKENS").flatMap(h=>h.candidate_labels);
    show("hyp",guessed.length?"Подсказка из имени части: "+guessed.map(x=>labels[x]).join(", ")+". Требует проверки.":
      "Анатомия не определена. Область по связности может включать несколько анатомических зон.");
    show("sym",Object.entries(r.symmetry).map(([a,v])=>a+": "+(classes[v]||v)).join(" · "));
    draw();
  }
  function depthAt(x,y,tri){
    const [[a,b],[c,d],[e,f]]=tri.pts, den=(d-f)*(a-e)+(e-c)*(b-f);
    if(Math.abs(den)<1e-8)return null;
    const u=((d-f)*(x-e)+(e-c)*(y-f))/den, v=((f-b)*(x-e)+(a-e)*(y-f))/den, w=1-u-v;
    if(Math.min(u,v,w)<-1e-8)return null;
    return u*tri.depths[0]+v*tri.depths[1]+w*tri.depths[2];
  }
  el("mesh").addEventListener("click",ev=>{
    const c=el("mesh"),base=c.getBoundingClientRect();
    const x=(ev.clientX-base.left)*c.width/base.width,y=(ev.clientY-base.top)*c.height/base.height;
    let hit=null,painted=null,nearest=-Infinity,tied=false;
    for(const t of triangles){
      const z=depthAt(x,y,t);if(z===null)continue;painted=t;
      if(z>nearest+1e-7){hit=t;nearest=z;tied=false;}else if(Math.abs(z-nearest)<=1e-7)tied=true;
    }
    if(!hit)return;
    if(tied||painted!==hit){show("drawnote","Грани перекрываются неоднозначно. Смени проекцию или изолируй компонент.");return;}
    if(hit.id!==region){region=hit.id;selected.clear();}
    if(el("faceMode").checked){selected.has(hit.f)?selected.delete(hit.f):selected.add(hit.f);}
    sync();
  });
  el("region").onchange=()=>{region=Number(el("region").value);selected.clear();sync();};
  ["view","edges","isolate","faceMode","overlay"].forEach(k=>{el(k).onchange=()=>draw();});
  el("asym").onchange=()=>{if(el("asym").checked)el("protect").checked=true;};
  function refreshDecision(){
    show("msg","Добавлено решений: "+history.length+".");
    el("save").disabled=el("undo").disabled=!history.length;
  }
  el("add").onclick=()=>{
    const r=data.regions[region], label=el("label").value, choice=el("choice").value;
    const faces=el("faceMode").checked?[...selected].sort((a,b)=>a-b):"all";
    if(faces.length===0){show("msg","Сначала кликни по треугольнику на модели.");return;}
    const keys=Object.keys(data.loops).filter(k=>data.loops[k]===label);
    if(choice==="confirm"&&el("loop").checked&&!keys.length){show("msg","Петли задаются для глаз, рта, кистей или суставов.");return;}
    const scope=new Set(faces==="all"?[]:faces);
    if(decisions.some(d=>d.region===r.id && (d.label===label||d.decision==="confirm"&&choice==="confirm") &&
        (d.faces==="all"||faces==="all"||d.faces.some(f=>scope.has(f))))){
      show("msg","Эта область уже размечена. Убери последнее решение или выбери другие треугольники.");return;
    }
    decisions.push({region:r.id,faces,label,decision:choice,protect:choice==="confirm"&&(el("protect").checked||el("asym").checked),
      intentional_asymmetry:choice==="confirm"&&el("asym").checked,loops:choice==="confirm"&&el("loop").checked?keys:[]});
    history.push("region");
    selected.clear();draw();refreshDecision();
  };
  el("addPair").onclick=()=>{
    const pair=pairs[+el("pair").value],choice=el("pairChoice").value;
    if(!pair)return;
    if(sym.some(v=>v.axis===pair.axis&&v.regions===pair.regions)){
      show("msg","Решение по этой паре уже есть.");return;
    }
    const conflict=pair.regions.some(r=>!decisions.some(d=>d.region===r&&d.faces==="all"&&d.decision==="confirm"&&!d.protect&&!d.intentional_asymmetry)
      ||sym.some(s=>s.decision==="confirm"&&s.regions.includes(r)));
    if(choice==="confirm"&&conflict){show("msg","Сначала подтверди каждый компонент пары целиком. Защищённую область и конкурирующую пару нельзя подтвердить для зеркалирования.");return;}
    sym.push({...pair,decision:choice});history.push("pair");refreshDecision();
  };
  el("undo").onclick=()=>{(history.pop()==="pair"?sym:decisions).pop();refreshDecision();};
  el("save").onclick=()=>{
    const doc={schema:"semantic-decisions/v1",analysis_sha256:data.analysis_sha256,snapshot_sha256:data.snapshot_sha256,
      regions:decisions,symmetry:sym};
    const link=document.createElement("a"), url=URL.createObjectURL(new Blob([JSON.stringify(doc)],{type:"application/json"}));
    link.href=url;link.download="P05-artist-decisions.json";link.click();setTimeout(()=>URL.revokeObjectURL(url),3000);
    show("msg","Сохранена только разметка. Геометрия модели не менялась.");
  };
  sync();
})();
