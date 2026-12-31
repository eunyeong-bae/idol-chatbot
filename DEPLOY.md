# 19일차 과제 01 바이브코딩 버추얼 아이돌 챗봇 배포와 CD

어제 테스트와 CI 를 붙인 `idol-chatbot` 저장소의 챗봇을 nginx 뒤에 두어 내 VM 에 쇼핑몰과 함께 배포하고, main 에 병합하면 자동으로 다시 배포되게 합니다. 이때 GitHub Actions 가 만든 이미지를 GHCR(GitHub 의 컨테이너 이미지 저장소)에 올리고 VM 이 받습니다. 이어서 Streamlit 화면을 Next.js 로 새로 만들어 Vercel 에 배포하고, VM 의 챗봇과 통신하게 합니다. 챗봇의 기능은 그대로 둡니다.

<img src="images/deploy.svg" width="720" alt="PR 에서 검사하고 main 에 병합하면 이미지를 빌드해 GHCR 에 올리고 VM 이 받아 실행함. VM 하나에서 쇼핑몰은 80 포트, 챗봇은 8001 포트의 nginx 를 거쳐 챗봇 앱이 응답하고, 회원과 대화는 볼륨에 저장함. 브라우저는 Vercel 의 Next.js 화면에 요청하고, Next.js 서버가 서비스 API 키를 넣어 챗봇에 요청함">

## 01. 요구사항

- **대상 사용자:** 배포한 화면으로 챗봇을 쓰는 팬과 매니저, 챗봇의 코드를 고치는 나
- **해결할 문제:** 챗봇을 내 컴퓨터에서만 쓸 수 있고, 코드를 고칠 때마다 VM 에 손으로 배포해야 합니다
- **핵심 기능:** VM 에 배포, main 에 병합하면 자동 배포, Vercel 에 배포한 Next.js 화면
- **설계 조건:** 쇼핑몰이 실행 중인 VM 을 함께 씁니다. VM 에는 Codex 가 없습니다. 화면은 새 저장소 `idol-front` 에 만듭니다
- **완료 기준:** `idol-chatbot` 의 작은 변경을 PR 로 병합하면 손대지 않아도 VM 의 챗봇에 반영되고, 전에 나눈 대화가 남아 있습니다. Vercel 의 화면에서 로그인해 대화할 수 있습니다

### 필수 확인 항목: 챗봇 서버(1~4단계)

| 확인할 항목 | 기대하는 결과 |
|---|---|
| 실행 | 쇼핑몰은 80 포트, 챗봇은 8001 포트에서 함께 실행됨. 챗봇은 nginx 와 챗봇 앱 두 컨테이너. VM 을 다시 켜도 챗봇이 다시 실행됨 |
| 상태와 버전 | `/health` 와 `/version` 이 서비스 API 키 없이 응답함. `/health` 는 `{"status": "ok"}` 를 돌려줌. `/version` 은 `git_sha`(배포한 commit)와 `deployed_at`(배포한 시각. VM 을 다시 켜도 바뀌지 않음)을 알려 줌 |
| 서비스 API 키 | 서비스 API 키(요청 헤더 `X-API-Key`)가 없는 대화 요청과 매니저 요청은 로그인했어도 401 이고, 모델을 호출하지 않음 |
| 매니저 계정 | 매니저 비밀번호는 `.env` 의 `MANAGER_PASSWORD`. 어제 코드에 적혀 있던 `manager1234` 로는 로그인되지 않음(401) |
| 요청 파일 | `requests.http` 는 API 주소, 서비스 API 키, 매니저 비밀번호를 `.env` 의 `API_URL`, `SERVICE_API_KEY`, `MANAGER_PASSWORD` 에서 읽음. 값은 다른 파일에 적지 않음 |
| 데이터 | 다시 배포해도 회원과 대화가 남음 |
| 사진 부탁 | VM 에 배포한 챗봇에게 사진을 부탁하면 새 사진 없이 답하고, 오류로 끝나지 않음 |
| 배포 | main 에 병합하면 검사를 통과한 뒤 GitHub Actions 가 이미지를 빌드해 GHCR 에 올리고, VM 은 받아서 실행함. PR 에서는 배포하지 않음 |
| 비밀 값 | `.env` 는 GitHub 저장소와 이미지에 없음 |

### 필수 확인 항목: 화면(5단계)

내 컴퓨터의 화면과 Vercel 의 화면에서 모두 확인합니다.

| 확인할 항목 | 기대하는 결과 |
|---|---|
| 팬 화면 | 가입, 로그인, 아이돌 고르기, 아이돌의 프로필 사진과 일정, 지난 대화, 실시간으로 나오는 답, 챗봇이 나에 대해 기억한 것 보기와 지우기, 로그아웃이 됨 |
| 매니저 화면 | 매니저로 로그인했을 때만 일정 등록이 보임. 팬이 일정 등록 요청을 보내면 403 |
| 로그인 유지 | 새로 고침해도 로그인이 유지됨. 로그인이 만료되면(1시간 뒤, 또는 개발자 도구에서 쿠키를 지운 뒤) 대화를 보냈을 때 로그인 화면이 나옴 |
| 키와 토큰 | 브라우저가 받은 코드와 보낸 요청에 서비스 API 키가 없음. 브라우저의 자바스크립트가 로그인 토큰을 읽지 못함 |
| 오류 안내 | VM 에서 챗봇 앱을 멈추면(`docker compose stop app`) 화면에 이유가 나오고, 다시 켜면(`docker compose start app`) 다시 대화할 수 있음 |

## 02. 파일 구조

어제의 `idol-chatbot` 저장소에서 작업합니다. 과제를 마치면 아래 파일이 더해지거나 바뀝니다.

```text
idol-chatbot/
├── README.md             # 어제 과제의 기록. 그대로 둠
├── DEPLOY.md             # 이 안내와 오늘의 기록
├── AGENTS.md             # Codex 가 지킬 규칙(오늘 것으로 바꿈)
├── Dockerfile            # 2단계에서 만듦
├── .dockerignore         # 2단계에서 만듦
├── compose.yaml          # 2단계에서 만듦
├── nginx.conf            # 2단계에서 만듦
├── app/, tests/          # 2단계에서 고침
├── docs/, requests.http  # 2단계에서 고침
├── front/                # 어제의 Streamlit 화면. 5단계에서 지움
├── outputs/              # 화면 캡처
└── .github/workflows/    # 4단계에서 CI 워크플로에 자동 배포를 더함

idol-front/               # 5단계에서 새로 만드는 저장소
├── AGENTS.md             # 화면을 만들 때 Codex 가 지킬 규칙
├── app/                  # 화면과 Next.js 서버의 코드
├── vercel.json           # Vercel 의 배포 지역
└── .env.local            # 챗봇 서버의 주소와 서비스 API 키. 저장소에 올리지 않음
```

## 03. 준비

어제 과제의 PR 이 main 에 병합돼 있어야 합니다. 마치지 못했으면 아래 접힌 안내를 먼저 봅니다.

- [v] 새 자료를 받은 뒤, `idol-chatbot` 의 main 을 최신으로 만들고 새 브랜치 만들기. commit 하지 않은 파일이 있으면 먼저 commit 합니다

  ```bash
  cd ~/sesac/sesac-step3-practice
  uv run 업데이트.py
  cd ~/sesac/idol-chatbot
  git switch main
  git pull
  git switch -c deploy
  ```

