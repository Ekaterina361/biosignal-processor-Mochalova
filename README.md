# Сервер фильтрации и анализа ЭКГ (Вариант 16)

Студент: Мочалова Е.Д., группа 3502.

## Параметры варианта 16
- Фильтрация: ФВЧ Баттерворта (2 Гц) + ФНЧ Баттерворта (25 Гц).
- События (`detected_events`): индексы начала продолжительных пауз в работе сердца (RR > 2.0 с).
- Признаки (`calculated_features`): количество зарегистрированных пауз (`pause_count`) и длительность самой продолжительной паузы в миллисекундах (`max_pause_duration_ms`).

## Развёртывание и запуск
```bash
git checkout dev
python -m venv venv
# Windows: venv\Scripts\activate
# macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python test_data/generate_sample.py
python app.py
```

Проверка через клиент (во втором терминале):
```bash
python test_data/test_client.py --save test_data/result.png
```
Swagger UI доступен по адресу: `http://127.0.0.1:8000/docs`.
