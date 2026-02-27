import pygame
import chess
import sys
import threading
import queue
import time
import math
import logging

# Configure logging to console
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Import Backend Logic directly
from backend.alphabeta_wrapper import alphabeta_cpu_move
from backend.greedy_ai import evaluate_board

# Initialize Pygame
pygame.init()

# ==============================
# CONFIGURATION & THEME
# ==============================

WIDTH, HEIGHT = 1000, 700  # Wider for side panel
BOARD_SIZE = 600
SQUARE_SIZE = BOARD_SIZE // 8
SIDEBAR_WIDTH = WIDTH - BOARD_SIZE
SIDEBAR_X = BOARD_SIZE
FPS = 60

# Colors (Modern Dark Theme)
BG_GRADIENT_TOP = (44, 30, 74)     # Deep Purple
BG_GRADIENT_BOTTOM = (26, 26, 46)  # Dark Blue
PANEL_BG = (30, 30, 47, 200)       # Semi-transparent dark
PANEL_BORDER = (60, 60, 80)
TEXT_COLOR = (230, 230, 230)
ACCENT_BLUE = (76, 201, 240)       # Bright Cyan/Blue for buttons
ACCENT_HOVER = (67, 97, 238)       # Darker Blue on hover
BUTTON_TEXT = (255, 255, 255)

# Board Colors (Classic Green/Cream)
BOARD_LIGHT = (238, 238, 210)      # Cream
BOARD_DARK = (118, 150, 86)        # Green
HIGHLIGHT = (186, 202, 68, 160)    # Yellow-Green Highlight
MOVE_HINT = (20, 85, 30, 100)      # Dark dot for hints

# Load Assets
ASSETS_DIR = "assets"
PIECE_IMAGES = {}

def load_images():
    pieces = ["bp", "bn", "bb", "br", "bq", "bk", "wp", "wn", "wb", "wr", "wq", "wk"]
    for p in pieces:
        path = f"{ASSETS_DIR}/{p}.png"
        try:
            img = pygame.image.load(path)
            # Smooth scaling
            PIECE_IMAGES[p] = pygame.transform.smoothscale(img, (SQUARE_SIZE, SQUARE_SIZE))
        except Exception as e:
            logging.error(f"Error loading {p}: {e}")

def get_piece_key(piece):
    if not piece: return None
    color = 'w' if piece.color == chess.WHITE else 'b'
    role_map = {chess.PAWN: 'p', chess.KNIGHT: 'n', chess.BISHOP: 'b', chess.ROOK: 'r', chess.QUEEN: 'q', chess.KING: 'k'}
    return color + role_map[piece.piece_type]

# ==============================
# UI HELPERS
# ==============================

def draw_gradient(surface, color_top, color_bottom):
    """Fills surface with specific vertical gradient."""
    # Create distinct surfaces for top and bottom colors
    top = pygame.Surface((WIDTH, HEIGHT))
    # Fill manually isn't gradient. Let's interpolate lines for smoothness.
    # Optimization: Create a small surface 1xHeight, fill it, scale it up.
    gradient = pygame.Surface((1, HEIGHT))
    for y in range(HEIGHT):
        r = color_top[0] + (color_bottom[0] - color_top[0]) * y / HEIGHT
        g = color_top[1] + (color_bottom[1] - color_top[1]) * y / HEIGHT
        b = color_top[2] + (color_bottom[2] - color_top[2]) * y / HEIGHT
        pygame.draw.line(gradient, (int(r), int(g), int(b)), (0, y), (0, y))
    surface.blit(pygame.transform.scale(gradient, (WIDTH, HEIGHT)), (0, 0))

def draw_rounded_rect(surface, color, rect, radius=15, border_color=None, border_width=0):
    """Draws a rounded rectangle."""
    rect = pygame.Rect(rect)
    color = pygame.Color(*color)
    alpha = color.a if len(color) == 4 else 255
    
    # Check if alpha implies transparency needed
    target_surf = surface
    if alpha < 255:
        target_surf = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        draw_rect = pygame.Rect(0, 0, rect.width, rect.height)
    else:
        draw_rect = rect

    pygame.draw.rect(target_surf, color, draw_rect, border_radius=radius)
    
    if border_color and border_width > 0:
        pygame.draw.rect(target_surf, border_color, draw_rect, width=border_width, border_radius=radius)

    if alpha < 255:
        surface.blit(target_surf, rect.topleft)

