/* NOVA EDITORIAL INTELLIGENCE, fase 1: expediente, verificación y evaluación en el panel.
   Solo lee la respuesta de /guion y el evento. Sin llamadas de red ni costos. */
(function(g){
  var nums=function(t){return (String(t||"").match(/\d+(?:[.,]\d+)*/g)||[]).filter(function(n){return n.replace(/\D/g,"").length>1})};
  var lista=function(a,vacio){return a.length?a.join("\n"):vacio};

  function analizar(j,e){
    var gu=j.guion||{}, esc=gu.escenas||[], al=j.alertas||{}, mt=j.material||{};
    var its=(e.enlaces||[]).slice().sort(function(a,b){return new Date(a.publicada)-new Date(b.publicada)});
    var ficha=function(f){
      var d=(mt.detalle||[]).filter(function(x){return x.fuente===f&&x.meta})[0];if(!d)return "";
      var m=d.meta;
      return "\n  Bajada: "+(m.bajada||"no disponible")+"\n  Autor: "+(m.autor||"no disponible")+"\n  Fecha: "+(m.fecha||"no disponible")+"\n  Subtítulos: "+((m.subtitulos||[]).join(" | ")||"no disponibles")+(d.cortado?"\n  ⚠ Lectura parcial: el artículo superó el límite.":"");
    };
    var material=its.map(function(i){return i.titulo+" "+(i.resumen||"")}).join(" ");
    var voz=esc.map(function(s){return s.voz||""}).join(" ");
    var cifras=[], citas=[];
    its.forEach(function(i){
      var t=i.titulo+". "+(i.resumen||"");
      nums(t).forEach(function(n){cifras.push("• "+n+" ("+i.fuente+")")});
      (t.match(/[«“"][^»”"]{8,}[»”"]/g)||[]).forEach(function(q){citas.push("• "+q+" ("+i.fuente+")")});
    });
    var porConfirmar=nums(voz).filter(function(n){return nums(material).indexOf(n)<0});
    var criticos=[];
    [["cifras","Cifra"],["nombres","Nombre"],["citas","Cita"]].forEach(function(c){
      (al[c[0]]||[]).forEach(function(x){criticos.push(c[1]+" que no está en el material: "+x)});
    });
    if(!esc.length)criticos.push("El guion no tiene escenas.");
    var medios=its.map(function(i){return i.fuente}).filter(function(f,k,a){return a.indexOf(f)===k});
    var frases=voz.split(/[.!?]+\s+/).filter(Boolean);
    var largo=frases.length?voz.split(/\s+/).length/frases.length:99;
    var inicios=esc.map(function(s){return (s.voz||"").split(" ").slice(0,2).join(" ").toLowerCase()});
    var repetidos=inicios.length-inicios.filter(function(x,k,a){return a.indexOf(x)===k}).length;
    var av=esc.length?esc.filter(function(s){return s.pantalla&&s.visual}).length/esc.length:0;
    var ant=(j.antecedentes||[]).length;
    var puntos=[
      ["Precisión (alertas automáticas)",Math.max(0,25-8*criticos.length),25],
      ["Profundidad (texto leído)",mt.con_texto>=2?20:mt.con_texto===1?14:6,20],
      ["Contextualización",ant?15:5,15],
      ["Narrativa",Math.max(0,(esc.length>=4?15:7)-3*repetidos),15],
      ["Claridad (largo de frases)",largo<=22?10:5,10],
      ["Audiovisual",Math.round(10*av),10],
      ["Trazabilidad",medios.length>1?5:3,5]
    ];
    var total=puntos.reduce(function(s,p){return s+p[1]},0);
    var pend=[];
    if(medios.length<2)pend.push("• Solo un medio informa esto.");
    if(!(e.oficiales||[]).length)pend.push("• No hay documento oficial asociado.");
    if(!mt.con_texto)pend.push("• No se leyó el texto íntegro de ninguna fuente: solo titulares y resúmenes.");
    if(porConfirmar.length)pend.push("• Cifras que no aparecen en titulares ni resúmenes (confirmar en el artículo): "+porConfirmar.join(", "));
    if(j.reescrito)pend.push("• El guion se reescribió una vez para corregir datos sin respaldo. Revísalo de nuevo.");
    if(gu.pendiente)pend.push("• "+gu.pendiente);
    var veredicto=criticos.length?"NO APROBAR: hay errores críticos.":total>=85?"Alcanza la meta de 85. Igual requiere revisión humana.":"Bajo la meta de 85.";
    var secciones=[
      ["Fuente original",lista(its.map(function(i){return "• "+i.fuente+" · "+i.publicada+"\n  "+i.titulo+"\n  "+i.enlace+ficha(i.fuente)}),"Sin fuentes")],
      ["Informe periodístico",j.ficha_hechos||"El vigía no entregó ficha de hechos."],
      ["Antecedentes y contexto (investigación complementaria)",lista((j.antecedentes||[]).map(function(w){return "• Wikipedia: "+w.titulo+" "+w.url}),"No disponible.")],
      ["Datos y cifras (de titulares y resúmenes)",lista(cifras,"No hay cifras.")],
      ["Declaraciones (de titulares y resúmenes)",lista(citas,"No hay citas textuales.")],
      ["Verificación y preguntas pendientes",lista(criticos.map(function(c){return "⛔ "+c}).concat(pend),"Sin alertas automáticas.")],
      ["Noticia redactada",(j.noticia||"")+(j.noticia_alertas&&[].concat(j.noticia_alertas.cifras,j.noticia_alertas.nombres,j.noticia_alertas.citas).length?"\n\n⚠ CONFIRMAR: "+[].concat(j.noticia_alertas.cifras,j.noticia_alertas.nombres,j.noticia_alertas.citas).join(", "):"")],
      ["Dirección audiovisual",lista(esc.map(function(s){return "ESCENA "+s.n+" ("+(s.tiempo||"—")+")\n  Locución: "+s.voz+"\n  Pantalla: "+(s.pantalla||"FALTA")+"\n  Visual: "+(s.visual||"FALTA")}),"Sin escenas.")],
      ["Evaluación editorial",total+"/100. "+veredicto+"\n"+puntos.map(function(p){return "• "+p[0]+": "+p[1]+"/"+p[2]}).join("\n")+"\nEs un control de forma y coherencia: no certifica que los hechos sean verdaderos."]
    ];
    return {total:total,criticos:criticos,porConfirmar:porConfirmar,secciones:secciones};
  }

  function montar(out,j,e){
    var r=analizar(j,e), k="novaEditorial:"+e.evento_id+":"+JSON.stringify(j.guion||{}).length, ed={};
    try{ed=JSON.parse(localStorage.getItem(k)||"{}")}catch(x){}
    var caja=document.createElement("details");caja.className="fichah";
    function nodo(tag,txt,p){var n=document.createElement(tag);if(txt)n.textContent=txt;p.appendChild(n);return n}
    nodo("summary","Expediente editorial · "+r.total+"/100"+(r.criticos.length?" · ⛔ "+r.criticos.length+" crítico(s)":""),caja);
    r.secciones.forEach(function(s){
      var d=nodo("details","",caja);nodo("summary",s[0],d);
      var t=nodo("textarea","",d);t.rows=8;t.style.width="100%";
      t.value=ed[s[0]]!==undefined?ed[s[0]]:s[1];
      if(s[0]==="Noticia redactada")t.placeholder="Pendiente: no se recibió la noticia. Puedes escribirla aquí.";
      t.addEventListener("input",function(){ed[s[0]]=t.value;try{localStorage.setItem(k,JSON.stringify(ed))}catch(x){}});
    });
    caja.addEventListener("click",function(ev){ev.stopPropagation()});
    out.appendChild(caja);
  }
  g.NovaEditorial={analizar:analizar,montar:montar};
  if(typeof module!=="undefined")module.exports=g.NovaEditorial;
})(typeof window!=="undefined"?window:globalThis);
