import sys
import os
import chess
from lib.lichess_types import HOMEMADE_ARGS_TYPE, PlayResult
from lib.engine_wrapper import MinimalEngine
import logging

# Point Python directly to your main folder so it loads the shared chess_ai.py brain
PARENT_DIR = r"C:\Users\dwell\Desktop\Chess bot v2"
if PARENT_DIR not in sys.path:
    sys.path.append(PARENT_DIR)

from chess_ai import get_best_move, NEURAL_NET, AI_MEMORY

logger = logging.getLogger(__name__)

MAX_THINK = 5.0   # most seconds to spend on any one move
MIN_THINK = 0.2   # never 0: get_best_move treats a time limit of 0 as "think forever"
MAX_DEPTH = 15

def think_time(board: chess.Board, limit) -> float:
    """Seconds to spend on this move, based on the clock Lichess reports."""
    if limit.time is not None:   # first move of a game, or correspondence
        return max(MIN_THINK, min(limit.time * 0.5, MAX_THINK))
    white = board.turn == chess.WHITE
    clock = limit.white_clock if white else limit.black_clock
    increment = (limit.white_inc if white else limit.black_inc) or 0
    if clock is None:
        return MAX_THINK
    budget = clock / 40 + increment * 0.7
    return max(MIN_THINK, min(budget, clock * 0.2, MAX_THINK))

class MyCustomAI(MinimalEngine):
    """Headless Lichess engine wrapper using shared core AI memory and neural weights."""

    def search(self, board: chess.Board, *args: HOMEMADE_ARGS_TYPE) -> PlayResult:
        legal_moves = list(board.legal_moves)
        
        if not legal_moves:
            return PlayResult(None, None)
            
        try:
            # args[0] is the clock information that lichess-bot passes to every engine
            seconds = think_time(board, args[0])
            logger.info(f"Thinking for up to {seconds:.1f}s")
            # Search a copy so lichess-bot's own board is never touched
            best_move = get_best_move(board.copy(), time_limit=seconds, max_depth=MAX_DEPTH)
            
            if best_move is None or best_move not in legal_moves:
                best_move = legal_moves[0]
                
            return PlayResult(best_move, None)
        except Exception as e:
            logger.error(f"Error during AI move search: {e}")
            return PlayResult(legal_moves[0], None)