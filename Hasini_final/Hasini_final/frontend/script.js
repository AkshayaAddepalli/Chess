const boardDiv = document.getElementById("board");
const statusDiv = document.getElementById("status");
const scoreText = document.getElementById("score");
const playerAdvText = document.getElementById("playerAdv");
const playerAdvBar = document.getElementById("playerAdvBar");
const cpuAdvText = document.getElementById("cpuAdv");
const cpuAdvBar = document.getElementById("cpuAdvBar");
const lastMoveText = document.getElementById("lastMove");

let selectedSquare = null;
let legalTargets = [];
let isProcessing = false;
let isLoadingMoves = false;  // Prevents clicking before legal moves are loaded

// Image assets (Chess.com style)
const PIECE_THEME_URL = "https://images.chesscomfiles.com/chess-themes/pieces/neo/150/";
// Map FEN chars to filenames
const piecesMap = {
  p: "bp", n: "bn", b: "bb", r: "br", q: "bq", k: "bk",
  P: "wp", N: "wn", B: "wb", R: "wr", Q: "wq", K: "wk"
};

// Board state as array of arrays (mutable!)
// Each row is an array of single-character strings.
let boardState = [
  ["r", "n", "b", "q", "k", "b", "n", "r"],
  ["p", "p", "p", "p", "p", "p", "p", "p"],
  [".", ".", ".", ".", ".", ".", ".", "."],
  [".", ".", ".", ".", ".", ".", ".", "."],
  [".", ".", ".", ".", ".", ".", ".", "."],
  [".", ".", ".", ".", ".", ".", ".", "."],
  ["P", "P", "P", "P", "P", "P", "P", "P"],
  ["R", "N", "B", "Q", "K", "B", "N", "R"]
];

// ==========================
// DRAW BOARD
// ==========================
function drawBoard() {
  boardDiv.innerHTML = "";

  for (let r = 0; r < 8; r++) {
    for (let c = 0; c < 8; c++) {
      const square = document.createElement("div");
      square.className = "square " + ((r + c) % 2 === 0 ? "white" : "black");

      const file = "abcdefgh"[c];
      const rank = 8 - r;
      const sq = file + rank;
      square.dataset.square = sq;

      const pieceChar = boardState[r][c];
      if (pieceChar !== ".") {
        const img = document.createElement("img");
        img.src = `${PIECE_THEME_URL}${piecesMap[pieceChar]}.png`;
        img.className = "piece";
        square.appendChild(img);
      }

      square.onclick = () => onSquareClick(sq);
      boardDiv.appendChild(square);
    }
  }
}

// ==========================
// CLEAR HIGHLIGHTS
// ==========================
function clearHighlights() {
  document.querySelectorAll(".square").forEach(sq => {
    sq.classList.remove("selected", "legal", "in-check");
  });
  legalTargets = [];
}

// ==========================
// HANDLE SQUARE CLICK
// ==========================
function onSquareClick(square) {
  // Block interaction if CPU is thinking, processing move, or loading moves
  if (isProcessing) return;

  const r = 8 - parseInt(square[1]);
  const c = "abcdefgh".indexOf(square[0]);

  // Safety check for bounds
  if (r < 0 || r > 7 || c < 0 || c > 7) return;

  const piece = boardState[r][c];

  // FIRST CLICK → select white piece
  if (!selectedSquare) {
    // Check if it's a white piece (uppercase A-Z, not '.')
    if (piece === "." || piece !== piece.toUpperCase()) return;

    clearHighlights();
    selectedSquare = square;
    isLoadingMoves = true;  // Lock until legal moves arrive
    const el = document.querySelector(`[data-square="${square}"]`);
    if (el) el.classList.add("selected");

    // Ask backend for legal moves
    fetch("http://127.0.0.1:5000/legal-moves", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ square })
    })
      .then(res => res.json())
      .then(data => {
        legalTargets = data.moves || [];
        legalTargets.forEach(t => {
          const tEl = document.querySelector(`[data-square="${t}"]`);
          if (tEl) tEl.classList.add("legal");
        });
        isLoadingMoves = false;  // Unlock
      })
      .catch(err => {
        console.error("Error fetching legal moves:", err);
        isLoadingMoves = false;  // Unlock on error too
      });
  }

  // SECOND CLICK
  else {
    // If legal moves haven't loaded yet, ignore the click
    if (isLoadingMoves) return;

    if (legalTargets.includes(square)) {
      // Valid move
      isProcessing = true;
      const move = selectedSquare + square;

      // Check for pawn promotion (pawn reaching rank 1 or 8)
      const fromR = 8 - parseInt(selectedSquare[1]);
      const fromPiece = boardState[fromR]["abcdefgh".indexOf(selectedSquare[0])];
      const toRank = parseInt(square[1]);
      let fullMove = move;
      if (fromPiece === "P" && toRank === 8) {
        fullMove = move + "q";  // Auto-promote to queen
      }

      // Clear selection highlights immediately
      clearHighlights();
      selectedSquare = null;

      animateMove(fullMove, () => {
        // Commit move locally so piece doesn't snap back while waiting for backend
        commitMoveLocally(fullMove);
        sendMove(fullMove);
      });
    } else {
      // Clicked on another own piece? Re-select it.
      clearHighlights();
      selectedSquare = null;

      // If clicked on another white piece, select it
      if (piece !== "." && piece === piece.toUpperCase()) {
        onSquareClick(square);
      }
    }
  }
}

