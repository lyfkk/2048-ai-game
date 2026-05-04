import {
  STATUS,
  buildCellClassName,
  isValidSavedGame,
  keyToDirection,
} from "./ui_helpers.js";
import { SoundManager, deriveMergeValuesFromScoreGain } from "./sound.js";

const STORAGE_KEY = "game_state";
const REQUEST_TIMEOUT_MS = 5000;
const TOAST_DURATION_MS = 2000;
const HINT_BANNER_DURATION_MS = 3000;
const MILESTONES = [256, 512, 1024, 2048];
const MILESTONE_MESSAGES = {
  256: "Nice! You reached 256!",
  512: "Great! 512 unlocked!",
  1024: "Excellent! 1024 unlocked!",
  2048: "Amazing! You reached 2048!",
};

const soundManager = new SoundManager();

const state = {
  game: {
    board: [],
    score: 0,
    status: STATUS.IN_PROGRESS,
  },
  previewBoard: null,
  previewDirection: null,
  previewRequestId: 0,
  suggestion: {
    move: null,
    explanation: null,
    isVisible: false,
    timeoutId: null,
  },
  gameOver: {
    isOpen: false,
  },
  toast: {
    message: "",
    isVisible: false,
    timeoutId: null,
  },
  loading: false,
  suggestionLoading: false,
  milestonesSeen: [],
};

const elements = {};

document.addEventListener("DOMContentLoaded", async () => {
  cacheElements();
  bindEvents();
  soundManager.preload();
  await initializeGame();
});

function cacheElements() {
  elements.boardWrap = document.querySelector(".board-wrap");
  elements.board = document.getElementById("board");
  elements.previewBoard = document.getElementById("preview-board");
  elements.previewButtons = Array.from(document.querySelectorAll("[data-preview-direction]"));
  elements.scoreValue = document.getElementById("score-value");
  elements.gameMessage = document.getElementById("game-message");
  elements.milestoneToast = document.getElementById("milestone-toast");
  elements.gameOverModal = document.getElementById("game-over-modal");
  elements.gameOverScore = document.getElementById("game-over-score");
  elements.restartGameButton = document.getElementById("restart-game-button");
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

  elements.restartGameButton.addEventListener("click", () => {
    startNewGame();
  });

  for (const button of elements.previewButtons) {
    const { previewDirection } = button.dataset;

    button.addEventListener("mouseenter", () => {
      showMovePreview(previewDirection);
    });
    button.addEventListener("mouseleave", (event) => {
      if (isPreviewControl(event.relatedTarget)) {
        return;
      }
      clearPreview();
    });
    button.addEventListener("focus", () => {
      showMovePreview(previewDirection);
    });
    button.addEventListener("blur", (event) => {
      if (isPreviewControl(event.relatedTarget)) {
        return;
      }
      clearPreview();
    });
  }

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
    syncMilestonesSeen(savedGame.board);
    state.gameOver.isOpen = savedGame.status === STATUS.LOST;
    render();
    return;
  }

  await startNewGame();
}

