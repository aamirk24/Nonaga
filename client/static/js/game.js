const canvas = document.getElementById("board");
const ctx = canvas.getContext("2d");

let state = null;
let selected = null;

let phase = "select_token"; // select_token | select_destination | select_disc_source | select_disc_destination

let tokenFrom = null;
let tokenTo = null;
let discFrom = null;

let legalTokenMoves = [];
let legalDestinations = [];
let legalDiscSources = [];
let legalDiscDestinations = [];

// Human vs AI state
let humanVsAI = false;
let aiMode = "medium";
let aiThinking = false;

// ─── Hex geometry (pointy-top offset rows) ───────────────────────────────────
const HEX_RADIUS = 25;
const CELL_W = Math.sqrt(3) * HEX_RADIUS;
const CELL_H = 2 * HEX_RADIUS;
const ROW_STEP = CELL_H * 0.75;

// ─── Design tokens (mirrors CSS variables) ────────────────────────────────────
const C = {
    bg:           "#0E0E0F",
    discFill:     "#D9CBAF",
    discStroke:   "#A89470",
    discEmpty:    "#1E1D1B",
    discEmptyStroke: "#2E2B26",
    discShadow:   "rgba(0,0,0,0.55)",

    p1Fill:       "#D42B2B",
    p1Stroke:     "#FF6060",
    p2Fill:       "#111111",
    p2Stroke:     "#555555",

    hlDestination: "#10B981",
    hlSource:      "#F59E0B",
    hlDiscDest:    "#A78BFA",
    hlSelected:    "#FFFFFF",

    winRing:      "#FFD700",
    winOverlayBg: "rgba(14,14,15,0.82)",
};

// ─── Utilities ────────────────────────────────────────────────────────────────
function samePos(a, b) {
    return a && b && a[0] === b[0] && a[1] === b[1];
}

function containsPos(arr, pos) {
    return arr.some(p => p[0] === pos[0] && p[1] === pos[1]);
}

function getTokenDestinationsFor(pos) {
    return legalTokenMoves
        .filter(m => samePos(m.from, pos))
        .map(m => m.to);
}

function reselectToken(pos) {
    tokenFrom = pos;
    tokenTo = null;
    selected = pos;

    legalDestinations = getTokenDestinationsFor(pos);
    legalDiscSources = [];
    legalDiscDestinations = [];

    phase = "select_destination";
    draw();
}

async function requestDiscDestinationsFor(pos) {
    discFrom = pos;
    selected = pos;

    const ok = await fetchLegalDiscDestinations(discFrom);
    if (!ok) return false;

    phase = "select_disc_destination";
    draw();
    return true;
}

function resetTurnState() {
    phase = "select_token";
    selected = null;
    tokenFrom = null;
    tokenTo = null;
    discFrom = null;
    legalDestinations = [];
    legalDiscSources = [];
    legalDiscDestinations = [];
}

function clearLegalHighlights() {
    legalDestinations = [];
    legalDiscSources = [];
    legalDiscDestinations = [];
}

function isWinningToken(r, c) {
    if (!state || !state.game_over || !state.winner) return false;
    const winnerTokens = state.tokens[String(state.winner)] || [];
    return containsPos(winnerTokens, [r, c]);
}

function isAITurn() {
    return humanVsAI && state && !state.game_over && state.current_player === 2 && !state.awaiting_disc_relocation;
}

function toggleAIMode(enabled) {
    humanVsAI = enabled;

    const sub = document.getElementById("ai-mode-sub");
    if (sub) {
        sub.textContent = enabled ? "AI plays as Player 2" : "Two human players";
    }

    if (humanVsAI) {
        const modeSelect = document.getElementById("ai-mode");
        if (modeSelect) {
            aiMode = modeSelect.value || "medium";
        }
        maybeTriggerAIMove();
    } else {
        aiThinking = false;
        draw();
    }
}

function updateAIMode(value) {
    const allowed = new Set(["easy", "medium", "hard"]);
    aiMode = allowed.has(value) ? value : "medium";
}

