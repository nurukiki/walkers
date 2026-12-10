# Walkers 백엔드

저장소 루트에서 실행합니다.

```sh
python3 -m venv .venv
.venv/bin/pip install -r be/requirements.txt
export DATABASE_URL='postgresql://walkers:비밀번호@localhost:5432/walkers'
export SESSION_SECRET='배포별로 생성한 충분히 긴 무작위 비밀키'
export WALKERS_ORIGIN=http://localhost:5173
export GOOGLE_CLIENT_ID='구글 웹 클라이언트 ID'
export GOOGLE_CLIENT_SECRET='구글 웹 클라이언트 시크릿'
.venv/bin/uvicorn be.main:app --port 8000
```

Google OAuth 승인 리디렉션 URI는 `WALKERS_ORIGIN` 뒤에 `/auth/google/callback`을 붙인 주소입니다. 개발 시 별도 터미널에서 fe/README.md의 Vite 프록시를 실행합니다. 운영 시 프론트엔드를 먼저 빌드하고 WALKERS_ORIGIN을 브라우저가 사용하는 HTTPS 주소로 설정합니다. WebSocket 연결은 프로세스 메모리에서 관리하므로 서버 워커는 하나를 사용합니다.

## PostgreSQL 초기화 및 이전

서버는 시작할 때 `DATABASE_URL`의 데이터베이스에 연결하여 [schema.sql](schema.sql)의 8개 테이블과 인덱스를 초기화합니다. 개발용 DB 계정은 대상 스키마에 테이블을 생성할 수 있어야 합니다. 원본 영상과 사진은 PostgreSQL Large Object에 저장하고 `media_files.storage_key`에 `pglo:<OID>` 참조를 기록합니다. DB 백업에는 Large Object도 포함합니다.

이전 버전의 PostgreSQL 테이블이 있으면 서버 시작 시 새 구조로 옮깁니다. 기존 테이블은 `walkers_legacy` 스키마에 보관합니다. 전환에는 기존 테이블의 소유권과 스키마 생성 권한이 필요합니다. 이전 테이블에는 평문 참여 코드와 기기 식별자가 남아 있으므로 운영 계정의 접근 권한을 관리하세요. 과거 기록에 없었던 시각은 이전 시점으로 채웁니다. SQLite 파일은 별도 이전이 필요합니다.

새 참여 코드는 발급 후 15분, 체험은 생성 후 2시간 동안 유효합니다. 참여 코드는 체험 생성 응답에서 받습니다. PostgreSQL에는 참여 코드와 서브 기기 토큰의 HMAC을 저장하며 `SESSION_SECRET`은 재시작 후에도 같은 값을 사용합니다.

## 워킹 분석

Python 3.11과 64비트 OS를 기준으로 합니다. 워킹 분석은 저장소에 포함된 [MediaPipe Pose Landmarker Lite](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker)의 float16 v1 모델(약 5.5 MiB)을 CPU에서 실행합니다. 라즈베리파이에서는 64비트 Raspberry Pi OS를 사용하세요. 모델 외에 Python 런타임과 OpenCV 등의 설치 공간도 필요합니다.

촬영 종료 후 기존 워킹 분석 API를 호출하면 단일 워커가 촬영과 시점별 영상을 차례로 분석합니다. 최대 3분 영상에서 긴 변을 640px 이하로 줄이고 약 10fps로 한 사람을 추적합니다. 얼굴 0–10번은 추론 직후 제외하며, 보이는 신체 좌표(11–32번)와 시간만 타임라인에 기록합니다. 브라우저가 원본 영상에 선을 그립니다. 워커가 중단되면 다음 서버 시작 시 작업을 다시 처리합니다.

새 워킹 영상은 PostgreSQL Large Object로 임시 보관하고, 체험 종료 시 또는 만료 후 워커의 정리 주기에 삭제합니다. 착장 원본은 재시도를 위해 활성 체험 동안 보관하고, 체험 종료 시 또는 만료 후 정리 주기에 삭제합니다. 분석 결과와 결과가 참조하는 사진 기록은 유지합니다. 결과에는 좌표 검출률, 영상 평면상의 양쪽 무릎 각도, 상체 기울기 변동이 포함됩니다. 고정된 측면 영상에서 발끝·뒤꿈치의 화면 높이로 바닥선을 추정하고, 들렸던 발이 바닥선 부근에 머무르는 첫 시점을 접지 후보로 잡습니다. 후보 전후의 원본 프레임을 다시 분석합니다. 번갈아 접지한 두 시점 사이의 걸음 간격과, 접지 당시의 상대 보폭(몸통 길이 단위)을 기록합니다. 접지 리듬 점수는 유효 구간 4개 이상에서 100 × max(0, 1 − 걸음 간격의 표준편차 / 평균)으로 계산합니다. 타임라인의 series에는 관측 시각과 측정 가능한 지표만 포함됩니다. 패션 평가는 서버 환경변수 `GEMINI_API_KEY`로 연결합니다. 기본 모델은 `gemini-3.1-flash-lite`이고 `GEMINI_MODEL`로 변경할 수 있습니다. 키 설정 후 백엔드를 재시작하세요. 사진 품질 확인과 선호 스타일 평가는 각각 Google Gemini로 사진을 전송합니다.

서브 기기는 로그인 없이 유효한 연결 코드만으로 참여합니다. `POST /device-pairings` 응답의 `device_token`을 탭 메모리에 보관하고 HTTP 요청에는 `X-Walkers-Device` 헤더로, WebSocket에는 서브프로토콜 `walkers`, `device.<토큰>`으로 보냅니다. 이 토큰이 있으면 같은 브라우저에 메인 로그인 쿠키가 있어도 서브로 판정합니다. 토큰을 보내지 않는 클라이언트를 위해 세션 쿠키 방식도 유지합니다. 결과 저장 확정에는 해당 체험의 완료된 분석 결과가 필요합니다.
