const form = document.querySelector("#login-form");
const errorBox = document.querySelector("#login-error");
const basePath = document.querySelector('meta[name="app-base-path"]').content;
const appPath = (path) => `${basePath}${path}`;

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorBox.textContent = "";
  const button = form.querySelector("button");
  button.disabled = true;
  button.textContent = "Giriş yapılıyor…";
  try {
    const response = await fetch(appPath("/api/login"), {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        username: document.querySelector("#username").value,
        password: document.querySelector("#password").value,
      }),
    });
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.detail || "Giriş başarısız");
    }
    window.location.assign(appPath("/"));
  } catch (error) {
    errorBox.textContent = error.message;
    button.disabled = false;
    button.textContent = "Panele gir";
  }
});
