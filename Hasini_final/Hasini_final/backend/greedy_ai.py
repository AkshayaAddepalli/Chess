import chess

# ==============================
# CONSTANTS / HEURISTICS
# ==============================

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 1000
}

CHECKMATE_SCORE = 10000
CAPTURE_BONUS = 2.0
CHECK_BONUS = 1.5
IN_CHECK_PENALTY = 2.0
KING_EXPOSED_PENALTY = 1.0
HANGING_PENALTY = 1.5
RISK_PENALTY_FACTOR = 0.5
CENTER_BONUS = 0.5
PROMOTION_BONUS = 3.0

CENTER_SQUARES = {chess.D4, chess.E4, chess.D5, chess.E5}


# ==============================
# HELPER FUNCTIONS
# ==============================

def is_piece_attacked(board: chess.Board, square: chess.Square, color: chess.Color) -> bool:
    enemy = chess.WHITE if color == chess.BLACK else chess.BLACK
    return board.is_attacked_by(enemy, square)


def is_hanging_piece(board: chess.Board, move: chess.Move) -> bool:
    temp = board.copy()
    temp.push(move)
    piece = temp.piece_at(move.to_square)
    if piece:
        enemy = chess.WHITE if piece.color == chess.BLACK else chess.BLACK
        return temp.is_attacked_by(enemy, move.to_square)
    return False


def pawn_near_promotion(board: chess.Board, square: chess.Square, color: chess.Color) -> bool:
    piece = board.piece_at(square)
    if piece and piece.piece_type == chess.PAWN:
        rank = chess.square_rank(square)
        if color == chess.WHITE and rank >= 6:
            return True
        if color == chess.BLACK and rank <= 1:
            return True
    return False


# ==============================
# BOARD EVALUATION FUNCTION
# ==============================

def evaluate_board(board: chess.Board) -> float:
    """
    Positive score  → Black (CPU) is better
    Negative score  → White (User) is better
    """

    # Immediate checkmate detection
    if board.is_checkmate():
        return CHECKMATE_SCORE if board.turn == chess.WHITE else -CHECKMATE_SCORE

    score = 0.0

    # 1️⃣ Material evaluation
    for piece_type, value in PIECE_VALUES.items():
        score += len(board.pieces(piece_type, chess.BLACK)) * value
        score -= len(board.pieces(piece_type, chess.WHITE)) * value

    # 2️⃣ Check bonus / penalty
    if board.is_check():
        if board.turn == chess.WHITE:
            score += CHECK_BONUS
        else:
            score -= IN_CHECK_PENALTY

    # 3️⃣ King safety
    black_king = board.king(chess.BLACK)
    white_king = board.king(chess.WHITE)

    if black_king and is_piece_attacked(board, black_king, chess.BLACK):
        score -= KING_EXPOSED_PENALTY

    if white_king and is_piece_attacked(board, white_king, chess.WHITE):
        score += KING_EXPOSED_PENALTY

    # 4️⃣ Center control
    for sq in CENTER_SQUARES:
        piece = board.piece_at(sq)
        if piece:
            score += CENTER_BONUS if piece.color == chess.BLACK else -CENTER_BONUS

    # 5️⃣ Pawn promotion awareness
    for sq in chess.SQUARES:
        piece = board.piece_at(sq)
        if piece and pawn_near_promotion(board, sq, piece.color):
            score += PROMOTION_BONUS if piece.color == chess.BLACK else -PROMOTION_BONUS

    

    return score


# ==============================
# GREEDY MOVE SELECTION
# ==============================

def greedy_cpu_move(board: chess.Board) -> chess.Move:
    """
    Greedy algorithm:
    - Evaluate all legal moves
    - Choose the move with best immediate score
    """

    best_score = float("-inf")
    best_move: chess.Move | None = None

    # 6️⃣ Move ordering: Captures → Checks → Others
    moves = list(board.legal_moves)
    moves.sort(
        key=lambda m: (
            board.is_capture(m),
            board.gives_check(m)
        ),
        reverse=True
    )

    for move in moves:
        temp = board.copy()
        temp.push(move)

        score = evaluate_board(temp)

        # 7️⃣ Capture bonus
        if board.is_capture(move):
            captured = board.piece_at(move.to_square)
            if captured:
                score += PIECE_VALUES[captured.piece_type] * CAPTURE_BONUS

        # 8️⃣ Hanging piece penalty
        if is_hanging_piece(board, move):
            moved_piece = board.piece_at(move.from_square)
            if moved_piece:
                score -= PIECE_VALUES[moved_piece.piece_type] * HANGING_PENALTY

        # 9️⃣ Risk / exposure penalty
        moved_piece = temp.piece_at(move.to_square)
        if moved_piece and is_piece_attacked(temp, move.to_square, moved_piece.color):
            score -= PIECE_VALUES[moved_piece.piece_type] * RISK_PENALTY_FACTOR

        # 🔟 Immediate checkmate priority
        if temp.is_checkmate():
            print("CPU found checkmate move:", move.uci())
            return move

        if score > best_score:
            best_score = score
            best_move = move

    # Safety fallback
    if best_move:
        return best_move
    
    # If no best move found (e.g., empty moves list or all moves skipped), try first legal move
    try:
        return next(iter(board.legal_moves))
    except StopIteration:
        return None

def ordered_moves(board: chess.Board):
    moves = list(board.legal_moves)
    moves.sort(
        key=lambda m: (
            board.is_capture(m),
            board.gives_check(m)
        ),
        reverse=True
    )
    return moves

