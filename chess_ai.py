import tkinter as tk
from tkinter import messagebox
import json
import os
import time
import random
import math
import chess
import chess.pgn
import threading
import zipfile
import io
import sys

# Single source of truth: points directly to your main folder for memory and weights
BASE_DIR = r"C:\Users\dwell\Desktop\Chess bot v2"
PACK_DIR = os.path.join(BASE_DIR, "lichess-bot", "chess.com-boards-and-pieces-2.x")
MEMORY_FILE = os.path.join(BASE_DIR, "ai_memory.json")
NN_FILE = os.path.join(BASE_DIR, "neural_weights.json")
IMPORTED_ZIPS_FILE = os.path.join(BASE_DIR, "imported_zips.json")

def load_imported_zips():
    if os.path.exists(IMPORTED_ZIPS_FILE):
        try:
            with open(IMPORTED_ZIPS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
        except Exception:
            pass
    return []

def save_imported_zips(imported_zips):
    try:
        with open(IMPORTED_ZIPS_FILE, "w", encoding="utf-8") as f:
            json.dump(imported_zips, f)
    except Exception as e:
        print(f"[Import Save Error] {e}")

def load_memory():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    if "positions" not in data:
                        data = {"positions": data, "moves": {}}
                    if "moves" not in data:
                        data["moves"] = {}
                    if "zips_imported" not in data:
                        data["zips_imported"] = False
                    if "imported_zips" not in data:
                        data["imported_zips"] = []
                    return data
        except Exception:
            pass
    return {"positions": {}, "moves": {}, "zips_imported": False, "imported_zips": []}

def save_memory(memory):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memory, f)

AI_MEMORY = load_memory()

def import_all_zip_games(folder_path="game_zips"):
    global AI_MEMORY
    full_folder_path = os.path.join(BASE_DIR, folder_path)
    if not os.path.exists(full_folder_path):
        os.makedirs(full_folder_path, exist_ok=True)
        print(f"[Import] Created '{folder_path}' folder. No ZIP archives found yet.")
        return

    imported_zips = load_imported_zips()
    zip_files = [f for f in os.listdir(full_folder_path) if f.endswith(".zip")]
    new_zips = [f for f in zip_files if f not in imported_zips]

    if not new_zips:
        print("[Import] No new ZIP archives to import.")
        return

    total_imported = 0
    print(f"[Import] Processing new games from ZIP archives ({len(new_zips)} new files)...")

    for filename in new_zips:
        zip_path = os.path.join(full_folder_path, filename)
        try:
            with zipfile.ZipFile(zip_path, 'r') as z:
                for file_in_zip in z.namelist():
                    if file_in_zip.endswith(".pgn"):
                        print(f"[Import] Reading {file_in_zip} from {filename}...")
                        with z.open(file_in_zip) as pgn_file:
                            text_stream = io.TextIOWrapper(pgn_file, encoding='utf-8', errors='ignore')
                            while True:
                                game = chess.pgn.read_game(text_stream)
                                if game is None:
                                    break
                                board = game.board()
                                for move in game.mainline_moves():
                                    pos_key = " ".join(board.fen().split()[:4])
                                    move_key = f"{pos_key}|{move.uci()}"
                                    AI_MEMORY["moves"][move_key] = AI_MEMORY["moves"].get(move_key, 0) + 5
                                    AI_MEMORY["positions"][pos_key] = AI_MEMORY["positions"].get(pos_key, 0) + 1
                                    board.push(move)
                                total_imported += 1
            imported_zips.append(filename)
            save_imported_zips(imported_zips)
        except Exception as e:
            print(f"[Import Error] Could not read {filename}: {e}")

    AI_MEMORY["imported_zips"] = imported_zips
    AI_MEMORY["zips_imported"] = len(imported_zips) > 0
    save_memory(AI_MEMORY)
    print(f"[Import] Successfully loaded {total_imported} games from ZIP archives and saved to memory!")

# Run the ZIP import automatically on startup (will skip if already done)
import_all_zip_games("game_zips")

OPENING_BOOK = {
    "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq -": ["c7c5", "e7e5", "e7e6", "c7c6"],
    "rnbqkbnr/pppppppp/8/8/3P4/8/PPP1PPPP/RNBQKBNR b KQkq -": ["d7d5", "g8f6", "e7e6"],
    "rnbqkbnr/pppppppp/8/8/2P5/8/PP1PPPPP/RNBQKBNR b KQkq -": ["e7e5", "g8f6", "c7c5"],
    "rnbqkbnr/pppppppp/8/8/8/5N2/PPPPPPPP/RNBQKB1R b KQkq -": ["d7d5", "g8f6"],
    "rnbqkbnr/pp1ppppp/8/2p5/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq -": ["d7d6", "b8c6", "e7e6"],
    "rnbqkbnr/pp1ppppp/3p4/2p5/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq -": ["d2d4"],
    "rnbqkbnr/pp1ppppp/3p4/8/3pP3/5N2/PPP2PPP/RNBQKB1R b KQkq -": ["g8f6"],
    "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq -": ["b8c6", "g8f6"],
    "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq -": ["g8f6", "f8c5"],
    "r1bqkbnr/pppp1ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R b KQkq -": ["a7a6", "g8f6"],
    "rnbqkbnr/ppp1pppp/8/3p4/2PP4/8/PP2PPPP/RNBQKBNR b KQkq -": ["e7e6", "c7c6"],
    "rnbqkb1r/pppppppp/5n2/8/2PP4/8/PP2PPPP/RNBQKBNR b KQkq -": ["e7e6", "g7g6"],
    "rnbqkb1r/pppppp1p/5np1/8/2PP4/2N5/PP2PPPP/R1BQKBNR b KQkq -": ["f8g7"]
}

PIECE_INDEX = {
    (chess.PAWN, chess.WHITE): 0, (chess.KNIGHT, chess.WHITE): 1, (chess.BISHOP, chess.WHITE): 2,
    (chess.ROOK, chess.WHITE): 3, (chess.QUEEN, chess.WHITE): 4, (chess.KING, chess.WHITE): 5,
    (chess.PAWN, chess.BLACK): 6, (chess.KNIGHT, chess.BLACK): 7, (chess.BISHOP, chess.BLACK): 8,
    (chess.ROOK, chess.BLACK): 9, (chess.QUEEN, chess.BLACK): 10, (chess.KING, chess.BLACK): 11,
}