// ─── Hex geometry helpers ─────────────────────────────────────────────────────
function getHexRawPosition(row, col) {
    return {
        x: col * CELL_W + (row % 2 === 1 ? CELL_W / 2 : 0),
        y: row * ROW_STEP
    };
}

function getBoardLayout(board) {
    let minX = Infinity, minY = Infinity;
    let maxX = -Infinity, maxY = -Infinity;

    for (let r = 0; r < board.length; r++) {
        for (let c = 0; c < board[r].length; c++) {
            const { x, y } = getHexRawPosition(r, c);
            minX = Math.min(minX, x);
            minY = Math.min(minY, y);
            maxX = Math.max(maxX, x + CELL_W);
            maxY = Math.max(maxY, y + CELL_H);
        }
    }

    return {
        offsetX: (canvas.width  - (maxX - minX)) / 2 - minX,
        offsetY: (canvas.height - (maxY - minY)) / 2 - minY
    };
}

function getHexCenter(row, col, layout) {
    const raw = getHexRawPosition(row, col);
    return {
        x: raw.x + layout.offsetX + CELL_W / 2,
        y: raw.y + layout.offsetY + CELL_H / 2
    };
}

function getHexPosition(row, col, layout) {
    const raw = getHexRawPosition(row, col);
    return {
        x: raw.x + layout.offsetX,
        y: raw.y + layout.offsetY
    };
}

// ─── Drawing primitives ───────────────────────────────────────────────────────
function hexPathCentre(cx, cy, r) {
    ctx.beginPath();
    for (let i = 0; i < 6; i++) {
        const angle = (Math.PI / 3) * i - Math.PI / 6;
        const px = cx + r * Math.cos(angle);
        const py = cy + r * Math.sin(angle);
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
    }
    ctx.closePath();
}

function hexPath(x, y) {
    const cx = x + CELL_W / 2;
    const cy = y + CELL_H / 2;
    hexPathCentre(cx, cy, HEX_RADIUS - 1);
}

function pointHitsHex(row, col, clickX, clickY, layout) {
    const { x, y } = getHexPosition(row, col, layout);
    hexPath(x, y);
    return ctx.isPointInPath(clickX, clickY);
}

function drawDisc(cx, cy, cellValue) {
    const outerR = HEX_RADIUS - 1.5;
    const innerR = HEX_RADIUS - 4;

    if (cellValue === 1) {
        ctx.save();
        ctx.shadowColor = C.discShadow;
        ctx.shadowBlur = 8;
        ctx.shadowOffsetY = 3;
        hexPathCentre(cx, cy, outerR);
        ctx.fillStyle = C.discFill;
        ctx.fill();
        ctx.restore();

        hexPathCentre(cx, cy, outerR);
        ctx.strokeStyle = C.discStroke;
        ctx.lineWidth = 1.5;
        ctx.stroke();

        hexPathCentre(cx, cy, innerR);
        ctx.strokeStyle = "rgba(255,255,255,0.12)";
        ctx.lineWidth = 1;
        ctx.stroke();

    } else if (cellValue === 0) {
        hexPathCentre(cx, cy, outerR);
        ctx.fillStyle = C.discEmpty;
        ctx.fill();
        hexPathCentre(cx, cy, outerR);
        ctx.strokeStyle = C.discEmptyStroke;
        ctx.lineWidth = 1;
        ctx.stroke();
    }
}

// Inset filled overlay — never bleeds outside the hex so adjacent cells stay clean
function drawHighlightOverlay(cx, cy, color, dashed) {
    const innerR = HEX_RADIUS - 2;
    hexPathCentre(cx, cy, innerR);
    ctx.fillStyle = color + "28"; // ~16% opacity fill
    ctx.fill();
    hexPathCentre(cx, cy, innerR);
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    if (dashed) ctx.setLineDash([4, 3]);
    ctx.stroke();
    if (dashed) ctx.setLineDash([]);
}

