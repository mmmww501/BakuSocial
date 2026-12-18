// Baku Social website - talks to the same backend as the Telegram bot.
// Chat uses FastAPI by default. Optional ?chat=n8n goes through n8n (webhook "baku-web") -> FastAPI /bot/reply -> PostgreSQL.
// The venue grid, busiest strip, events and ads read the FastAPI directly.

const API = window.location.origin;                       // FastAPI serves this page
const useN8n = new URLSearchParams(location.search).get("chat") === "n8n";
const N8N = "http://localhost:5678/webhook/baku-web";     // n8n webhook for the chat

// One "chat" per browser, like one Telegram chat per person
let sessionId = null;
try { sessionId = localStorage.getItem("bakuSession"); } catch (e) {}
if (!sessionId) {
  sessionId = "web-" + Math.random().toString(36).slice(2, 10);
  try { localStorage.setItem("bakuSession", sessionId); } catch (e) {}
}

// A normal link resets the view without erasing the guest session or chat route.
document.querySelector(".brand").href = "./" + location.search;
const log = document.getElementById("log");
const via = document.getElementById("via");

// ---------- chat ----------

function escapeHtml(text) {
  return text.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

function format(text) {
  // keep line breaks (CSS pre-wrap), show `code` and links
  return escapeHtml(text || "")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/(https?:\/\/[^\s]+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');
}

function bubble(who, html) {
  const div = document.createElement("div");
  div.className = "msg " + who;
  div.innerHTML = (who === "butler" ? '<span class="who">Your butler</span>' : "") + html;
  log.appendChild(div);
  return div;
}

function addButtons(box, list, cls) {
  const row = document.createElement("div");
  row.className = "buttons" + (cls ? " " + cls : "");
  for (const b of list) {
    if (!b || !b.text) continue;
    if (b.url) {
      const a = document.createElement("a");
      a.href = b.url; a.target = "_blank"; a.rel = "noopener"; a.textContent = b.text;
      row.appendChild(a);
    } else if (b.data) {
      const btn = document.createElement("button");
      btn.textContent = b.text;
      btn.onclick = () => send(b.data, true, b.text);
      row.appendChild(btn);
    }
  }
  if (row.children.length) box.appendChild(row);
}

// ---------- the butler's personality: a hype-man line before the real answer ----------

const pick = list => list[Math.floor(Math.random() * list.length)];

// Two personalities, same idea: an old-school English butler with slang,
// and his Azerbaijani version with Baku slang (written in Azerbaijani, not translated). No swearing.
const LINES = {
  en: {
    venue: [v => `Certainly, sir. ${v}, an exquisite choice. I must dap you up for this pick, my good man.`,
            v => `${v}? Splendid. Sir is cooking tonight, as the young people say.`,
            v => `Very good, sir. ${v} it is. Bussin', I'm reliably informed.`],
    busy: ["I'm told it's absolutely popping off in there, sir.", "Rather packed this evening. The vibes, as they say, are immaculate."],
    quiet: ["A rather quiet crowd at present, sir. Low-key, if you will.", "Calm in there just now. Perfect for a civilised chat, no cap."],
    mid: ["A respectable crowd is gathering, sir.", "The room is warming up nicely, if I may say."],
    cta: "Shall I secure a table for sir? Tap 📅 to book. Always at your service.",
    table: ["Which table would you like, sir? The available ones are listed below.", "A table of sir's choosing. Might I suggest something with rizz?"],
    bottles: ["An excellent table. Shall I have the bottles waiting, sir? It would be rather fire.", "Shall I arrange refreshments on arrival, sir? Say the word and it's done, no cap."],
    summary: ["The bill, sir. Rather hefty, but sir only lives once. A simple yes and it's yours."],
    reserved: ["Table booked, sir. Absolutely no worries, my friend. I've secured you a perfectly splendid table with a view of the DJ. Do pay promptly, lest some scoundrel snakes it.",
               "Consider it done, sir. A marvellous table, held just for you. At your service, always.",
               "Reserved, my friend. Not a single worry tonight; I've got you. Lock it in before it's gone."],
    paid: ["Payment received, sir. Do dress sharply; sir is going to absolutely slay. I remain at your service all night.",
           "All settled, my friend. Tonight shall be legendary. Anything else, I'm right here. Respectfully."],
    cancelled: ["A pity, sir. Another night, perhaps. It is what it is.", "Cancelled, sir. No worries, we move."],
    search: ["I have taken the liberty of finding where it's lit, sir:", "The finest establishments, sir, ranked by how hard they go:"],
    plan: ["I have planned sir's entire evening. Dinner, drinks, then the club. You're welcome, bro."],
    compare: ["Allow me to break it down for sir:"],
    events: ["The social calendar, sir. Several functions are, I believe, going to be lit:"],
    notfound: ["My apologies, sir, that went straight over my head. A venue name, perhaps, or 'busiest'?"],
    welcome: ["Good evening, sir. Your butler, at your service day and night. Where are we sliding tonight?"],
    taste_question: ["Tell me your music, sir, and I shall find you the spot. Trust the process."],
    secrets: ["Ah, the hidden bars. Discretion is everything, sir. There's a door, if you know where to knock."],
    taste: ["Ah, a man of taste. I've curated these personally, sir. My pick is top of the list, no cap.",
            "Say less, sir. Here's where they're playing your sound tonight:"],
    greeting: "Good evening, sir. Where shall we go tonight?",
    hello: "Good evening, sir. I can tell you how busy any establishment in Baku is right now, who's there, and secure you a table. Lowkey, I know everything.",
    voiceTest: "Hi! Where would you like to go tonight?"
  },
  az: {
    venue: [v => `Baş üstə, cənab. ${v} — əla seçimdir. Bu seçimə görə əlinizi sıxmalıyam, qağa.`,
            v => `${v}? Möhtəşəm. Cənab bu gecə zor gedir, gənclərin dediyi kimi.`,
            v => `Çox gözəl, cənab. ${v} olsun. Deyirlər, oralar bombadır.`],
    busy: ["Deyilənə görə içəridə dəhşət qələbəlikdir, cənab.", "Bu axşam yer çox doludur. Atmosfer, necə deyərlər, bombadır."],
    quiet: ["Hələlik sakitdir, cənab. Rahat söhbət üçün ideal yerdir.", "İndi bir az sakitdir. Yaxşı masa tapmaq asandır, qağa."],
    mid: ["Hörmətli bir kütlə yığışır, cənab.", "Məkan yavaş-yavaş qızışır, icazənizlə deyim."],
    cta: "Cənab üçün masa ayırımmı? Sifariş üçün 📅 düyməsinə toxunun. Həmişə xidmətinizdəyəm.",
    table: ["Masanızı seçin, cənab. Deyirlər, VIP masalarda ən gözəllər toplaşır.", "Masanı cənab özü seçsin. Bir az şıq bir şey təklif edə bilərəmmi?"],
    bottles: ["Əla masadır. Butulkalar sizi gözləsin, cənab? Bomba olar.", "Gəlişinizə içki və yemək hazırlayımmı, cənab? Bir söz deyin, hazırdır."],
    summary: ["Hesab budur, cənab. Bir az ağırdır, amma bir dəfə yaşayırıq. \"Bəli\" deyin, masa sizindir."],
    reserved: ["Masa sifariş olundu, cənab. Heç narahat olmayın, dostum — DJ-ə baxan möhtəşəm bir masa ayırmışam. Tez ödəyin, yoxsa kimsə qapar.",
               "Hər şey qaydasındadır, cənab. Əla masa, yalnız sizin üçün saxlanılır. Həmişə xidmətinizdəyəm.",
               "Rezerv olundu, dostum. Bu gecə heç bir dərd yoxdur, mən buradayam. Əldən çıxmamış təsdiqləyin."],
    paid: ["Ödəniş alındı, cənab. Şık geyinin, bu gecə hamıdan çox parlayacaqsınız. Bütün gecə xidmətinizdəyəm.",
           "Hər şey hazırdır, dostum. Bu gecə əfsanəvi olacaq. Nə lazım olsa, buradayam. Hörmətlə."],
    cancelled: ["Heyf, cənab. Bəlkə başqa gecə. Olur belə şeylər.", "Ləğv olundu, cənab. Dərd etməyin, davam edirik."],
    search: ["İcazənizlə, ən qızğın yerləri tapdım, cənab:", "Ən yaxşı məkanlar, cənab — nə qədər bomba olduqlarına görə:"],
    plan: ["Cənabın bütün axşamını planlaşdırdım. Şam yeməyi, içki, sonra klub. Buyur, qağa."],
    compare: ["İcazə verin, cənab üçün hamısını izah edim:"],
    events: ["Sosial təqvim, cənab. İnanıram ki, bəzi tədbirlər bomba olacaq:"],
    notfound: ["Bağışlayın, cənab, bunu başa düşmədim. Bəlkə məkanın adını yazasınız?"],
    welcome: ["Axşamınız xeyir, cənab. Butleriniz gecə-gündüz xidmətinizdədir. Bu gecə hara gedirik?"],
    taste_question: ["Musiqi zövqünüzü deyin, cənab, sizə ən doğru yeri tapım. Mənə güvənin."],
    secrets: ["Ah, gizli barlar. Burada sirr saxlamaq hər şeydir, cənab. Bir qapı var — harada döyəcəyini bilsəniz."],
    taste: ["Zövqünüz əladır, cənab. Bu yerləri şəxsən seçmişəm — ən yaxşısı ən yuxarıdadır.",
            "Söz yox, cənab. Bu gecə sizin musiqinizi buralarda çalırlar:"],
    greeting: "Axşamınız xeyir, cənab. Bu gecə hara gedək?",
    hello: "Axşamınız xeyir, cənab. Bakıda istənilən məkanın indi nə qədər dolu olduğunu, kimlərin orada olduğunu deyə və sizə masa ayıra bilərəm. Açığı, hər şeyi bilirəm.",
    voiceTest: "Salam! Bu axşam hara getmək istəyirsiniz?"
  }
};
const UI = {
  en: { navButler: "Butler", navBusiest: "Busiest", navTonight: "Tonight", navVenues: "Venues",
        qHome: "🏠 Home", qVenues: "🏙 Venues", qEvents: "🎉 Events", qBookings: "📋 My bookings",
        qLively: "✨ Something lively", qPlan: "🌙 Plan my night",
        placeholder: "Tell your butler what you'd like… e.g. book velvet bar 4",
        hint: "Ask me anything about Baku tonight · how busy · who's there · book a table",
        busiest: "Busiest right now", tonight: "Tonight", allVenues: "All venues", live: "live · demo data · updates every 30 s",
        fAll: "All", fClubs: "Clubs", fBars: "Bars", fLounges: "Lounges", fRestaurants: "Restaurants",
        footer: "Baku Social · class project · all statistics are demo data · no real payments",
        details: "Details", book: "Book", freeTable: n => n + " free table" + (n === 1 ? "" : "s"),
        status: { "Quiet": "Quiet", "Moderate": "Moderate", "Busy": "Busy", "Almost full": "Almost full" },
        cats: { Club: "Club", Bar: "Bar", Lounge: "Lounge", Restaurant: "Restaurant" },
        voiceOn: "🔊 Voice on", voiceOff: "🔇 Voice off",
        viaN8n: "Answered through n8n → FastAPI → PostgreSQL", viaApi: "Answered directly by Baku Social",
        offline: "My apologies, sir - I can't reach the server right now. Is PyCharm running?",
        noKey: "ℹ️ Replies stay in English until the Groq key is added - but your butler speaks Azerbaijani.",
        genresQ: "What are you into tonight, sir?",
        azNoVoice: "ℹ️ This browser has no Azerbaijani voice, so the butler will write instead of speak. Open the site in Microsoft Edge to hear him (voice: Banu)." },
  az: { navButler: "Butler", navBusiest: "Ən qələbəlik", navTonight: "Bu gecə", navVenues: "Məkanlar",
        qHome: "🏠 Ana səhifə", qVenues: "🏙 Məkanlar", qEvents: "🎉 Tədbirlər", qBookings: "📋 Sifarişlərim",
        qLively: "✨ Canlı bir yer", qPlan: "🌙 Gecəmi planla",
        placeholder: "Butlerə nə istədiyinizi yazın… məs. book velvet bar 4",
        hint: "Bu gecə Bakı haqqında hər şeyi soruşun · nə qədər doludur · kimlər var · masa sifariş et",
        busiest: "Hazırda ən qələbəlik", tonight: "Bu gecə", allVenues: "Bütün məkanlar", live: "canlı · demo məlumat · hər 30 saniyədən bir yenilənir",
        fAll: "Hamısı", fClubs: "Klublar", fBars: "Barlar", fLounges: "Lounge-lar", fRestaurants: "Restoranlar",
        footer: "Baku Social · sinif layihəsi · bütün statistika demo məlumatdır · real ödəniş yoxdur",
        details: "Ətraflı", book: "Sifariş et", freeTable: n => n + " boş masa",
        status: { "Quiet": "Sakit", "Moderate": "Orta", "Busy": "Qələbəlik", "Almost full": "Demək olar ki, dolu" },
        cats: { Club: "Klub", Bar: "Bar", Lounge: "Lounge", Restaurant: "Restoran" },
        voiceOn: "🔊 Səs açıq", voiceOff: "🔇 Səs bağlı",
        viaN8n: "Cavab n8n → FastAPI → PostgreSQL vasitəsilə gəldi", viaApi: "Cavab birbaşa Baku Social-dan gəldi",
        offline: "Bağışlayın, cənab - hazırda serverə qoşula bilmirəm. PyCharm işləyir?",
        noKey: "ℹ️ Groq açarı əlavə olunana qədər cavablar ingiliscə qalır - amma butleriniz azərbaycanca danışır.",
        genresQ: "Bu gecə nə dinləmək istəyirsiniz, cənab?",
        azNoVoice: "ℹ️ Bu brauzerdə azərbaycanca səs yoxdur, ona görə butler yazacaq, danışmayacaq. Onu eşitmək üçün saytı Microsoft Edge-də açın (səs: Banu)." }
};
const U = () => UI[lang] || UI.en;

function applyUI() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-t]").forEach(el => { const v = U()[el.dataset.t]; if (typeof v === "string") el.textContent = v; });
  document.querySelectorAll("[data-tp]").forEach(el => el.placeholder = U()[el.dataset.tp]);
  document.querySelector(".greeting").textContent = L().greeting;
  document.querySelectorAll("#langs button").forEach(b => b.classList.toggle("on", b.dataset.lang === lang));
  if (window.speechSynthesis && typeof showVoiceButton === "function") { try { showVoiceButton(); } catch (e) {} }
  if (venues.length) renderGrid();
}

