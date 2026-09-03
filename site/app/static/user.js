const pathMatch = window.location.pathname.match(/^\/user\/([0-9]{17})(?:\/games)?\/?$/);
const steamId64 = pathMatch ? pathMatch[1] : null;
const gamesView = /\/games\/?$/.test(window.location.pathname);

const loadingPanel = document.querySelector("#user-loading");
const errorPanel = document.querySelector("#user-error");
const contentPanel = document.querySelector("#user-content");
const toast = document.querySelector("#toast");
const gamesGrid = document.querySelector("#user-games-grid");
const gameFilter = document.querySelector("#user-game-filter");
const gameSort = document.querySelector("#user-game-sort");
const showMoreButton = document.querySelector("#user-show-more");
const accountArea = document.querySelector("#account-area");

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

async function copyValue(value, label) {
  try {
    await navigator.clipboard.writeText(value);
    notify(`${label} kopyalandı`);
  } catch {
    notify("Tarayıcı kopyalama izni vermedi");
  }
}

function createBadge(label, kind = "clean") {
  const badge = document.createElement("span");
  badge.className = kind;
  badge.textContent = label;
  return badge;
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

function configureRoutes() {
  const profilePath = `/user/${steamId64}`;
  const gamesPath = `${profilePath}/games`;
  const profileApiPath = `/api/user/${steamId64}`;
  const gamesApiPath = `${profileApiPath}/games`;
  const values = {
    "#nav-profile-link": profilePath,
    "#nav-games-link": gamesPath,
    "#page-profile-link": profilePath,
    "#page-games-link": gamesPath,
    "#api-profile-link": profileApiPath,
    "#api-games-link": gamesApiPath,
  };
  for (const [selector, value] of Object.entries(values)) {
    document.querySelector(selector).href = value;
  }
  document.querySelector("#breadcrumb-id").textContent = steamId64;
  document.querySelector("#canonical-path").textContent = gamesView ? gamesPath : profilePath;
  document.querySelector("#profile-api-path").textContent = profileApiPath;
  document.querySelector("#games-api-path").textContent = gamesApiPath;
  document.querySelector(gamesView ? "#page-games-link" : "#page-profile-link").classList.add("active");
  document.querySelector("#steam-login").href = `/auth/steam?return_to=${encodeURIComponent(window.location.pathname)}`;
  document.querySelector("#copy-page-url").addEventListener("click", () => copyValue(window.location.href, "Sayfa adresi"));
  document.querySelector("#copy-profile-api").addEventListener("click", () => copyValue(`${window.location.origin}${profileApiPath}`, "Profil API adresi"));
  document.querySelector("#copy-games-api").addEventListener("click", () => copyValue(`${window.location.origin}${gamesApiPath}`, "Oyun API adresi"));
}

async function loadAccount() {
  try {
    const data = await api("/api/me");
    if (!data.authenticated) return;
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
      await api("/auth/logout", {
        method: "POST",
        headers: {"Origin": window.location.origin},
      });
      window.location.assign(window.location.pathname);
    });
    chip.append(profileLink, logout);
    accountArea.replaceChildren(chip);
  } catch {
    // Oturum sorgusu başarısız olursa giriş düğmesi kullanılabilir kalır.
  }
}

function renderProfile(data) {
  const profile = data.profile;
  const bans = data.bans;
  const avatar = document.querySelector("#user-avatar");
  avatar.src = profile.avatar || "";
  avatar.alt = `${profile.name} profil görseli`;
  document.querySelector("#user-name").textContent = profile.name;
  document.querySelector("#user-page-title").textContent = gamesView
    ? `${profile.name} oyunları`
    : profile.name;
  document.title = `${gamesView ? `${profile.name} Oyunları` : profile.name} — Parzi Steam Tools`;

  const visibility = document.querySelector("#user-visibility");
  visibility.textContent = profile.visibility_label;
  visibility.classList.toggle("private", profile.visibility !== 3);
  document.querySelector("#user-state-dot").classList.toggle("online", profile.persona_state !== 0);

  const meta = [profile.persona_state_label];
  if (profile.country_code) meta.push(profile.country_code);
  const created = formatDate(profile.created_at);
  if (created) meta.push(`${created} tarihinde katıldı`);
  if (profile.game_name) meta.unshift(`Şu anda ${profile.game_name} oynuyor`);
  document.querySelector("#user-meta").textContent = meta.join(" · ");

  document.querySelector("#user-badges").replaceChildren(
    createBadge(bans.vac_banned ? `${bans.vac_ban_count} VAC banı` : "VAC temiz", bans.vac_banned ? "warn" : "clean"),
    createBadge(bans.game_ban_count ? `${bans.game_ban_count} oyun banı` : "Oyun banı yok", bans.game_ban_count ? "warn" : "clean"),
    createBadge(bans.community_banned ? "Topluluk banlı" : "Topluluk temiz", bans.community_banned ? "warn" : "clean"),
  );
  document.querySelector("#steam-profile-link").href = profile.profile_url;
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
  const grid = document.querySelector("#user-identity-grid");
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
    button.addEventListener("click", () => copyValue(value, label));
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
    recent.textContent = game.recent_minutes
      ? `14 gün: ${formatPlaytime(game.recent_minutes)}`
      : `AppID ${game.app_id}`;
    time.append(total, recent);
    copy.append(title, time);
    link.append(visual, copy);
    gamesGrid.append(link);
  }
  showMoreButton.classList.toggle("hidden", games.length <= visibleGameCount);
}

function renderLibrary(data) {
  allGames = data.games || [];
  const visible = Boolean(data.visible);
  document.querySelector("#user-privacy-message").classList.toggle("hidden", visible);
  gamesGrid.classList.toggle("hidden", !visible);
  document.querySelector("#user-privacy-copy").textContent = data.message || "";
  document.querySelector("#user-game-count").textContent = visible
    ? Number(data.game_count || 0).toLocaleString("tr-TR")
    : "Gizli";
  document.querySelector("#user-game-note").textContent = visible
    ? "Görünür kütüphane"
    : "Steam gizlilik ayarı";
  document.querySelector("#user-library-title").textContent = visible
    ? `${Number(data.game_count || 0).toLocaleString("tr-TR")} oyun`
    : "Oyunlar gizli";
  renderGames();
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

(async () => {
  if (!steamId64) {
    loadingPanel.classList.add("hidden");
    errorPanel.classList.remove("hidden");
    document.querySelector("#user-error-copy").textContent = "Geçerli bir SteamID64 adresi kullanılmalı.";
    return;
  }
  configureRoutes();
  loadAccount();
  try {
    const [profile, games] = await Promise.all([
      api(`/api/user/${steamId64}`),
      api(`/api/user/${steamId64}/games`),
    ]);
    renderProfile(profile);
    renderLibrary(games);
    contentPanel.classList.remove("hidden");
    if (gamesView) {
      window.setTimeout(() => document.querySelector("#user-library").scrollIntoView({block: "start"}), 80);
    }
  } catch (error) {
    errorPanel.classList.remove("hidden");
    document.querySelector("#user-error-copy").textContent = error.message;
  } finally {
    loadingPanel.classList.add("hidden");
  }
})();
