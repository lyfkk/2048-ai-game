const MERGE_SOUND_BY_TIER = new Map([
  [2, "merge-c"],
  [4, "merge-d"],
  [8, "merge-e"],
  [16, "merge-f"],
  [32, "merge-g"],
  [64, "merge-a"],
  [128, "merge-b"],
]);

const MERGE_VALUE_TIERS = [...MERGE_SOUND_BY_TIER.keys()].sort((left, right) => left - right);
const MERGE_SCORE_VALUES_DESCENDING = [
  2048,
  1024,
  512,
  256,
  128,
  64,
  32,
  16,
  8,
  4,
];

const DEFAULT_SOURCES = {
  move: new URL("../audio/move.wav", import.meta.url).toString(),
  "merge-c": new URL("../audio/merge-c.wav", import.meta.url).toString(),
  "merge-d": new URL("../audio/merge-d.wav", import.meta.url).toString(),
  "merge-e": new URL("../audio/merge-e.wav", import.meta.url).toString(),
  "merge-f": new URL("../audio/merge-f.wav", import.meta.url).toString(),
  "merge-g": new URL("../audio/merge-g.wav", import.meta.url).toString(),
  "merge-a": new URL("../audio/merge-a.wav", import.meta.url).toString(),
  "merge-b": new URL("../audio/merge-b.wav", import.meta.url).toString(),
};

function resolveMergeValueTier(value) {
  let resolvedTier = MERGE_VALUE_TIERS[0];

  for (const tier of MERGE_VALUE_TIERS) {
    if (value < tier) {
      break;
    }

    resolvedTier = tier;
  }

  return resolvedTier;
}

function resolveMergeSoundKey(value) {
  return MERGE_SOUND_BY_TIER.get(resolveMergeValueTier(value)) || "merge-c";
}

function deriveMergeValuesFromScoreGain(scoreGain) {
  if (!Number.isFinite(scoreGain) || scoreGain < 4) {
    return [];
  }

  const mergeValues = [];
  let remainingScore = Math.floor(scoreGain);

  for (const mergeValue of MERGE_SCORE_VALUES_DESCENDING) {
    while (remainingScore >= mergeValue) {
      mergeValues.push(mergeValue);
      remainingScore -= mergeValue;
    }
  }

  return mergeValues;
}

class SoundManager {
  static MERGE_STAGGER_MS = 45;
  static MOVE_COOLDOWN_MS = 70;

  constructor(options = {}) {
    const { sources = DEFAULT_SOURCES } = options;

    this._sources = sources;
    this._audioCache = new Map();
    this._missingKeys = new Set();
    this._moveCooldownUntil = 0;
  }

  preload() {
    for (const soundKey of Object.keys(this._sources)) {
      this._getAudio(soundKey);
    }
  }

  playMove() {
    const now = this._now();
    if (now < this._moveCooldownUntil) {
      return;
    }

    this._moveCooldownUntil = now + SoundManager.MOVE_COOLDOWN_MS;
    this._playSound("move", { allowOverlap: false, volume: 0.45 });
  }

  playMerge(value, options = {}) {
    const { delayMs = 0 } = options;
    const soundKey = resolveMergeSoundKey(value);
    this._playSound(soundKey, { delayMs, allowOverlap: true, volume: 0.5 });
  }

  playMergeSequence(values) {
    values.forEach((value, index) => {
      this.playMerge(value, { delayMs: index * SoundManager.MERGE_STAGGER_MS });
    });
  }

  _getAudio(soundKey) {
    if (this._audioCache.has(soundKey)) {
      return this._audioCache.get(soundKey);
    }

    if (this._missingKeys.has(soundKey) || typeof Audio === "undefined") {
      return null;
    }

    const source = this._sources[soundKey];
    if (!source) {
      this._missingKeys.add(soundKey);
      return null;
    }

    try {
      const audio = new Audio(source);
      audio.preload = "auto";
      audio.addEventListener(
        "error",
        () => {
          this._missingKeys.add(soundKey);
          this._audioCache.delete(soundKey);
        },
        { once: true },
      );
      audio.load();
      this._audioCache.set(soundKey, audio);
      return audio;
    } catch {
      this._missingKeys.add(soundKey);
      return null;
    }
  }

  _playSound(soundKey, options = {}) {
    const { delayMs = 0, allowOverlap = true, volume = 1 } = options;
    const audio = this._getAudio(soundKey);

    if (!audio) {
      return;
    }

    const startPlayback = () => {
      const player = allowOverlap ? audio.cloneNode() : audio;

      try {
        player.volume = volume;
        if (!allowOverlap) {
          player.currentTime = 0;
        }
        const playback = player.play();
        if (playback && typeof playback.catch === "function") {
          playback.catch(() => {});
        }
      } catch {
        return;
      }
    };

    if (delayMs > 0) {
      window.setTimeout(startPlayback, delayMs);
      return;
    }

    startPlayback();
  }

  _now() {
    if (typeof performance !== "undefined" && typeof performance.now === "function") {
      return performance.now();
    }

    return Date.now();
  }
}

export {
  SoundManager,
  deriveMergeValuesFromScoreGain,
  resolveMergeSoundKey,
  resolveMergeValueTier,
};
