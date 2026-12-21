"""REST API для загрузки и анализа ЭКГ (Вариант 16: поиск пауз / асистолий)."""

import math
from typing import Literal
import uvicorn
from fastapi import FastAPI, UploadFile, File, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

import config
from signal_processor import process_biosignal


class Features(BaseModel):
    mean_amplitude: float
    std_amplitude: float
    r_peak_count: int
    pause_threshold_seconds: float
    pause_count: int
    max_pause_duration_ms: float | None


class AnalysisResult(BaseModel):
    status: Literal["success"]
    fs: float
    raw_signal: list[float]
    filtered_signal: list[float]
    detected_events: list[int]
    calculated_features: Features


class ErrorResult(BaseModel):
    status: Literal["error"]
    detail: str


app = FastAPI(
    title="Universal Bio-Signal Processing Server",
    description="REST API для фильтрации ЭКГ (ФВЧ 2 Гц + ФНЧ 25 Гц) и детекции пауз (> 2.0 с).",
    version="1.0.0",
)


@app.exception_handler(HTTPException)
async def http_error(_request: Request, error: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=error.status_code,
        headers=error.headers,
        content={"status": "error", "detail": str(error.detail)},
    )


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, error: RequestValidationError) -> JSONResponse:
    entry = error.errors()[0]
    location = ".".join(map(str, entry["loc"]))
    detail = f"{location}: {entry['msg']}"
    return JSONResponse(status_code=422, content={"status": "error", "detail": detail})


def parse_samples(contents: bytes, column: int) -> list[float]:
    samples: list[float] = []
    expected_columns: int | None = None

    for line_number, line in enumerate(contents.decode("utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue

        if ";" in line:
            fields = line.split(";")
        elif "," in line:
            fields = line.split(",")
        else:
            fields = line.split()

        if expected_columns is None:
            expected_columns = len(fields)
            if column >= expected_columns:
                raise ValueError(f"Столбец {column} отсутствует в файле")
        if len(fields) != expected_columns:
            raise ValueError(f"Строка {line_number}: изменилось число столбцов")

        try:
            values = [float(field) for field in fields]
        except ValueError as exc:
            raise ValueError(f"Строка {line_number}: все значения должны быть числами") from exc

        if not all(map(math.isfinite, values)):
            raise ValueError(f"Строка {line_number}: все числа должны быть конечными")

        samples.append(values[column])

    return samples


@app.post(
    "/analyze",
    summary="Обработать загруженный файл сигнала",
    response_model=AnalysisResult,
    responses={400: {"model": ErrorResult}, 422: {"model": ErrorResult}},
)
async def analyze_signal(
    file: UploadFile = File(..., description="Файл .txt или .csv с числовыми отсчётами"),
    fs: float = Query(config.DEFAULT_FS, gt=0, description="Частота дискретизации сигнала в Гц"),
    column: int = Query(0, ge=0, description="Номер столбца, начиная с нуля"),
    hp_cut: float = Query(config.HP_CUTOFF_HZ, gt=0, description="Частота среза ФВЧ, Гц"),
    lp_cut: float = Query(config.LP_CUTOFF_HZ, gt=0, description="Частота среза ФНЧ, Гц"),
    pause_threshold: float = Query(
        config.PAUSE_THRESHOLD_SECONDS, gt=0, description="Порог длительности паузы, с"
    ),
    prominence: float | None = Query(
        None, ge=0, description="Минимальная выраженность пика интеграла"
    ),
):
    if not (file.filename or "").lower().endswith((".txt", ".csv")):
        raise HTTPException(status_code=400, detail="Разрешены только файлы .txt и .csv")

    try:
        contents = await file.read(config.MAX_FILE_BYTES + 1)
        if len(contents) > config.MAX_FILE_BYTES:
            raise ValueError(f"Размер файла превышает {config.MAX_FILE_BYTES} байт")
        raw_signal = await run_in_threadpool(parse_samples, contents, column)
        if not raw_signal:
            raise ValueError("Файл пуст или не содержит числовых данных")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Ошибка при парсинге файла: {exc}") from exc

    try:
        analysis_result = await run_in_threadpool(
            process_biosignal,
            raw_signal,
            fs=fs,
            hp_cut=hp_cut,
            lp_cut=lp_cut,
            pause_threshold=pause_threshold,
            prominence=prominence,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"status": "success", "fs": fs, **analysis_result}


if __name__ == "__main__":
    uvicorn.run("app:app", host=config.SERVER_HOST, port=config.SERVER_PORT, reload=True)
