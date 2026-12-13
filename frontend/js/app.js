/** Main frontend coordinator for rasp-display (480x320 touch UI + desktop preview). */

import { api } from "./api.js";
import { icon } from "./icons.js";
import { createDashboardView } from "./views/dashboard.js";
import { createPhotosView } from "./views/photos.js";
import { createSettingsView } from "./views/settings.js";
import { createSmartHomeView } from "./views/smarthome.js";
import { createTrackMateView } from "./views/trackmate.js";

const shell = document.getElementById("display-shell");
const navDock = document.getElementById("nav-dock");
const navButtons = document.querySelectorAll(".nav-btn");
const toastEl = document.getElementById("toast");
const dimOverlay = document.getElementById("dim-overlay");
const zoomButtons = document.querySelectorAll(".preview-zoom button");

// Render dock icons
document.querySelectorAll(".nav-icon[data-icon]").forEach((el) => {
  el.innerHTML = icon(el.dataset.icon);
});

let settings = {
  display: { brightness: 100, night_mode: { enabled: true, start_hour: 22, end_hour: 7, brightness: 35 }, idle_return_seconds: 120 },
  photos: { interval_seconds: 10, shuffle: true, fit_mode: "cover", show_overlay: true, ken_burns: false },
  trackmate: { enabled: true, poll_interval_seconds: 1.5, auto_wake_on_move: true, auto_return_seconds: 30, demo_mode: false },
};
let activeMode = "photos";
let toastTimer = null;
let lastInteraction = Date.now();
let lastTmStatus = null;
let wasTmMoving = false;
let wasTmLowBatt = false;
let tmPollTimer = null;

function showToast(msg) {
  toastEl.textContent = msg;
  toastEl.classList.add("visible");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toastEl.classList.remove("visible"), 2600);
}

function setDockVisible(visible) {
  navDock.classList.toggle("hidden", !visible);
}

function isNightHour(night) {
  if (!night || !night.enabled) return false;
  const h = new Date().getHours();
  const start = night.start_hour ?? 22;
  const end = night.end_hour ?? 7;
  return start > end ? h >= start || h < end : h >= start && h < end;
}

function applyBrightness(overridePct = null) {
  const disp = settings.display || {};
  let pct = overridePct !== null ? overridePct : (disp.brightness ?? 100);
  if (overridePct === null && isNightHour(disp.night_mode)) {
    pct = Math.min(pct, disp.night_mode.brightness ?? 35);
  }
  const clamped = Math.max(15, Math.min(100, pct));
  dimOverlay.style.opacity = String((100 - clamped) / 100);
}

const views = {};
const ctx = {
  getSettings: () => settings,
  setSettings(next) {
    settings = next;
    applyBrightness();
    Object.values(views).forEach((v) => v.onSettingsChanged?.());
  },
  applyBrightnessPreview: (pct) => applyBrightness(pct),
  getMode: () => activeMode,
  switchMode: (mode, opts) => switchMode(mode, opts),
  refreshTrackMateNow: () => pollTrackMate(true),
  setDockVisible,
  showToast,
};

views.photos = createPhotosView(document.getElementById("view-photos"), ctx);
views.dashboard = createDashboardView(document.getElementById("view-dashboard"), ctx);
views.trackmate = createTrackMateView(document.getElementById("view-trackmate"), ctx);
views.smarthome = createSmartHomeView(document.getElementById("view-smarthome"), ctx);
views.settings = createSettingsView(document.getElementById("view-settings"), ctx);

function switchMode(mode, opts = {}) {
  if (!views[mode]) return;
  activeMode = mode;
  lastInteraction = Date.now();
  document.querySelectorAll(".view").forEach((el) => {
    el.classList.toggle("active", el.id === `view-${mode}`);
  });
  navButtons.forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.mode === mode);
  });
  views[mode].onEnter?.(opts);
}

navButtons.forEach((btn) => {
  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    lastInteraction = Date.now();
    switchMode(btn.dataset.mode);
  });
});

// Track user touch/click activity for idle return to Photo Frame
["pointerdown", "keydown"].forEach((ev) => {
  window.addEventListener(ev, () => {
    lastInteraction = Date.now();
  }, { passive: true });
});

// Desktop preview bezel detection (enabled only when viewport is larger than 480x320)
function updatePreviewMode() {
  const isDesktop = window.innerWidth > 540 || window.innerHeight > 380;
  document.body.classList.toggle("desktop-preview", isDesktop);
  if (!isDesktop) {
    shell.style.transform = "";
  }
}

zoomButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    zoomButtons.forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    const z = btn.dataset.zoom || "1";
    shell.style.transform = z === "1" ? "" : `scale(${z})`;
  });
});

window.addEventListener("resize", updatePreviewMode);
updatePreviewMode();

// TrackMate background telemetry poll + Auto-Wake coordinator (SPI-safe low frequency)
async function pollTrackMate(force = false) {
  const tmCfg = settings.trackmate || {};
  if (tmCfg.enabled === false) return;

  try {
    const st = await api.getTrackMateStatus(force);
    lastTmStatus = st;
    views.photos.onTrackMateStatus?.(st);
    views.trackmate.onStatusUpdate?.(st);

    const isMoving = Boolean(st.online && st.moving);
    const isLowBatt = Boolean(st.online && st.low_battery);

    // Keep display awake while TrackMate is actively moving
    if (activeMode === "trackmate" && isMoving) {
      lastInteraction = Date.now();
    }

    // Idea 3 + 4 Auto-Wake: switch from Photo Frame to Expressive Robot Face when motion starts
    const autoWake = tmCfg.auto_wake_on_move !== false;
    if (autoWake && activeMode === "photos") {
      if ((isMoving && !wasTmMoving) || (isLowBatt && !wasTmLowBatt)) {
        switchMode("trackmate", { subView: "face" });
      }
    }

    wasTmMoving = isMoving;
    wasTmLowBatt = isLowBatt;
  } catch {
    // ignore transient backend hiccup
  }
}

function scheduleTrackMatePoll() {
  clearTimeout(tmPollTimer);
  const tmCfg = settings.trackmate || {};
  const onlineMs = Math.max(1000, Math.round((tmCfg.poll_interval_seconds ?? 1.5) * 1000));
  const offlineMs = activeMode === "trackmate" ? 2500 : 5000;
  const delay = lastTmStatus?.online ? onlineMs : offlineMs;
  tmPollTimer = setTimeout(async () => {
    await pollTrackMate(false);
    scheduleTrackMatePoll();
  }, delay);
}

// Periodic brightness/night-mode + idle return check
setInterval(() => {
  applyBrightness();
  if (activeMode === "trackmate") {
    // Stay on TrackMate while moving; auto-return cleanly to Photo Frame once settled
    if (lastTmStatus?.online && lastTmStatus?.moving) {
      lastInteraction = Date.now();
      return;
    }
    const retSec = settings.trackmate?.auto_return_seconds ?? 30;
    if (retSec > 0 && (Date.now() - lastInteraction) / 1000 >= retSec) {
      switchMode("photos");
    }
    return;
  }

  const idleSec = settings.display?.idle_return_seconds ?? 120;
  if (idleSec > 0 && activeMode !== "photos") {
    if ((Date.now() - lastInteraction) / 1000 >= idleSec) {
      switchMode("photos");
    }
  }
}, 3000);

// Boot
async function boot() {
  try {
    settings = await api.getSettings();
  } catch {
    showToast("Using default settings");
  }
  applyBrightness();
  switchMode("photos");
  await pollTrackMate(false);
  scheduleTrackMatePoll();
}

boot();
