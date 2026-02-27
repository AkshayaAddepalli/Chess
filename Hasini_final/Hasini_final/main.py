import chess
from backend.alphabeta_wrapper import alphabeta_cpu_move
from backend.minimax_wrapper import minimax_cpu_move
from backend.greedy_ai import greedy_cpu_move

def play_game(cpu_type="alphabeta", depth=3):
    board = chess.Board()
    print(f"\nCPU Strategy: {cpu_type.upper()}")
    print(board)

    while not board.is_game_over():
        # USER
        move = input("\nYour move (e2e4): ")
        try:
            board.push_uci(move)
        except:
            print("Illegal move")
            continue

        if board.is_game_over():
            break

        # CPU
        if cpu_type == "greedy":
            cpu_move = greedy_cpu_move(board)
        elif cpu_type == "minimax":
            cpu_move = minimax_cpu_move(board, depth)
        else:  # alphabeta
            cpu_move = alphabeta_cpu_move(board, depth)

        board.push(cpu_move)
        print(f"\nCPU move ({cpu_type}): {cpu_move}")
        print(board)

    print("\nGame Over:", board.result())


if __name__ == "__main__":
    print("""
Choose CPU:
1. Greedy
2. Minimax
3. Alpha-Beta
""")

    choice = input("Enter choice: ").strip()

    if choice == "1":
        play_game("greedy")
    elif choice == "2":
        play_game("minimax", depth=2)
    else:
        play_game("alphabeta", depth=3)
