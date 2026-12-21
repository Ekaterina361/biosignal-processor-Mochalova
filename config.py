DEFAULT_FS = 250.0

# Параметры фильтрации (Вариант 16: ФВЧ 2 Гц + ФНЧ 25 Гц)
HP_CUTOFF_HZ = 2.0
LP_CUTOFF_HZ = 25.0
FILTER_ORDER = 4

# Параметры поиска R-пиков (для вычисления RR-интервалов)
QRS_WINDOW_SECONDS = 0.150
MIN_PEAK_DISTANCE_SECONDS = 0.250
PEAK_SEARCH_RADIUS_SECONDS = 0.100
DEFAULT_PROMINENCE_FRACTION = 0.15

# Порог продолжительной паузы (асистолии)
PAUSE_THRESHOLD_SECONDS = 2.0

SECONDS_TO_MS = 1000.0
SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8000
MAX_FILE_BYTES = 10 * 1024 * 1024
