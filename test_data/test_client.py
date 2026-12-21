"""Проверка REST API на эталонной ЭКГ с паузами и построение графиков."""

import argparse
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config

REFERENCE_FS = 250.0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=f"http://{config.SERVER_HOST}:{config.SERVER_PORT}")
    parser.add_argument("--save", type=Path, help="Сохранить график в файл вместо показа окна")
    args = parser.parse_args()

    sample_path = Path(__file__).with_name("raw_signal.txt")
    with sample_path.open("rb") as sample:
        response = requests.post(
            f"{args.url.rstrip('/')}/analyze",
            params={"fs": REFERENCE_FS},
            files={"file": (sample_path.name, sample, "text/plain")},
            timeout=30,
        )
        response.raise_for_status()

    result = response.json()
    raw = np.asarray(result["raw_signal"])
    filtered = np.asarray(result["filtered_signal"])
    events = np.asarray(result["detected_events"], dtype=int)
    features = result["calculated_features"]
    fs = result["fs"]

    assert result["status"] == "success"
    assert raw.size == filtered.size
    assert features["pause_count"] == 2, f"Ожидалось 2 паузы, получено {features['pause_count']}"

    print(f"R-пиков: {features['r_peak_count']}")
    print(f"Зарегистрировано пауз (> {features['pause_threshold_seconds']} с): {features['pause_count']}")
    if features["max_pause_duration_ms"] is not None:
        print(f"Самая продолжительная пауза: {features['max_pause_duration_ms']:.1f} мс")
    print(f"Индексы начала пауз: {events.tolist()}")

    time = np.arange(raw.size) / fs
    fig, (raw_axis, filtered_axis) = plt.subplots(
        2, 1, sharex=True, figsize=(12, 7), layout="constrained"
    )

    for axis, values, title in (
        (raw_axis, raw, "Исходная ЭКГ (с дрейфом изолинии и шумом)"),
        (filtered_axis, filtered, "ЭКГ после ФВЧ 2 Гц + ФНЧ 25 Гц"),
    ):
        axis.set_title(title, loc="left")
        axis.plot(time, values, linewidth=1.1)
        axis.set_ylabel("Амплитуда, усл. ед.")
        axis.set_xlabel("Время, с")
        axis.tick_params(axis="x", labelbottom=True)
        axis.grid(alpha=0.25)

    filtered_axis.set_xlim(0, raw.size / fs)
    if events.size:
        filtered_axis.scatter(
            time[events],
            filtered[events],
            s=40,
            color="crimson",
            label="Начало паузы (> 2.0 с)",
            zorder=3,
        )
        filtered_axis.legend(loc="upper right")

    max_ms = features["max_pause_duration_ms"]
    max_str = f"{max_ms:.1f} мс" if max_ms is not None else "—"
    fig.suptitle(f"Пауз: {features['pause_count']} | Макс. пауза: {max_str}")

    if args.save:
        fig.savefig(args.save, dpi=160)
    else:
        plt.show()


if __name__ == "__main__":
    main()
