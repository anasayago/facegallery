// ─── Estado global ───────────────────────────────────────────
const state = {
  view:       "all",
  folder:     null,
  person_ids: [],      // array — soporta selección múltiple
  date_from:  null,
  date_to:    null,
  page:       1,
  per_page:   50,
  total:      0,
  photos:     [],
  currentIdx: 0,
  showBoxes:  true,    // toggle global de cajas de rostros
};

// ─── Arranque ────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  loadStats();
  loadFolders();
  loadPeople();
  loadPhotos();
  renderToggleBtn();
});

// ─── Toggle cajas ────────────────────────────────────────────
function renderToggleBtn() {
  const topbar = document.querySelector(".topbar");
  const btn = document.createElement("button");
  btn.id = "toggle-boxes-btn";
  btn.textContent = "👁 Ocultar cajas";
  btn.style.cssText = `
    margin-left: auto;
    background: var(--bg3);
    border: 1px solid var(--border);
    color: var(--text-muted);
    padding: 5px 12px;
    border-radius: var(--radius);
    cursor: pointer;
    font-family: var(--font-mono);
    font-size: 11px;
  `;
  btn.onclick = toggleBoxes;
  topbar.appendChild(btn);
}

function toggleBoxes() {
  state.showBoxes = !state.showBoxes;
  const btn = document.getElementById("toggle-boxes-btn");
  btn.textContent = state.showBoxes ? "👁 Ocultar cajas" : "👁 Mostrar cajas";
  btn.style.color = state.showBoxes ? "var(--text-muted)" : "var(--accent)";
  const boxes = document.getElementById("face-boxes");
  if (boxes) boxes.style.display = state.showBoxes ? "block" : "none";
}

// ─── Estadísticas ────────────────────────────────────────────
async function loadStats() {
  const data = await api("/api/stats");
  if (!data) return;
  document.getElementById("stat-photos").textContent = data.total_photos;
  document.getElementById("stat-faces").textContent  = data.total_faces;
}

// ─── Carpetas ────────────────────────────────────────────────
async function loadFolders() {
  const folders = await api("/api/folders");
  if (!folders) return;
  const ul = document.getElementById("folder-list");
  ul.innerHTML = "";
  folders.forEach(f => {
    const li = document.createElement("li");
    const name = f.folder.split(/[\\/]/).pop() || f.folder;
    li.innerHTML = `<span>${name}</span><span class="count">${f.count}</span>`;
    li.title = f.folder;
    li.onclick = () => {
      state.folder    = f.folder;
      state.person_ids = [];
      state.page      = 1;
      document.querySelectorAll("#folder-list li").forEach(x => x.classList.remove("active"));
      document.querySelectorAll("#people-list li").forEach(x => x.classList.remove("active"));
      li.classList.add("active");
      document.getElementById("topbar-title").textContent = name;
      loadPhotos();
    };
    ul.appendChild(li);
  });
}

// ─── Personas ────────────────────────────────────────────────
async function loadPeople() {
  const people = await api("/api/people");
  if (!people) return;
  const ul = document.getElementById("people-list");
  ul.innerHTML = "";
  people.forEach(p => {
    const li = document.createElement("li");
    li.innerHTML = `<span>${p.name}</span><span class="count">${p.face_count}</span>`;
    li.dataset.personId = p.id;
    li.onclick = () => {
      const idx = state.person_ids.indexOf(p.id);
      if (idx === -1) {
        state.person_ids.push(p.id);
        li.classList.add("active");
      } else {
        state.person_ids.splice(idx, 1);
        li.classList.remove("active");
      }
      state.folder = null;
      state.page   = 1;

      // Actualiza título
      const names = Array.from(document.querySelectorAll("#people-list li.active"))
        .map(el => el.querySelector("span").textContent).join(" + ");
      document.getElementById("topbar-title").textContent = names || "Por persona";
      loadPhotos();
    };
    ul.appendChild(li);
  });
}

async function addPerson() {
  const input = document.getElementById("new-person-name");
  const name  = input.value.trim();
  if (!name) return;
  await api("/api/people", { method: "POST", body: { name } });
  input.value = "";
  loadPeople();
}

