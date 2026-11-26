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

PostgreSQL 데이터베이스와 테이블 생성 권한을 가진 계정을 준비하고 DATABASE_URL을 설정합니다. 시작 시 테이블을 생성하며 미디어는 BYTEA로 저장합니다. 기존 SQLite 파일은 자동 이전하지 않습니다. SESSION_SECRET은 재시작 후에도 같은 값을 사용합니다.

AI 요청은 모델을 호출하지 않고 HTTP 501과 프론트가 표시할 한국어 안내를 반환합니다. 결과 저장 호출은 체험에 저장 의사를 기록합니다.
