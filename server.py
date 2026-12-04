from flask import Flask, render_template_string, jsonify, request, send_from_directory
import chess
import threading
import time
import random
import os
from chess_ai import AI_MEMORY, NEURAL_NET, get_best_move, evaluate_board, save_memory, BASE_DIR, import_all_zip_games

app = Flask(__name__)

TEXTURES_DIR = os.path.join(BASE_DIR, "chess.com-boards-and-pieces-2.x")

board = chess.Board()
game_mode = "AI"
player_color = chess.WHITE
search_depth = 25
search_time = 10.0
current_piece_set = "classic"
current_board_style = "Chess.com Solid (Green)"
is_training = False
is_paused = False
is_zip_import_paused = False
manual_elo_offset = 0

# Flask serves requests on several threads, so every use of `board` goes through this lock.
board_lock = threading.RLock()
# Goes up on every change to the board, so a late AI/hint result can be thrown away.
position_id = 0

if not hasattr(NEURAL_NET, 'games_trained'):
    NEURAL_NET.games_trained = 0

def background_zip_watcher():
    global is_zip_import_paused
    while True:
        time.sleep(3.0)
        if is_zip_import_paused:
            continue
        try:
            import_all_zip_games("game_zips")
        except Exception as e:
            print(f"[Zip Watcher Error] {e}")

# --- AUTOMATIC ZIP GAMES IMPORT & LIVE WATCHER ---
if os.environ.get('WERKZEUG_RUN_MAIN') == 'true' or not os.environ.get('WERKZEUG_RUN_MAIN'):
    import_all_zip_games("game_zips")
    threading.Thread(target=background_zip_watcher, daemon=True).start()

