const COMPASS_SIDES = [
  { value: "N", label: "Arriba (norte)" },
  { value: "NE", label: "Arriba derecha (noreste)" },
  { value: "E", label: "Derecha (este)" },
  { value: "SE", label: "Abajo derecha (sureste)" },
  { value: "S", label: "Abajo (sur)" },
  { value: "SW", label: "Abajo izquierda (suroeste)" },
  { value: "W", label: "Izquierda (oeste)" },
  { value: "NW", label: "Arriba izquierda (noroeste)" },
];
const ROLES = [
  { value: "tail", label: "Cola" },
  { value: "hole", label: "Hueco" },
  { value: "irregular", label: "Irregular" },
];

const params = new URLSearchParams(window.location.search);
const puzzleId = params.get("puzzle");

if (!puzzleId) {
  window.location.href = "/";
}

const demoLink = document.getElementById("demo-link");
if (demoLink) {
  demoLink.href = `/demo?puzzle=${puzzleId}`;
}

const alertBox = document.getElementById("alert");
const successBox = document.getElementById("success");
const pieceForm = document.getElementById("piece-form");
const connectionsBody = document.getElementById("connections-body");
const pieceListEl = document.getElementById("piece-list");
const completionPieceListEl = document.getElementById("completion-piece-list");
const progressText = document.getElementById("progress-text");
const puzzleTitle = document.getElementById("puzzle-title");
const missingToggle = document.getElementById("missing-toggle");
const missingToggleRow = document.getElementById("missing-toggle-row");
const editModeInput = document.getElementById("edit-mode");
const deleteBtn = document.getElementById("delete-btn");
const isBorderCheckbox = document.getElementById("is_border");
const borderSidesGroup = document.getElementById("border-sides-group");
const registrationFormPanel = document.getElementById("registration-form-panel");
const completionPanel = document.getElementById("completion-panel");
const numberInput = document.getElementById("number");

let puzzleMeta = null;
let piecesCache = [];
let activePieceNumber = null;
let allowExtraPiece = false;

function apiUrl(path = "") {
  return `/api/puzzles/${puzzleId}/pieces${path}`;
}

function showAlert(message, type = "error") {
  const box = type === "success" ? successBox : alertBox;
  const other = type === "success" ? alertBox : successBox;
  box.textContent = message;
  box.classList.remove("hidden");
  other.classList.add("hidden");
}

function hideAlerts() {
  alertBox.classList.add("hidden");
  successBox.classList.add("hidden");
}

function formatDetail(detail) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || JSON.stringify(item)).join("; ");
  }
  return "Error en la solicitud";
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, options);
  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (!response.ok) {
    throw new Error(formatDetail(data?.detail || response.statusText));
  }
  return data;
}

function colorToCss(colorName) {
  const safe = (colorName || "gray").toLowerCase().replace(/[^a-z0-9]/g, "");
  const palette = {
    red: "#ef4444",
    blue: "#3b82f6",
    green: "#22c55e",
    yellow: "#eab308",
    orange: "#f97316",
    purple: "#a855f7",
    pink: "#ec4899",
    brown: "#a16207",
    black: "#374151",
    white: "#f3f4f6",
  };
  return palette[safe] || `hsl(${(safe.charCodeAt(0) || 1) * 37 % 360}, 55%, 55%)`;
}

function getCurrentPieceNumber() {
  const editing = editModeInput.value === "edit" && activePieceNumber;
  if (editing) return activePieceNumber;
  return Number(numberInput.value) || null;
}

function getNeighborOptions(excludeNumber = null) {
  const exclude = excludeNumber ?? getCurrentPieceNumber();
  return piecesCache
    .filter((piece) => piece.number !== exclude)
    .sort((a, b) => a.number - b.number);
}

function fillNeighborSelect(select, selectedValue = "") {
  const current = getCurrentPieceNumber();
  const previous = select.value;
  select.innerHTML = "";

  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = "Seleccionar pieza…";
  select.appendChild(placeholder);

  getNeighborOptions(current).forEach((piece) => {
    const option = document.createElement("option");
    option.value = String(piece.number);
    option.textContent = `#${piece.number} — ${piece.principal_color}`;
    select.appendChild(option);
  });

  const valueToSet = selectedValue || previous;
  if (valueToSet && [...select.options].some((option) => option.value === String(valueToSet))) {
    select.value = String(valueToSet);
  }
}

function refreshAllNeighborSelects() {
  connectionsBody.querySelectorAll(".neighbor-select").forEach((select) => {
    fillNeighborSelect(select);
  });
}