- [v] 같은 터미널에서 오늘의 안내와 규칙, 그림 복사하기

  ```bash
  uv run ../sesac-step3-practice/복사.py idol-chatbot
  ```

- [ ] VS Code 의 **File > Open Folder** 로 `idol-chatbot` 폴더를 열고, Codex 에서 새 대화 시작하기. 이제부터 이 폴더의 `DEPLOY.md` 에 기록합니다

<details>
<summary>내 컴퓨터에서 쓰는 명령의 뜻</summary>

| 명령 | 하는 일 |
|---|---|
| `git switch main`, `git pull` | main 브랜치로 옮기고, GitHub 의 새 코드를 받음 |
| `git switch -c 브랜치` | 새 브랜치를 만들어 옮김 |
| `git status` | 바뀐 파일과 commit 에 담긴 파일을 봄 |
| `git add .`, `git commit -m "설명"` | 바뀐 파일을 모두 담고, 설명을 붙여 기록 |
| `git push -u origin 브랜치` | 브랜치를 GitHub 에 올림. `-u` 를 한 번 쓴 브랜치는 다음부터 `git push` 만 입력 |
| `uv run uvicorn app.main:app --port 8001` | 챗봇 서버를 8001 포트로 실행 |
| `npx --yes create-next-app@16 이름 --yes --empty` | 이 이름의 폴더를 만들고, 예시 화면이 없는 Next.js 16 프로젝트를 만듦 |
| `npm run dev` | Next.js 개발 서버를 실행 |

</details>

<details>
<summary>어제 과제를 마치지 못했으면</summary>

`start_code` 폴더에는 어제 과제를 마친 상태의 챗봇이 들어 있습니다. 내 상태에 맞는 순서를 고릅니다.

**`idol-chatbot` 의 main 을 GitHub 에 push 한 적이 있으면:** 위의 첫 단계로 브랜치 `deploy` 를 만든 뒤, 내가 만든 코드를 지웁니다. commit 한 파일은 Git 기록에 남아 있습니다.

```bash
rm -r app
rm -r front
rm -r tests
rm -r .github
```

이어서 `start_code` 를 복사하고, 위의 안내와 규칙, 그림 복사 단계로 갑니다.

```bash
uv run ../sesac-step3-practice/복사.py idol-start
```

어제 Rulesets 에서 고른 검사와 이름이 다르면 PR 을 병합할 수 없습니다. PR 을 열어 새 검사가 한 번 실행된 뒤, Rulesets 에서 그 검사로 바꿉니다.

**push 한 적이 없으면:** 위의 첫 단계는 `uv run 업데이트.py` 까지만 실행합니다. 전에 만든 `idol-chatbot` 폴더가 있으면 이름을 `idol-chatbot-old` 로 바꿉니다. GitHub 에 `idol-chatbot` 저장소가 없으면 README 없이 **Public** 으로 만듭니다.

```bash
mkdir ~/sesac/idol-chatbot
cd ~/sesac/idol-chatbot
```

이 폴더에서 위의 `start_code` 복사 명령을 실행한 뒤, 아래 명령을 이어 실행합니다. `사용자이름` 은 내 GitHub 사용자 이름입니다. `git status` 목록에 `.env`, `idol.db`, `photos/` 가 없는지 보고 commit 합니다.

```bash
git init
git branch -M main
git remote add origin https://github.com/사용자이름/idol-chatbot.git
git add .
git status
git commit -m "버추얼 아이돌 챗봇 시작"
git push -u origin main
git switch -c deploy
```

그다음 위의 안내와 규칙, 그림 복사 단계로 갑니다.

</details>

## 04. TODO 정리

1~5단계는 필수입니다. 심화는 선택입니다. 코드 블록 안은 Codex 에게 보낼 말의 예입니다. 복사한 뒤 괄호 부분을 내가 정한 것으로, `사용자이름` 을 내 GitHub 사용자 이름으로 바꿉니다. 모르는 용어나 근거가 없는 선택이 보이면 정하기 전에 Codex 에게 되묻습니다.

실습에서 직접 실행한 배포 명령을 과제에서는 Codex 에게 맡깁니다.

| 맡는 쪽 | 하는 일 |
|---|---|
| Codex | 코드와 설정 파일 작성, commit 과 push, SSH 로 VM 에 접속해 배포하기, CD 워크플로와 배포용 SSH 키 만들기, Vercel 연결과 배포 확인 |
| 나 | 설계 정하기, 계획과 명령을 읽고 승인하기, PR 만들고 병합하기, 비밀 값과 방화벽 규칙을 화면에서 등록하기, 배포한 서비스 확인하기 |

Codex 의 모델은 평소처럼 **GPT-6 Luna High**, 권한은 3일차에 정한 **Full access** 로 둡니다. Full access 여야 Codex 가 VM 에 접속할 수 있습니다.

### 1단계 배포 설계

**목표:** 서비스 API 키를 어느 코드에서 확인할지, 매니저 비밀번호를 어떻게 바꿀지, 데이터를 어디에 저장할지 정합니다.

- [v] Codex 에게 내 설계를 설명하고 보완할 점 묻기
  ```text
  이 버추얼 아이돌 챗봇을 Docker Compose 로 내 VM 에 배포하고 싶어. nginx 와 챗봇 앱 두 컨테이너로 실행하고, 인터넷에서는 8001 포트의 nginx 에만 접속하게 하려고 해.
  대화 요청과 매니저 요청의 서비스 API 키는 (확인할 계층이나 파일)에서 확인하고, 코드에 적힌 매니저 비밀번호는 .env 의 MANAGER_PASSWORD 에서 읽게 바꿀게. 회원과 대화는 다시 배포해도 남도록 (데이터를 저장할 방법)으로 저장할게.
  DEPLOY.md 01절의 "필수 확인 항목: 챗봇 서버" 표와 docs/api-spec.md, app 폴더의 코드를 읽고, 이 설계에 부족한 점이나 보완할 점이 있는지 이유와 함께 알려 줘. 파일은 아직 고치지 마
  ```
