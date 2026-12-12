/* Fin - the friendly assistant robot + confetti. Runs in the PARENT page (installed once). */
(function (win) {
  "use strict";
  var VERSION = "1.1.0";
  if (win.__finbot && win.__finbot.v === VERSION) return;
  if (win.__finbot && win.__finbot.destroy) win.__finbot.destroy();

  var doc = win.document;
  var reduce = win.matchMedia && win.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var timers = [], observers = [], listeners = [];

  /* ------------------------------------------------ styles */
  var css = [
    ".fb-root{position:fixed;right:22px;bottom:18px;z-index:99990;display:flex;flex-direction:column;align-items:flex-end;gap:10px;font-family:'Segoe UI',Inter,system-ui,sans-serif;pointer-events:none}",
    ".fb-root>*{pointer-events:auto}",
    ".fb-bubble{max-width:250px;background:#fff;color:#241E5A;border:1.5px solid #D3CBFA;border-radius:18px 18px 4px 18px;padding:10px 14px;font-size:.92rem;line-height:1.35;font-weight:600;box-shadow:0 12px 30px rgba(102,87,217,.22);opacity:0;transform:translateY(8px) scale(.94);transform-origin:bottom right;transition:opacity .28s,transform .35s cubic-bezier(.2,.9,.3,1.3);pointer-events:none}",
    ".fb-bubble.on{opacity:1;transform:none;pointer-events:auto}",
    ".fb-panel{width:300px;max-width:calc(100vw - 28px);background:rgba(255,255,255,.97);border:1.5px solid #D3CBFA;border-radius:20px;box-shadow:0 20px 50px rgba(102,87,217,.28);overflow:hidden;opacity:0;transform:translateY(10px) scale(.96);transform-origin:bottom right;transition:opacity .25s,transform .3s cubic-bezier(.2,.9,.3,1.2);display:none}",
    ".fb-panel.open{display:block;opacity:1;transform:none}",
    ".fb-ph{display:flex;align-items:center;gap:10px;padding:12px 14px;background:linear-gradient(135deg,#6657D9,#6F8DE8);color:#fff}",
    ".fb-ph b{font-size:1rem}.fb-ph span{font-size:.78rem;opacity:.92;display:block}",
    ".fb-x{margin-left:auto;background:rgba(255,255,255,.22);border:0;color:#fff;width:28px;height:28px;border-radius:50%;cursor:pointer;font-size:16px;line-height:1}",
    ".fb-x:hover{background:rgba(255,255,255,.38)}",
    ".fb-pb{padding:12px 14px 14px;color:#241E5A;font-size:.88rem}",
    ".fb-pb h5{margin:0 0 6px;font-size:.78rem;letter-spacing:.06em;text-transform:uppercase;color:#6B6694}",
    ".fb-pb ul{margin:0 0 12px;padding-left:18px}.fb-pb li{margin:3px 0;line-height:1.4}",
    ".fb-chips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}",
    ".fb-chip{padding:3px 10px;border-radius:999px;background:#F1EEFF;border:1px solid #D3CBFA;color:#6657D9;font-weight:700;font-size:.76rem}",
    ".fb-chip.ok{background:#E5F5EE;border-color:#BFE6D3;color:#25825E}.fb-chip.bad{background:#FCE8ED;border-color:#F4C3CF;color:#C94763}",
    ".fb-row{display:flex;gap:8px;align-items:center;justify-content:space-between}",
    ".fb-link{background:#F1EEFF;border:1px solid #D3CBFA;color:#6657D9;border-radius:10px;padding:6px 10px;font-weight:700;font-size:.8rem;cursor:pointer;transition:transform .2s,box-shadow .2s}",
    ".fb-link:hover{transform:translateY(-2px);box-shadow:0 6px 14px rgba(102,87,217,.2)}",
    ".fb-btn{position:relative;width:96px;height:116px;border:0;background:transparent;cursor:pointer;padding:0;filter:drop-shadow(0 10px 14px rgba(102,87,217,.28));transition:transform .25s cubic-bezier(.2,.9,.3,1.3);-webkit-tap-highlight-color:transparent}",
    ".fb-btn:hover{transform:scale(1.07)}.fb-btn:focus-visible{outline:3px solid #8FA2F2;outline-offset:3px;border-radius:24px}",
    ".fb-svg{width:100%;height:100%;overflow:visible}",
    ".fb-svg *{transform-box:fill-box}",
    ".fb-bob{animation:fbBob 3.6s ease-in-out infinite}",
    ".fb-shadow{animation:fbShadow 3.6s ease-in-out infinite;transform-origin:center}",
    ".fb-eye{transform-origin:center;animation:fbBlink 5.2s infinite}",
    ".fb-bulb{animation:fbBulb 2.4s ease-in-out infinite;transform-origin:center}",
    ".fb-arm-r,.fb-arm-l{transform-box:view-box;transition:transform .45s cubic-bezier(.2,.9,.3,1.3)}",
    ".fb-arm-r{transform-origin:93px 96px}.fb-arm-l{transform-origin:27px 96px}",
    ".fb-look{transition:transform .2s ease-out}",
    ".eyes-happy,.m-open,.m-big,.m-flat,.fb-dots,.fb-spark,.fb-alert{display:none}",
    /* states */
    "[data-state=wave] .fb-arm-r{animation:fbWave .6s ease-in-out infinite alternate;transform:rotate(-140deg)}",
    "[data-state=think] .fb-dots{display:block}[data-state=think] .m-smile{display:none}[data-state=think] .m-flat{display:block}",
    "[data-state=think] .fb-bulb{animation-duration:.6s}[data-state=think] .fb-look{transform:translate(4px,-4px)!important}",
    "[data-state=think] .fb-dots circle{animation:fbDot 1s ease-in-out infinite}[data-state=think] .fb-dots circle:nth-child(2){animation-delay:.15s}[data-state=think] .fb-dots circle:nth-child(3){animation-delay:.3s}",
    "[data-state=celebrate] .eyes-open{display:none}[data-state=celebrate] .eyes-happy{display:block}",
    "[data-state=celebrate] .m-smile{display:none}[data-state=celebrate] .m-big{display:block}",
    "[data-state=celebrate] .fb-arm-r{transform:rotate(-150deg);animation:fbCheerR .45s ease-in-out infinite alternate}",
    "[data-state=celebrate] .fb-arm-l{transform:rotate(150deg);animation:fbCheerL .45s ease-in-out infinite alternate}",
    "[data-state=celebrate] .fb-bob{animation:fbJump .6s ease-in-out infinite}",
    "[data-state=celebrate] .fb-spark{display:block}[data-state=celebrate] .fb-spark path{animation:fbSpark 1s ease-in-out infinite;transform-origin:center}",
    "[data-state=celebrate] .fb-spark path:nth-child(2){animation-delay:.25s}[data-state=celebrate] .fb-spark path:nth-child(3){animation-delay:.5s}",
    "[data-state=alert] .fb-alert{display:block;animation:fbJump .5s ease-in-out infinite}[data-state=alert] .m-smile{display:none}[data-state=alert] .m-open{display:block}",
    "@keyframes fbBob{0%,100%{transform:translateY(0)}50%{transform:translateY(-7px)}}",
    "@keyframes fbShadow{0%,100%{transform:scaleX(1);opacity:.18}50%{transform:scaleX(.8);opacity:.1}}",
    "@keyframes fbBlink{0%,93%,100%{transform:scaleY(1)}95.5%{transform:scaleY(.1)}}",
    "@keyframes fbBulb{0%,100%{opacity:1;transform:scale(1)}50%{opacity:.55;transform:scale(1.18)}}",
    "@keyframes fbWave{from{transform:rotate(-125deg)}to{transform:rotate(-165deg)}}",
    "@keyframes fbCheerR{from{transform:rotate(-135deg)}to{transform:rotate(-170deg)}}",
    "@keyframes fbCheerL{from{transform:rotate(135deg)}to{transform:rotate(170deg)}}",
    "@keyframes fbJump{0%,100%{transform:translateY(0)}50%{transform:translateY(-14px)}}",
    "@keyframes fbDot{0%,100%{opacity:.25;transform:translateY(0)}50%{opacity:1;transform:translateY(-3px)}}",
    "@keyframes fbSpark{0%,100%{opacity:0;transform:scale(.3) rotate(0)}50%{opacity:1;transform:scale(1) rotate(25deg)}}",
    "@media (max-width:640px){.fb-root{right:10px;bottom:10px}.fb-btn{width:70px;height:86px}.fb-bubble{max-width:200px;font-size:.85rem}}",
    "@media (prefers-reduced-motion:reduce){.fb-bob,.fb-shadow,.fb-eye,.fb-bulb,.fb-arm-r,.fb-arm-l,.fb-dots circle,.fb-spark path,.fb-alert{animation:none!important}.fb-btn,.fb-bubble,.fb-panel{transition:opacity .2s!important}}"
  ].join("\n");
  var style = doc.createElement("style");
  style.id = "finbot-style"; style.textContent = css; doc.head.appendChild(style);

  /* ------------------------------------------------ markup */
  var SVG =
    '<svg class="fb-svg" viewBox="0 0 120 150" aria-hidden="true" focusable="false">' +
    '<defs>' +
    '<linearGradient id="fbHead" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#DCD6FA"/></linearGradient>' +
    '<linearGradient id="fbBody" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#D6CEFB"/><stop offset="1" stop-color="#A5B6F4"/></linearGradient>' +
    '<linearGradient id="fbVisor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3B3484"/><stop offset="1" stop-color="#262060"/></linearGradient>' +
    '</defs>' +
    '<ellipse class="fb-shadow" cx="60" cy="145" rx="26" ry="4.5" fill="#6657D9" opacity=".18"/>' +
    '<g class="fb-bob">' +
      '<g class="fb-arm-l"><rect x="14" y="94" width="14" height="28" rx="7" fill="#B7C3F6" stroke="#9FB0F0" stroke-width="1.2"/><circle cx="21" cy="123" r="6.5" fill="#E6E1FF" stroke="#B9ACF5" stroke-width="1.2"/></g>' +
      '<g class="fb-arm-r"><rect x="86" y="94" width="14" height="28" rx="7" fill="#B7C3F6" stroke="#9FB0F0" stroke-width="1.2"/><circle cx="93" cy="123" r="6.5" fill="#E6E1FF" stroke="#B9ACF5" stroke-width="1.2"/></g>' +
      '<rect x="42" y="124" width="14" height="12" rx="6" fill="#9D92E8"/><rect x="64" y="124" width="14" height="12" rx="6" fill="#9D92E8"/>' +
      '<rect x="32" y="84" width="56" height="44" rx="20" fill="url(#fbBody)" stroke="#B9ACF5" stroke-width="1.6"/>' +
      '<circle cx="60" cy="106" r="12" fill="#fff" opacity=".95"/><text x="60" y="112" text-anchor="middle" font-size="17" font-weight="800" font-family="Georgia,serif" fill="#6657D9">$</text>' +
      '<line x1="60" y1="18" x2="60" y2="30" stroke="#9A90DE" stroke-width="3" stroke-linecap="round"/>' +
      '<circle class="fb-bulb" cx="60" cy="13" r="6" fill="#8FA8F5"/><circle cx="58" cy="11" r="1.8" fill="#fff" opacity=".8"/>' +
      '<rect x="12" y="46" width="10" height="22" rx="5" fill="#A9B8F5"/><rect x="98" y="46" width="10" height="22" rx="5" fill="#A9B8F5"/>' +
      '<rect x="18" y="28" width="84" height="60" rx="26" fill="url(#fbHead)" stroke="#BFB6F2" stroke-width="2"/>' +
      '<rect x="27" y="37" width="66" height="42" rx="18" fill="url(#fbVisor)"/>' +
      '<g class="fb-look">' +
        '<g class="eyes-open"><ellipse class="fb-eye" cx="45" cy="55" rx="6.5" ry="8" fill="#BCC9FF"/><ellipse class="fb-eye" cx="75" cy="55" rx="6.5" ry="8" fill="#BCC9FF"/>' +
        '<circle cx="43" cy="52" r="2" fill="#fff"/><circle cx="73" cy="52" r="2" fill="#fff"/></g>' +
        '<g class="eyes-happy" fill="none" stroke="#BCC9FF" stroke-width="3.4" stroke-linecap="round"><path d="M38 58q7-11 14 0"/><path d="M68 58q7-11 14 0"/></g>' +
      '</g>' +
      '<circle cx="35" cy="68" r="4.2" fill="#F4A9DA" opacity=".5"/><circle cx="85" cy="68" r="4.2" fill="#F4A9DA" opacity=".5"/>' +
      '<g class="m-smile"><path d="M52 67q8 6 16 0" fill="none" stroke="#BCC9FF" stroke-width="3" stroke-linecap="round"/></g>' +
      '<g class="m-open"><ellipse cx="60" cy="69" rx="4.2" ry="4" fill="#BCC9FF"/></g>' +
      '<g class="m-big"><path d="M49 65q11 14 22 0z" fill="#BCC9FF"/></g>' +
      '<g class="m-flat"><path d="M54 69h12" stroke="#BCC9FF" stroke-width="3" stroke-linecap="round"/></g>' +
      '<g class="fb-dots" fill="#8FA2F2"><circle cx="46" cy="14" r="3"/><circle cx="60" cy="8" r="3"/><circle cx="74" cy="14" r="3"/></g>' +
      '<g class="fb-spark" fill="#F2C86B"><path d="M8 30l2.5 6 6 2.5-6 2.5L8 47l-2.5-6-6-2.5 6-2.5z"/><path d="M112 22l2 5 5 2-5 2-2 5-2-5-5-2 5-2z"/><path d="M108 78l1.8 4.4 4.4 1.8-4.4 1.8-1.8 4.4-1.8-4.4-4.4-1.8 4.4-1.8z"/></g>' +
      '<g class="fb-alert"><circle cx="100" cy="22" r="11" fill="#C94763"/><rect x="98.4" y="14.5" width="3.2" height="9" rx="1.6" fill="#fff"/><circle cx="100" cy="28" r="1.9" fill="#fff"/></g>' +
    '</g></svg>';

  var root = doc.createElement("div");
  root.className = "fb-root"; root.setAttribute("data-state", "idle");
  root.innerHTML =
    '<div class="fb-bubble" role="status" aria-live="polite"></div>' +
    '<div class="fb-panel" role="dialog" aria-label="Assistant tips"><div class="fb-ph">' +
      '<div><b>Hi, I\'m Fin!</b><span>Your loan-decision buddy</span></div><button class="fb-x" aria-label="Close assistant">&times;</button></div>' +
      '<div class="fb-pb"><h5>On this page</h5><ul class="fb-tips"></ul><h5>Live summary</h5><div class="fb-chips"></div>' +
      '<div class="fb-row"><button class="fb-link fb-quiet"></button><button class="fb-link fb-hello">Say hello again</button></div></div></div>' +
    '<button class="fb-btn" aria-label="Open assistant Fin" aria-expanded="false">' + SVG + '</button>';
  doc.body.appendChild(root);

  var bubble = root.querySelector(".fb-bubble"), panel = root.querySelector(".fb-panel"),
      btn = root.querySelector(".fb-btn"), look = root.querySelector(".fb-look");
  var tipsEl = root.querySelector(".fb-tips"), chipsEl = root.querySelector(".fb-chips"), quietBtn = root.querySelector(".fb-quiet");

  /* ------------------------------------------------ content */
  var TIPS = {
    home: ["Start with the Loan Applications tab to enter or edit applicants.", "Everything recalculates automatically as you change things."],
    inputs: ["Click any cell to edit it, or select a row to delete it.", "Use the form to add a new applicant. Amounts are in EGP."],
    weights: ["A value above 1 favours the first criterion; a fraction favours the second.", "Keep the consistency ratio (CR) below 0.10."],
    results: ["AHP only gives the criteria weights. TOPSIS ranks the applicants on their real values.", "Open the expanders below to see the maths step by step."],
    battle: ["Click a competitor to inspect it, then another to compare head to head.", "The winner is the best TOPSIS rank among applicants who pass the repayment rule."],
    final: ["The recommendation is the best-ranked applicant who passes the repayment rule.", "It supports your decision, it does not replace it."]
  };
  var state = { tab: "home", ctx: {}, chatty: true, sliders: 0, thinkT: null, hideT: null, wasThinking: false, lastText: "", booted: false };

  /* ------------------------------------------------ behaviour */
  function later(fn, ms) { var t = win.setTimeout(fn, ms); timers.push(t); return t; }
  function setState(s) { root.setAttribute("data-state", s); }
  function say(text, o) {
    o = o || {};
    if (o.state) setState(o.state);
    if (!state.chatty && !o.force) return;
    win.clearTimeout(state.hideT);
    bubble.textContent = text; bubble.classList.add("on"); state.lastText = text;
    state.hideT = later(function () { bubble.classList.remove("on"); }, o.ms || 6500);
    if (o.state && o.state !== "idle") later(function () { if (root.getAttribute("data-state") === o.state) setState("idle"); }, o.hold || 3600);
  }
  function tabKey() {
    var tabs = doc.querySelectorAll('[data-testid="stTab"],button[role="tab"]'), t = "";
    for (var i = 0; i < tabs.length; i++) if (tabs[i].getAttribute("aria-selected") === "true") { t = tabs[i].textContent.toLowerCase(); break; }
    if (!t) return state.tab;
    if (t.indexOf("battle") > -1) return "battle";
    if (t.indexOf("final") > -1) return "final";
    if (t.indexOf("result") > -1) return "results";
    if (t.indexOf("criteria") > -1) return "weights";
    if (t.indexOf("application") > -1) return "inputs";
    return "home";
  }
  function winnerText() { var c = state.ctx; return c.winner ? "Applicant " + c.winner : null; }
  function onTab(first) {
    var k = tabKey(); if (k === state.tab && !first) return;
    state.tab = k; renderPanel(); var c = state.ctx;
    if (k === "home") say("Hey! Let's make a smart decision! \uD83D\uDC4B", { state: "wave", hold: 3000 });
    else if (k === "inputs") say("Add or edit applicants here. I'll keep the numbers safe! \uD83D\uDCBC");
    else if (k === "weights") say("Compare the criteria two at a time. I'll check consistency!");
    else if (k === "results" || k === "final") {
      if (c.ready === false) { say(c.pending ? "Press Calculate when you are ready \uD83E\uDDEE" : "Hmm, something needs fixing before I can calculate \uD83D\uDD27", { state: "alert" }); return; }
      say("Almost there! Let's see what we discover!", { state: "think", hold: 1400 });
      later(function () {
        if (state.tab !== k) return;
        if (k === "final" && winnerText()) say("My pick: " + winnerText() + "! \uD83C\uDF89", { state: "celebrate" });
        else say("I've got your results! \uD83C\uDF89", { state: "celebrate" });
      }, 1500);
    } else if (k === "battle") {
      if (c.ready === false) { say(c.pending ? "Press Calculate to start the battle \uD83E\uDDEE" : "The battle needs valid data first \uD83D\uDD27", { state: "alert" }); return; }
      say("Let the battle begin! \u2694\uFE0F", { state: "wave", hold: 2000 });
    }
  }
  function renderPanel() {
    var t = TIPS[state.tab] || [], c = state.ctx, h = "";
    for (var i = 0; i < t.length; i++) h += "<li>" + t[i] + "</li>";
    tipsEl.innerHTML = h;
    var chips = "";
    if (c.n != null) chips += '<span class="fb-chip">' + c.n + " applicants</span>";
    if (c.cr != null) chips += '<span class="fb-chip ' + (c.consistent ? "ok" : "bad") + '">CR ' + Number(c.cr).toFixed(3) + (c.consistent ? " consistent" : " inconsistent") + "</span>";
    if (c.winner) chips += '<span class="fb-chip ok">Pick: ' + String(c.winner).replace(/[<>&"]/g, "") + " (" + c.basis + ")</span>";
    else if (c.ready === false && !c.pending) chips += '<span class="fb-chip bad">Needs attention</span>';
    chipsEl.innerHTML = chips || '<span class="fb-chip">Waiting for data</span>';
    quietBtn.textContent = state.chatty ? "Quiet mode" : "Chatty mode";
  }
  function setPanel(open) {
    panel.classList.toggle("open", open); btn.setAttribute("aria-expanded", open ? "true" : "false");
    if (open) { renderPanel(); bubble.classList.remove("on"); }
  }

  /* ------------------------------------------------ events */
  function on(target, ev, fn, opt) { target.addEventListener(ev, fn, opt); listeners.push([target, ev, fn, opt]); }
  on(btn, "click", function () { setPanel(!panel.classList.contains("open")); if (panel.classList.contains("open")) setState("wave"), later(function () { setState("idle"); }, 1800); });
  on(root.querySelector(".fb-x"), "click", function () { setPanel(false); });
  on(doc, "keydown", function (e) { if (e.key === "Escape") setPanel(false); });
  on(quietBtn, "click", function () { state.chatty = !state.chatty; if (!state.chatty) bubble.classList.remove("on"); renderPanel(); });
  on(root.querySelector(".fb-hello"), "click", function () { say("Hey! Let's make a smart decision! \uD83D\uDC4B", { state: "wave", force: true, hold: 3000 }); });
  on(bubble, "click", function () { bubble.classList.remove("on"); });

  if (!reduce) {
    var raf = 0;
    on(doc, "mousemove", function (e) {
      if (raf) return;
      raf = win.requestAnimationFrame(function () {
        raf = 0; var r = btn.getBoundingClientRect();
        var dx = Math.max(-1, Math.min(1, (e.clientX - (r.left + r.width / 2)) / 500)) * 3;
        var dy = Math.max(-1, Math.min(1, (e.clientY - (r.top + r.height / 2)) / 500)) * 2;
        if (root.getAttribute("data-state") !== "think") look.style.transform = "translate(" + dx.toFixed(1) + "px," + dy.toFixed(1) + "px)";
      });
    }, { passive: true });
  }

  /* tab changes + alerts (one observer on the Streamlit app) */
  var tabDebounce = 0;
  var mo = new win.MutationObserver(function (muts) {
    for (var i = 0; i < muts.length; i++) {
      var m = muts[i];
      if (m.type === "attributes" && m.attributeName === "aria-selected") { win.clearTimeout(tabDebounce); tabDebounce = win.setTimeout(function () { onTab(false); }, 120); return; }
      if (m.type === "childList") for (var j = 0; j < m.addedNodes.length; j++) {
        var n = m.addedNodes[j];
        if (n.nodeType === 1 && n.querySelector && (n.matches('[data-testid="stAlert"]') || n.querySelector('[data-testid="stAlert"]'))) {
          var tx = (n.textContent || "");
          if (/Enter a new, unique|Fill in every field/i.test(tx)) say("Don't forget to complete this field! \uD83D\uDC40", { state: "alert" });
        }
      }
    }
  });
  mo.observe(doc.body, { subtree: true, childList: true, attributes: true, attributeFilter: ["aria-selected"] });
  observers.push(mo);

  /* "thinking" while Streamlit runs a calculation */
  function watchApp() {
    var app = doc.querySelector('[data-testid="stApp"]'); if (!app) { later(watchApp, 400); return; }
    var mo2 = new win.MutationObserver(function () {
      var running = app.getAttribute("data-test-script-state") === "running";
      if (running) {
        if (!state.thinkT && !state.wasThinking) state.thinkT = later(function () {
          state.thinkT = null; state.wasThinking = true; setState("think"); say("Crunching the numbers\u2026 \uD83E\uDDEE", { ms: 2500 });
        }, 450);
      } else {
        if (state.thinkT) { win.clearTimeout(state.thinkT); state.thinkT = null; }
        if (state.wasThinking) {
          state.wasThinking = false;
          var k = tabKey(), c = state.ctx;
          if (c.ready !== false && (k === "results" || k === "battle" || k === "final")) say("I've got your results! \uD83C\uDF89", { state: "celebrate" });
          else if (c.ready === false && !c.pending) say("Hmm, something needs a second look \uD83D\uDC40", { state: "alert" });
          else setState("idle");
        }
      }
    });
    mo2.observe(app, { attributes: true, attributeFilter: ["data-test-script-state"] }); observers.push(mo2);
  }
  watchApp();

  /* user actions: sliders, sidebar settings, empty fields */
  on(doc, "pointerup", function (e) {
    var el = e.target && e.target.closest ? e.target.closest('[data-testid="stSlider"],[data-testid="stRadio"],[data-testid="stNumberInput"]') : null;
    if (!el) return; countChoice(el);
  });
  on(doc, "keyup", function (e) {
    if (e.key.indexOf("Arrow") !== 0) return;
    var el = e.target && e.target.closest ? e.target.closest('[data-testid="stSlider"]') : null; if (el) countChoice(el);
  });
  function countChoice(el) {
    state.sliders++;
    win.setTimeout(function () {
      if (state.ctx.ready !== false && state.ctx.consistent === false && state.tab === "weights") return;
      if (state.sliders === 1 || state.sliders % 5 === 1) say("Hmm... Interesting choices!", { state: "think", hold: 1200 });
      else if (state.sliders % 5 === 3) say("You're doing great! Keep going!", { state: "wave", hold: 1800 });
    }, 600);
  }
  on(doc, "focusout", function (e) {
    var t = e.target;
    if (t && t.tagName === "INPUT" && /applicant name/i.test(t.getAttribute("aria-label") || "") && !t.value.trim() && state.tab === "inputs") {
      win.setTimeout(function () { if (!doc.activeElement || doc.activeElement.tagName !== "BUTTON") say("Don't forget to complete this field! \uD83D\uDC40", { state: "alert" }); }, 200);
    }
  }, true);

  /* ------------------------------------------------ confetti */
  var cvs = null, parts = [], cRaf = 0;
  function confetti(opts) {
    if (reduce) return; opts = opts || {};
    if (!cvs) {
      cvs = doc.createElement("canvas"); cvs.setAttribute("aria-hidden", "true");
      cvs.style.cssText = "position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:99999";
      doc.body.appendChild(cvs);
    }
    var W = cvs.width = win.innerWidth, H = cvs.height = win.innerHeight;
    var colors = ["#6657D9", "#6F8DE8", "#8FA2F2", "#B9ACF5", "#E6E1FF", "#F2C86B", "#FFFFFF"], n = opts.count || 150;
    var ox = (opts.x != null ? opts.x : 0.5) * W, oy = (opts.y != null ? opts.y : 0.35) * H;
    for (var i = 0; i < n; i++) {
      var a = Math.random() * Math.PI * 2, sp = 5 + Math.random() * 9;
      parts.push({ x: ox, y: oy, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp - 6, g: 0.28 + Math.random() * 0.12, s: 5 + Math.random() * 7,
        r: Math.random() * 6, vr: (Math.random() - .5) * .4, c: colors[(Math.random() * colors.length) | 0], round: Math.random() < .3, life: 130 + Math.random() * 70 });
    }
    if (!cRaf) cRaf = win.requestAnimationFrame(step);
  }
  function step() {
    var ctx = cvs.getContext("2d"); ctx.clearRect(0, 0, cvs.width, cvs.height);
    parts = parts.filter(function (p) { return p.life > 0 && p.y < cvs.height + 20; });
    for (var i = 0; i < parts.length; i++) {
      var p = parts[i]; p.vx *= .99; p.vy += p.g; p.x += p.vx; p.y += p.vy; p.r += p.vr; p.life--;
      ctx.save(); ctx.globalAlpha = Math.min(1, p.life / 40); ctx.translate(p.x, p.y); ctx.rotate(p.r); ctx.fillStyle = p.c;
      if (p.round) { ctx.beginPath(); ctx.arc(0, 0, p.s / 2, 0, 6.3); ctx.fill(); } else ctx.fillRect(-p.s / 2, -p.s / 3, p.s, p.s * .6);
      ctx.restore();
    }
    if (parts.length) cRaf = win.requestAnimationFrame(step); else { cRaf = 0; ctx.clearRect(0, 0, cvs.width, cvs.height); }
  }

  /* ------------------------------------------------ public api */
  var api = {
    v: VERSION,
    update: function (ctx) {
      var prev = state.ctx || {}; state.ctx = ctx || {}; renderPanel();
      if (!state.booted) { state.booted = true; state.tab = tabKey(); onTab(true); return; }
      if (state.tab === "weights" && prev.consistent !== undefined && prev.consistent !== state.ctx.consistent) {
        if (state.ctx.consistent === false) say("Careful - those judgments look inconsistent (CR \u2265 0.10) \uD83E\uDDD0", { state: "alert" });
        else say("Consistent again - nice work! \uD83D\uDC4C", { state: "celebrate", hold: 2400 });
      }
    },
    winner: function (name) { say("And the winner is... Applicant " + name + "! \uD83C\uDFC6", { state: "celebrate", hold: 4200, ms: 7000 }); },
    confetti: confetti,
    say: say,
    destroy: function () {
      timers.forEach(win.clearTimeout); observers.forEach(function (o) { o.disconnect(); });
      listeners.forEach(function (l) { l[0].removeEventListener(l[1], l[2], l[3]); });
      [root, style, cvs].forEach(function (n) { if (n && n.parentNode) n.parentNode.removeChild(n); }); delete win.__finbot;
    }
  };
  win.__finbot = api;
})(window);