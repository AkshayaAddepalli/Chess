# Chess AI Web Application

## Overview
This project is a chess game application featuring a Flask-based backend and a JavaScript frontend. It allows users to play chess against an AI with adjustable difficulty and strategies.

## Current State of the Game

### Tech Stack
- **Backend:** Python, Flask, `python-chess` library
- **Frontend:** HTML5, CSS3, JavaScript (Vanilla)
- **Communication:** REST API (JSON)

### Features
1.  **Play vs CPU:**
    -   Users can play as White against a CPU opponent (Black).
    -   Interactive Drag-and-Drop Chess Board (Frontend).
    -   Command Line Interface (CLI) mode available via `main.py`.

2.  **AI Strategies:**
    The game currently implements three distinct AI algorithms:
    -   **Greedy AI:** Evaluates moves based on immediate material gain (captures, checks) without looking ahead.
    -   **Minimax:** A recursive algorithm that looks ahead a fixed number of turns (depth) to minimize the possible loss for a worst-case scenario.
    -   **Alpha-Beta Pruning:** An optimized version of Minimax that prunes (ignores) branches of the search tree that don't influence the final decision, allowing for deeper searches in less time.

3.  **Game Mechanics:**
    -   Legal move validation using `python-chess`.
    -   Detection of Check, Checkmate, and Stalemate.
    -   Board moves and state are synchronized between frontend and backend.

### Project Structure
```
Hasini_final/
├── backend/
│   ├── app.py              # Flask server and API endpoints
│   ├── greedy_ai.py        # Heuristics and Greedy logic
│   ├── minimax_wrapper.py  # Minimax algorithm implementation
│   ├── alphabeta_wrapper.py# Alpha-Beta Pruning implementation
│   └── evaluation.py       # Board evaluation function
├── frontend/
│   ├── index.html          # Game UI
│   ├── script.js           # Frontend logic and API calls
│   └── style.css           # Styling
├── main.py                 # CLI version of the game
└── README.md               # Project documentation
```

### How to Run
1.  **Install Dependencies:**
    ```bash
    pip install flask flask-cors chess
    ```
2.  **Run Web Version:**
    ```bash
    python backend/app.py
    ```
    Open `frontend/index.html` in your browser (or via a local server).
3.  **Run CLI Version:**
    ```bash
    python main.py
    ```

---

## Algorithms Used in This Engine

The game engine combines several classical AI algorithms to play chess effectively. Here is a detailed breakdown of each:

### 1. Backtracking Algorithms

**Why Backtracking?**
Chess is a sequential game where each decision branches into many future possibilities. To find the best move, the AI must explore these branches (simulate future moves) and then "backtrack" (undo moves) to try other paths.

#### A. Minimax Algorithm
-   **What it is:** A recursive backtracking algorithm that minimizes the maximum possible loss. It assumes the opponent plays optimally.
-   **Why used:** It provides the mathematical foundation for turn-based games.
-   **Time Complexity:** $O(b^d)$, where $b$ is the branching factor (avg ~35 moves) and $d$ is the search depth. This is exponential and very slow for deep searches.

#### B. Alpha-Beta Pruning (The Core Engine)
-   **What it is:** An optimization of Minimax that stops evaluating a move as soon as it finds a proof that the move is worse than a previously examined one.
-   **Why used:** It produces the exact same result as Minimax but much faster, allowing the AI to search deeper.
-   **Time Complexity:** In the best case (perfect move ordering), it is $O(b^{d/2})$. This effectively doubles the search depth compared to raw Minimax.

#### C. Quiescence Search
-   **What it is:** A specialized backtracking search that only explores "violent" moves (captures) at the end of the main search.
-   **Why used:** To solve the **Horizon Effect**. Without it, an AI might stop searching in the middle of a trade (e.g., Queen takes Pawn, but next turn Pawn takes Queen), thinking it won material when it actually lost.

### 2. Dynamic Programming (DP)

**Why DP?**
In chess, different sequences of moves can reach the exact same board position (Transposition). For example, `1. d4 Nf6 2. c4` leads to the same board as `1. c4 Nf6 2. d4`. Re-calculating these is a waste.

#### A. Transposition Tables (Memoization)
-   **What it is:** A global hash map that stores the result of previously evaluated board positions (score, best move, and depth).
-   **Why used:** To avoid redundant calculations. If the AI encounters a position it has seen before (even from a different move order), it simply retrieves the stored result.
-   **Impact:** Drastically reduces the effective search space, especially in endgames, speeding up the engine by 10x-100x depending on the position.

#### B. History Heuristic
-   **What it is:** A table that remembers which moves were successful (caused a "cut-off") in the past, regardless of the specific board position.
-   **Why used:** To improve **Move Ordering**. If moving a Knight to the center was good in one branch, it's likely good in another. Trying good moves first maximizes Alpha-Beta pruning efficiency.

### 3. Greedy Approach

#### Evaluation Function
-   **What it is:** A heuristic function that assigns a numerical score to a static board state based on material (Pawn=1, Queen=9), position (center control), and safety (King safety).
-   **Why used:** We cannot search to the end of the game (too many possibilities), so we need a way to estimate who is winning at any given point.
-   **Complexity:** $O(1)$ (Constant time per node).


---