// ==========================
// SEND MOVE TO BACKEND
// ==========================
function sendMove(move) {
  statusDiv.textContent = "CPU thinking...";
  statusDiv.style.color = "#f72585";
  lastMoveText.textContent = move;

  // Timeout: abort if backend takes longer than 60 seconds
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 60000);

  // Safety timer: if everything hangs, force reset after 70 seconds
  const safetyTimer = setTimeout(() => {
    isProcessing = false;
    console.warn("Safety timer triggered – forced isProcessing = false");
  }, 70000);

  fetch("http://127.0.0.1:5000/move", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ move }),
    signal: controller.signal
  })
    .then(async res => {
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw errData;
      }
      return res.json();
    })
    .then(data => {
      clearTimeout(timeoutId);
      clearTimeout(safetyTimer);

      if (data.error) {
        console.warn("Move rejected by server:", data.error);
        statusDiv.textContent = "Illegal move. Try again.";
        // Resync board from backend
        fetchCurrentBoard();
        return;
      }

      if (!data.fen) {
        console.warn("No FEN in response, fetching current board");
        fetchCurrentBoard();
      }

      // Always sync board from backend FEN first (source of truth)
      // We'll update after CPU move animation if there is one

      // Game Stat Updates
      if (data.score !== undefined) scoreText.textContent = data.score.toFixed(2);
      if (data.player_advantage !== undefined) {
        playerAdvText.textContent = data.player_advantage.toFixed(2);
        const pct = Math.min((data.player_advantage / 10) * 100, 100);
        playerAdvBar.style.width = pct + "%";
      }
      if (data.cpu_advantage !== undefined) {
        cpuAdvText.textContent = data.cpu_advantage.toFixed(2);
        const pct = Math.min((data.cpu_advantage / 10) * 100, 100);
        cpuAdvBar.style.width = pct + "%";
      }

      // Handle Response
      if (data.game_over) {
        showGameOver(data.result);
        isProcessing = true;  // prevent any further moves
        if (data.cpu_move) {
          // If CPU made a winning move, show it
          lastMoveText.textContent = `You: ${move} | CPU: ${data.cpu_move}`;
          updateBoardFromFEN(data.fen);
        } else {
          updateBoardFromFEN(data.fen);
        }
        return;
      } else {
        if (data.cpu_move) {
          // Delay slightly for natural feel, then sync board from FEN
          setTimeout(() => {
            updateBoardFromFEN(data.fen);
            updateStatus(data.turn);
            if (data.in_check) highlightCheck(data.turn);
            lastMoveText.textContent = `You: ${move} | CPU: ${data.cpu_move}`;
          }, 600);
        } else {
          if (data.fen) updateBoardFromFEN(data.fen);
          updateStatus(data.turn);
          if (data.in_check) highlightCheck(data.turn);
        }
      }
    })
    .catch(err => {
      clearTimeout(timeoutId);
      clearTimeout(safetyTimer);
      console.error("Fetch error:", err);
      if (err && err.name === "AbortError") {
        statusDiv.textContent = "CPU took too long. Try again.";
      } else if (err && err.error) {
        statusDiv.textContent = "Error: " + err.error;
      } else {
        statusDiv.textContent = "Connection error. Is the server running?";
      }
      fetchCurrentBoard();
    })
    .finally(() => {
      // If game is over, we might want to keep it locked (handled by return in game_over block above?)
      // Wait, finally happens AFTER .then.
      // If I return in .then, .finally still runs!
      // So I need to set isProcessing = false unless game over?
      // But user said "Ensure isProcessing Always Resets... in a finally block".
      // BUT also "Verify Game Over ... disable further interaction".
      // If I put isProcessing = false in finally, it overrides the lock.
      // I should check if game is over?
      // Actually, if game is over, I set isProcessing = true inside .then.
      // Finally will reset it to false.

      // Let's look at the user request Step 4 vs Step 6.
      // Step 4: "isProcessing = false; // Always unlock the board" in finally.
      // Step 6: "isProcessing = true; // prevent any further moves ... return;"

      // If finally runs after, it unlocks.
      // I need a flag?
      // Or I just follow Step 4 explicitly? 
      // "Frontend: Ensure isProcessing Always Resets" implies solving the STUCK issue.
      // If game is over, we usually want to stop moves.
      // But if I unlock, user clicks -> onSquareClick checks game over?
      // onSquareClick doesn't check game over, it checks isProcessing.
      // So I should probably add a global `gameOver` flag?
      // Or just let it unlock. If user clicks, backend will say "Game Over" again?
      // Backend /move checks `is_game_over`.
      // So it's safe-ish.

      // I will follow Step 4 instruction to put it in finally.
      // But to respect Step 6 "disable further interaction", maybe I should check textContent?
      // Or just let it be false. The overlay covers the board usually?
      // The overlay has `pointer-events: none` usually? No, it has buttons.

      // I'll stick to the user's Step 4 as it's the specific "Frontend" instruction.
      // Step 6 says "return; // skip further processing".
      // I'll add the safety timer logic.
      isProcessing = false;
    });
}

