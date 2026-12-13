/** Info Dashboard view — tuned for 480x320 (Clock, Weather, RSS Feeds, Pi Stats). */

import { api } from "../api.js";
import { icon } from "../icons.js";

export function createDashboardView(container, ctx) {
  container.innerHTML = `
    <div class="view-padded">
      <div class="dash-top">
        <section class="card clock-card">
          <div>
            <div class="clock-time">
              <span id="dash-hhmm">--:--</span><span class="clock-sec" id="dash-ss">00</span>
            </div>
            <div class="clock-date" id="dash-date">Loading...</div>
          </div>
          <div class="sys-strip">
            <span class="sys-pill" id="dash-temp">CPU --°C</span>
            <span class="sys-pill" id="dash-photos">-- photos</span>
          </div>
        </section>

        <section class="card weather-card">
          <div class="weather-header">
            <span id="w-loc">Weather</span>
            <span id="w-hl">H -- · L --</span>
          </div>
          <div class="weather-main">
            <div class="weather-temp" id="w-temp">--°</div>
            <div class="weather-icon" id="w-icon">${icon("cloud-sun")}</div>
          </div>
          <div class="weather-foot">
            <span id="w-cond">Loading...</span>
            <span id="w-hum">--% RH</span>
          </div>
        </section>
      </div>

      <section class="card feed-card" id="feed-card" aria-label="Headlines">
        <div class="feed-header">
          <span class="feed-source" id="feed-source">FEEDS</span>
          <span class="feed-counter" id="feed-counter">0 / 0</span>
        </div>
        <div class="feed-title" id="feed-title">Loading latest headlines...</div>
        <div class="feed-hint">Tap headline to cycle · Auto-updates every 10 min</div>
      </section>
    </div>
  `;

  const hhmmEl = container.querySelector("#dash-hhmm");
  const ssEl = container.querySelector("#dash-ss");
  const dateEl = container.querySelector("#dash-date");
  const tempEl = container.querySelector("#dash-temp");
  const photosEl = container.querySelector("#dash-photos");

  const wLoc = container.querySelector("#w-loc");
  const wHl = container.querySelector("#w-hl");
  const wTemp = container.querySelector("#w-temp");
  const wIcon = container.querySelector("#w-icon");
  const wCond = container.querySelector("#w-cond");
  const wHum = container.querySelector("#w-hum");

  const feedCard = container.querySelector("#feed-card");
  const feedSource = container.querySelector("#feed-source");
  const feedCounter = container.querySelector("#feed-counter");
  const feedTitle = container.querySelector("#feed-title");

  let feedItems = [];
  let feedIdx = 0;

  function updateClock() {
    const now = new Date();
    hhmmEl.textContent = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
    ssEl.textContent = String(now.getSeconds()).padStart(2, "0");
    dateEl.textContent = now.toLocaleDateString(undefined, {
      weekday: "short",
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  }

  function renderFeed() {
    if (!feedItems.length) {
      feedSource.textContent = "FEEDS";
      feedCounter.textContent = "0 / 0";
      feedTitle.textContent = "No feed items configured.";
      return;
    }
    const item = feedItems[feedIdx % feedItems.length];
    feedSource.textContent = item.source || "NEWS";
    feedCounter.textContent = `${(feedIdx % feedItems.length) + 1} / ${feedItems.length}`;
    feedTitle.textContent = item.title;
  }

  async function refreshWeather() {
    try {
      const w = await api.getWeather();
      wLoc.textContent = w.location || "Weather";
      wTemp.textContent = w.temperature !== null ? `${w.temperature}${w.unit}` : `--${w.unit || "°"}`;
      wHl.textContent = w.high !== null ? `H ${w.high}° · L ${w.low}°` : "Offline";
      wCond.textContent = w.condition || "";
      wHum.textContent = w.humidity !== null ? `${w.humidity}% RH` : "";
      wIcon.innerHTML = icon(w.icon || "cloud");
    } catch {
      wCond.textContent = "Offline";
    }
  }

  async function refreshFeeds() {
    try {
      const res = await api.getFeeds();
      feedItems = res.items || [];
      feedIdx = 0;
      renderFeed();
    } catch {
      feedTitle.textContent = "Unable to fetch feeds.";
    }
  }

  async function refreshSystem() {
    try {
      const s = await api.getSystem();
      tempEl.textContent = s.cpu_temp_c !== null ? `CPU ${s.cpu_temp_c}°C` : s.hostname;
      photosEl.textContent = `${s.photo_count} photos`;
    } catch {
      // ignore
    }
  }

  feedCard.addEventListener("click", () => {
    if (feedItems.length > 1) {
      feedIdx = (feedIdx + 1) % feedItems.length;
      renderFeed();
    }
  });

  updateClock();
  setInterval(updateClock, 1000);
  setInterval(() => {
    if (ctx.getMode() === "dashboard" && feedItems.length > 1) {
      feedIdx = (feedIdx + 1) % feedItems.length;
      renderFeed();
    }
  }, 9000);

  refreshWeather();
  refreshFeeds();
  refreshSystem();
  setInterval(refreshWeather, 600000);
  setInterval(refreshFeeds, 600000);
  setInterval(refreshSystem, 30000);

  return {
    onEnter() {
      ctx.setDockVisible(true);
      refreshSystem();
    },
  };
}
