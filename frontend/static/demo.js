const params = new URLSearchParams(window.location.search);
const puzzleId = params.get("puzzle");

if (!puzzleId) {
  window.location.href = "/";
}

const SIDE_LABELS_ES = {
  N: "arriba (norte)",
  NE: "arriba derecha (noreste)",
  E: "derecha (este)",
  SE: "abajo derecha (sureste)",
  S: "abajo (sur)",
  SW: "abajo izquierda (suroeste)",
  W: "izquierda (oeste)",
  NW: "arriba izquierda (noroeste)",
};

const alertBox = document.getElementById("alert");
const infoBox = document.getElementById("info");
const setupPanel = document.getElementById("setup-panel");
const demoPanel = document.getElementById("demo-panel");
const puzzleTitle = document.getElementById("puzzle-title");
const fragmentSummary = document.getElementById("fragment-summary");
const registerLink = document.getElementById("register-link");

registerLink.href = `/register?puzzle=${puzzleId}`;

let plan = null;
let currentStepIndex = 0;
let startPieceNumber = null;
let onTablePieces = new Set();

function api(path, options = {}) {
  return fetch(`/api/puzzles/${puzzleId}${path}`, options).then(async (response) => {
    let data = null;
    try {
      data = await response.json();
    } catch {
      data = null;
    }
    if (!response.ok) {
      const detail =
        typeof data?.detail === "string"
          ? data.detail
          : Array.isArray(data?.detail)
            ? data.detail.map((item) => item.msg || JSON.stringify(item)).join("; ")
            : "Error en la solicitud";
      throw new Error(detail);
    }
    return data;
  });
}

function showAlert(message) {
  alertBox.textContent = message;
  alertBox.classList.remove("hidden", "alert-success");
  alertBox.classList.add("alert-error");
}

function showInfo(message) {
  infoBox.textContent = message;
  infoBox.classList.remove("hidden", "alert-error");
  infoBox.classList.add("alert-success");
}

function hideMessages() {
  alertBox.classList.add("hidden");
  infoBox.classList.add("hidden");
}

const PLACE_ACTIONS = new Set(["attach", "place_start", "place_with_gap"]);

function syncOnTableFromCompletedSteps() {
  if (!plan) {
    onTablePieces = new Set();
    return;
  }
  onTablePieces = new Set();
  for (let index = 0; index < currentStepIndex; index += 1) {
    const step = plan.steps[index];
    if (PLACE_ACTIONS.has(step.action)) {
      onTablePieces.add(step.piece_number);
    }
  }
  if (onTablePieces.size === 0 && plan.start_piece) {
    onTablePieces.add(plan.start_piece);
  }
}

function getPlacedPieces() {
  return Array.from(onTablePieces).sort((a, b) => a - b);
}

function getCurrentStep() {
  if (!plan || !plan.steps.length) return null;
  return plan.steps[currentStepIndex] ?? null;
}

function getTargetPieceNumber() {
  const step = getCurrentStep();
  if (!step) return null;
  return step.piece_number;
}

function renderWarnings() {
  const box = document.getElementById("warnings-box");
  box.innerHTML = "";
  if (!plan) return;

  const warnings = [];
  if (plan.multi_fragment) {
    warnings.push(
      "Este rompecabezas tiene varios fragmentos separados. Estas instrucciones arman solo el fragmento de la pieza inicial."
    );
  }
  if (plan.relative_placement_pieces?.length) {
    warnings.push(
      `Colocación relativa (por pieza faltante intermedia): pieza(s) ${plan.relative_placement_pieces.join(", ")}.`
    );
  }
  if (plan.unreachable_in_fragment?.length) {
    warnings.push(
      `Aún inalcanzables: pieza(s) ${plan.unreachable_in_fragment.join(", ")} (revisa el registro).`
    );
  }
  if (plan.missing_in_fragment?.length) {
    warnings.push(
      `Faltantes en este fragmento: ${plan.missing_in_fragment.join(", ")}.`
    );
  }
  if (plan.has_board && plan.fragment_complete) {
    warnings.push("Recuerda colocar el fragmento terminado sobre el tablero.");
  }

  warnings.forEach((text) => {
    const paragraph = document.createElement("p");
    paragraph.className = "warning-line";
    paragraph.textContent = text;
    box.appendChild(paragraph);
  });
}