function drawHighlights(r, c, cx, cy) {
    ctx.save();
    ctx.shadowBlur = 0;

    if (containsPos(legalDestinations, [r, c])) {
        drawHighlightOverlay(cx, cy, C.hlDestination, false);
    }

    if (containsPos(legalDiscSources, [r, c])) {
        drawHighlightOverlay(cx, cy, C.hlSource, false);
    }

    if (discFrom && samePos(discFrom, [r, c])) {
        drawHighlightOverlay(cx, cy, C.hlSource, true);
    }

    if (containsPos(legalDiscDestinations, [r, c])) {
        drawHighlightOverlay(cx, cy, C.hlDiscDest, false);
    }

    if (selected && selected[0] === r && selected[1] === c) {
        hexPathCentre(cx, cy, HEX_RADIUS - 2);
        ctx.strokeStyle = C.hlSelected;
        ctx.lineWidth = 2.5;
        ctx.stroke();
    }

    ctx.restore();
}

function drawToken(r, c, cx, cy) {
    const tokenR = HEX_RADIUS * 0.42;

    for (const t of (state.tokens["1"] || [])) {
        if (t[0] === r && t[1] === c) {
            ctx.save();
            ctx.shadowColor = "rgba(0,0,0,0.6)";
            ctx.shadowBlur = 8;
            ctx.shadowOffsetY = 2;
            ctx.beginPath();
            ctx.arc(cx, cy, tokenR, 0, 2 * Math.PI);
            ctx.fillStyle = C.p1Fill;
            ctx.fill();
            ctx.restore();

            ctx.beginPath();
            ctx.arc(cx, cy, tokenR, 0, 2 * Math.PI);
            ctx.strokeStyle = C.p1Stroke;
            ctx.lineWidth = 1.5;
            ctx.stroke();

            ctx.beginPath();
            ctx.arc(cx - tokenR * 0.25, cy - tokenR * 0.25, tokenR * 0.3, 0, 2 * Math.PI);
            ctx.fillStyle = "rgba(255,255,255,0.12)";
            ctx.fill();

            if (isWinningToken(r, c)) {
                ctx.beginPath();
                ctx.arc(cx, cy, tokenR + 5, 0, 2 * Math.PI);
                ctx.strokeStyle = C.winRing;
                ctx.lineWidth = 3;
                ctx.stroke();
            }
        }
    }

    for (const t of (state.tokens["2"] || [])) {
        if (t[0] === r && t[1] === c) {
            ctx.save();
            ctx.shadowColor = "rgba(0,0,0,0.6)";
            ctx.shadowBlur = 8;
            ctx.shadowOffsetY = 2;
            ctx.beginPath();
            ctx.arc(cx, cy, tokenR, 0, 2 * Math.PI);
            ctx.fillStyle = C.p2Fill;
            ctx.fill();
            ctx.restore();

            ctx.beginPath();
            ctx.arc(cx, cy, tokenR, 0, 2 * Math.PI);
            ctx.strokeStyle = C.p2Stroke;
            ctx.lineWidth = 1.5;
            ctx.stroke();

            ctx.beginPath();
            ctx.arc(cx - tokenR * 0.25, cy - tokenR * 0.25, tokenR * 0.3, 0, 2 * Math.PI);
            ctx.fillStyle = "rgba(255,255,255,0.08)";
            ctx.fill();

            if (isWinningToken(r, c)) {
                ctx.beginPath();
                ctx.arc(cx, cy, tokenR + 5, 0, 2 * Math.PI);
                ctx.strokeStyle = C.winRing;
                ctx.lineWidth = 3;
                ctx.stroke();
            }
        }
    }
}

