const STATUS = {
  IN_PROGRESS: "in_progress",
  WON: "won",
  LOST: "lost",
};

function keyToDirection(key) {
  const map = {
    ArrowUp: "up",
    ArrowDown: "down",
    ArrowLeft: "left",
    ArrowRight: "right",
  };

  return map[key] || null;
}

function formatStatus(status) {
  return status.split("_").join(" ").toUpperCase();
}

function isValidSavedGame(candidate) {
  if (!candidate || typeof candidate !== "object") {
    return false;
  }

  if (!Array.isArray(candidate.board) || candidate.board.length !== 4) {
    return false;
  }

  if (!candidate.board.every((row) => Array.isArray(row) && row.length === 4)) {
    return false;
  }

  if (typeof candidate.score !== "number") {
    return false;
  }

  return Object.values(STATUS).includes(candidate.status);
}

function buildCellClassName(cellValue) {
  if (cellValue === null) {
    return "cell cell-empty";
  }

  return `cell cell-value-${cellValue}`;
}

export {
  STATUS,
  buildCellClassName,
  formatStatus,
  isValidSavedGame,
  keyToDirection,
};
