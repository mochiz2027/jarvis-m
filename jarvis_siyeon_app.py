import hashlib
import io
import os
import re
import shutil
import subprocess
import wave
import speech_recognition as sr
import streamlit as st
from dotenv import load_dotenv
from typecast import Typecast
from typecast.models import TTSRequest

load_dotenv()

# ==========================================
# 1. 기본 설정 (.env 환경변수 로드)
# ==========================================
API_KEY = os.getenv("TYPECAST_API_KEY", "")
VOICE_ID = os.getenv("TYPECAST_VOICE_ID", "tc_6568164fe05ddffee8b0e271")
MODEL_NAME = os.getenv("TYPECAST_MODEL_NAME", "ssfm-v30")

st.set_page_config(
    page_title="STARSHIP S.I.Y.E.O.N // Command Vessel",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def render_html(raw_html: str) -> None:
    """들여쓰기로 인해 HTML이 코드 블록으로 깨지는 현상을 원천 차단합니다."""
    clean = re.sub(r"^\s+", "", raw_html, flags=re.MULTILINE)
    st.markdown(clean, unsafe_allow_html=True)


# 세션 상태 초기화
if "messages" not in st.session_state:
    st.session_state.messages = []
if "last_audio_hash" not in st.session_state:
    st.session_state.last_audio_hash = None
if "voice_enabled" not in st.session_state:
    st.session_state.voice_enabled = True
if "warp_mode" not in st.session_state:
    st.session_state.warp_mode = False

warp_on = st.session_state.warp_mode
primary = "#f59e0b" if warp_on else "#38bdf8"
secondary = "#ef4444" if warp_on else "#818cf8"
glow = "rgba(245, 158, 11, 0.55)" if warp_on else "rgba(56, 189, 248, 0.45)"
thruster_core = "#fef08a" if warp_on else "#e0f2fe"
thruster_mid = "#f97316" if warp_on else "#38bdf8"
thruster_tail = "rgba(239, 68, 68, 0.0)" if warp_on else "rgba(99, 102, 241, 0.0)"
thruster_height = "95px" if warp_on else "58px"
star_duration = "1.8s" if warp_on else "7s"
nebula_alpha = "0.34" if warp_on else "0.23"

# ==========================================
# 2. 심우주 뷰포트 + 중앙 미래 우주선 선체 디자인
# ==========================================
STARSHIP_UI = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@300;400;500;700&family=Orbitron:wght@500;700;900&display=swap');

.stApp {{
    background: #02040a !important;
    color: #e2e8f0 !important;
    font-family: 'Noto Sans KR', sans-serif !important;
    overflow-x: hidden;
}}

[data-testid="stHeader"] {{
    background: transparent !important;
}}

/* -------- 1) 바깥 우주 배경 (은하수 · 별 · 투명 행성) -------- */
.deep-space {{
    position: fixed;
    inset: 0;
    z-index: 0;
    pointer-events: none;
    overflow: hidden;
    background:
        radial-gradient(ellipse at 16% 18%, rgba(30, 58, 138, 0.32) 0%, transparent 52%),
        radial-gradient(ellipse at 85% 80%, rgba(88, 28, 135, 0.28) 0%, transparent 55%),
        linear-gradient(165deg, #010208 0%, #050a1c 50%, #090518 100%);
}}

/* 은은한 대각선 은하수 */
.milkyway-band {{
    position: absolute;
    top: -30%;
    left: -25%;
    width: 155%;
    height: 160%;
    background:
        radial-gradient(ellipse 68% 16% at 50% 50%, rgba(167, 139, 250, {nebula_alpha}), rgba(56, 189, 248, 0.14) 44%, transparent 76%),
        radial-gradient(ellipse 46% 8% at 52% 49%, rgba(254, 240, 138, 0.13), transparent 68%);
    transform: rotate(-26deg);
    filter: blur(24px);
    animation: milky-drift 18s ease-in-out infinite alternate;
}}

@keyframes milky-drift {{
    0% {{ transform: rotate(-26deg) scale(1); opacity: 0.78; }}
    100% {{ transform: rotate(-24deg) scale(1.06); opacity: 1; }}
}}

/* 반짝이는 별빛 */
.starfield-1, .starfield-2 {{
    position: absolute;
    inset: 0;
    background-repeat: repeat;
}}

.starfield-1 {{
    background-image:
        radial-gradient(1.5px 1.5px at 9% 15%, rgba(255,255,255,0.9), transparent),
        radial-gradient(1px 1px at 23% 62%, rgba(186,230,253,0.8), transparent),
        radial-gradient(2px 2px at 38% 24%, rgba(254,240,138,0.75), transparent),
        radial-gradient(1.5px 1.5px at 56% 79%, rgba(255,255,255,0.85), transparent),
        radial-gradient(1px 1px at 72% 18%, rgba(221,214,254,0.8), transparent),
        radial-gradient(1.5px 1.5px at 88% 49%, rgba(125,211,252,0.85), transparent),
        radial-gradient(1px 1px at 94% 86%, rgba(255,255,255,0.75), transparent),
        radial-gradient(1.5px 1.5px at 15% 88%, rgba(253,224,71,0.65), transparent);
    background-size: 440px 440px;
    opacity: 0.75;
    animation: star-twinkle {star_duration} ease-in-out infinite alternate;
}}

.starfield-2 {{
    background-image:
        radial-gradient(2px 2px at 14% 38%, rgba(255,255,255,0.9), transparent),
        radial-gradient(2px 2px at 47% 14%, rgba(125,211,252,0.85), transparent),
        radial-gradient(1.5px 1.5px at 81% 71%, rgba(254,240,138,0.8), transparent),
        radial-gradient(2px 2px at 29% 76%, rgba(196,181,253,0.8), transparent);
    background-size: 600px 600px;
    opacity: 0.5;
    animation: star-twinkle {star_duration} ease-in-out infinite alternate-reverse;
}}

@keyframes star-twinkle {{
    0% {{ opacity: 0.35; transform: translateY(0px); }}
    100% {{ opacity: 0.92; transform: translateY(6px); }}
}}

/* 투명도 연한 우주 행성 2개 (CSS 순수 렌더링) */
.planet-left {{
    position: absolute;
    top: 10%;
    left: 4%;
    width: 170px;
    height: 170px;
    border-radius: 50%;
    background: radial-gradient(circle at 32% 28%, rgba(196, 181, 253, 0.42), rgba(79, 70, 229, 0.22) 55%, rgba(15, 23, 42, 0.05) 85%);
    box-shadow: 0 0 40px rgba(139, 92, 246, 0.18), inset -18px -18px 32px rgba(2, 6, 23, 0.65);
    opacity: 0.55;
    animation: planet-float 20s ease-in-out infinite alternate;
}}

.planet-left::after {{
    content: "";
    position: absolute;
    top: 50%;
    left: -26%;
    width: 152%;
    height: 36px;
    border-radius: 50%;
    border: 5px solid rgba(186, 230, 253, 0.25);
    border-top-color: rgba(254, 240, 138, 0.28);
    transform: translateY(-50%) rotate(-22deg);
}}

.planet-right {{
    position: absolute;
    bottom: 14%;
    right: 4%;
    width: 140px;
    height: 140px;
    border-radius: 50%;
    background: radial-gradient(circle at 30% 30%, rgba(125, 211, 252, 0.38), rgba(2, 132, 199, 0.18) 58%, rgba(2, 6, 23, 0.05) 88%);
    box-shadow: 0 0 36px rgba(56, 189, 248, 0.18), inset -14px -14px 26px rgba(2, 6, 23, 0.7);
    opacity: 0.5;
    animation: planet-float 24s ease-in-out infinite alternate-reverse;
}}

@keyframes planet-float {{
    0% {{ transform: translateY(0px); }}
    100% {{ transform: translateY(-16px); }}
}}

/* -------- 2) 중앙 미래형 우주선 본체 (메인 컨테이너) -------- */
.block-container {{
    max-width: 860px !important;
    margin: 76px auto 110px auto !important;
    padding: 26px 32px 34px 32px !important;
    position: relative !important;
    z-index: 2 !important;
    /* 우주선 중앙 장갑 선체 */
    background:
        radial-gradient(circle at 50% 0%, rgba(56, 189, 248, 0.12), transparent 45%),
        linear-gradient(180deg, #162038 0%, #0d1426 35%, #090e1c 75%, #11192e 100%) !important;
    border: 2px solid rgba(148, 163, 184, 0.32) !important;
    border-top: 3px solid {primary} !important;
    border-bottom: 3px solid {primary} !important;
    border-radius: 34px 34px 46px 46px !important;
    box-shadow:
        0 0 60px rgba(2, 6, 23, 0.95),
        0 0 36px {glow},
        inset 0 0 30px rgba(56, 189, 248, 0.08),
        inset 0 2px 0 rgba(255, 255, 255, 0.18) !important;
}}

/* 우주선 좌측 델타 날개 (Delta Wing Left) */
.block-container::before {{
    content: "";
    position: absolute;
    top: 150px;
    left: -155px;
    width: 158px;
    height: 390px;
    background:
        linear-gradient(90deg, rgba(56, 189, 248, 0.25) 0%, transparent 18%),
        linear-gradient(160deg, #1e293b 0%, #0f172a 55%, #070b16 100%);
    clip-path: polygon(100% 0%, 100% 100%, 18% 92%, 0% 68%, 62% 24%);
    border-left: 3px solid {primary};
    box-shadow: -12px 10px 30px rgba(0, 0, 0, 0.75);
    pointer-events: none;
    z-index: -1;
}}

/* 우주선 우측 델타 날개 (Delta Wing Right) */
.block-container::after {{
    content: "";
    position: absolute;
    top: 150px;
    right: -155px;
    width: 158px;
    height: 390px;
    background:
        linear-gradient(270deg, rgba(56, 189, 248, 0.25) 0%, transparent 18%),
        linear-gradient(200deg, #1e293b 0%, #0f172a 55%, #070b16 100%);
    clip-path: polygon(0% 0%, 38% 24%, 100% 68%, 82% 92%, 0% 100%);
    border-right: 3px solid {primary};
    box-shadow: 12px 10px 30px rgba(0, 0, 0, 0.75);
    pointer-events: none;
    z-index: -1;
}}

@media (max-width: 1180px) {{
    .block-container::before {{ left: -65px; width: 68px; }}
    .block-container::after {{ right: -65px; width: 68px; }}
}}

/* 우주선 기수(앞코 노즈콘) */
.ship-nose-cone {{
    position: absolute;
    top: -68px;
    left: 50%;
    transform: translateX(-50%);
    width: 340px;
    height: 68px;
    background: linear-gradient(180deg, #334155 0%, #1e293b 55%, #162038 100%);
    clip-path: polygon(50% 0%, 66% 36%, 100% 100%, 0% 100%, 34% 36%);
    border-top: 3px solid {primary};
    display: flex;
    align-items: flex-end;
    justify-content: center;
    padding-bottom: 10px;
    pointer-events: none;
}}

.nose-beacon {{
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: {primary};
    box-shadow: 0 0 16px {primary}, 0 0 32px {primary};
    animation: beacon-blink 1.6s ease-in-out infinite;
}}

@keyframes beacon-blink {{
    0%, 100% {{ opacity: 0.45; transform: scale(0.85); }}
    50% {{ opacity: 1; transform: scale(1.2); }}
}}

/* 하단 트리플 이온 추진 엔진 노즐 & 플라즈마 불꽃 */
.ship-thruster-bay {{
    position: absolute;
    bottom: -34px;
    left: 50%;
    transform: translateX(-50%);
    display: flex;
    gap: 54px;
    align-items: flex-start;
    pointer-events: none;
}}

.thruster-unit {{
    display: flex;
    flex-direction: column;
    align-items: center;
}}

.thruster-nozzle {{
    width: 68px;
    height: 26px;
    background: linear-gradient(180deg, #334155 0%, #0f172a 100%);
    clip-path: polygon(12% 0%, 88% 0%, 100% 100%, 0% 100%);
    border-bottom: 2px solid {primary};
}}

.thruster-flame {{
    width: 44px;
    height: {thruster_height};
    background: linear-gradient(180deg, {thruster_core} 0%, {thruster_mid} 45%, {thruster_tail} 100%);
    clip-path: polygon(10% 0%, 90% 0%, 50% 100%);
    filter: blur(2px);
    opacity: 0.9;
    animation: flame-flicker 0.25s ease-in-out infinite alternate;
}}

@keyframes flame-flicker {{
    0% {{ transform: scaleY(0.92) scaleX(0.96); opacity: 0.82; }}
    100% {{ transform: scaleY(1.06) scaleX(1.04); opacity: 1; }}
}}

/* -------- 3) 우주선 내부 조종석 캐노피 & 자비스 코어 -------- */
.cockpit-canopy {{
    background: radial-gradient(ellipse at 50% 20%, rgba(15, 23, 42, 0.92), rgba(5, 9, 20, 0.96));
    border: 1.5px solid rgba(56, 189, 248, 0.38);
    border-radius: 26px 26px 14px 14px;
    padding: 20px 24px;
    margin-bottom: 16px;
    box-shadow: inset 0 0 28px rgba(56, 189, 248, 0.14), 0 8px 20px rgba(0, 0, 0, 0.5);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
}}

.canopy-left {{
    display: flex;
    align-items: center;
    gap: 18px;
}}

/* 자비스 홀로그램 아크 리액터 */
.arc-core {{
    position: relative;
    width: 64px;
    height: 64px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}}

.arc-ring-1 {{
    position: absolute;
    inset: 0;
    border-radius: 50%;
    border: 2.5px solid {primary};
    border-left-color: transparent;
    border-right-color: {secondary};
    animation: rot-cw 5s linear infinite;
    box-shadow: 0 0 18px {glow};
}}

.arc-ring-2 {{
    position: absolute;
    inset: 10px;
    border-radius: 50%;
    border: 1.5px dashed #bae6fd;
    animation: rot-ccw 3.5s linear infinite;
}}

.arc-center {{
    width: 22px;
    height: 22px;
    border-radius: 50%;
    background: radial-gradient(circle, #ffffff 0%, {primary} 60%, #312e81 100%);
    box-shadow: 0 0 20px {primary};
}}

@keyframes rot-cw {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
@keyframes rot-ccw {{ from {{ transform: rotate(360deg); }} to {{ transform: rotate(0deg); }} }}

.ship-name {{
    font-family: 'Orbitron', sans-serif;
    font-size: 1.38rem;
    font-weight: 900;
    letter-spacing: 2.2px;
    color: #f8fafc;
    text-shadow: 0 0 14px {glow};
}}

.ship-desc {{
    font-size: 0.8rem;
    color: #94a3b8;
    margin-top: 3px;
}}

.ship-gauges {{
    display: flex;
    flex-direction: column;
    gap: 6px;
    align-items: flex-end;
}}

.gauge-chip {{
    font-family: 'Orbitron', sans-serif;
    font-size: 0.68rem;
    letter-spacing: 1.2px;
    padding: 4px 10px;
    border-radius: 6px;
    background: rgba(15, 23, 42, 0.9);
    border: 1px solid {primary};
    color: {primary};
    box-shadow: 0 0 10px {glow};
}}

/* -------- 4) 우주선 내부 계기판 & 물리 스위치 버튼 -------- */
.deck-divider {{
    font-family: 'Orbitron', sans-serif;
    font-size: 0.7rem;
    letter-spacing: 2px;
    color: {primary};
    text-align: center;
    padding: 6px 0;
    margin: 4px 0 10px 0;
    border-top: 1px solid rgba(148, 163, 184, 0.2);
    border-bottom: 1px solid rgba(148, 163, 184, 0.2);
    background: rgba(2, 6, 23, 0.45);
}}

/* 우주선 조종석 입체 버튼 (LED 표시등 + 물리 눌림 효과) */
.stButton > button {{
    width: 100% !important;
    min-height: 54px !important;
    font-family: 'Noto Sans KR', sans-serif !important;
    font-weight: 700 !important;
    font-size: 0.84rem !important;
    color: #f1f5f9 !important;
    background: linear-gradient(180deg, #26334d 0%, #131c31 55%, #0a0f1d 100%) !important;
    border: 1.5px solid rgba(148, 163, 184, 0.35) !important;
    border-top: 3px solid {primary} !important;
    border-radius: 10px !important;
    box-shadow:
        0 6px 0 #040711,
        0 10px 18px rgba(0, 0, 0, 0.65),
        inset 0 1px 0 rgba(255, 255, 255, 0.2) !important;
    transition: all 0.1s ease !important;
}}

.stButton > button:hover {{
    background: linear-gradient(180deg, #324466 0%, #1a2742 60%, #0e1629 100%) !important;
    border-color: {primary} !important;
    box-shadow:
        0 6px 0 #040711,
        0 0 20px {glow},
        inset 0 1px 0 rgba(255, 255, 255, 0.32) !important;
    transform: translateY(-1px) !important;
}}

.stButton > button:active {{
    transform: translateY(5px) !important;
    box-shadow:
        0 1px 0 #040711,
        0 0 26px {glow},
        inset 0 3px 8px rgba(0, 0, 0, 0.8) !important;
}}

/* 중앙 매립형 음성 통신 트랜시버 */
[data-testid="stAudioInput"] {{
    background: radial-gradient(circle at 50% 50%, rgba(15, 23, 42, 0.95), rgba(6, 10, 22, 0.98)) !important;
    border: 1.5px solid {primary} !important;
    border-radius: 14px !important;
    padding: 10px 16px !important;
    margin-top: 6px !important;
    box-shadow: inset 0 0 18px rgba(0, 0, 0, 0.75), 0 0 16px {glow} !important;
}}

[data-testid="stAudioInput"] label {{
    color: #bae6fd !important;
    font-weight: 600 !important;
    font-size: 0.84rem !important;
}}

/* 우주선 내부 홀로그램 통신 스크린 (대화창) */
[data-testid="stChatMessage"] {{
    background: rgba(6, 12, 26, 0.82) !important;
    border: 1px solid rgba(56, 189, 248, 0.28) !important;
    border-left: 3px solid {primary} !important;
    border-radius: 12px !important;
    padding: 14px 18px !important;
    margin-bottom: 10px !important;
    box-shadow: inset 0 0 16px rgba(56, 189, 248, 0.06) !important;
}}

[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {{
    background: rgba(30, 22, 64, 0.76) !important;
    border-color: rgba(168, 85, 247, 0.35) !important;
    border-left: 3px solid #a855f7 !important;
}}

[data-testid="stChatMessage"] p,
[data-testid="stChatMessage"] li,
[data-testid="stChatMessage"] span {{
    color: #f1f5f9 !important;
    line-height: 1.7 !important;
}}

.holo-standby {{
    text-align: center;
    padding: 28px 18px;
    margin: 12px 0;
    border-radius: 12px;
    background: rgba(4, 9, 20, 0.68);
    border: 1px dashed rgba(56, 189, 248, 0.35);
}}

.holo-standby h4 {{
    font-family: 'Orbitron', sans-serif;
    color: {primary};
    letter-spacing: 2px;
    margin-bottom: 6px;
    font-size: 0.95rem;
}}

.holo-standby p {{
    color: #94a3b8;
    font-size: 0.86rem;
    margin: 0;
}}

/* 하단 명령 입력 콘솔 */
[data-testid="stBottom"],
[data-testid="stBottom"] > div,
[data-testid="stBottomBlockContainer"] {{
    background: linear-gradient(to top, rgba(2, 4, 10, 0.95) 60%, transparent 100%) !important;
}}

[data-testid="stChatInput"] {{
    max-width: 820px !important;
    margin: 0 auto !important;
    background: rgba(12, 20, 38, 0.94) !important;
    border: 1.5px solid {primary} !important;
    border-radius: 14px !important;
    box-shadow: 0 0 22px {glow} !important;
}}

[data-testid="stChatInput"] textarea {{
    color: #f8fafc !important;
    caret-color: {primary} !important;
}}

[data-testid="stChatInput"] textarea::placeholder {{
    color: #64748b !important;
}}
</style>

<div class="deep-space">
<div class="milkyway-band"></div>
<div class="starfield-1"></div>
<div class="starfield-2"></div>
<div class="planet-left"></div>
<div class="planet-right"></div>
</div>
"""
render_html(STARSHIP_UI)

# ==========================================
# 3. 우주선 기수(앞코) + 상단 조종석 캐노피 렌더링
# ==========================================
voice_status = "VOICE: ON" if st.session_state.voice_enabled else "VOICE: MUTE"
warp_status = "WARP: ENGAGED" if warp_on else "WARP: STANDBY"

render_html(
    f"""
<div class="ship-nose-cone"><div class="nose-beacon"></div></div>
<div class="cockpit-canopy">
<div class="canopy-left">
<div class="arc-core">
<div class="arc-ring-1"></div>
<div class="arc-ring-2"></div>
<div class="arc-center"></div>
</div>
<div>
<div class="ship-name">U.S.S. S.I.Y.E.O.N // JARVIS</div>
<div class="ship-desc">Starship Bridge Control Deck · Local AI Core × Typecast Neural Voice</div>
</div>
</div>
<div class="ship-gauges">
<span class="gauge-chip">● REACTOR 100%</span>
<span class="gauge-chip">{voice_status}</span>
<span class="gauge-chip">{warp_status}</span>
</div>
</div>
<div class="deck-divider">▸ STARSHIP TACTILE SWITCHBOARD // 조종석 계기판 버튼 ◂</div>
"""
)

client = Typecast(api_key=API_KEY)
recognizer = sr.Recognizer()
jarvis_bin = shutil.which("jarvis")


# ==========================================
# 4. OpenJarvis 정제 & Typecast 2,000자 안전 분할
# ==========================================
def clean_jarvis_output(raw_text: str) -> str:
    text = re.sub(r"\x1b\[[0-9;]*m", "", raw_text)
    marker = "Personal AI, On Personal Devices"
    if marker in text:
        text = text.split(marker, 1)[1]

    cleaned_lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and re.fullmatch(r"[/\\|_\-().,'\"`~^=─━│┌┐└┘\s]+", stripped):
            continue
        cleaned_lines.append(line)

    text = "\n".join(cleaned_lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def prepare_tts_text(answer: str) -> str:
    has_code = "```" in answer
    text = re.sub(r"```[\s\S]*?```", " 코드는 선체 화면에서 확인해 주세요. ", answer)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[*#`>_~|]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if not text and has_code:
        return "요청하신 코드를 조종석 화면에 출력했습니다."
    return text


def split_text_chunks(text: str, max_len: int = 1500) -> list[str]:
    if len(text) <= max_len:
        return [text]

    sentences = re.split(r"(?<=[.!?。\n])\s+", text)
    chunks, current = [], ""
    for sent in sentences:
        if len(sent) > max_len:
            if current:
                chunks.append(current.strip())
                current = ""
            for i in range(0, len(sent), max_len):
                chunks.append(sent[i : i + max_len].strip())
        elif len(current) + len(sent) + 1 <= max_len:
            current = f"{current} {sent}".strip()
        else:
            if current:
                chunks.append(current.strip())
            current = sent
    if current:
        chunks.append(current.strip())
    return [c for c in chunks if c]


def synthesize_siyeon_voice(answer: str) -> bytes:
    tts_text = prepare_tts_text(answer)
    if not tts_text:
        return b""

    chunks = split_text_chunks(tts_text, max_len=1500)
    audio_parts = []
    for chunk in chunks:
        res = client.text_to_speech(
            TTSRequest(text=chunk, model=MODEL_NAME, voice_id=VOICE_ID)
        )
        if res.audio_data:
            audio_parts.append(res.audio_data)

    if not audio_parts:
        return b""
    if len(audio_parts) == 1:
        return audio_parts[0]

    try:
        out_buf = io.BytesIO()
        with wave.open(out_buf, "wb") as out_wav:
            for idx, part in enumerate(audio_parts):
                with wave.open(io.BytesIO(part), "rb") as in_wav:
                    if idx == 0:
                        out_wav.setparams(in_wav.getparams())
                    out_wav.writeframes(in_wav.readframes(in_wav.getnframes()))
        return out_buf.getvalue()
    except Exception:
        return audio_parts[0]


def ask_jarvis(prompt_text: str) -> str:
    if jarvis_bin:
        res = subprocess.run(
            [jarvis_bin, "ask", prompt_text],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            shell=jarvis_bin.lower().endswith((".cmd", ".bat")),
        )
    else:
        env = os.environ.copy()
        env["JARVIS_Q"] = prompt_text
        res = subprocess.run(
            ["powershell", "-Command", "jarvis ask $env:JARVIS_Q"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            env=env,
        )
    return clean_jarvis_output(res.stdout) or "응답을 가져오지 못했습니다."


# ==========================================
# 5. 우주선 내부 물리 버튼 5개 + 중앙 마이크 통신기
# ==========================================
quick_prompt = None
b1, b2, b3, b4, b5 = st.columns(5)

with b1:
    if st.button("🛰️ 브리핑 가동"):
        quick_prompt = "우주선 AI 비서 시연으로서 현재 함선과 시스템 상태를 짧고 멋지게 브리핑해줘."

with b2:
    if st.button("💡 아이디어 엔진"):
        quick_prompt = "오늘 바로 실행해볼 만한 창의적인 아이디어 3가지를 핵심만 짧게 제안해줘."

with b3:
    v_label = "🟢 음성: ON" if st.session_state.voice_enabled else "🔴 음성: OFF"
    if st.button(v_label):
        st.session_state.voice_enabled = not st.session_state.voice_enabled
        st.rerun()

with b4:
    w_label = "🟡 워프: 가동" if warp_on else "🔵 워프: 대기"
    if st.button(w_label):
        st.session_state.warp_mode = not st.session_state.warp_mode
        st.rerun()

with b5:
    if st.button("🗑️ 로그 초기화"):
        st.session_state.messages = []
        st.rerun()

audio_input = st.audio_input("🎤 함선 중앙 음성 통신기 (마이크 클릭 → 말하기 → ■ 정지 클릭)")

render_html('<div class="deck-divider">▸ HOLOGRAPHIC COMM SCREEN // 선체 중앙 통신 홀로그램 ◂</div>')

# ==========================================
# 6. 선체 내부 홀로그램 대화창
# ==========================================
if not st.session_state.messages:
    render_html(
        """
<div class="holo-standby">
<h4>STARSHIP SYSTEMS ONLINE · AWAITING COMMAND</h4>
<p>우주선 계기판 버튼을 누르거나, 중앙 마이크·하단 입력창으로 시연에게 명령을 내려주세요.</p>
</div>
"""
    )

for msg in st.session_state.messages:
    avatar = "🛸" if msg["role"] == "assistant" else "👨‍🚀"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("audio"):
            st.audio(msg["audio"], format="audio/wav")

# 하단 트리플 이온 엔진 노즐 부착
render_html(
    """
<div class="ship-thruster-bay">
<div class="thruster-unit"><div class="thruster-nozzle"></div><div class="thruster-flame"></div></div>
<div class="thruster-unit"><div class="thruster-nozzle"></div><div class="thruster-flame"></div></div>
<div class="thruster-unit"><div class="thruster-nozzle"></div><div class="thruster-flame"></div></div>
</div>
"""
)

# ==========================================
# 7. 입력 통합 처리 (계기판 버튼 / 키보드 / 마이크)
# ==========================================
chat_text = st.chat_input("함선 명령을 입력하세요...")
prompt = quick_prompt or chat_text

if not prompt and audio_input is not None:
    audio_raw = audio_input.getvalue()
    audio_hash = hashlib.md5(audio_raw).hexdigest()
    if audio_hash != st.session_state.last_audio_hash:
        st.session_state.last_audio_hash = audio_hash
        with st.spinner("함선 음성 통신 해독 중..."):
            try:
                with sr.AudioFile(io.BytesIO(audio_raw)) as source:
                    recorded = recognizer.record(source)
                prompt = recognizer.recognize_google(recorded, language="ko-KR")
            except sr.UnknownValueError:
                st.warning("음성을 인식하지 못했습니다. 마이크에 가까이 대고 말씀한 뒤 ■ 정지를 눌러주세요.")
            except Exception as e:
                st.error(f"음성 인식 오류: {e}")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="👨‍🚀"):
        st.markdown(prompt)

    with st.chat_message("assistant", avatar="🛸"):
        with st.spinner("자비스 주 컴퓨터 연산 중..."):
            answer = ask_jarvis(prompt)

        st.markdown(answer)

        audio_bytes = b""
        if st.session_state.voice_enabled:
            with st.spinner("시연 음성 송출 중..."):
                try:
                    audio_bytes = synthesize_siyeon_voice(answer)
                except Exception as e:
                    st.warning(f"음성 합성 오류(텍스트는 정상 출력됨): {e}")

        if audio_bytes:
            st.audio(audio_bytes, format="audio/wav", autoplay=True)

        st.session_state.messages.append(
            {"role": "assistant", "content": answer, "audio": audio_bytes}
        )