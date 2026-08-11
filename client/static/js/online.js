// ─── Online game state ────────────────────────────────────────────────────────
const socket = io();

let myPlayerNumber = null;
let currentRoomId = null;
let reconnectToken = null;
let autoReconnectInFlight = false;

let state = null;
let selected = null;
let phase = "select_token";
let tokenFrom = null;
let tokenTo = null;
let discFrom = null;
let legalTokenMoves = [];
let legalDestinations = [];
let legalDiscSources = [];
let legalDiscDestinations = [];
let disconnectNotifyTimeout = null;

const ONLINE_SESSION_KEY = "nonaga_online_session";

// ─── Latency logging ──────────────────────────────────────────────────────────
const LATENCY_LOG_KEY = "nonaga_latency_log";
let latencyLog = [];
let latencyPending = {};
let latencySeq = 0;

// Change before each test session in the browser console:
// setLatencyEnvironment("LAN") or setLatencyEnvironment("INTERNET")
let latencyEnvironment = "LAN";

function loadLatencyLog() {
    try {
        const raw = localStorage.getItem(LATENCY_LOG_KEY);
        latencyLog = raw ? JSON.parse(raw) : [];
    } catch {
        latencyLog = [];
    }
}

function saveLatencyLog() {
    localStorage.setItem(LATENCY_LOG_KEY, JSON.stringify(latencyLog));
}

function hasPendingExpectedEvent(expectedEvent) {
    return Object.values(latencyPending).some(entry => entry.expected_event === expectedEvent);
}

function startLatency(action, expectedEvent, extra = {}) {
    const pendingId = `${action}::${++latencySeq}`;
    latencyPending[pendingId] = {
        pending_id: pendingId,
        seq: latencySeq,
        action,
        expected_event: expectedEvent,
        started_at_perf_ms: performance.now(),
        started_at_iso: new Date().toISOString(),
        room_id: currentRoomId,
        player_number: myPlayerNumber,
        environment: latencyEnvironment,
        ...extra,
    };
    return pendingId;
}

function finishLatency(expectedEvent, outcome = "ok", extra = {}) {
    const matching = Object.entries(latencyPending)
        .filter(([, entry]) => entry.expected_event === expectedEvent)
        .sort((a, b) => a[1].started_at_perf_ms - b[1].started_at_perf_ms);

    if (matching.length === 0) return;

    const [pendingId, pending] = matching[0];
    const endedPerf = performance.now();

    const entry = {
        ...pending,
        ended_at_perf_ms: endedPerf,
        ended_at_iso: new Date().toISOString(),
        latency_ms: +(endedPerf - pending.started_at_perf_ms).toFixed(3),
        outcome,
        ...extra,
    };

    latencyLog.push(entry);
    saveLatencyLog();
    delete latencyPending[pendingId];
}

function failPendingLatencies(reason) {
    const pendingIds = Object.keys(latencyPending);
    for (const pendingId of pendingIds) {
        const pending = latencyPending[pendingId];
        const endedPerf = performance.now();

        const entry = {
            ...pending,
            ended_at_perf_ms: endedPerf,
            ended_at_iso: new Date().toISOString(),
            latency_ms: +(endedPerf - pending.started_at_perf_ms).toFixed(3),
            outcome: "error",
            error: reason,
        };

        latencyLog.push(entry);
        delete latencyPending[pendingId];
    }
    saveLatencyLog();
}

function clearLatencyLog() {
    latencyLog = [];
    latencyPending = {};
    latencySeq = 0;
    localStorage.removeItem(LATENCY_LOG_KEY);
    console.log("Latency log cleared.");
}