function renderDemo() {
  const step = getCurrentStep();
  const total = plan?.steps?.length ?? 0;

  document.getElementById("step-counter").textContent =
    total === 0 ? "Sin pasos" : `Paso ${currentStepIndex + 1} de ${total}`;
  document.getElementById("assembled-counter").textContent =
    `${getPlacedPieces().length} pieza(s) en la mesa`;

  const fill = document.getElementById("progress-fill");
  fill.style.width = total ? `${((currentStepIndex + 1) / total) * 100}%` : "0%";

  if (!step) {
    document.getElementById("step-label").textContent = "Listo";
    document.getElementById("instruction-text").textContent = plan?.fragment_complete
      ? "Este fragmento está completo. Si hay otros grupos de piezas, elige una pieza de otro fragmento e inicia de nuevo."
      : "No hay más pasos en este plan.";
    document.getElementById("step-meta").textContent = "";
    document.getElementById("next-btn").disabled = true;
    document.getElementById("mark-missing-btn").disabled = true;
  } else {
    const labels = {
      place_start: "Paso 1 — Colocar pieza inicial",
      attach: `Unir pieza ${step.piece_number}`,
      place_with_gap: `Colocar pieza ${step.piece_number} (hueco por falta de #${step.gap_missing_piece})`,
      finish_board: "Finalizar — Pasar al tablero",
    };
    document.getElementById("step-label").textContent = labels[step.action] || "Instrucción";
    document.getElementById("instruction-text").textContent = step.instruction;
    const metaParts = [`Pieza #${step.piece_number}`];
    if (step.piece_color) metaParts.push(step.piece_color);
    if (step.arrow_color) metaParts.push(`flecha ${step.arrow_color}`);
    if (step.anchor_piece_number) metaParts.push(`→ ancla #${step.anchor_piece_number}`);
    if (step.relative_direction) {
      metaParts.push(SIDE_LABELS_ES[step.relative_direction] || step.relative_direction);
    }
    if (step.gap_missing_piece) metaParts.push(`hueco en #${step.gap_missing_piece}`);
    document.getElementById("step-meta").textContent = metaParts.join(" · ");
    document.getElementById("next-btn").disabled = false;
    document.getElementById("mark-missing-btn").disabled = step.action === "finish_board";
  }

  document.getElementById("prev-btn").disabled = currentStepIndex === 0;
  document.getElementById("placed-list").textContent = getPlacedPieces().join(", ") || "—";
  document.getElementById("missing-list").textContent = plan?.missing_pieces?.length
    ? plan.missing_pieces.join(", ")
    : "—";

  renderWarnings();
}

async function loadSetup() {
  const puzzle = await api("");
  puzzleTitle.textContent = `${puzzle.name} — Demo`;

  const fragments = await api("/fragments");
  if (fragments.multi_fragment) {
    fragmentSummary.classList.remove("hidden");
    fragmentSummary.innerHTML =
      `<strong>Varios fragmentos:</strong> ${fragments.fragment_count} grupos separados. ` +
      fragments.fragments
        .map(
          (fragment) =>
            `Fragmento ${fragment.fragment_id}: piezas ${fragment.piece_numbers.join(", ")}`
        )
        .join(" · ");
  }
}

async function startDemo() {
  hideMessages();
  startPieceNumber = Number(document.getElementById("start-piece").value);
  if (!startPieceNumber) {
    showAlert("Ingresa el número de la pieza inicial.");
    return;
  }

  try {
    plan = await api("/assembly/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ start_piece_number: startPieceNumber }),
    });
    currentStepIndex = 0;
    onTablePieces = new Set([startPieceNumber]);
    setupPanel.classList.add("hidden");
    demoPanel.classList.remove("hidden");
    renderDemo();
  } catch (error) {
    showAlert(error.message);
  }
}

async function replan() {
  syncOnTableFromCompletedSteps();
  const placed = getPlacedPieces();
  plan = await api("/assembly/plan", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      start_piece_number: startPieceNumber,
      placed_pieces: placed,
    }),
  });
  onTablePieces = new Set(plan.placed_pieces);
  currentStepIndex = 0;
  showInfo("Plan actualizado — las piezas en la mesa no cambian. Continúa con los nuevos pasos.");
  renderDemo();
}

async function markMissingAndReplan() {
  syncOnTableFromCompletedSteps();
  const target = getTargetPieceNumber();
  if (!target) return;

  if (
    !confirm(
      `¿Marcar la pieza ${target} como faltante y replanificar? Las piezas en la mesa (${getPlacedPieces().join(", ") || "ninguna"}) se mantienen.`
    )
  ) {
    return;
  }

  hideMessages();
  try {
    await api(`/pieces/${target}/missing`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ missing: true }),
    });
    onTablePieces.delete(target);
    await replan();
  } catch (error) {
    showAlert(error.message);
  }
}

function showSetup() {
  plan = null;
  currentStepIndex = 0;
  onTablePieces = new Set();
  demoPanel.classList.add("hidden");
  setupPanel.classList.remove("hidden");
  hideMessages();
}

document.getElementById("start-demo-btn").addEventListener("click", startDemo);
document.getElementById("next-btn").addEventListener("click", () => {
  if (!plan) return;
  const step = getCurrentStep();
  if (step && PLACE_ACTIONS.has(step.action)) {
    onTablePieces.add(step.piece_number);
  }
  if (currentStepIndex < plan.steps.length) {
    currentStepIndex += 1;
  }
  hideMessages();
  renderDemo();
});

document.getElementById("prev-btn").addEventListener("click", () => {
  if (currentStepIndex > 0) {
    currentStepIndex -= 1;
    syncOnTableFromCompletedSteps();
    hideMessages();
    renderDemo();
  }
});

document.getElementById("mark-missing-btn").addEventListener("click", markMissingAndReplan);
document.getElementById("restart-btn").addEventListener("click", showSetup);

document.addEventListener("keydown", (event) => {
  if (demoPanel.classList.contains("hidden")) return;
  if (event.key === "ArrowRight" || (event.key === "Enter" && !event.ctrlKey)) {
    event.preventDefault();
    document.getElementById("next-btn").click();
  }
  if (event.key === "ArrowLeft") {
    event.preventDefault();
    document.getElementById("prev-btn").click();
  }
});

loadSetup().catch((error) => showAlert(error.message));
