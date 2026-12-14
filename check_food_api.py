
import os
import json
from pathlib import Path

import httpx
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parent

load_dotenv(ROOT / ".env")

API_KEY = os.getenv("FOOD_API_KEY", "").strip()

BASE_URL = "https://openapi.foodsafetykorea.go.kr/api"
SERVICE_ID = "COOKRCP01"


def test_food_api():

    if not API_KEY:
        print("[실패] FOOD_API_KEY가 설정되지 않았습니다.")
        return

    print("[성공] 인증키 불러오기 완료")
    print("공공 레시피 API 연결 시도 중...")

    url = f"{BASE_URL}/{API_KEY}/{SERVICE_ID}/json/1/5"

    try:
        response = httpx.get(url, timeout=30.0)

        print("HTTP 상태 코드:", response.status_code)

        if response.status_code != 200:
            print("[실패] HTTP 요청 오류")
            return

        data = response.json()

        result = data.get(SERVICE_ID, data)

        result_info = result.get("RESULT", {})

        print("API 응답 코드:", result_info.get("CODE"))
        print("API 응답 메시지:", result_info.get("MSG"))
        print("전체 레시피 수:", result.get("total_count", 0))

        rows = result.get("row", [])

        if not rows:
            print("[실패] 레시피 데이터가 없습니다.")
            return

        print(f"[성공] 레시피 {len(rows)}개 수신")

        for index, recipe in enumerate(rows, start=1):

            print("\n" + "=" * 50)
            print("번호:", index)
            print("레시피 ID:", recipe.get("RCP_SEQ"))
            print("요리명:", recipe.get("RCP_NM"))
            print("조리 방법:", recipe.get("RCP_WAY2"))
            print("요리 분류:", recipe.get("RCP_PAT2"))
            print("필요 재료:", recipe.get("RCP_PARTS_DTLS"))
            print("첫 번째 조리 단계:", recipe.get("MANUAL01"))

        output_path = ROOT / "data" / "food_api_sample.json"

        output_path.parent.mkdir(exist_ok=True)

        output_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=4),
            encoding="utf-8"
        )

        print("\n[성공] API 호출 테스트 완료")
        print("샘플 데이터 저장:", output_path)

    except httpx.TimeoutException:
        print("[실패] API 응답 시간 초과")

    except httpx.RequestError as e:
        print("[실패] API 연결 오류:", type(e).__name__)

    except ValueError:
        print("[실패] JSON 데이터 변환 오류")


if __name__ == "__main__":
    test_food_api()
