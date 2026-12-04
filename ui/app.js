/* Ebook Converter - the page's logic ("the face").
   It never converts anything itself: it asks the Python program (on this computer only) to do it. */
(function () {
"use strict";
var $ = function (s) { return document.querySelector(s); };
var TOKEN = window.EC_TOKEN;                       // secret key given to this page by the program

/* ---------- animation speed (change these numbers to taste) ---------- */
var IDLE_STRETCH = 1;       // 1 = exactly the plugin's speed (bigger = slower)
var TYPE_STRETCH = 1;       // same, while Foldy works during a conversion
var REST_MS = 3000;         // pause between two idle animations (the plugin uses 3 seconds)

/* ---------- talking to the program ---------- */
var lost = false;
function call(path, body) {
  return fetch(path, { method: "POST", headers: { "X-Token": TOKEN, "Content-Type": "application/json" }, body: JSON.stringify(body || {}) })
    .then(function (r) { return r.json(); });
}
function get(path) { return fetch(path, { headers: { "X-Token": TOKEN } }).then(function (r) { return r.json(); }); }
function upload(file) {
  return fetch("/api/upload?name=" + encodeURIComponent(file.name), { method: "POST", headers: { "X-Token": TOKEN }, body: file })
    .then(function (r) { return r.json(); });
}

/* ---------- dot-matrix lettering (title and big counters only) ---------- */
var G = {
A:[".###.","#...#","#...#","#####","#...#","#...#","#...#"],B:["####.","#...#","#...#","####.","#...#","#...#","####."],
C:[".###.","#...#","#....","#....","#....","#...#",".###."],D:["####.","#...#","#...#","#...#","#...#","#...#","####."],
E:["#####","#....","#....","####.","#....","#....","#####"],F:["#####","#....","#....","####.","#....","#....","#...."],
G:[".###.","#...#","#....","#.###","#...#","#...#",".####"],H:["#...#","#...#","#...#","#####","#...#","#...#","#...#"],
I:[".###.","..#..","..#..","..#..","..#..","..#..",".###."],J:["..###","...#.","...#.","...#.","...#.","#..#.",".##.."],
K:["#...#","#..#.","#.#..","##...","#.#..","#..#.","#...#"],L:["#....","#....","#....","#....","#....","#....","#####"],
M:["#...#","##.##","#.#.#","#.#.#","#...#","#...#","#...#"],N:["#...#","#...#","##..#","#.#.#","#..##","#...#","#...#"],
O:[".###.","#...#","#...#","#...#","#...#","#...#",".###."],P:["####.","#...#","#...#","####.","#....","#....","#...."],
Q:[".###.","#...#","#...#","#...#","#.#.#","#..#.",".##.#"],R:["####.","#...#","#...#","####.","#.#..","#..#.","#...#"],
S:[".####","#....","#....",".###.","....#","....#","####."],T:["#####","..#..","..#..","..#..","..#..","..#..","..#.."],
U:["#...#","#...#","#...#","#...#","#...#","#...#",".###."],V:["#...#","#...#","#...#","#...#",".#.#.",".#.#.","..#.."],
W:["#...#","#...#","#...#","#.#.#","#.#.#","##.##","#...#"],X:["#...#","#...#",".#.#.","..#..",".#.#.","#...#","#...#"],
Y:["#...#","#...#",".#.#.","..#..","..#..","..#..","..#.."],Z:["#####","....#","...#.","..#..",".#...","#....","#####"],
"0":[".###.","#...#","#..##","#.#.#","##..#","#...#",".###."],"1":["..#..",".##..","..#..","..#..","..#..","..#..",".###."],
"2":[".###.","#...#","....#","...#.","..#..",".#...","#####"],"3":["####.","....#","....#",".###.","....#","....#","####."],
"4":["...#.","..##.",".#.#.","#..#.","#####","...#.","...#."],"5":["#####","#....","####.","....#","....#","#...#",".###."],
"6":[".###.","#....","#....","####.","#...#","#...#",".###."],"7":["#####","....#","...#.","..#..",".#...",".#...",".#..."],
"8":[".###.","#...#","#...#",".###.","#...#","#...#",".###."],"9":[".###.","#...#","#...#",".####","....#","....#",".###."],
" ":["   ","   ","   ","   ","   ","   ","   "]};
var dotCache = {};
function dots(text, cell) {                                  // black SQUARE pixels; each word is drawn only once
  var key = text + "|" + cell; if (dotCache[key]) return dotCache[key];
  var x = 0, c = "", ch, g, r, k, w, h, t = String(text).toUpperCase(), s = cell - 1;   // 1 pixel gap between squares
  for (var i = 0; i < t.length; i++) {
    ch = t.charAt(i); g = G[ch] || G[" "];
    for (r = 0; r < 7; r++) for (k = 0; k < g[0].length; k++)
      if (g[r].charAt(k) === "#") c += '<rect x="' + ((x + k) * cell) + '" y="' + (r * cell) + '" width="' + s + '" height="' + s + '"/>';
    x += g[0].length + 1;
  }
  w = (x - 1) * cell; h = 7 * cell;
  return (dotCache[key] = '<svg class="dots" role="img" aria-label="' + t + '" viewBox="0 0 ' + w + ' ' + h + '" width="' + w + '" height="' + h +
    '" shape-rendering="crispEdges"><g style="fill:var(--ink)">' + c + '</g></svg>');
}

/* ---------- Foldy, the folder mascot ----------
   Foldy is drawn from small rectangles: [x, y, width, height, colour, see-through]. One unit = one big pixel. */
var FC = { O: "#6C63FF", S: "#4C44D9", A: "#FFC857", K: "#1b1b1b", P: "#F5F1E8", L: "#C9C2B6", B: "#F7A1A1", W: "#8FD3FF", Z: "#B9B4FF" };
function star(r, x, y, al) { r.push([x + 1, y, 1, 3, FC.A, al], [x, y + 1, 3, 1, FC.A, al]); }
/* one picture of Foldy. o = pose: arms (down/up/mid/both/hold/toss), eyes (open/closed/happy/down),
   look (-1 left, 1 right), jump, page (how far the page is pulled out), dx (shake), sweat, squash */
function foldy(o, OX, OY) {
  o = o || {}; var arms = o.arms || "down", eyes = o.eyes || "open", look = o.look || 0, jump = o.jump || 0, page = o.page || 0, sq = o.squash || 0;
  var bx = OX + (o.dx || 0), by = OY - jump + sq, bw = 14, bh = 13 - sq, r = [], C = FC;
  r.push([bx, by - 4, 6, 2, C.S], [bx, by - 2, bw, bh + 2, C.S]);                                   // back of the folder and its tab
  r.push([bx + 2, by - 4 - page, bw - 4, 4 + page, C.P], [bx + 3, by - 3 - page, 6, 1, C.A], [bx + 3, by - 1 - page, 8, 1, C.L]);   // the page
  r.push([bx, by, bw, bh, C.O], [bx, by + bh - 1, bw, 1, C.S]);                                     // front of the folder
  star(r, bx + 10, by + 1);                                                                          // the star badge
  var x1 = bx + 3 + look, x2 = bx + 8 + look, y = by + 4;
  [x1, x2].forEach(function (x) {
    if (eyes === "open") r.push([x, y, 3, 3, C.K], [x + (look > 0 ? 2 : 0), y, 1, 1, "#FFFFFF"]);
    else if (eyes === "happy") r.push([x, y + 1, 1, 1, C.K], [x + 1, y, 1, 1, C.K], [x + 2, y + 1, 1, 1, C.K]);
    else if (eyes === "down") r.push([x, y + 1, 3, 2, C.K], [x + 1, y + 1, 1, 1, "#FFFFFF"]);
    else r.push([x, y + 2, 3, 1, C.K]);
  });
  if (eyes === "down") r.push([x1, y - 1, 2, 1, C.S], [x2 + 1, y - 1, 2, 1, C.S]);                // little worried eyebrows
  r.push([bx + 2, y + 3, 2, 1, C.B], [bx + 10, y + 3, 2, 1, C.B]);                                  // cheeks
  var L = bx, R = bx + bw, ay = by + 6, legh = 4 - Math.min(jump, 2), O = C.O;
  r.push([L + 3, by + bh, 3, legh, O], [R - 6, by + bh, 3, legh, O]);                               // legs
  var lu = [[L-2,ay-1,2,2,O],[L-3,ay-3,2,2,O],[L-4,ay-5,2,2,O]], ld = [[L-2,ay,2,2,O],[L-3,ay+2,2,2,O]],
      ru = [[R,ay-1,2,2,O],[R+1,ay-3,2,2,O],[R+2,ay-5,2,2,O]], rd = [[R,ay,2,2,O],[R+1,ay+2,2,2,O]], rm = [[R,ay-1,2,2,O],[R+2,ay-2,2,2,O]],
      lh = [[L-2,ay-1,2,2,O],[L-2,ay-3,2,2,O],[L-1,ay-5,2,2,O]], rh = [[R,ay-1,2,2,O],[R,ay-3,2,2,O],[R-1,ay-5,2,2,O]];
  var A = { down: ld.concat(rd), up: ld.concat(ru), mid: ld.concat(rm), both: lu.concat(ru), hold: lh.concat(rh), toss: ld.concat(rm) }[arms];
  r.push.apply(r, A);
  if (o.sweat) r.push([L - 2, by, 1, 1, C.W], [L - 3, by + 1, 3, 2, C.W]);                          // sweat drop
  return r;
}
function paintRects(ctx, rs) {
  ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
  rs.forEach(function (q) { ctx.globalAlpha = q[5] == null ? 1 : Math.max(0, q[5]); ctx.fillStyle = q[4]; ctx.fillRect(Math.round(q[0]), Math.round(q[1]), q[2], q[3]); });
  ctx.globalAlpha = 1;
}
/* every animation is a list of frames: { r: rectangles, ms: how long the frame stays on screen } */
function buildAnims(OX, OY) {
  var F = function (o) { return foldy(o, OX, OY); }, seq = {}, s;
  // idle: blink, look left and right, pull the page out, read it, tuck it back in
  s = []; function add(o, ms) { s.push({ r: F(o), ms: ms }); }
  add({}, 1400); add({ eyes: "closed" }, 110); add({}, 700); add({ look: -1 }, 700); add({}, 250); add({ look: 1 }, 700); add({}, 500);
  [1, 2, 3, 4].forEach(function (k) { add({ arms: "hold", page: k }, 90); });
  add({ arms: "hold", page: 4, look: -1 }, 500); add({ arms: "hold", page: 4, look: 1 }, 500); add({ arms: "hold", page: 4, eyes: "closed" }, 110); add({ arms: "hold", page: 4 }, 400);
  [3, 2, 1, 0].forEach(function (k) { add({ arms: k ? "hold" : "down", page: k }, 90); });
  add({}, 900); add({ eyes: "closed" }, 110); add({}, 3000);
  seq.idle = s;
  // working: pages fly out of the folder onto a growing pile; Foldy watches them land
  function pile(h) { var rs = [], x = OX + 19; for (var i = 0; i < h; i++) rs.push([x, OY + 12 - i * 2, 6, 2, FC.P], [x, OY + 13 - i * 2, 6, 1, FC.L], [x + 1, OY + 12 - i * 2, 2, 1, FC.A]); return rs; }
  var path = [[4, -6], [8, -10], [13, -11], [18, -8], [20, -2], [20, 4]]; s = [];
  for (var n = 0; n < 4; n++) {
    path.forEach(function (p, i) {
      var land = Math.min(OY + p[1], OY + 14 - n * 2 - 5), px = OX + p[0];
      s.push({ r: F({ arms: i < 2 ? "toss" : "down", look: 1, jump: i === 1 ? 1 : 0 }).concat(pile(n), [[px, land, 5, 5, FC.P], [px + 1, land + 1, 3, 1, FC.A], [px + 1, land + 3, 3, 1, FC.L]]), ms: 90 });
    });
    s.push({ r: F({ look: 1 }).concat(pile(n + 1)), ms: 220 });
  }
  seq.work = s;
  // click: one small hop with a single star
  s = []; [[0,120],[-1,80],[2,80],[4,90],[4,90],[2,80],[0,80],[-1,90],[0,400]].forEach(function (q) {
    var j = q[0], rs = F({ eyes: j > 0 ? "happy" : "open", jump: Math.max(j, 0), squash: j < 0 ? 1 : 0 });
    if (j >= 2) star(rs, OX + 15, OY - 9 - j); s.push({ r: rs, ms: q[1] });
  }); seq.hop = s;
  // cheer: jump with arms up; 6 stars pop up one at a time (left, right, left...) above the head, float up and fade
  var ST = [[-2,-2,0],[15,-5,6],[3,-7,12],[16,0,18],[10,-7,24],[-3,-7,30]], JUMP = [0,1,2,3,3,2,1,0]; s = [];
  for (var i = 0; i < 40; i++) {
    var rs = [];
    ST.forEach(function (q) { var t = (i - q[2]) / 10, sx = OX + q[0], sy = OY + q[1];
      if (t === 0) rs.push([sx, sy, 1, 1, FC.A]); else if (t > 0 && t <= 1) star(rs, sx - 1, Math.round(sy - t * 4) - 1, 1 - Math.pow(t, 1.2)); });
    rs = rs.concat(F({ arms: i < 34 ? "both" : "down", eyes: i < 34 ? "happy" : "open", jump: JUMP[i] || 0 }));
    s.push({ r: rs, ms: i === 39 ? 600 : 90 });
  } seq.cheer = s;
  // worried (a file failed): a small shake, eyes down, sweat drop, then calm again
  s = []; [[0,150],[-1,70],[1,70],[-1,70],[1,70],[0,600]].forEach(function (q) { s.push({ r: F({ eyes: "down", dx: q[0], sweat: true }), ms: q[1] }); });
  s.push({ r: F({ eyes: "down" }), ms: 400 }); seq.worried = s;
  // sleep (on the Settings button): eyes closed, slow breathing, Z's float up and fade
  s = []; for (i = 0; i < 24; i++) {
    var rz = F({ eyes: "closed", squash: Math.floor(i / 6) % 2 });
    for (var k = 0; k < 2; k++) { var t2 = ((i / 24) + k / 2) % 1, zx = OX + 16 + Math.round(t2 * 3), zy = Math.round(OY - 1 - t2 * 12), al = 1 - Math.max(0, (t2 - .4) / .6);
      rz.push([zx, zy, 4, 1, FC.Z, al], [zx + 2, zy + 1, 1, 1, FC.Z, al], [zx + 1, zy + 2, 1, 1, FC.Z, al], [zx, zy + 3, 4, 1, FC.Z, al]); }
    s.push({ r: rz, ms: 130 });
  } seq.sleep = s;
  // wake (pointing at the Settings button): opens its eyes, pops up and waves, then keeps blinking
  s = []; [[{ eyes: "closed", squash: 1 }, 120], [{ jump: 2 }, 120], [{}, 150], [{ arms: "up" }, 170], [{ arms: "mid" }, 170], [{ arms: "up" }, 170], [{ arms: "mid" }, 170], [{ arms: "up" }, 170], [{}, 2600], [{ eyes: "closed" }, 110], [{}, 1800]].forEach(function (q) { s.push({ r: F(q[0]), ms: q[1] }); });
  seq.wake = s;
  // Calm mode: one still picture for each moment
  seq.still = { idle: F({}), work: F({ look: 1 }).concat(pile(3)), hop: F({ eyes: "happy" }), cheer: F({ arms: "both", eyes: "happy" }), worried: F({ eyes: "down", sweat: true }), sleep: F({ eyes: "closed" }), wake: F({}) };
  return seq;
}
var AN = buildAnims(13, 14);                                 // the big Foldy: canvas 40 x 32, Foldy in the middle
var cx = $("#clawd").getContext("2d");
paintRects($("#brand").getContext("2d"), foldy({}, 9, 9));   // the small Foldy next to the app name (32 x 32)
var calm = false;
try { calm = localStorage.getItem("ec_calm") === "1" || matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) {}
var cl = { state: "idle", i: 0, timer: null, once: false };
function restartClock() { cl.i = 0; }
function step() {
  clearTimeout(cl.timer);
  if (calm) { paintRects(cx, AN.still[cl.state] || AN.still.idle); return; }
  var seq = AN[cl.state], f = seq[cl.i % seq.length];
  paintRects(cx, f.r); cl.i++;
  if (cl.i >= seq.length) { cl.i = 0; if (cl.once) { cl.once = false; cl.state = S.working ? "work" : "idle"; } }
  if (!document.hidden) cl.timer = setTimeout(step, f.ms * (cl.state === "work" ? TYPE_STRETCH : IDLE_STRETCH));
}
/* play one animation once (cheer, worried, hop), then go back to idle or working.
   In Calm mode Foldy shows that moment's still picture for a few seconds instead. */
function playOnce(name) {
  cl.state = name; cl.i = 0;
  if (calm) { clearTimeout(cl.timer); paintRects(cx, AN.still[name]); cl.timer = setTimeout(function () { cl.state = S.working ? "work" : "idle"; step(); }, 2500); return; }
  cl.once = true; step();
}
document.addEventListener("visibilitychange", function () { if (!document.hidden) step(); else clearTimeout(cl.timer); });
function hop() { if (calm) return; playOnce("hop"); }
$("#clawd").addEventListener("click", hop);

/* ---------- settings: theme, speed, calm, and the sleeping mascot that opens them ---------- */
var QP = new URLSearchParams(location.search);
function loadPref(k, d) { if (QP.has(k)) return QP.get(k); try { var v = localStorage.getItem(k); return v === null ? d : v; } catch (e) { return d; } }
function savePref(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
var themePref = loadPref("ec_theme", "system"), darkMQ = matchMedia("(prefers-color-scheme: dark)");
function applyTheme() {
  var t = themePref === "system" ? (darkMQ.matches ? "dark" : "light") : themePref;
  document.documentElement.setAttribute("data-theme", t);
}
if (darkMQ.addEventListener) darkMQ.addEventListener("change", function () { if (themePref === "system") applyTheme(); });
function markSeg(id, val) {
  [].forEach.call(document.querySelectorAll(id + " .chip"), function (b) { b.setAttribute("aria-pressed", String(b.dataset.v === String(val))); });
}
var speed = parseFloat(loadPref("ec_speed", "1")) || 1;
IDLE_STRETCH = speed; TYPE_STRETCH = speed;
var palPref = loadPref("ec_palette", "navy"); document.documentElement.setAttribute("data-palette", palPref);
markSeg("#segTheme", themePref); markSeg("#segSpeed", speed); markSeg("#segPal", palPref); applyTheme();
$("#segPal").addEventListener("click", function (e) { var b = e.target.closest(".chip"); if (!b) return;
  palPref = b.dataset.v; savePref("ec_palette", palPref); markSeg("#segPal", palPref); document.documentElement.setAttribute("data-palette", palPref);
  say(palPref === "navy" ? "Colours: Navy (night navy / pale sky)." : "Colours: Charcoal (soft charcoal / warm paper)."); });
$("#segTheme").addEventListener("click", function (e) {
  var b = e.target.closest(".chip"); if (!b) return;
  themePref = b.dataset.v; savePref("ec_theme", themePref); markSeg("#segTheme", themePref); applyTheme();
  say(themePref === "dark" ? "Dark theme on." : themePref === "light" ? "Light theme on." : "The theme now follows Windows.");
});
$("#segSpeed").addEventListener("click", function (e) {
  var b = e.target.closest(".chip"); if (!b) return;
  speed = parseFloat(b.dataset.v); IDLE_STRETCH = speed; TYPE_STRETCH = speed; savePref("ec_speed", String(speed)); markSeg("#segSpeed", speed);
  restartClock(); step(); say("Foldy's speed changed.");
});
/* the sleeping Foldy on the Settings button: eyes shut, slow breathing, Z's floating up.
   Pointed at, focused or tapped, Foldy wakes up and waves. Click or Enter opens the settings. */
var SAN = buildAnims(15, 7), sleeperEl = $("#sleeper"), sheetEl = $("#sheet"), sl = { awake: false, i: 0, timer: null };
sleeperEl.innerHTML = '<canvas width="44" height="26" aria-hidden="true"></canvas><span class="sl-lab">Settings</span>';
var sctx = sleeperEl.querySelector("canvas").getContext("2d");
function sleeperTick() {
  clearTimeout(sl.timer);
  if (calm) { paintRects(sctx, sl.awake ? SAN.still.wake : SAN.still.sleep); return; }
  var seq = sl.awake ? SAN.wake : SAN.sleep, f = seq[sl.i];
  paintRects(sctx, f.r); sl.i++;
  if (sl.i >= seq.length) sl.i = sl.awake ? seq.length - 3 : 0;          // awake: keep blinking, no second wave
  sl.timer = setTimeout(sleeperTick, f.ms);
}
function paintSleeper(awake) {
  if (sl.awake === !!awake && sl.timer) return;
  sl.awake = !!awake; sl.i = 0; sleeperEl.setAttribute("data-awake", awake ? "1" : "0"); sleeperTick();
}
paintSleeper(false);
sleeperEl.addEventListener("pointerenter", function () { paintSleeper(true); });
sleeperEl.addEventListener("pointerleave", function () { if (sheetEl.hidden) paintSleeper(false); });
sleeperEl.addEventListener("focus", function () { paintSleeper(true); });
sleeperEl.addEventListener("blur", function () { if (sheetEl.hidden) paintSleeper(false); });
/* Dragging: press on Foldy and move; it stays where you drop it (remembered). A tiny movement still counts as a click. */
var SW = 88, SH = 52, pos = null, dragInfo = null, moved = false;
function clampPos(x, y) { return [Math.max(4, Math.min(innerWidth - SW - 4, x)), Math.max(4, Math.min(innerHeight - SH - 4, y))]; }
function placeSleeper() {
  if (!pos) { var d = loadPref("ec_pos", ""); try { d = d && JSON.parse(d); } catch (e) { d = null; } pos = d ? [d[0] * innerWidth, d[1] * innerHeight] : [innerWidth - SW - 10, innerHeight - SH - 12]; }
  pos = clampPos(pos[0], pos[1]); sleeperEl.classList.toggle("below", pos[1] < 40); sleeperEl.style.transform = "translate(" + pos[0] + "px," + pos[1] + "px)";
  if (!sheetEl.hidden) placeSheet();
}
function savePos() { savePref("ec_pos", JSON.stringify([pos[0] / innerWidth, pos[1] / innerHeight])); }
function placeSheet() {                                          // open above Foldy if there is room, otherwise below
  var w = sheetEl.offsetWidth, h = sheetEl.offsetHeight, x = Math.max(8, Math.min(innerWidth - w - 8, pos[0] + SW - w));
  var y = pos[1] - h - 8 >= 8 ? pos[1] - h - 8 : Math.min(innerHeight - h - 8, pos[1] + SH + 8);
  sheetEl.style.transform = "translate(" + x + "px," + Math.max(8, y) + "px)";
}
sleeperEl.addEventListener("pointerdown", function (e) {
  if (e.button !== 0) return;
  dragInfo = { id: e.pointerId, sx: e.clientX, sy: e.clientY, ox: pos[0], oy: pos[1] }; moved = false;
  try { sleeperEl.setPointerCapture(e.pointerId); } catch (x) {}
});
sleeperEl.addEventListener("pointermove", function (e) {
  if (!dragInfo || e.pointerId !== dragInfo.id) return;
  var dx = e.clientX - dragInfo.sx, dy = e.clientY - dragInfo.sy;
  if (!moved && Math.abs(dx) + Math.abs(dy) < 6) return;
  moved = true; sleeperEl.classList.add("drag");
  pos = clampPos(dragInfo.ox + dx, dragInfo.oy + dy); sleeperEl.classList.toggle("below", pos[1] < 40); sleeperEl.style.transform = "translate(" + pos[0] + "px," + pos[1] + "px)";
  if (!sheetEl.hidden) placeSheet();
});
function endDrag(e) {
  if (!dragInfo || (e && e.pointerId !== dragInfo.id)) return;
  dragInfo = null; sleeperEl.classList.remove("drag"); if (moved) savePos();
}
sleeperEl.addEventListener("pointerup", endDrag); sleeperEl.addEventListener("pointercancel", endDrag);
sleeperEl.addEventListener("keydown", function (e) {              // keyboard users: Shift + arrow keys move it
  var m = { ArrowLeft: [-24, 0], ArrowRight: [24, 0], ArrowUp: [0, -24], ArrowDown: [0, 24] }[e.key];
  if (!m || !e.shiftKey) return; e.preventDefault(); pos = clampPos(pos[0] + m[0], pos[1] + m[1]); placeSleeper(); savePos();
});
window.addEventListener("resize", placeSleeper);
function openSheet(open) {
  sheetEl.hidden = !open; sleeperEl.setAttribute("aria-expanded", String(open)); paintSleeper(open); if (open) placeSheet();
  if (open) (sheetEl.querySelector(".chip[aria-pressed=true]") || sheetEl.querySelector("button")).focus(); else sleeperEl.focus();
}
sleeperEl.addEventListener("click", function () { if (moved) { moved = false; return; } openSheet(sheetEl.hidden); });
placeSleeper();
$("#sheetClose").addEventListener("click", function () { openSheet(false); });
sheetEl.addEventListener("keydown", function (e) { if (e.key === "Escape") { e.stopPropagation(); openSheet(false); } });
document.addEventListener("pointerdown", function (e) {
  if (!sheetEl.hidden && !sheetEl.contains(e.target) && !sleeperEl.contains(e.target)) { sheetEl.hidden = true; sleeperEl.setAttribute("aria-expanded", "false"); paintSleeper(false); }
});

/* ---------- engine picker: which way PDFs are made (Auto = fast route with automatic fallback, or Calibre only) ---------- */
var ENGINES = { auto: "Auto", calibre: "Calibre only", ai: "AI (Marker)" }, engine = loadPref("ec_engine", "auto");
if (!ENGINES[engine]) engine = "auto";
var markerReady = false;
var engBtn = $("#engBtn"), engMenu = $("#engMenu");
function markEngine() {
  $("#engName").textContent = ENGINES[engine];
  [].forEach.call(engMenu.querySelectorAll("button"), function (b) { b.setAttribute("aria-checked", String(b.dataset.v === engine)); });
}
function openEngine(open) {
  engMenu.hidden = !open; engBtn.setAttribute("aria-expanded", String(open));
  if (open) engMenu.querySelector("[aria-checked=true]").focus(); else engBtn.focus();
}
markEngine();
engBtn.addEventListener("click", function () { openEngine(engMenu.hidden); });
engMenu.addEventListener("click", function (e) {
  var b = e.target.closest("button"); if (!b) return;
  engine = b.dataset.v; savePref("ec_engine", engine); markEngine(); openEngine(false);
  say(engine === "auto" ? "Engine: Auto. PDFs use the fast route, with Calibre as backup."
    : engine === "calibre" ? "Engine: Calibre only. PDFs are made by Calibre alone (standard)."
    : "Engine: AI reader. PDF to other formats go through Marker, with Calibre as backup.");
});
engMenu.addEventListener("keydown", function (e) {
  var items = [].slice.call(engMenu.querySelectorAll("button")), i = items.indexOf(document.activeElement);
  if (e.key === "Escape") { e.stopPropagation(); openEngine(false); }
  else if (e.key === "ArrowDown") { e.preventDefault(); items[(i + 1) % items.length].focus(); }
  else if (e.key === "ArrowUp") { e.preventDefault(); items[(i + items.length - 1) % items.length].focus(); }
});
document.addEventListener("pointerdown", function (e) { if (!engMenu.hidden && !engMenu.contains(e.target) && !engBtn.contains(e.target)) { engMenu.hidden = true; engBtn.setAttribute("aria-expanded", "false"); } });

/* ---------- state ---------- */
var INPUT = ["azw3", "epub", "fb2", "mobi", "txt", "rtf", "pdf", "docx", "html"];
var OUTPUT = ["pdf", "epub", "mobi", "azw3", "fb2", "txt", "rtf", "docx", "htmlz"];
var S = { mode: 1, m2: "epub", m3in: "epub", m3out: "pdf", files: [], working: false, job: null, since: 0, total: 0,
          counts: { done: 0, skipped: 0, failed: 0 }, results: 0, folder: null, calibre: false, docsOut: "", busy: false, lastResultAt: 0 };
var SAY = { 1: "Drop in any ebook and I'll make PDFs. I recognise the formats myself.",
            2: "PDF to another format? I'll try. Scanned PDFs may come out empty.",
            3: "Custom mode: you choose the starting and the final format." };
var SUB = { 1: "Any ebook or text file to PDF. The format is detected for you.", 2: "Turn a PDF back into an ebook or document.", 3: "Pick any starting format and any final format." };
var HINT = { 1: "AZW3, EPUB, FB2, MOBI, TXT or RTF. Mixed formats are fine.", 2: "PDF files only.", 3: "Files must match the FROM format you picked." };
function say(t) { $("#say").textContent = t; $("#live").textContent = t; }
function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

/* ---------- format buttons (built once per mode, then only their state changes, so focus is never lost) ---------- */
var chipEls = { from: {}, to: {} };
function makeChip(group, key, label, onclick) {
  var b = document.createElement("button"); b.className = "chip"; b.textContent = label; b.type = "button";
  if (onclick) b.addEventListener("click", onclick);
  b.addEventListener("keydown", function (e) {                 // arrow keys move between the buttons of one row
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    var all = Array.prototype.filter.call(b.parentNode.children, function (c) { return !c.disabled; });
    var i = all.indexOf(b), j = e.key === "ArrowRight" ? i + 1 : i - 1;
    if (all[j]) { e.preventDefault(); all[j].focus(); }
  });
  chipEls[group][key] = b; $(group === "from" ? "#chipsFrom" : "#chipsTo").appendChild(b); return b;
}
function buildChips() {
  $("#chipsFrom").innerHTML = ""; $("#chipsTo").innerHTML = ""; chipEls = { from: {}, to: {} }; var m = S.mode;
  if (m === 1) { makeChip("from", "auto", "Auto-detect").classList.add("fixed"); makeChip("to", "pdf", "PDF").classList.add("fixed"); }
  else if (m === 2) {
    makeChip("from", "pdf", "PDF").classList.add("fixed");
    OUTPUT.forEach(function (o) { makeChip("to", o, o, function () { S.m2 = o; refreshChips(); }); });
  } else {
    INPUT.forEach(function (i) { makeChip("from", i, i, function () { S.m3in = i; if (S.m3out === i) S.m3out = i === "pdf" ? "epub" : "pdf"; refreshChips(); }); });
    OUTPUT.forEach(function (o) { makeChip("to", o, o, function () { S.m3out = o; refreshChips(); }); });
  }
  refreshChips();
}
function refreshChips() {
  var m = S.mode, k;
  for (k in chipEls.from) { var f = chipEls.from[k]; f.setAttribute("aria-pressed", m === 1 ? "true" : m === 2 ? "true" : String(k === S.m3in)); f.disabled = m !== 3; }
  for (k in chipEls.to) {
    var t = chipEls.to[k];
    if (m === 1) { t.setAttribute("aria-pressed", "true"); t.disabled = true; }
    else if (m === 2) { t.setAttribute("aria-pressed", String(k === S.m2)); t.disabled = k === "pdf"; }
    else { t.setAttribute("aria-pressed", String(k === S.m3out)); t.disabled = k === S.m3in; }
  }
}
function setMode(m, focus) {
  if (S.working) return;
  S.mode = m;
  document.querySelectorAll(".tab").forEach(function (b) {
    var on = +b.dataset.mode === m; b.setAttribute("aria-selected", String(on)); b.tabIndex = on ? 0 : -1; if (on && focus) b.focus();
  });
  buildChips(); $("#sub").textContent = SUB[m]; $("#dropHint").textContent = HINT[m]; say(SAY[m]);
}

/* ---------- chosen files ---------- */
function hintText() { return S.files.length ? "Ready" : "Choose files to begin"; }
function renderFiles() {
  var ul = $("#files"); ul.innerHTML = ""; ul.hidden = !S.files.length;
  var frag = document.createDocumentFragment();
  S.files.forEach(function (f, i) {
    var li = document.createElement("li");
    li.innerHTML = '<span class="nm">' + esc(f.name) + '</span><span class="fm">' + esc(String(f.fmt).toUpperCase()) + '</span><button class="x" aria-label="Remove ' + esc(f.name) + '">&#10005;</button>';
    li.querySelector(".x").addEventListener("click", function () {
      if (S.working) return; call("/api/forget", { ids: [f.id] }); S.files.splice(i, 1); renderFiles(); updateSave();
    });
    frag.appendChild(li);
  });
  ul.appendChild(frag);
  $("#convert").disabled = !(S.files.length && !S.working && S.calibre);
  fitDropTitle();
  if (!S.working && !S.job) $("#progTxt").textContent = S.calibre ? hintText() : "Calibre is needed first";
}
function addFiles(list) {
  list.forEach(function (f) { if (!S.files.some(function (x) { return x.id === f.id; })) S.files.push(f); });
  renderFiles(); updateSave();
  if (S.files.length) say("Got " + S.files.length + " file" + (S.files.length === 1 ? "" : "s") + ". Press Convert when you're ready!");
}
function updateSave() {
  var staged = S.files.some(function (f) { return f.staged; });
  $("#saveTxt").textContent = S.folder ? S.folder : staged ? (S.docsOut || "Documents\\Ebook Converter") + "   (dropped files are saved here)" : "Next to each original file";
  $("#resetFolder").hidden = !S.folder;
}
function chooseFiles() {
  if (S.working || S.busy || lost) return;
  S.busy = true; say("Waiting for the file window...");
  call("/api/choose_files", { mode: S.mode, in_fmt: S.m3in }).then(function (r) { S.busy = false; if (r.files && r.files.length) addFiles(r.files); else say(SAY[S.mode]); })
    .catch(function () { S.busy = false; });
}
function chooseFolder() {
  if (S.busy || lost) return; S.busy = true;
  call("/api/choose_folder").then(function (r) { S.busy = false; if (r.folder) { S.folder = r.folder; updateSave(); } }).catch(function () { S.busy = false; });
}
function dropFiles(fl) {
  if (S.working || !fl || !fl.length) return;
  var arr = Array.prototype.slice.call(fl), done = 0, got = [];
  say("Reading " + arr.length + " file" + (arr.length === 1 ? "" : "s") + "...");
  (function next() {
    if (done >= arr.length) { addFiles(got); return; }
    upload(arr[done]).then(function (r) { if (r.id) got.push(r); else say(r.error || "Could not read that file."); done++; next(); })
      .catch(function () { done++; next(); });
  })();
}

/* ---------- counters, progress, results ---------- */
function showCounts() { $("#cDone").innerHTML = dots(S.counts.done, 5); $("#cSkip").innerHTML = dots(S.counts.skipped, 5); $("#cFail").innerHTML = dots(S.counts.failed, 5); }
function progress(p, txt) {
  $("#bar").style.width = Math.round(p * 100) + "%"; $("#barWrap").setAttribute("aria-valuenow", Math.round(p * 100));
  $("#progPct").textContent = p > 0 ? Math.round(p * 100) + "%" : ""; if (txt) $("#progTxt").textContent = txt;
}
function emptyList() { $("#list").innerHTML = '<li class="empty" style="display:block;animation:none;border:0">Your results will show up here, one card per file, with the reason.</li>'; $("#resCount").textContent = "0 files"; }
function addResult(r) {
  var ul = $("#list"); var e = ul.querySelector(".empty"); if (e) ul.removeChild(e);
  S.results++; $("#resCount").textContent = S.results + (S.results === 1 ? " file" : " files");
  var li = document.createElement("li");
  li.innerHTML = '<span class="i">' + String(S.results).padStart(2, "0") + '</span><span class="st ' + r.status + '">' + r.status.toUpperCase() + '</span><span class="nm">' + esc(r.name) + '<span class="why">' + esc(r.reason) + '</span></span>' + (r.path ? '<button class="show">Show in folder</button>' : "<span></span>");
  var b = li.querySelector(".show");
  if (b) b.addEventListener("click", function () { call("/api/show", { path: r.path }).then(function (x) { if (x.error) say(x.error); }); });
  ul.appendChild(li);
  S.counts[r.status]++;
  if (r.status === "failed") playOnce("worried");
}

/* ---------- converting ---------- */
var creepTimer = null;
function working(on) {
  S.working = on; $("#stage").classList.toggle("working", on); cl.state = on ? "work" : "idle"; restartClock(); step();
  $("#convert").hidden = on; $("#cancel").hidden = !on; $("#drop").style.opacity = on ? ".6" : "";
  clearInterval(creepTimer);
  if (on) creepTimer = setInterval(creep, 500);               // this timer only exists while a conversion runs
  else renderFiles();
}
function creep() {                                            // slowly advance the bar so it never looks stuck
  if (!S.working || !S.total) return;
  var c = .85 * (1 - Math.exp(-(Date.now() - S.lastResultAt) / 6000)), p = (S.results + c) / S.total;
  var cur = parseFloat($("#bar").style.width) / 100 || 0;
  if (p > cur) { $("#bar").style.width = Math.round(p * 100) + "%"; $("#progPct").textContent = Math.round(p * 100) + "%"; }
}
function startConvert() {
  if (S.working || !S.files.length || !S.calibre || lost) return;
  call("/api/convert", { ids: S.files.map(function (f) { return f.id; }), mode: S.mode, in_fmt: S.m3in, out_fmt: S.mode === 2 ? S.m2 : S.m3out, folder: S.folder, engine: engine })
    .then(function (r) {
      if (r.error) { say(r.error); return; }
      S.job = r.job; S.since = 0; S.results = 0; S.counts = { done: 0, skipped: 0, failed: 0 }; S.total = S.files.length; S.lastResultAt = Date.now();
      emptyList(); showCounts(); progress(.03, "Starting"); working(true); say("Working on it... file 1 of " + S.total + "."); poll();
    });
}
function poll() {
  if (!S.job) return;
  get("/api/job?id=" + S.job + "&since=" + S.since).then(function (j) {
    S.since = j.count;
    if (j.results.length) {
      j.results.forEach(function (r) { addResult(r); });
      S.lastResultAt = Date.now(); showCounts(); var ul = $("#list"); ul.lastElementChild.scrollIntoView({ block: "nearest" });
    }
    if (j.state === "running") {
      S.total = j.total; var n = j.index + 1;
      $("#progTxt").textContent = "Converting " + n + " of " + j.total + ":  " + j.current;
      say("Working on it... file " + n + " of " + j.total + ".");
      setTimeout(poll, 500);
    } else { finish(j.state === "cancelled"); }
  }).catch(function () { setTimeout(poll, 1000); });
}
function finish(cancelled) {
  var c = S.counts; S.job = null; working(false);
  progress(1, "Finished:  " + c.done + " done,  " + c.skipped + " skipped,  " + c.failed + " failed");
  if (cancelled) say("Stopped. " + c.done + " finished before you cancelled.");
  else if (c.failed === 0 && c.done) say("All done! " + c.done + " file" + (c.done === 1 ? "" : "s") + " converted." + (c.skipped ? " (" + c.skipped + " skipped.)" : ""));
  else if (!c.done && !c.failed) say("Nothing needed converting. The reasons are below.");
  else say("Finished: " + c.done + " done, " + c.skipped + " skipped, " + c.failed + " failed. The reasons are below.");
  if (!cancelled && c.done) setTimeout(function () { playOnce("cheer"); }, c.failed ? 1600 : 0);   // wait for "worried" to finish first
}
function cancel() { if (!S.working || !S.job) return; call("/api/cancel", { job: S.job }); say("Stopping..."); }

/* ---------- Calibre ---------- */
var versionTries = 0;
function applyState(st) {
  S.calibre = !!st.calibre; S.docsOut = st.docs_out || "";
  markerReady = !!st.marker;
  S.edge = st.edge !== false;
  var aiOk = st.ai_allowed !== false; $("#engAi").hidden = !aiOk; $("#engAi").previousElementSibling.hidden = !aiOk;   // the AI line and its heading
  /* Every engine needs Calibre. Without it they are greyed out with a note, until Calibre is found. */
  [].forEach.call(engMenu.querySelectorAll("button"), function (b) {
    var why = !S.calibre ? "Needs Calibre" : (b.dataset.v === "auto" && !S.edge) ? "Needs Microsoft Edge" : (b.dataset.v === "ai" && !markerReady) ? "Not installed" : "";
    b.disabled = !!why; var tag = b.querySelector("em"); if (!tag.dataset.orig) tag.dataset.orig = tag.textContent;
    tag.textContent = why || tag.dataset.orig;
  });
  if (!markerReady && engine === "ai") { engine = "auto"; savePref("ec_engine", engine); }
  if (!S.edge && engine === "auto") engine = "calibre";        // not saved: Auto comes back once Edge is there
  markEngine();
  clearTimeout(S.recheckTimer);                                  // missing Calibre: look again every 10 seconds, so it turns on by itself after installing
  if (!S.calibre) S.recheckTimer = setTimeout(function () { call("/api/recheck").then(function (s2) { var was = S.calibre; applyState(s2); if (!was && s2.calibre) say("Calibre found. Now choose your books!"); }); }, 10000);
  $("#banner").hidden = S.calibre;
  var calLabel = S.calibre ? (st.version ? "Calibre " + st.version + " ready" : "Calibre ready") : "Calibre not found";
  $("#calText").textContent = calLabel; $("#calStat").title = calLabel;       // narrow windows hide the words, the tooltip keeps them
  $("#calStat .dot").classList.toggle("bad", !S.calibre);
  renderFiles(); updateSave();
  if (!S.calibre) say("I need Calibre, a free ebook program, to convert. Press Install Calibre to open its official download page.");
  else if (!st.version && versionTries++ < 6) setTimeout(function () { call("/api/state").then(applyVersion); }, 2000);   // the program looks up the version in the background
}
function applyVersion(st) { if (st.version) { $("#calText").textContent = "Calibre " + st.version + " ready"; $("#calStat").title = $("#calText").textContent; } else if (versionTries++ < 6) setTimeout(function () { call("/api/state").then(applyVersion); }, 2000); }

/* ---------- wiring ---------- */
document.querySelectorAll(".tab").forEach(function (b, i, all) {
  b.addEventListener("click", function () { setMode(+b.dataset.mode); });
  b.addEventListener("keydown", function (e) {                 // tabs: arrow keys switch mode (standard tab behaviour)
    var j = e.key === "ArrowRight" ? i + 1 : e.key === "ArrowLeft" ? i - 1 : -1;
    if (j >= 0 && j < all.length) { e.preventDefault(); setMode(+all[j].dataset.mode, true); }
  });
});
$("#choose").addEventListener("click", chooseFiles);
$("#folderBtn").addEventListener("click", chooseFolder);
$("#resetFolder").addEventListener("click", function () { S.folder = null; updateSave(); });
$("#convert").addEventListener("click", startConvert);
$("#cancel").addEventListener("click", cancel);
$("#calm").addEventListener("click", function () {
  calm = !calm; this.setAttribute("aria-checked", String(calm)); $("#app").classList.toggle("calm", calm);
  try { localStorage.setItem("ec_calm", calm ? "1" : "0"); } catch (e) {} sl.timer = null; paintSleeper(!sheetEl.hidden);
  step(); say(calm ? "Calm mode on. Nothing moves." : "Calm mode off.");
});
$("#helpBtn").addEventListener("click", function () { var h = $("#help"); h.hidden = !h.hidden; this.setAttribute("aria-expanded", String(!h.hidden)); });
$("#getCal").addEventListener("click", function () { call("/api/get_calibre"); say("The official Calibre download page is opening in your browser. Run the installer there, then come back."); });
$("#chkCal").addEventListener("click", function () {
  call("/api/recheck").then(function (st) { applyState(st); if (st.calibre) say("Calibre found. Now choose your books!"); else say("Still no Calibre. Press Install Calibre, run the installer from that page, then come back."); });
});
/* drag and drop: the whole window accepts files, so a missed drop never makes the browser leave the app */
var dz = $("#drop"), dragCount = 0;
window.addEventListener("dragenter", function (ev) { ev.preventDefault(); dragCount++; dz.classList.add("over"); });
window.addEventListener("dragover", function (ev) { ev.preventDefault(); });
window.addEventListener("dragleave", function () { if (--dragCount <= 0) { dragCount = 0; dz.classList.remove("over"); } });
window.addEventListener("drop", function (ev) { ev.preventDefault(); dragCount = 0; dz.classList.remove("over"); dropFiles(ev.dataTransfer && ev.dataTransfer.files); });
document.addEventListener("keydown", function (e) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "o") { e.preventDefault(); chooseFiles(); }
  else if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); if (!$("#convert").disabled) startConvert(); }
  else if (e.key === "Escape" && S.working) cancel();
});