@app.route('/textures/<path:filename>')
def serve_texture(filename):
    return send_from_directory(TEXTURES_DIR, filename)

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Chess.com Style Neural Chess AI - Web GUI</title>
    <style>
        body { background-color: #161512; color: #E0E0E0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 0; display: flex; flex-direction: column; align-items: center; height: 100vh; overflow: hidden; }
        
        .top-bar { width: 100%; background-color: #262421; padding: 10px 15px; display: flex; align-items: center; gap: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.4); box-sizing: border-box; flex-wrap: wrap; }
        button, select, input { background-color: #363330; color: white; border: none; padding: 8px 12px; font-size: 13px; font-weight: bold; cursor: pointer; border-radius: 4px; transition: background 0.2s; }
        button:hover, select:hover { background-color: #4c4945; }
        .btn-green { background-color: #81b64c; }
        .btn-purple { background-color: #4A3B6C; }
        .btn-blue { background-color: #326295; }
        .btn-red { background-color: #a83232; }
        .btn-darkgreen { background-color: #266B36; }
        .btn-darkred { background-color: #8B2626; }

        .status-box { margin-left: auto; background-color: #1e1c19; padding: 8px 15px; border-radius: 4px; font-size: 13px; font-weight: bold; color: #E0E0E0; border: 1px solid #363330; }

        .main-container { display: flex; align-items: center; justify-content: center; flex-grow: 1; width: 100%; gap: 15px; }
        .board-wrapper { position: relative; display: flex; box-shadow: 0 10px 30px rgba(0,0,0,0.6); border-radius: 4px; overflow: hidden; border: 4px solid #262421; background-size: cover; }
        
        #eval-bar { width: 14px; background-color: #2B2B2B; border-radius: 3px; display: flex; flex-direction: column; overflow: hidden; border: 1px solid #1C1C1C; height: 600px; }
        #eval-fill { width: 100%; background-color: #F0F0F0; transition: height 0.3s ease; }

        #board { display: grid; grid-template-columns: repeat(8, 75px); grid-template-rows: repeat(8, 75px); width: 600px; height: 600px; touch-action: none; }
        .square { width: 75px; height: 75px; display: flex; align-items: center; justify-content: center; cursor: pointer; position: relative; user-select: none; }
        
        .board-green .light { background-color: #EEEED2; }
        .board-green .dark { background-color: #769656; }
        .board-wood .light { background-color: #f0d9b5; }
        .board-wood .dark { background-color: #b58863; }
        .board-dark .light { background-color: #4A4D4F; }
        .board-dark .dark { background-color: #26292B; }

        .selected { background-color: rgba(246, 246, 105, 0.8) !important; }
        .highlight { background-color: rgba(186, 202, 43, 0.7) !important; }
        .legal-dot { width: 22px; height: 22px; background-color: rgba(0, 0, 0, 0.3); border-radius: 50%; position: absolute; pointer-events: none; }

        .piece { width: 68px; height: 68px; background-size: contain; background-repeat: no-repeat; background-position: center; pointer-events: none; }
        .drag-ghost { position: fixed; z-index: 50; transform: translate(-50%, -50%); }

        .side-panel { width: 280px; height: 600px; background-color: #262421; border-radius: 4px; border: 1px solid #363330; display: flex; flex-direction: column; overflow: hidden; box-shadow: 0 10px 30px rgba(0,0,0,0.6); }
        .side-header { background-color: #1e1c19; padding: 12px 15px; font-weight: bold; font-size: 14px; border-bottom: 1px solid #363330; color: #fff; display: flex; align-items: center; justify-content: space-between; }
        .move-history { flex-grow: 1; overflow-y: auto; padding: 10px; font-family: monospace; font-size: 13px; display: grid; grid-template-columns: 40px 1fr 1fr; gap: 4px; align-content: start; }
        .move-num { color: #888; padding: 4px; display: flex; align-items: center; }
        .move-item { padding: 4px 8px; border-radius: 3px; color: #ddd; background-color: #312e2b; display: flex; align-items: center; }
        .ai-stats-card { background-color: #1e1c19; padding: 12px 15px; border-top: 1px solid #363330; font-size: 12px; color: #bbb; display: flex; flex-direction: column; gap: 6px; }
        
        .modal { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.7); justify-content: center; align-items: center; z-index: 100; }
        .modal-content { background: #262421; padding: 25px; border-radius: 8px; width: 380px; max-height: 80vh; overflow-y: auto; display: flex; flex-direction: column; gap: 12px; border: 1px solid #444; }
        .modal-content h3 { margin: 0 0 5px 0; color: #fff; }
        .modal-content label { font-size: 13px; color: #aaa; font-weight: bold; }
        .modal-content select { width: 100%; }
    </style>
</head>
<body onload="poll()">

    <div class="top-bar">
        <button onclick="resetGame()">New Game</button>
        <button class="btn-purple" id="mode-btn" onclick="toggleMode()">Mode: vs AI</button>
        <button onclick="undoMove()">Undo Move</button>
        <button class="btn-blue" onclick="getHint()">Get Hint</button>
        <button onclick="openSettings()">Settings</button>
        <button class="btn-green" id="train-btn" onclick="toggleTraining()">Train</button>
        <button class="btn-darkred" id="zip-btn" onclick="toggleZipImport()">Pause Zips</button>
        <button class="btn-darkgreen" onclick="adjustElo(100)">Elo +100</button>
        <button class="btn-darkred" onclick="adjustElo(-100)">Elo -100</button>
        <div class="status-box" id="status-text">Loading status...</div>
        <button class="btn-red" onclick="window.close()">Exit</button>
    </div>

    <div class="main-container">
        <div id="eval-bar"><div id="eval-fill" style="height: 50%;"></div></div>
        <div class="board-wrapper" id="board-wrapper-div">
            <div id="board" class="board-green"></div>
        </div>
        <div class="side-panel">
            <div class="side-header">
                <span>Move History</span>
                <span id="games-trained-badge" style="font-size: 11px; background: #363330; padding: 2px 6px; border-radius: 3px; color: #81b64c;">Trained: 0</span>
            </div>
            <div class="move-history" id="move-history-container">
                <!-- moves rendered here -->
            </div>
            <div class="ai-stats-card" id="ai-stats-card">
                <div>🧠 Neural Games Trained: <span id="stat-games">0</span></div>
                <div>📚 Memory Positions: <span id="stat-positions">0</span></div>
                <div>📦 ZIP Import: <span id="stat-zip-status" style="color: #81b64c;">Active</span></div>
            </div>
        </div>
    </div>

    <div id="settings-modal" class="modal">
        <div class="modal-content">
            <h3>Settings, Modes & AI Intelligence</h3>
            <label>Search Depth (2 - 26):</label>
            <select id="depth-select">
                <script>
                    for(let i=2; i<=26; i++) document.write(`<option value="${i}">${i}</option>`);
                </script>
            </select>
            <label>Max Time per Move (seconds):</label>
            <input type="number" id="time-input" value="10.0" step="0.5" min="0">
            
            <label>Piece Style:</label>
            <select id="piece-select">
                <option value="alpha">alpha</option>
                <option value="classic">classic</option>
                <option value="3d_chesskid">3d_chesskid</option>
                <option value="3d_plastic">3d_plastic</option>
                <option value="3d_staunton">3d_staunton</option>
                <option value="3d_wood">3d_wood</option>
                <option value="8_bit">8_bit</option>
                <option value="8qetl">8qetl</option>
                <option value="bases">bases</option>
                <option value="book">book</option>
                <option value="bubblegum">bubblegum</option>
                <option value="ca09k">ca09k</option>
                <option value="cases">cases</option>
                <option value="club">club</option>
                <option value="condal">condal</option>
                <option value="dash">dash</option>
                <option value="ejgfv">ejgfv</option>
                <option value="game_room">game_room</option>
                <option value="glass">glass</option>
                <option value="gothic">gothic</option>
                <option value="graffiti">graffiti</option>
                <option value="icy_sea">icy_sea</option>
                <option value="light">light</option>
                <option value="lolz">lolz</option>
                <option value="luca">luca</option>
                <option value="marble">marble</option>
                <option value="maya">maya</option>
                <option value="metal">metal</option>
                <option value="modern">modern</option>
                <option value="nature">nature</option>
                <option value="neo_wood">neo_wood</option>
                <option value="neon">neon</option>
                <option value="newspaper">newspaper</option>
                <option value="ocean">ocean</option>
                <option value="sky">sky</option>
                <option value="space">space</option>
                <option value="tigers">tigers</option>
                <option value="tournament">tournament</option>
                <option value="vintage">vintage</option>
                <option value="wood">wood</option>
            </select>

            <label>Board Theme:</label>
            <select id="board-select">
                <option value="Chess.com Solid (Green)">Chess.com Solid (Green)</option>
                <option value="Classic Wood">Classic Wood</option>
                <option value="Dark Mode">Dark Mode</option>
                <option value="burled_wood">burled_wood</option>
                <option value="dark_wood">dark_wood</option>
                <option value="marble">marble</option>
                <option value="tournament">tournament</option>
                <option value="neon">neon</option>
                <option value="glass">glass</option>
                <option value="graffiti">graffiti</option>
                <option value="icy_sea">icy_sea</option>
                <option value="newspaper">newspaper</option>
                <option value="ocean">ocean</option>
                <option value="sky">sky</option>
                <option value="space">space</option>
                <option value="stone">stone</option>
                <option value="walnut">walnut</option>
            </select>
            <button class="btn-green" onclick="saveSettings()">Save & Apply</button>
            <button onclick="closeSettings()">Close</button>
        </div>
    </div>

    <script>
        let view = null;              // latest state from the server
        let selectedSquare = null;
        let drag = null;              // {from, ghost, wasSelected}
        let isProcessingMove = false;
        let requestCount = 0, appliedRequest = 0;
        let lastDrawn = '';

        async function fetchState() {
            const id = ++requestCount;
            try {
                let res = await fetch('/state', {cache: 'no-store'});
                let data = await res.json();
                // Ignore replies that arrive late or while a move is being sent
                if (id < appliedRequest || isProcessingMove) return;
                appliedRequest = id;
                view = data;
                if (selectedSquare && !view.legal_moves[selectedSquare]) selectedSquare = null;
                draw();
            } catch (err) {
                console.error("Failed to fetch state:", err);
            }
        }

        // One request at a time: the next starts 300ms after the previous one finishes
        async function poll() {
            await fetchState();
            setTimeout(poll, 300);
        }

        function targetsFor(sq) {
            return (view && sq && view.legal_moves[sq]) || [];
        }

        function draw() {
            if (!view) return;
            document.getElementById('status-text').innerText = view.status;
            document.getElementById('mode-btn').innerText = "Mode: " + view.game_mode;

            let trainBtn = document.getElementById('train-btn');
            if (view.is_training) {
                trainBtn.innerText = view.is_paused ? "Resume" : "Pause Training";
                trainBtn.className = view.is_paused ? "btn-darkred" : "btn-red";
            } else {
                trainBtn.innerText = "Train";
                trainBtn.className = "btn-green";
            }

            let zipBtn = document.getElementById('zip-btn');
            if (view.is_zip_import_paused) {
                zipBtn.innerText = "Resume Zips";
                zipBtn.className = "btn-green";
            } else {
                zipBtn.innerText = "Pause Zips";
                zipBtn.className = "btn-darkred";
            }
            updateEvalBar(view.eval_score, view.is_black_perspective);

            // Render move history & stats
            if (view.move_history) {
                let mhContainer = document.getElementById('move-history-container');
                let html = '';
                for (let i = 0; i < view.move_history.length; i += 2) {
                    let moveNum = Math.floor(i / 2) + 1;
                    let whiteMove = view.move_history[i] || '';
                    let blackMove = view.move_history[i+1] || '';
                    html += `<div class="move-num">${moveNum}.</div><div class="move-item">${whiteMove}</div><div class="move-item">${blackMove}</div>`;
                }
                mhContainer.innerHTML = html;
                mhContainer.scrollTop = mhContainer.scrollHeight;
            }
            if (view.games_trained !== undefined) {
                document.getElementById('games-trained-badge').innerText = `Trained: ${view.games_trained}`;
                document.getElementById('stat-games').innerText = view.games_trained;
            }
            if (view.memory_positions !== undefined) {
                document.getElementById('stat-positions').innerText = view.memory_positions;
            }
            if (view.is_zip_import_paused !== undefined) {
                let zipStatusEl = document.getElementById('stat-zip-status');
                if (zipStatusEl) {
                    zipStatusEl.innerText = view.is_zip_import_paused ? "Paused" : "Active";
                    zipStatusEl.style.color = view.is_zip_import_paused ? "#a83232" : "#81b64c";
                }
            }

            // Rebuild the board only when something visible changed (stops the flicker)
            let key = JSON.stringify([view.board_array, view.last_move, view.is_black_perspective,
                view.piece_set, view.board_style, selectedSquare, targetsFor(selectedSquare), drag && drag.from]);
            if (key !== lastDrawn) {
                lastDrawn = key;
                renderBoard(view.board_array, view.last_move, view.is_black_perspective, view.piece_set, view.board_style);
            }
        }

        function renderBoard(arr, lastMove, isBlackPerspective, pieceSet, boardStyle) {
            const boardDiv = document.getElementById('board');
            const wrapperDiv = document.getElementById('board-wrapper-div');
            const legalTargets = targetsFor(selectedSquare);
            
            boardDiv.innerHTML = '';

            if (boardStyle === "Chess.com Solid (Green)") {
                boardDiv.className = "board-green";
                wrapperDiv.style.backgroundImage = "";
            } else if (boardStyle === "Classic Wood") {
                boardDiv.className = "board-wood";
                wrapperDiv.style.backgroundImage = "";
            } else if (boardStyle === "Dark Mode") {
                boardDiv.className = "board-dark";
                wrapperDiv.style.backgroundImage = "";
            } else {
                boardDiv.className = "";
                wrapperDiv.style.backgroundImage = `url('/textures/boards/${boardStyle}.png')`;
            }

            let rows = isBlackPerspective ? [7,6,5,4,3,2,1,0] : [0,1,2,3,4,5,6,7];
            let cols = isBlackPerspective ? [7,6,5,4,3,2,1,0] : [0,1,2,3,4,5,6,7];

            for (let r of rows) {
                for (let c of cols) {
                    let sqDiv = document.createElement('div');
                    let isLight = (r + c) % 2 === 0;
                    let squareName = String.fromCharCode(97 + c) + (8 - r);
                    
                    sqDiv.className = `square ${boardStyle.includes('Solid') || boardStyle.includes('Classic') || boardStyle.includes('Dark') ? (isLight ? 'light' : 'dark') : ''}`;
                    sqDiv.dataset.square = squareName;
                    if (selectedSquare === squareName) sqDiv.classList.add('selected');
                    if (lastMove && lastMove.includes(squareName)) sqDiv.classList.add('highlight');

                    if (legalTargets.includes(squareName)) {
                        let dot = document.createElement('div');
                        dot.className = 'legal-dot';
                        sqDiv.appendChild(dot);
                    }

                    let piece = arr[r][c];
                    if (piece) {
                        let pieceDiv = document.createElement('div');
                        pieceDiv.className = 'piece';
                        let colorCode = piece === piece.toUpperCase() ? 'w' : 'b';
                        let pieceName = piece.toLowerCase();
                        pieceDiv.style.backgroundImage = `url('/textures/pieces/${pieceSet}/${colorCode}${pieceName}.png')`;
                        if (drag && drag.from === squareName) pieceDiv.style.opacity = '0.3';
                        sqDiv.appendChild(pieceDiv);
                    }

                    boardDiv.appendChild(sqDiv);
                }
            }
        }

        // --- Drag and drop (click-then-click still works too) ---
        function squareAt(x, y) {
            let el = document.elementFromPoint(x, y);
            let sqDiv = el && el.closest('#board .square');
            return sqDiv ? sqDiv.dataset.square : null;
        }

        function moveGhost(e) {
            drag.ghost.style.left = e.clientX + 'px';
            drag.ghost.style.top = e.clientY + 'px';
        }

        function endDrag() {
            if (drag) drag.ghost.remove();
            drag = null;
        }

        document.getElementById('board').addEventListener('pointerdown', e => {
            let sqDiv = e.target.closest('.square');
            if (e.button !== 0 || !sqDiv || !view || isProcessingMove) return;
            e.preventDefault();
            let sq = sqDiv.dataset.square;

            if (targetsFor(selectedSquare).includes(sq)) {
                submitMove(selectedSquare, sq);
                return;
            }
            if (!view.legal_moves[sq]) {       // not a piece you can move right now
                selectedSquare = null;
                draw();
                return;
            }
            endDrag();
            let ghost = sqDiv.querySelector('.piece').cloneNode();
            ghost.classList.add('drag-ghost');
            document.body.appendChild(ghost);
            drag = {from: sq, ghost: ghost, wasSelected: selectedSquare === sq};
            selectedSquare = sq;
            moveGhost(e);
            draw();
        });

        document.addEventListener('pointermove', e => { if (drag) moveGhost(e); });

        document.addEventListener('pointerup', e => {
            if (!drag) return;
            let from = drag.from, wasSelected = drag.wasSelected;
            let to = squareAt(e.clientX, e.clientY);
            endDrag();
            if (targetsFor(from).includes(to)) {
                submitMove(from, to);
            } else {
                if (to === from && wasSelected) selectedSquare = null;
                draw();
            }
        });

        document.addEventListener('pointercancel', () => { endDrag(); draw(); });

        function updateEvalBar(score, isBlackPerspective) {
            let ratio = 50 + (score * 5);
            ratio = Math.max(5, Math.min(95, ratio));
            if (isBlackPerspective) ratio = 100 - ratio;
            document.getElementById('eval-fill').style.height = ratio + '%';
        }

        async function submitMove(fromSq, toSq) {
            if (isProcessingMove) return;
            isProcessingMove = true;
            selectedSquare = null;

            // Show the piece on its new square right away so it doesn't snap back
            const cell = sq => [8 - Number(sq[1]), sq.charCodeAt(0) - 97];
            let [fr, fc] = cell(fromSq), [tr, tc] = cell(toSq);
            view.board_array[tr][tc] = view.board_array[fr][fc];
            view.board_array[fr][fc] = '';
            view.last_move = fromSq + toSq;
            view.legal_moves = {};
            draw();

            try {
                await fetch('/move', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({move: fromSq + toSq})
                });
            } finally {
                isProcessingMove = false;
                appliedRequest = ++requestCount;   // drop replies requested before the move
                fetchState();
            }
        }

        async function resetGame() {
            selectedSquare = null;
            await fetch('/reset', {method: 'POST'});
            fetchState();
        }

        async function toggleMode() {
            await fetch('/toggle_mode', {method: 'POST'});
            fetchState();
        }

        async function undoMove() {
            selectedSquare = null;
            await fetch('/undo', {method: 'POST'});
            fetchState();
        }

        async function getHint() {
            let res = await fetch('/hint');
            let data = await res.json();
            if (data.hint) alert("Recommended Move: " + data.hint);
        }

        async function toggleTraining() {
            await fetch('/toggle_training', {method: 'POST'});
            fetchState();
        }

        async function toggleZipImport() {
            await fetch('/toggle_zip_import', {method: 'POST'});
            fetchState();
        }

        async function adjustElo(amount) {
            await fetch('/adjust_elo', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({amount: amount})
            });
            fetchState();
        }

        function openSettings() {
            if (view) {
                document.getElementById('depth-select').value = view.search_depth;
                document.getElementById('time-input').value = view.search_time;
                document.getElementById('piece-select').value = view.piece_set;
                document.getElementById('board-select').value = view.board_style;
            }
            document.getElementById('settings-modal').style.display = 'flex';
        }
        function closeSettings() { document.getElementById('settings-modal').style.display = 'none'; }

        async function saveSettings() {
            let depth = document.getElementById('depth-select').value;
            let timeVal = document.getElementById('time-input').value;
            let pieceSet = document.getElementById('piece-select').value;
            let boardStyle = document.getElementById('board-select').value;
            
            await fetch('/settings', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({search_depth: parseInt(depth), search_time: parseFloat(timeVal), piece_set: pieceSet, board_style: boardStyle})
            });
            closeSettings();
            fetchState();
        }
    </script>
</body>
</html>
"""

def get_board_array(b):
    arr = []
    for r in range(8):
        row = []
        for c in range(8):
            sq = chess.square(c, 7 - r)
            piece = b.piece_at(sq)
            row.append(piece.symbol() if piece else '')
        arr.append(row)
    return arr

def background_training_loop():
    global is_training, is_paused
    g = 0
    while is_training:
        while is_paused:
            time.sleep(0.1)
            if not is_training: break
        if not is_training: break
        
        try:
            g += 1
            sim_board = chess.Board()
            game_moves = []
            moves_count = 0
            while not sim_board.is_game_over() and moves_count < 40 and is_training:
                legal = list(sim_board.legal_moves)
                if not legal: break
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
            if g % 2 == 0:
                NEURAL_NET.save()
                save_memory(AI_MEMORY)
        except Exception as e:
            print(f"[Training Error] {e}")
        time.sleep(0.1)
    NEURAL_NET.save()
    save_memory(AI_MEMORY)

def training_blocks_play():
    return is_training and not is_paused

def is_ai_turn(b):
    return game_mode == "AI" and b.turn != player_color

def position_changed():
    """Call with board_lock held after any change to `board`."""
    global position_id
    position_id += 1
    if is_ai_turn(board) and not board.is_game_over():
        # The search pushes and pops moves as it thinks, so it gets its own copy
        threading.Thread(target=run_ai_turn, args=(board.copy(), position_id), daemon=True).start()

def run_ai_turn(search_board, started_at):
    """Runs the AI search in a background thread, then plays only the chosen move."""
    try:
        move = get_best_move(search_board, time_limit=search_time, max_depth=search_depth)
    except Exception as e:
        print(f"[AI Error] {e}")
        return
    with board_lock:
        # Skip if you hit New Game / Undo / Mode while it was thinking
        if move and started_at == position_id:
            board.push(move)
            position_changed()

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/state')
def state():
    # Read from a copy: even checks like is_game_over() can push/pop moves internally
    with board_lock:
        snapshot = board.copy()
        is_black = (game_mode == "AI" and player_color == chess.BLACK)
        ai_turn = is_ai_turn(snapshot)
    
    base_elo = 800
    depth_bonus = (search_depth - 3) * 70
    training_bonus = min(600, int(NEURAL_NET.games_trained / 15))
    memory_bonus = min(300, (len(AI_MEMORY["positions"]) + len(AI_MEMORY["moves"])) * 2)
    est_elo = max(400, base_elo + depth_bonus + training_bonus + memory_bonus + manual_elo_offset)

    turn_text = "AI is thinking..." if ai_turn else "Your Turn"
    status_text = f"{turn_text} | Est. Elo: {est_elo} (Depth: {search_depth}/26, Training: {NEURAL_NET.games_trained})"
    if is_training:
        status_text = f"Smart Training: Game {NEURAL_NET.games_trained} | Est. Elo: {est_elo}"
    game_over = snapshot.is_game_over()
    if game_over:
        status_text = f"Game Over: {snapshot.result()}"

    # Which pieces you may move right now, and where to
    legal = {}
    if not (game_over or ai_turn or training_blocks_play()):
        for m in snapshot.legal_moves:
            legal.setdefault(chess.square_name(m.from_square), []).append(chess.square_name(m.to_square))

    eval_score = evaluate_board(snapshot, use_nn=True) / 100.0
    last_move_str = snapshot.peek().uci() if snapshot.move_stack else None

    move_san_list = []
    temp_b = chess.Board()
    for m in snapshot.move_stack:
        move_san_list.append(temp_b.san(m))
        temp_b.push(m)

    return jsonify({
        'fen': snapshot.fen(),
        'board_array': get_board_array(snapshot),
        'legal_moves': legal,
        'status': status_text,
        'eval_score': eval_score,
        'last_move': last_move_str,
        'game_mode': game_mode,
        'search_depth': search_depth,
        'search_time': search_time,
        'is_black_perspective': is_black,
        'is_training': is_training,
        'is_paused': is_paused,
        'is_zip_import_paused': is_zip_import_paused,
        'piece_set': current_piece_set,
        'board_style': current_board_style,
        'move_history': move_san_list,
        'games_trained': NEURAL_NET.games_trained,
        'memory_positions': len(AI_MEMORY["positions"])
    })

@app.route('/move', methods=['POST'])
def player_move():
    data = request.json
    with board_lock:
        # No moving while the AI is thinking
        if training_blocks_play() or is_ai_turn(board): return jsonify({'success': False})
        try:
            move_str = data.get('move')
            move = chess.Move.from_uci(move_str)
            if move not in board.legal_moves:
                move = chess.Move.from_uci(move_str + 'q')
                if move not in board.legal_moves:
                    return jsonify({'success': False})
        except Exception:
            return jsonify({'success': False})
        board.push(move)
        position_changed()
    return jsonify({'success': True})

@app.route('/hint')
def hint_route():
    with board_lock:
        if board.is_game_over() or is_ai_turn(board):
            return jsonify({'hint': None})
        search_board = board.copy()
        started_at = position_id
    best_move = get_best_move(search_board, time_limit=search_time, max_depth=search_depth)
    if not best_move or started_at != position_id:
        return jsonify({'hint': None})
    return jsonify({'hint': best_move.uci()})

@app.route('/undo', methods=['POST'])
def undo_route():
    with board_lock:
        if training_blocks_play(): return jsonify({'success': False})
        # In AI mode there is nothing to undo until you have made a move yourself
        first_own_ply = 1 if (game_mode == "AI" and player_color == chess.BLACK) else 0
        if len(board.move_stack) > first_own_ply:
            board.pop()
            while is_ai_turn(board):    # also take back the move before the AI's reply
                board.pop()
            position_changed()
    return jsonify({'success': True})

@app.route('/reset', methods=['POST'])
def reset():
    global player_color
    with board_lock:
        if training_blocks_play(): return jsonify({'success': False})
        player_color = random.choice([chess.WHITE, chess.BLACK]) if game_mode == "AI" else chess.WHITE
        board.reset()
        position_changed()
    return jsonify({'success': True})

@app.route('/toggle_mode', methods=['POST'])
def toggle_mode():
    global game_mode
    with board_lock:
        if game_mode == "AI": game_mode = "PvP"
        elif game_mode == "PvP": game_mode = "Manual Training"
        else: game_mode = "AI"
        board.reset()
        position_changed()
    return jsonify({'success': True})

@app.route('/toggle_training', methods=['POST'])
def toggle_training():
    global is_training, is_paused
    if not is_training:
        is_training = True
        is_paused = False
        threading.Thread(target=background_training_loop, daemon=True).start()
    else:
        is_paused = not is_paused
    return jsonify({'success': True})

@app.route('/toggle_zip_import', methods=['POST'])
def toggle_zip_import():
    global is_zip_import_paused
    is_zip_import_paused = not is_zip_import_paused
    return jsonify({'success': True, 'is_zip_import_paused': is_zip_import_paused})

@app.route('/adjust_elo', methods=['POST'])
def adjust_elo():
    global manual_elo_offset, search_depth
    data = request.json
    manual_elo_offset += data.get('amount', 0)
    search_depth = max(2, min(26, search_depth + (1 if data.get('amount', 0) > 0 else -1)))
    return jsonify({'success': True})

@app.route('/settings', methods=['POST'])
def settings():
    global search_depth, search_time, current_piece_set, current_board_style
    data = request.json
    if 'search_depth' in data: search_depth = int(data['search_depth'])
    if 'search_time' in data: search_time = float(data['search_time'])
    if 'piece_set' in data: current_piece_set = data['piece_set']
    if 'board_style' in data: current_board_style = data['board_style']
    return jsonify({'success': True})

if __name__ == '__main__':
    print("[Server] Starting Chess.com Neural Web GUI at http://127.0.0.1:5000 (Live Reloading & Zip Detection Enabled)")
    app.run(host='127.0.0.1', port=5000, debug=True)