function downloadLatencyLog() {
    const blob = new Blob([JSON.stringify(latencyLog, null, 2)], {
        type: "application/json",
    });

    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    const stamp = new Date().toISOString().replace(/[:.]/g, "-");
    a.href = url;
    a.download = `nonaga_latency_${latencyEnvironment.toLowerCase()}_${stamp}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
}

function setLatencyEnvironment(value) {
    latencyEnvironment = String(value || "LAN").toUpperCase();
    console.log(`Latency environment set to: ${latencyEnvironment}`);
}

function getLatencyLog() {
    return [...latencyLog];
}

// Expose helpers in browser console
window.clearLatencyLog = clearLatencyLog;
window.downloadLatencyLog = downloadLatencyLog;
window.setLatencyEnvironment = setLatencyEnvironment;
window.getLatencyLog = getLatencyLog;

// ─── Canvas setup ─────────────────────────────────────────────────────────────
const canvas = document.getElementById("board");
const ctx = canvas.getContext("2d");

// ─── Hex geometry ─────────────────────────────────────────────────────────────
const HEX_RADIUS = 25;
const CELL_W = Math.sqrt(3) * HEX_RADIUS;
const CELL_H = 2 * HEX_RADIUS;
const ROW_STEP = CELL_H * 0.75;

const C = {
    bg: "#0E0E0F",
    discFill: "#D9CBAF",
    discStroke: "#A89470",
    discEmpty: "#1E1D1B",
    discEmptyStroke: "#2E2B26",
    discShadow: "rgba(0,0,0,0.55)",
    p1Fill: "#D42B2B",
    p1Stroke: "#FF6060",
    p2Fill: "#111111",
    p2Stroke: "#555555",
    hlDestination: "#10B981",
    hlSource: "#F59E0B",
    hlDiscDest: "#A78BFA",
    hlSelected: "#FFFFFF",
    winRing: "#FFD700",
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

function requestDiscDestinationsFor(pos) {
    discFrom = pos;
    selected = pos;
    legalDiscDestinations = [];
    phase = "select_disc_destination";

    startLatency("disc_source_query", "legal_disc_destinations", {
        disc_from: pos,
    });

    socket.emit("online_get_disc_destinations", {
        room_id: currentRoomId,
        from_r: pos[0],
        from_c: pos[1],
    });

    draw();
}

function saveOnlineSession() {
    if (!currentRoomId || !myPlayerNumber || !reconnectToken) return;
    localStorage.setItem(
        ONLINE_SESSION_KEY,
        JSON.stringify({
            room_id: currentRoomId,
            player_number: myPlayerNumber,
            reconnect_token: reconnectToken,
        })
    );
}

function loadOnlineSession() {
    try {
        const raw = localStorage.getItem(ONLINE_SESSION_KEY);
        return raw ? JSON.parse(raw) : null;
    } catch {
        return null;
    }
}

function clearOnlineSession() {
    localStorage.removeItem(ONLINE_SESSION_KEY);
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

function clearHighlights() {
    legalDestinations = [];
    legalDiscSources = [];
    legalDiscDestinations = [];
}

function isWinningToken(r, c) {
    if (!state || !state.game_over || !state.winner) return false;
    return containsPos(state.tokens[String(state.winner)] || [], [r, c]);
}

function setLobbyError(msg) {
    const el = document.getElementById("lobby-error");
    if (el) el.textContent = msg || "";
}

function setLobbyInfo(msg) {
    const el = document.getElementById("lobby-info");
    if (el) el.textContent = msg || "";
}

function restoreWaitingLobby(roomId, playerNum) {
    currentRoomId = roomId;
    myPlayerNumber = playerNum;

    document.getElementById("lobby").style.display = "block";
    document.getElementById("game-screen").style.display = "none";
    document.getElementById("lobby-waiting").style.display = "block";
    document.getElementById("room-code-display").textContent = roomId;
    document.getElementById("lobby-status").textContent = "Reconnected. Waiting for your opponent…";
    document.querySelectorAll(".lobby-btn").forEach(b => b.disabled = true);
    setLobbyError("");
    setLobbyInfo("");
}

function returnToLobby(message = "") {
    clearOnlineSession();

    currentRoomId = null;
    myPlayerNumber = null;
    reconnectToken = null;
    autoReconnectInFlight = false;

    state = null;
    selected = null;
    tokenFrom = null;
    tokenTo = null;
    discFrom = null;
    legalTokenMoves = [];
    legalDestinations = [];
    legalDiscSources = [];
    legalDiscDestinations = [];
    phase = "select_token";

    hideNotify();

    document.getElementById("game-screen").style.display = "none";
    document.getElementById("lobby").style.display = "block";
    document.getElementById("lobby-waiting").style.display = "none";
    document.getElementById("room-code-display").textContent = "—";
    document.getElementById("lobby-status").textContent = "Waiting for your opponent…";
    document.querySelectorAll(".lobby-btn").forEach(b => b.disabled = false);

    setLobbyError("");
    setLobbyInfo(message);
}

function leaveRoom() {
    if (!currentRoomId) {
        returnToLobby("");
        return;
    }

    socket.emit("online_leave_room", { room_id: currentRoomId });
}

// ─── Hex geometry helpers ─────────────────────────────────────────────────────
function getHexRawPosition(row, col) {
    return { x: col * CELL_W + (row % 2 === 1 ? CELL_W / 2 : 0), y: row * ROW_STEP };
}

function getBoardLayout(board) {
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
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
        offsetX: (canvas.width - (maxX - minX)) / 2 - minX,
        offsetY: (canvas.height - (maxY - minY)) / 2 - minY
    };
}

function getHexCenter(row, col, layout) {
    const raw = getHexRawPosition(row, col);
    return { x: raw.x + layout.offsetX + CELL_W / 2, y: raw.y + layout.offsetY + CELL_H / 2 };
}

function getHexPosition(row, col, layout) {
    const raw = getHexRawPosition(row, col);
    return { x: raw.x + layout.offsetX, y: raw.y + layout.offsetY };
}

// ─── Drawing ──────────────────────────────────────────────────────────────────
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
    hexPathCentre(x + CELL_W / 2, y + CELL_H / 2, HEX_RADIUS - 1);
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

function drawHighlightOverlay(cx, cy, color, dashed) {
    const innerR = HEX_RADIUS - 2;
    hexPathCentre(cx, cy, innerR);
    ctx.fillStyle = color + "28";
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

    if (containsPos(legalDestinations, [r, c])) drawHighlightOverlay(cx, cy, C.hlDestination, false);
    if (containsPos(legalDiscSources, [r, c])) drawHighlightOverlay(cx, cy, C.hlSource, false);
    if (discFrom && samePos(discFrom, [r, c])) drawHighlightOverlay(cx, cy, C.hlSource, true);
    if (containsPos(legalDiscDestinations, [r, c])) drawHighlightOverlay(cx, cy, C.hlDiscDest, false);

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
    grad.addColorStop(0, "rgba(255,215,0,0.18)");
    grad.addColorStop(1, "transparent");
    ctx.beginPath();
    ctx.arc(cx, cy, 140, 0, 2 * Math.PI);
    ctx.fillStyle = grad;
    ctx.fill();

    ctx.textAlign = "center";
    ctx.textBaseline = "middle";

    const isMe = state.winner === myPlayerNumber;

    ctx.font = "bold 32px 'Playfair Display', serif";
    ctx.fillStyle = "#FFD700";
    ctx.fillText(isMe ? "You win!" : `Player ${state.winner} wins`, cx, cy - 18);

    ctx.font = "14px 'DM Sans', sans-serif";
    ctx.fillStyle = "#7A7570";
    const resetMessage = myPlayerNumber === 1
        ? "Press New Game to play again"
        : "Waiting for the room host to start a new game";
    ctx.fillText(resetMessage, cx, cy + 18);

    ctx.restore();
}

function draw() {
    if (!state) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = C.bg;
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    const board = state.board;
    const layout = getBoardLayout(board);

    for (let r = 0; r < board.length; r++) {
        for (let c = 0; c < board[r].length; c++) {
            const cv = board[r][c];
            const isDiscDest = containsPos(legalDiscDestinations, [r, c]);
            if (cv === -1 && !isDiscDest) continue;

            const pos = getHexCenter(r, c, layout);

            if (cv === -1) {
                const outerR = HEX_RADIUS - 1.5;
                hexPathCentre(pos.x, pos.y, outerR);
                ctx.fillStyle = "#1A1916";
                ctx.fill();
                hexPathCentre(pos.x, pos.y, outerR);
                ctx.strokeStyle = "#2E2B24";
                ctx.lineWidth = 1;
                ctx.stroke();
            } else {
                drawDisc(pos.x, pos.y, cv);
            }

            drawHighlights(r, c, pos.x, pos.y);
            drawToken(r, c, pos.x, pos.y);
        }
    }

    if (state && state.game_over) drawWinOverlay();

    updateGameUI();
    renderMoveLog();
}

// ─── UI ───────────────────────────────────────────────────────────────────────
function getPhaseMessage() {
    if (!state) return "Waiting…";
    if (state.game_over) return state.winner === myPlayerNumber ? "You win!" : `Player ${state.winner} wins!`;
    if (state.current_player !== myPlayerNumber) return "Opponent's turn…";
    switch (phase) {
        case "select_token": return "Select your token";
        case "select_destination": return "Choose destination";
        case "select_disc_source": return "Choose a disc to pick up";
        case "select_disc_destination": return "Choose where to place it";
        default: return "Your turn";
    }
}

function getPhaseClass() {
    if (state?.game_over) return "phase-gameover";
    if (state && state.current_player !== myPlayerNumber) return "phase-token";
    switch (phase) {
        case "select_token": return "phase-token";
        case "select_destination": return "phase-dest";
        case "select_disc_source": return "phase-source";
        case "select_disc_destination": return "phase-discdst";
        default: return "phase-token";
    }
}

function updateGameUI() {
    const badge = document.getElementById("phase-badge");
    if (badge) {
        badge.textContent = getPhaseMessage();
        badge.className = "phase-badge " + getPhaseClass();
    }

    const label = document.getElementById("player-label");
    if (label && state) {
        if (state.game_over) {
            label.textContent = state.winner === myPlayerNumber ? "You win!" : "You lose";
        } else {
            label.textContent = state.current_player === myPlayerNumber ? "Your turn" : "Opponent's turn";
        }
    }

    const pip1 = document.getElementById("pip-1");
    const pip2 = document.getElementById("pip-2");
    if (pip1 && pip2 && state && !state.game_over) {
        pip1.classList.toggle("active-pip", state.current_player === 1);
        pip2.classList.toggle("active-pip", state.current_player === 2);
    }

    canvas.style.cursor = (state && !state.game_over && state.current_player === myPlayerNumber) ? "crosshair" : "default";
}

function renderMoveLog() {
    const el = document.getElementById("move-log");
    const empty = document.getElementById("log-empty");
    if (!el) return;

    el.innerHTML = "";
    const log = state?.move_log || [];

    if (empty) empty.style.display = log.length === 0 ? "block" : "none";

    for (const entry of log) {
        const li = document.createElement("li");
        li.textContent = entry;
        el.appendChild(li);
    }

    el.scrollTop = el.scrollHeight;
}

function showNotify(msg, persistent) {
    const el = document.getElementById("online-notify");
    if (!el) return;
    el.textContent = msg;
    el.style.display = "block";

    if (!persistent) {
        clearTimeout(disconnectNotifyTimeout);
        disconnectNotifyTimeout = setTimeout(() => {
            el.style.display = "none";
        }, 5000);
    }
}

function hideNotify() {
    const el = document.getElementById("online-notify");
    if (el) el.style.display = "none";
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
            if (pointHitsHex(row, col, clickX, clickY, layout)) return [row, col];
        }
    }

    return null;
}

// ─── Canvas click handler ─────────────────────────────────────────────────────
canvas.addEventListener("click", (e) => {
    if (!state || state.game_over) return;
    if (state.current_player !== myPlayerNumber) return;

    const pos = getClickedBoardPosition(e);
    if (!pos) return;

    const myTokens = state.tokens[String(myPlayerNumber)] || [];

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

        startLatency("token_move_submit", "legal_disc_sources", {
            token_from: tokenFrom,
            token_to: tokenTo,
        });

        socket.emit("online_move", {
            room_id: currentRoomId,
            token_from: tokenFrom,
            token_to: tokenTo,
        });
        return;
    }

    if (phase === "select_disc_source") {
        if (!containsPos(legalDiscSources, pos)) return;

        requestDiscDestinationsFor(pos);
        return;
    }

    if (phase === "select_disc_destination") {
        if (containsPos(legalDiscSources, pos)) {
            requestDiscDestinationsFor(pos);
            return;
        }

        if (!containsPos(legalDiscDestinations, pos)) return;

        startLatency("disc_relocation_submit", "state_update", {
            disc_from: discFrom,
            disc_to: pos,
        });

        socket.emit("online_move", {
            room_id: currentRoomId,
            disc_from: discFrom,
            disc_to: pos,
        });

        clearHighlights();
        selected = null;
    }
});

// ─── Lobby functions ──────────────────────────────────────────────────────────
function createRoom() {
    setLobbyError("");
    setLobbyInfo("");
    document.getElementById("lobby-waiting").style.display = "block";
    document.querySelectorAll(".lobby-btn").forEach(b => b.disabled = true);
    socket.emit("create_room");
}

function joinRoom() {
    const code = document.getElementById("join-code-input").value.trim();
    if (code.length !== 4 || !/^\d{4}$/.test(code)) {
        setLobbyError("Please enter a valid 4-digit code.");
        return;
    }
    setLobbyError("");
    setLobbyInfo("");
    document.querySelectorAll(".lobby-btn").forEach(b => b.disabled = true);
    socket.emit("join_room_request", { room_id: code });
}

function showGameScreen(roomId, playerNum) {
    document.getElementById("lobby").style.display = "none";
    document.getElementById("game-screen").style.display = "grid";
    document.getElementById("room-code-ingame").textContent = roomId;
    const badge = document.getElementById("online-you-badge");
    if (badge) badge.textContent = `You are Player ${playerNum}`;

    const resetButton = document.getElementById("online-reset-button");
    if (resetButton) resetButton.style.display = playerNum === 1 ? "" : "none";
}

function onlineResetGame() {
    if (!currentRoomId || myPlayerNumber !== 1) return;
    socket.emit("online_reset", { room_id: currentRoomId });
    resetTurnState();
}

// ─── SocketIO event handlers ──────────────────────────────────────────────────
socket.on("connect", () => {
    const saved = loadOnlineSession();

    if (
        saved &&
        saved.room_id &&
        saved.reconnect_token &&
        !currentRoomId
    ) {
        autoReconnectInFlight = true;
        socket.emit("online_reconnect", {
            room_id: saved.room_id,
            reconnect_token: saved.reconnect_token,
        });
    }
});

socket.on("room_created", (data) => {
    currentRoomId = data.room_id;
    myPlayerNumber = data.player_number;
    reconnectToken = data.reconnect_token;
    saveOnlineSession();

    const el = document.getElementById("room-code-display");
    if (el) el.textContent = data.room_id;

    const status = document.getElementById("lobby-status");
    if (status) status.textContent = "Waiting for your opponent to join…";
});

socket.on("game_start", (data) => {
    currentRoomId = data.room_id;
    myPlayerNumber = data.player_number;
    reconnectToken = data.reconnect_token;
    saveOnlineSession();

    state = data.state;
    resetTurnState();
    showGameScreen(data.room_id, data.player_number);
    draw();
});

socket.on("reconnect_waiting", (data) => {
    currentRoomId = data.room_id;
    myPlayerNumber = data.player_number;
    reconnectToken = data.reconnect_token;
    autoReconnectInFlight = false;
    saveOnlineSession();

    restoreWaitingLobby(data.room_id, data.player_number);
});

socket.on("reconnect_success", (data) => {
    currentRoomId = data.room_id;
    myPlayerNumber = data.player_number;
    reconnectToken = data.reconnect_token;
    autoReconnectInFlight = false;
    saveOnlineSession();

    state = data.state;
    resetTurnState();
    showGameScreen(data.room_id, data.player_number);
    draw();
    showNotify("Reconnected successfully.", false);
});

socket.on("legal_token_moves", (data) => {
    legalTokenMoves = data.moves || [];
    if (state && state.current_player === myPlayerNumber && phase === "select_token") {
        draw();
    }
});

socket.on("legal_disc_sources", (data) => {
    finishLatency("legal_disc_sources", "ok");
    legalDiscSources = data.sources || [];
    legalDiscDestinations = [];
    phase = "select_disc_source";
    draw();
});

socket.on("legal_disc_destinations", (data) => {
    finishLatency("legal_disc_destinations", "ok");
    legalDiscDestinations = data.destinations || [];
    draw();
});

socket.on("state_update", (data) => {
    state = data.state;

    finishLatency("state_update", "ok", {
        current_player_after: data.state.current_player,
        awaiting_disc_relocation_after: data.state.awaiting_disc_relocation,
        game_over_after: data.state.game_over,
    });

    // Special case: a token move can end the game immediately, so there may be no legal_disc_sources event.
    if (data.state.game_over && hasPendingExpectedEvent("legal_disc_sources")) {
        finishLatency("legal_disc_sources", "ok", {
            resolved_by: "state_update_game_over",
            current_player_after: data.state.current_player,
            awaiting_disc_relocation_after: data.state.awaiting_disc_relocation,
            game_over_after: data.state.game_over,
        });
    }

    if (state.game_over) {
        clearHighlights();
        selected = null;
        draw();
        return;
    }

    if (state.current_player === myPlayerNumber && !state.awaiting_disc_relocation) {
        resetTurnState();
    } else if (state.current_player !== myPlayerNumber) {
        clearHighlights();
        selected = null;
        phase = "select_token";
    }

    draw();
});

socket.on("room_closed", (data) => {
    failPendingLatencies("room closed");

    const leftPlayer = data.left_player;
    const msg =
        leftPlayer === myPlayerNumber
            ? "You left the room."
            : `Player ${leftPlayer} left the room. The room has been closed.`;

    returnToLobby(msg);
});

socket.on("opponent_disconnected", (data) => {
    showNotify(data.message, true);
});

socket.on("opponent_reconnected", (data) => {
    showNotify(data.message, false);
    hideNotify();
});

socket.on("game_over_disconnect", (data) => {
    failPendingLatencies("game over due to disconnect");
    clearOnlineSession();

    if (state) {
        state.game_over = true;
        state.winner = data.winner;
    }

    clearHighlights();

    const notify = document.getElementById("online-notify");
    if (notify) {
        notify.textContent = data.message;
        notify.style.display = "block";
    }

    draw();
});

socket.on("room_error", (data) => {
    failPendingLatencies(data.error || "An error occurred.");

    const message = data.error || "An error occurred.";

    if (autoReconnectInFlight) {
        autoReconnectInFlight = false;
        clearOnlineSession();
        currentRoomId = null;
        myPlayerNumber = null;
        reconnectToken = null;

        if (message === "Cannot reconnect: room not found." || message === "Reconnect token is invalid.") {
            document.querySelectorAll(".lobby-btn").forEach(b => b.disabled = false);
            document.getElementById("lobby-waiting").style.display = "none";
            setLobbyError("");
            setLobbyInfo("");
            return;
        }
    }

    setLobbyError(message);
    document.querySelectorAll(".lobby-btn").forEach(b => b.disabled = false);
    document.getElementById("lobby-waiting").style.display = "none";

    if (document.getElementById("game-screen").style.display !== "none") {
        showNotify(message, false);
    }
});

socket.on("disconnect", () => {
    failPendingLatencies("socket disconnected");

    if (currentRoomId && reconnectToken) {
        showNotify("You lost connection. Attempting to reconnect…", true);
    }
});

// ─── Boot ─────────────────────────────────────────────────────────────────────
loadLatencyLog();
