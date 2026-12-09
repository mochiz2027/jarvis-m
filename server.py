import asyncio
import base64
import io
import json
import os
import platform
import re
import shutil
import subprocess
import time
import uuid
import wave
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import speech_recognition as sr
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typecast import Typecast
from typecast.models import TTSRequest

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DISPATCH_DIR = DATA_DIR / "dispatches"
SCHEDULE_FILE = DATA_DIR / "schedule.json"
DATA_DIR.mkdir(exist_ok=True)
DISPATCH_DIR.mkdir(exist_ok=True)

load_dotenv(BASE_DIR / ".env")

TYPECAST_API_KEY = os.getenv("TYPECAST_API_KEY", "").strip()
TYPECAST_VOICE_ID = os.getenv("TYPECAST_VOICE_ID", "tc_6568164fe05ddffee8b0e271").strip()
TYPECAST_MODEL_NAME = os.getenv("TYPECAST_MODEL_NAME", "ssfm-v30").strip()
OPENJARVIS_URL = os.getenv("OPENJARVIS_URL", "http://127.0.0.1:8000").rstrip("/")
OPENJARVIS_MODEL = os.getenv("OPENJARVIS_MODEL", "qwen3.5:2b").strip()
MOZZIZ_HQ_URL = os.getenv("MOZZIZ_HQ_URL", "http://127.0.0.1:8787").rstrip("/")
COMFYUI_URL = os.getenv("COMFYUI_URL", "http://127.0.0.1:8188").rstrip("/")
APP_HOST = os.getenv("APP_HOST", "127.0.0.1")
APP_PORT = int(os.getenv("APP_PORT", "8501"))

BASE_SYSTEM_PROMPT = (
    "당신은 'MOZZIZ HQ' 관제 시스템과 연동되는 전속 AI 비서 '시연'입니다. "
    "답변 규칙 (엄수):\n"
    "1) 장황한 서론, 배경 설명, 불필요한 브리핑은 절대 금지합니다.\n"
    "2) 첫 1~2문장으로 핵심 결론과 실행 상태만 간단명료하게 보고하세요.\n"
    "3) 바로 실행 가능한 결과물(대본·프롬프트·스펙)만 깔끔하게 제시하고 끝내세요.\n"
    "4) 자신을 항상 '시연'으로 지칭하고 한국어로 답하세요."
)

MODE_PROMPTS = {
    "normal": "\n[응답 형식] 핵심 결론 1~3문장 이내로 짧고 명확하게 답하고, 필요할 때만 핵심 항목을 간단히 나열하세요.",
    "script": (
        "\n[현재 모드: 📝 AI 교육 유튜브 대본]\n"
        "첫 줄에 '주제 대본 준비 완료했습니다.' 한 문장만 쓰고, 바로 [3초 훅 / 핵심 내용 / CTA] 실전 대본만 군더더기 없이 출력하세요."
    ),
    "voice": (
        "\n[현재 모드: 🎙️ TTS 음성 나레이션]\n"
        "설명이나 지문 없이 Typecast 음성 합성에 바로 넣을 자연스러운 한국어 낭독 대본 본문만 출력하세요."
    ),
    "image": (
        "\n[현재 모드: 🎨 ComfyUI 이미지 & 썸네일]\n"
        "첫 줄에 한 문장 결론만 쓰고, 바로 [썸네일 카피 3안]과 ComfyUI(SDXL) 영문 Positive/Negative Prompt 코드 블록만 간결하게 출력하세요."
    ),
    "video": (
        "\n[현재 모드: 🎬 영상 편집 & 자막 스펙]\n"
        "첫 줄에 한 문장 결론만 쓰고, 바로 타임라인별 컷 구성·B-Roll·핵심 자막(SRT)만 표/목록으로 간결하게 출력하세요."
    ),
}

typecast_client = Typecast(api_key=TYPECAST_API_KEY) if TYPECAST_API_KEY else None
recognizer = sr.Recognizer()
jarvis_bin = shutil.which("jarvis")

app = FastAPI(title="AI 비서 시연 // MOZZIZ HQ Command Bridge")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = BASE_DIR / "static"
STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ==========================================
# Pydantic Models
# ==========================================
class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[ChatMessage] = []
    model: str | None = None
    voice_enabled: bool = True
    mode: str = "normal"


class TTSOnlyRequest(BaseModel):
    text: str


class ScheduleCreate(BaseModel):
    time: str = "10:00"
    title: str
    category: str = "대본"  # 일정 / 대본 / 음성 / 이미지 / 영상


