"""Фильтрация ЭКГ, поиск продолжительных пауз (асистолий) и расчёт признаков."""

import numpy as np
from scipy import signal
import config


def filter_signal(raw_data: np.ndarray, fs: float, **kwargs) -> np.ndarray:
    """ФВЧ Баттерворта (2 Гц) + ФНЧ Баттерворта (25 Гц)."""
    hp_cut = kwargs.get("hp_cut", config.HP_CUTOFF_HZ)
    lp_cut = kwargs.get("lp_cut", config.LP_CUTOFF_HZ)
    data = np.asarray(raw_data, dtype=float)

    if data.ndim != 1 or data.size < 3 or not np.isfinite(data).all():
        raise ValueError("Нужны не менее трёх конечных числовых отсчётов ЭКГ")
    if not np.isfinite(fs) or not (0 < hp_cut < lp_cut < fs / 2):
        raise ValueError("Требуется 0 < hp_cut < lp_cut < fs/2")

    sos_hp = signal.butter(
        config.FILTER_ORDER, hp_cut, btype="highpass", fs=fs, output="sos"
    )
    zi_hp = signal.sosfilt_zi(sos_hp) * data[0]
    hp_data, _ = signal.sosfilt(sos_hp, data, zi=zi_hp)

    sos_lp = signal.butter(
        config.FILTER_ORDER, lp_cut, btype="lowpass", fs=fs, output="sos"
    )
    zi_lp = signal.sosfilt_zi(sos_lp) * hp_data[0]
    filtered_data, _ = signal.sosfilt(sos_lp, hp_data, zi=zi_lp)

    return filtered_data


def _find_r_peaks(filtered_data: np.ndarray, fs: float, prominence: float | None = None) -> list[int]:
    """Вспомогательный поиск R-пиков для расчёта RR-интервалов."""
    data = np.asarray(filtered_data, dtype=float)
    if prominence is not None and (not np.isfinite(prominence) or prominence < 0):
        raise ValueError("prominence должен быть конечным и неотрицательным")
    if data.size < 3:
        return []

    derivative = np.diff(data, prepend=data[0]) * fs
    width = max(1, round(config.QRS_WINDOW_SECONDS * fs))
    integrated = signal.convolve(derivative ** 2, np.ones(width) / fs, mode="same")
    max_integral = float(np.max(integrated))

    if max_integral <= np.finfo(float).eps:
        return []

    if prominence is None:
        prominence = config.DEFAULT_PROMINENCE_FRACTION * max_integral

    distance = max(1, round(config.MIN_PEAK_DISTANCE_SECONDS * fs))
    radius = max(1, round(config.PEAK_SEARCH_RADIUS_SECONDS * fs))

    candidates, _ = signal.find_peaks(integrated, prominence=prominence, distance=distance)
    r_peaks: list[int] = []

    for candidate in candidates:
        left = max(0, candidate - radius)
        right = min(data.size, candidate + radius + 1)
        peak = int(left + np.argmax(np.abs(data[left:right])))
        if not r_peaks or peak - r_peaks[-1] >= distance:
            r_peaks.append(peak)
        elif abs(data[peak]) > abs(data[r_peaks[-1]]):
            r_peaks[-1] = peak

    return r_peaks


def detect_events(filtered_data: np.ndarray, fs: float, **kwargs) -> list[int]:
    """Локализация индексов начала продолжительных пауз (RR > pause_threshold)."""
    pause_threshold = kwargs.get("pause_threshold", config.PAUSE_THRESHOLD_SECONDS)
    prominence = kwargs.get("prominence")

    if not np.isfinite(pause_threshold) or pause_threshold <= 0:
        raise ValueError("pause_threshold должен быть положительным числом")

    r_peaks = _find_r_peaks(filtered_data, fs, prominence=prominence)
    if len(r_peaks) < 2:
        return []

    pause_start_indices: list[int] = []
    for i in range(len(r_peaks) - 1):
        rr_seconds = (r_peaks[i + 1] - r_peaks[i]) / fs
        if rr_seconds > pause_threshold:
            pause_start_indices.append(int(r_peaks[i]))

    return pause_start_indices


def extract_features(
    filtered_data: np.ndarray, event_indices: list[int], fs: float, **kwargs
) -> dict:
    """Расчёт признаков: количество пауз и длительность самой продолжительной (мс)."""
    pause_threshold = kwargs.get("pause_threshold", config.PAUSE_THRESHOLD_SECONDS)
    prominence = kwargs.get("prominence")

    r_peaks = _find_r_peaks(filtered_data, fs, prominence=prominence)
    pause_durations_ms: list[float] = []

    for i in range(len(r_peaks) - 1):
        rr_seconds = (r_peaks[i + 1] - r_peaks[i]) / fs
        if rr_seconds > pause_threshold:
            pause_durations_ms.append(rr_seconds * config.SECONDS_TO_MS)

    return {
        "mean_amplitude": float(np.mean(filtered_data)),
        "std_amplitude": float(np.std(filtered_data)),
        "r_peak_count": len(r_peaks),
        "pause_threshold_seconds": float(pause_threshold),
        "pause_count": len(pause_durations_ms),
        "max_pause_duration_ms": float(max(pause_durations_ms)) if pause_durations_ms else None,
    }


def process_biosignal(
    raw_signal_list: list[float], fs: float = config.DEFAULT_FS, **kwargs
) -> dict:
    """Центральная функция управления конвейером обработки."""
    raw_np = np.array(raw_signal_list, dtype=float)
    filtered_np = filter_signal(raw_np, fs, **kwargs)
    events = detect_events(filtered_np, fs, **kwargs)
    features = extract_features(filtered_np, events, fs, **kwargs)

    return {
        "raw_signal": raw_np.tolist(),
        "filtered_signal": filtered_np.tolist(),
        "detected_events": events,
        "calculated_features": features,
    }