async function startNewGame() {
  if (state.loading) {
    return;
  }

  clearPreview();
  setLoading(true);

  try {
    const game = await postJSON("/api/game/new", {});
    updateGameState(game, { resetMilestones: true });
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

  clearPreview();
  setLoading(true);

  try {
    const previousScore = state.game.score;
    const result = await postJSON("/api/game/move", {
      board: state.game.board,
      direction,
      score: state.game.score,
    });
    playMoveSounds(result, previousScore);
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

  state.suggestionLoading = true;
  clearPreview();
  renderControls();
  setLoading(true);

  try {
    const suggestion = await postJSON("/api/game/suggest", {
      board: state.game.board,
    });
    showHintBanner({
      move: suggestion.move,
      explanation: suggestion.explanation,
    });
  } catch (error) {
    handleSuggestionError(error, "Unable to retrieve a suggestion.");
  } finally {
    state.suggestionLoading = false;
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

function updateGameState(nextGame, options = {}) {
  const { resetMilestones = false } = options;

  clearPreview({ shouldRender: false });
  clearSuggestion();

  if (resetMilestones) {
    resetMilestonesSeen();
    hideToast();
    closeGameOverModal();
  }

  state.game = {
    board: nextGame.board,
    score: nextGame.score,
    status: nextGame.status,
  };
  updateMilestones(nextGame.board, { suppressToast: resetMilestones });

  if (nextGame.status === STATUS.LOST) {
    openGameOverModal(nextGame.score);
  } else {
    closeGameOverModal();
  }

  saveGameState();
  render();
}

function playMoveSounds(moveResult, previousScore) {
  if (!moveResult.changed) {
    return;
  }

  soundManager.playMove();

  const scoreGain = moveResult.score - previousScore;
  const mergeValues = deriveMergeValuesFromScoreGain(scoreGain);
  soundManager.playMergeSequence(mergeValues);
}

function render() {
  renderBoard();
  renderMeta();
  renderGameMessage();
  renderHintBanner();
  renderToast();
  renderGameOverModal();
  renderControls();
}

function renderBoard() {
  populateBoard(elements.board, state.game.board);
  renderPreviewBoard();
}

function renderMeta() {
  elements.scoreValue.textContent = String(state.game.score);
}

function renderGameMessage() {
  if (state.game.status === STATUS.WON) {
    elements.gameMessage.hidden = false;
    elements.gameMessage.textContent = "You win";
    return;
  }

  elements.gameMessage.hidden = true;
  elements.gameMessage.textContent = "";
}

function renderHintBanner() {
  if (!state.suggestion.isVisible) {
    removeHintPopup();
    return;
  }

  const hintPopup = ensureHintPopup();
  const hintMove = hintPopup.querySelector("[data-role='hint-move']");
  const hintExplanation = hintPopup.querySelector("[data-role='hint-explanation']");

  hintMove.textContent = state.suggestion.move
    ? `Best move: ${state.suggestion.move.toUpperCase()}`
    : "";
  hintExplanation.textContent = state.suggestion.explanation || "";
}

function renderToast() {
  elements.milestoneToast.hidden = !state.toast.isVisible;
  elements.milestoneToast.textContent = state.toast.message;
}

function renderGameOverModal() {
  elements.gameOverModal.hidden = !state.gameOver.isOpen;
  elements.gameOverScore.textContent = String(state.game.score);
}

function renderControls() {
  elements.newGameButton.disabled = false;
  elements.suggestButton.disabled = !state.game.board.length || state.suggestionLoading;
  elements.suggestButton.textContent = state.suggestionLoading
    ? "Getting hint..."
    : "Get Hint";
  const previewsEnabled = canPreviewMoves();

  for (const button of elements.previewButtons) {
    button.disabled = !previewsEnabled;
  }
}

function canAcceptMoves() {
  if (state.loading) {
    return false;
  }

  if (state.gameOver.isOpen) {
    return false;
  }

  return state.game.status === STATUS.IN_PROGRESS;
}

function canPreviewMoves() {
  return state.game.board.length > 0 && canAcceptMoves();
}

function isPreviewControl(candidate) {
  return Boolean(candidate?.closest?.("[data-preview-direction]"));
}

function boardsEqual(leftBoard, rightBoard) {
  if (leftBoard === rightBoard) {
    return true;
  }

  if (!Array.isArray(leftBoard) || !Array.isArray(rightBoard)) {
    return false;
  }

  return leftBoard.every((row, rowIndex) =>
    row.every((cellValue, cellIndex) => cellValue === rightBoard[rowIndex]?.[cellIndex]),
  );
}

function clearSuggestion() {
  if (state.suggestion.timeoutId !== null) {
    window.clearTimeout(state.suggestion.timeoutId);
  }

  state.suggestion = {
    move: null,
    explanation: null,
    isVisible: false,
    timeoutId: null,
  };
}

function showHintBanner(suggestion) {
  if (state.suggestion.timeoutId !== null) {
    window.clearTimeout(state.suggestion.timeoutId);
  }

  state.suggestion = {
    move: suggestion.move ?? null,
    explanation: suggestion.explanation ?? null,
    isVisible: true,
    timeoutId: window.setTimeout(() => {
      clearSuggestion();
      renderHintBanner();
    }, HINT_BANNER_DURATION_MS),
  };
  render();
}

function openGameOverModal(score) {
  state.gameOver = {
    isOpen: true,
    score,
  };
}

function closeGameOverModal() {
  state.gameOver = {
    isOpen: false,
    score: state.game.score,
  };
}

function showToast(message) {
  if (state.toast.timeoutId !== null) {
    window.clearTimeout(state.toast.timeoutId);
  }

  state.toast.message = message;
  state.toast.isVisible = true;
  state.toast.timeoutId = window.setTimeout(() => {
    hideToast();
    renderToast();
  }, TOAST_DURATION_MS);
}

function hideToast() {
  if (state.toast.timeoutId !== null) {
    window.clearTimeout(state.toast.timeoutId);
  }

  state.toast = {
    message: "",
    isVisible: false,
    timeoutId: null,
  };
}

function updateMilestones(board, options = {}) {
  const { suppressToast = false } = options;
  const reachedMilestones = MILESTONES.filter((milestone) => hasTile(board, milestone));
  const newlyReached = reachedMilestones.filter(
    (milestone) => !state.milestonesSeen.includes(milestone),
  );

  state.milestonesSeen = reachedMilestones;

  if (suppressToast || newlyReached.length === 0) {
    return;
  }

  const latestMilestone = newlyReached[newlyReached.length - 1];
  showToast(MILESTONE_MESSAGES[latestMilestone]);
}

function syncMilestonesSeen(board) {
  state.milestonesSeen = MILESTONES.filter((milestone) => hasTile(board, milestone));
}

function resetMilestonesSeen() {
  state.milestonesSeen = [];
}

function hasTile(board, targetValue) {
  return board.some((row) => row.includes(targetValue));
}

function saveGameState() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state.game));
}

function populateBoard(boardElement, board) {
  boardElement.replaceChildren();

  for (const row of board) {
    for (const cellValue of row) {
      const cell = document.createElement("div");
      cell.className = buildCellClassName(cellValue);
      cell.textContent = cellValue === null ? "" : String(cellValue);
      boardElement.appendChild(cell);
    }
  }
}

function renderPreviewBoard() {
  const isVisible = Array.isArray(state.previewBoard);
  syncPreviewButtonState();

  if (!isVisible) {
    elements.previewBoard.hidden = true;
    elements.previewBoard.replaceChildren();
    return;
  }

  populateBoard(elements.previewBoard, state.previewBoard);
  elements.previewBoard.hidden = false;
}

function syncPreviewButtonState() {
  for (const button of elements.previewButtons) {
    const isActive =
      Array.isArray(state.previewBoard) &&
      button.dataset.previewDirection === state.previewDirection;
    button.classList.toggle("is-preview-active", isActive);
  }
}

function clearPreview(options = {}) {
  const { shouldRender = true } = options;

  state.previewBoard = null;
  state.previewDirection = null;
  state.previewRequestId += 1;

  if (shouldRender) {
    renderPreviewBoard();
  }
}

async function showMovePreview(direction) {
  if (!canPreviewMoves()) {
    clearPreview();
    return;
  }

  const nextRequestId = state.previewRequestId + 1;
  state.previewBoard = null;
  state.previewDirection = direction;
  state.previewRequestId = nextRequestId;
  renderPreviewBoard();

  try {
    const preview = await postJSON("/preview", {
      board: state.game.board,
      direction,
    });

    if (state.previewRequestId !== nextRequestId || state.previewDirection !== direction) {
      return;
    }

    if (boardsEqual(preview.board, state.game.board)) {
      clearPreview();
      return;
    }

    state.previewBoard = preview.board;
    state.previewDirection = direction;
    renderPreviewBoard();
  } catch (error) {
    if (state.previewRequestId === nextRequestId) {
      clearPreview();
    }
    console.error(error);
  }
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
}

function handleSuggestionError(error, fallbackMessage) {
  console.error(error);
  showHintBanner({
    move: null,
    explanation: fallbackMessage,
  });
}

function ensureHintPopup() {
  let hintPopup = elements.boardWrap.querySelector(".hint-popup");
  if (hintPopup) {
    return hintPopup;
  }

  hintPopup = document.createElement("div");
  hintPopup.className = "hint-popup";

  const hintMove = document.createElement("p");
  hintMove.className = "floating-title";
  hintMove.dataset.role = "hint-move";

  const hintExplanation = document.createElement("p");
  hintExplanation.className = "floating-copy";
  hintExplanation.dataset.role = "hint-explanation";

  hintPopup.append(hintMove, hintExplanation);
  elements.boardWrap.appendChild(hintPopup);
  return hintPopup;
}

function removeHintPopup() {
  const hintPopup = elements.boardWrap.querySelector(".hint-popup");
  if (hintPopup) {
    hintPopup.remove();
  }
}
