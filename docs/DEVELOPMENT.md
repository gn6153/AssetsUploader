# AssetsUploader 개발과 Windows 배포

## 개발 실행

Windows Python 3.14.10과 Tkinter를 기준으로 확인했다. 개발 실행은 `AssetsUploader.bat` 또는 `python -B -m assetsuploader`를 사용한다. 자동 시험은 `python -B -m unittest discover -s tests -v`로 실행한다. 격리한 로컬 원본으로 시험하며 실제 공유에 쓰지 않는다.

## EXE와 ZIP 빌드

1. Windows에서 Tkinter가 포함된 64비트 Python을 사용한다.
2. 빌드 환경에 PyInstaller가 없다면 `python -m pip install -r tools/requirements-build.txt`로 설치한다.
3. 프로젝트 루트에서 `python -B tools/build_windows.py`를 실행한다.

배치 파일과 EXE는 같은 앱 진입점을 호출한다. 빌드 스크립트는 EXE와 Tcl/Tk를 묶고, ZIP을 별도 폴더에 풀어 EXE의 SHA-256과 `--check` 결과를 확인한 뒤 `dist`에 결과물을 반영한다. 결과물은 `dist` 안에 새 파일로 기록하고 최종 이름으로 교체해 대상 폴더의 권한을 상속시킨다. `--check`는 임시 설정 폴더에서 Windows 앱 화면을 초기화한다.

배포 후에는 `dist`의 EXE와 ZIP에 폴더 권한이 상속됐는지 확인한다. 빌드 계정의 임시 폴더에서 실행하는 검사와 함께, Windows 탐색기와 같은 실행 방식으로 `dist`의 EXE가 열리는지도 확인한다.

일반 실행에서 작업 루트 설정을 열고 폴더 선택으로 격리한 원본을 지정한 뒤 `프로젝트 불러오기`를 확인한다. `--check`의 정상 종료는 이 사용자 조작 시험을 대신하지 않는다.

전송 시험에서는 원본과 목적지를 별도 임시 폴더에 만든다. 운영 배포 전에는 격리된 SMB 공유에서 매핑 경로와 UNC가 같은 위치를 가리키는 경우, 교체 권한과 공간 할당량, 연결 단절과 복구를 점검한다.

```text
dist/
├─ AssetsUploader/
│  ├─ AssetsUploader.exe
│  ├─ AssetsUploader.exe.sha256
│  └─ 설치안내.txt
├─ AssetsUploader.zip
└─ AssetsUploader.zip.sha256
```

