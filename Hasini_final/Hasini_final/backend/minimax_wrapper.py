import chess
from backend.greedy_ai import evaluate_board, greedy_cpu_move, ordered_moves

def minimax(board: chess.Board, depth: int, maximizing: bool) -> float:
    # BASE CASE → delegate to greedy evaluation
    if depth == 0 or board.is_game_over():
        return evaluate_board(board)

    if maximizing:  # CPU (Black)
        best = float("-inf")
        for move in board.legal_moves:
            board.push(move)
            val = minimax(board, depth - 1, False)
            board.pop()
            best = max(best, val)
        return best
    else:  # Player (White)
        best = float("inf")
        for move in board.legal_moves:
            board.push(move)
            val = minimax(board, depth - 1, True)
            board.pop()
            best = min(best, val)
        return best


def minimax_cpu_move(board: chess.Board, depth: int = 2) -> chess.Move:
    best_score = float("-inf")
    best_move = None

    for move in board.legal_moves:
        board.push(move)
        score = minimax(board, depth - 1, False)
        board.pop()

        if score > best_score:
            best_score = score
            best_move = move

    # Fallback → greedy
    return best_move if best_move else greedy_cpu_move(board)
