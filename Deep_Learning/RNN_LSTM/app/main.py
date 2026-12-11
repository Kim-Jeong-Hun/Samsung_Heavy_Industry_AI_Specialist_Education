from contextlib import asynccontextmanager
from datetime import datetime, timedelta
import os
from pathlib import Path
from threading import Lock

import joblib
import numpy as np
import pandas as pd
import tensorflow as tf
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, FiniteFloat


BASE_DIR = Path(__file__).resolve().parents[1]
MODEL_DIR = Path(os.getenv("MODEL_DIR", BASE_DIR / "artifacts"))
STATIC_DIR = BASE_DIR / "static"
SAMPLE_DATA_PATH = BASE_DIR / "shipyard_pump_dummy.csv"
MODEL_PATH = MODEL_DIR / "bearing_temp_lstm_30min.keras"
FEATURE_SCALER_PATH = MODEL_DIR / "feature_scaler.joblib"
TARGET_SCALER_PATH = MODEL_DIR / "target_scaler.joblib"
CONFIG_PATH = MODEL_DIR / "model_config.joblib"
MODEL_LOCK = Lock()


class SensorReading(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timestamp: datetime
    load_pct: FiniteFloat
    motor_current_a: FiniteFloat
    ambient_temp_c: FiniteFloat
    bearing_temp_c: FiniteFloat


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    readings: list[SensorReading]


@asynccontextmanager
async def lifespan(app: FastAPI):
    required_files = (
        MODEL_PATH,
        FEATURE_SCALER_PATH,
        TARGET_SCALER_PATH,
        CONFIG_PATH,
    )
    missing = [str(path) for path in required_files if not path.exists()]
    if missing:
        raise RuntimeError(f"필수 모델 파일이 없습니다: {', '.join(missing)}")

    config = joblib.load(CONFIG_PATH)
    model = tf.keras.models.load_model(MODEL_PATH, compile=False)
    expected_shape = (int(config["lookback_steps"]), len(config["feature_columns"]))
    if tuple(model.input_shape[1:]) != expected_shape:
        raise RuntimeError(
            f"모델 입력 형태 {model.input_shape[1:]}가 설정 {expected_shape}와 다릅니다."
        )

    app.state.model = model
    app.state.feature_scaler = joblib.load(FEATURE_SCALER_PATH)
    app.state.target_scaler = joblib.load(TARGET_SCALER_PATH)
    app.state.config = config
    yield


app = FastAPI(
    title="선박 펌프 베어링 온도 예측 API",
    description="최근 120분의 센서 데이터로 30분 후 베어링 온도를 예측합니다.",
    version="1.0.0",
    lifespan=lifespan,
)


def prepare_model_input(request: Request, readings: list[SensorReading]):
    config = request.app.state.config
    lookback_steps = int(config["lookback_steps"])
    interval_minutes = int(config["interval_minutes"])

    if len(readings) != lookback_steps:
        raise HTTPException(
            status_code=422,
            detail=f"readings는 정확히 {lookback_steps}개여야 합니다.",
        )

    frame = pd.DataFrame([reading.model_dump() for reading in readings])
    timestamps = pd.to_datetime(frame["timestamp"])
    if not timestamps.is_monotonic_increasing or timestamps.duplicated().any():
        raise HTTPException(
            status_code=422,
            detail="timestamp는 중복 없이 과거부터 현재 순서로 입력해야 합니다.",
        )

    expected_interval = pd.Timedelta(minutes=interval_minutes)
    if not timestamps.diff().dropna().eq(expected_interval).all():
        raise HTTPException(
            status_code=422,
            detail=f"모든 timestamp 간격은 {interval_minutes}분이어야 합니다.",
        )

    minute_of_day = timestamps.dt.hour * 60 + timestamps.dt.minute
    frame["hour_sin"] = np.sin(2 * np.pi * minute_of_day / (24 * 60))
    frame["hour_cos"] = np.cos(2 * np.pi * minute_of_day / (24 * 60))
    frame["dow_sin"] = np.sin(2 * np.pi * timestamps.dt.dayofweek / 7)
    frame["dow_cos"] = np.cos(2 * np.pi * timestamps.dt.dayofweek / 7)

    features = config["feature_columns"]
    scaled = request.app.state.feature_scaler.transform(frame[features])
    model_input = scaled.astype(np.float32)[np.newaxis, :, :]
    return model_input, timestamps.iloc[-1].to_pydatetime()


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health(request: Request):
    config = request.app.state.config
    return {
        "status": "ok",
        "model": MODEL_PATH.name,
        "input_shape": list(request.app.state.model.input_shape),
        "forecast_minutes": int(config["horizon_steps"])
        * int(config["interval_minutes"]),
    }


@app.get("/api/model-info")
def model_info(request: Request):
    config = request.app.state.config
    return {
        "feature_columns": config["feature_columns"],
        "lookback_steps": int(config["lookback_steps"]),
        "interval_minutes": int(config["interval_minutes"]),
        "history_minutes": int(config["lookback_steps"])
        * int(config["interval_minutes"]),
        "forecast_minutes": int(config["horizon_steps"])
        * int(config["interval_minutes"]),
    }


@app.get("/api/sample")
def sample(request: Request):
    if not SAMPLE_DATA_PATH.exists():
        raise HTTPException(status_code=404, detail="샘플 CSV가 없습니다.")

    columns = [
        "timestamp",
        "load_pct",
        "motor_current_a",
        "ambient_temp_c",
        "bearing_temp_c",
    ]
    lookback_steps = int(request.app.state.config["lookback_steps"])
    frame = pd.read_csv(SAMPLE_DATA_PATH, usecols=columns).tail(lookback_steps)
    return {"readings": frame.to_dict(orient="records")}


@app.post("/api/predict")
def predict(payload: PredictionRequest, request: Request):
    model_input, input_end_time = prepare_model_input(request, payload.readings)

    with MODEL_LOCK:
        prediction_scaled = request.app.state.model(
            model_input, training=False
        ).numpy().reshape(-1, 1)
    prediction_c = float(
        request.app.state.target_scaler.inverse_transform(prediction_scaled)[0, 0]
    )

    config = request.app.state.config
    forecast_minutes = int(config["horizon_steps"]) * int(config["interval_minutes"])
    prediction_time = input_end_time + timedelta(minutes=forecast_minutes)
    return {
        "predicted_bearing_temp_c": round(prediction_c, 3),
        "input_end_time": input_end_time.isoformat(),
        "prediction_time": prediction_time.isoformat(),
        "forecast_minutes": forecast_minutes,
    }
