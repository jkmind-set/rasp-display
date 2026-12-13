/** Main frontend coordinator for rasp-display (480x320 touch UI + desktop preview). */

import { api } from "./api.js";
import { icon } from "./icons.js";
import { createDashboardView } from "./views/dashboard.js";
import { createPhotosView } from "./views/photos.js";
import { createSettingsView } from "./views/settings.js";
import { createSmartHomeView } from "./views/smarthome.js";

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
};
let activeMode = "photos";
let toastTimer = null;
let lastInteraction = Date.now();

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
  setDockVisible,
  showToast,
};

views.photos = createPhotosView(document.getElementById("view-photos"), ctx);
views.dashboard = createDashboardView(document.getElementById("view-dashboard"), ctx);
views.smarthome = createSmartHomeView(document.getElementById("view-smarthome"), ctx);
views.settings = createSettingsView(document.getElementById("view-settings"), ctx);

function switchMode(mode) {
  if (!views[mode]) return;
  activeMode = mode;
  document.querySelectorAll(".view").forEach((el) => {
    el.classList.toggle("active", el.id === `view-${mode}`);
  });
  navButtons.forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.mode === mode);
  });
  views[mode].onEnter?.();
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

// Periodic brightness/night-mode + idle return check
setInterval(() => {
  applyBrightness();
  const idleSec = settings.display?.idle_return_seconds ?? 120;
  if (idleSec > 0 && activeMode !== "photos") {
    if ((Date.now() - lastInteraction) / 1000 >= idleSec) {
      switchMode("photos");
    }
  }
}, 5000);

// Boot
async function boot() {
  try {
    settings = await api.getSettings();
  } catch {
    showToast("Using default settings");
  }
  applyBrightness();
  switchMode("photos");
}

boot();