function createConnectionRow(connection = {}) {
  const row = document.createElement("tr");

  const neighborCell = document.createElement("td");
  const neighborSelect = document.createElement("select");
  neighborSelect.className = "neighbor-select";
  neighborSelect.required = true;
  fillNeighborSelect(neighborSelect, connection.neighbor_number ?? "");
  neighborCell.appendChild(neighborSelect);

  const colorCell = document.createElement("td");
  const colorInput = document.createElement("input");
  colorInput.type = "text";
  colorInput.className = "color-input";
  colorInput.placeholder = "red";
  colorInput.value = connection.arrow_color ?? "";
  colorCell.appendChild(colorInput);

  const sideCell = document.createElement("td");
  const sideSelect = document.createElement("select");
  sideSelect.className = "side-select";
  COMPASS_SIDES.forEach((side) => {
    const option = document.createElement("option");
    option.value = side.value;
    option.textContent = side.label;
    if (connection.from_side === side.value) option.selected = true;
    sideSelect.appendChild(option);
  });
  sideCell.appendChild(sideSelect);

  const roleCell = document.createElement("td");
  const roleSelect = document.createElement("select");
  roleSelect.className = "role-select";
  ROLES.forEach((role) => {
    const option = document.createElement("option");
    option.value = role.value;
    option.textContent = role.label;
    if (connection.from_role === role.value) option.selected = true;
    roleSelect.appendChild(option);
  });
  roleCell.appendChild(roleSelect);

  const actionCell = document.createElement("td");
  const removeBtn = document.createElement("button");
  removeBtn.type = "button";
  removeBtn.className = "btn btn-danger btn-small";
  removeBtn.textContent = "×";
  removeBtn.addEventListener("click", () => row.remove());
  actionCell.appendChild(removeBtn);

  row.append(neighborCell, colorCell, sideCell, roleCell, actionCell);
  return row;
}

function addConnectionRow(connection = {}) {
  if (getNeighborOptions().length === 0) {
    showAlert("Registra al menos otra pieza antes de agregar conexiones.");
    return;
  }
  connectionsBody.appendChild(createConnectionRow(connection));
}

function clearConnections() {
  connectionsBody.innerHTML = "";
}

function getSelectedBorderSides() {
  return Array.from(document.querySelectorAll('input[name="border_side"]:checked')).map(
    (input) => input.value
  );
}

function setBorderSides(sides) {
  document.querySelectorAll('input[name="border_side"]').forEach((input) => {
    input.checked = sides.includes(input.value);
  });
}

function collectConnections() {
  const connections = [];
  connectionsBody.querySelectorAll("tr").forEach((row) => {
    const neighborValue = row.querySelector(".neighbor-select")?.value;
    const neighbor = neighborValue ? Number(neighborValue) : NaN;
    const arrowColor = row.querySelector(".color-input")?.value.trim().toLowerCase();
    const fromSide = row.querySelector(".side-select")?.value;
    const fromRole = row.querySelector(".role-select")?.value;
    if (!neighborValue && !arrowColor) return;
    if (!neighborValue || !arrowColor || !fromSide || !fromRole) {
      throw new Error("Cada conexión debe tener vecino, color, lado y tipo");
    }
    connections.push({
      neighbor_number: neighbor,
      arrow_color: arrowColor,
      from_side: fromSide,
      from_role: fromRole,
    });
  });
  return connections;
}

function isAtTargetCount() {
  return Boolean(
    puzzleMeta && piecesCache.length >= puzzleMeta.total_pieces && !allowExtraPiece
  );
}

function nextPieceNumber() {
  const used = new Set(piecesCache.map((piece) => piece.number));
  const total = puzzleMeta?.total_pieces ?? 0;
  for (let candidate = 1; candidate <= total; candidate += 1) {
    if (!used.has(candidate)) return candidate;
  }
  const maxUsed = piecesCache.length
    ? Math.max(...piecesCache.map((piece) => piece.number))
    : 0;
  return maxUsed + 1;
}

function updateProgress() {
  const registered = piecesCache.length;
  const total = puzzleMeta?.total_pieces ?? "?";
  const exact =
    puzzleMeta && registered >= puzzleMeta.total_pieces
      ? " — meta alcanzada"
      : "";
  progressText.textContent = `${registered} / ${total} registradas${exact}`;
}

function updateAddAnotherVisibility() {
  const sidebarBtn = document.getElementById("sidebar-add-piece-btn");
  if (!sidebarBtn || !puzzleMeta) return;
  const atTarget = piecesCache.length >= puzzleMeta.total_pieces;
  const formVisible = !registrationFormPanel.classList.contains("hidden");
  sidebarBtn.classList.toggle("hidden", !atTarget || !formVisible);
}

