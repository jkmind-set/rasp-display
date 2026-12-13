/** TrackMate Companion View — SPI-safe Expressive Robot Face + 3x2 Room Deck + Live Mini-Map. */

import { api } from "../api.js";
import { icon } from "../icons.js";

const ROOM_SUBTITLES = {
  hallway: "Center · Home",
  bedroom: "North",
  study: "East",
  hall: "South",
  portico: "Southwest",
  kitchen: "West",
};

function buildFaceSvg(mood, lookDir, blinking) {
  // lookDir in {-1, 0, 1} -> discrete horizontal shift (SPI-safe, no 60fps animation)
  const dx = lookDir * 10;

  if (mood === "offline") {
    return `
      <g stroke="#475569" stroke-width="10" stroke-linecap="round" fill="none">
        <line x1="78" y1="78" x2="146" y2="78"/>
        <line x1="214" y1="78" x2="282" y2="78"/>
      </g>
      <text x="302" y="44" fill="#475569" font-size="22" font-weight="700" font-family="system-ui, sans-serif">z</text>
      <text x="320" y="30" fill="#334155" font-size="16" font-weight="700" font-family="system-ui, sans-serif">Z</text>
    `;
  }

  if (mood === "arrived") {
    return `
      <g stroke="#34d399" stroke-width="12" stroke-linecap="round" fill="none">
        <path d="M 76 88 Q 112 42 148 88"/>
        <path d="M 212 88 Q 248 42 284 88"/>
      </g>
      <path d="M 164 116 Q 180 130 196 116" stroke="#34d399" stroke-width="6" stroke-linecap="round" fill="none" opacity="0.85"/>
    `;
  }

  if (mood === "charging") {
    return `
      <g stroke="#34d399" stroke-width="11" stroke-linecap="round" fill="none">
        <path d="M 74 82 Q 110 56 146 82"/>
        <path d="M 210 82 Q 246 56 282 82"/>
      </g>
      <path d="M 164 114 Q 178 124 192 114" stroke="#34d399" stroke-width="5" stroke-linecap="round" fill="none" opacity="0.8"/>
      <polygon points="318,22 298,64 316,64 306,104 336,54 316,54" fill="#fbbf24"/>
    `;
  }

  if (mood === "sleepy") {
    return `
      <g fill="#f59e0b">
        <path d="M 74 78 C 74 102, 150 102, 150 78 L 150 74 L 74 74 Z"/>
        <path d="M 210 78 C 210 102, 286 102, 286 78 L 286 74 L 210 74 Z"/>
      </g>
      <g stroke="#fbbf24" stroke-width="6" stroke-linecap="round">
        <line x1="72" y1="74" x2="152" y2="74"/>
        <line x1="208" y1="74" x2="288" y2="74"/>
      </g>
      <text x="304" y="48" fill="#f59e0b" font-size="22" font-weight="700" font-family="system-ui, sans-serif">z</text>
      <text x="322" y="32" fill="#d97706" font-size="16" font-weight="700" font-family="system-ui, sans-serif">Z</text>
    `;
  }

  if (mood === "recovering") {
    return `
      <g fill="#f59e0b">
        <rect x="${76 + dx}" y="38" width="72" height="72" rx="22"/>
        <rect x="${212 + dx}" y="58" width="72" height="44" rx="18"/>
      </g>
      <circle cx="${126 + dx}" cy="58" r="9" fill="#090c12" opacity="0.35"/>
      <text x="304" y="46" fill="#fbbf24" font-size="30" font-weight="800" font-family="system-ui, sans-serif">?</text>
    `;
  }

  if (blinking) {
    const color = mood === "exploring" ? "#34d399" : "#38bdf8";
    return `
      <g stroke="${color}" stroke-width="11" stroke-linecap="round">
        <line x1="${76 + dx}" y1="76" x2="${148 + dx}" y2="76"/>
        <line x1="${212 + dx}" y1="76" x2="${284 + dx}" y2="76"/>
      </g>
    `;
  }

  if (mood === "navigating") {
    return `
      <g fill="#38bdf8">
        <rect x="${76 + dx}" y="38" width="74" height="74" rx="22"/>
        <rect x="${210 + dx}" y="38" width="74" height="74" rx="22"/>
      </g>
      <!-- Subtle determined brow angle -->
      <polygon points="${70 + dx},32 ${156 + dx},48 ${156 + dx},28 ${70 + dx},28" fill="#090c12"/>
      <polygon points="${290 + dx},32 ${204 + dx},48 ${204 + dx},28 ${290 + dx},28" fill="#090c12"/>
      <circle cx="${126 + dx}" cy="60" r="8" fill="#e0f2fe" opacity="0.7"/>
      <circle cx="${260 + dx}" cy="60" r="8" fill="#e0f2fe" opacity="0.7"/>
    `;
  }

  if (mood === "exploring") {
    return `
      <g fill="#34d399">
        <rect x="${74 + dx}" y="34" width="76" height="82" rx="26"/>
        <rect x="${210 + dx}" y="34" width="76" height="82" rx="26"/>
      </g>
      <circle cx="${112 + dx * 1.4}" cy="70" r="14" fill="#064e3b"/>
      <circle cx="${248 + dx * 1.4}" cy="70" r="14" fill="#064e3b"/>
      <circle cx="${118 + dx * 1.4}" cy="64" r="5" fill="#d1fae5"/>
      <circle cx="${254 + dx * 1.4}" cy="64" r="5" fill="#d1fae5"/>
    `;
  }

  // Default: calm idle cyan eyes
  return `
    <g fill="#38bdf8">
      <rect x="${76 + dx}" y="36" width="74" height="78" rx="24"/>
      <rect x="${210 + dx}" y="36" width="74" height="78" rx="24"/>
    </g>
    <circle cx="${126 + dx}" cy="58" r="9" fill="#e0f2fe" opacity="0.65"/>
    <circle cx="${260 + dx}" cy="58" r="9" fill="#e0f2fe" opacity="0.65"/>
  `;
}

