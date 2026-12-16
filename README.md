# AssetsUploader

Windows 공유 폴더로 제작 어셋을 보내는 데스크톱 앱입니다. 어셋 선택, 누락 검사, 파일별 목적지 미리보기, 업로드 전 비교, 검증 후 복사와 세션 내 재시도를 제공합니다.

- [공개 데모 시안](docs/AssetsUploader-mockup.html)
- [사용 방법](docs/USER_GUIDE.md)과 [EXE 빌드](docs/DEVELOPMENT.md)

## 개발 실행

Tkinter가 포함된 Windows Python에서 `AssetsUploader.bat`을 실행합니다. 기본 폴더 구성은 [데모 프로필](layout.example.json)과 같습니다. 실제 프로젝트에는 별도의 로컬 프로필을 사용합니다.

```text
DemoProject/asset-library/characters/Rabbit/
├─ models/rigs/rabbit_v003.scene
├─ preview/proxies/preview.png
└─ references/images/reference.png
```

자동 시험은 `python -B -m unittest discover -s tests -v`로 실행합니다. 공개 저장소에 올릴 파일과 Git 이력은 [공개 전 점검](docs/DEVELOPMENT.md#커밋과-푸시-전-점검)을 따릅니다.
