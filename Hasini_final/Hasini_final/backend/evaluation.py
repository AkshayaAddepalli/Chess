import chess

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 1000
}

CENTER_SQUARES = {chess.D4, chess.E4, chess.D5, chess.E5}

def evaluate_board(board: chess.Board) -> float:
    if board.is_checkmate():
        return 10000 if board.turn == chess.WHITE else -10000

    score = 0.0

    for piece, value in PIECE_VALUES.items():
        score += len(board.pieces(piece, chess.BLACK)) * value
        score -= len(board.pieces(piece, chess.WHITE)) * value

    for sq in CENTER_SQUARES:
        piece = board.piece_at(sq)
        if piece:
            score += 0.5 if piece.color == chess.BLACK else -0.5

    return score
