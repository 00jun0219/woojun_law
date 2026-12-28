# 칼럼 예약 대기열 (column-queue)

변호사가 본문 전체를 보고 확인한 원고만 여기에 둔다. 사이트로 배포되는 브랜치가 아니다.
**이 저장소는 공개라서 여기 넣은 글은 GitHub에서 누구나 볼 수 있다. 확인 전 원고는 어느 브랜치에도 넣지 않는다.**

도구는 main의 `tools/column-schedule.py`, 실행은 `.github/workflows/publish-scheduled-columns.yml`(하루 세 번, 09:07 · 12:37 · 17:37 KST).

## 원고를 예약하는 순서

1. 저장소 밖 폴더에 `<slug>/meta.json`과 `<slug>/body.html`을 쓴다. 변호사가 직접 쓴 글이면 문장은 그대로 두고 형식만 맞춘다.
2. `python3 tools/column-schedule.py show <원고폴더>`로 나온 글 **전체**와 날짜, 광고 표현 점검 결과를 변호사에게 보여 준다. 요약이나 제목만 보여 주면 안 된다.
3. 변호사 본인의 메시지로 확인을 받은 뒤에만 `approve <원고폴더> --queue <이 브랜치 폴더> --code <2에서 나온 확인번호>`. 광고 표현이 걸렸으면 고치거나, 변호사가 그대로 두기로 한 표현만 `--ad-ok`로 적는다.
4. 이 브랜치에 커밋하고 민다. main은 건드리지 않는다.

`status --queue <이 브랜치 폴더>`로 언제든 목록을 볼 수 있다.

## 지켜지는 규칙

- 확인 기록이 없거나, 확인한 뒤 글자나 날짜가 하나라도 바뀐 원고는 올라가지 않는다. 고치면 2번부터 다시 한다.
- 예정일이 된 글을 오래된 것부터 하루 한 편 올린다. 표시되는 날짜는 실제로 올린 날이다.
- 예정일에서 14일 넘게 밀리면 올리지 않는다. 내용을 다시 보고 날짜를 새로 정해 확인받는다.
- 올라간 글은 main의 `tools/published-columns.log`에 남고, 사이트에서 내려도 다시 올라가지 않는다.

## 켜기, 끄기, 빼기

- 켜기와 끄기: `settings.json`의 `enabled`를 `true` 또는 `false`로 바꿔 민다. 켜는 것은 변호사가 켜라고 한 뒤에만 한다.
- 급히 멈추기: GitHub의 Actions > publish-scheduled-columns > Disable workflow.
- 한 편만 빼기: 그 폴더를 지운다.
- 60일 동안 저장소에 아무 활동이 없으면 GitHub가 예약 실행을 스스로 끈다. 같은 화면에서 다시 켠다.

## meta.json

`date title crumb section desc og tw keywords hub home llms disc cta_h cta_p faq related` 를 모두 적는다.
`section`은 형사, 민사, 부동산, 가사·상속, 엔터테인먼트·IP 중 하나. `faq`는 `[["질문", "답"]]`, `related`는 `[["/column/slug/", "글 이름"]]`.
본문은 h2, p, ul, ol, li, blockquote, strong, br, a만 쓴다. 글의 원칙은 main의 `tools/COLUMN-SPEC.md`를 따른다.