function drawWinOverlay() {
    ctx.save();
    ctx.fillStyle = C.winOverlayBg;
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    const cx = canvas.width / 2;
    const cy = canvas.height / 2;

    const grad = ctx.createRadialGradient(cx, cy, 20, cx, cy, 140);
    grad.addColorStop(0, "rgba(255, 215, 0, 0.18)");
    grad.addColorStop(1, "transparent");
    ctx.beginPath();
    ctx.arc(cx, cy, 140, 0, 2 * Math.PI);
    ctx.fillStyle = grad;
    ctx.fill();

    ctx.textAlign = "center";
    ctx.textBaseline = "middle";

    ctx.font = "bold 32px 'Playfair Display', serif";
    ctx.fillStyle = "#FFD700";
    ctx.fillText(`Player ${state.winner} wins`, cx, cy - 18);

    ctx.font = "14px 'DM Sans', sans-serif";
    ctx.fillStyle = "#7A7570";
    ctx.fillText("Press New Game to play again", cx, cy + 18);

    ctx.restore();
}

// ─── Main draw ────────────────────────────────────────────────────────────────
function draw() {
    if (!state) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = C.bg;
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    const board = state.board;
    const layout = getBoardLayout(board);

    for (let r = 0; r < board.length; r++) {
        for (let c = 0; c < board[r].length; c++) {
            const cellValue = board[r][c];

            const isDiscDest = containsPos(legalDiscDestinations, [r, c]);
            if (cellValue === -1 && !isDiscDest) continue;

            const pos = getHexCenter(r, c, layout);
            const cx = pos.x;
            const cy = pos.y;

            if (cellValue === -1) {
                const outerR = HEX_RADIUS - 1.5;
                hexPathCentre(cx, cy, outerR);
                ctx.fillStyle = "#1A1916";
                ctx.fill();
                hexPathCentre(cx, cy, outerR);
                ctx.strokeStyle = "#2E2B24";
                ctx.lineWidth = 1;
                ctx.stroke();
            } else {
                drawDisc(cx, cy, cellValue);
            }

            drawHighlights(r, c, cx, cy);
            drawToken(r, c, cx, cy);
        }
    }

    if (state.game_over) {
        drawWinOverlay();
    }

    updateUI();
    renderMoveLog();
}

// ─── UI updates ───────────────────────────────────────────────────────────────
function getPhaseMessage() {
    if (aiThinking) return "AI thinking…";
    if (!state) return "Select a token";
    if (state.game_over) return `Player ${state.winner} wins!`;

    switch (phase) {
        case "select_token": return "Select a token";
        case "select_destination": return "Choose destination";
        case "select_disc_source": return "Choose a disc to pick up";
        case "select_disc_destination": return "Choose where to place it";
        default: return "Select a token";
    }
}

function getPhaseClass() {
    if (aiThinking) return "phase-thinking";
    if (state?.game_over) return "phase-gameover";

    switch (phase) {
        case "select_token": return "phase-token";
        case "select_destination": return "phase-dest";
        case "select_disc_source": return "phase-source";
        case "select_disc_destination": return "phase-discdst";
        default: return "phase-token";
    }
}

function updateUI() {
    const badge = document.getElementById("phase-badge");
    if (badge) {
        badge.textContent = getPhaseMessage();
        badge.className = "phase-badge " + getPhaseClass();
    }

    const label = document.getElementById("player-label");
    if (label && state) {
        if (state.game_over) {
            label.textContent = `Player ${state.winner} wins!`;
        } else if (aiThinking) {
            label.textContent = "Player 2 (AI) thinking…";
        } else if (humanVsAI && state.current_player === 2) {
            label.textContent = "Player 2 (AI)'s turn";
        } else {
            label.textContent = `Player ${state.current_player}'s turn`;
        }
    }

    const pip1 = document.getElementById("pip-1");
    const pip2 = document.getElementById("pip-2");
    if (pip1 && pip2 && state && !state.game_over) {
        pip1.classList.toggle("active-pip", state.current_player === 1);
        pip2.classList.toggle("active-pip", state.current_player === 2);
    }

    document.body.classList.toggle("ai-thinking", aiThinking);

    const toggle = document.getElementById("ai-toggle");
    if (toggle && toggle.checked !== humanVsAI) {
        toggle.checked = humanVsAI;
    }

    const modeSelect = document.getElementById("ai-mode");
    if (modeSelect && aiMode !== modeSelect.value) {
        modeSelect.value = aiMode;
    }
}

