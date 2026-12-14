# NOTICE

알뜰냉장은 MIT 라이선스로 배포되며, 아래 서드파티 소프트웨어, 모델 가중치 및 공공데이터를 사용합니다.

## 1. AI 및 이미지 처리

| 구성 요소 | 용도 | 라이선스 |
|---|---|---|
| [OpenCLIP](https://github.com/mlfoundations/open_clip) (`open_clip_torch`) | 제로샷 재료 인식 | MIT |
| [PyTorch](https://github.com/pytorch/pytorch) (`torch`) | 모델 추론 | BSD-3-Clause |
| [torchvision](https://github.com/pytorch/vision) | 이미지 전처리 | BSD-3-Clause |
| [Pillow](https://github.com/python-pillow/Pillow) | 이미지 입출력 | MIT-CMU (HPND) |
| [CLIP ViT-B/32 OpenAI 가중치](https://github.com/openai/CLIP) | 사전학습 모델 가중치 (실행 시 다운로드, 저장소 미포함) | MIT |

## 2. 웹 서비스 및 데이터베이스

| 구성 요소 | 용도 | 라이선스 |
|---|---|---|
| [FastAPI](https://github.com/fastapi/fastapi) | 웹 서버 및 REST API 구현 | MIT |
| [Uvicorn](https://github.com/encode/uvicorn) | ASGI 서버 실행 | BSD-3-Clause |
| [Starlette](https://github.com/encode/starlette) | ASGI 웹 프레임워크 | BSD-3-Clause |
| [Jinja2](https://github.com/pallets/jinja) | HTML 템플릿 렌더링 | BSD-3-Clause |
| [SQLite](https://www.sqlite.org/) | 식재료 데이터 저장 및 관리 | Public Domain |
| [Pydantic](https://github.com/pydantic/pydantic) | API 입력값 및 데이터 검증 | MIT |
| [HTTPX](https://github.com/encode/httpx) | 외부 공공 API 요청 | BSD-3-Clause |
| [python-dotenv](https://github.com/theskumar/python-dotenv) | 환경변수 및 API 인증키 관리 | BSD-3-Clause |
| [python-multipart](https://github.com/Kludex/python-multipart) | 이미지 및 파일 업로드 처리 | Apache-2.0 |

## 3. 테스트 도구

| 구성 요소 | 용도 | 라이선스 |
|---|---|---|
| [pytest](https://github.com/pytest-dev/pytest) | 단위 테스트 및 통합 테스트 | MIT |

## 4. 외부 공공데이터

| 항목 | 내용 |
|---|---|
| 제공 기관 | 식품의약품안전처 |
| 제공 서비스 | 식품안전나라 |
| 데이터명 | 조리식품의 레시피 DB |
| 서비스 ID | COOKRCP01 |
| 활용 목적 | 보유 식재료 및 관리 기한 기반 레시피 추천 |
| 활용 데이터 | 요리명, 식재료, 조리 방법, 조리 과정 및 요리 이미지 |
| 이용 조건 | 해당 공공데이터의 이용약관 및 이용 조건에 따름 |
| 공식 홈페이지 | https://www.foodsafetykorea.go.kr/ |

공공 레시피 데이터는 식품안전나라 Open API를 통해 수집하며, 식재료 정규화 및 추천 알고리즘에 활용합니다.

API 인증키와 자동 생성된 레시피 캐시 파일은 GitHub 저장소에 포함하지 않습니다.

공공데이터 및 제공 이미지에 대한 권리는 해당 권리자의 이용 조건을 따르며, 본 프로젝트의 MIT 라이선스가 자동으로 적용되지 않습니다.

## 5. 프로젝트 자체 개발 코드

다음 기능은 프로젝트 팀에서 직접 구현하였습니다.

- 냉장고 식재료 등록, 조회, 수정 및 삭제
- SQLite 기반 식재료 관리
- 식재료별 관리 기한 계산
- 관리 기한 기반 레시피 추천 알고리즘
- 공공 레시피 데이터 수집 및 캐싱
- 식재료 명칭 정규화
- AI 사진 인식 API 및 웹 서비스 통합
- 웹 사용자 인터페이스 및 모바일 반응형 화면
- 단위 테스트 및 통합 테스트

## 6. 라이선스 적용 범위

본 프로젝트의 자체 개발 소스코드는 MIT License에 따라 배포됩니다.

외부 라이브러리, 사전학습 모델 가중치 및 공공데이터는 각각의 저작권과 라이선스 또는 이용 조건을 따릅니다.

외부 구성 요소를 재배포하거나 수정하여 사용하는 경우 해당 구성 요소의 라이선스 전문 및 이용 조건을 확인해야 합니다.

각 서드파티 소프트웨어의 저작권은 해당 개발자 및 권리자에게 있습니다.