import { describe, expect, it } from "vitest";

import {
  buildCellClassName,
  formatStatus,
  isValidSavedGame,
  keyToDirection,
} from "../../app/static/js/ui_helpers.js";

describe("keyToDirection", () => {
  it("maps arrow keys to move directions", () => {
    expect(keyToDirection("ArrowUp")).toBe("up");
    expect(keyToDirection("ArrowDown")).toBe("down");
    expect(keyToDirection("ArrowLeft")).toBe("left");
    expect(keyToDirection("ArrowRight")).toBe("right");
  });

  it("returns null for unknown keys", () => {
    expect(keyToDirection("Enter")).toBeNull();
  });
});

describe("formatStatus", () => {
  it("formats domain statuses for display", () => {
    expect(formatStatus("in_progress")).toBe("IN PROGRESS");
    expect(formatStatus("won")).toBe("WON");
    expect(formatStatus("lost")).toBe("LOST");
  });
});

describe("buildCellClassName", () => {
  it("returns the correct class name for empty and populated cells", () => {
    expect(buildCellClassName(null)).toBe("cell cell-empty");
    expect(buildCellClassName(2)).toBe("cell cell-value-2");
    expect(buildCellClassName(128)).toBe("cell cell-value-128");
  });
});

describe("isValidSavedGame", () => {
  it("accepts a valid persisted game state", () => {
    expect(
      isValidSavedGame({
        board: [
          [2, null, null, null],
          [null, 4, null, null],
          [null, null, 8, null],
          [null, null, null, 16],
        ],
        score: 32,
        status: "in_progress",
      })
    ).toBe(true);
  });

  it("rejects malformed saved game payloads", () => {
    expect(
      isValidSavedGame({
        board: [[2, null], [null, 4]],
        score: 6,
        status: "in_progress",
      })
    ).toBe(false);
    expect(isValidSavedGame({ board: "not-a-board", score: 0, status: "won" })).toBe(
      false
    );
    expect(
      isValidSavedGame({
        board: Array.from({ length: 4 }, () => Array(4).fill(null)),
        score: 12,
        status: "paused",
      })
    ).toBe(false);
    expect(
      isValidSavedGame({
        board: Array.from({ length: 4 }, () => Array(4).fill(null)),
        status: "lost",
      })
    ).toBe(false);
    expect(isValidSavedGame(null)).toBe(false);
  });
});