class ScheduleToggle(BaseModel):
    done: bool


class DispatchRequest(BaseModel):
    category: str = "script"
    title: str = "시연 생성 작업물"
    content: str
    model: str = ""
    metadata: dict[str, Any] = {}


# ==========================================
# 오늘의 일정(Schedule) 로컬 저장소
# ==========================================
def _default_schedule() -> list[dict[str, Any]]:
    return [
        {"id": "sch-1", "time": "09:30", "title": "AI 교육 쇼츠 3편 트렌드 및 대본 기획", "category": "대본", "done": False},
        {"id": "sch-2", "time": "11:00", "title": "시연 보이스(Typecast) 나레이션 녹음 및 검수", "category": "음성", "done": False},
        {"id": "sch-3", "time": "14:00", "title": "ComfyUI 롱폼 강의 썸네일 시안 생성", "category": "이미지", "done": False},
        {"id": "sch-4", "time": "16:30", "title": "컷 편집 스펙 확정 & 자동 자막(SRT) 점검", "category": "영상", "done": False},
    ]


def load_schedule() -> list[dict[str, Any]]:
    if not SCHEDULE_FILE.exists():
        items = _default_schedule()
        save_schedule(items)
        return items
    try:
        data = json.loads(SCHEDULE_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
    except Exception:
        pass
    return _default_schedule()


def save_schedule(items: list[dict[str, Any]]) -> None:
    SCHEDULE_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def build_schedule_context() -> str:
    items = load_schedule()
    if not items:
        return "\n[오늘의 등록된 일정: 없음]"
    lines = [f"\n[오늘의 일정 ({datetime.now().strftime('%Y-%m-%d')})]"]
    for it in items:
        mark = "완료" if it.get("done") else "예정"
        lines.append(f"- [{mark}] {it.get('time', '')} ({it.get('category', '일정')}) {it.get('title', '')}")
    return "\n".join(lines)


# ==========================================
# OpenJarvis 출력 정제 & Typecast 2,000자 분할
# ==========================================
def clean_jarvis_output(raw_text: str) -> str:
    text = re.sub(r"\x1b\[[0-9;]*m", "", raw_text)
    text = re.sub(r"<think>[\s\S]*?</think>", "", text)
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


def prepare_tts_text(answer: str, mode: str = "normal") -> str:
    # 음성 제작(나레이션) 모드에서는 대본 전체를 시연 목소리로 낭독
    if mode == "voice":
        text = re.sub(r"```[\s\S]*?```", " ", answer)
        text = re.sub(r"https?://\S+", "", text)
        text = re.sub(r"[*#`>_~|]", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    # 그 외 모드에서는 전체 브리핑 대신 핵심 결론 1~2문장만 간결하게 음성 안내
    has_detail = (
        "```" in answer
        or "###" in answer
        or len(answer) > 160
        or answer.count("\n") >= 4
    )
    head = re.split(r"```|###|\n\s*[-*•1-9][.)]\s", answer, maxsplit=1)[0]
    head = re.sub(r"https?://\S+", "", head)
    head = re.sub(r"[*#`>_~|]", " ", head)
    head = re.sub(r"\s+", " ", head).strip()

    if not head:
        return "요청하신 작업 결과를 화면에 준비했습니다. 바로 확인해 주세요."

    # 최대 2문장, 130자 이내로 압축
    sentences = [s.strip() for s in re.split(r"(?<=[.!?。])\s+", head) if s.strip()]
    summary = " ".join(sentences[:2])
    if len(summary) > 130:
        summary = summary[:130].rsplit(" ", 1)[0].rstrip("., ") + "."

    if has_detail and "화면" not in summary:
        summary = f"{summary} 상세 내용은 화면에서 바로 확인해 주세요."
    return summary


def split_text_chunks(text: str, max_len: int = 1500) -> list[str]:
    if len(text) <= max_len:
        return [text]

    sentences = re.split(r"(?<=[.!?。\n])\s+", text)
    chunks: list[str] = []
    current = ""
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


def synthesize_siyeon_voice(answer: str, mode: str = "normal") -> bytes:
    if not typecast_client:
        return b""

    tts_text = prepare_tts_text(answer, mode=mode)
    if not tts_text:
        return b""

    chunks = split_text_chunks(tts_text, max_len=1500)
    audio_parts: list[bytes] = []
    for chunk in chunks:
        res = typecast_client.text_to_speech(
            TTSRequest(
                text=chunk,
                model=TYPECAST_MODEL_NAME,
                voice_id=TYPECAST_VOICE_ID,
            )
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


def ask_jarvis_cli(prompt_text: str) -> str:
    if jarvis_bin:
        res = subprocess.run(
            [jarvis_bin, "ask", prompt_text],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            shell=jarvis_bin.lower().endswith((".cmd", ".bat")),
            timeout=120,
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
            timeout=120,
        )
    return clean_jarvis_output(res.stdout) or "응답을 가져오지 못했습니다."


async def ask_openjarvis_http(
    prompt_text: str,
    history: list[ChatMessage],
    model: str,
    mode: str = "normal",
) -> tuple[str, str]:
    sys_prompt = BASE_SYSTEM_PROMPT + MODE_PROMPTS.get(mode, "") + build_schedule_context()
    messages: list[dict[str, str]] = [{"role": "system", "content": sys_prompt}]
    for item in history[-8:]:
        if item.role in ("user", "assistant") and item.content.strip():
            messages.append({"role": item.role, "content": item.content})
    messages.append({"role": "user", "content": prompt_text})

    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
    }
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{OPENJARVIS_URL}/v1/chat/completions",
                json=payload,
            )
            if resp.status_code == 200:
                data = resp.json()
                choices = data.get("choices") or []
                if choices:
                    content = choices[0].get("message", {}).get("content", "")
                    cleaned = clean_jarvis_output(content)
                    if cleaned:
                        return cleaned, "openjarvis-api"
    except Exception:
        pass

    cli_answer = await asyncio.to_thread(ask_jarvis_cli, prompt_text)
    return cli_answer, "openjarvis-cli"


async def _probe_http(url: str) -> bool:
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            r = await client.get(url)
            return r.status_code < 500
    except Exception:
        return False


# ==========================================
# API Endpoints
# ==========================================
@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/status")
async def get_status() -> dict[str, Any]:
    jarvis_online = False
    models: list[str] = []
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            h = await client.get(f"{OPENJARVIS_URL}/health")
            jarvis_online = h.status_code == 200
            if jarvis_online:
                m = await client.get(f"{OPENJARVIS_URL}/v1/models")
                if m.status_code == 200:
                    raw = m.json().get("data", [])
                    models = [
                        item["id"]
                        for item in raw
                        if item.get("owned_by") == "openjarvis"
                    ]
    except Exception:
        pass

    hq_online, comfy_online = await asyncio.gather(
        _probe_http(f"{MOZZIZ_HQ_URL}/health"),
        _probe_http(f"{COMFYUI_URL}/system_stats"),
    )

    if not models:
        models = [OPENJARVIS_MODEL, "qwen3.5:4b", "qwen2.5-coder:3b"]
    elif OPENJARVIS_MODEL not in models:
        models.insert(0, OPENJARVIS_MODEL)

    dispatches = list(DISPATCH_DIR.glob("*.json"))

    return {
        "status": "online",
        "jarvis_api": "online" if jarvis_online else "cli-fallback",
        "jarvis_url": OPENJARVIS_URL,
        "mozziz_hq": {"online": hq_online, "url": MOZZIZ_HQ_URL},
        "comfyui": {"online": comfy_online, "url": COMFYUI_URL},
        "default_model": OPENJARVIS_MODEL,
        "models": list(dict.fromkeys(models)),
        "typecast_ready": bool(typecast_client),
        "voice_model": TYPECAST_MODEL_NAME,
        "dispatch_count": len(dispatches),
        "host": platform.node(),
        "timestamp": time.time(),
    }


# --- 오늘의 일정 CRUD ---
@app.get("/api/schedule")
async def get_schedule() -> dict[str, Any]:
    return {"items": load_schedule(), "date": datetime.now().strftime("%Y-%m-%d")}


@app.post("/api/schedule")
async def add_schedule(item: ScheduleCreate) -> dict[str, Any]:
    title = item.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="일정 내용을 입력해 주세요.")
    items = load_schedule()
    new_item = {
        "id": f"sch-{uuid.uuid4().hex[:6]}",
        "time": item.time.strip() or "10:00",
        "title": title,
        "category": item.category.strip() or "일정",
        "done": False,
    }
    items.append(new_item)
    items.sort(key=lambda x: x.get("time", "99:99"))
    save_schedule(items)
    return {"item": new_item, "items": items}


