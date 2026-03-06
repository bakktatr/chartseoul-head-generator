"""
YouTube 채널 스크래퍼
'차트보는 서울대생' 채널의 영상 자막에서 도입부(첫 1분)를 추출합니다.
YouTube IP 차단 방지를 위해 배치 단위 수집 + 긴 휴식 포함.
"""

from __future__ import annotations

import json
import os
import random
import sys
import time
from youtube_transcript_api import YouTubeTranscriptApi
import yt_dlp

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
INTROS_FILE = os.path.join(DATA_DIR, "intros.json")

# 도입부 기준: 첫 60초
INTRO_SECONDS = 60

# 기본 채널 URL
DEFAULT_CHANNEL_URL = "https://www.youtube.com/@Chasul_trader/videos"

# 요청 간 딜레이 (초)
MIN_DELAY = 10
MAX_DELAY = 20

# 배치 설정: N개마다 긴 휴식
BATCH_SIZE = 5
BATCH_REST_MIN = 90
BATCH_REST_MAX = 150

# 차단 감지 시 대기 시간 (초)
BLOCK_WAIT = 300

# 최대 재시도 횟수
MAX_RETRIES = 3


def get_channel_videos(channel_url: str) -> list[dict]:
    """채널의 모든 영상 ID와 제목을 가져옵니다."""
    print("📡 채널에서 영상 목록을 가져오는 중...")

    ydl_opts = {
        "extract_flat": True,
        "quiet": True,
        "no_warnings": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        result = ydl.extract_info(channel_url, download=False)
        entries = result.get("entries", [])

    videos = []
    for entry in entries:
        video_id = entry.get("id")
        title = entry.get("title", "제목 없음")
        if video_id:
            videos.append({"video_id": video_id, "title": title})

    print(f"✅ 총 {len(videos)}개 영상 발견")
    return videos


def is_ip_blocked(error_msg: str) -> bool:
    """에러 메시지가 IP 차단인지 확인합니다."""
    block_keywords = [
        "blocking requests from your IP",
        "Too Many Requests",
        "Max retries exceeded",
        "Connection reset by peer",
        "SSLEOFError",
        "ConnectionResetError",
        "HTTP Error 429",
        "Sign in to confirm",
        "bot detection",
        "HTTP Error 403",
    ]
    return any(kw.lower() in str(error_msg).lower() for kw in block_keywords)


def extract_intro_transcript(video_id: str, max_seconds: int = INTRO_SECONDS) -> str | None:
    """영상의 자막에서 첫 N초까지의 텍스트를 추출합니다."""
    api = YouTubeTranscriptApi()
    transcript = api.fetch(video_id, languages=["ko"])

    # 첫 N초까지의 자막만 추출
    intro_parts = []
    for snippet in transcript:
        if snippet.start <= max_seconds:
            intro_parts.append(snippet.text)
        else:
            break

    if not intro_parts:
        return None

    return " ".join(intro_parts)


def save_intros(intros_dict: dict) -> int:
    """현재까지 수집된 데이터를 파일에 저장합니다."""
    intros_list = list(intros_dict.values())
    with open(INTROS_FILE, "w", encoding="utf-8") as f:
        json.dump(intros_list, f, ensure_ascii=False, indent=2)
    return len(intros_list)


def scrape_channel(channel_url: str):
    """채널의 모든 영상 도입부를 스크래핑하여 저장합니다."""
    os.makedirs(DATA_DIR, exist_ok=True)

    # URL에 /videos 경로 추가 (없으면)
    if not channel_url.endswith("/videos"):
        channel_url = channel_url.rstrip("/") + "/videos"

    # 기존 데이터 로드
    existing_intros = {}
    if os.path.exists(INTROS_FILE):
        with open(INTROS_FILE, "r", encoding="utf-8") as f:
            existing_data = json.load(f)
            existing_intros = {item["video_id"]: item for item in existing_data}
        print(f"📂 기존 데이터: {len(existing_intros)}개 영상")

    # 영상 목록 가져오기
    videos = get_channel_videos(channel_url)

    # 새로운 영상만 스크래핑
    new_count = 0
    fail_count = 0
    skip_count = 0
    total_new = sum(1 for v in videos if v["video_id"] not in existing_intros)

    if total_new == 0:
        print("✅ 모든 영상이 이미 수집되어 있습니다.")
        return list(existing_intros.values())

    print(f"🔄 새로 수집할 영상: {total_new}개")
    print(f"⏱️  요청 간 딜레이: {MIN_DELAY}~{MAX_DELAY}초")
    print(f"📦 배치: {BATCH_SIZE}개마다 {BATCH_REST_MIN}~{BATCH_REST_MAX}초 휴식\n")

    progress = 0
    batch_count = 0

    for video in videos:
        video_id = video["video_id"]

        if video_id in existing_intros:
            continue

        progress += 1
        batch_count += 1
        title_short = video["title"][:50]
        print(f"  [{progress}/{total_new}] {title_short}... ", end="", flush=True)

        # 재시도 로직
        success = False
        for attempt in range(MAX_RETRIES):
            try:
                intro_text = extract_intro_transcript(video_id)

                if intro_text:
                    existing_intros[video_id] = {
                        "video_id": video_id,
                        "title": video["title"],
                        "intro_text": intro_text,
                    }
                    new_count += 1
                    print("✅")
                else:
                    skip_count += 1
                    print("⏭️ (자막 없음)")
                success = True
                break

            except Exception as e:
                error_msg = str(e)

                if is_ip_blocked(error_msg):
                    wait_time = BLOCK_WAIT * (attempt + 1)

                    if attempt < MAX_RETRIES - 1:
                        print(f"\n    ⚠️ IP 차단 감지! {wait_time}초 대기 후 재시도 ({attempt+1}/{MAX_RETRIES})...", flush=True)
                        # 중간 저장
                        save_intros(existing_intros)
                        time.sleep(wait_time)
                        print(f"  [{progress}/{total_new}] {title_short}... ", end="", flush=True)
                    else:
                        print(f"\n    ❌ {MAX_RETRIES}회 재시도 모두 실패. 중단합니다.")
                        fail_count += 1
                        save_intros(existing_intros)
                        total_saved = len(existing_intros)
                        print(f"\n⛔ IP 차단으로 중단됨!")
                        print(f"  ✅ 새로 추가: {new_count}개")
                        print(f"  ⏭️ 자막 없음: {skip_count}개")
                        print(f"  ❌ 차단 실패: {fail_count}개")
                        print(f"  ⏳ 미처리: {total_new - progress}개")
                        print(f"📁 총 저장된 도입부: {total_saved}개 → {INTROS_FILE}")
                        print(f"\n💡 1~2시간 후 다시 실행하면 나머지를 이어서 수집합니다.")
                        return list(existing_intros.values())
                else:
                    skip_count += 1
                    print(f"⏭️ (자막 없음)")
                    success = True
                    break

        # 배치 단위 휴식
        if batch_count >= BATCH_SIZE:
            saved = save_intros(existing_intros)
            rest = random.uniform(BATCH_REST_MIN, BATCH_REST_MAX)
            print(f"    💾 저장 완료 (총 {saved}개) — ☕ {rest:.0f}초 배치 휴식")
            time.sleep(rest)
            batch_count = 0
        else:
            # 일반 딜레이
            delay = random.uniform(MIN_DELAY, MAX_DELAY)
            time.sleep(delay)

    # 최종 저장
    total_saved = save_intros(existing_intros)

    print(f"\n🎉 완료!")
    print(f"  ✅ 새로 추가: {new_count}개")
    print(f"  ⏭️ 자막 없음: {skip_count}개")
    print(f"  ❌ 실패: {fail_count}개")
    print(f"📁 총 저장된 도입부: {total_saved}개 → {INTROS_FILE}")

    return list(existing_intros.values())


if __name__ == "__main__":
    channel_url = DEFAULT_CHANNEL_URL

    if len(sys.argv) > 1:
        channel_url = sys.argv[1]

    print(f"🔍 채널: {channel_url}")
    print(f"⏱️  도입부 기준: 첫 {INTRO_SECONDS}초\n")

    scrape_channel(channel_url)