// ─── Fotos ───────────────────────────────────────────────────
async function loadPhotos() {
  const gallery = document.getElementById("gallery");
  gallery.innerHTML = `<div class="loading">CARGANDO…</div>`;

  // Construye URL manualmente para evitar problemas con múltiples person_id
let url = `/api/photos?page=${state.page}&per_page=${state.per_page}`;

if (state.folder)    url += `&folder=${encodeURIComponent(state.folder)}`;
if (state.date_from) url += `&date_from=${state.date_from}`;
if (state.date_to)   url += `&date_to=${state.date_to}`;

state.person_ids.forEach(id => { url += `&person_id=${id}`; });

const exclusive = document.getElementById("exclusive-mode");
if (exclusive && exclusive.checked && state.person_ids.length > 0) {
    url += "&exclusive=1";
}

const data = await api(url);
  if (!data) return;

  state.photos = data.photos;
  state.total  = data.total;

  renderGallery();
  renderPagination();

  document.getElementById("topbar-count").textContent =
    `${data.total} foto${data.total !== 1 ? "s" : ""}`;
}

function renderGallery() {
  const gallery = document.getElementById("gallery");
  gallery.innerHTML = "";

  if (!state.photos.length) {
    gallery.innerHTML = `<div class="gallery-empty">No hay fotos que coincidan.</div>`;
    return;
  }

  state.photos.forEach((photo, idx) => {
    const div = document.createElement("div");
    div.className = "gallery-item";
    div.innerHTML = `
      <img src="${photo.thumbnail}" alt="${photo.filename}" loading="lazy" />
      <div class="item-overlay">${photo.filename}</div>
    `;
    div.onclick = () => openModal(idx);
    gallery.appendChild(div);
  });
}

function renderPagination() {
  const total_pages = Math.ceil(state.total / state.per_page);
  const pg = document.getElementById("pagination");
  pg.innerHTML = "";
  if (total_pages <= 1) return;

  const prev = document.createElement("button");
  prev.className = "page-btn";
  prev.textContent = "‹ Anterior";
  prev.disabled = state.page <= 1;
  prev.onclick = () => { state.page--; loadPhotos(); };
  pg.appendChild(prev);

  for (let i = Math.max(1, state.page - 2); i <= Math.min(total_pages, state.page + 2); i++) {
    const btn = document.createElement("button");
    btn.className = "page-btn" + (i === state.page ? " active" : "");
    btn.textContent = i;
    btn.onclick = () => { state.page = i; loadPhotos(); };
    pg.appendChild(btn);
  }

  const next = document.createElement("button");
  next.className = "page-btn";
  next.textContent = "Siguiente ›";
  next.disabled = state.page >= total_pages;
  next.onclick = () => { state.page++; loadPhotos(); };
  pg.appendChild(next);
}

// ─── Filtros fecha ────────────────────────────────────────────
function applyFilters() {
  state.date_from = document.getElementById("date-from").value || null;
  state.date_to   = document.getElementById("date-to").value   || null;
  state.page      = 1;
  loadPhotos();
}

// ─── Vista ───────────────────────────────────────────────────
function setView(view) {
  state.view       = view;
  state.folder     = null;
  state.person_ids = [];
  state.page       = 1;

  document.querySelectorAll(".nav-btn").forEach(b => b.classList.remove("active"));
  document.querySelector(`[data-view="${view}"]`).classList.add("active");
  document.querySelectorAll("#people-list li").forEach(x => x.classList.remove("active"));
  document.querySelectorAll("#folder-list li").forEach(x => x.classList.remove("active"));

  document.getElementById("panel-folders").style.display = view === "folders" ? "block" : "none";
  document.getElementById("panel-faces").style.display   = view === "faces"   ? "block" : "none";

  const titles = { all: "Todas las fotos", folders: "Por carpeta", faces: "Por persona" };
  document.getElementById("topbar-title").textContent = titles[view];

  if (view === "all") loadPhotos();
}

