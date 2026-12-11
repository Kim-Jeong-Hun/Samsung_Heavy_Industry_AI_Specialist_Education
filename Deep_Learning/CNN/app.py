from pathlib import Path
from flask import Flask, request, jsonify, render_template_string
import numpy as np
from PIL import Image, ImageOps
import keras

# Flask 초기화
app = Flask(__name__)


# 현재 파이썬 파일이 위치한 폴더
BASE_DIR = Path(__file__).resolve().parent


# Windows 로컬 모델 경로
MODEL_PATH = BASE_DIR / "cnn_muti_fashion.keras"


# CNN 모델 로드
try:
    model = keras.saving.load_model(str(MODEL_PATH))
    print(f"모델 로드 성공: {MODEL_PATH}")


except Exception as e:
    print(f"모델 로드 실패: {e}")
    model = None


# Fashion MNIST 클래스
class_names = [
    "티셔츠/상의",
    "바지",
    "풀오버",
    "원피스",
    "코트",
    "샌들",
    "셔츠",
    "운동화",
    "가방",
    "앵클부츠",
]


# 웹 화면 HTML
HTML = """
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<title>Fashion MNIST CNN 분류</title>
<style>
    body {
        font-family: Arial, sans-serif;
        background: #f3f5f9;
        text-align: center;
        padding: 60px;
    }
    .container {
        background: white;
        padding: 35px;
        border-radius: 12px;
        max-width: 500px;
        margin: auto;
        box-shadow: 0 4px 15px #ddd;
    }
    button {
        padding: 12px 25px;
        background: #2563eb;
        color: white;
        border: none;
        border-radius: 6px;
        cursor: pointer;
    }
    img {
        max-width: 250px;
        margin: 20px;
    }
</style>
</head>
<body>


<div class="container">
    <h2>Fashion MNIST CNN 이미지 분류</h2>
    <p>의류 이미지를 선택하고 AI 분류를 실행하세요.</p>

    <input type="file" id="file" accept="image/*">
    <br>

    <img id="preview" style="display:none">
    <br>

    <button onclick="predict()">AI 이미지 분류</button>

    <h3 id="result"></h3>
</div>




<script>
const fileInput = document.getElementById("file");

fileInput.onchange = function() {
    const file = this.files[0];
    if (!file) return;

    const img = document.getElementById("preview");
    img.src = URL.createObjectURL(file);
    img.style.display = "inline-block";
};

async function predict() {
    const file = fileInput.files[0];

    if (!file) {
        alert("이미지를 선택하세요.");
        return;
    }

    const formData = new FormData();
    formData.append("file", file);

    const result = document.getElementById("result");
    result.innerText = "AI 분석 중...";

    try {
        const response = await fetch("/predict", {
            method: "POST",
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "분류 실패");
        }

        result.innerText =
            "예측 결과: " + data.prediction +
            " / 신뢰도: " +
            (data.confidence * 100).toFixed(2) + "%";

    } catch (error) {
        result.innerText = "오류: " + error.message;
    }
}
</script>
</body>
</html>
"""


# 메인 페이지
@app.route("/", methods=["GET"])
def home():
    return render_template_string(HTML)


# CNN 이미지 분류 API
@app.route("/predict", methods=["POST"])
def predict():

    if model is None:
        return jsonify({"error": "CNN 모델 로드 실패"}), 500

    if "file" not in request.files:
        return jsonify({"error": "이미지가 없습니다."}), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({"error": "파일을 선택하세요."}), 400

    try:
        # 이미지 로딩 및 전처리
        img = Image.open(file.stream).convert("L")
        img = img.resize((28, 28))

        img_array = np.array(img, dtype=np.float32)
        img_array = img_array / 255.0

        # CNN 입력 차원: (1, 28, 28, 1)
        img_array = img_array.reshape(1, 28, 28, 1)

        # AI 예측
        predictions = model.predict(img_array, verbose=0)
        index = int(np.argmax(predictions[0]))
        confidence = float(predictions[0][index])

        return jsonify({"prediction": class_names[index], "confidence": confidence})

    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=80)
