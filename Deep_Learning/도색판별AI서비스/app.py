"""실행: pip install flask tensorflow pillow numpy && python app.py
같은 폴더에 coating_classifier.keras를 넣으세요.
내 PC: http://127.0.0.1:5000
같은 Wi-Fi의 다른 기기: http://<이 PC의 Wi-Fi IPv4 주소>:5000
"""

import os

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
from io import BytesIO
from pathlib import Path
from threading import Lock

import numpy as np
from PIL import Image, UnidentifiedImageError
from flask import Flask, jsonify, render_template_string, request
import tensorflow as tf

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = Path(
    os.environ.get("MODEL_PATH", str(BASE_DIR / "coating_classifier.keras"))
)
CLASS_NAMES = ["도막 손상", "도장 불량", "양품"]
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
model = None
model_lock = Lock()

PAGE = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>선박 도막 품질 검사</title>
<style>
:root {
  color-scheme: dark;
  font-family: "Arial Black", "Malgun Gothic", sans-serif;
  background: #06000f;
}

* { box-sizing: border-box; }

body {
  min-height: 100vh;
  margin: 0;
  overflow-x: hidden;
  color: #fff;
  background:
    repeating-radial-gradient(circle at 20% 30%, transparent 0 18px, #ff00d455 20px 22px),
    repeating-conic-gradient(from 0deg at 70% 40%, #120022 0 8deg, #00f7ff 9deg 10deg, #ff006e 11deg 18deg);
  background-size: 170px 170px, 130% 130%;
  animation: vortex 2.2s linear infinite, colorPanic .7s steps(2) infinite;
}

body::before,
body::after {
  content: "";
  position: fixed;
  inset: -60vmax;
  z-index: -1;
  pointer-events: none;
}

body::before {
  background: conic-gradient(from 0deg, transparent, #ffea00aa, transparent, #8a00ffaa, transparent, #00ff88aa, transparent);
  mix-blend-mode: screen;
  animation: giantSpin 3s linear infinite reverse;
}

body::after {
  background: repeating-linear-gradient(115deg, transparent 0 35px, #fff3 37px 39px, transparent 42px 70px);
  animation: scanAttack .35s linear infinite;
}

main {
  width: min(860px, calc(100% - 32px));
  margin: 42px auto;
  padding: clamp(22px, 5vw, 58px);
  border: 8px ridge #00f7ff;
  border-radius: 34px 7px 46px 12px;
  background: #090015e8;
  box-shadow: 0 0 0 7px #ff00d4, 0 0 45px 18px #00f7ff99, inset 0 0 50px #ff006e88;
  animation: seasick 1.35s ease-in-out infinite alternate, borderRiot .38s steps(2) infinite;
}

main > p:first-child {
  letter-spacing: .28em;
  color: #00ffb7;
  text-shadow: 4px 3px #ff006e, -3px -2px #6500ff;
  animation: tickerShake .18s steps(2) infinite;
}

h1 {
  margin: .35em 0;
  font-size: clamp(2.5rem, 9vw, 6.5rem);
  line-height: .88;
  text-transform: uppercase;
  color: #fff700;
  text-shadow: 5px 0 #ff006e, -5px 0 #00f7ff, 0 8px #7300ff, 0 0 28px #fff;
  transform-origin: 50% 55%;
  animation: titleMeltdown .55s cubic-bezier(.2, 1.7, .6, -0.7) infinite alternate;
}

hr {
  height: 12px;
  border: 0;
  background: repeating-linear-gradient(90deg, #00f7ff 0 18px, #ff006e 18px 36px, #fff700 36px 54px);
  box-shadow: 0 0 18px #fff;
  animation: conveyor .35s linear infinite;
}

fieldset,
#result {
  position: relative;
  margin: 30px 0;
  padding: clamp(18px, 4vw, 34px);
  border: 5px dashed #ffea00;
  border-radius: 12px 45px 9px 37px;
  background: linear-gradient(135deg, #27003dee, #001f37ee);
  box-shadow: 12px 14px 0 #ff006e99, -12px -10px 0 #00f7ff88;
  animation: cardWobble .82s ease-in-out infinite alternate;
}

legend,
h2 {
  padding: .25em .65em;
  color: #fff;
  background: #ff006e;
  box-shadow: 7px 7px 0 #00f7ff;
  letter-spacing: .08em;
  animation: badgeBounce .42s ease-in-out infinite alternate;
}

input[type="file"] {
  width: 100%;
  padding: 14px;
  color: #fff;
  border: 3px solid #00ffb7;
  background: #111;
  animation: inputPulse .65s ease-in-out infinite alternate;
}

button {
  min-width: 220px;
  padding: 18px 28px;
  border: 5px outset #fff700;
  border-radius: 50% 10% 50% 10%;
  color: #08000e;
  background: linear-gradient(90deg, #00f7ff, #fff700, #ff006e, #00f7ff);
  background-size: 300% 100%;
  font: 900 1.25rem inherit;
  cursor: pointer;
  box-shadow: 0 0 25px #ff006e;
  animation: buttonPossessed .48s ease-in-out infinite alternate, rainbowRush .7s linear infinite;
}

button:hover { animation-duration: .12s, .2s; }
button:disabled { cursor: wait; filter: grayscale(.65); }
button:focus-visible, input:focus-visible { outline: 6px solid #fff; outline-offset: 6px; }

#preview {
  display: block;
  max-width: 100%;
  height: auto;
  margin: 28px auto;
  border: 10px double #ff006e;
  box-shadow: 0 0 35px #00f7ff;
  animation: photoVertigo 1.1s ease-in-out infinite alternate;
}

#preview[hidden], #result[hidden] { display: none; }

#result {
  background: repeating-conic-gradient(from 30deg, #18002a 0 12deg, #00343b 13deg 24deg);
  animation: resultEntrance .7s cubic-bezier(.18, 1.6, .45, 1), cardWobble .72s .7s ease-in-out infinite alternate;
}

#verdict {
  display: inline-block;
  font-size: clamp(1.5rem, 5vw, 3rem);
  color: #fff700;
  text-shadow: 3px 3px #ff006e, -3px -3px #00f7ff;
  animation: verdictAlarm .25s steps(2) infinite;
}

table { width: 100%; border-collapse: collapse; background: #08000dcc; }
caption { padding: 12px; color: #00ffb7; letter-spacing: .12em; }
th, td { padding: 13px; border: 2px solid #ff00d4; text-align: left; }
tbody tr:nth-child(odd) { background: #00f7ff22; }
tbody tr { animation: rowShuffle .6s ease-in-out infinite alternate; }
tbody tr:nth-child(2) { animation-delay: -.2s; }
tbody tr:nth-child(3) { animation-delay: -.4s; }

#error { min-height: 1.5em; color: #fff700; text-shadow: 2px 2px #f00; animation: errorBlink .35s steps(2) infinite; }

@keyframes vortex {
  to { background-position: 170px -170px, 100% 100%; }
}
@keyframes colorPanic {
  50% { filter: hue-rotate(70deg) saturate(1.7); }
}
@keyframes giantSpin {
  to { transform: rotate(1turn) scale(1.15); }
}
@keyframes scanAttack {
  to { transform: translate(70px, -45px); }
}
@keyframes seasick {
  0% { transform: perspective(900px) rotateX(1deg) rotateY(-2deg) rotateZ(-.6deg) translate(-4px, 2px); }
  100% { transform: perspective(900px) rotateX(-1deg) rotateY(2deg) rotateZ(.6deg) translate(5px, -3px); }
}
@keyframes borderRiot {
  50% { border-color: #ff006e; box-shadow: 0 0 0 7px #fff700, 0 0 60px 25px #9d00ff, inset 0 0 60px #00f7ff; }
}
@keyframes tickerShake {
  50% { transform: translate(5px, -3px) skewX(8deg); }
}
@keyframes titleMeltdown {
  0% { transform: rotate(-2deg) skew(-5deg) scale(.97); letter-spacing: -.08em; }
  100% { transform: rotate(2deg) skew(6deg) scale(1.04); letter-spacing: .02em; }
}
@keyframes conveyor {
  to { background-position: 54px 0; transform: skewX(-10deg); }
}
@keyframes cardWobble {
  from { transform: rotate(-1deg) translateX(-5px); }
  to { transform: rotate(1deg) translateX(5px); }
}
@keyframes badgeBounce {
  to { transform: translateY(-7px) rotate(2deg) scale(1.06); background: #6500ff; }
}
@keyframes inputPulse {
  to { transform: scale(1.025); box-shadow: 0 0 24px #00ffb7; }
}
@keyframes buttonPossessed {
  from { transform: rotate(-3deg) scale(.96); }
  to { transform: rotate(3deg) scale(1.08); box-shadow: 0 0 45px #fff700; }
}
@keyframes rainbowRush {
  to { background-position: 300% 0; }
}
@keyframes photoVertigo {
  from { transform: perspective(650px) rotateY(-5deg) rotateZ(-1deg) scale(.98); }
  to { transform: perspective(650px) rotateY(5deg) rotateZ(1deg) scale(1.02); filter: hue-rotate(45deg) contrast(1.25); }
}
@keyframes resultEntrance {
  from { opacity: 0; transform: scale(.2) rotate(35deg); }
}
@keyframes verdictAlarm {
  50% { transform: translate(4px, -4px) scale(1.04); color: #00f7ff; }
}
@keyframes rowShuffle {
  to { transform: translateX(8px) skewX(-3deg); }
}
@keyframes errorBlink {
  50% { opacity: .35; }
}

@media (max-width: 600px) {
  main { margin: 18px auto; padding: 18px; }
  fieldset, #result { padding: 16px; }
  button { min-width: 0; width: 100%; }
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: .001ms !important;
    animation-iteration-count: 1 !important;
    scroll-behavior: auto !important;
  }
}
</style>
<style>
/* Minecraft-inspired pixel theme */
:root {
  color-scheme: dark;
  font-family: Consolas, "Courier New", "Malgun Gothic", monospace;
  background: #77c8f5;
}

body {
  min-height: 100vh;
  margin: 0;
  overflow-x: hidden;
  color: #f7f7f7;
  background:
    linear-gradient(#fff 0 0) 10% 12% / 150px 38px no-repeat,
    linear-gradient(#fff 0 0) 17% 9% / 76px 38px no-repeat,
    linear-gradient(#fff 0 0) 72% 20% / 190px 42px no-repeat,
    linear-gradient(#fff 0 0) 81% 16% / 85px 42px no-repeat,
    linear-gradient(#72c7f4 0 72%, #5fad3f 72% 78%, #744226 78% 100%);
  filter: none;
  animation: none;
}

body::before {
  content: "";
  position: fixed;
  inset: auto 0 0;
  z-index: -2;
  height: 28%;
  background:
    linear-gradient(90deg, transparent 0 25%, #6c3d23 25% 50%, transparent 50% 75%, #6c3d23 75%) 0 0 / 56px 56px,
    linear-gradient(#87502e 0 50%, #764227 50%) 0 0 / 56px 56px;
  mix-blend-mode: normal;
  animation: groundScroll 10s linear infinite;
}

body::after {
  content: "";
  position: fixed;
  top: 36px;
  right: 7vw;
  bottom: auto;
  left: auto;
  z-index: -1;
  width: 90px;
  height: 90px;
  background: #fff36a;
  box-shadow: 0 0 0 12px #ffe45355;
  mix-blend-mode: normal;
  animation: sunPulse 2s steps(2) infinite;
}

.pixel-sky {
  position: fixed;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  pointer-events: none;
}

.flyer {
  --size: 64px;
  position: absolute;
  top: var(--top);
  left: 0;
  width: var(--size);
  height: var(--size);
  object-fit: contain;
  image-rendering: pixelated;
  filter: drop-shadow(9px 11px 0 #0007);
  animation: mobFlight var(--speed) linear infinite var(--delay);
  will-change: transform, filter;
}

.flyer:nth-child(even) { animation-name: mobFlightReverse; }
.creeper { --top: 12%; --speed: 2.4s; --delay: -1.7s; --size: 112px; }
.slime { --top: 68%; --speed: 3.1s; --delay: -2.2s; --size: 102px; }
.pig { --top: 79%; --speed: 2.7s; --delay: -.8s; --size: 108px; }
.steve { --top: 35%; --speed: 3.6s; --delay: -3.1s; --size: 154px; }
.alex { --top: 52%; --speed: 2.1s; --delay: -1.4s; --size: 146px; }

main {
  position: relative;
  z-index: 1;
  width: min(880px, calc(100% - 34px));
  margin: 64px auto 170px;
  padding: clamp(22px, 5vw, 54px);
  border: 10px solid #202020;
  border-radius: 0;
  color: #f5f5f5;
  background:
    linear-gradient(135deg, #777 25%, transparent 25%) 0 0 / 40px 40px,
    linear-gradient(315deg, #555 25%, transparent 25%) 20px 20px / 40px 40px,
    #666;
  box-shadow: 12px 12px 0 #111, inset 0 0 0 5px #9b9b9b;
  animation: panelFloat 3s steps(4) infinite;
}

main > p:first-child {
  display: inline-block;
  padding: 9px 13px;
  color: #fff;
  background: #1c1c1c;
  letter-spacing: .12em;
  text-shadow: 3px 3px #315e28;
  animation: none;
}

h1 {
  margin: .35em 0;
  color: #f7f7f7;
  font-size: clamp(2.2rem, 7vw, 5.2rem);
  line-height: 1;
  letter-spacing: -.06em;
  text-transform: uppercase;
  text-shadow: 5px 5px 0 #1c1c1c, 8px 8px 0 #4a7d2d;
  animation: titleMine 1.1s steps(2) infinite;
}

hr {
  height: 14px;
  border: 0;
  background: repeating-linear-gradient(90deg, #5da13d 0 28px, #78bd4f 28px 56px);
  box-shadow: 0 8px 0 #754326;
  animation: none;
}

fieldset,
#result {
  position: relative;
  margin: 34px 0;
  padding: clamp(18px, 4vw, 32px);
  border: 7px solid #171717;
  border-radius: 0;
  color: #fff;
  background: #2a2a2aee;
  box-shadow: inset 5px 5px 0 #555, inset -5px -5px 0 #090909, 8px 8px 0 #0008;
  animation: none;
}

legend,
h2 {
  padding: .4em .75em;
  color: #fff;
  background: #4d8e35;
  border: 4px solid #1c4f23;
  box-shadow: 5px 5px 0 #101010;
  letter-spacing: .04em;
  animation: none;
}

input[type="file"] {
  width: 100%;
  padding: 14px;
  color: #fff;
  border: 5px solid #111;
  border-radius: 0;
  background: #3a3a3a;
  box-shadow: inset 4px 4px #666, inset -4px -4px #1d1d1d;
  animation: none;
}

button {
  min-width: 220px;
  padding: 18px 28px;
  border: 6px solid #153f1d;
  border-radius: 0;
  color: #fff;
  background: #4f9b3c;
  font: 900 1.2rem/1 Consolas, "Malgun Gothic", monospace;
  text-shadow: 3px 3px #173a1c;
  cursor: pointer;
  box-shadow: inset 5px 5px #7bc35a, inset -5px -5px #2d682c, 7px 7px 0 #111;
  animation: buttonMine .8s steps(2) infinite;
}
button:hover { background: #68b94d; transform: translate(-2px, -2px); }
button:active { transform: translate(5px, 5px); box-shadow: inset 5px 5px #2d682c; }
button:disabled { cursor: wait; filter: grayscale(.65); }
button:focus-visible, input:focus-visible { outline: 5px solid #fff46b; outline-offset: 5px; }

#preview {
  display: block;
  max-width: 100%;
  height: auto;
  margin: 28px auto;
  border: 10px solid #171717;
  box-shadow: 8px 8px 0 #0008;
  image-rendering: pixelated;
  animation: previewBob 1.8s steps(3) infinite;
}
#preview[hidden], #result[hidden] { display: none; }

#result {
  background: #17311fef;
  border-color: #0e2013;
  animation: resultPop .45s steps(4);
}

#verdict {
  display: inline-block;
  color: #fff46b;
  font-size: clamp(1.5rem, 5vw, 3rem);
  text-shadow: 4px 4px #173a1c;
  animation: verdictBounce .7s steps(2) infinite;
}

table { width: 100%; border-collapse: collapse; background: #171717; }
caption { padding: 12px; color: #fff46b; letter-spacing: .08em; }
th, td { padding: 13px; border: 3px solid #6d6d6d; text-align: left; }
tbody tr:nth-child(odd) { background: #2f4a35; }
tbody tr { animation: none; }
#error { min-height: 1.5em; color: #ff7c69; text-shadow: 2px 2px #3d0909; animation: none; }

.asset-credit {
  position: relative;
  z-index: 2;
  margin: -145px auto 90px;
  color: #fff;
  text-align: center;
  text-shadow: 2px 2px #000;
}
.asset-credit a { color: #fff46b; }

@keyframes mobFlight {
  0% { transform: translate3d(-180px, 8vh, 0) rotate(0deg) scale(.65); filter: drop-shadow(9px 11px 0 #0007) hue-rotate(0deg); }
  12% { transform: translate3d(10vw, -13vh, 0) rotate(210deg) scale(1.25); }
  27% { transform: translate3d(28vw, 17vh, 0) rotate(510deg) scale(.8); }
  43% { transform: translate3d(44vw, -24vh, 0) rotate(760deg) scale(1.35); }
  61% { transform: translate3d(62vw, 22vh, 0) rotate(990deg) scale(.72); filter: drop-shadow(-12px 8px 0 #0008) hue-rotate(55deg); }
  78% { transform: translate3d(80vw, -18vh, 0) rotate(1210deg) scale(1.2); }
  90% { transform: translate3d(92vw, 12vh, 0) rotate(1390deg) scale(.9); }
  100% { transform: translate3d(calc(100vw + 180px), -8vh, 0) rotate(1620deg) scale(1.15); filter: drop-shadow(9px 11px 0 #0007) hue-rotate(0deg); }
}
@keyframes mobFlightReverse {
  0% { transform: translate3d(calc(100vw + 180px), -12vh, 0) rotate(0deg) scale(1.3); filter: drop-shadow(-10px 12px 0 #0007) hue-rotate(0deg); }
  15% { transform: translate3d(88vw, 16vh, 0) rotate(-290deg) scale(.7); }
  32% { transform: translate3d(67vw, -21vh, 0) rotate(-570deg) scale(1.25); }
  49% { transform: translate3d(51vw, 24vh, 0) rotate(-830deg) scale(.8); }
  66% { transform: translate3d(34vw, -16vh, 0) rotate(-1110deg) scale(1.4); filter: drop-shadow(12px 7px 0 #0008) hue-rotate(-55deg); }
  84% { transform: translate3d(14vw, 20vh, 0) rotate(-1370deg) scale(.75); }
  100% { transform: translate3d(-180px, -5vh, 0) rotate(-1620deg) scale(1.15); filter: drop-shadow(-10px 12px 0 #0007) hue-rotate(0deg); }
}
@keyframes groundScroll { to { background-position: 56px 0, 56px 0; } }
@keyframes sunPulse { 50% { transform: scale(1.12); box-shadow: 0 0 0 22px #ffe45344; } }
@keyframes panelFloat { 50% { transform: translateY(-7px); } }
@keyframes titleMine { 50% { transform: translate(3px, -3px); text-shadow: 7px 7px 0 #1c1c1c, 10px 10px 0 #4a7d2d; } }
@keyframes buttonMine { 50% { box-shadow: inset 5px 5px #8bd969, inset -5px -5px #2d682c, 9px 9px 0 #111; } }
@keyframes previewBob { 50% { transform: translateY(-8px) rotate(1deg); } }
@keyframes resultPop { from { opacity: 0; transform: scale(.65); } }
@keyframes verdictBounce { 50% { transform: translateY(-5px) scale(1.03); } }

@media (max-width: 600px) {
  main { margin: 30px auto 130px; padding: 18px; }
  fieldset, #result { padding: 15px; }
  button { min-width: 0; width: 100%; }
  .flyer { --size: 46px; }
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: .001ms !important;
    animation-iteration-count: 1 !important;
  }
}
</style>
</head>
<body>
<div class="pixel-sky" aria-hidden="true">
  <img class="flyer creeper" src="https://mc-heads.net/head/MHF_Creeper/160" alt="" decoding="async" onerror="this.hidden=true">
  <img class="flyer slime" src="https://mc-heads.net/head/MHF_Slime/160" alt="" decoding="async" onerror="this.hidden=true">
  <img class="flyer pig" src="https://mc-heads.net/head/MHF_Pig/160" alt="" decoding="async" onerror="this.hidden=true">
  <img class="flyer steve" src="https://mc-heads.net/player/MHF_Steve/240" alt="" decoding="async" onerror="this.hidden=true">
  <img class="flyer alex" src="https://mc-heads.net/player/MHF_Alex/240" alt="" decoding="async" onerror="this.hidden=true">
</div>
<main>
<p><strong>SHI / COATING INSPECTION / LOCAL</strong></p>
<hr>
<h1>선박 도색 품질 검사</h1>
<p>이미지를 투입하고 판정을 확인하세요.</p>
<p><strong>주의:</strong> 실험용 모델입니다. 실제 품질 판정에 사용하지 마세요.</p>
<hr>
<form id="form">
<fieldset>
<legend>검사 입력</legend>
<p><label for="image">검사 이미지 (JPG · PNG · WEBP · BMP, 최대 20 MB)</label></p>
<p><input id="image" name="image" type="file" accept="image/jpeg,image/png,image/webp,image/bmp" required></p>
<img id="preview" alt="검사할 이미지 미리보기" width="640" hidden>
<p><button id="submit" type="submit">분석 실행</button></p>
<p id="error" role="alert"></p>
</fieldset>
</form>
<section id="result" hidden aria-live="polite">
<h2>판정 결과</h2>
<p><strong id="verdict"></strong></p>
<p id="className"></p>
<table>
<caption>클래스별 모델 출력</caption>
<thead><tr><th scope="col">클래스</th><th scope="col">확률</th></tr></thead>
<tbody id="probabilities"></tbody>
</table>
<p><small>확률은 모델 출력값이며 보정된 신뢰도를 의미하지 않습니다.</small></p>
</section>
<hr>
<p><small>입력: RGB 224 × 224 · 픽셀값 ÷ 255<br>이미지 파일은 서버 디스크에 저장하지 않습니다.</small></p>
</main>
<p class="asset-credit"><small>Character renders provided by <a href="https://mc-heads.net" target="_blank" rel="noopener noreferrer">MCHeads</a></small></p>
<script>
const form=document.getElementById('form'),input=document.getElementById('image'),button=document.getElementById('submit'),error=document.getElementById('error'),result=document.getElementById('result');let url;
input.addEventListener('change',()=>{error.textContent='';result.hidden=true;if(url)URL.revokeObjectURL(url);const file=input.files[0];document.getElementById('preview').hidden=!file;if(file){url=URL.createObjectURL(file);document.getElementById('preview').src=url}});
form.addEventListener('submit',async e=>{e.preventDefault();button.disabled=true;button.textContent='분석 중...';error.textContent='';result.hidden=true;try{const response=await fetch('/predict',{method:'POST',body:new FormData(form)});const data=await response.json();if(!response.ok)throw new Error(data.error||'분석에 실패했습니다.');document.getElementById('verdict').textContent='최종 판정: '+data.verdict;document.getElementById('className').textContent='예측 클래스: '+data.predicted_class;const rows=data.probabilities.map(item=>{const tr=document.createElement('tr'),name=document.createElement('td'),prob=document.createElement('td');name.textContent=item.class_name;prob.textContent=(item.probability*100).toFixed(2)+'%';tr.append(name,prob);return tr});document.getElementById('probabilities').replaceChildren(...rows);result.hidden=false}catch(e){error.textContent=e.message}finally{button.disabled=false;button.textContent='분석 실행'}});
</script>
</body></html>"""


def load_model():
    global model
    if model is None:
        if not MODEL_PATH.is_file():
            raise FileNotFoundError(
                f"모델 파일이 없습니다: {MODEL_PATH}\n"
                "Colab에서 받은 ZIP의 coating_classifier.keras를 app.py 옆에 넣으세요."
            )
        model = tf.keras.models.load_model(MODEL_PATH, compile=False)
        if tuple(model.input_shape[1:]) != (224, 224, 3) or model.output_shape[-1] != 3:
            raise ValueError(
                "RGB 224x224 입력과 3클래스 출력을 가진 모델이 필요합니다."
            )
    return model


@app.get("/")
def index():
    return render_template_string(PAGE)


@app.post("/predict")
def predict():
    upload = request.files.get("image")
    if upload is None or not upload.filename:
        return jsonify(error="이미지 파일을 선택하세요."), 400
    try:
        # 학습 때와 동일하게 RGB 변환 → PIL 기본 BICUBIC 리사이즈 → /255
        with Image.open(BytesIO(upload.read())) as image:
            if image.format not in {"JPEG", "PNG", "WEBP", "BMP"}:
                return jsonify(error="JPG, PNG, WEBP, BMP 이미지만 지원합니다."), 400
            if image.width * image.height > 40_000_000:
                return (
                    jsonify(error="이미지 해상도가 너무 큽니다. 크기를 줄여 주세요."),
                    400,
                )
            image = image.convert("RGB").resize((224, 224), Image.Resampling.BICUBIC)
            batch = np.asarray(image, dtype=np.float32)[None, ...] / 255.0
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return (
            jsonify(
                error="이미지를 읽을 수 없습니다. 올바른 이미지 파일을 선택하세요."
            ),
            400,
        )
    try:
        with model_lock:
            probabilities = np.asarray(load_model()(batch, training=False))[0]
        if probabilities.shape != (3,) or not np.isfinite(probabilities).all():
            raise ValueError("모델 예측값이 올바르지 않습니다.")
        class_id = int(np.argmax(probabilities))
        return jsonify(
            predicted_class=CLASS_NAMES[class_id],
            class_id=class_id,
            verdict="양품" if class_id == 2 else "불량",
            probabilities=[
                {"class_name": name, "probability": float(prob)}
                for name, prob in zip(CLASS_NAMES, probabilities)
            ],
            model_status="experimental",
        )
    except Exception:
        app.logger.exception("모델 추론 실패")
        return (
            jsonify(error="모델 추론에 실패했습니다. 서버 터미널의 오류를 확인하세요."),
            500,
        )


@app.errorhandler(413)
def too_large(_error):
    return jsonify(error="이미지는 20 MB 이하로 업로드하세요."), 413


if __name__ == "__main__":
    load_model()
    print("\n내 PC: http://127.0.0.1:5000")
    print("같은 Wi-Fi의 다른 기기: http://<이 PC의 Wi-Fi IPv4 주소>:5000")
    print("Windows에서 Wi-Fi IPv4 주소는 ipconfig 명령으로 확인하세요.\n")
    app.run(host="0.0.0.0", port=5000, debug=False)
