// Same origin when served by Flask; falls back to localhost if the file is opened directly.
const API = location.protocol === "file:" ? "http://localhost:5000" : "";

const $ = (id) => document.getElementById(id);
const form = $("search-form");
const input = $("city-input");
const message = $("message");

function setMessage(text, isError = false) {
  message.textContent = text;
  message.classList.toggle("error", isError);
  message.hidden = !text;
}

function formatDay(iso, index) {
  if (index === 0) return "Today";
  return new Date(iso + "T00:00:00").toLocaleDateString(undefined, { weekday: "long" });
}

function renderWeather(data) {
  document.body.dataset.sky = data.current.sky;
  const place = [data.city, data.region, data.country].filter(Boolean).join(", ");
  $("place").textContent = place;
  $("temp").textContent = `${Math.round(data.current.temperature)}°`;
  $("conditions").textContent = data.current.conditions;
  $("feels").textContent = `${Math.round(data.current.feels_like)}°C`;
  $("humidity").textContent = `${data.current.humidity}%`;
  $("wind").textContent = `${data.current.wind} km/h`;
  $("pressure").textContent = `${Math.round(data.current.pressure)} hPa`;

  $("forecast").innerHTML = data.forecast.map((d, i) => `
    <li>
      <p class="day">${formatDay(d.date, i)}</p>
      <p class="cond">${d.conditions}</p>
      <p class="range">${Math.round(d.max)}° / ${Math.round(d.min)}°</p>
      <p class="rain">${d.rain_chance ?? 0}% chance of rain</p>
    </li>`).join("");

  $("current").hidden = false;
  $("forecast-section").hidden = false;
  setMessage("");
}

async function searchCity(city) {
  setMessage("Loading weather…");
  try {
    const res = await fetch(`${API}/api/weather?city=${encodeURIComponent(city)}`);
    const data = await res.json();
    if (!res.ok) {
      setMessage(data.error || "Something went wrong.", true);
      return;
    }
    renderWeather(data);
    loadHistory();
    loadLogs();
  } catch {
    setMessage("Cannot reach the server. Start it with: python app.py", true);
  }
}

async function loadHistory() {
  const list = $("history");
  try {
    const res = await fetch(`${API}/api/history`);
    const rows = await res.json();
    if (!res.ok) { list.innerHTML = `<li class="empty">${rows.error}</li>`; return; }
    if (!rows.length) { list.innerHTML = `<li class="empty">No searches yet.</li>`; return; }
    list.innerHTML = rows.map((r) => `
      <li>
        <button class="city-link" data-city="${r.city}">${r.city}</button>
        <span class="meta">${Math.round(r.temperature)}°C · ${r.conditions}</span>
      </li>`).join("");
  } catch {
    list.innerHTML = `<li class="empty">Server not reachable.</li>`;
  }
}

async function loadLogs() {
  const list = $("logs");
  try {
    const res = await fetch(`${API}/api/logs`);
    const data = await res.json();
    if (!res.ok) { list.innerHTML = `<li class="empty">${data.error}</li>`; return; }
    $("log-total").textContent = `${data.total} requests stored`;
    if (!data.recent.length) { list.innerHTML = `<li class="empty">No requests logged yet.</li>`; return; }
    list.innerHTML = data.recent.map((l) => `
      <li>
        <span>${l.query}</span>
        <span class="meta">${new Date(l.created_at).toLocaleTimeString()}</span>
      </li>`).join("");
  } catch {
    list.innerHTML = `<li class="empty">Server not reachable.</li>`;
  }
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const city = input.value.trim();
  if (city) searchCity(city);
});

$("history").addEventListener("click", (e) => {
  const btn = e.target.closest(".city-link");
  if (btn) { input.value = btn.dataset.city; searchCity(btn.dataset.city); }
});

$("clear-history").addEventListener("click", async () => {
  await fetch(`${API}/api/history`, { method: "DELETE" });
  loadHistory();
});

loadHistory();
loadLogs();