function showCompletionView() {
  registrationFormPanel.classList.add("hidden");
  completionPanel.classList.remove("hidden");
  missingToggleRow.classList.add("hidden");
  document.getElementById("completion-summary").textContent =
    `Las ${puzzleMeta.total_pieces} piezas están registradas. Revisa, edita o elimina abajo.`;
  renderCompletionPieceList();
  updateProgress();
}

function showRegistrationForm() {
  registrationFormPanel.classList.remove("hidden");
  completionPanel.classList.add("hidden");
  missingToggleRow.classList.remove("hidden");
  updateAddAnotherVisibility();
}

function startAddAnotherPiece() {
  allowExtraPiece = true;
  showRegistrationForm();
  resetFormForCreate();
  showAlert(
    `Agregando pieza extra (declaraste ${puzzleMeta.total_pieces}). Guarda cuando termines.`,
    "success"
  );
}

function resetFormForCreate() {
  activePieceNumber = null;
  editModeInput.value = "create";
  deleteBtn.classList.add("hidden");
  numberInput.value = nextPieceNumber();
  numberInput.readOnly = false;
  isBorderCheckbox.checked = false;
  borderSidesGroup.classList.add("hidden");
  setBorderSides([]);
  document.getElementById("principal_color").value = "";
  document.getElementById("shape_notes").value = "";
  missingToggle.checked = false;
  clearConnections();
  if (getNeighborOptions().length > 0) {
    addConnectionRow();
  }
  numberInput.focus();
  pieceListEl.querySelectorAll("li").forEach((li) => li.classList.remove("active"));
}

async function loadPuzzleMeta() {
  puzzleMeta = await fetchJson(`/api/puzzles/${puzzleId}`);
  puzzleTitle.textContent = puzzleMeta.name;
  updateProgress();
}

async function loadPieces() {
  piecesCache = await fetchJson(apiUrl());
  refreshAllNeighborSelects();
  renderPieceList();
  renderCompletionPieceList();
  updateProgress();
  updateAddAnotherVisibility();
}

function buildPieceListItem(piece, { showDelete = false, onEdit, onDelete }) {
  const li = document.createElement("li");
  if (piece.number === activePieceNumber) li.classList.add("active");

  const swatch = document.createElement("span");
  swatch.className = "swatch";
  swatch.style.background = colorToCss(piece.principal_color);

  const meta = document.createElement("div");
  meta.className = "piece-meta";
  const badges = [];
  if (piece.is_border) badges.push('<span class="badge badge-border">borde</span>');
  if (piece.missing) badges.push('<span class="badge badge-missing">faltante</span>');
  const borderInfo =
    piece.is_border && piece.border_sides?.length
      ? ` · borde ${piece.border_sides.join("+")}`
      : "";
  meta.innerHTML = `<strong>#${piece.number}</strong><span>${piece.principal_color}${borderInfo} · ${piece.connection_count} conex. ${badges.join(" ")}</span>`;

  li.append(swatch, meta);

  if (showDelete) {
    const actions = document.createElement("div");
    actions.className = "piece-actions";
    const editBtn = document.createElement("button");
    editBtn.type = "button";
    editBtn.className = "btn btn-secondary btn-small";
    editBtn.textContent = "Editar";
    editBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      onEdit(piece.number);
    });
    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn-danger btn-small";
    delBtn.textContent = "Eliminar";
    delBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      onDelete(piece.number);
    });
    actions.append(editBtn, delBtn);
    li.appendChild(actions);
  } else {
    li.addEventListener("click", () => onEdit(piece.number));
  }

  return li;
}

function renderPieceList() {
  pieceListEl.innerHTML = "";
  piecesCache.forEach((piece) => {
    pieceListEl.appendChild(
      buildPieceListItem(piece, {
        showDelete: false,
        onEdit: (number) => {
          allowExtraPiece = true;
          showRegistrationForm();
          loadPieceIntoForm(number);
        },
      })
    );
  });
}

function renderCompletionPieceList() {
  if (!completionPieceListEl) return;
  completionPieceListEl.innerHTML = "";
  piecesCache.forEach((piece) => {
    completionPieceListEl.appendChild(
      buildPieceListItem(piece, {
        showDelete: true,
        onEdit: (number) => {
          allowExtraPiece = true;
          showRegistrationForm();
          loadPieceIntoForm(number);
        },
        onDelete: (number) => deletePieceByNumber(number),
      })
    );
  });
}

