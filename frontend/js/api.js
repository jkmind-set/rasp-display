/** Lightweight API helper for rasp-display backend. */

async function request(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`HTTP ${res.status}: ${text.slice(0, 120)}`);
  }
  return res.json();
}

export const api = {
  getSettings: () => request("/api/settings"),
  patchSettings: (patch) =>
    request("/api/settings", { method: "PATCH", body: JSON.stringify(patch) }),

  getPhotos: () => request("/api/photos"),
  triggerPhotoSync: () => request("/api/photos/sync", { method: "POST" }),
  getPhotoSyncStatus: () => request("/api/photos/sync"),

  getWeather: () => request("/api/dashboard/weather"),
  getFeeds: () => request("/api/dashboard/feeds"),
  getSystem: () => request("/api/dashboard/system"),

  getDevices: () => request("/api/smarthome/devices"),
  toggleDevice: (id, state = null) =>
    request(`/api/smarthome/devices/${encodeURIComponent(id)}/toggle`, {
      method: "POST",
      body: JSON.stringify({ state }),
    }),
};
