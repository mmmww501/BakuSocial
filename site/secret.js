// The secret website: knock, solve a riddle, whisper the bar's name, and you're in.
// Uses the same backend as everything else (FastAPI /bot/reply), and the same guest
// as the main site, so a bar unlocked here is unlocked in the butler chat too.

const API = window.location.origin;
let sessionId = null;
try { sessionId = localStorage.getItem("bakuSession"); } catch (e) {}
if (!sessionId) {
  sessionId = "web-" + Math.random().toString(36).slice(2, 10);
  try { localStorage.setItem("bakuSession", sessionId); } catch (e) {}
}

const $ = id => document.getElementById(id);

async function ask(text, button = false) {
  const res = await fetch(API + "/bot/reply", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, telegram_id: sessionId, name: "Website guest", button })
  });
  if (!res.ok) throw new Error(res.status);
  return res.json();
}

// ---------- the door ----------

const tune = $("doorTune");
tune.volume = 0.55;
function soundState(muted) {
  tune.muted = muted;
  $("chime").textContent = muted ? "♪ Sound off" : "♪ Sound on";
  $("chime").setAttribute("aria-pressed", String(!muted));
}
try { soundState(localStorage.getItem("doorMuted") === "yes"); } catch { soundState(false); }
$("chime").onclick = () => {
  soundState(!tune.muted);
  try { localStorage.setItem("doorMuted", tune.muted ? "yes" : "no"); } catch {}
};
let knocked = false;
$("knock").onclick = async () => {
  $("door").classList.remove("shake"); void $("door").offsetWidth; $("door").classList.add("shake");
  if (knocked) return;
  knocked = true;
  if (!tune.muted) tune.play().catch(() => {});
  setTimeout(() => $("slot").classList.add("open"), 500);
  $("whisper").textContent = "Two eyes appear in the slot.";
  $("knock").hidden = true;
  try {
    const reply = await ask("secret bars");
    showClues(reply.text);
  } catch (e) {
    $("whisper").textContent = "Nobody answers. (Is the Baku Social API running?)";
  }
};

function showClues(text) {
  const list = $("clues");
  list.innerHTML = "";
  for (const line of text.split("\n")) {
    const m = line.match(/^\d+\.\s*(🔒|🔓)\s*(.+)$/);
    if (!m) continue;
    const li = document.createElement("li");
    if (m[1] === "🔓") {
      const name = m[2].split(" (")[0];
      li.className = "found";
      li.textContent = "🔓 " + m[2] + " ";
      const enter = document.createElement("button");
      enter.textContent = "Enter";
      enter.style.cssText = "margin-left:8px;background:none;border:1px solid #8a6d3b;color:#c9a25b;border-radius:999px;padding:2px 10px;cursor:pointer";
      enter.onclick = () => whisper(name);
      li.appendChild(enter);
    } else {
      li.textContent = m[2];
    }
    list.appendChild(li);
  }
  $("riddles").hidden = false;
  $("guess").focus();
}

const NOPE = [
  "The slot slams shut. \"Never heard of it.\"",
  "\"Wrong door, friend.\" Try again.",
  "A long silence. Then: \"No.\"",
];
let nopes = 0;

$("guessForm").onsubmit = e => {
  e.preventDefault();
  const guess = $("guess").value.trim();
  if (guess) whisper(guess);
  $("guess").value = "";
};

async function whisper(guess) {
  $("nope").hidden = true;
  let reply;
  try { reply = await ask(guess); } catch (e) { return; }
  const text = reply.text || "";
  if (reply.found && text.includes("🤫")) {
    openDoor(reply);
  } else if (reply.found) {
    $("nope").textContent = "\"" + (reply.venue || "That place") + "? Everyone knows that one. This door is for the hidden ones.\"";
    $("nope").hidden = false;
  } else {
    $("nope").textContent = NOPE[nopes++ % NOPE.length];
    $("nope").hidden = false;
    $("door").classList.remove("shake"); void $("door").offsetWidth; $("door").classList.add("shake");
  }
}

// ---------- inside ----------

function openDoor(reply) {
  $("door").classList.add("open");
  setTimeout(() => {
    $("scene").hidden = true;
    $("inside").hidden = false;
    document.title = reply.venue || "…";
    $("welcome").textContent = "You're in. Welcome to " + (reply.venue || "the bar") + ".";
    $("card").textContent = (reply.text || "").replace(/^🔓 You found a secret bar!\s*/, "");
    window.drawSeating?.($("card"), reply);
    $("ask").focus();
  }, 1100);
}

function addButtons(box, list) {
  const row = document.createElement("div");
  row.className = "row";
  for (const b of list) {
    if (!b || !b.text || !b.data) continue;
    const btn = document.createElement("button");
    btn.textContent = b.text;
    btn.onclick = () => talk(b.data, true, b.text);
    row.appendChild(btn);
  }
  if (row.children.length) box.appendChild(row);
}

async function talk(text, isButton = false, label = null) {
  const you = document.createElement("div");
  you.className = "from-you";
  you.textContent = label || text;
  $("log").appendChild(you);
  let reply;
  try { reply = await ask(text, isButton); } catch (e) { return; }
  const box = document.createElement("div");
  box.className = "from-host";
  box.textContent = reply.text || "";
  window.drawSeating?.(box, reply);
  $("log").appendChild(box);
  if (reply.found && reply.buttons) {
    const b = reply.buttons;
    addButtons(box, [{ text: b.b1_text, data: b.b1_data }, { text: b.b3_text, data: b.b3_data }]);
  }
  if (reply.two_buttons) {
    const t = reply.two_buttons;
    addButtons(box, [{ text: t.b1_text, data: t.b1_data }, { text: t.b2_text, data: t.b2_data }]);
  }
  box.scrollIntoView({ behavior: "smooth", block: "start" });
}

$("askForm").onsubmit = e => {
  e.preventDefault();
  const text = $("ask").value.trim();
  if (text) talk(text);
  $("ask").value = "";
};
