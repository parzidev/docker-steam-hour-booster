const lookupForm = document.querySelector("#lookup-form");
const queryInput = document.querySelector("#steam-query");
const lookupButton = document.querySelector("#lookup-button");
const errorBox = document.querySelector("#lookup-error");
const loadingPanel = document.querySelector("#loading-panel");
const resultPanel = document.querySelector("#result-panel");
const featuresPanel = document.querySelector("#empty-features");
const gamesGrid = document.querySelector("#games-grid");
const privacyMessage = document.querySelector("#privacy-message");
const gameFilter = document.querySelector("#game-filter");
const gameSort = document.querySelector("#game-sort");
const showMoreButton = document.querySelector("#show-more-games");
const accountArea = document.querySelector("#account-area");
const toast = document.querySelector("#toast");

let currentProfile = null;
let allGames = [];
let visibleGameCount = 30;

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {"Accept": "application/json", ...(options.headers || {})},
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || `İstek başarısız (${response.status})`);
  return payload;
}

function notify(message) {
  toast.textContent = message;
  toast.classList.add("visible");
  window.setTimeout(() => toast.classList.remove("visible"), 1800);
}

function formatDate(value) {
  if (!value) return null;
  return new Intl.DateTimeFormat("tr-TR", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(value));
}

function formatPlaytime(minutes) {
  const value = Math.max(0, Number(minutes || 0));
  if (value < 60) return `${value} dk`;
  const hours = value / 60;
  return hours >= 100 ? `${Math.round(hours).toLocaleString("tr-TR")} sa` : `${hours.toFixed(1)} sa`;
}

function setLoading(loading) {
  lookupButton.disabled = loading;
  lookupButton.querySelector("span").textContent = loading ? "Aranıyor…" : "Profili bul";
  loadingPanel.classList.toggle("hidden", !loading);
}

function createBadge(label, kind = "clean") {
  const badge = document.createElement("span");
  badge.className = kind;
  badge.textContent = label;
  return badge;
}

function renderProfile(data) {
  currentProfile = data;
  const profile = data.profile;
  const bans = data.bans;
  const avatar = document.querySelector("#profile-avatar");
  avatar.src = profile.avatar || "";
  avatar.alt = `${profile.name} profil görseli`;
  document.querySelector("#profile-name").textContent = profile.name;
  const visibility = document.querySelector("#visibility-badge");
  visibility.textContent = profile.visibility_label;
  visibility.classList.toggle("private", profile.visibility !== 3);

  const meta = [profile.persona_state_label];
  if (profile.country_code) meta.push(profile.country_code);
  const created = formatDate(profile.created_at);
  if (created) meta.push(`${created} tarihinde katıldı`);
  if (profile.game_name) meta.unshift(`Şu anda ${profile.game_name} oynuyor`);
  document.querySelector("#profile-meta").textContent = meta.join(" · ");
  document.querySelector("#profile-state-dot").classList.toggle("online", profile.persona_state !== 0);

  const badges = document.querySelector("#profile-badges");
  badges.replaceChildren(
    createBadge(bans.vac_banned ? `${bans.vac_ban_count} VAC banı` : "VAC temiz", bans.vac_banned ? "warn" : "clean"),
    createBadge(bans.game_ban_count ? `${bans.game_ban_count} oyun banı` : "Oyun banı yok", bans.game_ban_count ? "warn" : "clean"),
    createBadge(bans.community_banned ? "Topluluk banlı" : "Topluluk temiz", bans.community_banned ? "warn" : "clean"),
  );

  const profileLink = document.querySelector("#profile-link");
  profileLink.href = profile.profile_url;
  document.querySelector("#canonical-profile-link").href = `/user/${data.ids.steam_id64}`;
  document.querySelector("#canonical-games-link").href = `/user/${data.ids.steam_id64}/games`;
  renderIdentities(data.ids);
}

function renderIdentities(ids) {
  const fields = [
    ["Steam ID", ids.steam_id],
    ["Steam ID3", ids.steam_id3],
    ["Account ID", String(ids.account_id)],
    ["Steam ID64", ids.steam_id64],
    ["Profil kalıcı bağlantısı", ids.profile_permalink],
  ];
  const grid = document.querySelector("#identity-grid");
  grid.replaceChildren();
  for (const [label, value] of fields) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "identity-item";
    const small = document.createElement("small");
    small.textContent = label;
    const strong = document.createElement("strong");
    strong.textContent = value;
    button.append(small, strong);
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(value);
        notify(`${label} kopyalandı`);
      } catch {
        notify("Tarayıcı kopyalama izni vermedi");
      }
    });
    grid.append(button);
  }
}

function orderedGames() {
  const term = gameFilter.value.trim().toLocaleLowerCase("tr-TR");
  const games = allGames.filter((game) => game.name.toLocaleLowerCase("tr-TR").includes(term));
  if (gameSort.value === "name") {
    games.sort((left, right) => left.name.localeCompare(right.name, "tr"));
  } else if (gameSort.value === "recent") {
    games.sort((left, right) => right.recent_minutes - left.recent_minutes);
  } else {
    games.sort((left, right) => right.playtime_minutes - left.playtime_minutes);
  }
  return games;
}

