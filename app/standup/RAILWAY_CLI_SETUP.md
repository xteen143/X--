# HL봇 프로젝트 — Railway 크론 배포 (터미널/CLI)

매일 11:10(KST)에 Slack 업무일지를 자동 게시하는 크론 서비스를 **Railway CLI**로 만드는 방법입니다.
실행 커맨드는 `python -m app.standup.daily_report`, 크론 설정은 저장소의 `railway.cron.json`을 사용합니다.

> 참고: 크론 서비스는 실행 후 종료(Restart: Never)되고 Railway가 스케줄마다 다시 트리거합니다.
> 웹 서비스용 `railway.json`은 건드리지 않습니다.

---

## 0. 사전 준비 (토큰 2개)

| 값 | 발급처 | 형식 |
|---|---|---|
| `SLACK_BOT_TOKEN` | https://api.slack.com/apps → 앱 생성 → OAuth & Permissions | `xoxb-...` |
| `ANTHROPIC_API_KEY` | https://console.anthropic.com → API Keys | `sk-ant-...` |

**Slack 봇 스코프**(Bot Token Scopes): `channels:read`, `channels:history`, `channels:join`, `chat:write`, `users:read`
설치 후 결과 게시 채널 `C0C0551DQP5`에 봇을 초대해두세요: 채널에서 `/invite @봇이름`

---

## 1. Railway CLI 설치 & 로그인

```bash
# 설치 (셋 중 하나)
npm i -g @railway/cli
# 또는
brew install railway
# 또는
bash <(curl -fsSL cli.new)

# 버전 확인
railway --version

# 로그인 (브라우저 열림)
railway login
# 브라우저 못 여는 환경이면:
railway login --browserless
```

---

## 2. 프로젝트 연결/생성

```bash
cd /경로/X--        # 저장소 루트로 이동

# 기존 "HL봇" 프로젝트가 이미 있으면 연결:
railway link
# (프롬프트에서 팀 → HL봇 프로젝트 → environment 선택)

# 새로 만들 거면:
railway init
# → 프로젝트 이름 입력: HL봇
```

---

## 3. 크론 서비스 추가

```bash
# 크론 전용 서비스 하나 추가
railway add --service standup-cron

# 이후 명령들이 이 서비스를 대상으로 하도록 선택
railway service standup-cron
```

---

## 4. 환경변수 등록 (CLI)

```bash
railway variables \
  --set "SLACK_BOT_TOKEN=xoxb-여기붙여넣기" \
  --set "ANTHROPIC_API_KEY=sk-ant-여기붙여넣기" \
  --set "TARGET_CHANNEL=C0C0551DQP5" \
  --set "TIMEZONE=Asia/Seoul" \
  --set "REPORT_PERIOD=today" \
  --set "ANTHROPIC_MODEL=claude-opus-5" \
  --set "SLACK_AUTO_JOIN=true"

# 확인
railway variables
```

> 전날 하루 전체를 정리하려면 `REPORT_PERIOD=yesterday` 로 바꾸세요.
> 비용을 낮추려면 `ANTHROPIC_MODEL=claude-sonnet-5` (또는 `claude-haiku-4-5`).

---

## 5. 크론 설정 적용 (`railway.cron.json`)

크론 스케줄/시작 커맨드/재시작 정책은 저장소의 `railway.cron.json`에 이미 정의돼 있습니다:

```json
{
  "build":  { "builder": "NIXPACKS" },
  "deploy": {
    "startCommand": "python -m app.standup.daily_report",
    "cronSchedule": "10 2 * * *",     // UTC 02:10 = KST 11:10
    "restartPolicyType": "NEVER",
    "numReplicas": 1
  }
}
```

이 파일을 이 서비스의 설정으로 쓰게 하려면 **서비스의 Config 파일 경로를 `railway.cron.json`으로 지정**해야 합니다.
현재 Railway CLI에는 크론 스케줄/Config 경로를 직접 넣는 명령이 없어서, **이 한 단계만 대시보드에서** 처리합니다:

1. https://railway.app → HL봇 프로젝트 → `standup-cron` 서비스 → **Settings**
2. **Config-as-code / Railway Config File** 경로에 `railway.cron.json` 입력 → 저장
   - (항목이 없으면 수동 설정: Start Command `python -m app.standup.daily_report`, Cron Schedule `10 2 * * *`, Restart Policy `Never`)

---

## 6. 배포

```bash
# 현재 디렉터리(저장소)를 이 서비스로 배포
railway up --service standup-cron
```

배포가 끝나면 5번의 Config가 적용되어 매일 KST 11:10에 자동 실행됩니다.

---

## 7. 테스트 (스케줄 안 기다리고 즉시 확인)

```bash
# Railway에 등록된 환경변수를 주입해서 로컬에서 즉시 실행 (초안만, 게시 안 함)
railway run python -m app.standup.daily_report --dry-run

# 실제 게시까지 한 번 돌려보기
railway run python -m app.standup.daily_report

# 크론 서비스 로그 보기
railway logs --service standup-cron
```

---

## 자주 헷갈리는 점

- **크론은 UTC 기준** → `10 2 * * *` 가 KST 11:10 입니다.
- **11:10 실행 + `REPORT_PERIOD=today`** 는 그날 00:00~11:10 대화만 요약합니다. 전날 전체는 `yesterday`.
- Railway에서 도는 거라 **내 PC가 꺼져 있어도** 정상 작동합니다.
- 크론 서비스는 매 실행마다 새 배포 로그가 남습니다(정상). Restart Policy가 `Never`라 실행 후 종료됩니다.

---

## 요약 (한 번에 복붙용)

```bash
railway login
cd /경로/X--
railway link            # 또는 railway init (이름: HL봇)
railway add --service standup-cron
railway service standup-cron
railway variables \
  --set "SLACK_BOT_TOKEN=xoxb-..." \
  --set "ANTHROPIC_API_KEY=sk-ant-..." \
  --set "TARGET_CHANNEL=C0C0551DQP5" \
  --set "TIMEZONE=Asia/Seoul"
# 대시보드에서 Config 파일 경로 = railway.cron.json 지정 (5번)
railway up --service standup-cron
railway run python -m app.standup.daily_report --dry-run   # 테스트
```