let lang = "en";
try { lang = localStorage.getItem("bakuLang") || "en"; } catch (e) {}
const L = () => LINES[lang] || LINES.en;

function butlerLine(userText, reply) {
  const kind = reply.kind;
  const lines = L();
  if (kind === "venue" && reply.venue) {
    const s = reply.venue_status || "";
    const vibe = /Almost full|Busy/.test(s) ? pick(lines.busy) : /Quiet/.test(s) ? pick(lines.quiet) : pick(lines.mid);
    return pick(lines.venue)(reply.venue) + " " + vibe + "\n" + lines.cta;
  }
  if (kind && lines[kind]) return pick(lines[kind]);
  return null;
}

function showReply(reply, userText = "") {
  const line = butlerLine(userText, reply);
  const box = bubble("butler", (line ? '<b class="hype">' + format(line) + "</b>\n\n" : "") + format(reply.text));
  window.drawSeating?.(box, reply);
  window.butlerPose?.(reply);
  const firstLine = (reply.text || "").split("\n").find(l => l.trim()) || "";
  say((line ? line + " " : "") + (line && reply.found ? "" : firstLine));

  if (reply.found && reply.buttons) {                 // venue card: the same 4 buttons as Telegram
    const b = reply.buttons;
    addButtons(box, [
      { text: b.b1_text, data: b.b1_data }, { text: b.url_text, url: b.url },
      { text: b.b3_text, data: b.b3_data }, { text: b.b4_text, data: b.b4_data }
    ]);
    const apps = reply.app_links;
    if (apps) addButtons(box, [{ text: apps.ios_text, url: apps.ios_url }, { text: apps.android_text, url: apps.android_url }]);
  }
  if (reply.two_buttons) {                            // pay / split
    const t = reply.two_buttons;
    addButtons(box, [{ text: t.b1_text, data: t.b1_data }, { text: t.b2_text, data: t.b2_data }]);
  }
  if (reply.link) addButtons(box, [{ text: reply.link.text, url: reply.link.url }]);
  if (reply.kind === "secrets") {                       // the only way into the secret site
    const a = document.createElement("a");
    a.href = "secret.html"; a.textContent = "🕯 Find the hidden door";
    const row = document.createElement("div"); row.className = "buttons"; row.appendChild(a); box.appendChild(row);
  }

  if (reply.found && reply.ad) {                      // picture ad after a venue card
    const ad = bubble("butler", '<img class="adpic" src="' + API + reply.ad.image_path + '" alt="">' + format(reply.ad.caption));
    addButtons(ad, [{ text: reply.ad.button_text || "✨ See offer", data: reply.ad.button_data }]);
  }
  if (reply.rating) {                                 // 😡1 .. 🤩5
    const r = bubble("butler", format(reply.rating.question || "Tap to rate:"));
    addButtons(r, reply.rating.labels.map((label, i) => ({ text: label, data: reply.rating.data[i] })), "rate");
  }
}