- [v] 아래 질문으로 직접 검토하기

  아래 표의 `[v]`는 설계 검토를 마쳤다는 뜻이다. 실제 동작은 구현과 배포 후에 확인한다.

  | 설계 검토 | 스스로 답할 질문 | 검토 결과 |
  |---|---|---|
  | [v] 서비스 API 키 | 서비스 API 키가 없으면 모델 비용이 드는 요청과 일정을 바꾸는 매니저 요청이 모두 막히는가? | 일반 대화와 실시간 대화 전송, 매니저 일정 등록에 같은 검사를 적용한다. 키가 없거나 틀리면 로그인했어도 모델 호출이나 일정 저장 전에 401을 반환한다. |
  | [v] 매니저 비밀번호 | 이미 만들어진 DB 의 매니저 계정도 새 비밀번호로만 로그인되는가? | 현재는 계정이 있으면 건너뛴다. 앱 시작 시 기존 비밀번호가 `MANAGER_PASSWORD`와 다르면 저장된 해시를 갱신한다. |
  | [v] 저장 | 컨테이너를 지우고 새로 만들어도 남아야 하는 파일을 모두 컨테이너 밖에 저장하는가? | `idol.db`와 `photos/`를 같은 이름의 Docker 볼륨에 저장하고 재배포할 때 다시 연결한다. `.env`는 VM의 프로젝트 폴더에 둔다. |
  | [v] 이미지 | 이미지에 들어가면 안 되는 파일이 빠져 있는가? | `.dockerignore`로 `.env`, `.env.local`, `idol.db`, `photos/`를 제외한다. 초기 데이터와 프로필 사진이 있는 `data/`는 포함한다. |
  | [v] 포트 | 밖에서 바로 접속할 수 있는 것은 8001 포트의 nginx 뿐인가? | 챗봇은 nginx만 VM의 8001번 포트에 연결한다. 앱은 Compose 내부에서만 접근하게 하고 쇼핑몰의 80번 포트는 유지한다. |
  | [v] 앱을 실행하는 사용자 | 관리자 `root` 가 아닌 사용자로 실행하는가? 그 사용자가 데이터와 사진을 저장할 수 있는가? | 앱은 일반 사용자로 실행한다. 볼륨을 연결한 뒤에도 이 사용자가 DB와 사진을 저장할 수 있도록 디렉터리 쓰기 권한을 확인한다. |
  | [v] VM | Codex 가 없는 VM 에서 챗봇에게 사진을 부탁하면 어떻게 되는가? | 기존 사진 생성 실패 처리를 활용한다. 일반 대화와 실시간 대화 모두 글로 답하고 `photo_url`은 `null`로 보낸다. |
  | [v] 보완할 점 | Codex 가 알려 준 보완할 점이 이 과제에 꼭 필요한가? | 기존 계정 갱신과 실시간 대화 키 검사는 필수다. 사진 생성 실패 처리는 이미 있어 새로 만들지 않고 테스트로 확인한다. |

- [v] 보완할 점 가운데 반영할 것을 스스로 고르고, 05절의 "1단계"에 적기

### 2단계 배포할 수 있게 고치기

**목표:** 1단계의 설계대로 챗봇의 코드를 고치고, Dockerfile, compose.yaml, nginx.conf 를 만들어 테스트합니다.

- [v] Codex 에게 배포에 필요한 코드와 설정 파일 요청하기. 이미지 이름의 `사용자이름` 은 모두 소문자로 적습니다
  ```text
  DEPLOY.md 05절의 내 설계대로 챗봇을 배포할 수 있게 고치고 싶어. 01절의 서버 확인 항목과 02절의 파일 구조를 따르고, 이미지 이름은 ghcr.io/사용자이름/idol-chatbot 으로 써 줘.
  API 명세와 requests.http 도 맞춰 줘. 로그인한 뒤 서비스 API 키 없이 보내는 대화 요청을 더해 줘.
  구현 계획을 먼저 보여 줘. 내가 승인하면 파일을 고치고, Docker 빌드에서 복사할 파일이 모두 있는지 확인해 줘
  ```
- [v] 계획이 내 설계와 같은지 읽어 보고, 승인해 구현하기
- [v] `Dockerfile`, `.dockerignore`, `compose.yaml`, `nginx.conf` 가 생겼는지 보기. `Dockerfile` 의 `COPY` 에 쓰는 `README.md` 같은 파일은 Git 에 올라가고 Docker 빌드에도 포함돼야 합니다
  - 로컬 복사 대상 40개가 모두 Git에 등록되어 있고 `.dockerignore`에서 제외되지 않는 것을 확인했다. 로컬에 Docker가 없어 실제 이미지 빌드와 컨테이너 실행은 아직 확인하지 않았다.
- [v] Codex 에게 테스트 코드 요청하기
  ```text
  방금 고친 기능을 pytest 로 테스트하고 싶어. 서비스 API 키 없이 보낸 대화 요청과 매니저 요청은 401 로 거절되고, 어제 코드에 적혀 있던 매니저 비밀번호로는 로그인되지 않아야 해. 앱을 껐다 켜도 회원과 대화가 남고, codex 명령이 없는 컴퓨터에서 사진을 부탁해도 챗봇이 답해야 해.
  tests 폴더에 이 테스트를 만드는 구현 계획을 보여 줘
  ```
- [v] 계획을 읽고 승인해 테스트를 만든 뒤, Codex 가 실행한 린트, 포맷, 타입 검사, 테스트가 모두 통과했는지 보기
  - Ruff 린트와 포맷, mypy 검사(앱 파일 29개)를 통과했다. pytest는 기존 15개와 [배포 테스트 7개](tests/test_deploy.py)를 합쳐 `22 passed`였다.
  - 임시 SQLite DB를 유지한 채 앱을 다시 시작해 재로그인과 대화 조회를 확인했다. Docker 컨테이너 교체 후 볼륨이 유지되는지는 VM 재배포 때 확인한다.
- [v] Codex 에게 `.env` 에 새 값 더하기 요청하기
  ```text
  .env 에 SERVICE_API_KEY, MANAGER_PASSWORD, API_URL 을 더해 줘. 앞의 두 값은 추측하기 어려운 값으로 새로 만들어, 화면에 출력하지 말고 .env 에 바로 저장해 줘. API_URL 은 http://127.0.0.1:8001 이야
  ```
- [v] 터미널에서 서버를 켜고, `requests.http` 에서 가입, 로그인, 대화, 매니저 로그인이 되는지 보기. 오류가 나오면 터미널의 오류 전체를 Codex 에게 보냅니다. 어제의 Streamlit 화면은 이제 쓰지 않습니다
  - 로컬에서 가입, 팬 로그인, 대화, 매니저 로그인을 직접 확인했다. `/health`와 `/version`도 각각 HTTP 200으로 응답했고, 상태는 `ok`, 버전 응답에는 `git_sha`와 `deployed_at`이 있었다.

  ```bash
  uv run uvicorn app.main:app --port 8001
  ```

- [v] Codex 에게 commit 과 push 요청하기
  ```text
  바뀐 파일의 목록을 먼저 보여 줘. 내가 승인하면 commit 하고 deploy 브랜치를 push 해 줘
  ```
- [v] GitHub 에서 PR 을 열고 검사가 통과하는지 보기. PR 은 3단계에서 이 브랜치의 코드가 VM 에서 실행되는지 확인한 뒤 병합합니다

### 3단계 VM 에 첫 배포

**목표:** Codex 가 VM 에 챗봇을 배포하게 하고, 배포 주소로 확인합니다.