function renderMoveLog() {
    const moveLogEl = document.getElementById("move-log");
    const emptyEl = document.getElementById("log-empty");
    if (!moveLogEl) return;

    moveLogEl.innerHTML = "";

    const log = state?.move_log || [];

    if (emptyEl) emptyEl.style.display = log.length === 0 ? "block" : "none";

    for (const entry of log) {
        const li = document.createElement("li");
        li.textContent = entry;
        moveLogEl.appendChild(li);
    }

    moveLogEl.scrollTop = moveLogEl.scrollHeight;
}

// ─── Click detection ──────────────────────────────────────────────────────────
function getClickedBoardPosition(e) {
    if (!state) return null;

    const rect = canvas.getBoundingClientRect();
    const clickX = e.clientX - rect.left;
    const clickY = e.clientY - rect.top;
    const layout = getBoardLayout(state.board);

    const rawX = clickX - layout.offsetX;
    const rawY = clickY - layout.offsetY;

    const approxRow = Math.floor(rawY / ROW_STEP);

    for (let row = approxRow - 1; row <= approxRow + 1; row++) {
        if (row < 0 || row >= state.board.length) continue;

        const rowShift = (row % 2 === 1) ? CELL_W / 2 : 0;
        const approxCol = Math.floor((rawX - rowShift) / CELL_W);

        for (let col = approxCol - 1; col <= approxCol + 1; col++) {
            if (col < 0 || col >= state.board[row].length) continue;

            if (pointHitsHex(row, col, clickX, clickY, layout)) {
                return [row, col];
            }
        }
    }

    return null;
}

// ─── Network helpers ──────────────────────────────────────────────────────────
async function fetchLegalTokenMoves() {
    const res = await fetch("/legal_token_moves");
    const data = await res.json();
    if (!res.ok) {
        alert(data.error || "Failed to fetch legal token moves.");
        return false;
    }
    legalTokenMoves = data.moves || [];
    return true;
}

async function fetchLegalDiscSources() {
    const res = await fetch("/legal_disc_sources");
    const data = await res.json();
    if (!res.ok) {
        alert(data.error || "Failed to fetch legal disc sources.");
        return false;
    }
    legalDiscSources = data.sources || [];
    return true;
}

async function fetchLegalDiscDestinations(fromPos) {
    const [r, c] = fromPos;
    const res = await fetch(`/legal_disc_destinations?from_r=${r}&from_c=${c}`);
    const data = await res.json();
    if (!res.ok) {
        alert(data.error || "Failed to fetch legal disc destinations.");
        return false;
    }
    legalDiscDestinations = data.destinations || data.targets || [];
    return true;
}

async function fetchState() {
    const res = await fetch("/state");
    state = await res.json();

    if (state.game_over) {
        clearLegalHighlights();
    } else {
        await fetchLegalTokenMoves();
    }

    draw();
    maybeTriggerAIMove();
}

async function maybeTriggerAIMove() {
    if (!humanVsAI || !state || state.game_over || state.awaiting_disc_relocation) return;
    if (state.current_player !== 2 || aiThinking) return;

    aiThinking = true;
    resetTurnState();
    clearLegalHighlights();
    draw();

    try {
        const res = await fetch(`/ai_move?mode=${encodeURIComponent(aiMode)}`, {
            method: "POST"
        });
        const data = await res.json();

        if (!res.ok) {
            alert(data.error || "AI move failed.");
            return;
        }

        state = data;
        resetTurnState();
        clearLegalHighlights();

        if (!state.game_over) {
            await fetchLegalTokenMoves();
        }
    } catch (err) {
        alert("AI move failed.");
    } finally {
        aiThinking = false;
        draw();
    }
}

