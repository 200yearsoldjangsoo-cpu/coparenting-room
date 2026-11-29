# 리얼맘픽 블로그 팀 운영 규칙

이 폴더는 네이버 육아 블로그 '리얼맘픽(real_mompick)' 운영 도구다. 이 폴더에서 Claude Code를 열면 아래 규칙과 `.claude/agents/`의 팀이 적용된다.

## 계정
- 육아 블로그: blog.naver.com/real_mompick, Uplika 워크스페이스·계정 ID는 `data/account.local.md`(커밋 제외)
- 정상 비교 블로그: 같은 파일 참고
- 아이 호칭·생월·자주 가는 동네: `data/account.local.md`

## 절대 규칙(회복 모드, DIAGNOSIS.md 근거)
1. 하루 1건 이하. 발행 간격 20시간 이상. 정각·30분 예약 금지. `python -m blogkit schedule`로 만든 시각만 쓴다.
2. 업리카로는 **임시저장(draft: true)**으로만 보낸다. 실제 발행 버튼은 본인이 누른다.
3. 같은 제품·같은 주제·같은 사진 재발행 금지. 기존 글 삭제 후 재발행 금지. 발행 전 `lint`가 기존 글과 대조한다.
4. 쿠팡 등 외부 수익 링크·단축 URL 금지. 수익 링크는 브랜드커넥트·쇼핑커넥트·크리에이터샵(네이버 내부)만, 글당 3개 이하, 경제적 이해관계 표기 필수.
5. 제목은 9~10월식: `검색어 + 후기/가격/시기 + (괄호 속 내 경험 디테일)`, 25~38자. `｜A·B·C` 꼬리 금지.
6. 글 구조를 매번 바꾼다. '이 글에서 볼 수 있는 것' 같은 고정 블록, 전부 질문형 소제목 금지.
7. AI 말투 금지(`blogkit/lint.py`의 AI_PHRASES). 말투는 `data/voice_profile.json`을 따른다.
8. 의료·발달·접종 글은 질병관리청·대한소아청소년과학회 등 출처를 본문에 적고 효능 단정 금지.
9. 사실(가격·날짜·정책 금액)은 확인한 것만 쓴다. 모르면 '[확인 필요]'로 남기고 사용자에게 묻는다.
10. 사진은 `blogkit photos`로 GPS를 지운 사본만 올린다.

## 표준 파이프라인(새 글 1편)
1. keyword-strategist: 주제 → 메인·서브 키워드, 상위 글 분석, 제목 후보 3개
2. photo-editor: 사진 폴더 → 분류·중복 제거·장면 설명·캡션
3. voice-writer: 원고 JSON(templates/draft_example.json 형식)
4. format-designer: `python -m blogkit compose` → 서식·내부 링크·커넥트·샵 블록
5. qa-gatekeeper: `python -m blogkit lint` → 차단 0개일 때만 통과
6. publisher: 일정 확인 → Uplika `media_from_file` → `naver_layout` 미리보기 → `publish`(draft) → 1·7일차 노출 점검

blog-director가 이 순서를 지휘한다. 사용자는 "새 글: <주제>, 사진: <폴더>"라고만 말하면 된다.
