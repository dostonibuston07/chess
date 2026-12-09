import sys
import os
import pygame
import chess

pygame.init()

BOARD_SIZE = 640
CELL = BOARD_SIZE // 8
PANEL_W = 270
WIDTH = BOARD_SIZE + PANEL_W
HEIGHT = BOARD_SIZE
FPS = 60

LIGHT = (247, 205, 158)
DARK = (204, 139, 62)
BG = (35, 38, 43)
PANEL = (45, 49, 56)
TEXT = (242, 242, 242)
MUTED = (185, 190, 198)
SELECT = (30, 170, 125)
LAST = (232, 198, 75)
MOVE_DOT = (60, 60, 60, 100)
CHECK = (205, 65, 65)

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Шахматы")
clock = pygame.time.Clock()

font = pygame.font.SysFont("dejavusans", 25)
small = pygame.font.SysFont("dejavusans", 17)
piece_font = pygame.font.SysFont("dejavusans", 58)
title_font = pygame.font.SysFont("dejavusans", 32, bold=True)
button_font = pygame.font.SysFont("dejavusans", 19, bold=True)

# Готовые PNG-изображения фигур лежат в assets/pieces.
def load_piece_images():
    images = {}
    piece_names = {
        chess.PAWN: "pawn", chess.KNIGHT: "knight",
        chess.BISHOP: "bishop", chess.ROOK: "rook",
        chess.QUEEN: "queen", chess.KING: "king",
    }
    for color, color_name in ((chess.WHITE, "white"), (chess.BLACK, "black")):
        for piece_type, piece_name in piece_names.items():
            image_path = os.path.join(
                os.path.dirname(__file__), "assets", "pieces",
                f"{color_name}_{piece_name}.png"
            )
            image = pygame.image.load(image_path).convert_alpha()
            images[(piece_type, color)] = pygame.transform.smoothscale(
                image, (CELL - 8, CELL - 8)
            )
    return images


PIECE_IMAGES = load_piece_images()

board = chess.Board()
selected = None
legal_targets = []
move_history = []
flipped = False
promotion_pending = None
message = ""
message_until = 0


def board_to_screen(square):
    file_index = chess.square_file(square)
    rank_index = chess.square_rank(square)
    if flipped:
        col, row = 7 - file_index, rank_index
    else:
        col, row = file_index, 7 - rank_index
    return col * CELL, row * CELL


def screen_to_square(pos):
    x, y = pos
    if x >= BOARD_SIZE or y >= BOARD_SIZE:
        return None
    col, row = x // CELL, y // CELL
    if flipped:
        file_index, rank_index = 7 - col, row
    else:
        file_index, rank_index = col, 7 - row
    return chess.square(file_index, rank_index)


def show_message(text):
    global message, message_until
    message = text
    message_until = pygame.time.get_ticks() + 2200


def current_status():
    if board.is_checkmate():
        winner = "Белые" if board.turn == chess.BLACK else "Чёрные"
        return f"Мат! Победили: {winner}"
    if board.is_stalemate():
        return "Пат — ничья"
    if board.is_insufficient_material():
        return "Ничья: недостаточно фигур"
    if board.is_check():
        return ("Белые" if board.turn else "Чёрные") + " под шахом"
    return "Ход белых" if board.turn == chess.WHITE else "Ход чёрных"