function renderGames() {
  const games = orderedGames();
  gamesGrid.replaceChildren();
  for (const game of games.slice(0, visibleGameCount)) {
    const link = document.createElement("a");
    link.className = "game-card";
    link.href = game.store_url;
    link.target = "_blank";
    link.rel = "noreferrer";

    let visual;
    if (game.icon) {
      visual = document.createElement("img");
      visual.className = "game-icon";
      visual.src = game.icon;
      visual.alt = "";
      visual.loading = "lazy";
    } else {
      visual = document.createElement("div");
      visual.className = "game-icon-placeholder";
      visual.textContent = "APP";
    }

    const copy = document.createElement("div");
    copy.className = "game-copy";
    const title = document.createElement("h3");
    title.textContent = game.name;
    const time = document.createElement("div");
    time.className = "game-time";
    const total = document.createElement("strong");
    total.textContent = formatPlaytime(game.playtime_minutes);
    const recent = document.createElement("span");
    recent.textContent = game.recent_minutes ? `14 gün: ${formatPlaytime(game.recent_minutes)}` : `AppID ${game.app_id}`;
    time.append(total, recent);
    copy.append(title, time);
    link.append(visual, copy);
    gamesGrid.append(link);
  }
  showMoreButton.classList.toggle("hidden", games.length <= visibleGameCount);
}

async function loadGames(steamId64) {
  const gameCount = document.querySelector("#profile-game-count");
  const gameNote = document.querySelector("#profile-game-note");
  gameCount.textContent = "…";
  gameNote.textContent = "Kütüphane alınıyor";
  const result = await api(`/api/profiles/${encodeURIComponent(steamId64)}/games`);
  allGames = result.games || [];
  visibleGameCount = 30;
  privacyMessage.classList.toggle("hidden", result.visible);
  gamesGrid.classList.toggle("hidden", !result.visible);
  document.querySelector("#privacy-copy").textContent = result.message || "";
  gameCount.textContent = result.visible ? Number(result.game_count || 0).toLocaleString("tr-TR") : "Gizli";
  gameNote.textContent = result.visible ? "Görünür kütüphane" : "Steam gizlilik ayarı";
  document.querySelector("#library-title").textContent = result.visible
    ? `${Number(result.game_count || 0).toLocaleString("tr-TR")} oyun`
    : "Oyunlar gizli";
  renderGames();
}

async function lookup(rawQuery, {updateUrl = true} = {}) {
  const query = rawQuery.trim();
  if (!query) return;
  errorBox.textContent = "";
  setLoading(true);
  resultPanel.classList.add("hidden");
  try {
    const profile = await api(`/api/resolve?q=${encodeURIComponent(query)}`);
    renderProfile(profile);
    resultPanel.classList.remove("hidden");
    featuresPanel.classList.add("hidden");
    if (updateUrl) {
      const url = new URL(window.location.href);
      url.searchParams.set("q", query);
      url.searchParams.delete("login");
      window.history.replaceState({}, "", url);
    }
    await loadGames(profile.ids.steam_id64);
    resultPanel.scrollIntoView({behavior: "smooth", block: "start"});
  } catch (error) {
    errorBox.textContent = error.message;
    featuresPanel.classList.remove("hidden");
  } finally {
    setLoading(false);
  }
}

async function loadAccount() {
  try {
    const data = await api("/api/me");
    if (!data.authenticated) return null;
    const chip = document.createElement("div");
    chip.className = "account-chip";
    const profileLink = document.createElement("a");
    profileLink.className = "account-profile";
    profileLink.href = `/user/${encodeURIComponent(data.ids.steam_id64)}`;
    profileLink.setAttribute("aria-label", "Profilime git");
    profileLink.title = "Profilime git";
    if (data.profile?.avatar) {
      const avatar = document.createElement("img");
      avatar.src = data.profile.avatar;
      avatar.alt = `${data.profile?.name || "Steam"} profil görseli`;
      profileLink.append(avatar);
    }
    const name = document.createElement("strong");
    name.textContent = data.profile?.name || data.ids.steam_id64;
    profileLink.append(name);
    const logout = document.createElement("button");
    logout.type = "button";
    logout.textContent = "Çık";
    logout.addEventListener("click", async () => {
      await api("/auth/logout", {method: "POST", headers: {"Origin": window.location.origin}});
      window.location.assign("/");
    });
    chip.append(profileLink, logout);
    accountArea.replaceChildren(chip);
    return data;
  } catch {
    return null;
  }
}

lookupForm.addEventListener("submit", (event) => {
  event.preventDefault();
  lookup(queryInput.value);
});

for (const button of document.querySelectorAll("[data-example]")) {
  button.addEventListener("click", () => {
    queryInput.value = button.dataset.example;
    queryInput.focus();
  });
}

gameFilter.addEventListener("input", () => {
  visibleGameCount = 30;
  renderGames();
});
gameSort.addEventListener("change", renderGames);
showMoreButton.addEventListener("click", () => {
  visibleGameCount += 30;
  renderGames();
});

document.querySelector("#steam-login").addEventListener("click", (event) => {
  event.currentTarget.href = `/auth/steam?return_to=${encodeURIComponent(window.location.pathname + window.location.search)}`;
});

(async () => {
  const params = new URLSearchParams(window.location.search);
  const account = await loadAccount();
  const query = params.get("q");
  if (query) {
    queryInput.value = query;
    await lookup(query, {updateUrl: false});
  } else if (params.get("login") === "success" && account?.ids?.steam_id64) {
    window.location.replace(`/user/${encodeURIComponent(account.ids.steam_id64)}`);
  }
})();
