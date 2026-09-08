# 업무일지 봇 (Daily Slack Work-Log Bot)

## 요약 (What it does)

매일 11시 10분에 실행되어, 봇이 접근할 수 있는 **모든 공개(public) 슬랙 채널**의
오늘 메시지를 읽고, 말한 사람별로 Claude가 스크럼 형식의 한국어 요약을 생성한 뒤,
대상 채널(`C0C0551DQP5`)에 다음과 같이 게시합니다.

- 부모 메시지: `9월 8일 업무일지` (한국어 월/일)
- 각 사람마다 하나의 **스레드 답글**로 그 사람의 업무 요약

비공개(private) 채널은 의도적으로 제외됩니다 (`types="public_channel"`만 조회).

This bot reads today's messages from every **public** Slack channel the bot can
access, summarizes each person's work with Claude in Korean (scrum style), and
posts a parent message plus one threaded reply per person to the target channel.
Private channels are intentionally excluded.

## 환경 변수 (Environment variables)

### 필수 (Required)

| 변수 | 설명 |
| --- | --- |
| `SLACK_BOT_TOKEN` | 슬랙 봇 토큰 (`xoxb-...`) |
| `ANTHROPIC_API_KEY` | Anthropic API 키 (SDK가 자동으로 읽지만 존재 여부를 검증함) |

### 선택 (Optional, defaults shown)

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `TARGET_CHANNEL` | `C0C0551DQP5` | 리포트를 게시할 채널 |
| `ANTHROPIC_MODEL` | `claude-opus-5` | 요약 모델 |
| `TIMEZONE` | `Asia/Seoul` | 리포트 기간/제목 계산에 사용 |
| `REPORT_PERIOD` | `today` | `today` \| `yesterday` \| `last24h` |
| `SLACK_AUTO_JOIN` | `true` | 봇이 미가입 공개 채널을 자동 가입 |
| `INCLUDE_BOT_MESSAGES` | `false` | 봇/앱 메시지를 그룹핑에 포함 |
| `MAX_MESSAGES_PER_CHANNEL` | `1000` | 채널당 메시지 수집 상한 (안전장치) |

예시는 [`.env.example`](./.env.example) 참고.

## Slack 봇 OAuth 스코프 (Required scopes)

봇 토큰에 다음 스코프가 필요합니다.

- `channels:read` — 공개 채널 목록 조회
- `channels:history` — 공개 채널/스레드 메시지 읽기
- `channels:join` — 공개 채널 자동 가입 (`SLACK_AUTO_JOIN=true`인 경우)
- `chat:write` — 리포트 게시
- `users:read` — 사용자 표시 이름 조회

봇은 공개 채널을 읽을 수 있어야 합니다. 자동 가입(`channels:join`)을 켜거나,
읽고 싶은 채널에 봇을 직접 초대하세요. **비공개 채널은 이 봇에서 제외됩니다.**

## 실행 방법

### Dry run (슬랙에 게시하지 않고 stdout으로 미리보기)

```bash
python -m app.standup.daily_report --dry-run
```

Dry run은 슬랙에서 메시지를 읽어오기 위해 `SLACK_BOT_TOKEN`이 필요하지만,
`ANTHROPIC_API_KEY`는 필요하지 않습니다(요약은 원본 메시지로 대체 출력).

### 실제 실행

```bash
python -m app.standup.daily_report
```

## Cron 설정 (매일 11:10)

```cron
10 11 * * * cd /home/user/X-- && /usr/bin/env python -m app.standup.daily_report >> /var/log/standup.log 2>&1
```

주의: cron은 서버의 로컬 타임존을 사용합니다. 서버가 KST가 아니라면 시각을
조정하거나 `CRON_TZ=Asia/Seoul`을 설정하세요.

```cron
CRON_TZ=Asia/Seoul
10 11 * * * cd /home/user/X-- && /usr/bin/env python -m app.standup.daily_report >> /var/log/standup.log 2>&1
```

## Railway 크론 배포 (Railway cron deploy)

이 저장소의 웹 앱은 Railway에 배포됩니다. 업무일지 봇은 **별도의 Railway 서비스**
(스케줄/크론 서비스)로 추가하세요. 크론 서비스 전용 설정은 저장소 루트의
[`railway.cron.json`](../../railway.cron.json)에 들어 있습니다.

1. 같은 Railway 프로젝트 안에서 **동일한 GitHub 저장소/브랜치**로 **새 서비스**를
   생성합니다.
2. 새 서비스의 **Settings → config-as-code** (Railway Config File 경로)에서 설정
   파일 경로를 `railway.cron.json`으로 지정합니다. 이렇게 하면 웹 서비스용
   `railway.json`이 아니라 크론 설정을 사용합니다.
3. config-as-code 파일 경로를 지정할 수 없는 경우, 서비스 **Settings**에서 직접
   설정합니다.
   - **Start Command**: `python -m app.standup.daily_report`
   - **Cron Schedule**: `10 2 * * *`
   - **Restart Policy**: `Never`
4. 새 크론 서비스의 **Variables** 탭에서 필요한 환경 변수를 설정합니다.
   - 필수: `SLACK_BOT_TOKEN`, `ANTHROPIC_API_KEY`
   - 선택: `TARGET_CHANNEL`, `TIMEZONE=Asia/Seoul`, `REPORT_PERIOD`,
     `ANTHROPIC_MODEL`, `SLACK_AUTO_JOIN`

### 타임존 주의 (Timezone)

Railway의 Cron Schedule은 **UTC** 기준입니다. `10 2 * * *` = **02:10 UTC =
11:10 Asia/Seoul**. KST로 계산하고 싶다면 앱의 `TIMEZONE=Asia/Seoul`을 유지하세요.
이 값은 "오늘" 메시지 구간(제목/기간)을 계산하며, **크론 트리거 시각과는 무관하게**
독립적으로 동작합니다.

### 실행 동작 (Run behavior)

크론 서비스는 한 번 실행된 뒤 종료해야 하므로 Restart Policy를 `Never`로 둡니다.
Railway가 스케줄에 맞춰 서비스를 다시 트리거하며, 배포 로그는 실행마다 남습니다.

11:10에 `REPORT_PERIOD=today`(기본)로 실행하면 **00:00 → 11:10** 구간만 요약합니다.
전날 하루 전체를 요약하려면 `REPORT_PERIOD=yesterday`로 설정하세요.

기존 `railway.json` / `Procfile`은 웹 서비스를 실행하므로 **수정하지 마세요.**

## 비용 (Cost)

`ANTHROPIC_MODEL`의 기본값은 `claude-opus-5` 입니다. 비용을 줄이려면
`claude-sonnet-5` 또는 `claude-haiku-4-5`로 설정하세요. 요약 호출은
`output_config={"effort": "low"}`를 사용해 비용을 낮춥니다.

## 리포트 기간 동작 (Report period behavior)

11:10에 `REPORT_PERIOD=today`(기본)로 실행하면 **00:00 → 11:10** 구간을 요약합니다.
전날 하루 전체를 요약하려면 `REPORT_PERIOD=yesterday`로 설정하세요.
`last24h`는 실행 시점 기준 최근 24시간을 커버합니다.

## 테스트

```bash
cd /home/user/X-- && python -m pytest tests/test_standup.py -q
# 또는 pytest 없이:
python tests/test_standup.py
```
