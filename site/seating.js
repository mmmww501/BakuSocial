// Illustrative room geometry. Table facts come from the same reply as the chat text.
window.drawSeating = function (box, reply) {
  const room = reply.seating;
  if (!room?.tables?.length) return;
  const az = reply.language === "az";
  const tr = (en, local) => az ? local : en;
  // Highlight, focal area, rear fixture, table centres (left to right in each pair).
  const plans = {
    "Pulse Club": ["#bd9aff","Dance floor","DJ", [64,210,356,210,64,320,356,320,116,428,304,428]],
    "Orbit Club": ["#78deff","Dance floor","DJ", [96,210,324,210,82,356,338,356]],
    "Neon Garage": ["#cafa73","Dance floor","DJ", [61,230,359,230,126,358,294,358]],
    "Midnight Lounge": ["#f6b7de","Dance floor","DJ", [74,202,346,202,58,306,362,306,83,410,337,410]],
    "Boulevard Social": ["#89e5d5","Vinyl","Promenade", [72,205,348,205,100,342,320,342]],
    "Velour Lounge": ["#f7c985","Lounge","Skyline windows", [92,210,328,210,66,335,354,335]],
    "Amber Rooftop": ["#ffb579","Sunset","Roof terrace", [64,105,210,103,356,105,62,235,358,235,210,360]],
    "Icheri Wine Bar": ["#e7a1b6","Tasting","Wine cellar", [110,110,310,110,61,223,359,223,210,344]],
    "Nizami Jazz Room": ["#ffd889","Jazz","Live stage", [65,107,355,107,64,225,356,225,132,334,288,334]],
    "Caspian Kitchen": ["#84d8ed","Dining","Kitchen", [81,103,339,103,81,210,339,210,81,317,339,317]],
    "Saffron Kitchen": ["#ffc671","Mugham","Courtyard", [72,108,210,110,348,108,66,246,354,246,210,360]],
    "Sahil Grill House": ["#ff997e","Grill","Open kitchen", [69,103,351,103,60,213,360,213,119,325,301,325]],
    "Torgovaya Bistro": ["#acd495","Bistro","Street windows", [64,108,207,105,350,108,104,291,316,291]],
    "Velvet Bar": ["#e89ab3","Cocktails","Back bar", [62,105,358,105,79,211,341,211,70,317,350,317]]
  };
  const hidden = room.style === "library"
    ? ["#e9bc85","Vinyl","Bookshelf",[66,105,354,105,66,222,354,222,126,330]]
    : ["#adabfa","Jazz","Stage",[95,107,325,107,65,239,355,239,290,340]];
  const [accent,centre,rear,points] = plans[room.name] || hidden;
  const local = { "Dance floor":"Rəqs meydanı", "Skyline windows":"Panorama", "Open kitchen":"Açıq mətbəx",
    Kitchen:"Mətbəx", Dining:"Yemək zalı", "Roof terrace":"Teras", Stage:"Səhnə","Live stage":"Canlı səhnə",
    "Wine cellar":"Şərab zirzəmisi", "Street windows":"Vitrin", Courtyard:"Həyət", Promenade:"Bulvar",
    Sunset:"Günbatımı", "Back bar":"Bar", Tasting:"Dequstasiya", Bookshelf:"Kitab rəfi", Cocktails:"Kokteyllər",
    Grill:"Qril", Vinyl:"Vinil", Mugham:"Muğam", Jazz:"Caz", Lounge:"İstirahət" };
  const label = key => az ? local[key] || key : key;
  const vip = room.tables.filter(t => t.vip);
  const standard = room.tables.filter(t => !t.vip);
  const deck = Math.ceil(vip.length / 3);
  const normalY = deck ? 100 * (deck - 1) : -96;
  const placed = vip.map((t,i) => [t,420*((i%3)+1)/(Math.min(3,vip.length-3*Math.floor(i/3))+1),58+100*Math.floor(i/3)]);
  standard.forEach((t,i) => {
    const extra = i - points.length/2;
    const x = extra < 0 ? points[2*i] : 76+134*(extra%3);
    const y = extra < 0 ? points[2*i+1] : Math.max(...points.filter((_,j)=>j%2))+106*(1+Math.floor(extra/3));
    placed.push([t,x,y + (rear==="DJ" || ["Promenade","Skyline windows"].includes(rear) ? (deck ? normalY : 0) : 100*deck)]);
  });
  const bottom = Math.max(...placed.map(p=>p[2])) + 68;
  const cy = (rear==="DJ" ? 284 : deck ? 270 : 212) + (deck ? normalY : 0);
  const fixtureY = 27+deck*100;
  const colours = {Available:"#79ebbd",Reserved:"#ffd173",Occupied:"#fc969f"};
  const status = {Available:tr("Free","Boş"),Reserved:tr("Reserved","Rezerv"),Occupied:tr("Taken","Dolu")};
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns,"svg");
  svg.setAttribute("viewBox","0 0 420 "+(bottom+55));
  svg.setAttribute("role","img");
  svg.setAttribute("aria-label",room.name+" · "+placed.map(([t]) => (t.vip?"VIP ":"")+t.number+", "+t.seats+" "+tr("seats","yer")+", "+status[t.status]).join(". "));
  svg.style.cssText="display:block;width:100%;height:auto;font-family:system-ui,sans-serif;letter-spacing:normal";
  const picking = reply.kind==="table" && typeof window.send==="function";
  if(picking){
    const st=document.createElementNS(ns,"style");
    st.textContent="@keyframes seatPulse{0%{opacity:.9;transform:scale(1)}100%{opacity:0;transform:scale(1.35)}}.seat-pulse{transform-box:fill-box;transform-origin:center;animation:seatPulse 1.6s ease-out infinite}";
    svg.appendChild(st);
  }
  function shape(tag,attrs,text) {
    const el=document.createElementNS(ns,tag);
    for(const [key,value] of Object.entries(attrs)) el.setAttribute(key,value);
    if(text!=null) el.textContent=text;
    svg.appendChild(el);
  }
  function rect(x,y,w,h,r,fill,stroke="none"){
    shape("rect",{x:x-w/2,y:y-h/2,width:w,height:h,rx:r,fill,stroke});
  }
  function write(x,y,value,size=15,fill="#fff"){
    shape("text",{x,y:y+size*.34,"text-anchor":"middle","font-size":size,"font-weight":650,fill},value);
  }
  rect(210,(bottom+55)/2,416,bottom+51,19,"#11141e","#42475c");
  for(let y=22;y<bottom;y+=18) for(let x=21;x<410;x+=18)
    shape("circle",{cx:x,cy:y,r:1,fill:"#282c3c"});
  rect(210,fixtureY,178,28,8,accent);
  write(210,fixtureY,label(rear),15,"#151421");
  if(rear==="DJ"){
    for(const x of [147,273]) {
      shape("circle",{cx:x,cy:fixtureY,r:10,fill:"#191726"});
      shape("circle",{cx:x,cy:fixtureY,r:3,fill:accent});
    }
  }
  const round = ["Orbit Club","Icheri Wine Bar","Amber Rooftop","Boulevard Social"].includes(room.name);
  rect(210,cy,138,round?138:88,round?69:14,"#202232",accent);
  if(round) rect(210,cy,124,124,62,"none","#51556d");
  for(let i=-3;i<=3;i++) rect(210+i*8,cy-12,4,8+14*Math.abs(Math.cos(i*1.2)),2,accent);
  write(210,cy+14,label(centre),15,accent);
  for(const [t,x,y] of placed){
    const colour=colours[t.status] || "#ccc";
    for(let i=0;i<t.seats;i++){
      const a=2*Math.PI*i/t.seats;
      shape("circle",{cx:x+42*Math.cos(a),cy:y+42*Math.sin(a),r:4.3,fill:colour});
    }
    rect(x,y,70,64,t.vip?12:32,"#151925",colour);
    write(x,y-17,(t.vip?"VIP ":"")+t.number,t.vip?14:17,t.vip?accent:"#fff");
    write(x,y+1,t.seats+" "+tr("seats","yer"),13);
    write(x,y+17,status[t.status] || t.status,12,colour);
    if(picking && t.status==="Available"){
      shape("rect",{x:x-35,y:y-32,width:70,height:64,rx:t.vip?12:32,fill:"none",stroke:colour,"stroke-width":2,class:"seat-pulse"});
      const hit=document.createElementNS(ns,"rect");
      for(const [k,v] of Object.entries({x:x-48,y:y-48,width:96,height:96,rx:20,fill:"transparent",style:"cursor:pointer"})) hit.setAttribute(k,v);
      const tip=document.createElementNS(ns,"title"); tip.textContent=tr("Book table ","Masa seç ")+t.number; hit.append(tip);
      hit.dataset.table=t.number;
      svg.appendChild(hit);
    }
  }
  rect(75,bottom+18,114,30,7,"#303447");
  write(75,bottom+18,room.category==="Restaurant"?tr("Service","Servis"):"Bar");
  write(290,bottom+18,"↑  "+tr("Entrance","Giriş"),16,accent);
  const fig=document.createElement("figure");
  fig.style.cssText="margin:14px 0 8px;width:min(390px,68vw);max-width:100%;white-space:normal";
  const caption=document.createElement("figcaption");
  caption.textContent=room.name+" · "+tr("Illustrative seating plan","Nümunəvi masa planı");
  caption.style.cssText="font:600 13px system-ui;color:"+accent+";margin-bottom:7px";
  const zoom=document.createElement("button");
  zoom.type="button";
  zoom.style.cssText="display:block;width:100%;background:none;border:0;padding:0;cursor:zoom-in";
  zoom.setAttribute("aria-label",tr("Enlarge seating plan","Planı böyüt"));
  zoom.append(svg);
  zoom.onclick=()=>{
    const dialog=document.createElement("dialog");
    dialog.style.cssText="background:#11141e;color:white;border:1px solid #50566a;border-radius:18px;width:min(520px,94vw);max-height:92vh;overflow:auto;padding:12px";
    const close=document.createElement("button");
    close.type="button";
    close.textContent=tr("Close","Bağla")+" ×";
    close.style.cssText="float:right;padding:7px 12px;border-radius:16px;cursor:pointer";
    close.onclick=()=>dialog.close();
    dialog.append(close,document.createTextNode(room.name),svg.cloneNode(true));
    dialog.onclose=()=>dialog.remove();
    document.body.append(dialog);
    dialog.showModal();
  };
  const legend=document.createElement("div");
  legend.style.cssText="display:flex;gap:14px;flex-wrap:wrap;margin-top:8px;font:600 12px system-ui;color:#c9cbd6";
  for(const key of ["Available","Reserved","Occupied"]){
    const item=document.createElement("span");
    item.innerHTML='<i style="display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;background:'+colours[key]+'"></i>'+status[key];
    legend.append(item);
  }
  if(picking){
    const hint=document.createElement("span");
    hint.textContent="👆 "+tr("Tap a green table to pick it","Seçmək üçün yaşıl masaya toxun");
    hint.style.color=colours.Available;
    legend.append(hint);
  }
  // tapping a free table answers "which table?" for you (the zoom only opens elsewhere)
  zoom.addEventListener("click",ev=>{
    const n=ev.target?.dataset?.table;
    if(!n) return;
    ev.stopImmediatePropagation(); ev.preventDefault();
    window.send(String(n));
  },true);
  fig.append(caption,zoom,legend);
  box.append(fig);
  return fig;
};