- [v] VM 이 중지돼 있으면 시작하고, 방화벽 규칙 만들기. 순서는 사이트 문서 [VM 준비](https://sookmyung-sesac-ai-classroom.vercel.app/docs/guide-vm-setup)의 04절과 같고, 값만 아래처럼 정합니다

  | 항목 | 정할 값 |
  |---|---|
  | 이름 | `allow-idol-8001` |
  | 대상 태그 | `shop` |
  | 소스 IPv4 범위 | `0.0.0.0/0` |
  | 프로토콜과 포트 | TCP `8001` |

- [v] Codex 에게 VM 배포 요청하기. `고정외부IP` 는 `shop-ip` 의 주소입니다
  ```text
  deploy 브랜치의 챗봇을 내 VM 에 배포하고 싶어. VM 에는 ssh -i $HOME/.ssh/shop-vm student@고정외부IP 로 접속하면 돼.
  VM 의 ~/idol-chatbot 폴더에 이 저장소의 deploy 브랜치를 받고, 내 컴퓨터의 .env 를 scp 로 그 폴더에 복사한 뒤, Docker Compose 로 이미지를 빌드해 실행해 줘.
  실행할 명령과 명령마다의 뜻을 먼저 보여 줘. 내가 승인하면 실행하고, 두 컨테이너의 상태와 http://고정외부IP:8001/health 의 응답을 알려 줘. 응답이 오면 내 컴퓨터의 .env 에 있는 API_URL 을 http://고정외부IP:8001 로 바꿔 줘
  ```
- [v] 명령을 읽고 승인하기. 실습 4단계에서 입력한 명령과 비교해 보고, 쇼핑몰의 컨테이너나 폴더를 바꾸는 명령이 있으면 이유를 묻습니다
  - VM에서 `deploy` 브랜치의 `b327f1d`를 빌드했다. `docker compose ps`에서 앱과 nginx 모두 실행 중이고 nginx만 8001번 포트를 공개했다.
  - 시작 직후 외부 `/health` 요청은 502였지만, 별도 수정 없이 재확인했을 때 연속 두 번 200과 `{"status":"ok"}`를 받았다. 이후 로컬 `API_URL`을 VM 주소로 변경했다.
- [v] `requests.http` 로 배포 주소 확인하기. 배포 주소는 HTTP 라서 비밀번호와 서비스 API 키가 암호화되지 않습니다. 평소에 쓰는 비밀번호로 가입하지 않습니다

  | 확인할 것 | 기대하는 결과 | 배포 서버에서 확인한 결과 |
  |---|---|---|
  | [v] `/health` | 200 | 200, `{"status":"ok"}` |
  | [v] `/version` | 200. 두 값은 `unknown` 이어도 됨. 4단계의 자동 배포부터 값이 나옴 | 버전 응답 확인 |
  | [v] 로그인한 뒤 서비스 API 키 없이 보낸 대화 요청 | 401, `detail` 은 서비스 API 키 안내 | 401, 서비스 API 키가 필요하다는 안내 확인 |
  | [v] 로그인한 뒤 서비스 API 키를 넣어 보낸 대화 요청 | 200, 아이돌의 답 | 200, 아이돌 답변 확인 |
  | [v] 사진을 부탁하는 대화 요청 | 200, 사진 없이 답이 옴 | 200, 텍스트 답변과 `photo_url: null` 확인 |
  | [v] `MANAGER_PASSWORD` 로 매니저 로그인 | 200 | 200, 로그인 토큰 발급 확인 |

- [ ] 기대와 다르면 응답을 Codex 에게 보내 VM 의 로그에서 원인을 찾고, 고친 코드를 push 해 VM 에 다시 배포하게 하기
- [v] 배포 결과를 확인한 뒤 GitHub에서 `deploy` PR을 `main`에 병합하기
- [v] Codex에게 VM과 로컬의 `main`을 최신으로 맞추고 로컬에 `idol-cd` 브랜치를 만들도록 요청하기
  ```text
  PR 을 병합했어. VM 의 ~/idol-chatbot 을 main 브랜치의 최신 코드로 바꿔 줘. 내 컴퓨터에서도 main 의 최신 코드를 받고, 새 브랜치 idol-cd 를 만들어 줘
  ```
- [v] 05절의 "2단계"와 "3단계" 적기

### 4단계 CD 워크플로 만들기

**목표:** 언제, 무엇을, 어떤 순서로 배포할지 직접 설계하고, main 에 병합하면 자동으로 배포하는 CD 워크플로를 Codex 와 만듭니다.

- [v] 아래 질문에 답해 내 CD 설계를 05절의 "4단계"에 적기

  | 정할 것 | 스스로 답할 질문 |
  |---|---|
  | 실행하는 때 | PR 을 열 때와 main 에 병합할 때 각각 어디까지 실행하는가? 검사가 실패하면 어떻게 되는가? |
  | 이미지 | 어디서 빌드해 어디에 올리는가? 이미지의 태그로 어느 commit 의 코드인지 알 수 있는가? |
  | VM 에서 할 일 | 무엇을 어떤 순서로 실행하는가? `compose.yaml` 이나 `nginx.conf` 가 바뀌면 어떻게 반영하는가? |
  | 확인 | 새 코드가 잘 배포됐는지 무엇으로 확인하는가? |
  | 실패 | 새 컨테이너가 응답하지 않으면 어떻게 하는가? |

- [v] Codex 에게 내 CD 설계를 설명하고 보완할 점 묻기
  ```text
  이 버추얼 아이돌 챗봇을 GitHub Actions 로 내 VM 에 자동 배포하는 CD 워크플로를 만들고 싶어.
  PR 에서는 검사만 하고, main 에 병합한 코드가 검사를 통과했을 때만 배포하려고 해. 이미지는 GitHub Actions 에서 빌드해 GHCR 에 올리고, SSH 로 VM 에 접속해 (VM 에서 할 일)을 차례로 실행하게 할게. 배포한 뒤에는 (확인할 방법)으로 확인하고, 실패하면 (실패했을 때 할 일)을 하게 하려고 해.
  .github/workflows 폴더와 compose.yaml, nginx.conf 를 읽고, 이 설계에 부족한 점이나 보완할 점이 있는지 이유와 함께 알려 줘. 파일은 아직 고치지 마
  ```
- [v] 아래 질문으로 직접 검토하기

  | 검토할 것 | 스스로 답할 질문 |
  |---|---|
  | [v] 보완할 점 | Codex 가 알려 준 것이 이 과제에 꼭 필요한가? |
  | [v] 권한과 비밀 값 | 워크플로에 필요한 권한만 주는가? 접속 정보는 GitHub Secrets 에서만 읽는가? |
  | [v] 데이터 | 다시 배포해도 VM 의 `.env` 와 회원, 대화가 그대로 남는가? |

- [v] 반영할 항목을 고르고 이유를 05절의 "4단계"에 적은 뒤, Codex 에게 CD 워크플로 만들기 요청하기. 반영할 항목이 없으면 첫 문장을 "내 설계대로 할게" 로 바꿉니다
  ```text
  보완할 점 가운데 (고른 항목)을 내 설계에 더할게. VM 의 챗봇 폴더는 ~/idol-chatbot 이고, SSH 접속 정보는 GitHub Secrets 의 VM_HOST, VM_USER, VM_SSH_KEY 에서 읽게 해 줘. 워크플로에 더할 내용을 먼저 보여 주고, 내가 승인하면 파일을 고쳐 줘
  ```
- [v] 워크플로가 내 설계와 같은 조건과 순서로 실행되는지 읽어 보고 승인하기
  - [CI 워크플로](.github/workflows/ci.yml)에 `quality-check → build-and-push → deploy` 순서로 작업을 연결했다. 기존 GHCR 패키지가 비공개인지 먼저 확인하고, VM 접속 시에는 첫 배포 때 저장된 SSH 호스트 공개키와 대조한다.
  - 로컬에서 GitHub Actions 문법 검사와 모의 실행 10건, Ruff, mypy, pytest 22건을 통과했다. 실제 GHCR 업로드와 VM 자동 배포는 PR 병합 후 확인한다.
- [v] Codex 에게 배포용 SSH 키 만들기 요청하기. 쇼핑몰의 개인키는 VM 에서 지웠고, GitHub Secrets 에 넣은 값은 다시 볼 수 없으므로 새로 만듭니다
  ```text
  GitHub Actions 가 VM 에 접속할 때만 쓸 SSH 키를 새로 만들고 싶어. VM 의 ~/.ssh/idol_deploy_key 에 암호 없이 만들고, 공개키는 VM 의 ~/.ssh/authorized_keys 끝에 더해 줘. 개인키의 내용은 출력하지 마.
  실행할 명령과 명령마다의 뜻을 먼저 보여 주고, 내가 승인하면 실행해 줘
  ```
- [v] 명령을 읽고 승인한 뒤 VM에서 배포용 Ed25519 키 생성 및 공개키 등록 확인하기
  - 기존 `authorized_keys` 내용을 유지하고 새 공개키를 마지막 줄에 한 번만 추가했다. 개인키와 `authorized_keys`는 권한 `600`, 공개키는 `644`로 확인했다.
- [v] VS Code 의 터미널에서 개인키의 내용 보기. `ssh` 명령 뒤에 큰따옴표로 적은 명령은 VM 에서 실행됩니다

  ```bash
  ssh -i $HOME/.ssh/shop-vm student@고정외부IP "cat ~/.ssh/idol_deploy_key"
  ```

- [v] `idol-chatbot` 저장소의 **Settings > Secrets and variables > Actions** 에서 **New repository secret** 으로 셋 등록하기. 개인키는 Codex 의 대화에 붙여 넣지 않습니다

  | 이름 | 넣을 값 |
  |---|---|
  | `VM_HOST` | VM 의 고정 외부 IP |
  | `VM_USER` | `student` |
  | `VM_SSH_KEY` | 터미널에 나온 개인키 전체(`BEGIN` 줄부터 `END` 줄까지) |

- [v] Codex 에게 commit 과 push 요청하기
  ```text
  바뀐 파일의 목록을 먼저 보여 줘. 내가 승인하면 commit 하고 idol-cd 브랜치를 push 해 줘
  ```
- [ ] GitHub 에서 PR 을 열고, 검사만 실행되고 이미지 올리기와 배포는 건너뛰는지 보기
- [ ] PR 의 검사가 통과하면 병합하고, 저장소의 **Actions** 탭에서 검사, 이미지 올리기, 배포가 차례로 성공하는지 보기. 실패하면 로그의 오류를 Codex 에게 보내 원인을 찾습니다. 파일을 고칠 때는 최신 main 에서 새 브랜치를 만들어 PR 로 병합하고, Secrets 만 고쳤으면 실패한 실행의 화면에서 **Re-run jobs > Re-run failed jobs** 를 누릅니다
- [ ] Codex 에게 배포 결과 확인 요청하기
  ```text
  PR 을 병합했고 GitHub Actions 의 배포가 성공했어. 내 컴퓨터에서 main 의 최신 코드를 받고, http://고정외부IP:8001/version 의 git_sha 가 main 의 마지막 commit 과 같은지 확인해 줘. 같으면 VM 의 개인키 파일 ~/.ssh/idol_deploy_key 도 지워 줘. VM 에서 실행할 명령은 먼저 보여 줘
  ```
- [ ] `requests.http` 에서 다시 로그인하고 나눈 대화를 보는 요청(`/me/messages`)을 보내, 3단계에서 나눈 대화가 남아 있는지 보기. 이번 자동 배포는 컨테이너를 새로 만든 재배포입니다
- [ ] 배포에 성공한 **Actions** 화면과 `/version` 응답을 캡처해 `outputs/` 에 저장하고, 05절의 "4단계" 마저 적기. commit 은 5단계 끝에 합니다

### 5단계 Next.js 화면을 만들어 Vercel 에 배포

**목표:** Streamlit 화면을 Next.js 로 새로 만들고, 내 컴퓨터와 Vercel 의 화면이 VM 의 챗봇과 통신하게 합니다.

- [ ] 내 컴퓨터의 새 터미널에서 Next.js 프로젝트 만들기. `idol-chatbot` 폴더 안이 아니라 `~/sesac` 에서 실행합니다. `node --version` 의 결과는 `v26` 으로 시작하면 됩니다. `create-next-app` 은 기본 파일을 만들고 패키지를 설치하는 명령입니다. 마지막 줄은 Codex 가 따를 규칙 파일을 복사합니다

  ```bash
  cd ~/sesac
  node --version
  npx --yes create-next-app@16 idol-front --yes --empty
  cd idol-front
  uv run ../sesac-step3-practice/복사.py idol-front
  ```

- [ ] GitHub 에서 `idol-front` 저장소를 README 없이 **Public** 으로 만들기
- [ ] VS Code 에서 `idol-front` 폴더를 열고, Codex 의 새 대화에서 코드 올리기와 환경 파일 만들기 요청하기
  ```text
  이 폴더의 코드를 내 GitHub 저장소 https://github.com/사용자이름/idol-front 의 main 에 올리고 싶어. 올릴 파일을 먼저 보여 주고, 내가 승인하면 올려 줘.
  .env.local 에는 ../idol-chatbot/.env 의 API_URL 과 SERVICE_API_KEY 를 옮겨 줘. 값은 출력하지 말고 이 파일은 Git 에 올리지 마
  ```
- [ ] Codex 에게 내 화면 설계를 설명하고 보완할 점 묻기
  ```text
  버추얼 아이돌 챗봇의 화면을 이 폴더에 Next.js 로 새로 만들고 싶어. 전에 쓰던 Streamlit 화면은 ../idol-chatbot/front 에, API 명세는 ../idol-chatbot/docs/api-spec.md 에 있어.
  브라우저는 Next.js 서버에만 요청하고, Next.js 서버가 서비스 API 키를 넣어 VM 의 챗봇에 요청하게 하려고 해. 챗봇의 주소와 서비스 API 키는 환경 변수 API_URL, SERVICE_API_KEY 에서 읽고, 로그인 토큰은 (저장할 곳)에 저장할게.
  두 자료와 ../idol-chatbot/DEPLOY.md 01절의 "필수 확인 항목: 화면" 표를 읽고, 이 설계에 부족한 점이나 보완할 점이 있는지 이유와 함께 알려 줘. 파일은 아직 만들지 마
  ```
- [ ] 아래 질문으로 직접 검토하기

  | 검토할 것 | 스스로 답할 질문 |
  |---|---|
  | 서비스 API 키 | 브라우저로 가는 코드나 응답에 서비스 API 키가 들어가지 않는가? |
  | 로그인 토큰 | 브라우저의 자바스크립트가 읽지 못하면서, 새로 고침해도 로그인이 유지되는 곳에 저장하는가? |
  | 전달하는 요청 | Next.js 서버가 화면에서 쓰는 요청만 챗봇에 전달하는가? |
  | 실시간 답 | 챗봇의 답을 다 모은 뒤가 아니라 받는 대로 화면에 보내는가? |
  | 사진 | `https` 로 연 화면에서 `http` 인 챗봇의 사진이 보이는가? |
  | 보완할 점 | Codex 가 알려 준 보완할 점이 화면 확인 항목에 꼭 필요한가? |

- [ ] 반영할 항목을 골라 `idol-chatbot` 의 `DEPLOY.md` 05절 "5단계"에 적고, 구현 계획 요청하기. 반영할 항목이 없으면 첫 문장을 "내 설계대로 할게" 로 바꿉니다
  ```text
  보완할 점 가운데 (고른 항목)을 내 설계에 더할게. ../idol-chatbot/DEPLOY.md 01절의 "필수 확인 항목: 화면" 표를 모두 만족하는 화면을 만드는 구현 계획을 보여 주고, 내가 승인하면 파일을 만들어 줘
  ```
- [ ] 계획을 읽고 승인해 구현한 뒤, 화면을 켜고 `http://localhost:3000` 에서 01절의 화면 확인 항목 보기. 오류가 나오면 화면과 터미널의 오류를 Codex 에게 보냅니다

  ```bash
  npm run dev
  ```

- [ ] 브라우저의 개발자 도구(F12)에서 **Network** 탭을 열고 대화를 한 번 보내, 요청의 주소가 `localhost:3000` 이고 헤더에 `X-API-Key` 가 없는지 보기. 이어서 **Application** 탭의 **Cookies** 에서 로그인 쿠키를 지우고 대화를 보내, 로그인 화면이 나오는지 보기
- [ ] Vercel 이 새 저장소를 볼 수 있게 하기. [vercel.com/new](https://vercel.com/new) 의 저장소 목록에 `idol-front` 가 없으면 **Adjust GitHub App Permissions** 를 눌러 더합니다. **Import** 는 누르지 않습니다
- [ ] Codex 에게 저장소를 Vercel 프로젝트에 연결해 달라고 요청하기
  ```text
  Vercel MCP 로 내 GitHub 저장소 https://github.com/사용자이름/idol-front 를 Vercel 프로젝트에 연결해 줘. 프로젝트 이름은 소문자로 idol-front-사용자이름 이야. 지금은 연결만 하고 다른 설정은 바꾸지 마. 끝나면 프로젝트가 잘 연결되었는지 확인해서 알려 줘
  ```
  접근 승인 링크를 받으면 실습 6단계처럼 Vercel 에 로그인한 브라우저에서 열고, 같은 Codex 대화에 `승인했습니다` 를 보냅니다.

- [ ] [vercel.com](https://vercel.com) 에서 새 프로젝트를 열고, 왼쪽 메뉴의 **Environment Variables** 에 `.env.local` 의 두 값을 등록하기. 환경은 **Production** 을 고르고 **Save** 를 누릅니다. 서비스 API 키는 Codex 의 대화에 붙여 넣지 않습니다
- [ ] Codex 에게 배포 요청하기
  ```text
  바뀐 파일의 목록을 먼저 보여 줘. 내가 승인하면 commit 하고 main 에 push 한 뒤, Vercel MCP 로 idol-front-사용자이름 프로젝트의 배포가 끝났는지 확인해 줘. 실패했으면 로그에서 찾은 원인을 알려 주고, 코드나 설정은 아직 고치지 마
  ```
- [ ] `https://idol-front-사용자이름.vercel.app` 에서 01절의 화면 확인 항목을 다시 보고, 대화한 화면을 캡처해 `idol-chatbot` 의 `outputs/` 에 저장하기. 화면 주소를 아는 사람은 누구나 가입해 대화할 수 있고, 그만큼 내 Upstage 크레딧을 씁니다
- [ ] VS Code 에서 `idol-chatbot` 폴더를 다시 열고, Codex 에게 Streamlit 화면 지우기 요청하기
  ```text
  Next.js 화면을 새로 만들어서 Streamlit 화면은 이제 쓰지 않아. 최신 main 에서 새 브랜치 deploy-record 를 만들고, front 폴더와 streamlit 패키지를 지운 뒤 테스트가 통과하는지 알려 줘
  ```
- [ ] 05절의 "5단계"를 적고 06절에서 마친 항목을 표시한 뒤, Codex 에게 commit 과 push 요청하기
  ```text
  바뀐 파일의 목록을 먼저 보여 줘. 내가 승인하면 commit 하고 deploy-record 브랜치를 push 해 줘
  ```
- [ ] GitHub 에서 PR 을 열어 병합하고, 자동 배포가 끝나면 배포 주소의 `/version` 에 나온 `git_sha` 가 main 의 마지막 commit 과 같은지 보기

<details>
<summary>5단계에서 자주 나는 오류</summary>

| 보이는 것 | 할 일 |
|---|---|
| PowerShell 에서 `npm.ps1 파일을 로드할 수 없습니다` | `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` 를 실행하고 다시 하기 |
| 화면이 챗봇 서버에 연결하지 못함 | VM 이 켜져 있는지, `API_URL` 이 `http://고정외부IP:8001` 인지 보기 |
| 대화를 보내면 `서비스 API 키가 필요합니다.` 가 나오거나 로그인 화면으로 돌아감 | `SERVICE_API_KEY` 가 VM 의 `.env` 와 같은지 보기 |
| 답이 조금씩 나오지 않고 한꺼번에 나옴 | Codex 에게 Next.js 서버의 코드와 `idol-chatbot` 의 `nginx.conf` 에서 답을 모으는 곳이 있는지 묻기 |
| 환경 변수를 고쳤는데 Vercel 의 화면이 그대로임 | 바꾼 값은 새로 배포할 때 적용됨. commit 을 하나 더 push 하기 |

</details>

### 심화 1 배포 주소의 버전을 자동으로 확인하기

**목표:** 배포가 끝나면 러너가 배포 주소의 `/version` 을 읽어, 이번 commit 이 아니면 job 이 실패하게 합니다.

- [ ] Codex 에게 설계를 설명하고 보완할 점 묻기
  ```text
  배포가 끝난 뒤, GitHub Actions 의 러너가 인터넷에서 배포 주소의 /version 을 읽어 git_sha 가 방금 배포한 commit 과 같은지 확인하게 하고 싶어. 다르면 배포 job 이 실패해야 해. 배포 주소는 GitHub Secrets 의 VM_HOST 와 8001 포트로 만들게.
  .github/workflows 폴더의 워크플로를 읽고, 이 설계에 부족한 점이나 보완할 점이 있는지 이유와 함께 알려 줘. 파일은 아직 고치지 마
  ```
- [ ] 정한 뒤 구현해 PR 로 병합하고, 배포 job 의 로그에서 새 step 의 결과 보기

### 심화 2 multi-stage 빌드로 이미지 줄이기

**목표:** 실행에 필요한 것만 담아 이미지 크기를 줄입니다.

- [ ] 고치기 전에 VM 에서 `docker images` 를 실행해 챗봇 이미지의 크기 적기
- [ ] Codex 에게 설계를 묻기
  ```text
  Dockerfile 을 multi-stage 빌드로 바꿔 이미지 크기를 줄이고 싶어. 빌드 단계에서 패키지를 설치하고, 실행 단계에는 설치한 가상 환경과 코드만 담으려고 해.
  Dockerfile 과 .dockerignore 를 읽고, 이 설계에 부족한 점이나 보완할 점이 있는지 이유와 함께 알려 줘. 파일은 아직 고치지 마
  ```
- [ ] 구현 계획을 승인해 구현하고 PR 로 병합한 뒤, `docker images` 의 크기와 `/health` 의 응답을 다시 보기

## 05. 기술적 의사결정

단계마다 정한 것을 내 말로 적습니다. 1단계 기록은 브랜치 `deploy` 에서 commit 합니다. 2단계와 3단계 기록, 4단계의 설계는 `idol-cd` 에서 commit 합니다. 4단계의 결과와 5단계 기록은 적어 두었다가 `deploy-record` 에서 commit 합니다. 근거에는 직접 확인한 출력, 로그, 문서 링크를 적습니다.

### 1단계 배포 설계

- **서비스 API 키를 확인하는 위치와 이유**  
  로그인과 매니저 권한을 확인하는 [app/api/deps.py](app/api/deps.py)에 서비스 API 키를 검사하는 공통 함수를 두기로 했다. [대화 코드](app/api/chat.py)를 보니 일반 전송과 실시간 전송이 나뉘어 있어 한 곳만 검사하면 다른 경로로 모델을 호출할 수 있다. 두 전송 경로와 [매니저 일정 등록](app/api/manager.py)에 이 함수를 연결하면 nginx 없이도 같은 조건으로 테스트할 수 있다. 기존 로그인과 매니저 권한 검사도 유지한다.

- **매니저 비밀번호를 관리하는 방법과 이유**  
  [기존 계정 생성 코드](app/services/auth_service.py)의 `ensure_manager()`는 매니저가 이미 있으면 아무 작업도 하지 않는다. 그래서 앱이 시작될 때 `.env`의 `MANAGER_PASSWORD`를 읽어 계정이 없으면 생성하고, 기존 계정은 비밀번호가 바뀐 경우에만 해시를 갱신하기로 했다. 이렇게 하면 회원과 대화를 지우지 않고 이전 비밀번호로 로그인을 막을 수 있다.

- **데이터를 저장하는 방법과 이유**  
  [앱 설정](app/core/config.py)을 보면 DB와 사진은 각각 다른 경로에 저장되고, [대화 저장 코드](app/db/message_store.py)는 사진 파일명만 DB에 기록한다. DB만 남기면 지난 대화에서 사진을 다시 볼 수 없다. 그래서 `idol.db`와 `photos/`를 [Docker 이름 있는 볼륨](https://docs.docker.com/engine/storage/volumes/) 하나에 함께 저장하고, 앱 컨테이너를 교체해도 같은 볼륨을 연결하기로 했다.

- **반영한 보완 사항과 제외한 방법**  
  VM이 재시작되면 두 컨테이너가 다시 실행되도록 하고, `/version`의 배포 시각은 배포할 때만 갱신하기로 했다. 그래야 재시작해도 마지막 배포 시각을 확인할 수 있다. nginx에서 서비스 키를 중복 검사하지 않고 FastAPI 한 곳에서 관리한다. VM에 Codex를 별도로 설치하는 방안도 제외했다. [사진 도구](app/agents/tools.py)가 이미 생성 실패를 처리하므로 사진 없이 대화가 이어지는지 확인하면 된다.

### 2단계 구현

- **외부 요청과 실시간 답변** — [compose.yaml](compose.yaml)에서 nginx에만 `8001:80`을 설정했다. 기존 쇼핑몰이 VM의 80번 포트를 쓰고 있어서 챗봇은 8001번으로 분리했다. [nginx.conf](nginx.conf)에서는 요청을 내부 주소 `http://app:8000`으로 전달한다. 사진 주소에 외부 포트가 남도록 `Host`에 `$http_host`를 전달하고, 실시간 답변이 한꺼번에 오지 않도록 `proxy_buffering off`를 설정했다.
- **데이터와 실행 권한** — 앱의 `/storage`에 `idol-data` 볼륨을 연결해 DB와 사진을 함께 보관하도록 했다. [Dockerfile](Dockerfile)에서 앱 전용 사용자 `idol`에게 이 폴더의 쓰기 권한을 줬다. [Docker 제외 목록](.dockerignore)에는 로컬 DB, 사진과 환경 파일을 넣었다.
- **인증과 테스트** — [공통 키 검사](app/api/deps.py)를 일반·실시간 대화 전송과 일정 등록에 적용했다. [매니저 계정 처리](app/services/auth_service.py)도 수정해 기존 계정에 새 비밀번호가 반영되도록 했다. [배포 테스트 7개](tests/test_deploy.py)를 추가한 뒤 로컬에서 `22 passed`를 확인했고 PR의 CI 검사도 통과했다.
- **PR 주소** — [#2 · deploy → main](https://github.com/eunyeong-bae/idol-chatbot/pull/2)

### 3단계 첫 배포

- **배포 주소** — [챗봇 API](http://34.64.48.231:8001/docs) · [서버 상태](http://34.64.48.231:8001/health)
- **첫 배포와 오류 확인** — VM의 `~/idol-chatbot`에서 `deploy` 브랜치의 `b327f1d`를 `docker compose up -d --build`로 실행했다. 두 컨테이너가 모두 `Up`으로 표시됐지만 처음에는 외부 `/health` 요청에 nginx가 `502 Bad Gateway`를 반환했다. 설정을 바꾸거나 재시작하지 않고 잠시 뒤 다시 요청하니 연속 두 번 `200`과 `{"status":"ok"}`가 왔다. 이후 배포를 확인할 때는 컨테이너 상태와 외부 응답을 함께 보기로 했다.
- **배포 주소에서 확인한 결과** — 팬으로 로그인한 뒤 같은 메시지를 보냈다. 서비스 키를 빼면 `401`, 넣으면 `200`과 아이돌의 답변이 왔다. 사진을 부탁했을 때도 글로 답했고 `photo_url`은 `null`이었다. 매니저 로그인도 `200`으로 성공했다.
- **병합 후 확인** — PR #2를 병합하고 VM과 로컬의 `main`, 로컬에서 새로 만든 `idol-cd`가 모두 `2b90786`을 가리키는지 확인했다. `git diff deploy main`에 파일 차이가 없어 첫 배포 컨테이너를 그대로 유지했다.

### 4단계 자동 배포

#### CD 설계

1. **언제 배포할까?** PR에서는 [기존 CI](.github/workflows/ci.yml)의 Ruff 린트·포맷 검사, mypy, pytest만 실행한다. PR을 병합해 `main`에 변경이 들어오면 병합된 코드로 같은 검사를 다시 한다. [GitHub Actions의 작업 의존성](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idneeds)을 이용해 검사에 성공해야 이미지를 올리고, 이미지 업로드까지 성공해야 VM 배포를 시작하도록 한다.
2. **어떤 이미지를 배포할까?** GitHub Actions에서 [Dockerfile](Dockerfile)로 앱 이미지를 빌드해 GitHub의 이미지 저장소인 GHCR에 올린다. 이미지 이름은 `ghcr.io/eunyeong-bae/idol-chatbot`으로 하고, 태그와 빌드 인자 `GIT_SHA`에 검사한 커밋의 전체 식별자(SHA)를 똑같이 넣는다. 이렇게 하면 이미지와 `/version` 응답을 같은 커밋과 대조할 수 있다.
3. **VM에서 어떤 순서로 실행할까?** GitHub Secrets의 `VM_HOST`, `VM_USER`, `VM_SSH_KEY`로 SSH에 접속해 `~/idol-chatbot`에서만 작업한다.
   - 원격 `main`을 가져온 뒤 최신 커밋이 배포 대상과 다르면 오래된 배포를 중단한다. 일치하면 해당 커밋까지 로컬 `main`을 갱신해 [compose.yaml](compose.yaml)과 [nginx.conf](nginx.conf)를 이미지와 같은 버전으로 맞춘다.
   - 배포 작업의 `GITHUB_TOKEN`을 SSH 연결의 표준 입력으로 전달해 VM에서 `docker login ghcr.io --password-stdin`으로 임시 인증한다. 이때 GitHub 사용자 이름도 지정한다. 인증 정보는 이번 배포 전용 임시 Docker 설정 폴더에만 저장하고, 성공과 실패에 관계없이 작업이 끝날 때 정리한다.
   - `IMAGE_TAG`에 배포 대상 SHA를 지정하고 `docker compose pull app`으로 해당 비공개 이미지를 먼저 받는다. 인증이나 다운로드에 실패하면 기존 컨테이너를 교체하지 않는다.
   - `DEPLOYED_AT`에 이번 배포 시각을 한 번만 지정한다. [`docker compose up -d --no-build --force-recreate`](https://docs.docker.com/reference/cli/docker/compose/up/)로 앱과 nginx를 함께 다시 만들어 변경된 설정을 읽게 한다. VM의 `.env`와 회원·대화가 담긴 `idol-data` 볼륨은 그대로 사용한다.
4. **성공 여부를 어떻게 확인할까?** 배포 작업에서 VM의 nginx를 거쳐 `http://127.0.0.1:8001/health`가 HTTP 200과 `{"status":"ok"}`를 반환하는지 확인한다. 작업이 끝나면 외부 [버전 조회](http://34.64.48.231:8001/version)의 `git_sha`를 병합한 커밋과 직접 비교한다. 같은 팬 계정으로 다시 로그인해 `GET /idols/4/messages`에서 첫 배포 때 태준과 나눈 대화가 남았는지도 확인한다.
5. **응답이 없으면 어떻게 할까?** 첫 배포 때 컨테이너가 실행 중이어도 잠시 502가 나온 뒤 정상화됐다. 그래서 5초 간격으로 최대 2분 동안 상태를 확인하기로 했다. 그 안에 정상 응답이 없으면 배포 작업을 실패로 표시한다. 챗봇 컨테이너 상태와 로그로 원인을 확인하고, 코드 문제는 수정 PR을 병합해 다시 배포한다. 접속 정보만 잘못됐다면 Secrets를 수정하고 실패한 작업만 다시 실행한다.

#### 반영한 보완 사항과 이유

- **GHCR 이미지 비공개 유지** — 배포용 이미지를 받을 수 있는 대상을 제한하기 위해 `idol-chatbot` 패키지는 GHCR의 기본값인 Private으로 유지하기로 했다. 첫 업로드 후 패키지가 이 저장소에 연결되어 있고 워크플로에 읽기 권한이 있는지 확인한다. 비공개 이미지에서도 `.env`, DB, 사용자가 받은 사진은 제외한다. [GitHub 컨테이너 레지스트리 인증 안내](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)
- **작업별 권한 분리** — PR 검사에는 `contents: read`, 빌드와 업로드에는 `contents: read`와 `packages: write`, VM 배포에는 `packages: read`만 부여한다. GHCR 인증에는 각 작업에서 GitHub Actions가 발급한 `GITHUB_TOKEN`을 사용한다. SSH 접속 정보는 배포 작업에서만 GitHub Secrets의 `VM_HOST`, `VM_USER`, `VM_SSH_KEY`로 읽는다.
- **배포 실패 처리와 데이터 보존** — 이미지 다운로드가 실패하면 기존 컨테이너를 유지한다. 교체 후에는 첫 배포 때 겪은 일시적인 502와 지속적인 장애를 구분하기 위해 위의 재시도 기준을 적용한다. 재배포해도 VM의 `.env`와 `idol-data` 볼륨을 그대로 사용하고, 기존 대화가 남았는지는 배포 후 직접 확인한다.

#### 제외한 보완 사항과 이유

- **동시 배포 방지 설정** — 혼자 작업하면서 한 번의 배포를 확인한 뒤 다음 PR을 병합하므로 이번에는 `concurrency` 설정을 생략한다. 배포 직전 커밋 비교는 유지한다. 이 비교만으로 동시에 시작한 두 배포가 겹치는 상황까지 막을 수는 없다.
- **장기 토큰 발급과 VM 상시 로그인** — 배포할 때만 임시 인증하면 되므로 별도 개인 토큰을 발급하거나 VM의 기본 Docker 설정에 인증 정보를 남기지 않는다.
- **자동 롤백** — 이전 이미지와 설정을 함께 복구하는 절차를 추가하는 대신 실패 원인을 확인한 뒤 다시 배포하기로 했다. 그동안 서비스에 접속하지 못할 수 있다.
- **외부 버전 자동 검증** — 외부에서 `/version`을 자동으로 대조하는 작업은 선택 심화에 해당하므로 이번에는 직접 확인한다.

#### 배포 결과

- PR 주소:
- 배포한 commit 과 `/version` 의 값:
- 자동 배포 뒤에 대화가 남았는지:

### 5단계 Next.js 화면
- 로그인 토큰을 저장한 곳과 이유:
- 브라우저가 챗봇 서버에 직접 요청하지 않게 한 이유:
- 반영한 보완할 점과 반영하지 않은 보완할 점, 각각의 이유:
- 화면 주소:

### 심화에서 한 것
- 고른 심화:
- 최종 결정과 이유:
- 결과:

## 06. 제출 전 확인

마친 항목은 `[ ]` 안에 알파벳 `v`를 적어 `[v]`로 바꿉니다.

- [ ] 01절의 필수 확인 항목을 모두 확인했습니다
- [ ] 테스트가 통과하고, PR 에서는 이미지를 올리거나 배포하지 않았습니다
- [ ] main 에 병합하면 자동으로 배포되고, `/version` 의 `git_sha` 가 마지막 commit 과 같았습니다
- [ ] Vercel 의 화면에서 팬과 매니저로 로그인해 확인했고, 브라우저의 요청에 서비스 API 키가 없습니다
- [ ] `.env`, `.env.local`, `idol.db`, `photos/` 를 GitHub 저장소에 올리지 않았습니다
- [ ] 기술적 의사결정을 내 말로 적었습니다

플로우업 23차 과제에 아래 네 주소를 제출합니다. 채점할 때 두 배포 주소에 접속하므로, 제출한 뒤에도 VM 을 중지하지 않습니다.

- 챗봇 저장소: `https://github.com/사용자이름/idol-chatbot`
- 화면 저장소: `https://github.com/사용자이름/idol-front`
- 화면 주소: `https://idol-front-사용자이름.vercel.app`
- 챗봇 서버 주소: `http://고정외부IP:8001/docs`

마감은 12-31(목) 18:00 이고, 끝내지 못하면 01-04(월) 09:00 전까지 제출합니다.