class ChessNeuralNet:
    def __init__(self, hidden_size=96):
        self.hidden_size = hidden_size
        self.games_trained = 0
        if os.path.exists(NN_FILE):
            try:
                with open(NN_FILE, "r") as f:
                    d = json.load(f)
                if len(d.get("w1", [])) == 768 and len(d.get("b1", [])) == hidden_size:
                    self.w1 = d["w1"]
                    self.b1 = d["b1"]
                    self.w2 = d["w2"]
                    self.b2 = d["b2"]
                    self.games_trained = d.get("games_trained", 0)
                    return
            except Exception:
                pass
        rng = random.Random(42)
        self.w1 = [[rng.uniform(-0.08, 0.08) for _ in range(hidden_size)] for _ in range(768)]
        self.b1 = [0.0] * hidden_size
        self.w2 = [rng.uniform(-0.08, 0.08) for _ in range(hidden_size)]
        self.b2 = 0.0

    def save(self):
        with open(NN_FILE, "w") as f:
            json.dump({
                "w1": self.w1, "b1": self.b1,
                "w2": self.w2, "b2": self.b2,
                "games_trained": self.games_trained
            }, f)

    def active_features(self, board):
        feats = []
        for sq, piece in board.piece_map().items():
            feats.append(PIECE_INDEX[(piece.piece_type, piece.color)] * 64 + sq)
        return feats

    def predict(self, board):
        feats = self.active_features(board)
        h_sum = list(self.b1)
        w1 = self.w1
        for idx in feats:
            row = w1[idx]
            for h in range(self.hidden_size):
                h_sum[h] += row[h]
        out = self.b2
        w2 = self.w2
        for h in range(self.hidden_size):
            act = math.tanh(h_sum[h])
            out += act * w2[h]
        return math.tanh(out) * 100.0

    def train_on_board(self, board, target_normalized, lr=0.02):
        feats = self.active_features(board)
        h_sum = list(self.b1)
        for idx in feats:
            row = self.w1[idx]
            for h in range(self.hidden_size):
                h_sum[h] += row[h]

        h_act = [math.tanh(z) for z in h_sum]
        raw_out = self.b2 + sum(h_act[h] * self.w2[h] for h in range(self.hidden_size))
        pred = math.tanh(raw_out)

        err = target_normalized - pred
        d_out = err * (1.0 - pred * pred)

        for h in range(self.hidden_size):
            d_h = d_out * self.w2[h] * (1.0 - h_act[h] * h_act[h])
            self.w2[h] += lr * d_out * h_act[h]
            self.b1[h] += lr * d_h
            for idx in feats:
                self.w1[idx][h] += lr * d_h
        self.b2 += lr * d_out

NEURAL_NET = ChessNeuralNet()
PIECE_VALUES = {
    chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330,
    chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 20000
}

PAWN_PST = [
     0,  0,  0,  0,  0,  0,  0,  0,
    50, 50, 50, 50, 50, 50, 50, 50,
    10, 10, 20, 30, 30, 20, 10, 10,
     5,  5, 10, 25, 25, 10,  5,  5,
     0,  0,  0, 20, 20,  0,  0,  0,
     5, -5,-10,  0,  0,-10, -5,  5,
     5, 10, 10,-20,-20, 10, 10,  5,
     0,  0,  0,  0,  0,  0,  0,  0
]

KNIGHT_PST = [
    -50,-40,-30,-30,-30,-30,-40,-50,
    -40,-20,  0,  0,  0,  0,-20,-40,
    -30,  0, 10, 15, 15, 10,  0,-30,
    -30,  5, 15, 20, 20, 15,  5,-30,
    -30,  0, 15, 20, 20, 15,  0,-30,
    -30,  5, 10, 15, 15, 10,  5,-30,
    -40,-20,  0,  5,  5,  0,-20,-40,
    -50,-40,-30,-30,-30,-30,-40,-50
]

BISHOP_PST = [
    -20,-10,-10,-10,-10,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5, 10, 10,  5,  0,-10,
    -10,  5,  5, 10, 10,  5,  5,-10,
    -10,  0, 10, 10, 10, 10,  0,-10,
    -10, 10, 10, 10, 10, 10, 10,-10,
    -10,  5,  0,  0,  0,  0,  5,-10,
    -20,-10,-10,-10,-10,-10,-10,-20
]

ROOK_PST = [
      0,  0,  0,  0,  0,  0,  0,  0,
      5, 10, 10, 10, 10, 10, 10,  5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
      0,  0,  0,  5,  5,  0,  0,  0
]

QUEEN_PST = [
    -20,-10,-10, -5, -5,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5,  5,  5,  5,  0,-10,
     -5,  0,  5,  5,  5,  5,  0, -5,
      0,  0,  5,  5,  5,  5,  0, -5,
    -10,  5,  5,  5,  5,  5,  0,-10,
    -10,  0,  5,  0,  0,  0,  0,-10,
    -20,-10,-10, -5, -5,-10,-10,-20
]

KING_MID_PST = [
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -20,-30,-30,-40,-40,-30,-30,-20,
    -10,-20,-20,-20,-20,-20,-20,-10,
     20, 20,  0,  0,  0,  0, 20, 20,
     20, 30, 10,  0,  0, 10, 30, 20
]

KING_END_PST = [
    -50,-40,-30,-20,-20,-30,-40,-50,
    -30,-20,-10,  0,  0,-10,-20,-30,
    -30,-10, 20, 30, 30, 20,-10,-30,
    -30,-10, 30, 40, 40, 30,-10,-30,
    -30,-10, 30, 40, 40, 30,-10,-30,
    -30,-10, 20, 30, 30, 20,-10,-30,
    -30,-30,  0,  0,  0,  0,-30,-30,
    -50,-30,-30,-30,-30,-30,-30,-50
]

