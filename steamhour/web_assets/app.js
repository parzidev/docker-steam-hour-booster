const csrfToken = document.querySelector('meta[name="csrf-token"]').content;
const statusPill = document.querySelector("#status-pill");
const guardPanel = document.querySelector("#guard-panel");
const gameGrid = document.querySelector("#game-grid");
const toast = document.querySelector("#toast");
let currentAppIds = [];
let pollTimer;

function api(path, options = {}) {
  const headers = {...(options.headers || {})};
  if (options.method && options.method !== "GET") headers["X-CSRF-Token"] = csrfToken;
  return fetch(path, {...options, headers}).then(async (response) => {
    if (response.status === 401) {
      window.location.assign("/login");
      throw new Error("Oturum sona erdi");
    }
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.detail || `İstek başarısız (${response.status})`);
    }
    return response.json();
  });
}

function notify(message, kind = "success") {
  toast.textContent = message;
  toast.className = `toast visible ${kind}`;
  window.setTimeout(() => { toast.className = "toast"; }, 3200);
}

function formatDuration(totalSeconds) {
  const seconds = Math.max(0, Number(totalSeconds || 0));
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor((seconds % 86400) / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  if (days) return `${days}g ${hours}sa`;
  if (hours) return `${hours}sa ${minutes}dk`;
  return `${minutes}dk`;
}

function stateLabel(state) {
  const labels = {
    running: "Çalışıyor",
    starting: "Başlatılıyor",
    waiting_for_steam_guard: "Guard bekliyor",
    waiting_for_mobile_approval: "Mobil onay bekliyor",
    reconnecting: "Yeniden bağlanıyor",
    login_failed: "Giriş başarısız",
    authentication_failed: "Doğrulama başarısız",
    stopped: "Durduruldu",
    error: "Hata",
  };
  return labels[state] || "Bilinmiyor";
}

function renderGames(apps, running) {
  gameGrid.replaceChildren();
  if (!apps.length) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = "Henüz oyun eklenmedi.";
    gameGrid.append(empty);
    return;
  }
  for (const app of apps) {
    const card = document.createElement("article");
    card.className = "game-card";
    if (app.image) {
      const image = document.createElement("img");
      image.src = app.image;
      image.alt = "";
      image.loading = "lazy";
      card.append(image);
    } else {
      const placeholder = document.createElement("div");
      placeholder.className = "game-placeholder";
      placeholder.textContent = "STEAM";
      card.append(placeholder);
    }
    const body = document.createElement("div");
    body.className = "game-card-body";
    const status = document.createElement("span");
    status.className = `playing-badge${running ? "" : " paused"}`;
    status.textContent = running ? "SAAT KASILIYOR" : "HAZIR";
    const title = document.createElement("h3");
    title.textContent = app.name;
    const meta = document.createElement("p");
    meta.textContent = `AppID ${app.app_id}`;
    const actions = document.createElement("div");
    actions.className = "game-actions";
    const store = document.createElement("a");
    store.href = app.store_url;
    store.target = "_blank";
    store.rel = "noreferrer";
    store.textContent = "Mağazada aç";
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "remove-button";
    remove.textContent = "Çıkar";
    remove.addEventListener("click", () => removeApp(app.app_id, app.name));
    actions.append(store, remove);
    body.append(status, title, meta, actions);
    card.append(body);
    gameGrid.append(card);
  }
}

function updateView(data) {
  const worker = data.worker || {};
  const state = worker.state || (data.worker_alive ? "starting" : "stopped");
  const running = state === "running" && data.worker_alive;
  statusPill.className = `status-pill ${running ? "online" : state === "waiting_for_steam_guard" ? "warning" : "pending"}`;
  statusPill.querySelector("b").textContent = stateLabel(state);
  document.querySelector("#worker-state").textContent = stateLabel(state);
  document.querySelector("#worker-detail").textContent = data.worker_alive ? "Worker işlemi aktif" : "Worker işlemi kapalı";
  document.querySelector("#uptime").textContent = formatDuration(data.uptime_seconds);
  document.querySelector("#game-count").textContent = String(data.app_ids.length);
  document.querySelector("#steam-account").textContent = data.username;
  currentAppIds = [...data.app_ids];
  renderGames(data.apps || [], running);
  document.querySelector("#log-output").textContent = (data.logs || []).join("\n") || "Henüz kayıt yok.";
  guardPanel.classList.toggle("hidden", state !== "waiting_for_steam_guard");
  document.querySelector("#guard-method").textContent = worker.method
    ? `${worker.method} doğrulaması için güncel 5 karakterli kodu gir.`
    : "Steam uygulamasındaki güncel 5 karakterli kodu gir.";
}

async function refresh() {
  try {
    updateView(await api("/api/status"));
  } catch (error) {
    notify(error.message, "error");
  }
}

async function setApps(appIds, message) {
  await api("/api/apps", {
    method: "PUT",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({app_ids: appIds}),
  });
  notify(message);
  await refresh();
}

async function removeApp(appId, name) {
  if (currentAppIds.length === 1) {
    notify("En az bir AppID kalmalı.", "error");
    return;
  }
  if (!window.confirm(`${name} saat kasma listesinden çıkarılsın mı?`)) return;
  try {
    await setApps(currentAppIds.filter((value) => value !== appId), `${name} çıkarıldı.`);
  } catch (error) {
    notify(error.message, "error");
  }
}

document.querySelector("#guard-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = document.querySelector("#guard-code");
  try {
    await api("/api/guard", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({code: input.value}),
    });
    input.value = "";
    notify("Steam Guard kodu gönderildi.");
    window.setTimeout(refresh, 800);
  } catch (error) {
    notify(error.message, "error");
  }
});

document.querySelector("#add-game-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = document.querySelector("#new-app-id");
  const appId = Number(input.value);
  if (!Number.isInteger(appId) || appId < 1) {
    notify("Geçerli bir AppID gir.", "error");
    return;
  }
  if (currentAppIds.includes(appId)) {
    notify("Bu oyun zaten listede.", "error");
    return;
  }
  try {
    await setApps([...currentAppIds, appId], `AppID ${appId} eklendi.`);
    input.value = "";
    document.querySelector("#add-game-form").classList.add("hidden");
  } catch (error) {
    notify(error.message, "error");
  }
});

document.querySelector("#show-add-game").addEventListener("click", () => {
  document.querySelector("#add-game-form").classList.remove("hidden");
  document.querySelector("#new-app-id").focus();
});
document.querySelector("#cancel-add-game").addEventListener("click", () => {
  document.querySelector("#add-game-form").classList.add("hidden");
});
document.querySelector("#refresh-button").addEventListener("click", refresh);
document.querySelector("#logout-button").addEventListener("click", async () => {
  await api("/api/logout", {method: "POST"});
  window.location.assign("/login");
});

for (const button of document.querySelectorAll("[data-action]")) {
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      await api(`/api/service/${button.dataset.action}`, {method: "POST"});
      notify("Worker komutu uygulandı.");
      await refresh();
    } catch (error) {
      notify(error.message, "error");
    } finally {
      button.disabled = false;
    }
  });
}

refresh();
pollTimer = window.setInterval(refresh, 4000);
window.addEventListener("beforeunload", () => window.clearInterval(pollTimer));
