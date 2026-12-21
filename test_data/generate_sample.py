"""Генерация тестовой синтетической ЭКГ с двумя паузами (асистолиями)."""

from pathlib import Path
import numpy as np

FS = 250.0
DURATION_SECONDS = 15.0
OUT_PATH = Path(__file__).with_name("raw_signal.txt")

R_TIMES = np.array([0.6, 1.4, 2.2, 3.0, 5.4, 6.2, 7.1, 8.0, 11.1, 11.9, 12.7, 13.5, 14.3])


def gaussian(t: np.ndarray, mu: float, sigma: float, amp: float) -> np.ndarray:
    return amp * np.exp(-0.5 * ((t - mu) / sigma) ** 2)


def main() -> None:
    rng = np.random.default_rng(42)
    t = np.arange(int(FS * DURATION_SECONDS)) / FS
    ecg = np.zeros_like(t)

    for rt in R_TIMES:
        ecg += gaussian(t, rt - 0.16, 0.025, 0.12)
        ecg += gaussian(t, rt - 0.035, 0.010, -0.15)
        ecg += gaussian(t, rt, 0.012, 1.00)
        ecg += gaussian(t, rt + 0.035, 0.012, -0.25)
        ecg += gaussian(t, rt + 0.24, 0.045, 0.22)

    baseline = 0.25 * np.sin(2 * np.pi * 0.2 * t) + 0.08 * t / DURATION_SECONDS
    noise = rng.normal(0, 0.025, size=t.size)
    signal_with_noise = ecg + baseline + noise

    np.savetxt(OUT_PATH, signal_with_noise, fmt="%.6f")
    print(f"Сохранено {t.size} отсчётов в {OUT_PATH}")


if __name__ == "__main__":
    main()
