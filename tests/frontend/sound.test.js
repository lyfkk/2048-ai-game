import { describe, expect, it } from "vitest";

import {
  SoundManager,
  deriveMergeValuesFromScoreGain,
  resolveMergeSoundKey,
  resolveMergeValueTier,
} from "../../app/static/js/sound.js";

describe("resolveMergeValueTier", () => {
  it("maps values to the nearest supported tier", () => {
    expect(resolveMergeValueTier(2)).toBe(2);
    expect(resolveMergeValueTier(4)).toBe(4);
    expect(resolveMergeValueTier(32)).toBe(32);
    expect(resolveMergeValueTier(96)).toBe(64);
    expect(resolveMergeValueTier(256)).toBe(128);
  });
});

describe("resolveMergeSoundKey", () => {
  it("returns the configured merge sound key for a value tier", () => {
    expect(resolveMergeSoundKey(2)).toBe("merge-c");
    expect(resolveMergeSoundKey(8)).toBe("merge-e");
    expect(resolveMergeSoundKey(64)).toBe("merge-a");
    expect(resolveMergeSoundKey(512)).toBe("merge-b");
  });
});

describe("deriveMergeValuesFromScoreGain", () => {
  it("returns no merge sounds for empty or invalid score gain", () => {
    expect(deriveMergeValuesFromScoreGain(0)).toEqual([]);
    expect(deriveMergeValuesFromScoreGain(-4)).toEqual([]);
    expect(deriveMergeValuesFromScoreGain(Number.NaN)).toEqual([]);
  });

  it("breaks score gain into descending merge values", () => {
    expect(deriveMergeValuesFromScoreGain(4)).toEqual([4]);
    expect(deriveMergeValuesFromScoreGain(12)).toEqual([8, 4]);
    expect(deriveMergeValuesFromScoreGain(20)).toEqual([16, 4]);
    expect(deriveMergeValuesFromScoreGain(132)).toEqual([128, 4]);
  });
});

describe("SoundManager", () => {
  it("fails gracefully when audio playback is unavailable", () => {
    const soundManager = new SoundManager();

    expect(() => soundManager.preload()).not.toThrow();
    expect(() => soundManager.playMove()).not.toThrow();
    expect(() => soundManager.playMerge(64)).not.toThrow();
    expect(() => soundManager.playMergeSequence([4, 8, 16])).not.toThrow();
  });
});
