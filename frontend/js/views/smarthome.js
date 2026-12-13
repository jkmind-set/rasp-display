/** Smart Home / IoT Control Panel view — 3x2 tactile touch grid for 480x320. */

import { api } from "../api.js";
import { icon } from "../icons.js";

export function createSmartHomeView(container, ctx) {
  container.innerHTML = `
    <div class="view-padded">
      <div class="section-header">
        <span class="section-title">Smart Home & IoT</span>
        <span class="status-chip" id="sh-status">Demo Mode</span>
      </div>
      <div class="device-grid" id="device-grid"></div>
    </div>
  `;

  const statusChip = container.querySelector("#sh-status");
  const grid = container.querySelector("#device-grid");
  let devices = [];

  function render() {
    grid.innerHTML = "";
    devices.slice(0, 6).forEach((dev) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `device-tile ${dev.state ? "on" : ""}`;
      btn.innerHTML = `
        <div class="device-tile-top">
          <span class="device-tile-icon">${icon(dev.icon)}</span>
          <span class="device-dot"></span>
        </div>
        <div>
          <div class="device-name"></div>
          <div class="device-sub"></div>
        </div>
      `;
      btn.querySelector(".device-name").textContent = dev.name;
      btn.querySelector(".device-sub").textContent = dev.state ? (dev.subtitle || "On") : "Off";

      btn.addEventListener("click", async () => {
        const nextState = !dev.state;
        dev.state = nextState;
        render();
        try {
          const updated = await api.toggleDevice(dev.id, nextState);
          dev.state = updated.state;
          dev.subtitle = updated.subtitle;
          render();
          ctx.showToast(`${dev.name}: ${dev.state ? "On" : "Off"}`);
        } catch (err) {
          dev.state = !nextState;
          render();
          ctx.showToast(`Failed to toggle ${dev.name}`);
        }
      });

      grid.appendChild(btn);
    });
  }

  async function refresh() {
    try {
      const res = await api.getDevices();
      devices = res.devices || [];
      statusChip.textContent = res.home_assistant_connected ? "Home Assistant" : "Demo · Ready for HA";
      statusChip.classList.toggle("connected", !!res.home_assistant_connected);
      render();
    } catch {
      ctx.showToast("Could not load devices");
    }
  }

  refresh();

  return {
    onEnter() {
      ctx.setDockVisible(true);
      refresh();
    },
  };
}
