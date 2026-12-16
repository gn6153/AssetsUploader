# AssetsUploader · 개발 작업 지침

설계 초안 v0.1 · 2026-12-14

## 작업 시작 전

docs/PROJECT_PLAN.md에서 범위를 확인하고 docs/REQUIREMENTS.md에서 변경 대상 ID를 찾는다. 관련 규칙 문서와 SECURITY.md를 함께 읽는다. 아키텍처의 기술 선택은 제안이며 구현 완료를 뜻하지 않는다.

내부 작업 드라이브에서 프로젝트별 UNC 공유 폴더로 선별 복사한다. 역방향 전송과 삭제 동기화는 제공하지 않는다.

## 변경과 검증

파일 선별과 저장 경로를 변경할 때 TRANSFER_RULES.md를 기준으로 삼는다. 목적지 교체 직전에 원본 보호 검사를 생략하지 않는다.

- 원본 읽기와 쓰기 경로를 분리한다. 테스트는 별도 임시 데이터와 복제본에서 수행한다. 실서버나 실제 편집 프로젝트에서 자동 시험하지 않는다.
- 동작을 변경할 때 해당 요구사항, 규칙, 화면 동작과 TEST_GUIDE.md의 같은 ID 사례를 함께 갱신한다. 기존 ID는 다른 용도로 재사용하지 않는다.
- 변경 결과에 수정 파일, 실행한 시험과 결과, 실환경 미확인 사항을 기록한다. 배포 시 DEVELOPMENT.md, USER_GUIDE.md, CHANGELOG.md에 실제 실행·설치·변경 내역을 반영한다.

## 저장소 공개 준비

- 주소, 계정, 회사·프로젝트 식별자, 실제 폴더 규칙, 업무 파일과 실환경 화면을 Git에 기록하지 않는다. 공개 문서와 테스트에는 데모 프로필의 예시만 사용한다.
- 내부 규칙은 `layout.local.json`에 두고 배포물, 설정, 로그, 화면 캡처와 함께 Git에서 제외한다. 공개용 EXE나 ZIP은 정리한 소스를 다시 빌드하고 공개 전에 별도로 검증한다.
- 커밋 전에는 스테이징된 내용을, 푸시 전에는 저장소의 전체 이력을 점검한다. 공개해도 되는지 불확실한 파일이나 이력이 있으면 커밋·푸시를 멈추고, 파일과 우려 사항을 사용자에게 먼저 설명한 뒤 확인을 받는다. 실제 원격 작업은 사용자가 요청할 때 한다. [공개 전 점검 절차](docs/DEVELOPMENT.md#커밋과-푸시-전-점검)
- 저장소 안의 파일과 문서는 상대 경로로 연결한다. 작업 폴더나 공유 주소의 예시는 공개 데모의 이름과 경로만 사용한다.

## 문서 안내

- [내려받은 기획서](docs/PROJECT_PLAN.md)
- [REQUIREMENTS](docs/REQUIREMENTS.md)
- [TRANSFER_RULES](docs/TRANSFER_RULES.md)
- [UI_UX](docs/UI_UX.md)
- [ARCHITECTURE](docs/ARCHITECTURE.md)
- [SECURITY](docs/SECURITY.md)
- [TEST_GUIDE](docs/TEST_GUIDE.md)