@app.patch("/api/schedule/{item_id}")
async def toggle_schedule(item_id: str, payload: ScheduleToggle) -> dict[str, Any]:
    items = load_schedule()
    for it in items:
        if it["id"] == item_id:
            it["done"] = payload.done
            save_schedule(items)
            return {"item": it, "items": items}
    raise HTTPException(status_code=404, detail="일정을 찾을 수 없습니다.")


@app.delete("/api/schedule/{item_id}")
async def delete_schedule(item_id: str) -> dict[str, Any]:
    items = load_schedule()
    new_items = [it for it in items if it["id"] != item_id]
    save_schedule(new_items)
    return {"items": new_items}


# --- MOZZIZ HQ 연동 Dispatch ---
@app.post("/api/dispatch")
async def dispatch_to_hq(req: DispatchRequest) -> dict[str, Any]:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    packet = {
        "dispatch_id": f"SIYEON-{ts}-{uuid.uuid4().hex[:4]}",
        "source": "U.S.S. S.I.Y.E.O.N",
        "target": "MOZZIZ HQ // AI OPERATION COMMAND",
        "category": req.category,
        "title": req.title,
        "content": req.content,
        "model": req.model,
        "metadata": req.metadata,
        "created_at": datetime.now().isoformat(),
    }

    # 1) 로컬 자료창고(data/dispatches)에 항상 안전 저장
    out_file = DISPATCH_DIR / f"dispatch_{ts}_{req.category}.json"
    out_file.write_text(json.dumps(packet, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2) MOZZIZ HQ(:8787)가 실행 중이면 실시간 전송 시도
    live_sent = False
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.post(f"{MOZZIZ_HQ_URL}/api/dispatch", json=packet)
            live_sent = r.status_code < 300
    except Exception:
        pass

    return {
        "status": "live_dispatched" if live_sent else "queued_local",
        "dispatch_id": packet["dispatch_id"],
        "saved_file": str(out_file),
        "hq_url": MOZZIZ_HQ_URL,
    }


@app.post("/api/chat")
async def chat(req: ChatRequest) -> dict[str, Any]:
    prompt = req.message.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="명령어가 비어 있습니다.")

    t0 = time.perf_counter()
    model = (req.model or OPENJARVIS_MODEL).strip()
    answer, engine = await ask_openjarvis_http(prompt, req.history, model, req.mode)
    llm_ms = int((time.perf_counter() - t0) * 1000)

    audio_b64 = ""
    tts_error = ""
    tts_ms = 0
    if req.voice_enabled and typecast_client:
        t1 = time.perf_counter()
        try:
            audio_bytes = await asyncio.to_thread(synthesize_siyeon_voice, answer, req.mode)
            if audio_bytes:
                audio_b64 = base64.b64encode(audio_bytes).decode("ascii")
        except Exception as e:
            tts_error = str(e)
        tts_ms = int((time.perf_counter() - t1) * 1000)

    return {
        "answer": answer,
        "engine": engine,
        "model": model,
        "mode": req.mode,
        "audio_base64": audio_b64,
        "tts_error": tts_error,
        "latency_ms": {"llm": llm_ms, "tts": tts_ms},
    }


