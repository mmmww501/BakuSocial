// Butler reactions (no new drawings): the butler figure reacts to what just happened.
//  booked / paid      -> disco lights + confetti around him
//  drinks added       -> leans in and points at you 👉
//  cancelled          -> turns away, arms crossed 🙅
(function () {
  const css = `
  .pose-badge{position:absolute;font-size:34px;pointer-events:none;animation:poseBadge 1.8s ease forwards;z-index:3}
  @keyframes poseBadge{0%{opacity:0;transform:scale(.4)}20%{opacity:1;transform:scale(1.15)}80%{opacity:1;transform:scale(1)}100%{opacity:0;transform:scale(.9)}}
  .butler-figure.pose-point{animation:posePoint 1.4s ease}
  @keyframes posePoint{0%,100%{transform:none}30%,70%{transform:translateY(-6px) scale(1.06) rotate(-3deg)}}
  .butler-figure.pose-cross{animation:poseCross 1.6s ease}
  @keyframes poseCross{0%,100%{transform:none;filter:none}25%{transform:translateX(-6px) rotate(-2deg)}50%{transform:translateX(6px) rotate(2deg);filter:grayscale(1) brightness(.7)}75%{transform:translateX(-3px)}}
  .butler-figure.pose-party{animation:poseParty 2.4s ease}
  @keyframes poseParty{0%,100%{transform:none}15%,45%,75%{transform:translateY(-10px) rotate(2deg)}30%,60%,90%{transform:translateY(0) rotate(-2deg)}}
  .disco{position:absolute;inset:-30px -60px;pointer-events:none;border-radius:50%;z-index:0;
    background:conic-gradient(from 0deg,#ff4fd855,#4fd8ff55,#ffe14f55,#7cff4f55,#ff4fd855);filter:blur(28px);animation:disco 2.6s linear forwards}
  @keyframes disco{0%{opacity:0;transform:rotate(0)}15%{opacity:1}85%{opacity:1}100%{opacity:0;transform:rotate(540deg)}}
  .confetti{position:absolute;width:8px;height:12px;top:30%;pointer-events:none;z-index:4;border-radius:2px;animation:confetti 2.2s ease-out forwards}
  @keyframes confetti{0%{opacity:1;transform:translate(0,0) rotate(0)}100%{opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r))}}`;
  const style = document.createElement("style");
  style.textContent = css;
  document.head.append(style);

  function stage() {
    const fig = document.querySelector(".butler-figure");
    if (!fig) return null;
    const wrap = fig.parentElement;
    if (getComputedStyle(wrap).position === "static") wrap.style.position = "relative";
    return { fig, wrap };
  }
  function replay(fig, cls) {
    fig.classList.remove("pose-point", "pose-cross", "pose-party");
    void fig.offsetWidth;            // restart the animation
    fig.classList.add(cls);
    setTimeout(() => fig.classList.remove(cls), 2600);
  }
  function badge(wrap, fig, emoji) {
    const b = document.createElement("span");
    b.className = "pose-badge";
    b.textContent = emoji;
    b.style.left = (fig.offsetLeft + fig.offsetWidth * 0.78) + "px";
    b.style.top = (fig.offsetTop + fig.offsetHeight * 0.25) + "px";
    wrap.append(b);
    setTimeout(() => b.remove(), 1900);
  }
  function party(wrap, fig) {
    const d = document.createElement("div");
    d.className = "disco";
    d.style.left = fig.offsetLeft + "px"; d.style.top = fig.offsetTop + "px";
    d.style.width = fig.offsetWidth + "px"; d.style.height = fig.offsetHeight + "px";
    d.style.inset = "auto";
    wrap.insertBefore(d, wrap.firstChild);
    setTimeout(() => d.remove(), 2700);
    const colours = ["#ff4fd8", "#4fd8ff", "#ffe14f", "#7cff4f", "#ffffff"];
    for (let i = 0; i < 36; i++) {
      const c = document.createElement("i");
      c.className = "confetti";
      c.style.left = (fig.offsetLeft + fig.offsetWidth / 2) + "px";
      c.style.top = (fig.offsetTop + fig.offsetHeight * 0.3) + "px";
      c.style.background = colours[i % colours.length];
      c.style.setProperty("--dx", (Math.random() * 360 - 180) + "px");
      c.style.setProperty("--dy", (Math.random() * 220 - 60) + "px");
      c.style.setProperty("--r", (Math.random() * 720 - 360) + "deg");
      c.style.animationDelay = (Math.random() * 0.25) + "s";
      wrap.append(c);
      setTimeout(() => c.remove(), 2600);
    }
  }

  window.butlerPose = function (reply) {
    try {
      const s = stage();
      if (!s || !reply) return;
      const text = reply.text || "";
      if (reply.kind === "reserved" || reply.kind === "paid") {
        replay(s.fig, "pose-party"); party(s.wrap, s.fig); badge(s.wrap, s.fig, "🎉");
      } else if (reply.kind === "cancelled" || /^\s*(❌|🗑|😢|💔)/.test(text) && /cancel/i.test(text)) {
        replay(s.fig, "pose-cross"); badge(s.wrap, s.fig, "🙅");
      } else if (text.includes("➕") || (reply.kind === "summary" && /🍾|🍽/.test(text))) {
        replay(s.fig, "pose-point"); badge(s.wrap, s.fig, "👉");
      }
    } catch (e) { /* a reaction must never break the chat */ }
  };
})();
