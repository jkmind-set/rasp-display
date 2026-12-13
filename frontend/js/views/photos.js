/** Photo Frame view — crossfade slideshow with touch swipe, HUD, and rclone sync. */

import { api } from "../api.js";
import { icon } from "../icons.js";

function shuffleArray(arr) {
  const copy = [...arr];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

export function createPhotosView(container, ctx) {
  container.innerHTML = `
    <div class="photo-stage" id="photo-stage">
      <img id="photo-a" class="photo-layer" alt="" draggable="false" />
      <img id="photo-b" class="photo-layer" alt="" draggable="false" />
      <div id="photo-empty" class="photo-empty" style="display:none;">
        <h2>No photos found</h2>
        <p>Add images to <code id="photo-dir-label">~/Pictures/frame</code> or tap Sync.</p>
        <button type="button" class="icon-btn" id="empty-sync-btn">${icon("sync")} Sync Google Drive</button>
      </div>
      <div id="photo-overlay" class="photo-overlay-pill">
        <span class="photo-overlay-time" id="overlay-time">--:--</span>
        <span class="photo-overlay-meta" id="overlay-meta"></span>
      </div>
      <button type="button" id="photo-tm-pill" class="photo-tm-pill hidden" aria-label="Open TrackMate">
        <span class="photo-tm-dot" id="photo-tm-dot"></span>
        <span id="photo-tm-text">TrackMate</span>
      </button>
      <div id="photo-hud" class="photo-hud">
        <div class="hud-top">
          <span class="hud-badge" id="hud-info">Loading photos...</span>
          <button type="button" class="icon-btn" id="hud-sync" title="Sync Google Drive">
            ${icon("sync")}<span>Sync</span>
          </button>
        </div>
        <div class="hud-controls">
          <button type="button" class="icon-btn" id="hud-prev" aria-label="Previous">${icon("prev")}</button>
          <button type="button" class="icon-btn primary" id="hud-play" aria-label="Play or Pause">${icon("pause")}</button>
          <button type="button" class="icon-btn" id="hud-next" aria-label="Next">${icon("next")}</button>
        </div>
      </div>
    </div>
  `;

  const stage = container.querySelector("#photo-stage");
  const imgA = container.querySelector("#photo-a");
  const imgB = container.querySelector("#photo-b");
  const emptyEl = container.querySelector("#photo-empty");
  const dirLabel = container.querySelector("#photo-dir-label");
  const emptySyncBtn = container.querySelector("#empty-sync-btn");
  const overlayPill = container.querySelector("#photo-overlay");
  const overlayTime = container.querySelector("#overlay-time");
  const overlayMeta = container.querySelector("#overlay-meta");
  const tmPill = container.querySelector("#photo-tm-pill");
  const tmDot = container.querySelector("#photo-tm-dot");
  const tmText = container.querySelector("#photo-tm-text");
  const hud = container.querySelector("#photo-hud");
  const hudInfo = container.querySelector("#hud-info");
  const hudSync = container.querySelector("#hud-sync");
  const hudPrev = container.querySelector("#hud-prev");
  const hudNext = container.querySelector("#hud-next");
  const hudPlay = container.querySelector("#hud-play");

  let photos = [];
  let order = [];
  let index = 0;
  let activeLayer = 0; // 0 => imgA, 1 => imgB
  let paused = false;
  let slideTimer = null;
  let hudTimer = null;
  let hudVisible = false;
  let weatherSummary = "";
  let tmOnline = false;

  function getPhotoCfg() {
    return ctx.getSettings().photos || {};
  }

  function applyPhotoClasses() {
    const cfg = getPhotoCfg();
    const isContain = cfg.fit_mode === "contain";
    const kb = cfg.ken_burns !== false;
    [imgA, imgB].forEach((img) => {
      img.classList.toggle("fit-contain", isContain);
      img.classList.toggle("ken-burns", kb);
    });
    overlayPill.classList.toggle("hidden", cfg.show_overlay === false);
  }

  function updateOverlayClock() {
    const now = new Date();
    const hh = String(now.getHours()).padStart(2, "0");
    const mm = String(now.getMinutes()).padStart(2, "0");
    const nextTime = `${hh}:${mm}`;
    if (overlayTime.textContent !== nextTime) {
      overlayTime.textContent = nextTime;
    }
    const dateStr = now.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
    const nextMeta = weatherSummary ? `${dateStr} · ${weatherSummary}` : dateStr;
    if (overlayMeta.textContent !== nextMeta) {
      overlayMeta.textContent = nextMeta;
    }
  }

  function setHudVisible(visible) {
    hudVisible = visible;
    hud.classList.toggle("visible", visible);
    overlayPill.classList.toggle("hud-open", visible);
    tmPill.classList.toggle("hidden", !tmOnline || visible);
    ctx.setDockVisible(visible);
    clearTimeout(hudTimer);
    if (visible) {
      hudTimer = setTimeout(() => {
        if (ctx.getMode() === "photos") {
          setHudVisible(false);
        }
      }, 6000);
    }
  }

  function showCurrentPhoto() {
    if (!order.length) {
      emptyEl.style.display = "flex";
      imgA.classList.remove("visible");
      imgB.classList.remove("visible");
      hudInfo.textContent = "0 photos";
      return;
    }

    emptyEl.style.display = "none";
    const photo = order[index % order.length];
    const nextLayer = activeLayer === 0 ? imgB : imgA;
    const prevLayer = activeLayer === 0 ? imgA : imgB;

    const loader = new Image();
    loader.onload = () => {
      nextLayer.src = loader.src;
      // Reset animation frame cleanly for Ken Burns
      nextLayer.classList.remove("visible");
      void nextLayer.offsetWidth;
      applyPhotoClasses();
      nextLayer.classList.add("visible");
      prevLayer.classList.remove("visible");
      activeLayer = activeLayer === 0 ? 1 : 0;
    };
    loader.src = `${photo.url}&w=960&h=640`;

    hudInfo.textContent = `${(index % order.length) + 1}/${order.length} · ${photo.filename}`;
  }

  function scheduleNext() {
    clearInterval(slideTimer);
    if (paused) return;
    const intervalMs = Math.max(3, getPhotoCfg().interval_seconds || 10) * 1000;
    slideTimer = setInterval(() => {
      if (ctx.getMode() === "photos" && order.length > 1) {
        index = (index + 1) % order.length;
        showCurrentPhoto();
      }
    }, intervalMs);
  }

  function step(delta) {
    if (!order.length) return;
    index = (index + delta + order.length) % order.length;
    showCurrentPhoto();
    scheduleNext();
  }

  async function refreshPhotos(preserveCurrent = true) {
    try {
      const data = await api.getPhotos();
      dirLabel.textContent = data.directory || "~/Pictures/frame";
      const currentId = order[index]?.id;
      const prevIds = photos.map((p) => p.id).join(",");
      photos = data.photos || [];
      const nextIds = photos.map((p) => p.id).join(",");

      if (!preserveCurrent || prevIds !== nextIds || !order.length) {
        order = getPhotoCfg().shuffle ? shuffleArray(photos) : [...photos];
        if (currentId) {
          const found = order.findIndex((p) => p.id === currentId);
          index = found >= 0 ? found : 0;
        } else {
          index = 0;
        }
        showCurrentPhoto();
      }
    } catch (err) {
      hudInfo.textContent = "Unable to load photos";
    }
  }

  async function refreshWeatherPill() {
    try {
      const w = await api.getWeather();
      if (w.ok && w.temperature !== null) {
        weatherSummary = `${w.temperature}${w.unit}`;
        updateOverlayClock();
      }
    } catch {
      // ignore offline
    }
  }

  async function handleSync(e) {
    e?.stopPropagation();
    ctx.showToast("Syncing Google Drive...");
    try {
      const state = await api.triggerPhotoSync();
      ctx.showToast(state.last_message || "Sync started");
      if (state.running) {
        const poll = setInterval(async () => {
          try {
            const s = await api.getPhotoSyncStatus();
            if (!s.running) {
              clearInterval(poll);
              ctx.showToast(s.last_message || "Sync finished");
              refreshPhotos(false);
            }
          } catch {
            clearInterval(poll);
          }
        }, 2000);
      } else {
        refreshPhotos(false);
      }
    } catch (err) {
      ctx.showToast("Sync failed");
    }
  }

  // Touch swipe & tap detection (tuned for both capacitive and resistive ADS7846 screens)
  let startX = 0;
  let startY = 0;
  let lastX = 0;
  let lastY = 0;
  let activePointerId = null;

  function finishGesture(endX, endY) {
    if (activePointerId === null) return;
    activePointerId = null;
    const dx = endX - startX;
    const dy = endY - startY;
    if (Math.abs(dx) >= 36 && Math.abs(dx) > Math.abs(dy) * 1.2) {
      step(dx < 0 ? 1 : -1);
    } else {
      setHudVisible(!hudVisible);
    }
  }

  stage.addEventListener("pointerdown", (e) => {
    if (e.target.closest("button")) return;
    activePointerId = e.pointerId;
    startX = lastX = e.clientX;
    startY = lastY = e.clientY;
    try {
      stage.setPointerCapture(e.pointerId);
    } catch {
      // ignore if capture is unsupported
    }
  });

  stage.addEventListener("pointermove", (e) => {
    if (activePointerId !== e.pointerId) return;
    lastX = e.clientX;
    lastY = e.clientY;
  });

  stage.addEventListener("pointerup", (e) => {
    if (activePointerId !== e.pointerId) return;
    finishGesture(e.clientX, e.clientY);
  });

  stage.addEventListener("pointercancel", (e) => {
    if (activePointerId !== e.pointerId) return;
    finishGesture(lastX, lastY);
  });

  hudPrev.addEventListener("click", (e) => {
    e.stopPropagation();
    step(-1);
    setHudVisible(true);
  });

  hudNext.addEventListener("click", (e) => {
    e.stopPropagation();
    step(1);
    setHudVisible(true);
  });

  hudPlay.addEventListener("click", (e) => {
    e.stopPropagation();
    paused = !paused;
    hudPlay.innerHTML = paused ? icon("play") : icon("pause");
    ctx.showToast(paused ? "Slideshow paused" : "Slideshow resumed");
    scheduleNext();
    setHudVisible(true);
  });

  hudSync.addEventListener("click", handleSync);
  emptySyncBtn.addEventListener("click", handleSync);
  tmPill.addEventListener("click", (e) => {
    e.stopPropagation();
    ctx.switchMode?.("trackmate");
  });

  // Timers
  updateOverlayClock();
  setInterval(updateOverlayClock, 1000);
  setInterval(() => refreshPhotos(true), 60000);
  setInterval(refreshWeatherPill, 600000);

  refreshPhotos(false);
  refreshWeatherPill();
  scheduleNext();

  return {
    onEnter() {
      applyPhotoClasses();
      setHudVisible(false);
      scheduleNext();
    },
    onSettingsChanged() {
      applyPhotoClasses();
      scheduleNext();
    },
    onTrackMateStatus(st) {
      tmOnline = Boolean(st?.online);
      if (!tmOnline) {
        tmPill.classList.add("hidden");
        return;
      }
      const knownRoom = st.pose?.known && st.room_label && st.room_label !== "Unknown" ? st.room_label : "TrackMate";
      const loc = st.moving && st.target_label ? `→ ${st.target_label}` : st.localizing ? "Finding room..." : knownRoom;
      let nextText;
      if (st.charging && !st.moving) {
        nextText = st.battery_pct != null ? (st.battery_pct >= 98 ? "⚡ Full" : `⚡ ${st.battery_pct}%`) : "⚡ Charging";
      } else {
        const batt = st.battery_pct != null ? ` · ${st.battery_pct}%` : "";
        nextText = `${loc}${batt}`;
      }
      if (tmText.textContent !== nextText) {
        tmText.textContent = nextText;
      }
      tmDot.className = `photo-tm-dot ${st.low_battery && !st.charging ? "warn" : st.moving ? "active" : "online"}`;
      tmPill.classList.toggle("hidden", hudVisible);
    },
    refresh: () => refreshPhotos(false),
  };
}