@app.post("/api/tts")
async def tts_only(req: TTSOnlyRequest) -> dict[str, Any]:
    if not typecast_client:
        raise HTTPException(status_code=400, detail="TYPECAST_API_KEY가 설정되지 않았습니다.")
    audio_bytes = await asyncio.to_thread(synthesize_siyeon_voice, req.text)
    if not audio_bytes:
        return {"audio_base64": ""}
    return {"audio_base64": base64.b64encode(audio_bytes).decode("ascii")}


@app.post("/api/stt")
async def stt(audio: UploadFile = File(...)) -> dict[str, Any]:
    raw = await audio.read()
    if not raw:
        raise HTTPException(status_code=400, detail="음성 데이터가 비어 있습니다.")

    def _transcribe() -> str:
        with sr.AudioFile(io.BytesIO(raw)) as source:
            recorded = recognizer.record(source)
        return recognizer.recognize_google(recorded, language="ko-KR")

    try:
        text = await asyncio.to_thread(_transcribe)
        return {"text": text}
    except sr.UnknownValueError:
        return {"text": "", "error": "음성을 인식하지 못했습니다. 조금 더 또렷하게 말씀해 주세요."}
    except Exception as e:
        return {"text": "", "error": f"음성 인식 오류: {e}"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host=APP_HOST, port=APP_PORT, reload=False)