async function loadPieceIntoForm(number) {
  hideAlerts();
  const piece = await fetchJson(apiUrl(`/${number}`));
  activePieceNumber = piece.number;
  editModeInput.value = "edit";
  deleteBtn.classList.remove("hidden");

  numberInput.value = piece.number;
  numberInput.readOnly = true;
  isBorderCheckbox.checked = piece.is_border;
  borderSidesGroup.classList.toggle("hidden", !piece.is_border);
  setBorderSides(piece.border_sides || []);
  document.getElementById("principal_color").value = piece.principal_color;
  document.getElementById("shape_notes").value = piece.shape_notes || "";
  missingToggle.checked = piece.missing;

  clearConnections();
  if (piece.connections.length === 0) {
    if (getNeighborOptions(piece.number).length > 0) addConnectionRow();
  } else {
    piece.connections.forEach((connection) => addConnectionRow(connection));
  }

  renderPieceList();
  renderCompletionPieceList();
  document.getElementById("principal_color").focus();
}

function buildPayload() {
  const number = Number(numberInput.value);
  const isBorder = isBorderCheckbox.checked;
  const borderSides = getSelectedBorderSides();

  if (isBorder && borderSides.length === 0) {
    throw new Error("Selecciona al menos un lado de borde (N, S, E u O)");
  }
  if (!isBorder && borderSides.length > 0) {
    throw new Error("Desmarca pieza de borde o quita los lados de borde");
  }

  return {
    number,
    is_border: isBorder,
    border_sides: isBorder ? borderSides : [],
    principal_color: document.getElementById("principal_color").value.trim(),
    shape_notes: document.getElementById("shape_notes").value.trim() || null,
    missing: missingToggle.checked,
    connections: collectConnections(),
  };
}

async function savePiece(event) {
  event.preventDefault();
  hideAlerts();

  let payload;
  try {
    payload = buildPayload();
  } catch (error) {
    showAlert(error.message);
    return;
  }

  const isEdit = editModeInput.value === "edit";
  const url = isEdit ? apiUrl(`/${activePieceNumber}`) : apiUrl();
  const method = isEdit ? "PUT" : "POST";

  try {
    await fetchJson(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    showAlert(`Pieza ${payload.number} guardada.`, "success");
    await loadPieces();

    if (!isEdit && isAtTargetCount()) {
      allowExtraPiece = false;
      showCompletionView();
    } else if (!isEdit) {
      resetFormForCreate();
    } else {
      renderPieceList();
      renderCompletionPieceList();
      if (isAtTargetCount()) {
        allowExtraPiece = false;
        showCompletionView();
      }
    }
  } catch (error) {
    showAlert(error.message);
  }
}

async function deletePieceByNumber(number) {
  if (!confirm(`¿Eliminar la pieza ${number}? Se quitarán sus conexiones.`)) return;

  hideAlerts();
  try {
    const response = await fetch(apiUrl(`/${number}`), { method: "DELETE" });
    if (!response.ok) {
      const data = await response.json();
      throw new Error(formatDetail(data.detail));
    }
    showAlert(`Pieza ${number} eliminada.`, "success");
    await loadPieces();
    allowExtraPiece = true;
    if (piecesCache.length >= (puzzleMeta?.total_pieces ?? 0)) {
      showCompletionView();
    } else {
      showRegistrationForm();
      resetFormForCreate();
    }
  } catch (error) {
    showAlert(error.message);
  }
}

async function deleteCurrentPiece() {
  if (!activePieceNumber) return;
  await deletePieceByNumber(activePieceNumber);
}

isBorderCheckbox.addEventListener("change", () => {
  borderSidesGroup.classList.toggle("hidden", !isBorderCheckbox.checked);
  if (!isBorderCheckbox.checked) setBorderSides([]);
});

document.getElementById("add-connection").addEventListener("click", () => {
  addConnectionRow();
});

document.getElementById("clear-btn").addEventListener("click", () => {
  if (isAtTargetCount() && editModeInput.value !== "edit") {
    showCompletionView();
  } else {
    resetFormForCreate();
  }
  hideAlerts();
});

document.getElementById("add-another-piece-btn").addEventListener("click", startAddAnotherPiece);
document.getElementById("sidebar-add-piece-btn")?.addEventListener("click", startAddAnotherPiece);
deleteBtn.addEventListener("click", deleteCurrentPiece);
pieceForm.addEventListener("submit", savePiece);

numberInput.addEventListener("change", () => refreshAllNeighborSelects());

document.addEventListener("keydown", (event) => {
  if (event.ctrlKey && event.key === "Enter") {
    event.preventDefault();
    pieceForm.requestSubmit();
  }
  if (event.key === "Escape") {
    event.preventDefault();
    if (isAtTargetCount() && editModeInput.value !== "edit") {
      showCompletionView();
    } else {
      resetFormForCreate();
    }
    hideAlerts();
  }
});

async function init() {
  try {
    await loadPuzzleMeta();
    await loadPieces();
    if (piecesCache.length >= puzzleMeta.total_pieces) {
      showCompletionView();
    } else {
      showRegistrationForm();
      resetFormForCreate();
    }
  } catch (error) {
    showAlert(error.message);
  }
}

init();