def draw_board():
    screen.fill(BG)
    for row in range(8):
        for col in range(8):
            color = LIGHT if (row + col) % 2 == 0 else DARK
            rect = pygame.Rect(col * CELL, row * CELL, CELL, CELL)
            pygame.draw.rect(screen, color, rect)

    # Последний ход
    if board.move_stack:
        last = board.peek()
        for sq in (last.from_square, last.to_square):
            x, y = board_to_screen(sq)
            overlay = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
            overlay.fill((245, 220, 70, 85))
            screen.blit(overlay, (x, y))

    # Клетка выбранной фигуры и доступные ходы
    if selected is not None:
        x, y = board_to_screen(selected)
        pygame.draw.rect(screen, SELECT, (x, y, CELL, CELL), border_radius=5)
        for target in legal_targets:
            tx, ty = board_to_screen(target)
            center = (tx + CELL // 2, ty + CELL // 2)
            if board.piece_at(target):
                pygame.draw.circle(screen, (35, 35, 35), center, 27, 5)
            else:
                pygame.draw.circle(screen, (55, 55, 55), center, 9)

    # Король подсвечивается красным, если ему объявлен шах
    if board.is_check():
        king_sq = board.king(board.turn)
        if king_sq is not None:
            x, y = board_to_screen(king_sq)
            pygame.draw.rect(screen, (220, 55, 55), (x, y, CELL, CELL), 5)

    # Координаты
    for i in range(8):
        file_char = "abcdefgh"[i]
        rank_char = str(8 - i)
        if flipped:
            file_char = "hgfedcba"[i]
            rank_char = str(i + 1)
        file_surface = small.render(file_char, True, (75, 58, 39))
        rank_surface = small.render(rank_char, True, (75, 58, 39))
        screen.blit(file_surface, (i * CELL + CELL - 17, BOARD_SIZE - 20))
        screen.blit(rank_surface, (5, i * CELL + 4))

    # Фигуры: используем готовые векторные изображения Staunton,
    # а не символы системного шрифта (который может показывать квадраты).
    for square, piece in board.piece_map().items():
        x, y = board_to_screen(square)
        image = PIECE_IMAGES[(piece.piece_type, piece.color)]
        rect = image.get_rect(center=(x + CELL // 2, y + CELL // 2))
        screen.blit(image, rect)


def draw_button(rect, label, enabled=True):
    color = (75, 125, 105) if enabled else (75, 78, 84)
    pygame.draw.rect(screen, color, rect, border_radius=8)
    text = button_font.render(label, True, TEXT if enabled else MUTED)
    screen.blit(text, text.get_rect(center=rect.center))


def draw_panel():
    pygame.draw.rect(screen, PANEL, (BOARD_SIZE, 0, PANEL_W, HEIGHT))
    x = BOARD_SIZE + 22
    screen.blit(title_font.render("Шахматы", True, TEXT), (x, 25))
    pygame.draw.line(screen, (90, 95, 103), (x, 75), (WIDTH - 20, 75), 1)

    status = current_status()
    status_lines = [status]
    for line in status_lines:
        screen.blit(font.render(line, True, (255, 220, 135) if board.is_check() or board.is_game_over() else TEXT), (x, 96))

    turn = "Белые" if board.turn == chess.WHITE else "Чёрные"
    screen.blit(small.render(f"Сейчас ходят: {turn}", True, MUTED), (x, 135))

    new_rect = pygame.Rect(x, 180, 205, 42)
    undo_rect = pygame.Rect(x, 232, 205, 42)
    flip_rect = pygame.Rect(x, 284, 205, 42)
    draw_button(new_rect, "Новая партия")
    draw_button(undo_rect, "Отменить ход", bool(board.move_stack))
    draw_button(flip_rect, "Перевернуть доску")

    screen.blit(font.render("История ходов", True, TEXT), (x, 355))
    history = []
    for i in range(0, len(move_history), 2):
        white = move_history[i]
        black = move_history[i + 1] if i + 1 < len(move_history) else ""
        history.append(f"{i // 2 + 1}. {white}   {black}")
    visible = history[-8:]
    for idx, item in enumerate(visible):
        screen.blit(small.render(item, True, MUTED), (x, 395 + idx * 24))

    help_y = 600
    screen.blit(small.render("Как играть:", True, TEXT), (x, help_y))
    screen.blit(small.render("1. Выберите свою фигуру.", True, MUTED), (x, help_y + 25))
    screen.blit(small.render("2. Выберите клетку хода.", True, MUTED), (x, help_y + 47))
    screen.blit(small.render("Правила шахмат соблюдаются.", True, MUTED), (x, help_y + 75))

    if message and pygame.time.get_ticks() < message_until:
        msg = small.render(message, True, (255, 235, 170))
        screen.blit(msg, (x, 555))

    return new_rect, undo_rect, flip_rect


def start_new_game():
    global board, selected, legal_targets, move_history, promotion_pending
    board = chess.Board()
    selected = None
    legal_targets = []
    move_history = []
    promotion_pending = None


def undo_move():
    global selected, legal_targets, promotion_pending
    if board.move_stack:
        board.pop()
        if move_history:
            move_history.pop()
        selected = None
        legal_targets = []
        promotion_pending = None


def try_move(target):
    global selected, legal_targets, promotion_pending
    if selected is None:
        return
    piece = board.piece_at(selected)
    if piece and piece.piece_type == chess.PAWN and chess.square_rank(target) in (0, 7):
        promotion_pending = (selected, target)
        return
    move = chess.Move(selected, target)
    if move in board.legal_moves:
        move_history.append(board.san(move))
        board.push(move)
    else:
        show_message("Недопустимый ход")
    selected = None
    legal_targets = []


def draw_promotion():
    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 170))
    screen.blit(shade, (0, 0))
    panel = pygame.Rect(WIDTH // 2 - 190, HEIGHT // 2 - 75, 380, 150)
    pygame.draw.rect(screen, (55, 59, 67), panel, border_radius=12)
    label = font.render("Выберите фигуру для превращения", True, TEXT)
    screen.blit(label, label.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 42)))
    choices = [(chess.QUEEN, "Ферзь"), (chess.ROOK, "Ладья"),
               (chess.BISHOP, "Слон"), (chess.KNIGHT, "Конь")]
    for i, (piece_type, name) in enumerate(choices):
        r = pygame.Rect(WIDTH // 2 - 170 + i * 87, HEIGHT // 2 - 12, 78, 55)
        pygame.draw.rect(screen, (85, 130, 110), r, border_radius=7)
        txt = small.render(name, True, TEXT)
        screen.blit(txt, txt.get_rect(center=r.center))
    return panel


running = True
while running:
    clock.tick(FPS)
    draw_board()
    new_rect, undo_rect, flip_rect = draw_panel()

    if promotion_pending:
        draw_promotion()

    pygame.display.flip()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                promotion_pending = None
                selected = None
                legal_targets = []
            elif event.key == pygame.K_n:
                start_new_game()
            elif event.key == pygame.K_u:
                undo_move()
            elif event.key == pygame.K_f:
                flipped = not flipped

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos

            if promotion_pending:
                choices = [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT]
                for i, piece_type in enumerate(choices):
                    r = pygame.Rect(WIDTH // 2 - 170 + i * 87, HEIGHT // 2 - 12, 78, 55)
                    if r.collidepoint(pos):
                        from_sq, to_sq = promotion_pending
                        move = chess.Move(from_sq, to_sq, promotion=piece_type)
                        if move in board.legal_moves:
                            move_history.append(board.san(move))
                            board.push(move)
                        promotion_pending = None
                        selected = None
                        legal_targets = []
                        break
                continue

            if new_rect.collidepoint(pos):
                start_new_game()
                continue
            if undo_rect.collidepoint(pos):
                undo_move()
                continue
            if flip_rect.collidepoint(pos):
                flipped = not flipped
                continue

            square = screen_to_square(pos)
            if square is None or board.is_game_over():
                continue

            if selected is not None and square in legal_targets:
                try_move(square)
            else:
                piece = board.piece_at(square)
                if piece and piece.color == board.turn:
                    selected = square
                    legal_targets = [m.to_square for m in board.legal_moves if m.from_square == square]
                else:
                    selected = None
                    legal_targets = []

pygame.quit()
sys.exit()