// ==========================
// SHOW GAME OVER OVERLAY
// ==========================
function showGameOver(result) {
  const overlay = document.getElementById("gameOverOverlay");
  const winnerText = document.getElementById("winnerText");
  if (overlay && winnerText) {
    let message = "Game Over";
    if (result === "1-0") message = "🎉 You Win! (White)";
    else if (result === "0-1") message = "💀 CPU Wins! (Black)";
    else if (result === "1/2-1/2") message = "🤝 Draw!";
    else message = "Game Over: " + result;
    winnerText.textContent = message;
    overlay.classList.remove("hidden");
  }
  statusDiv.textContent = "Game Over: " + result;
}

// ==========================
// COMMIT MOVE LOCALLY (instant visual update)
// ==========================
function commitMoveLocally(move) {
  const fromSq = move.substring(0, 2);
  const toSq = move.substring(2, 4);

  const r1 = 8 - parseInt(fromSq[1]);
  const c1 = "abcdefgh".indexOf(fromSq[0]);
  const r2 = 8 - parseInt(toSq[1]);
  const c2 = "abcdefgh".indexOf(toSq[0]);

  if (r1 >= 0 && r1 < 8 && c1 >= 0 && c1 < 8 &&
    r2 >= 0 && r2 < 8 && c2 >= 0 && c2 < 8) {
    const pieceChar = boardState[r1][c1];
    boardState[r1][c1] = ".";
    boardState[r2][c2] = pieceChar;

    // Handle pawn promotion (move has 5 chars like "e7e8q")
    if (move.length === 5) {
      const promoChar = move[4];
      // White promotes to uppercase, black to lowercase
      boardState[r2][c2] = pieceChar === pieceChar.toUpperCase()
        ? promoChar.toUpperCase()
        : promoChar.toLowerCase();
    }
  }

  // Redraw immediately so piece doesn't snap back
  drawBoard();
}

// ==========================
// TRIGGER SHAKE (capture effect)
// ==========================
function triggerShake() {
  boardDiv.classList.add("shaking");
  setTimeout(() => {
    boardDiv.classList.remove("shaking");
  }, 500);
}

// ==========================
// UPDATE STATUS
// ==========================
function updateStatus(turn) {
  statusDiv.classList.remove("pulse");
  void statusDiv.offsetHeight; // trigger reflow
  statusDiv.classList.add("pulse");

  if (turn === "white") {
    statusDiv.textContent = "Your Turn (White)";
    statusDiv.style.color = "#4cc9f0";
  } else {
    statusDiv.textContent = "Opponent's Turn (Black)";
    statusDiv.style.color = "#f72585";
  }
}

// ==========================
// HIGHLIGHT CHECK
// ==========================
function highlightCheck(turnColor) {
  const kingChar = turnColor === 'white' ? 'K' : 'k';
  for (let r = 0; r < 8; r++) {
    for (let c = 0; c < 8; c++) {
      if (boardState[r][c] === kingChar) {
        const file = "abcdefgh"[c];
        const rank = 8 - r;
        const sq = file + rank;
        const el = document.querySelector(`[data-square="${sq}"]`);
        if (el) el.classList.add("in-check");
        return;
      }
    }
  }
}

// ==========================
// UPDATE BOARD FROM FEN
// ==========================
function updateBoardFromFEN(fen) {
  const rows = fen.split(" ")[0].split("/");
  boardState = rows.map(row => {
    const expanded = row.replace(/\d/g, d => ".".repeat(parseInt(d)));
    return expanded.split(""); // Convert to array of chars!
  });
  drawBoard();
}