배포 ZIP에는 위 `AssetsUploader` 폴더가 들어간다. 작업자에게는 ZIP을 전달한다. 실제 빌드 검증과 환경은 [시험 기록](TEST_GUIDE.md#미리보기-시험-기록)을 참조한다.

빌드는 `assetsuploader/assets/AssetsUploader.ico`를 EXE 아이콘과 실행 시 창 아이콘 데이터로 포함한다. 원본 이미지는 `design/icon`에 있다. 화면 시안은 `design/시안`에 두며 Git에서 제외한다.

## 사내용 빌드

작업자에게 프로필 파일을 따로 전달하지 않으려면 `python -B tools/build_windows.py --internal-profile layout.local.json`으로 사내용 ZIP을 만든다. 프로필은 EXE 안이 아니라 EXE 옆에 `layout.local.json`으로 들어가고, 결과는 공개용과 같은 `dist`에 기록하므로 마지막에 만든 쪽이 남는다. 빌드 마지막 줄이 `INTERNAL`인지 `PUBLIC`인지 알려 준다. 프로필 형식을 먼저 검증하고, 압축을 푼 EXE의 `--check`가 `profile: local`을 출력해야 빌드가 끝난다. 옵션 없이 빌드하는 공개용은 `profile: demo`여야 하며 프로필이 섞이면 빌드가 실패한다. `dist`는 Git에서 제외한다. 공개용 EXE나 ZIP을 올리기 전에는 옵션 없이 다시 빌드해 `PUBLIC`임을 확인한다. 사내용 ZIP은 회사 폴더 규칙을 포함하므로 공개하지 않고 사내 채널로만 전달한다.

## 로컬 폴더 프로필

공개 예시는 [레이아웃 예시](../layout.example.json)에 있다. `layout.local.json`은 소스 실행 시 저장소 루트에, 배포 ZIP을 풀어 실행할 때는 EXE 옆에 둔다. 개발 저장소의 `dist/AssetsUploader/`에서 EXE를 직접 실행하면 저장소 루트의 로컬 프로필도 읽을 수 있다. 여러 설치에서 공통으로 사용하려면 사용자별 앱 설정 폴더에 둔다. `--layout <파일>`로 실행할 때는 해당 파일이 우선한다. 공개용 빌드는 로컬 프로필을 ZIP 또는 EXE에 넣지 않는다.

## 커밋과 푸시 전 점검

`.gitignore`는 `dist`, `build`, 사용자 설정, 로컬 폴더 프로필, 화면 캡처, 로그, 인증 자료를 제외한다. 공개용 시안은 데모 데이터만 포함한 HTML이다. 실제 프로젝트에서 캡처한 화면이나 이전 소스로 빌드한 EXE는 공개 자료로 올리기 전에 점검한다.

`tests/test_*.py`는 공개 데모 데이터를 임시 폴더에서 생성하는 자동 테스트 코드다. 수동 시험용 스크립트와 데이터 복제본, 결과는 각각 무시 대상인 `tests/manual/`, `tests/fixtures/local/`, `tests/output/` 또는 저장소 외부에 둔다. 업무 어셋, 전송 임시 파일, 네트워크 캡처와 메모리 덤프도 제외한다.

저장소가 만들어지면 아래 설정과 검사를 사용한다. `public-check.local.txt`에 추가로 확인할 회사 식별자나 폴더 경로를 한 줄씩 적을 수 있다. 이 파일의 내용도 로컬에 둔다.

```powershell
git config core.hooksPath .githooks
python -B tools/check_public_files.py
git diff --cached --stat
python -B tools/check_public_files.py --staged
python -B tools/check_public_files.py --history
```

훅은 커밋할 때 인덱스를, 푸시할 때 로컬 참조에서 도달할 수 있는 이력을 검사한다. 검사에서 실제 회사 식별자를 찾으면 파일 위치와 유형만 표시한다. 자동 검사로 찾지 못하는 식별자나 바이너리 내부는 사람이 검토한다. 첫 커밋에 훅을 넣을 때는 `git add --chmod=+x .githooks/pre-commit .githooks/pre-push`로 실행 속성을 지정한다.

바이너리 파일은 자동 검사로 내용을 판단할 수 없어 기본으로 막는다. 파일과 메타데이터에 회사·개인 정보가 없는지 사람이 확인한 뒤 `tools/reviewed-binaries.txt`에 SHA-256과 경로를 한 줄 추가하면 같은 내용의 파일만 통과한다. 내용이 바뀌면 다시 막힌다.

이미 추적되거나 커밋된 파일은 `.gitignore`만으로 사라지지 않는다. 민감정보가 이력에서 확인되면 푸시나 공개 전환을 멈추고 어떤 브랜치·태그에 남았는지 확인한 다음 필요한 정리 범위를 결정한다.

공개 가능 여부가 불확실하면 커밋이나 푸시 전에 멈춘다. 해당 파일의 저장소 상대 경로와 확인이 필요한 이유를 사용자에게 알려 확인받는다. 민감한 값 자체는 보고에 포함하지 않는다.

## 라이선스
파이썬 표준 라이브러리와 Tkinter만 사용하며, 각 구성 요소의 라이선스가 적용된다. 사내용 ZIP 빌드에는 로컬 보관 `THIRD_PARTY_NOTICES.txt`와 `licenses/`가 필요하다(저장소 미포함). 사내용 빌드(`--internal-profile`)는 공개하지 않는다.