PST_MAP = {
    chess.PAWN: PAWN_PST, chess.KNIGHT: KNIGHT_PST, chess.BISHOP: BISHOP_PST,
    chess.ROOK: ROOK_PST, chess.QUEEN: QUEEN_PST
}

def get_board_key(board):
    return " ".join(board.fen().split()[:4])

def evaluate_board(board, use_nn=True):
    if board.is_checkmate():
        return -99999 if board.turn == chess.WHITE else 99999
    if board.is_stalemate() or board.is_insufficient_material() or board.can_claim_threefold_repetition():
        return 0

    is_endgame = len(board.pieces(chess.QUEEN, chess.WHITE)) == 0 and len(board.pieces(chess.QUEEN, chess.BLACK)) == 0
    king_pst = KING_END_PST if is_endgame else KING_MID_PST

    score = 0
    for sq, piece in board.piece_map().items():
        val = PIECE_VALUES[piece.piece_type]
        pst = king_pst if piece.piece_type == chess.KING else PST_MAP[piece.piece_type]
        if piece.color == chess.WHITE:
            score += val + pst[chess.square_mirror(sq)]
        else:
            score -= val + pst[sq]

    if len(board.pieces(chess.BISHOP, chess.WHITE)) >= 2:
        score += 35
    if len(board.pieces(chess.BISHOP, chess.BLACK)) >= 2:
        score -= 35

    if use_nn:
        score += NEURAL_NET.predict(board) * 0.35
    score += AI_MEMORY["positions"].get(get_board_key(board), 0)
    return score

TRANSPOSITION_TABLE = {}

def order_moves(board, moves, best_move_hint=None):
    pos_key = get_board_key(board)
    def priority(move):
        if move == best_move_hint:
            return 100000
        score = -AI_MEMORY["moves"].get(f"{pos_key}|{move.uci()}", 0) * 2
        if board.is_capture(move):
            victim = board.piece_at(move.to_square)
            attacker = board.piece_at(move.from_square)
            v_val = PIECE_VALUES[victim.piece_type] if victim else 100
            a_val = PIECE_VALUES[attacker.piece_type] if attacker else 100
            score += 10 * v_val - a_val
        if move.promotion:
            score += 900
        if board.gives_check(move):
            score += 50
        return score
    return sorted(moves, key=priority, reverse=True)

def quiescence(board, alpha, beta, maximizing_player, q_depth=0):
    stand_pat = evaluate_board(board, use_nn=(q_depth == 0))
    if q_depth >= 4:
        return stand_pat
    if maximizing_player:
        if stand_pat >= beta:
            return beta
        alpha = max(alpha, stand_pat)
        for move in order_moves(board, [m for m in board.legal_moves if board.is_capture(m)]):
            board.push(move)
            score = quiescence(board, alpha, beta, False, q_depth + 1)
            board.pop()
            if score >= beta:
                return beta
            alpha = max(alpha, score)
        return alpha
    else:
        if stand_pat <= alpha:
            return alpha
        beta = min(beta, stand_pat)
        for move in order_moves(board, [m for m in board.legal_moves if board.is_capture(m)]):
            board.push(move)
            score = quiescence(board, alpha, beta, True, q_depth + 1)
            board.pop()
            if score <= alpha:
                return alpha
            beta = min(beta, score)
        return beta

def minimax(board, depth, alpha, beta, maximizing_player, start_time, time_limit, allow_null=True):
    if time_limit > 0 and (time.time() - start_time > time_limit):
        raise TimeoutError()

    state_key = (get_board_key(board), depth, maximizing_player)
    if state_key in TRANSPOSITION_TABLE:
        return TRANSPOSITION_TABLE[state_key]

    if board.is_game_over():
        return evaluate_board(board)
    if depth <= 0:
        return quiescence(board, alpha, beta, maximizing_player)

    if allow_null and depth >= 3 and not board.is_check() and len(board.piece_map()) > 8:
        board.push(chess.Move.null())
        null_score = minimax(board, depth - 3, alpha, beta, not maximizing_player, start_time, time_limit, allow_null=False)
        board.pop()
        if maximizing_player and null_score >= beta:
            return beta
        if not maximizing_player and null_score <= alpha:
            return alpha

    moves = order_moves(board, list(board.legal_moves))
    if maximizing_player:
        max_eval = -float('inf')
        for move in moves:
            board.push(move)
            evaluation = minimax(board, depth - 1, alpha, beta, False, start_time, time_limit)
            board.pop()
            max_eval = max(max_eval, evaluation)
            alpha = max(alpha, evaluation)
            if beta <= alpha:
                break
        TRANSPOSITION_TABLE[state_key] = max_eval
        return max_eval
    else:
        min_eval = float('inf')
        for move in moves:
            board.push(move)
            evaluation = minimax(board, depth - 1, alpha, beta, True, start_time, time_limit)
            board.pop()
            min_eval = min(min_eval, evaluation)
            beta = min(beta, evaluation)
            if beta <= alpha:
                break
        TRANSPOSITION_TABLE[state_key] = min_eval
        return min_eval

def get_best_move(board, time_limit=10, max_depth=25):
    pos_key = get_board_key(board)

    if pos_key in OPENING_BOOK:
        book_choices = [
            chess.Move.from_uci(uci) for uci in OPENING_BOOK[pos_key]
            if chess.Move.from_uci(uci) in board.legal_moves and AI_MEMORY["moves"].get(f"{pos_key}|{uci}", 0) <= 100
        ]
        if book_choices:
            return random.choice(book_choices)

    TRANSPOSITION_TABLE.clear()
    start_time = time.time()
    legal_moves = list(board.legal_moves)
    if len(legal_moves) == 1:
        return legal_moves[0]

    maximizing = (board.turn == chess.WHITE)
    best_move = legal_moves[0]
    best_value = -float('inf') if maximizing else float('inf')
    saved_stack_len = len(board.move_stack)

    actual_max_depth = max_depth
    actual_time_limit = time_limit
    if 'app_instance' in globals() and app_instance:
        actual_max_depth = getattr(app_instance, 'search_depth', max_depth)
        actual_time_limit = getattr(app_instance, 'search_time', time_limit)

    for depth in range(1, actual_max_depth + 1):
        try:
            current_best = None
            for move in order_moves(board, legal_moves, best_move_hint=best_move):
                move_bias = AI_MEMORY["moves"].get(f"{pos_key}|{move.uci()}", 0) * (1 if maximizing else -1)
                board.push(move)
                val = minimax(board, depth - 1, -float('inf'), float('inf'), not maximizing, start_time, actual_time_limit) + move_bias
                board.pop()
                
                if maximizing:
                    if val > best_value:
                        best_value = val
                        current_best = move
                else:
                    if val < best_value:
                        best_value = val
                        current_best = move
            if current_best:
                best_move = current_best
        except TimeoutError:
            while len(board.move_stack) > saved_stack_len:
                board.pop()
            break
    return best_move

