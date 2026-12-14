# FRESH KEEP

### AI 기반 자취생 냉장고 관리 및 맞춤형 레시피 추천 서비스

FRESH KEEP은 자취생과 1인 가구의 식재료 관리 편의성을 높이고 음식물 낭비를 줄이기 위해 개발한 오픈소스 웹 서비스입니다.

사용자가 직접 식재료를 등록하거나 AI 사진 인식 기능을 활용하여 냉장고 속 재료를 관리할 수 있습니다. 등록된 식재료의 관리 기한을 확인하고, 소비가 임박한 재료를 우선적으로 활용할 수 있는 레시피를 추천합니다.

## 1. 개발 배경

- 냉장고에 보관 중인 식재료를 파악하기 어려운 문제
- 식재료의 관리 기한을 놓쳐 발생하는 음식물 낭비
- 보유한 식재료를 활용할 수 있는 요리를 찾는 불편함
- 식재료를 일일이 입력해야 하는 기존 관리 서비스의 한계

## 2. 주요 기능

| 기능 | 설명 |
|---|---|
| 식재료 관리 | 식재료 등록, 조회, 수정 및 삭제 |
| 관리 기한 계산 | 구매일과 식재료별 기본 관리 기간을 활용한 자동 계산 |
| AI 사진 인식 | OpenCLIP 기반 식재료 분류 및 상위 3개 후보 제공 |
| 맞춤 레시피 추천 | 보유 재료와 관리 기한을 기반으로 추천 점수 계산 |
| 공공데이터 연동 | 식품안전나라 COOKRCP01 레시피 API 활용 |
| 식재료 정규화 | 다양한 식재료 명칭을 기존 31종 식재료 ID와 연결 |
| API 캐싱 | 24시간 캐싱을 통한 외부 API 요청 감소 |
| 장애 대응 | 공공 API 연결 실패 시 이전 캐시 또는 기본 레시피 사용 |
| 반응형 웹 | PC 및 모바일 화면 지원 |

## 3. 기술 스택

| 구분 | 기술 |
|---|---|
| Frontend | HTML5, CSS3, JavaScript, Jinja2 |
| Backend | Python, FastAPI, Uvicorn |
| Database | SQLite |
| AI | OpenCLIP, PyTorch, Pillow |
| External API | 식품안전나라 COOKRCP01 |
| HTTP Client | HTTPX |
| Environment | python-dotenv |
| Testing | pytest, FastAPI TestClient |
| Version Control | Git, GitHub |

## 4. 시스템 구조

```mermaid
flowchart TD
    U[사용자] --> W[웹 인터페이스]
    W --> F[FastAPI 서버]
    F --> I[식재료 관리 API]
    F --> A[AI 사진 인식 API]
    F --> R[레시피 추천 API]
    I --> D[(SQLite)]
    A --> C[OpenCLIP 모델]
    R --> D
    R --> L[기본 레시피 JSON]
    R --> N[식재료 정규화]
    N --> K[공공 레시피 캐시]
    K --> P[식품안전나라 API]
```

## 5. 프로젝트 구조

```text
open_project/
├── ai/
│   ├── clip_classify.py
│   └── eval_clip.py
├── app/
│   ├── main.py
│   ├── routers/
│   │   ├── ingredients.py
│   │   ├── recipes.py
│   │   └── recognize.py
│   ├── services/
│   │   ├── inventory.py
│   │   ├── recipe.py
│   │   ├── food_api.py
│   │   └── ingredient_normalizer.py
│   ├── templates/
│   │   └── index.html
│   └── static/
│       ├── script.js
│       └── style.css
├── data/
│   ├── ingredients.json
│   ├── ingredient_aliases.json
│   ├── shelf_life.json
│   └── recipes.json
├── tests/
├── .env.example
├── .gitignore
├── requirements.txt
├── requirements-web.txt
├── README.md
├── NOTICE.md
└── LICENSE
```

## 6. 설치 및 실행 방법

Python 3.12 환경을 권장합니다.

### 저장소 복제

```bash
git clone https://github.com/yoonkwan00/open_project.git
cd open_project
```

### 가상환경 생성 및 활성화

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

macOS 및 Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

### 의존성 설치

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 환경변수 설정

프로젝트 최상위 경로에 `.env.example`을 복사하여 `.env` 파일을 생성합니다.

```ini
FOOD_API_KEY=
FOOD_API_ENABLED=false
FOOD_API_MAX_RECIPES=300
FOOD_API_CACHE_HOURS=24
```

공공 레시피 기능을 사용하려면 식품안전나라에서 인증키를 발급받은 후 FOOD_API_KEY에 입력하고 FOOD_API_ENABLED를 true로 변경합니다.

인증키가 없더라도 기본 레시피 추천 기능을 사용할 수 있습니다.

실제 인증키가 포함된 .env 파일은 GitHub에 업로드하지 않습니다.

### 서버 실행

```bash
python -m uvicorn app.main:app --reload
```

- 웹 서비스: http://127.0.0.1:8000
- Swagger API 문서: http://127.0.0.1:8000/docs
- 서버 상태 확인: http://127.0.0.1:8000/api/health