export function createTrackMateView(container, ctx) {
  container.innerHTML = `
    <div class="tm-root" id="tm-root">
      <!-- SUB-VIEW 1: EXPRESSIVE ROBOT FACE -->
      <section class="tm-pane tm-face-pane active" id="tm-pane-face">
        <div class="tm-face-top">
          <div class="tm-identity">
            <span class="tm-dot" id="tm-face-dot"></span>
            <span class="tm-name" id="tm-face-name">TrackMate</span>
            <span class="tm-demo-tag" id="tm-demo-tag" style="display:none;">DEMO</span>
          </div>
          <div class="tm-top-right">
            <span class="tm-batt-pill" id="tm-face-batt">--%</span>
            <button type="button" class="tm-chip-btn" id="tm-btn-to-rooms">Rooms</button>
          </div>
        </div>

        <div class="tm-face-stage" id="tm-face-tap" role="button" tabindex="0" aria-label="Tap face for room controls">
          <svg id="tm-face-svg" class="tm-face-svg" viewBox="0 0 360 150" aria-hidden="true"></svg>
        </div>

        <div class="tm-face-bottom">
          <div class="tm-status-wrap">
            <div class="tm-status-main" id="tm-face-status">Checking TrackMate...</div>
            <div class="tm-status-hint" id="tm-face-hint">Tap face for rooms · E-STOP</div>
          </div>
          <div class="tm-face-actions">
            <button type="button" class="tm-demo-launch-btn" id="tm-btn-preview-demo" style="display:none;">Preview Demo</button>
            <button type="button" class="tm-estop-sm" id="tm-face-estop" style="display:none;">${icon("stop")} STOP</button>
          </div>
        </div>
      </section>

      <!-- SUB-VIEW 2: 3x2 ROOM PICKER & E-STOP DECK -->
      <section class="tm-pane tm-deck-pane" id="tm-pane-rooms">
        <div class="tm-deck-inner">
          <div class="tm-deck-header">
            <div class="tm-deck-title-group">
              <span class="section-title">TrackMate</span>
              <span class="tm-mini-stat" id="tm-deck-stat">--</span>
            </div>
            <div class="tm-deck-actions">
              <button type="button" class="tm-chip-btn" id="tm-btn-find-me">Find Me</button>
              <button type="button" class="tm-chip-btn" id="tm-btn-to-map">${icon("map")} Map</button>
              <button type="button" class="tm-chip-btn" id="tm-btn-to-face">Face</button>
              <button type="button" class="tm-estop-btn" id="tm-deck-estop">${icon("stop")} STOP</button>
            </div>
          </div>

          <div class="tm-room-grid" id="tm-room-grid"></div>

          <div class="tm-demo-bar" id="tm-demo-bar" style="display:none;">
            <span class="tm-demo-bar-label">Demo:</span>
            <button type="button" class="tm-demo-mini" data-demo-action="charging">Charge</button>
            <button type="button" class="tm-demo-mini" data-demo-action="reroute">Reroute</button>
            <button type="button" class="tm-demo-mini" data-demo-action="sleepy">Low Batt</button>
            <button type="button" class="tm-demo-mini" data-demo-action="exit">Exit</button>
          </div>
        </div>
      </section>

      <!-- SUB-VIEW 3: LIVE MINI-MAP (house.pgm + live dot) -->
      <section class="tm-pane tm-map-pane" id="tm-pane-map">
        <div class="tm-map-layout">
          <div class="tm-map-canvas-wrap">
            <img id="tm-map-img" class="tm-map-img" alt="House floorplan" />
            <svg id="tm-map-svg" class="tm-map-svg" viewBox="0 0 196 193" preserveAspectRatio="xMidYMid meet"></svg>
          </div>
          <div class="tm-map-side">
            <div class="tm-map-card">
              <div class="tm-map-card-label">Location</div>
              <div class="tm-map-card-val" id="tm-map-room">--</div>
              <div class="tm-map-card-sub" id="tm-map-sub">--</div>
            </div>
            <div class="tm-map-card">
              <div class="tm-map-card-label">Battery</div>
              <div class="tm-map-card-val" id="tm-map-batt">--%</div>
            </div>
            <div class="tm-map-btns">
              <button type="button" class="tm-chip-btn" id="tm-map-to-rooms">Rooms</button>
              <button type="button" class="tm-chip-btn" id="tm-map-to-face">Face</button>
            </div>
            <button type="button" class="tm-chip-btn" id="tm-map-find-me" style="width:100%;">Find My Room</button>
            <button type="button" class="tm-estop-btn tm-estop-full" id="tm-map-estop">${icon("stop")} E-STOP</button>
          </div>
        </div>
      </section>
    </div>
  `;

  const paneFace = container.querySelector("#tm-pane-face");
  const paneRooms = container.querySelector("#tm-pane-rooms");
  const paneMap = container.querySelector("#tm-pane-map");

  const faceDot = container.querySelector("#tm-face-dot");
  const faceDemoTag = container.querySelector("#tm-demo-tag");
  const faceBatt = container.querySelector("#tm-face-batt");
  const faceSvg = container.querySelector("#tm-face-svg");
  const faceTap = container.querySelector("#tm-face-tap");
  const faceStatus = container.querySelector("#tm-face-status");
  const faceHint = container.querySelector("#tm-face-hint");
  const btnPreviewDemo = container.querySelector("#tm-btn-preview-demo");
  const btnFaceEstop = container.querySelector("#tm-face-estop");
  const btnToRooms = container.querySelector("#tm-btn-to-rooms");

  const deckStat = container.querySelector("#tm-deck-stat");
  const roomGrid = container.querySelector("#tm-room-grid");
  const demoBar = container.querySelector("#tm-demo-bar");
  const btnToMap = container.querySelector("#tm-btn-to-map");
  const btnToFace = container.querySelector("#tm-btn-to-face");
  const btnFindMe = container.querySelector("#tm-btn-find-me");
  const btnDeckEstop = container.querySelector("#tm-deck-estop");

  const mapImg = container.querySelector("#tm-map-img");
  const mapSvg = container.querySelector("#tm-map-svg");
  const mapRoom = container.querySelector("#tm-map-room");
  const mapSub = container.querySelector("#tm-map-sub");
  const mapBatt = container.querySelector("#tm-map-batt");
  const btnMapToRooms = container.querySelector("#tm-map-to-rooms");
  const btnMapToFace = container.querySelector("#tm-map-to-face");
  const btnMapFindMe = container.querySelector("#tm-map-find-me");
  const btnMapEstop = container.querySelector("#tm-map-estop");

  let subView = "face"; // "face" | "rooms" | "map"
  let lastStatus = null;
  let rooms = [];
  let roomsLoaded = false;
  let mapLoadedForDemo = null;
  let lastFaceSignature = "";
  let blinking = false;
  let blinkTimer = null;
  let scanStep = 0;

  function setSubView(next) {
    subView = next;
    paneFace.classList.toggle("active", next === "face");
    paneRooms.classList.toggle("active", next === "rooms");
    paneMap.classList.toggle("active", next === "map");

    // Hide dock on full-screen online Robot Face; show dock on rooms/map/offline
    if (ctx.getMode() === "trackmate") {
      const onlineFace = next === "face" && lastStatus && lastStatus.online;
      ctx.setDockVisible(!onlineFace);
    }

    if (next === "rooms") {
      renderRooms();
    } else if (next === "map") {
      ensureMapImage();
      renderMapOverlay();
    } else {
      renderFace();
    }
  }

  function ensureMapImage() {
    const isDemo = Boolean(lastStatus?.demo);
    if (mapLoadedForDemo !== isDemo) {
      mapLoadedForDemo = isDemo;
      mapImg.src = `/api/trackmate/map.png?d=${isDemo ? 1 : 0}&t=${Date.now()}`;
    }
  }

  async function loadRooms() {
    try {
      const data = await api.getTrackMateRooms();
      rooms = data.rooms || [];
      roomsLoaded = true;
      if (subView === "rooms") renderRooms();
      if (subView === "map") renderMapOverlay();
    } catch {
      // keep fallback
    }
  }

  function computeLookDir(st) {
    if (!st || !st.online) return 0;
    const mood = st.mood || "idle";
    if (mood === "exploring") {
      scanStep = (scanStep + 1) % 4;
      return scanStep === 0 ? -1 : scanStep === 2 ? 1 : 0;
    }
    const az = st.velocity?.angular_z ?? 0;
    if (az > 0.12) return -1; // turning left
    if (az < -0.12) return 1; // turning right
    return 0;
  }

  function renderFace() {
    const st = lastStatus;
    const online = Boolean(st?.online);
    paneFace.classList.toggle("with-dock", !online);
    const mood = online ? (st.mood || "idle") : "offline";
    const lookDir = computeLookDir(st);

    const sig = `${mood}:${lookDir}:${blinking ? 1 : 0}`;
    if (sig !== lastFaceSignature) {
      lastFaceSignature = sig;
      faceSvg.innerHTML = buildFaceSvg(mood, lookDir, blinking);
    }

    faceDot.className = `tm-dot ${online ? (st.low_battery ? "warn" : "online") : "offline"}`;
    faceDemoTag.style.display = st?.demo ? "inline-flex" : "none";

    if (online && st.battery_pct !== null && st.battery_pct !== undefined) {
      const vPart = st.battery_v ? ` · ${st.battery_v.toFixed(1)}V` : "";
      const chPrefix = st.charging ? "⚡ " : "";
      faceBatt.textContent = `${chPrefix}${st.battery_pct}%${vPart}`;
      faceBatt.classList.toggle("low", Boolean(st.low_battery) && !st.charging);
      faceBatt.style.display = "inline-flex";
    } else {
      faceBatt.style.display = "none";
    }

    faceStatus.textContent = st?.status_text || "TrackMate is offline";
    if (!online) {
      faceHint.textContent = "Start house_nav.launch.py on TrackMate, or preview Demo";
      btnPreviewDemo.style.display = "inline-flex";
      btnFaceEstop.style.display = "none";
      btnToRooms.style.display = "none";
    } else {
      faceHint.textContent = st.moving ? "Tap face for rooms · Map" : "Tap face to send TrackMate";
      btnPreviewDemo.style.display = "none";
      btnFaceEstop.style.display = st.moving ? "inline-flex" : "none";
      btnToRooms.style.display = "inline-flex";
    }
  }

  function renderRooms() {
    const st = lastStatus;
    const battText = st?.battery_pct != null ? `${st.battery_pct}%` : "--";
    const locText = st?.online ? `${st.room_label || "Ready"} · ${battText}` : "Offline";
    deckStat.textContent = st?.demo ? `DEMO · ${locText}` : locText;
    demoBar.style.display = st?.demo ? "flex" : "none";

    roomGrid.innerHTML = "";
    const list = rooms.slice(0, 6);
    list.forEach((r) => {
      const isCurrent = st?.online && st.room === r.id && !st.moving;
      const isTarget = st?.online && st.target_room === r.id && st.nav_state === "navigating";
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `tm-room-tile${isCurrent ? " here" : ""}${isTarget ? " target" : ""}`;
      btn.disabled = !st?.online;

      let sub = ROOM_SUBTITLES[r.id] || `${r.x.toFixed(1)}, ${r.y.toFixed(1)}`;
      if (isTarget) {
        sub = st.distance_remaining != null ? `Going · ${st.distance_remaining.toFixed(1)}m` : "Heading here...";
      } else if (isCurrent) {
        sub = "TrackMate is here";
      }

      btn.innerHTML = `
        <div class="tm-room-top">
          <span class="tm-room-icon">${icon("pin")}</span>
          <span class="tm-room-dot"></span>
        </div>
        <div>
          <div class="tm-room-name"></div>
          <div class="tm-room-sub"></div>
        </div>
      `;
      btn.querySelector(".tm-room-name").textContent = r.name;
      btn.querySelector(".tm-room-sub").textContent = sub;

      btn.addEventListener("click", () => handleGoRoom(r));
      roomGrid.appendChild(btn);
    });
  }

  function worldToPx(x, y, meta) {
    const px = (x - meta.origin_x) / meta.resolution;
    const py = meta.height - 1 - (y - meta.origin_y) / meta.resolution;
    return [px, py];
  }

  function renderMapOverlay() {
    const st = lastStatus;
    const meta = st?.map_meta || { width: 196, height: 193, resolution: 0.05, origin_x: -4.41, origin_y: -5.38 };
    mapSvg.setAttribute("viewBox", `0 0 ${meta.width} ${meta.height}`);

    mapRoom.textContent = st?.online ? (st.room_label || "Unknown") : "Offline";
    if (st?.nav_state === "navigating" && st.target_label) {
      const rem = st.distance_remaining != null ? ` (${st.distance_remaining.toFixed(1)}m)` : "";
      mapSub.textContent = `→ ${st.target_label}${rem}`;
    } else if (st?.pose?.known) {
      mapSub.textContent = `(${st.pose.x.toFixed(1)}, ${st.pose.y.toFixed(1)})`;
    } else {
      mapSub.textContent = "--";
    }
    mapBatt.textContent = st?.battery_pct != null ? `${st.battery_pct}%` : "--%";

    let svg = "";

    // Room markers
    rooms.forEach((r) => {
      const [rx, ry] = worldToPx(r.x, r.y, meta);
      const isTarget = st?.target_room === r.id && st?.nav_state === "navigating";
      const fill = isTarget ? "#f59e0b" : "#94a3b8";
      svg += `<circle cx="${rx.toFixed(1)}" cy="${ry.toFixed(1)}" r="${isTarget ? 4.5 : 3}" fill="${fill}"/>`;
      svg += `<text x="${(rx + 5).toFixed(1)}" y="${(ry + 3).toFixed(1)}" fill="${isTarget ? "#fbbf24" : "#cbd5e1"}" font-size="8.5" font-weight="700" font-family="system-ui, sans-serif">${r.name}</text>`;
    });

    // Live robot pose & target path line
    if (st?.online && st.pose?.known) {
      const [px, py] = worldToPx(st.pose.x, st.pose.y, meta);
      if (st.target_room && st.nav_state === "navigating") {
        const tgt = rooms.find((r) => r.id === st.target_room);
        if (tgt) {
          const [tx, ty] = worldToPx(tgt.x, tgt.y, meta);
          svg += `<line x1="${px.toFixed(1)}" y1="${py.toFixed(1)}" x2="${tx.toFixed(1)}" y2="${ty.toFixed(1)}" stroke="#f59e0b" stroke-width="1.8" stroke-dasharray="4 3"/>`;
        }
      }
      // Heading arrow (remember image Y is inverted from ROS Y)
      const yaw = st.pose.yaw || 0;
      const hx = px + Math.cos(yaw) * 12;
      const hy = py - Math.sin(yaw) * 12;
      svg += `<line x1="${px.toFixed(1)}" y1="${py.toFixed(1)}" x2="${hx.toFixed(1)}" y2="${hy.toFixed(1)}" stroke="#38bdf8" stroke-width="2.5" stroke-linecap="round"/>`;
      svg += `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="6" fill="#38bdf8" stroke="#090c12" stroke-width="2"/>`;
    }

    mapSvg.innerHTML = svg;
  }

  async function handleGoRoom(room) {
    ctx.showToast(`Sending TrackMate to ${room.name}...`);
    try {
      await api.trackMateGo(room.id);
      setSubView("face");
      await ctx.refreshTrackMateNow?.();
    } catch (err) {
      ctx.showToast(`Failed: ${err.message}`);
    }
  }

  async function handleEstop(e) {
    e?.stopPropagation();
    ctx.showToast("E-STOP sent to TrackMate!");
    try {
      await api.trackMateStop();
      await ctx.refreshTrackMateNow?.();
    } catch {
      ctx.showToast("E-STOP failed (check connection)");
    }
  }

  async function handleFindMe(e) {
    e?.stopPropagation();
    ctx.showToast("Scanning room with LiDAR...");
    try {
      await api.trackMateLocalize();
      setSubView("face");
      await ctx.refreshTrackMateNow?.();
    } catch (err) {
      ctx.showToast(`Find Me unavailable: ${err.message}`);
    }
  }

  async function handleToggleDemo(enabled, mood = null) {
    try {
      await api.setTrackMateDemo(enabled, mood);
      if (enabled) {
        ctx.showToast(mood ? `Demo mood: ${mood}` : "TrackMate Demo Mode active");
      } else {
        ctx.showToast("Exited Demo Mode");
      }
      await ctx.refreshTrackMateNow?.();
    } catch {
      ctx.showToast("Could not toggle Demo Mode");
    }
  }

  // Event listeners
  faceTap.addEventListener("click", () => {
    if (!lastStatus?.online) {
      ctx.setDockVisible(true);
      return;
    }
    setSubView("rooms");
  });

  btnToRooms.addEventListener("click", (e) => {
    e.stopPropagation();
    setSubView("rooms");
  });

  btnToFace.addEventListener("click", () => setSubView("face"));
  btnToMap.addEventListener("click", () => setSubView("map"));
  btnFindMe.addEventListener("click", handleFindMe);
  btnMapToRooms.addEventListener("click", () => setSubView("rooms"));
  btnMapToFace.addEventListener("click", () => setSubView("face"));
  btnMapFindMe.addEventListener("click", handleFindMe);

  btnFaceEstop.addEventListener("click", handleEstop);
  btnDeckEstop.addEventListener("click", handleEstop);
  btnMapEstop.addEventListener("click", handleEstop);

  btnPreviewDemo.addEventListener("click", (e) => {
    e.stopPropagation();
    handleToggleDemo(true);
  });

  demoBar.querySelectorAll("[data-demo-action]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const act = btn.dataset.demoAction;
      if (act === "exit") {
        await handleToggleDemo(false);
        setSubView("face");
      } else if (act === "charging") {
        await handleToggleDemo(true, "charging");
        setSubView("face");
      } else if (act === "reroute") {
        await handleToggleDemo(true, "recovering");
        setSubView("face");
      } else if (act === "sleepy") {
        await handleToggleDemo(true, "sleepy");
        setSubView("face");
      } else if (act === "explore") {
        await api.trackMateExplore("start");
        await ctx.refreshTrackMateNow?.();
        setSubView("face");
      }
    });
  });

  // Gentle discrete blink timer (once every 4.5s, ONLY when on idle/navigating face)
  function scheduleBlink() {
    clearTimeout(blinkTimer);
    blinkTimer = setTimeout(() => {
      if (
        ctx.getMode() === "trackmate" &&
        subView === "face" &&
        lastStatus?.online &&
        (lastStatus.mood === "idle" || lastStatus.mood === "navigating" || lastStatus.mood === "exploring")
      ) {
        blinking = true;
        renderFace();
        setTimeout(() => {
          blinking = false;
          renderFace();
        }, 170);
      }
      scheduleBlink();
    }, 4500);
  }
  scheduleBlink();
  loadRooms();

  return {
    onEnter(opts = {}) {
      if (!roomsLoaded) loadRooms();
      setSubView(opts.subView || "face");
      if (lastStatus) {
        renderFace();
        if (subView === "rooms") renderRooms();
        if (subView === "map") renderMapOverlay();
      }
    },
    onStatusUpdate(st) {
      const prevOnline = Boolean(lastStatus?.online);
      lastStatus = st;
      if (st?.online && !prevOnline && !roomsLoaded) {
        loadRooms();
      }
      if (ctx.getMode() !== "trackmate") return;

      if (subView === "face") {
        ctx.setDockVisible(!st?.online);
        renderFace();
      } else if (subView === "rooms") {
        renderRooms();
      } else if (subView === "map") {
        ensureMapImage();
        renderMapOverlay();
      }
    },
    showFace() {
      setSubView("face");
    },
    getSubView() {
      return subView;
    },
  };
}
