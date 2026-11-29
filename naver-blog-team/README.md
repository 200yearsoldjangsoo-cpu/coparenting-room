# 리얼맘픽 블로그 팀 (naver-blog-team)

네이버 육아 블로그 '리얼맘픽(real_mompick)'을 살리고 키우기 위한 **Claude 에이전트 팀 + 파이썬 도구(blogkit)**.

- 노출 중단 원인 진단: `DIAGNOSIS.md` (블로그 데이터가 들어 있어 커밋 제외, 로컬 전용)
- 팀 운영 규칙: [CLAUDE.md](CLAUDE.md)

## 1. 팀 구성

| 역할 | 에이전트 | 하는 일 | 쓰는 도구 |
|---|---|---|---|
| 총괄 PD | blog-director | 요청 접수, 순서 지휘, 최종 보고 | 팀 전체 |
| 진단 분석가 | blog-doctor | 내 블로그·링크 준 블로그 분석, 비교, 개선점 | Uplika 진단·노출 점검, `blogkit analyze` |
| 키워드 전략가 | keyword-strategist | 키워드·상위 글 분석, 제목 후보, 매주 검색 정책 학습 | Uplika 키워드, `blogkit top/rank` |
| 사진 편집자 | photo-editor | 수십 장 분류·중복 제거·GPS 제거·캡션·배치 | `blogkit photos` + 사진 직접 보기 |
| 말투 작가 | voice-writer | 내 말투·가치관으로 원고 작성 | `data/voice_profile.json` |
| 서식 편집자 | format-designer | 서식·표·내부 링크·브랜드커넥트·샵 블록 | `blogkit compose`, Uplika 미리보기 |
| 검수관 | qa-gatekeeper | 노출 위험·AI 말투·중복·표기 누락 차단 | `blogkit lint` |
| 발행 매니저 | publisher | 일정 지켜 임시저장 발행, 1·7·30일 노출 추적 | `blogkit schedule`, Uplika 발행 |
| 프로필·샵 매니저 | profile-shop-manager | 블로그명·소개글·사진·카테고리, 크리에이터샵 모음 | 문구·이미지 제작, 설정 안내 |

## 2. 사용법(Claude Code)

이 폴더(`naver-blog-team`)를 열고 이렇게 말하면 된다.

| 하고 싶은 것 | 이렇게 말하기 |
|---|---|
| 새 글 | `새 글: 울산 키즈카페 ○○, 사진: ~/Desktop/1201키즈카페, 메모: 2시간 놀고 2만원, 주차 불편` |
| 다른 블로그와 비교 | `이 블로그랑 비교해줘 https://blog.naver.com/○○○` |
| 내 블로그 점검 | `내 블로그 진단해줘` |
| 프로필 점검 | `프로필 점검해줘` (+ 블로그 첫 화면 캡처 첨부) |
| 소개글·사진 교체 | `소개글 이걸로 바꿀래: …` / `프로필 사진 이걸로` (사진 첨부) |
| 주간 리포트 | `이번 주 블로그 리포트` |

## 3. 내 PC 설치(분석·사진 도구)

```bash
pip install -r requirements.txt
# 네이버 검색 오픈API (developers.naver.com → 애플리케이션 등록 → 검색)
export NAVER_CLIENT_ID=...
export NAVER_CLIENT_SECRET=...
```

| 명령 | 설명 |
|---|---|
| `python -m blogkit fetch real_mompick` | 내 블로그 최근 30개 글 본문까지 수집 |
| `python -m blogkit analyze real_mompick --vs 다른블로그ID` | 진단·비교 보고서(reports/) |
| `python -m blogkit top "아기 수면조끼"` | 키워드 상위 글 |
| `python -m blogkit rank "아기 수면조끼" real_mompick` | 내 글 순위 |
| `python -m blogkit voice 내가쓴글/*.txt` | 말투 프로필 생성 |
| `python -m blogkit photos 사진폴더 --out work/글이름` | 사진 분류·중복 제거·GPS 제거 |
| `python -m blogkit compose draft.json post.md` | 원고 → 블로그 서식 |
| `python -m blogkit lint post.md` | 발행 전 검수(차단 시 종료 코드 1) |
| `python -m blogkit schedule 14` | 몰아 발행 없는 14건 일정 |
| `python tests/test_blogkit.py` | 오프라인 테스트 |

클라우드(Claude Code 웹) 환경에서는 네이버 접속이 막혀 있어 fetch·top·rank는 내 PC에서 실행한다. 진단·노출 점검은 Uplika 확장(내 크롬)을 통해 어디서든 된다.

## 4. 처음 한 번 할 일

1. **말투 학습 재료**: 업리카 자동발행 전(8~10월)에 **직접 쓴 글** 5~10개를 `data/my_posts/`에 텍스트로 저장 → `python -m blogkit voice data/my_posts/*.txt`. 그 뒤 `data/voice_profile.json`의 `values`(가치관)와 `never_use`(안 쓰는 말)를 직접 채운다.
2. **크리에이터샵**: 개설 후 `data/shop.example.json`을 `data/shop.json`으로 복사하고 url 입력.
3. **브랜드커넥트**: 상품 링크는 브랜드커넥트에서 발급받은 링크만 원고에 넣는다.

## 5. 할 수 없는 것(정직하게)

| 요청 | 가능 여부 | 대신 하는 것 |
|---|---|---|
| 블로그명·소개글·프로필 사진 자동 변경 | 불가(네이버 설정 API 없음, Uplika에도 기능 없음). 로그인 자동화는 계정 보호 위험 | 완성 문구·규격 맞춘 이미지 + 붙여넣을 위치 안내 |
| 크리에이터샵 대신 개설 | 불가(본인 인증·정산 정보) | 모음 구성안·상품 설명·글 연결 자동화 |
| 노출 보장 | 불가(네이버는 노출을 보장하지 않음) | 위험 요소 차단 + 노출 추적으로 원인 좁히기 |
| 완전 자동 발행 | 기술적으로 가능하나 비권장 | 업리카 임시저장 + 본인 클릭 |