// ─── Modal ───────────────────────────────────────────────────
async function openModal(idx) {
  state.currentIdx = idx;
  const photo = state.photos[idx];

  document.getElementById("modal-img").src              = photo.url;
  document.getElementById("modal-filename").textContent = photo.filename;
  document.getElementById("modal-date").textContent     = photo.taken_at
    ? new Date(photo.taken_at).toLocaleDateString("es-ES", { year:"numeric", month:"long", day:"numeric" })
    : "Sin fecha EXIF";

  document.getElementById("modal").classList.add("open");
  document.getElementById("face-boxes").innerHTML  = "";
  document.getElementById("modal-faces").innerHTML = "";

  const faces = await api(`/api/faces/${photo.id}`);
  if (faces) {
    renderFaceBoxes(faces, photo);
    renderFaceChips(faces, photo.id);
  }
}

function closeModal(e) {
  if (e && e.target !== document.getElementById("modal")) return;
  document.getElementById("modal").classList.remove("open");
}

function navigatePhoto(dir) {
  const next = state.currentIdx + dir;
  if (next >= 0 && next < state.photos.length) openModal(next);
}

// ─── Cajas de rostros ─────────────────────────────────────────
function renderFaceBoxes(faces, photo) {
  const img       = document.getElementById("modal-img");
  const container = document.getElementById("face-boxes");
  container.innerHTML = "";
  container.style.display = state.showBoxes ? "block" : "none";

  const draw = () => {
    const scaleX = img.clientWidth  / photo.width;
    const scaleY = img.clientHeight / photo.height;

    faces.forEach(face => {
      if (!face.bbox) return;
      const [x, y, w, h] = face.bbox;
      if (w <= 0 || h <= 0) return;

      const box = document.createElement("div");
      box.className  = "face-box";
      box.style.left   = (x * scaleX) + "px";
      box.style.top    = (y * scaleY) + "px";
      box.style.width  = (w * scaleX) + "px";
      box.style.height = (h * scaleY) + "px";

      if (face.person_name) {
        const label = document.createElement("div");
        label.className   = "face-label";
        label.textContent = face.person_name;
        box.appendChild(label);
      }
      container.appendChild(box);
    });
  };

  if (img.complete) draw();
  else img.onload = draw;
}

// ─── Chips de rostros ─────────────────────────────────────────
function renderFaceChips(faces, photo_id) {
  const wrap = document.getElementById("modal-faces");
  wrap.innerHTML = "";

  // Botón añadir persona manual
  const addBtn = document.createElement("div");
  addBtn.className = "face-chip";
  addBtn.innerHTML = `<span style="font-size:16px">＋</span><span class="face-name">Añadir persona</span>`;
  addBtn.onclick = () => showAddPersonDialog(photo_id);
  wrap.appendChild(addBtn);

  if (!faces.length) return;

  faces.forEach(face => {
    const chip = document.createElement("div");
    chip.className = "face-chip";
    const hasCrop = face.bbox && face.bbox.every(v => v !== null && v > 0);
    chip.innerHTML = `
      ${hasCrop ? `<img src="${face.crop_url}" alt="rostro" />` : `<span style="font-size:18px">👤</span>`}
      <span class="face-name ${face.person_name ? 'labeled' : ''}">
        ${face.person_name || "Sin etiquetar"}
      </span>
    `;
    chip.onclick = () => showLabelDialog(face, photo_id);
    wrap.appendChild(chip);
  });
}

// ─── Diálogo etiquetar rostro detectado ──────────────────────
async function showLabelDialog(face, photo_id) {
  const people = await api("/api/people");
  if (!people || !people.length) {
    alert("Primero añade personas en el panel lateral.");
    return;
  }

  const options = people.map(p =>
    `<option value="${p.id}" ${p.id === face.person_id ? "selected" : ""}>${p.name}</option>`
  ).join("");

  const select = document.createElement("select");
  select.innerHTML = `<option value="">— Sin etiquetar —</option>${options}`;
  select.style.cssText = `background:#222;color:#e8e2d9;border:1px solid #2e2e2e;
    padding:6px 10px;border-radius:6px;font-family:monospace;font-size:13px;`;

  const hasCrop = face.bbox && face.bbox.every(v => v !== null && v > 0);
  const confirmed = await showDialog(
    `${hasCrop
      ? `<img src="${face.crop_url}" style="width:80px;height:80px;border-radius:50%;object-fit:cover;display:block;margin:0 auto 12px">`
      : `<div style="text-align:center;font-size:40px;margin-bottom:12px">👤</div>`}
     <p style="text-align:center;margin-bottom:10px;color:#7a7570;font-size:12px">Asignar persona a este rostro</p>`,
    select
  );

  if (confirmed) {
    const person_id = select.value ? parseInt(select.value) : null;
    await api(`/api/faces/${face.id}/label`, { method: "POST", body: { person_id } });
    openModal(state.currentIdx);
    loadPeople();
  }
}