async function ask(url, body) {
  const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error(res.status);
  const data = await res.json();
  return Array.isArray(data) ? data[0] : data;       // n8n can wrap the answer in a list
}

// The page starts with just the butler; the rest appears as you talk to him
function wake() {
  if (document.body.classList.contains("intro")) {
    document.body.classList.remove("intro");
    document.querySelector("footer").classList.add("shown");
  }
}
function reveal(id) {
  const el = document.getElementById(id);
  if (el && !el.classList.contains("shown")) el.classList.add("shown");
}
function revealFor(text) {
  const t = text.toLowerCase();
  if (/busy|busiest|lively|popular|packed|quiet|compare|best time|plan/.test(t)) reveal("busiest");
  if (/event|party|parties|tonight|tomorrow|offer|deal/.test(t)) reveal("tonight");
  if (/venue|club|bar|lounge|restaurant|book|places|all/.test(t)) reveal("venues");
}

async function send(text, isButton = false, label = null) {
  text = (text || "").trim();
  if (!text) return;
  wake();
  revealFor(text);
  if (window.__askedLanguage) {
    speechLang = { "1": "en-US", "2": "az-AZ", "3": "ru-RU" }[text] || speechLang;
    window.__askedLanguage = false;
  }
  if (/^\/?language$/i.test(text)) window.__askedLanguage = true;
  const question = bubble("you", format(label || text));
  const typing = bubble("butler", '<span class="typing"><span></span><span></span><span></span></span>');
  // Move just the chat pane. Keep the question and first line of the reply together.
  const revealExchange = () => {
    const top = question.getBoundingClientRect().top - log.getBoundingClientRect().top;
    log.scrollTo({top: log.scrollTop + top - 4,
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth"});
  };
  const slowReply = setTimeout(revealExchange, 450);
  const body = { text, telegram_id: sessionId, name: "Website guest", button: isButton };
  try {
    // Never retry an ambiguous failure on a second route. It could book twice.
    const reply = await ask(useN8n ? N8N : API + "/bot/reply", body);
    via.textContent = useN8n ? U().viaN8n : U().viaApi;
    clearTimeout(slowReply);
    if (reply.language === "az" && lang !== "az") setLang("az");   // typed /language -> 2 in the chat
    const follow = typing === log.lastElementChild;
    typing.remove();
    showReply(reply, text);
    if (follow) revealExchange();
  } catch (e) {
    clearTimeout(slowReply);
    revealExchange();
    typing.innerHTML = '<span class="who">Your butler</span>' + U().offline;
  }
  loadVenues();                                       // a booking changes the tables
}

document.getElementById("ask").addEventListener("submit", e => {
  e.preventDefault();
  const input = document.getElementById("msg");
  send(input.value);
  input.value = "";
});
document.querySelectorAll(".quick button, .genres button").forEach(b => b.onclick = () => send(b.dataset.say, false, b.textContent));

// ---------- live venue grid, busiest strip ----------

let venues = [];
let category = "";

function colour(status) {
  return { "Quiet": "var(--quiet)", "Moderate": "var(--moderate)", "Busy": "var(--busy)", "Almost full": "var(--full)" }[status] || "#555";
}

function renderGrid() {
  const grid = document.getElementById("grid");
  grid.innerHTML = "";
  for (const v of venues.filter(v => !category || v.category === category)) {
    const free = v.tables.filter(t => t.status === "Available").length;
    const card = document.createElement("div");
    card.className = "card";
    card.innerHTML = `
      <div class="head"><span class="name">${escapeHtml(v.name)}</span><span class="cat">${U().cats[v.category] || v.category}</span></div>
      <div class="cat">${escapeHtml(v.location)}</div>
      <div class="bar"><i style="width:${Math.min(v.occupancy, 100)}%;background:${colour(v.status)}"></i></div>
      <div class="row"><span><span class="dot" style="background:${colour(v.status)}"></span>${U().status[v.status] || v.status} · ${v.occupancy}%</span><span>${U().freeTable(free)}</span></div>
      <div class="row"><span>👩 ${v.female_ratio}% · 👨 ${v.male_ratio}%</span><span>${Math.round(v.table_price)} AZN</span></div>
      <div class="actions"><button data-say="${escapeHtml(v.name)}">${U().details}</button><button data-say="book ${escapeHtml(v.name.toLowerCase())}">${U().book}</button></div>`;
    card.querySelectorAll("button").forEach(b => b.onclick = () => { send(b.dataset.say); location.hash = "#chat"; });
    grid.appendChild(card);
  }

  const strip = document.getElementById("strip");
  strip.innerHTML = "";
  [...venues].sort((a, b) => b.occupancy - a.occupancy).slice(0, 5).forEach((v, i) => {
    const pill = document.createElement("div");
    pill.className = "pill";
    pill.innerHTML = `<div class="rank">#${i + 1} · ${U().cats[v.category] || v.category}</div><div class="name">${escapeHtml(v.name)}</div>
      <div class="pct" style="color:${colour(v.status)}">${v.occupancy}%</div><div class="cat">👩 ${v.female_ratio}% · 👨 ${v.male_ratio}%</div>`;
    pill.onclick = () => { send(v.name); location.hash = "#chat"; };
    strip.appendChild(pill);
  });
}

async function loadVenues() {
  try {
    venues = await (await fetch(API + "/venues")).json();
    renderGrid();
  } catch (e) { /* keep the last numbers */ }
}

document.querySelectorAll("#filters button").forEach(b => b.onclick = () => {
  document.querySelectorAll("#filters button").forEach(x => x.classList.remove("on"));
  b.classList.add("on");
  category = b.dataset.cat;
  renderGrid();
});

// ---------- events and Tonight Baku pictures ----------

async function loadEvents() {
  try {
    const events = await (await fetch(API + "/events")).json();
    const list = document.getElementById("events");
    list.innerHTML = "";
    for (const e of events.slice(0, 6)) {
      const li = document.createElement("li");
      li.innerHTML = `<b>${escapeHtml(e.name)}</b> · ${escapeHtml(e.venue)}<span>${e.date} ${e.time || ""} · ${escapeHtml(e.music || "")} · ${escapeHtml(e.dress_code || "")}</span>`;
      li.onclick = () => { send(e.name); location.hash = "#chat"; };
      list.appendChild(li);
    }
  } catch (e) {}
}

let offers = [], adIndex = 0;
async function loadOffers() {
  try {
    offers = (await (await fetch(API + "/offers")).json()).filter(o => o.has_picture);
    rotateAd();
    setInterval(rotateAd, 8000);
  } catch (e) {}
}
function rotateAd() {
  if (!offers.length) return;
  const o = offers[adIndex++ % offers.length];
  document.getElementById("adImg").src = API + "/ads/" + o.id + ".png";
  document.getElementById("adText").textContent = "📢 Tonight Baku · " + o.venue + " — " + o.campaign + ": " + o.offer;
  document.getElementById("ad").onclick = () => { send("offer " + o.id); location.hash = "#chat"; };
}

// ---------- dictation (free, built into Chrome and Safari - no account needed) ----------

const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
const mic = document.getElementById("mic");
let speechLang = "en-US";   // changes with /language: 1 English, 2 Azerbaijani, 3 Russian
if (!Speech) {
  mic.hidden = true;        // e.g. Firefox: no built-in speech recognition
} else {
  const rec = new Speech();
  rec.interimResults = true;
  rec.onresult = e => {
    const input = document.getElementById("msg");
    input.value = Array.from(e.results).map(r => r[0].transcript).join("");
    if (e.results[e.results.length - 1].isFinal) { mic.classList.remove("listening"); send(input.value); input.value = ""; }
  };
  rec.onend = () => mic.classList.remove("listening");
  rec.onerror = () => mic.classList.remove("listening");
  mic.onclick = () => {
    if (mic.classList.contains("listening")) { rec.stop(); return; }
    rec.lang = speechLang;
    mic.classList.add("listening");
    rec.start();
  };
}


// ---------- the butler speaks (free, built into the browser: voices come from the Mac) ----------

const synth = window.speechSynthesis;
const voiceOn = document.getElementById("voiceOn");
const voicePick = document.getElementById("voicePick");
let speaking = true;
try { speaking = localStorage.getItem("bakuVoice") !== "off"; } catch (e) {}

// Butler-ish voices first: British men, then other natural English voices, then accents
// Microsoft Edge has free, very clear "Natural" voices (Ryan = British man); Macs have Daniel
// Edge's free "Natural" voices first (British men suit the butler), then the Mac's own voices
const PREFERRED = ["Microsoft George", "Microsoft Ryan Online", "Microsoft Thomas Online", "Microsoft Andrew",
                   "Microsoft Guy Online", "Daniel",
                   "Google UK English Male", "Arthur", "Oliver", "Aaron", "Rishi", "Tessa",
                   "Moira", "Karen", "Google US English", "Samantha", "Alex"];

// Azerbaijani: Edge's Babek (male) or Banu (female) are clear and natural; Turkish only as a last resort
// Azerbaijani: Microsoft Banu (Edge, free, no sign-in) first, then any other real Azerbaijani voice.
// Never a Turkish or English voice reading Azerbaijani - better silent than wrong.
function azerbaijaniVoice(voices) {
  return voices.find(x => /Banu/i.test(x.name))
      || voices.find(x => /Babek/i.test(x.name))
      || voices.find(x => x.lang.startsWith("az") && /Natural|Online/i.test(x.name))
      || voices.find(x => x.lang.startsWith("az"))
      || null;
}
let toldNoAzVoice = false;

function voiceKey() {
  return lang === "az" ? "bakuVoiceNameAZ" : "bakuVoiceName";
}

function loadVoices() {
  if (!synth) return;
  const voices = synth.getVoices();
  if (!voices.length) return;
  let saved = null;
  try { saved = localStorage.getItem(voiceKey()); } catch (e) {}
  const english = voices.filter(v => v.lang.startsWith("en"));
  const others = voices.filter(v => !v.lang.startsWith("en"));   // "another language's voice speaking English"
  voicePick.innerHTML = "";
  const add = (v, label) => { const o = document.createElement("option"); o.value = v.name; o.textContent = label; voicePick.appendChild(o); };
  const ranked = [...english].sort((a, b) => {
    const ia = PREFERRED.findIndex(p => a.name.startsWith(p)), ib = PREFERRED.findIndex(p => b.name.startsWith(p));
    return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib);
  });
  ranked.forEach(v => add(v, v.name.replace(/^Microsoft /, "").replace(/ Online \(Natural\).*/, " (natural)") + " · " + v.lang + (/premium|enhanced|natural/i.test(v.name) ? " ★" : "")));
  if (others.length) {
    const sep = document.createElement("option"); sep.disabled = true; sep.textContent = "── accents (other languages) ──";
    voicePick.appendChild(sep);
    others.forEach(v => add(v, v.name + " · " + v.lang));
  }
  const preferred = lang === "az" ? azerbaijaniVoice(voices) : ranked[0];
  voicePick.value = saved && voices.some(v => v.name === saved) ? saved : (preferred || voices[0]).name;
}

let speechTimer;
let currentSpeech;
function stopSpeech() {
  clearTimeout(speechTimer);
  currentSpeech = null;
  if (synth && (synth.speaking || synth.pending)) synth.cancel();
}

function say(text) {
  if (!synth || !speaking || !text) return;
  // Emojis are never read out ("yellow circle", "star"...): remove every pictograph, plus the invisible joiners
  const clean = text.replace(/\p{Extended_Pictographic}|[\u{1F1E6}-\u{1F1FF}\u{FE0E}\u{FE0F}\u{200D}\u{20E3}]/gu, "")
                    .replace(/\s+/g, " ").trim();
  if (!clean) return;
  stopSpeech();
  // Let cancellation settle before starting the latest preview.
  speechTimer = setTimeout(() => {
    if (!speaking) return;
    const u = new SpeechSynthesisUtterance(clean);
    let v = synth.getVoices().find(x => x.name === voicePick.value);
    if (lang === "az" && !(v && v.lang.startsWith("az"))) {
      v = azerbaijaniVoice(synth.getVoices());
      if (!v) {                                   // no Azerbaijani voice here: show the text, stay quiet
        if (!toldNoAzVoice) { toldNoAzVoice = true; bubble("butler", format(U().azNoVoice)); }
        return;
      }
    }
    if (v) u.voice = v;
    u.lang = v ? v.lang : (lang === "az" ? "az-AZ" : "en-US");
    u.rate = 1;
    u.pitch = 1;
    currentSpeech = u;
    u.onend = u.onerror = () => { if (currentSpeech === u) currentSpeech = null; };
    synth.speak(u);
  }, 160);
}

function showVoiceButton() {
  voiceOn.textContent = speaking ? U().voiceOn : U().voiceOff;
  voiceOn.classList.toggle("off", !speaking);
}

if (!synth) {
  document.querySelector(".voicebar").hidden = true;
} else {
  loadVoices();
  synth.onvoiceschanged = loadVoices;
  showVoiceButton();
  voiceOn.onclick = () => {
    speaking = !speaking;
    try { localStorage.setItem("bakuVoice", speaking ? "on" : "off"); } catch (e) {}
    if (!speaking) stopSpeech();
    showVoiceButton();
  };
  voicePick.onchange = () => {
    try { localStorage.setItem(voiceKey(), voicePick.value); } catch (e) {}
    say(L().voiceTest);
  };
}

// ---------- start ----------

function setLang(code) {
  if (code === lang) return;
  stopSpeech();
  lang = code;
  loadVoices();
  try { localStorage.setItem("bakuLang", lang); } catch (e) {}
  speechLang = lang === "az" ? "az-AZ" : "en-US";
  applyUI();
}

// Quietly tell the bot too (same as typing /language then 1 or 2), so its answers switch language
async function tellBotLanguage(code) {
  const body = t => ({ text: t, telegram_id: sessionId, name: "Website guest", button: false });
  try {
    await ask(API + "/bot/reply", body("/language"));
    const r = await ask(API + "/bot/reply", body(code === "az" ? "2" : "1"));
    if (code === "az" && r && r.language !== "az") bubble("butler", format(U().noKey));
  } catch (e) {}
}

document.querySelectorAll("#langs button").forEach(b => b.onclick = () => {
  if (b.dataset.lang === lang) return;
  setLang(b.dataset.lang);
  tellBotLanguage(b.dataset.lang);
});
applyUI();
bubble("butler", format(L().hello + "\nTry: lively club with more girls · compare pulse club and orbit club · plan my night for 4"));
loadVenues();
loadEvents();
loadOffers();
setInterval(loadVenues, 30000);
