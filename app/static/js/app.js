import {
  STATUS,
  buildCellClassName,
  isValidSavedGame,
  keyToDirection,
} from "./ui_helpers.js";

const STORAGE_KEY = "game_state";
const REQUEST_TIMEOUT_MS = 5000;

const state = {
  game: {
    board: [],
    score: 0,
    status: STATUS.IN_PROGRESS,
  },
  suggestion: {
    move: null,
    explanation: null,
  },
  loading: false,
};

const elements = {};

document.addEventListener("DOMContentLoaded", async () => {
  cacheElements();
  bindEvents();
  await initializeGame();
});

function cacheElements() {
  elements.board = document.getElementById("board");
  elements.scoreValue = document.getElementById("score-value");
  elements.gameMessage = document.getElementById("game-message");
  elements.suggestionMove = document.getElementById("suggestion-move");
  elements.suggestionExplanation = document.getElementById("suggestion-explanation");
  elements.newGameButton = document.getElementById("new-game-button");
  elements.suggestButton = document.getElementById("suggest-button");
}

function bindEvents() {
  elements.newGameButton.addEventListener("click", () => {
    startNewGame();
  });

  elements.suggestButton.addEventListener("click", () => {
    requestSuggestion();
  });

  window.addEventListener("keydown", (event) => {
    if (event.repeat) {
      return;
    }

    const direction = keyToDirection(event.key);
    if (!direction) {
      return;
    }

    event.preventDefault();
    applyMove(direction);
  });
}

async function initializeGame() {
  const savedGame = loadSavedGame();

  if (savedGame) {
    state.game = savedGame;
    render();
    return;
  }

  await startNewGame();
}

async function startNewGame() {
  if (state.loading) {
    return;
  }

  setLoading(true);

  try {
    const game = await postJSON("/api/game/new", {});
    updateGameState(game);
  } catch (error) {
    handleError(error, "Unable to start a new game.");
  } finally {
    setLoading(false);
  }
}

async function applyMove(direction) {
  if (state.loading) {
    return;
  }

  if (!canAcceptMoves()) {
    return;
  }

  setLoading(true);

  try {
    const result = await postJSON("/api/game/move", {
      board: state.game.board,
      direction,
      score: state.game.score,
    });
    updateGameState(result);
  } catch (error) {
    handleError(error, "Unable to apply the requested move.");
  } finally {
    setLoading(false);
  }
}

async function requestSuggestion() {
  if (state.loading) {
    return;
  }

  if (!state.game.board.length) {
    return;
  }

  setLoading(true);

  try {
    const suggestion = await postJSON("/api/game/suggest", {
      board: state.game.board,
    });
    state.suggestion = {
      move: suggestion.move,
      explanation: suggestion.explanation,
    };
    render();
  } catch (error) {
    handleError(error, "Unable to retrieve a suggestion.");
  } finally {
    setLoading(false);
  }
}

async function postJSON(url, payload) {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => {
    controller.abort();
  }, REQUEST_TIMEOUT_MS);

  const response = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
    signal: controller.signal,
  }).finally(() => {
    window.clearTimeout(timeoutId);
  });

  if (!response.ok) {
    throw new Error(`Request failed with status ${response.status}`);
  }

  return response.json();
}

function updateGameState(nextGame) {
  clearSuggestion();
  state.game = {
    board: nextGame.board,
    score: nextGame.score,
    status: nextGame.status,
  };
  saveGameState();
  render();
}

function render() {
  renderBoard();
  renderMeta();
  renderGameMessage();
  renderSuggestion();
  renderControls();
}

function renderBoard() {
  elements.board.replaceChildren();

  for (const row of state.game.board) {
    for (const cellValue of row) {
      const cell = document.createElement("div");
      cell.className = buildCellClassName(cellValue);
      cell.textContent = cellValue === null ? "" : String(cellValue);
      elements.board.appendChild(cell);
    }
  }
}

function renderMeta() {
  elements.scoreValue.textContent = String(state.game.score);
}

function renderGameMessage() {
  if (state.game.status === STATUS.WON) {
    elements.gameMessage.textContent = "You win";
    return;
  }

  if (state.game.status === STATUS.LOST) {
    elements.gameMessage.textContent = "Game over";
    return;
  }

  elements.gameMessage.textContent = "";
}

function renderSuggestion() {
  if (!state.suggestion.move) {
    elements.suggestionMove.textContent = "No suggestion";
    elements.suggestionExplanation.textContent = state.suggestion.explanation || "";
    return;
  }

  elements.suggestionMove.textContent = `Suggested: ${state.suggestion.move.toUpperCase()}`;
  elements.suggestionExplanation.textContent =
    state.suggestion.explanation || "No explanation returned.";
}

function renderControls() {
  elements.newGameButton.disabled = false;
  elements.suggestButton.disabled = !state.game.board.length;
}

function canAcceptMoves() {
  if (state.loading) {
    return false;
  }

  return state.game.status === STATUS.IN_PROGRESS;
}

function clearSuggestion() {
  state.suggestion = {
    move: null,
    explanation: null,
  };
}

function saveGameState() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state.game));
}

function loadSavedGame() {
  const raw = localStorage.getItem(STORAGE_KEY);
  if (!raw) {
    return null;
  }

  try {
    const parsed = JSON.parse(raw);
    if (!isValidSavedGame(parsed)) {
      localStorage.removeItem(STORAGE_KEY);
      return null;
    }

    return parsed;
  } catch (error) {
    localStorage.removeItem(STORAGE_KEY);
    return null;
  }
}

function setLoading(isLoading) {
  state.loading = isLoading;
  renderControls();
}

function handleError(error, fallbackMessage) {
  console.error(error);
  state.suggestion = {
    move: null,
    explanation: fallbackMessage,
  };
  render();
}