SQLite 데이터베이스는 서버 실행 시 자동으로 초기화됩니다.

AI 모델의 최초 실행 시 모델 가중치 다운로드 및 초기화로 인해 시간이 소요될 수 있습니다.

## 7. 주요 API

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/health | 서버 상태 확인 |
| GET | /api/ingredients | 관리 가능한 식재료 목록 |
| GET | /api/inventory | 등록된 식재료 조회 |
| POST | /api/inventory | 식재료 등록 |
| PATCH | /api/inventory/{row_id} | 식재료 수정 |
| DELETE | /api/inventory/{row_id} | 식재료 삭제 |
| POST | /api/recognize | AI 사진 인식 |
| GET | /api/recipes | 전체 레시피 조회 |
| GET | /api/recipes/recommend | 맞춤 레시피 추천 |

## 8. 레시피 추천 알고리즘

등록된 식재료 중 관리 기한이 임박한 재료에 높은 가중치를 부여합니다.

| 조건 | 점수 |
|---|---:|
| 관리 기한 당일 | +50 |
| 1일 남음 | +40 |
| 2일 남음 | +30 |
| 3일 남음 | +20 |
| 4일 이상 남음 | +10 |
| 부족한 식재료 | -10 |
| 보유 여부 미확인 식재료 | -10 |
| 필수 식재료 종류 모두 확인 | +20 |

관리 기한이 지난 재료는 추천에 사용할 수 있는 재료 목록에서 제외합니다.

공공 레시피에서 기존 관리 대상에 포함되지 않는 식재료는 별도로 보존하여 사용자에게 안내합니다.

## 9. 테스트

```bash
python -m pytest -m "not slow" -v
```

의존성 검사:

```bash
python -m pip check
```

주요 테스트 범위:

- 식재료 등록, 조회, 수정 및 삭제
- 관리 기한 자동 계산 및 입력값 검증
- 레시피 추천 점수 계산
- AI 사진 인식 API
- 이미지 파일 형식 및 크기 검증
- 식재료 명칭 정규화
- 공공 API 응답 처리 및 캐싱
- 외부 API 장애 대응

## 10. 팀원 역할

### A — 웹 서비스 및 시스템 통합

- FastAPI 서버 및 REST API 구현
- SQLite 데이터베이스 설계
- 식재료 CRUD 기능 구현
- 관리 기한 계산 기능 구현
- 레시피 추천 알고리즘 개발
- 공공데이터 API 연동 및 캐싱
- 웹 UI 및 모바일 반응형 구현
- AI 인식 기능과 웹 서비스 통합
- 자동화 테스트 및 통합 검증

### B — AI 모델 및 이미지 인식

- OpenCLIP 기반 식재료 분류 모델 구현
- 식재료 분류 데이터 구성
- AI 분류 정확도 평가 및 개선
- 사진 인식 API 구현
- 이미지 입력 검증 및 전처리
- AI 관련 자동화 테스트

## 11. 데이터 및 오픈소스 출처

- OpenCLIP: https://github.com/mlfoundations/open_clip
- PyTorch: https://pytorch.org/
- FastAPI: https://fastapi.tiangolo.com/
- SQLite: https://www.sqlite.org/
- 식품안전나라: https://www.foodsafetykorea.go.kr/

공공 레시피 데이터는 식품의약품안전처의 조리식품의 레시피 DB(COOKRCP01)를 활용합니다.

## 12. 현재 한계 및 향후 개선 방향

- AI 식재료 분류 범위는 현재 31종으로 제한됩니다.
- 식재료 종류를 기준으로 추천하며 실제 보유 수량과 필요 수량을 비교하지 않습니다.
- 관리 기한은 참고용 추정값이며 실제 식품 안전성을 보장하지 않습니다.
- 식재료의 냉동, 개봉 여부 및 보관 환경에 따른 상세 기한 계산은 향후 개선 대상입니다.
- 복잡한 공공 레시피의 식재료 표기 방식에 따라 정규화 오류가 발생할 수 있습니다.
- 바코드 등록, 사용자 계정, 알림 기능은 향후 확장할 수 있습니다.

## 13. License

프로젝트 자체 소스코드는 MIT License를 적용할 예정입니다.

외부 라이브러리, AI 모델 가중치 및 공공데이터는 각각의 라이선스와 이용 조건을 따릅니다. 자세한 사항은 NOTICE.md를 참고하세요.

## 서비스 실행 화면

### 메인 화면
![메인 화면](docs/screenshots/main.png)

### 냉장고 식재료 관리
![식재료 관리](docs/screenshots/inventory.png)

### AI 사진 인식
![AI 사진 인식](docs/screenshots/ai-recognition.png)

### 공공 레시피 추천
![레시피 추천](docs/screenshots/recipe2.png)

### 상세 레시피
![상세 레시피](docs/screenshots/recipe-detail.png)

### 모바일 반응형
![모바일 화면](docs/screenshots/mobile.png)

### 자동화 테스트
![테스트 결과](docs/screenshots/test-result.png)