// ─── Diálogo añadir persona manual ───────────────────────────
async function showAddPersonDialog(photo_id) {
  const people = await api("/api/people");
  if (!people || !people.length) {
    alert("Primero añade personas en el panel lateral.");
    return;
  }

  const options = people.map(p =>
    `<option value="${p.id}">${p.name}</option>`
  ).join("");

  const select = document.createElement("select");
  select.innerHTML = `<option value="">— Selecciona persona —</option>${options}`;
  select.style.cssText = `background:#222;color:#e8e2d9;border:1px solid #2e2e2e;
    padding:6px 10px;border-radius:6px;font-family:monospace;font-size:13px;`;

  const confirmed = await showDialog(
    `<div style="text-align:center;font-size:40px;margin-bottom:12px">👤</div>
     <p style="text-align:center;margin-bottom:10px;color:#7a7570;font-size:12px">
       Añadir persona a esta foto manualmente
     </p>`,
    select
  );

  if (confirmed && select.value) {
    await api(`/api/photos/${photo_id}/people`, {
      method: "POST",
      body: { person_id: parseInt(select.value) }
    });
    openModal(state.currentIdx);
    loadPeople();
  }
}

// ─── Diálogo genérico ─────────────────────────────────────────
function showDialog(htmlContent, inputEl) {
  return new Promise(resolve => {
    const overlay = document.createElement("div");
    overlay.style.cssText = `position:fixed;inset:0;background:rgba(0,0,0,0.85);z-index:200;
      display:flex;align-items:center;justify-content:center;`;

    const box = document.createElement("div");
    box.style.cssText = `background:#181818;border:1px solid #2e2e2e;border-radius:10px;
      padding:24px;min-width:260px;display:flex;flex-direction:column;gap:14px;`;
    box.innerHTML = htmlContent;
    box.appendChild(inputEl);

    const btns = document.createElement("div");
    btns.style.cssText = "display:flex;gap:8px;justify-content:flex-end;";

    const cancel = document.createElement("button");
    cancel.textContent = "Cancelar";
    cancel.style.cssText = "background:#222;border:1px solid #2e2e2e;color:#7a7570;padding:6px 14px;border-radius:6px;cursor:pointer;font-family:monospace;";
    cancel.onclick = () => { document.body.removeChild(overlay); resolve(false); };

    const ok = document.createElement("button");
    ok.textContent = "Guardar";
    ok.style.cssText = "background:#d4a853;border:none;color:#0f0f0f;padding:6px 14px;border-radius:6px;cursor:pointer;font-family:monospace;font-weight:bold;";
    ok.onclick = () => { document.body.removeChild(overlay); resolve(true); };

    btns.appendChild(cancel);
    btns.appendChild(ok);
    box.appendChild(btns);
    overlay.appendChild(box);
    document.body.appendChild(overlay);
  });
}

// ─── Utilidades ──────────────────────────────────────────────
async function api(url, options = {}) {
  const fetchOptions = { method: options.method || "GET" };
  if (options.body) {
    fetchOptions.headers = { "Content-Type": "application/json" };
    fetchOptions.body    = JSON.stringify(options.body);
  }
  try {
    const res  = await fetch(url, fetchOptions);
    const data = await res.json();
    return data;
  } catch (e) {
    console.error("API error:", url, e);
    return null;
  }
}

// ─── Teclado ─────────────────────────────────────────────────
document.addEventListener("keydown", e => {
  const modal = document.getElementById("modal");
  if (!modal.classList.contains("open")) return;
  if (e.key === "ArrowRight") navigatePhoto(1);
  if (e.key === "ArrowLeft")  navigatePhoto(-1);
  if (e.key === "Escape")     modal.classList.remove("open");
});