// ─── Click handler ────────────────────────────────────────────────────────────
canvas.addEventListener("click", async (e) => {
    if (!state || state.game_over || aiThinking) return;
    if (humanVsAI && state.current_player === 2) return;

    const pos = getClickedBoardPosition(e);
    if (!pos) return;

    const myTokens = state.tokens[String(state.current_player)] || [];

    if (phase === "select_token") {
        if (!containsPos(myTokens, pos)) return;

        const destinations = getTokenDestinationsFor(pos);
        if (destinations.length === 0) return;

        tokenFrom = pos;
        tokenTo = null;
        selected = pos;
        legalDestinations = destinations;
        legalDiscSources = [];
        legalDiscDestinations = [];
        phase = "select_destination";
        draw();
        return;
    }

    if (phase === "select_destination") {
        if (containsPos(myTokens, pos)) {
            const destinations = getTokenDestinationsFor(pos);
            if (destinations.length > 0) {
                reselectToken(pos);
            }
            return;
        }

        if (!containsPos(legalDestinations, pos)) return;

        tokenTo = pos;
        selected = pos;

        const res = await fetch("/move", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ token_from: tokenFrom, token_to: tokenTo })
        });

        const data = await res.json();
        if (!res.ok) {
            alert(data.error || "Failed to move token.");
            return;
        }

        state = data;

        if (state.game_over) {
            clearLegalHighlights();
            draw();
            return;
        }

        const ok = await fetchLegalDiscSources();
        if (!ok) return;

        legalDestinations = [];
        legalDiscDestinations = [];

        phase = "select_disc_source";
        draw();
        return;
    }

    if (phase === "select_disc_source") {
        if (!containsPos(legalDiscSources, pos)) return;

        await requestDiscDestinationsFor(pos);
        return;
    }

    if (phase === "select_disc_destination") {
        if (containsPos(legalDiscSources, pos)) {
            await requestDiscDestinationsFor(pos);
            return;
        }

        if (!containsPos(legalDiscDestinations, pos)) return;

        const res = await fetch("/move", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                token_from: tokenFrom,
                token_to: tokenTo,
                disc_from: discFrom,
                disc_to: pos
            })
        });

        const data = await res.json();
        if (!res.ok) {
            alert(data.error || "Failed to relocate disc.");
            return;
        }

        state = data;
        resetTurnState();

        if (state.game_over) {
            clearLegalHighlights();
            draw();
            return;
        }

        if (humanVsAI && state.current_player === 2) {
            clearLegalHighlights();
            draw();
            maybeTriggerAIMove();
            return;
        }

        await fetchLegalTokenMoves();
        draw();
    }
});

// ─── Reset ────────────────────────────────────────────────────────────────────
async function resetGame() {
    await fetch("/reset", { method: "POST" });
    resetTurnState();
    clearLegalHighlights();
    await fetchState();
}

// ─── Boot ─────────────────────────────────────────────────────────────────────
fetchState();

// ─── Mode setup (reads ?mode= from URL) ──────────────────────────────────────
(function applyMode() {
    const params = new URLSearchParams(window.location.search);
    const mode   = params.get("mode") || "local";

    const aiControls = document.getElementById("ai-controls");
    const modeLabel  = document.getElementById("game-mode-label");

    if (mode === "ai") {
        if (modeLabel) modeLabel.textContent = "Strategy · vs AI";
        humanVsAI = true;
        if (aiControls) aiControls.style.display = "flex";

        const toggle = document.getElementById("ai-toggle");
        if (toggle) toggle.checked = true;

        const sub = document.getElementById("ai-mode-sub");
        if (sub) sub.textContent = "AI plays as Player 2";

        const modeSelect = document.getElementById("ai-mode");
        if (modeSelect) {
            aiMode = modeSelect.value || "medium";
        }
    } else {
        if (aiControls) aiControls.style.display = "none";
        if (modeLabel) modeLabel.textContent = "Strategy · Local Multiplayer";
    }
})();