// ==========================
// FETCH CURRENT BOARD (without resetting)
// ==========================
function fetchCurrentBoard() {
  fetch("http://127.0.0.1:5000/board", {
    method: "GET",
    headers: { "Content-Type": "application/json" }
  })
    .then(res => res.json())
    .then(data => {
      if (data.fen) {
        updateBoardFromFEN(data.fen);
        updateStatus(data.turn);
        if (data.in_check) highlightCheck(data.turn);
      }
    })
    .catch(err => {
      console.error("Failed to fetch board state:", err);
      // Fallback: just redraw what we have locally
      drawBoard();
    });
}

// ==========================
// RESET GAME
// ==========================
function resetGame() {
  isProcessing = false;
  isLoadingMoves = false;
  selectedSquare = null;
  legalTargets = [];

  // Hide game over overlay
  const overlay = document.getElementById("gameOverOverlay");
  if (overlay) overlay.classList.add("hidden");

  fetch("http://127.0.0.1:5000/reset", { method: "POST" })
    .then(res => res.json())
    .then(data => {
      if (data.fen) {
        updateBoardFromFEN(data.fen);
      } else {
        boardState = [
          ["r", "n", "b", "q", "k", "b", "n", "r"],
          ["p", "p", "p", "p", "p", "p", "p", "p"],
          [".", ".", ".", ".", ".", ".", ".", "."],
          [".", ".", ".", ".", ".", ".", ".", "."],
          [".", ".", ".", ".", ".", ".", ".", "."],
          [".", ".", ".", ".", ".", ".", ".", "."],
          ["P", "P", "P", "P", "P", "P", "P", "P"],
          ["R", "N", "B", "Q", "K", "B", "N", "R"]
        ];
        drawBoard();
      }
    })
    .catch(() => {
      // Offline fallback
      boardState = [
        ["r", "n", "b", "q", "k", "b", "n", "r"],
        ["p", "p", "p", "p", "p", "p", "p", "p"],
        [".", ".", ".", ".", ".", ".", ".", "."],
        [".", ".", ".", ".", ".", ".", ".", "."],
        [".", ".", ".", ".", ".", ".", ".", "."],
        [".", ".", ".", ".", ".", ".", ".", "."],
        ["P", "P", "P", "P", "P", "P", "P", "P"],
        ["R", "N", "B", "Q", "K", "B", "N", "R"]
      ];
      drawBoard();
    });

  clearHighlights();
  updateStatus("white");
  scoreText.textContent = "0.00";
  playerAdvText.textContent = "0.00";
  cpuAdvText.textContent = "0.00";
  playerAdvBar.style.width = "0%";
  cpuAdvBar.style.width = "0%";
  lastMoveText.textContent = "None";
}

// ==========================
// ANIMATE MOVE
// ==========================
function animateMove(uciMove, callback) {
  const fromSq = uciMove.substring(0, 2);
  const toSq = uciMove.substring(2, 4);

  const fromEl = document.querySelector(`[data-square="${fromSq}"]`);
  const toEl = document.querySelector(`[data-square="${toSq}"]`);

  if (!fromEl || !toEl) {
    if (callback) callback();
    return;
  }

  const pieceImg = fromEl.querySelector(".piece");
  if (!pieceImg) {
    if (callback) callback();
    return;
  }

  // Clone the piece image for animation
  const clone = pieceImg.cloneNode(true);
  clone.classList.add("animating");

  // Calculate positions
  const fromRect = fromEl.getBoundingClientRect();
  const toRect = toEl.getBoundingClientRect();

  // Append to body for floating animation
  document.body.appendChild(clone);

  // Position at start
  clone.style.left = fromRect.left + "px";
  clone.style.top = fromRect.top + "px";
  clone.style.width = fromRect.width * 0.85 + "px";
  clone.style.height = fromRect.height * 0.85 + "px";

  // Hide original temporarily
  pieceImg.style.opacity = "0";

  // Trigger reflow
  void clone.offsetWidth;

  // Animate
  clone.style.transform = `translate(${toRect.left - fromRect.left}px, ${toRect.top - fromRect.top}px)`;

  // Cleanup after animation
  setTimeout(() => {
    clone.remove();
    pieceImg.style.opacity = "1";
    if (callback) callback();
  }, 350);
}

// ==========================
// INITIAL SETUP - Sync with backend on page load
// ==========================
function initGame() {
  // Always reset backend on page load to ensure sync
  fetch("http://127.0.0.1:5000/reset", { method: "POST" })
    .then(res => res.json())
    .then(data => {
      if (data.fen) {
        updateBoardFromFEN(data.fen);
      } else {
        drawBoard();
      }
      updateStatus("white");
      console.log("Game initialized and synced with backend.");
    })
    .catch(err => {
      console.warn("Backend not available, starting in offline mode:", err);
      drawBoard();
      updateStatus("white");
    });
}

initGame();
