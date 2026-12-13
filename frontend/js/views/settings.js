/** Touch Settings view — software brightness, night mode, slideshow & rclone sync. */

import { api } from "../api.js";

export function createSettingsView(container, ctx) {
  container.innerHTML = `
    <div class="view-padded">
      <div class="section-header">
        <span class="section-title">Display Settings</span>
        <span class="status-chip" id="set-host">rasp-display</span>
      </div>

      <div class="settings-grid">
        <div class="setting-card">
          <div class="setting-label">
            <span>Screen Brightness</span>
            <span class="setting-value" id="val-bright">100%</span>
          </div>
          <input type="range" min="20" max="100" step="5" value="100" id="range-bright" class="touch-slider" />
          <div class="pill-row">
            <button type="button" class="pill-btn" id="btn-night">Night Dim: On</button>
          </div>
        </div>

        <div class="setting-card">
          <div class="setting-label">
            <span>Slideshow Speed</span>
            <span class="setting-value" id="val-interval">10s</span>
          </div>
          <div class="pill-row" id="interval-pills">
            <button type="button" class="pill-btn" data-sec="5">5s</button>
            <button type="button" class="pill-btn" data-sec="10">10s</button>
            <button type="button" class="pill-btn" data-sec="20">20s</button>
            <button type="button" class="pill-btn" data-sec="30">30s</button>
            <button type="button" class="pill-btn" data-sec="60">60s</button>
          </div>
        </div>

        <div class="setting-card">
          <div class="setting-label">
            <span>Photo Display</span>
          </div>
          <div class="pill-row">
            <button type="button" class="pill-btn" id="btn-fit">Fit: Fill</button>
            <button type="button" class="pill-btn" id="btn-overlay">Clock: On</button>
          </div>
          <div class="pill-row">
            <button type="button" class="pill-btn" id="btn-shuffle">Shuffle: On</button>
          </div>
        </div>

        <div class="setting-card">
          <div class="setting-label">
            <span>Google Drive Sync</span>
            <span class="setting-value" id="val-pcount">--</span>
          </div>
          <button type="button" class="action-btn" id="btn-sync-now">Sync Photos Now</button>
          <div class="sync-meta" id="sync-meta">Cron runs every 5 min</div>
        </div>
      </div>
    </div>
  `;

  const hostEl = container.querySelector("#set-host");
  const rangeBright = container.querySelector("#range-bright");
  const valBright = container.querySelector("#val-bright");
  const btnNight = container.querySelector("#btn-night");
  const valInterval = container.querySelector("#val-interval");
  const intervalPills = container.querySelectorAll("#interval-pills .pill-btn");
  const btnFit = container.querySelector("#btn-fit");
  const btnOverlay = container.querySelector("#btn-overlay");
  const btnShuffle = container.querySelector("#btn-shuffle");
  const btnSync = container.querySelector("#btn-sync-now");
  const syncMeta = container.querySelector("#sync-meta");
  const valPcount = container.querySelector("#val-pcount");

  function render() {
    const s = ctx.getSettings();
    const disp = s.display || {};
    const ph = s.photos || {};
    const night = disp.night_mode || {};

    rangeBright.value = String(disp.brightness ?? 100);
    valBright.textContent = `${disp.brightness ?? 100}%`;

    btnNight.textContent = `Night Dim (${night.start_hour ?? 22}–${night.end_hour ?? 7}): ${night.enabled ? "On" : "Off"}`;
    btnNight.classList.toggle("active", !!night.enabled);

    const sec = ph.interval_seconds ?? 10;
    valInterval.textContent = `${sec}s`;
    intervalPills.forEach((b) => b.classList.toggle("active", Number(b.dataset.sec) === sec));

    const isCover = (ph.fit_mode || "cover") === "cover";
    btnFit.textContent = isCover ? "Fit: Fill" : "Fit: Whole";
    btnFit.classList.toggle("active", isCover);

    const ov = ph.show_overlay !== false;
    btnOverlay.textContent = `Clock: ${ov ? "On" : "Off"}`;
    btnOverlay.classList.toggle("active", ov);

    const sh = ph.shuffle !== false;
    btnShuffle.textContent = `Shuffle: ${sh ? "On" : "Off"}`;
    btnShuffle.classList.toggle("active", sh);
  }

  async function save(patch) {
    try {
      const updated = await api.patchSettings(patch);
      ctx.setSettings(updated);
      render();
    } catch {
      ctx.showToast("Failed to save setting");
    }
  }

  rangeBright.addEventListener("input", () => {
    const val = Number(rangeBright.value);
    valBright.textContent = `${val}%`;
    ctx.applyBrightnessPreview(val);
  });

  rangeBright.addEventListener("change", () => {
    save({ display: { brightness: Number(rangeBright.value) } });
  });

  btnNight.addEventListener("click", () => {
    const enabled = !(ctx.getSettings().display?.night_mode?.enabled);
    save({ display: { night_mode: { enabled } } });
  });

  intervalPills.forEach((btn) => {
    btn.addEventListener("click", () => {
      save({ photos: { interval_seconds: Number(btn.dataset.sec) } });
      ctx.showToast(`Slideshow: every ${btn.dataset.sec}s`);
    });
  });

  btnFit.addEventListener("click", () => {
    const cur = ctx.getSettings().photos?.fit_mode || "cover";
    save({ photos: { fit_mode: cur === "cover" ? "contain" : "cover" } });
  });

  btnOverlay.addEventListener("click", () => {
    const cur = ctx.getSettings().photos?.show_overlay !== false;
    save({ photos: { show_overlay: !cur } });
  });

  btnShuffle.addEventListener("click", () => {
    const cur = ctx.getSettings().photos?.shuffle !== false;
    save({ photos: { shuffle: !cur } });
  });

  btnSync.addEventListener("click", async () => {
    btnSync.disabled = true;
    btnSync.textContent = "Syncing...";
    try {
      const res = await api.triggerPhotoSync();
      syncMeta.textContent = res.last_message || "Sync triggered";
      ctx.showToast(syncMeta.textContent);
    } catch {
      ctx.showToast("Sync request failed");
    } finally {
      setTimeout(() => {
        btnSync.disabled = false;
        btnSync.textContent = "Sync Photos Now";
      }, 1500);
    }
  });

  async function refreshStatus() {
    try {
      const [sys, sync] = await Promise.all([api.getSystem(), api.getPhotoSyncStatus()]);
      hostEl.textContent = `${sys.hostname} · ${sys.ip}`;
      valPcount.textContent = `${sys.photo_count} imgs`;
      if (sync.last_message) {
        syncMeta.textContent = sync.last_message;
      }
    } catch {
      // ignore
    }
  }

  return {
    onEnter() {
      ctx.setDockVisible(true);
      render();
      refreshStatus();
    },
    onSettingsChanged: render,
  };
}
