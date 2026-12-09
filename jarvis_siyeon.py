import os
import re
import subprocess
import winsound
from dotenv import load_dotenv
from typecast import Typecast
from typecast.models import TTSRequest

load_dotenv()

API_KEY = os.getenv("TYPECAST_API_KEY", "")
VOICE_ID = os.getenv("TYPECAST_VOICE_ID", "tc_6568164fe05ddffee8b0e271")
MODEL_NAME = os.getenv("TYPECAST_MODEL_NAME", "ssfm-v30")

client = Typecast(api_key=API_KEY)

print("시연 음성 비서가 준비되었습니다. 종료하려면 exit를 입력하세요.\n")

while True:
    question = input("나: ").strip()
    if not question:
        continue
    if question.lower() in ("exit", "quit", "종료"):
        break

    # 1) OpenJarvis에 질문 전달
    result = subprocess.run(
        ["jarvis", "ask", question],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
    )
    raw_answer = result.stdout.strip()
    if not raw_answer:
        print("OpenJarvis 응답 오류:", result.stderr.strip())
        continue

    # 색상 코드와 마크다운 기호 제거
    clean_answer = re.sub(r"\x1b\[[0-9;]*m", "", raw_answer)
    clean_answer = re.sub(r"[*#`]", "", clean_answer).strip()

    print(f"\n시연(자비스): {clean_answer}\n")

    # 2) 타입캐스트 API로 시연 음성 생성(WAV)
    response = client.text_to_speech(
        TTSRequest(
            text=clean_answer,
            model=MODEL_NAME,
            voice_id=VOICE_ID,
        )
    )

    audio_file = "siyeon_reply.wav"
    with open(audio_file, "wb") as f:
        f.write(response.audio_data)

    # 3) 윈도우 스피커로 즉시 재생
    winsound.PlaySound(audio_file, winsound.SND_FILENAME)