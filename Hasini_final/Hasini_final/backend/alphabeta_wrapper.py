import chess
import time
import traceback
from backend.greedy_ai import evaluate_board, greedy_cpu_move

_search_deadline = None

def set_search_deadline(seconds):
    global _search_deadline
    if seconds is None:
        _search_deadline = None
    else:
        _search_deadline = time.time() + seconds

# ==============================
# DYNAMIC PROGRAMMING: TRANSPOSITION TABLE
# ==============================
class TranspositionTable:
    def __init__(self, max_size=100000):
        self.table = {}
        self.max_size = max_size

    def store(self, board_fen, depth, score, flag, best_move):
        if len(self.table) >= self.max_size:
            # Remove a random entry (or oldest) – simple: clear half
            # In Python, clearing half like this is efficient enough
            items = list(self.table.items())
            self.table = dict(items[len(items)//2:])
            
        self.table[board_fen] = {
            "depth": depth,
            "score": score,
            "flag": flag,  # 'exact', 'lowerbound', 'upperbound'
            "best_move": best_move
        }

    def lookup(self, board_fen, depth, alpha, beta):
        entry = self.table.get(board_fen)
        if entry and entry["depth"] >= depth:
            if entry["flag"] == "exact":
                return entry["score"], entry["best_move"]
            elif entry["flag"] == "lowerbound" and entry["score"] >= beta:
                return entry["score"], entry["best_move"]
            elif entry["flag"] == "upperbound" and entry["score"] <= alpha:
                return entry["score"], entry["best_move"]

        
        # Return best move if available (even if depth is insufficient) for ordering
        return None, entry["best_move"] if entry else None

tt = TranspositionTable()


# ==============================
# DYNAMIC PROGRAMMING: HISTORY HEURISTIC
# ==============================
class HistoryHeuristic:
    def __init__(self):
        # 64x64 table for [from_square][to_square]
        self.table = [[0 for _ in range(64)] for _ in range(64)]

    def record(self, move, depth):
        # Higher depth = more significant cut-off
        self.table[move.from_square][move.to_square] += depth * depth

    def get_score(self, move):
        return self.table[move.from_square][move.to_square]

history = HistoryHeuristic()


# ==============================
# BACKTRACKING: QUIESCENCE SEARCH
# ==============================
def quiescence(board, alpha, beta, maximizing, qs_depth=0, max_qs_depth=2):
    """
    BACKTRACKING: Quiescence Search
    Extends search at leaf nodes by only exploring capture moves.
    Prevents the 'Horizon Effect' where AI stops mid-exchange.
    Uses backtracking: push move -> recurse -> pop move (undo).
    Limited to max_qs_depth plies to prevent hanging in complex positions.
    """
    # Safety: stop if game is over or depth limit reached
    if board.is_game_over() or qs_depth >= max_qs_depth:
        return evaluate_board(board)

    # Pathological loop safety check
    if len([m for m in board.legal_moves if board.is_capture(m)]) > 20:
        return evaluate_board(board)

    stand_pat = evaluate_board(board)

    if maximizing:
        if stand_pat >= beta:
            return beta          # Beta cutoff
        if stand_pat > alpha:
            alpha = stand_pat    # Raise alpha floor
    else:
        if stand_pat <= alpha:
            return alpha         # Alpha cutoff
        if stand_pat < beta:
            beta = stand_pat     # Lower beta ceiling

    # Only search capture moves (tactical stability)
    capture_moves = sorted(
        [m for m in board.legal_moves if board.is_capture(m)],
        key=lambda m: history.get_score(m),
        reverse=True
    )

    for move in capture_moves:
        # BACKTRACK: push
        board.push(move)

        # Recurse with flipped perspective
        if maximizing:
            score = quiescence(board, alpha, beta, False, qs_depth + 1, max_qs_depth)
        else:
            score = quiescence(board, alpha, beta, True, qs_depth + 1, max_qs_depth)

        # BACKTRACK: pop (undo the move)
        board.pop()

        # Update bounds
        if maximizing:
            if score >= beta:
                return beta
            if score > alpha:
                alpha = score
        else:
            if score <= alpha:
                return alpha
            if score < beta:
                beta = score

    return alpha if maximizing else beta


def ordered_moves(board, best_move_hint=None):
    """
    Order moves to improve pruning:
    1. Hash move (best move from previous search)
    2. Captures (winning captures first)
    3. Killer moves (history heuristic)
    4. Others
    """
    moves = list(board.legal_moves)
    
    def score_move(move):
        score = 0
        if move == best_move_hint:
            score += 100000
        
        if board.is_capture(move):
            # MVV-LVA simplified: capture is generally good
            score += 10000 
            if board.is_en_passant(move): score += 100
            
        if board.gives_check(move):
            score += 5000
            
        score += history.get_score(move)
        return score

    moves.sort(key=score_move, reverse=True)
    return moves


# ==============================
# MAIN ALGORITHM
# ==============================

def alphabeta(board, depth, alpha, beta, maximizing):
     # 1. Transposition Table Lookup
    if _search_deadline and time.time() > _search_deadline:
        return evaluate_board(board)

    tt_score, tt_move = tt.lookup(board.board_fen(), depth, alpha, beta)
    if tt_score is not None:
        return tt_score

    # 2. Base Case
    # 2. Base Case
    if board.is_game_over():
        return evaluate_board(board)

    if depth == 0:
        return evaluate_board(board)   # disable deep quiescence for stability

    best_move = None
    original_alpha = alpha

    # 3. Recursive Search
    moves = ordered_moves(board, best_move_hint=tt_move)
    
    if maximizing:
        value = float("-inf")
        for move in moves:
            board.push(move)
            score = alphabeta(board, depth-1, alpha, beta, False)
            board.pop()
            
            if score > value:
                value = score
                best_move = move
            
            alpha = max(alpha, value)
            if alpha >= beta:
                # History Heuristic Update
                history.record(move, depth)
                break 

            if _search_deadline and time.time() > _search_deadline:
                return alpha 
    else:
        value = float("inf")
        for move in moves:
            board.push(move)
            score = alphabeta(board, depth-1, alpha, beta, True)
            board.pop()
            
            if score < value:
                value = score
                best_move = move
                
            beta = min(beta, value)
            if beta <= alpha:
                # History Heuristic Update
                history.record(move, depth)
                break
            
            if _search_deadline and time.time() > _search_deadline:
                return beta

    # 4. Store in Transposition Table
    flag = "exact"
    if value <= original_alpha:
        flag = "upperbound"
    elif value >= beta:
        flag = "lowerbound"
    
    tt.store(board.board_fen(), depth, value, flag, best_move)

    return value


import logging

def alphabeta_cpu_move(board: chess.Board, depth: int = 3) -> chess.Move:
    logging.info(f"alphabeta_cpu_move called. FEN: {board.fen()}")
    logging.debug(f"Turn: {'BLACK' if board.turn else 'WHITE'}, depth: {depth}")
    
    # Safety cap
    if depth > 8:
        depth = 8
        logging.warning("Depth capped to 8")

    # Check game over
    if board.is_game_over():
        logging.info("Game is over, returning None")
        return None

    set_search_deadline(5)  # 5 second limit

    maximizing_player = (board.turn == chess.BLACK)
    logging.debug(f"maximizing_player = {maximizing_player}")
    
    best_score = float("-inf") if maximizing_player else float("inf")
    best_move = None
    
    alpha = float("-inf")
    beta = float("inf")
    
    try:
        # Check TT for root hint
        _, tt_move = tt.lookup(board.board_fen(), depth, alpha, beta)
        moves = ordered_moves(board, best_move_hint=tt_move)

        logging.debug(f"Moves to evaluate: {len(moves)}")

        # If no legal moves, return None
        if not moves:
            logging.info("No legal moves found in alphabeta_cpu_move")
            return None

        for move in moves:
            board.push(move)
            try:
                # Recurse: next level is opponent's turn, so flip maximizing flag
                score = alphabeta(board, depth - 1, alpha, beta, not maximizing_player)
            except Exception as inner_e:
                logging.error(f"Error evaluating move {move}: {inner_e}", exc_info=True)
                score = 0 # Safety score
            finally:
                board.pop()

            # Debug print removed for speed

            if maximizing_player:
                if score > best_score:
                    best_score = score
                    best_move = move
                alpha = max(alpha, best_score)
            else:
                if score < best_score:
                    best_score = score
                    best_move = move
                beta = min(beta, best_score)
    except Exception as e:
        logging.error(f"Exception in alphabeta_cpu_move: {e}", exc_info=True)
        traceback.print_exc()
        logging.warning("Falling back to greedy")
        return greedy_cpu_move(board)

    set_search_deadline(None)
    
    logging.info(f"Selected move: {best_move} with score {best_score}")
    if best_move is None:
        logging.warning("No best move found, falling back to greedy")

    return best_move if best_move else greedy_cpu_move(board)