class Button:
    def __init__(self, x, y, w, h, text, callback, color=ACCENT_BLUE, hover_color=ACCENT_HOVER):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.callback = callback
        self.color = color
        self.hover_color = hover_color
        self.is_hovered = False
        self.font = pygame.font.SysFont("Segoe UI", 20, bold=True)

    def draw(self, surface):
        current_color = self.hover_color if self.is_hovered else self.color
        draw_rounded_rect(surface, current_color, self.rect, radius=10)
        
        # Text
        text_surf = self.font.render(self.text, True, BUTTON_TEXT)
        text_rect = text_surf.get_rect(center=self.rect.center)
        surface.blit(text_surf, text_rect)

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.is_hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.is_hovered:
                self.callback()

# ==============================
# MAIN GUI CLASS
# ==============================

class ChessGUI:
    def __init__(self):
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Chess AI - Hasini Edition")
        self.clock = pygame.time.Clock()
        self.board = chess.Board()
        load_images()
        
        # State
        self.selected_square = None
        self.legal_moves = []
        self.cpu_thinking = False
        self.game_over = False
        self.result_text = ""
        self.cpu_thread = None
        self.move_queue = queue.Queue()
        self.last_move_uci = None
        
        # Animation State
        self.animation = None  # { 'start': (r, c), 'end': (r, c), 'piece_key': key, 'start_time': t, 'duration': 0.25 }
        
        # UI Elements
        self.new_game_btn = Button(
            SIDEBAR_X + 40, HEIGHT - 80, SIDEBAR_WIDTH - 80, 50, 
            "New Game", self.reset_game
        )

        # Pre-render Background Gradient
        self.bg_surf = pygame.Surface((WIDTH, HEIGHT))
        draw_gradient(self.bg_surf, BG_GRADIENT_TOP, BG_GRADIENT_BOTTOM)

        # Fonts
        self.title_font = pygame.font.SysFont("Segoe UI", 32, bold=True)
        self.status_font = pygame.font.SysFont("Segoe UI", 24)
        self.info_font = pygame.font.SysFont("Consolas", 16)

    def reset_game(self):
        self.board.reset()
        self.game_over = False
        self.result_text = ""
        self.cpu_thinking = False
        self.selected_square = None
        self.legal_moves = []
        self.last_move_uci = None
        self.animation = None
        logging.info("Game Reset")

    def animate_move(self, move):
        # Setup animation
        piece = self.board.piece_at(move.from_square)
        key = get_piece_key(piece)
        
        from_r, from_c = 7 - (move.from_square // 8), move.from_square % 8
        to_r, to_c = 7 - (move.to_square // 8), move.to_square % 8
        
        self.animation = {
            'start_coords': (from_c * SQUARE_SIZE, from_r * SQUARE_SIZE),
            'end_coords': (to_c * SQUARE_SIZE, to_r * SQUARE_SIZE),
            'piece_key': key,
            'start_time': time.time(),
            'duration': 0.25, # 250ms animation
            'move_obj': move  # Store actual move to commit later? Or commit visually now?
        }
        # Commit to board logic immediately so state is consistent
        self.board.push(move)
        
        if self.board.is_game_over():
            self.game_over = True
            self.result_text = self.board.result()

    def run_cpu_move(self):
        try:
            time.sleep(0.1) # Brief pause before thinking for visual pacing
            logging.info("CPU Thinking...")
            move = alphabeta_cpu_move(self.board.copy(), depth=3)
            self.move_queue.put(move if move else "NONE")
        except Exception as e:
            logging.error(f"CPU Crash: {e}", exc_info=True)
            self.move_queue.put("NONE")

    def make_player_move(self, move):
        self.last_move_uci = move.uci()
        self.animate_move(move)
        
        # Start CPU turn AFTER animation? No, start immediately, but queue result
        if not self.game_over:
            self.cpu_thinking = True
            self.cpu_thread = threading.Thread(target=self.run_cpu_move)
            self.cpu_thread.daemon = True
            self.cpu_thread.start()

    def update(self):
        # Handle Animation Progress
        # (Nothing to update state-wise, just checking if done)
        if self.animation:
            elapsed = time.time() - self.animation['start_time']
            if elapsed >= self.animation['duration']:
                self.animation = None  # Animation done

        # Handle CPU Move
        if not self.animation: # Only process CPU move when board is stable
            try:
                move = self.move_queue.get_nowait()
                if move == "NONE":
                    self.game_over = True
                    self.result_text = "CPU Resigned"
                elif move:
                    self.last_move_uci = move.uci()
                    self.animate_move(move)
                    self.cpu_thinking = False
            except queue.Empty:
                pass

    def draw_board(self, surf):
        # Draw board Base
        for r in range(8):
            for c in range(8):
                color = BOARD_LIGHT if (r + c) % 2 == 0 else BOARD_DARK
                pygame.draw.rect(surf, color, (c * SQUARE_SIZE, r * SQUARE_SIZE, SQUARE_SIZE, SQUARE_SIZE))
        
        # Highlights
        if self.last_move_uci: # Highlight last move
            # Simple parsing: uci string "e2e4"
            try:
                # Need square indices from UCI
                 # Parse manually since board state changed
                # Actually, easier: highlight from/to of last move if we parsed logic
                # For now simplify: Highlight selected square
                pass
            except: pass

        if self.selected_square is not None:
            r, c = 7 - (self.selected_square // 8), self.selected_square % 8
            s = pygame.Surface((SQUARE_SIZE, SQUARE_SIZE), pygame.SRCALPHA)
            s.fill(HIGHLIGHT)
            surf.blit(s, (c * SQUARE_SIZE, r * SQUARE_SIZE))

        # Legal Moves Hints
        for move in self.legal_moves:
            sq = move.to_square
            r, c = 7 - (sq // 8), sq % 8
            # Draw a subtle circle
            center = (c * SQUARE_SIZE + SQUARE_SIZE//2, r * SQUARE_SIZE + SQUARE_SIZE//2)
            
            # Check if capture
            if self.board.piece_at(sq):
                # Ring for capture
                pygame.draw.circle(surf, MOVE_HINT, center, SQUARE_SIZE // 2.5, 5)
            else:
                # Dot for move
                pygame.draw.circle(surf, MOVE_HINT, center, SQUARE_SIZE // 6)

        # Draw Pieces
        # IMPORTANT: If animating, SKIp the piece at destination square (it's flying)
        # Wait, self.board HAS the piece at destination already (we pushed it).
        # So we must Identify the destination square of the Animation and NOT draw it there.
        skip_sq = None
        anim_piece_key = None
        anim_pos = None

        if self.animation:
            # Calculate current position
            t = (time.time() - self.animation['start_time']) / self.animation['duration']
            t = min(max(t, 0), 1)
            # Ease out quint (smoother stop) -> 1 - pow(1 - x, 5)
            # or simple smoothstep: t * t * (3 - 2 * t)
            t = t * t * (3 - 2 * t)
            
            start = self.animation['start_coords']
            end = self.animation['end_coords']
            curr_x = start[0] + (end[0] - start[0]) * t
            curr_y = start[1] + (end[1] - start[1]) * t
            
            anim_pos = (curr_x, curr_y)
            anim_piece_key = self.animation['piece_key']
            
            # The piece IS at the destination index in self.board
            # So we find square index from end_coords?
            # end_coords = (c*SQ, r*SQ). 
            # r = end[1]/SQ.
            ar = int(end[1] // SQUARE_SIZE)
            ac = int(end[0] // SQUARE_SIZE)
            skip_sq = (7 - ar) * 8 + ac

        for sq in chess.SQUARES:
            # Skip drawing if this is the destination of the flying piece
            if sq == skip_sq:
                continue

            piece = self.board.piece_at(sq)
            if piece:
                key = get_piece_key(piece)
                if key in PIECE_IMAGES:
                    r, c = 7 - (sq // 8), sq % 8
                    surf.blit(PIECE_IMAGES[key], (c * SQUARE_SIZE + (SQUARE_SIZE-PIECE_IMAGES[key].get_width())//2, 
                                                 r * SQUARE_SIZE + (SQUARE_SIZE-PIECE_IMAGES[key].get_height())//2))

        # Draw Flying Piece on top
        if anim_pos and anim_piece_key:
            img = PIECE_IMAGES[anim_piece_key]
            # Add subtle shadow for depth
            shadow = img.copy()
            shadow.fill((0, 0, 0, 50), special_flags=pygame.BLEND_RGBA_MULT)
            surf.blit(shadow, (anim_pos[0]+5, anim_pos[1]+5))
            surf.blit(img, anim_pos)

    def draw_sidebar(self, surf):
        # Background handled by main loop gradient
        
        x = SIDEBAR_X + 20
        y = 20
        w = SIDEBAR_WIDTH - 40
        
        # Title
        title = self.title_font.render("Chess AI", True, (255, 255, 255))
        surf.blit(title, (x + (w - title.get_width())//2, y))
        
        y += 60
        
        # Game Status Panel
        panel_h = 200
        draw_rounded_rect(surf, PANEL_BG, (x, y, w, panel_h), radius=15, border_color=PANEL_BORDER, border_width=1)
        
        # Status Text
        status_text = "Your Turn"
        status_color = ACCENT_BLUE
        if self.game_over:
            status_text = "Game Over"
            status_color = (255, 100, 100)
        elif self.cpu_thinking:
            status_text = "CPU Thinking..."
            status_color = (255, 200, 100)
            
        lbl = self.status_font.render("Game Status", True, ACCENT_BLUE)
        surf.blit(lbl, (x + 20, y + 20))
        
        # Active Status Pill
        pill_rect = pygame.Rect(x + 20, y + 60, w - 40, 40)
        draw_rounded_rect(surf, (50, 50, 70), pill_rect, radius=10)
        stat = self.status_font.render(status_text, True, (255, 255, 255))
        surf.blit(stat, (pill_rect.centerx - stat.get_width()//2, pill_rect.centery - stat.get_height()//2))
        
        # Eval Score
        score = evaluate_board(self.board)
        score_lbl = self.info_font.render("Evaluation Score", True, (150, 150, 170))
        surf.blit(score_lbl, (x + 20, y + 120))
        
        val_text = f"{score:.2f}"
        val = self.title_font.render(val_text, True, (255, 255, 255))
        surf.blit(val, (x + 20, y + 140))
        
        # Advantage Bar (Visual flair)
        bar_w = w - 40
        bar_x = x + 20
        bar_y = y + 180
        pygame.draw.rect(surf, (50, 50, 50), (bar_x, bar_y, bar_w, 6), border_radius=3)
        # Map score -10 to 10 -> 0 to 1
        adv = max(-10, min(10, score))
        norm = (adv + 10) / 20 # 0.0 to 1.0
        # Center is 0.5
        fill_w = max(0, min(bar_w, int(norm * bar_w)))
        # Wait, if positive (Black/CPU advantage), bar fills from left? No usually center.
        # Simple bar: White (left) vs Black (right).
        # Eval + is Black.
        # Let's do simple: Full width bar representing balance?
        # Just use simple progress bar logic for now.
        pygame.draw.rect(surf, ACCENT_BLUE, (bar_x, bar_y, fill_w, 6), border_radius=3)

        y += panel_h + 20
        
        # Last Move Panel
        draw_rounded_rect(surf, PANEL_BG, (x, y, w, 100), radius=15, border_color=PANEL_BORDER, border_width=1)
        lbl = self.status_font.render("Last Move", True, ACCENT_BLUE)
        surf.blit(lbl, (x + 20, y + 20))
        
        move_txt = self.last_move_uci if self.last_move_uci else "None"
        m = self.status_font.render(move_txt, True, (200, 200, 200))
        surf.blit(m, (x + 20, y + 55))

        # Draw Buttons
        self.new_game_btn.draw(surf)

        # Result Overlay (if game over)
        if self.game_over:
             res_surf = self.title_font.render(self.result_text, True, (255, 255, 100))
             # Draw centered in sidebar
             res_rect = res_surf.get_rect(center=(SIDEBAR_X + SIDEBAR_WIDTH//2, HEIGHT - 150))
             surf.blit(res_surf, res_rect)

    def handle_click(self, pos):
        if self.cpu_thinking: return

        # Check UI Buttons
        if self.new_game_btn.rect.collidepoint(pos):
            # Handled by button event loop, but just in case
            return

        x, y = pos
        if x > BOARD_SIZE: return
        
        c = x // SQUARE_SIZE
        r = y // SQUARE_SIZE
        sq = (7 - r) * 8 + c
        
        if self.selected_square is None:
            piece = self.board.piece_at(sq)
            if piece and piece.color == chess.WHITE:
                self.selected_square = sq
                self.legal_moves = [m for m in self.board.legal_moves if m.from_square == sq]
        else:
            move = None
            for m in self.legal_moves:
                if m.to_square == sq:
                    move = m
                    break
            
            if move:
                self.make_player_move(move)
                self.selected_square = None
                self.legal_moves = []
            else:
                piece = self.board.piece_at(sq)
                if piece and piece.color == chess.WHITE:
                    self.selected_square = sq
                    self.legal_moves = [m for m in self.board.legal_moves if m.from_square == sq]
                else:
                    self.selected_square = None
                    self.legal_moves = []

    def run(self):
        running = True
        while running:
            # Event Loop
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    self.new_game_btn.handle_event(event) # Handle button click
                    self.handle_click(event.pos)          # Handle board click
                elif event.type == pygame.MOUSEMOTION:
                    self.new_game_btn.handle_event(event)

            self.update()
            
            # Drawing
            self.screen.blit(self.bg_surf, (0, 0))
            self.draw_board(self.screen)
            self.draw_sidebar(self.screen)
            
            # Glow effect (optional) - Add a border around board
            glow_rect = pygame.Rect(0, 0, BOARD_SIZE, BOARD_SIZE)
            pygame.draw.rect(self.screen, (100, 100, 255), glow_rect, width=3)
            
            pygame.display.flip()
            self.clock.tick(FPS)
            
        pygame.quit()
        sys.exit()

if __name__ == "__main__":
    gui = ChessGUI()
    gui.run()
