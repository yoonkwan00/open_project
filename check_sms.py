import os
import re
from pathlib import Path

from dotenv import load_dotenv
from solapi import SolapiMessageService
from solapi.model import RequestMessage


ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


def main():
    # 1. 환경변수 불러오기
    api_key = os.getenv("SOLAPI_API_KEY", "").strip()
    api_secret = os.getenv("SOLAPI_API_SECRET", "").strip()
    sender = os.getenv("SOLAPI_SENDER", "").strip()
    recipient = os.getenv("SOLAPI_RECIPIENT", "").strip()

    settings = {
        "SOLAPI_API_KEY": api_key,
        "SOLAPI_API_SECRET": api_secret,
        "SOLAPI_SENDER": sender,
        "SOLAPI_RECIPIENT": recipient,
    }

    # 2. 환경변수 검증
    missing = [
        name for name, value in settings.items()
        if not value
    ]

    if missing:
        print("환경변수 설정 오류")
        print("누락된 항목:", ", ".join(missing))
        return 1

    for name, number in [
        ("발신번호", sender),
        ("수신번호", recipient),
    ]:
        if not re.fullmatch(r"010[0-9]{8}", number):
            print(f"{name} 형식 오류")
            return 1

    print("=" * 45)
    print("알뜰냉장 SOLAPI 문자 발송 테스트")
    print("=" * 45)

    print("API Key: 설정 완료")
    print("API Secret: 설정 완료")
    print(f"발신번호: 010-****-{sender[-4:]}")
    print(f"수신번호: 010-****-{recipient[-4:]}")

    # 3. 문자 내용 설정
    message_text = (
        "[알뜰냉장] 문자 알림 연동 테스트입니다."
    )

    print("\n발송할 메시지:")
    print(message_text)

    # 4. 실제 발송 전 사용자 확인
    confirm = input(
        "\n실제 문자 1건을 발송할까요? (y/n): "
    )

    if confirm.strip().lower() != "y":
        print("문자 발송을 취소했습니다.")
        return 0

    try:
        # 5. SOLAPI 서비스 생성
        service = SolapiMessageService(
            api_key=api_key,
            api_secret=api_secret,
        )

        # 6. 문자 요청 생성
        message = RequestMessage(
            from_=sender,
            to=recipient,
            text=message_text,
        )

        # 7. 실제 문자 발송 요청
        response = service.send(message)

        # 8. 발송 접수 결과 확인
        group = response.group_info
        count = group.count

        print("\n" + "=" * 45)
        print("SOLAPI 문자 요청 결과")
        print("=" * 45)

        print(f"Group ID: {group.group_id}")
        print(f"전체 요청: {count.total}")
        print(f"접수 성공: {count.registered_success}")
        print(f"접수 실패: {count.registered_failed}")

        if (
            count.registered_success == 1
            and count.registered_failed == 0
        ):
            print("\n문자 발송 요청 접수 성공!")
            print("휴대폰에서 실제 수신 여부를 확인하세요.")
            return 0

        print("\n문자 발송 접수 결과를 확인하세요.")
        return 1

    except Exception as e:
        print("\n문자 발송 또는 응답 처리 오류")
        print(f"오류 유형: {type(e).__name__}")
        print("SOLAPI 콘솔에서 발송 내역을 확인하세요.")
        print("중복 발송 방지를 위해 즉시 재실행하지 마세요.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())