class ChessGUI:
    def __init__(self, root):
        global app_instance
        app_instance = self

        self.root = root
        self.root.title("Chess.com Style Neural Chess AI")
        self.root.configure(bg="#161512")
        self.root.geometry("600x700")
        self.root.minsize(400, 500)

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self._resize_timer = None
        self.root.bind("<Configure>", self.on_window_resize)

        self.is_fullscreen = False
        self.root.attributes("-fullscreen", False)
        self.root.bind("<Escape>", self.toggle_fullscreen)
        self.root.bind("<F11>", self.toggle_fullscreen)

        self.board = chess.Board()
        self.game_boards = []
        self.ai_history = []
        self.last_ai_pos_key = None

        self.selected_sq = None
        self.dragging_sq = None
        self.drag_x = 0
        self.drag_y = 0
        self.legal_targets = []
        self.last_move = None
        self.hint_move = None
        self.is_paused = False
        self.is_training = False
        
        self.game_mode = "AI"
        self.player_color = random.choice([chess.WHITE, chess.BLACK])
        self.search_depth = 25
        self.search_time = 10.0
        self.manual_elo_offset = 0

        self.available_piece_sets = ["alpha", "classic", "neo_wood", "3d_staunton", "bubblegum", "glass", "metal"]
        self.current_piece_set = "classic"

        self.available_boards = ["Chess.com Solid (Green)", "wood", "dark_wood", "marble", "burled_wood", "tournament", "neon"]
        self.current_board_style = "Chess.com Solid (Green)"
        
        self.solid_themes = {
            "Chess.com Solid (Green)": ("#EEEED2", "#769656", "#4a7031"),
            "Classic Wood": ("#f0d9b5", "#b58863", "#8b5a2b"),
            "Dark Mode": ("#4A4D4F", "#26292B", "#1C1E1F")
        }

        self.sq_size = 50
        self.margin = max(60, self.sq_size // 2)
        self.piece_font_size = int(self.sq_size * 0.85)
        board_px = self.sq_size * 8 + self.margin * 2

        self.piece_images = {}
        self.board_bg_image = None
        self.load_pack_assets()

        main_frame = tk.Frame(root, bg="#161512")
        main_frame.pack(fill=tk.BOTH, expand=True)

        controls = tk.Frame(main_frame, bg="#262421", pady=8, padx=15)
        controls.pack(fill=tk.X)

        btn_style = {"bg": "#363330", "fg": "white", "font": ("Segoe UI", 9, "bold"), "relief": tk.FLAT, "padx": 10, "pady": 5, "cursor": "hand2"}
        
        tk.Button(controls, text="New Game", command=self.reset_game, **btn_style).pack(side=tk.LEFT, padx=4)
        
        self.mode_btn = tk.Button(controls, text="Mode: vs AI", command=self.toggle_game_mode, bg="#4A3B6C", fg="white", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=10, pady=5, cursor="hand2")
        self.mode_btn.pack(side=tk.LEFT, padx=4)

        tk.Button(controls, text="Undo Move", command=self.undo_move, **btn_style).pack(side=tk.LEFT, padx=4)
        tk.Button(controls, text="Get Hint", command=self.show_hint, bg="#326295", fg="white", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=10, pady=5, cursor="hand2").pack(side=tk.LEFT, padx=4)
        tk.Button(controls, text="Settings", command=self.open_settings, **btn_style).pack(side=tk.LEFT, padx=4)

        self.train_btn = tk.Button(controls, text="Train", command=self.toggle_training, bg="#81b64c", fg="white", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=10, pady=5, cursor="hand2")
        self.train_btn.pack(side=tk.LEFT, padx=6)

        tk.Button(controls, text="Elo +100", command=lambda: self.adjust_elo(100), bg="#266B36", fg="white", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=8, pady=5, cursor="hand2").pack(side=tk.LEFT, padx=3)
        tk.Button(controls, text="Elo -100", command=lambda: self.adjust_elo(-100), bg="#8B2626", fg="white", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=8, pady=5, cursor="hand2").pack(side=tk.LEFT, padx=3)

        tk.Button(controls, text="Exit", command=self.on_close, bg="#a83232", fg="white", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=10, pady=5, cursor="hand2").pack(side=tk.RIGHT, padx=4)
        
        self.status_label = tk.Label(controls, text=self.get_status_text("Your Turn"), bg="#262421", fg="#E0E0E0", font=("Segoe UI", 11, "bold"))
        self.status_label.pack(side=tk.TOP, pady=(4, 0))

        board_container = tk.Frame(main_frame, bg="#161512")
        board_container.pack(expand=True)

        self.canvas = tk.Canvas(board_container, width=board_px, height=board_px, bg="#161512", highlightthickness=0)
        self.canvas.pack()

        self.canvas.bind("<Button-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)

        self.unicode_pieces = {
            'r': '♜', 'n': '♞', 'b': '♝', 'q': '♛', 'k': '♚', 'p': '♟',
            'R': '♖', 'N': '♘', 'B': '♗', 'Q': '♕', 'K': '♔', 'P': '♙'
        }
        self.draw_board()

        if self.game_mode == "AI" and self.player_color == chess.BLACK:
            self.root.after(100, self.trigger_ai_move)

    def on_close(self):
        self.is_training = False
        try:
            self.root.destroy()
        except Exception:
            pass
        sys.exit(0)

    def on_window_resize(self, event):
        if event.widget == self.root:
            if self._resize_timer:
                self.root.after_cancel(self._resize_timer)
            self._resize_timer = self.root.after(100, self.perform_resize)

    def perform_resize(self):
        win_width = self.root.winfo_width()
        win_height = self.root.winfo_height()

        available_size = min(win_width - 40, win_height - 120)
        if available_size < 200:
            available_size = 200

        new_sq_size = max(30, (available_size - 80) // 8)
        
        if new_sq_size != self.sq_size:
            self.sq_size = new_sq_size
            self.margin = max(40, self.sq_size // 2)
            self.piece_font_size = int(self.sq_size * 0.85)
            
            self.load_pack_assets()
            
            board_px = self.sq_size * 8 + self.margin * 2
            self.canvas.config(width=board_px, height=board_px)
            self.draw_board()

    def load_pack_assets(self):
        self.piece_images.clear()
        piece_dir = os.path.join(PACK_DIR, "pieces", self.current_piece_set)
        if os.path.exists(piece_dir):
            try:
                mapping = {
                    'P': ['wp.png', 'w_pawn.png'], 'N': ['wn.png', 'w_knight.png'], 'B': ['wb.png', 'w_bishop.png'],
                    'R': ['wr.png', 'w_rook.png'], 'Q': ['wq.png', 'w_queen.png'], 'K': ['wk.png', 'w_king.png'],
                    'p': ['bp.png', 'b_pawn.png'], 'n': ['bn.png', 'b_knight.png'], 'b': ['bb.png', 'b_bishop.png'],
                    'r': ['br.png', 'b_rook.png'], 'q': ['bq.png', 'b_queen.png'], 'k': ['bk.png', 'b_king.png']
                }
                target_size = int(self.sq_size * 0.70)
                for symbol, filenames in mapping.items():
                    for fn in filenames:
                        path = os.path.join(piece_dir, fn)
                        if os.path.exists(path):
                            orig = tk.PhotoImage(file=path)
                            factor = max(1, orig.width() // target_size)
                            self.piece_images[symbol] = orig.subsample(factor, factor)
                            break
            except Exception:
                pass

        board_w = 8 * self.sq_size
        if self.current_board_style not in self.solid_themes:
            b_path = os.path.join(PACK_DIR, "boards", f"{self.current_board_style}.png")
            if os.path.exists(b_path):
                try:
                    orig_b = tk.PhotoImage(file=b_path)
                    xfac = max(1, orig_b.width() // board_w)
                    yfac = max(1, orig_b.height() // board_w)
                    self.board_bg_image = orig_b.subsample(xfac, yfac)
                except Exception:
                    self.board_bg_image = None
            else:
                    self.board_bg_image = None
        else:
            self.board_bg_image = None

    def get_max_elo(self):
        base_elo = 800
        max_depth_bonus = (26 - 3) * 70
        training_bonus = min(600, int(NEURAL_NET.games_trained / 15))
        memory_bonus = min(300, (len(AI_MEMORY["positions"]) + len(AI_MEMORY["moves"])) * 2)
        return base_elo + max_depth_bonus + training_bonus + memory_bonus

    def estimate_elo(self):
        base_elo = 800
        depth_bonus = (self.search_depth - 3) * 70
        training_bonus = min(600, int(NEURAL_NET.games_trained / 15))
        memory_bonus = min(300, (len(AI_MEMORY["positions"]) + len(AI_MEMORY["moves"])) * 2)
        total = base_elo + depth_bonus + training_bonus + memory_bonus + self.manual_elo_offset
        return max(400, min(self.get_max_elo(), total))

    def adjust_elo(self, amount):
        self.manual_elo_offset += amount
        min_offset = 400 - (800 + (2 - 3) * 70 + min(600, int(NEURAL_NET.games_trained / 15)) + min(300, (len(AI_MEMORY["positions"]) + len(AI_MEMORY["moves"])) * 2))
        max_offset = self.get_max_elo() - (800 + (26 - 3) * 70 + min(600, int(NEURAL_NET.games_trained / 15)) + min(300, (len(AI_MEMORY["positions"]) + len(AI_MEMORY["moves"])) * 2))
        
        self.manual_elo_offset = max(min_offset, min(max_offset, self.manual_elo_offset))
        self.search_depth = max(2, min(26, int(self.estimate_elo() // 150)))
        self.draw_board()
        self.status_label.config(text=self.get_status_text("Elo & Intelligence Updated"))

    def get_status_text(self, prefix):
        time_str = "∞" if self.search_time <= 0 else f"{self.search_time}s"
        return f"{prefix} | Est. Elo: {self.estimate_elo()} (Depth: {self.search_depth}/26, Time: {time_str}, Training: {NEURAL_NET.games_trained})"

    def toggle_fullscreen(self, event=None):
        self.is_fullscreen = not self.is_fullscreen
        self.root.attributes("-fullscreen", self.is_fullscreen)

    def toggle_game_mode(self):
        if self.game_mode == "AI":
            self.game_mode = "PvP"
            self.mode_btn.config(text="Mode: 2-Player", bg="#8B5A2B")
        elif self.game_mode == "PvP":
            self.game_mode = "Manual Training"
            self.mode_btn.config(text="Mode: Manual Train", bg="#B26B00")
        else:
            self.game_mode = "AI"
            self.mode_btn.config(text="Mode: vs AI", bg="#4A3B6C")
        self.reset_game()

    def pixel_to_square(self, x, y):
        if x < self.margin or x >= self.margin + 8 * self.sq_size or y < self.margin or y >= self.margin + 8 * self.sq_size:
            return None
        col = (x - self.margin) // self.sq_size
        row = (y - self.margin) // self.sq_size
        is_black_perspective = (self.game_mode == "AI" and self.player_color == chess.BLACK)
        if not is_black_perspective:
            return chess.square(col, 7 - row)
        else:
            return chess.square(7 - col, row)

    def draw_piece_at(self, cx, cy, piece):
        symbol = piece.symbol()
        if symbol in self.piece_images:
            self.canvas.create_image(cx, cy, image=self.piece_images[symbol])
        else:
            font_tuple = ("Segoe UI Symbol", self.piece_font_size, "bold")
            if piece.color == chess.WHITE:
                self.canvas.create_text(cx + 1, cy + 1, text=self.unicode_pieces[symbol], fill="#0F0F0F", font=font_tuple)
                self.canvas.create_text(cx, cy, text=self.unicode_pieces[symbol], fill="#FFFFFF", font=font_tuple)
            else:
                self.canvas.create_text(cx + 1, cy + 1, text=self.unicode_pieces[symbol], fill="#050505", font=font_tuple)
                self.canvas.create_text(cx, cy, text=self.unicode_pieces[symbol], fill="#F0F0F0", font=font_tuple)

    def draw_board(self):
        self.canvas.delete("all")
        board_w = 8 * self.sq_size
        is_black_perspective = (self.game_mode == "AI" and self.player_color == chess.BLACK)
        dot_radius = max(4, self.sq_size // 10)

        if self.board_bg_image and self.current_board_style in self.solid_themes:
            self.board_bg_image = None

        if self.board_bg_image:
            self.canvas.create_image(self.margin, self.margin, image=self.board_bg_image, anchor="nw")
        else:
            light_c, dark_c, border_c = self.solid_themes.get(self.current_board_style, ("#EEEED2", "#769656", "#4a7031"))
            self.canvas.create_rectangle(self.margin, self.margin, self.margin + board_w, self.margin + board_w, fill=border_c, outline="")
            
            for row in range(8):
                for col in range(8):
                    file_idx = (7 - col) if is_black_perspective else col
                    rank_idx = row if is_black_perspective else (7 - row)
                    sq = chess.square(file_idx, rank_idx)
                    x1 = self.margin + col * self.sq_size
                    y1 = self.margin + row * self.sq_size
                    x2 = x1 + self.sq_size
                    y2 = y1 + self.sq_size
                    is_light = (row + file_idx) % 2 == 0
                    color = light_c if is_light else dark_c
                    self.canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline="")

        for row in range(8):
            for col in range(8):
                file_idx = (7 - col) if is_black_perspective else col
                rank_idx = row if is_black_perspective else (7 - row)
                sq = chess.square(file_idx, rank_idx)
                x1 = self.margin + col * self.sq_size
                y1 = self.margin + row * self.sq_size
                
                if self.last_move and (sq == self.last_move.from_square or sq == self.last_move.to_square):
                    self.canvas.create_rectangle(x1, y1, x1 + self.sq_size, y1 + self.sq_size, fill="#baca2b" if (row+file_idx)%2==0 else "#708215", stipple="gray50")
                if sq == self.selected_sq:
                    self.canvas.create_rectangle(x1, y1, x1 + self.sq_size, y1 + self.sq_size, fill="#f6f669", stipple="gray50")
                if sq in self.legal_targets:
                    cx, cy = x1 + self.sq_size // 2, y1 + self.sq_size // 2
                    self.canvas.create_oval(cx - dot_radius, cy - dot_radius, cx + dot_radius, cy + dot_radius, fill="#4a6f28", outline="")

                if sq != self.dragging_sq and self.board.piece_at(sq):
                    self.draw_piece_at(x1 + self.sq_size // 2, y1 + self.sq_size // 2, self.board.piece_at(sq))

        rank_chars = "12345678" if not is_black_perspective else "87654321"
        for row, ch in enumerate(rank_chars):
            self.canvas.create_text(self.margin // 2, self.margin + row * self.sq_size + self.sq_size // 2, text=ch, fill="#C0C0C0", font=("Segoe UI", 9, "bold"))
        
        file_chars = "hgfedcba" if is_black_perspective else "abcdefgh"
        for col, ch in enumerate(file_chars):
            self.canvas.create_text(self.margin + col * self.sq_size + self.sq_size // 2, self.margin + board_w + (self.margin // 2), text=ch, fill="#C0C0C0", font=("Segoe UI", 9, "bold"))

        eval_score = evaluate_board(self.board, use_nn=True) / 100.0
        bar_x, bar_y1, bar_y2, bar_w = self.margin - 14, self.margin, self.margin + board_w, 6
        self.canvas.create_rectangle(bar_x, bar_y1, bar_x + bar_w, bar_y2, fill="#2B2B2B", outline="#1C1C1C")
        
        white_ratio = max(0.05, min(0.95, 0.5 + (eval_score / 10.0)))
        white_height = board_w * white_ratio
        if not is_black_perspective:
            self.canvas.create_rectangle(bar_x, bar_y2 - white_height, bar_x + bar_w, bar_y2, fill="#F0F0F0", outline="")
        else:
            self.canvas.create_rectangle(bar_x, bar_y1, bar_x + bar_w, bar_y1 + white_height, fill="#F0F0F0", outline="")

        if self.dragging_sq is not None and self.board.piece_at(self.dragging_sq):
            self.draw_piece_at(self.drag_x, self.drag_y, self.board.piece_at(self.dragging_sq))

        if self.hint_move:
            def sq_coords(sq):
                f, r = chess.square_file(sq), chess.square_rank(sq)
                c, rn = (f, 7 - r) if not is_black_perspective else (7 - f, r)
                return self.margin + c * self.sq_size + self.sq_size // 2, self.margin + rn * self.sq_size + self.sq_size // 2
            fx, fy = sq_coords(self.hint_move.from_square)
            tx, ty = sq_coords(self.hint_move.to_square)
            self.canvas.create_line(fx, fy, tx, ty, arrow=tk.LAST, width=5, fill="#1b95e0", arrowshape=(12, 16, 5))

    def on_mouse_down(self, event):
        if self.board.is_game_over() or (self.game_mode == "AI" and self.board.turn != self.player_color):
            return
        sq = self.pixel_to_square(event.x, event.y)
        if sq is None:
            return
        piece = self.board.piece_at(sq)
        active_color = self.player_color if self.game_mode == "AI" else self.board.turn
        if piece and piece.color == active_color:
            self.selected_sq = sq
            self.dragging_sq = sq
            self.drag_x, self.drag_y = event.x, event.y
            self.legal_targets = [m.to_square for m in self.board.legal_moves if m.from_square == sq]
            self.draw_board()
        elif self.selected_sq is not None:
            self.try_player_move(self.selected_sq, sq)

    def on_mouse_drag(self, event):
        if self.dragging_sq is not None:
            self.drag_x, self.drag_y = event.x, event.y
            self.draw_board()

    def on_mouse_up(self, event):
        if self.dragging_sq is not None:
            target_sq = self.pixel_to_square(event.x, event.y)
            from_sq = self.dragging_sq
            self.dragging_sq = None
            if target_sq is not None and target_sq != from_sq:
                self.try_player_move(from_sq, target_sq)
            else:
                self.draw_board()

    def try_player_move(self, from_sq, to_sq):
        move = chess.Move(from_sq, to_sq)
        if chess.Move(from_sq, to_sq, promotion=chess.QUEEN) in self.board.legal_moves:
            move = chess.Move(from_sq, to_sq, promotion=chess.QUEEN)

        if move in self.board.legal_moves:
            self.board.push(move)
            self.game_boards.append(self.board.copy())
            self.last_move = move
            self.hint_move = None
            self.selected_sq = None
            self.legal_targets = []
            
            pos_after = get_board_key(self.board)
            move_key = f"{pos_after}|{move.uci()}"
            self.last_ai_pos_key = (pos_after, move_key)

            self.draw_board()

            if self.check_game_end():
                return

            if self.game_mode == "AI":
                self.root.after(10, self.trigger_ai_move)
            else:
                turn_name = "White" if self.board.turn == chess.WHITE else "Black"
                self.status_label.config(text=self.get_status_text(f"2-Player | {turn_name}'s Turn"))
        else:
            self.selected_sq = None
            self.legal_targets = []
            self.draw_board()

    def trigger_ai_move(self):
        self.status_label.config(text="AI is thinking...")
        self.root.update_idletasks()

        pos_before_ai = get_board_key(self.board)
        ai_move = get_best_move(self.board, time_limit=self.search_time, max_depth=self.search_depth)
        self.board.push(ai_move)
        self.game_boards.append(self.board.copy())
        self.last_move = ai_move
        self.hint_move = None

        pos_after_ai = get_board_key(self.board)
        move_key = f"{pos_before_ai}|{ai_move.uci()}"
        self.ai_history.append((pos_after_ai, move_key))
        self.last_ai_pos_key = (pos_after_ai, move_key)

        self.draw_board()
        if not self.check_game_end():
            color_name = "White" if self.player_color == chess.WHITE else "Black"
            self.status_label.config(text=self.get_status_text(f"Your Turn (Playing {color_name})"))

    def show_hint(self):
        if self.board.is_game_over() or (self.game_mode == "AI" and self.board.turn != self.player_color):
            return
        self.status_label.config(text="Calculating best move hint...")
        self.root.update_idletasks()
        self.hint_move = get_best_move(self.board, time_limit=self.search_time, max_depth=self.search_depth)
        self.draw_board()
        self.status_label.config(text=self.get_status_text("Hint Displayed"))

    def open_settings(self):
        eval_elo = self.estimate_elo()
        max_elo = self.get_max_elo()

        settings_win = tk.Toplevel(self.root)
        settings_win.title("Settings, Modes & AI Intelligence")
        settings_win.configure(bg="#262421")
        settings_win.geometry("420x620")

        tk.Label(settings_win, text=f"AI Self-Evaluation report:", bg="#262421", fg="#81b64c", font=("Segoe UI", 10, "bold")).pack(pady=(10, 2))
        tk.Label(settings_win, text=f"Est. Elo: {eval_elo} (Max: {max_elo}) | Depth: {self.search_depth}/26", bg="#262421", fg="#C0C0C0", font=("Segoe UI", 9)).pack(pady=2)

        tk.Label(settings_win, text="Game Mode:", bg="#262421", fg="white", font=("Segoe UI", 10, "bold")).pack(pady=(6, 2))
        mode_var = tk.StringVar(value=self.game_mode)
        mode_menu = tk.OptionMenu(settings_win, mode_var, "AI", "PvP", "Manual Training")
        mode_menu.config(bg="#363330", fg="white", font=("Segoe UI", 10), highlightthickness=0)
        mode_menu["menu"].config(bg="#363330", fg="white")
        mode_menu.pack(pady=2)

        tk.Label(settings_win, text="Search Depth (2 - 26):", bg="#262421", fg="white", font=("Segoe UI", 10, "bold")).pack(pady=(6, 2))
        depth_var = tk.IntVar(value=self.search_depth)
        depth_menu = tk.OptionMenu(settings_win, depth_var, *list(range(2, 27)))
        depth_menu.config(bg="#363330", fg="white", font=("Segoe UI", 10), highlightthickness=0)
        depth_menu["menu"].config(bg="#363330", fg="white")
        depth_menu.pack(pady=2)

        tk.Label(settings_win, text="Max Time per Move (seconds, 0 for infinite):", bg="#262421", fg="white", font=("Segoe UI", 10, "bold")).pack(pady=(6, 2))
        time_entry = tk.Entry(settings_win, font=("Segoe UI", 10), bg="#363330", fg="white", insertbackground="white")
        time_entry.insert(0, str(self.search_time))
        time_entry.pack(pady=2)

        tk.Label(settings_win, text="Piece Style:", bg="#262421", fg="white", font=("Segoe UI", 10, "bold")).pack(pady=(6, 2))
        piece_var = tk.StringVar(value=self.current_piece_set)
        piece_menu = tk.OptionMenu(settings_win, piece_var, *self.available_piece_sets)
        piece_menu.config(bg="#363330", fg="white", font=("Segoe UI", 10), highlightthickness=0)
        piece_menu["menu"].config(bg="#363330", fg="white")
        piece_menu.pack(pady=2)

        tk.Label(settings_win, text="Board Texture / Theme:", bg="#262421", fg="white", font=("Segoe UI", 10, "bold")).pack(pady=(6, 2))
        board_var = tk.StringVar(value=self.current_board_style)
        board_menu = tk.OptionMenu(settings_win, board_var, *self.available_boards)
        board_menu.config(bg="#363330", fg="white", font=("Segoe UI", 10), highlightthickness=0)
        board_menu["menu"].config(bg="#363330", fg="white")
        board_menu.pack(pady=2)

        def save_settings():
            try:
                new_depth = int(depth_var.get())
                new_time = float(time_entry.get())
                if new_depth < 1 or new_time < 0:
                    raise ValueError
                
                self.search_depth = new_depth
                self.search_time = new_time
                self.game_mode = mode_var.get()
                self.current_piece_set = piece_var.get()
                self.current_board_style = board_var.get()
                
                if self.game_mode == "PvP":
                    self.mode_btn.config(text="Mode: 2-Player", bg="#8B5A2B")
                elif self.game_mode == "Manual Training":
                    self.mode_btn.config(text="Mode: Manual Train", bg="#B26B00")
                else:
                    self.mode_btn.config(text="Mode: vs AI", bg="#4A3B6C")

                self.load_pack_assets()
                board_px = self.sq_size * 8 + self.margin * 2
                self.canvas.config(width=board_px, height=board_px)
                settings_win.destroy()
                self.draw_board()
                self.status_label.config(text=self.get_status_text("Settings Updated"))
                messagebox.showinfo("Settings Saved", f"Settings updated! Depth: {self.search_depth}, Max Time: {self.search_time}s.")
            except ValueError:
                messagebox.showerror("Invalid Input", "Please enter a valid integer for depth and a valid number for max time (>= 0).")

        tk.Button(settings_win, text="Save & Apply", command=save_settings, bg="#81b64c", fg="white", font=("Segoe UI", 10, "bold"), relief=tk.FLAT, padx=15, pady=6).pack(pady=12)

    def undo_move(self):
        steps = 2 if self.game_mode == "AI" else 1
        if len(self.board.move_stack) >= steps:
            for _ in range(steps):
                self.board.pop()
            if self.ai_history and self.game_mode == "AI":
                self.ai_history.pop()
        self.last_move = self.board.peek() if self.board.move_stack else None
        self.hint_move = None
        self.selected_sq = None
        self.legal_targets = []
        self.draw_board()

    def reset_game(self):
        self.player_color = random.choice([chess.WHITE, chess.BLACK]) if self.game_mode == "AI" else chess.WHITE
        self.board.reset()
        self.game_boards.clear()
        self.ai_history.clear()
        self.last_ai_pos_key = None
        self.selected_sq = None
        self.dragging_sq = None
        self.legal_targets = []
        self.last_move = None
        self.hint_move = None
        self.draw_board()
        if self.game_mode == "AI" and self.player_color == chess.BLACK:
            self.root.after(100, self.trigger_ai_move)

    def check_game_end(self):
        if not self.board.is_game_over():
            return False
        result = self.board.result()
        messagebox.showinfo("Game Over", f"Game Over: {result}")
        return True

    def toggle_training(self):
        if getattr(self, "is_training", False):
            self.is_paused = not self.is_paused
            self.train_btn.config(text="Resume" if self.is_paused else "Pause Training", bg="#8B6914" if self.is_paused else "#8B2626")
        else:
            self.is_training = True
            self.is_paused = False
            self.train_btn.config(text="Pause Training", bg="#8B2626")
            threading.Thread(target=self.run_background_training, daemon=True).start()

    def run_background_training(self):
        g = 0
        while getattr(self, "is_training", False):
            while getattr(self, "is_paused", False):
                time.sleep(0.1)
                if not getattr(self, "is_training", False):
                    break
            if not getattr(self, "is_training", False):
                break
            
            g += 1
            sim_board = chess.Board()
            game_moves = []
            moves_count = 0
            
            while not sim_board.is_game_over() and moves_count < 60 and getattr(self, "is_training", False):
                legal = list(sim_board.legal_moves)
                if not legal:
                    break
                
                try:
                    # Epsilon-greedy exploration (15% chance to play a random legal move to explore new lines)
                    if random.random() < 0.15:
                        best_move = random.choice(legal)
                    else:
                        best_move = get_best_move(sim_board, time_limit=0.1, max_depth=3)
                        if best_move not in legal:
                            best_move = random.choice(legal)
                except Exception:
                    best_move = random.choice(legal)
                
                pos_key = " ".join(sim_board.fen().split()[:4])
                move_key = f"{pos_key}|{best_move.uci()}"
                game_moves.append((pos_key, move_key, sim_board.copy()))
                
                sim_board.push(best_move)
                moves_count += 1
                
            res = sim_board.result()
            target = 1.0 if res == "1-0" else (-1.0 if res == "0-1" else 0.0)
            
            for pos_key, move_key, b_snap in game_moves:
                if target != 0.0:
                    NEURAL_NET.train_on_board(b_snap, target, lr=0.015)
                AI_MEMORY["positions"][pos_key] = AI_MEMORY["positions"].get(pos_key, 0) + 1
                win_bonus = 2 if (res == "1-0" and b_snap.turn == chess.WHITE) or (res == "0-1" and b_snap.turn == chess.BLACK) else 1
                AI_MEMORY["moves"][move_key] = AI_MEMORY["moves"].get(move_key, 0) + win_bonus
                
            NEURAL_NET.games_trained += 1
            
            if g % 5 == 0:
                NEURAL_NET.save()
                save_memory(AI_MEMORY)
                self.root.after(0, lambda current_g=g: self.status_label.config(text=self.get_status_text(f"Smart Training: Game {current_g}")))
        
        NEURAL_NET.save()
        save_memory(AI_MEMORY)
        self.is_training = False
        self.root.after(0, lambda: [self.train_btn.config(text="Train", bg="#81b64c"), self.status_label.config(text=self.get_status_text("Training Paused"))])

if __name__ == "__main__":
    root = tk.Tk()
    app = ChessGUI(root)
    root.mainloop()