/* heartbeat: tells the program the window is still open; if it stops answering, say so */
var misses = 0;
setInterval(function () {
  get("/api/ping").then(function () { misses = 0; }).catch(function () {
    if (++misses >= 3 && !lost) { lost = true; $("#convert").disabled = true; say("The converter program has stopped. Close this window and start Ebook Converter again."); }
  });
}, 8000);

/* tell the program when this window is closed, so it can stop by itself */
window.addEventListener("pagehide", function () { try { navigator.sendBeacon("/api/bye?t=" + encodeURIComponent(TOKEN)); } catch (e) {} });

/* ---------- fitting to the window (the layout never wraps; letters and Foldy simply get smaller) ---------- */
var TITLE_COLS = 29 + 53;                                   // dot columns of "EBOOK" + "CONVERTER"
var TITLE_EXTRA = 2 * (14 + 16 + 4) + 10;                   // the two boxes' padding, borders and the gap between them
var lastCell = 0, lastS = 0;
function layoutTitle() {
  var avail = $("#h1a").parentNode.clientWidth;
  var cell = Math.max(3, Math.min(6, Math.floor((avail - TITLE_EXTRA) / TITLE_COLS)));   // whole-pixel size: 3 to 6
  if (cell === lastCell) return; lastCell = cell;
  fillBox($("#h1a"), dots("EBOOK", cell), true); fillBox($("#h1b"), dots("CONVERTER", cell), false);
}
/* put the pixel letters in a title box and draw its outline as one orange line. cut = the bottom-right corner is cut (14 px). */
function fillBox(box, html, cut) {
  var t = box.querySelector(".t"); if (!t) { t = document.createElement("span"); t.className = "t"; t.style.display = "block"; box.appendChild(t); }
  t.innerHTML = html;
  var w = box.offsetWidth, h = box.offsetHeight, c = 14, svg = box.querySelector(".frame");
  if (!svg) { svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"); svg.setAttribute("class", "frame"); svg.setAttribute("aria-hidden", "true");
    svg.appendChild(document.createElementNS("http://www.w3.org/2000/svg", "polygon")); box.appendChild(svg); }
  svg.setAttribute("width", w); svg.setAttribute("height", h); svg.setAttribute("viewBox", "0 0 " + w + " " + h);
  var pts = cut ? [1, 1, w - 1, 1, w - 1, h - 1 - c, w - 1 - c, h - 1, 1, h - 1] : [1, 1, w - 1, 1, w - 1, h - 1, 1, h - 1];   // 1 px inside, so the 2 px line is crisp
  svg.firstChild.setAttribute("points", pts.join(" "));
}
function layoutStage() {
  var w = $("#ped").clientWidth || 360;
  var s = Math.max(3, Math.min(innerWidth < 700 ? 6 : 8, Math.floor(w / 40)));   // one mascot pixel = s screen pixels (whole numbers stay crisp)
  if (s === lastS) return; lastS = s; $("#stage").style.setProperty("--s", s + "px");
}
/* The drop-box heading is plain uppercase text in the black band (no pixel styling). It wraps by itself in narrow windows. */
function fitDropTitle() {
  var t = S.files.length > 0 ? "ADD MORE FILES" : "DROP THE FILES HERE", h = $("#dropTitle");
  if (h.textContent !== t) h.textContent = t;
}
var relayoutQueued = false;
function relayout() {
  if (relayoutQueued) return; relayoutQueued = true;
  requestAnimationFrame(function () { relayoutQueued = false; layoutTitle(); layoutStage(); fitDropTitle(); });
}
if (window.ResizeObserver) new ResizeObserver(relayout).observe($("#app")); else window.addEventListener("resize", relayout);

/* ---------- start ---------- */
layoutTitle(); layoutStage();
$("#calm").setAttribute("aria-checked", String(calm)); if (calm) $("#app").classList.add("calm");
showCounts(); setMode(1); fitDropTitle(); step();
call("/api/state").then(function (st) { applyState(st); if (st.calibre) say("Hi, I'm Foldy! Choose your books and I'll turn them into PDFs."); });
})();
