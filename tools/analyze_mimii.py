"""Analyze MIMII fan audio clips in data/mimii/fan_6dB_id_00 and suggest a dBFS threshold.

Computes per-clip features using the same 256-sample framing and DC-removed RMS
dBFS calculation as stm32/src/i2s_mic.c, then sweeps thresholds to find the
best separator between normal and abnormal clips.

Usage: python3 tools/analyze_mimii.py
"""
import math
import statistics
import struct
import wave
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "mimii" / "fan_6dB_id_00"
FRAME_LEN = 256  # matches MIC_FRAMES in stm32/src/i2s_mic.c


def clip_features(wav_path: Path) -> tuple[float, float]:
    """Return (mean_dbfs, mean_crest_factor) across 256-sample frames."""
    with wave.open(str(wav_path), "rb") as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2
        raw = w.readframes(w.getnframes())

    samples = struct.unpack(f"<{len(raw) // 2}h", raw)
    dbfs_frames = []
    crest_frames = []

    for i in range(0, len(samples) - FRAME_LEN + 1, FRAME_LEN):
        # Normalize 16-bit PCM to [-1.0, 1.0) and remove DC offset
        frame = [s / 32768.0 for s in samples[i : i + FRAME_LEN]]
        mean = sum(frame) / FRAME_LEN
        ac = [x - mean for x in frame]

        rms = math.sqrt(sum(x * x for x in ac) / FRAME_LEN)
        dbfs = 20.0 * math.log10(rms) if rms > 1e-7 else -140.0
        peak = max(abs(x) for x in ac)
        crest = (peak / rms) if rms > 1e-9 else 0.0

        dbfs_frames.append(dbfs)
        crest_frames.append(crest)

    return statistics.mean(dbfs_frames), statistics.mean(crest_frames)


def load_class(label: str) -> list[tuple[str, float, float]]:
    files = sorted((DATA_DIR / label).glob("*.wav"))
    if not files:
        raise SystemExit(f"No .wav files found in {DATA_DIR / label}. Run tools/fetch_mimii.py first.")
    return [(f.name, *clip_features(f)) for f in files]


def summarize(name: str, vals: list[float], unit: str) -> None:
    s = sorted(vals)
    p95 = s[int(0.95 * (len(s) - 1))]
    print(
        f"  {name:<9} n={len(s):3d}  min={s[0]:6.2f}{unit}  "
        f"mean={statistics.mean(s):6.2f}{unit}  "
        f"stdev={statistics.stdev(s):5.2f}  p95={p95:6.2f}{unit}  max={s[-1]:6.2f}{unit}"
    )


def best_threshold(normal: list[float], abnormal: list[float]) -> tuple[float, float, int, int]:
    """Find threshold t (predict abnormal if val > t) maximizing accuracy."""
    lo = min(min(normal), min(abnormal))
    hi = max(max(normal), max(abnormal))
    best = (-1.0, lo, 0, 0)
    steps = 400
    for k in range(steps + 1):
        t = lo + (hi - lo) * k / steps
        tp = sum(1 for v in abnormal if v > t)
        tn = sum(1 for v in normal if v <= t)
        acc = (tp + tn) / (len(normal) + len(abnormal))
        if acc > best[0]:
            best = (acc, t, tp, tn)
    return best


def main() -> None:
    normal = load_class("normal")
    abnormal = load_class("abnormal")

    n_db = [x[1] for x in normal]
    a_db = [x[1] for x in abnormal]
    n_cf = [x[2] for x in normal]
    a_cf = [x[2] for x in abnormal]

    print("dBFS (same 256-sample DC-removed RMS as stm32/src/i2s_mic.c):")
    summarize("normal", n_db, " dBFS")
    summarize("abnormal", a_db, " dBFS")

    print("\nCrest factor:")
    summarize("normal", n_cf, "")
    summarize("abnormal", a_cf, "")

    acc, thresh, tp, tn = best_threshold(n_db, a_db)
    print("\nSuggested threshold (predict FAULTY if dBFS > MIC_DBFS_THRESHOLD):")
    print(f"  #define MIC_DBFS_THRESHOLD {thresh:.2f}f")
    print(
        f"  Accuracy on dataset: {acc * 100:.1f}% "
        f"(normal OK: {tn}/{len(n_db)}, abnormal caught: {tp}/{len(a_db)})"
    )
    print(
        "\nNote: when playing over a Mac speaker into the INMP441, speaker volume "
        "shifts absolute dBFS,\nso use the delta above your measured normal room/speaker "
        f"baseline (+{statistics.mean(a_db) - statistics.mean(n_db):.1f} dB)."
    )


if __name__ == "__main__":
    main()
