# SOYOS

동아커렌씨가 만드는 무료·오픈소스 경량 운영체제. 이 저장소는 데비안 13 기반 x86_64 설치 이미지(ISO) 구성이다. 2026-12-11 가상 PC(QEMU)에서 BIOS·UEFI 부팅·설치를 확인했고, 실제 노트북은 아직이다.

## 명세 문서
- 방향: `VISION.md`. 남은 일·뺀 것: `ROADMAP.md`. 정한 것과 이유: `README.md` "결정과 이유".

## 빌드·테스트·실행
- 내 PC에서 빌드하지 않는다. GitHub Actions의 **ISO 빌드** 워크플로를 수동 실행하면 시험판, `v`로 시작하는 태그를 올리면 정식 릴리스(`.github/workflows/build-iso.yml` → `build/build-iso.sh`, 데비안 13 컨테이너).
- 빌드 끝에 QEMU 부팅 시험(`build/boot-test.py`, BIOS·UEFI × USB·CD)과 ISO 안 상시 가동 도우미 시험(`build/guest-tests/always-on`), 가짜 윈도7 디스크를 붙인 윈도 함께 쓰기 시험(`build/guest-tests/dual-boot`)이 돌고, 실패하면 Releases에 올리지 않는다.
- 실패 시: Actions 실행 화면의 Artifacts → build-log(빌드), boot-test(부팅 시험 화면).
- 테스트: 작업할 때 Claude Code가 정하고 기록(첫 빌드 확인 목록은 `ROADMAP.md`).

## 지켜야 할 규칙
- 덜어낸다. 덜어내는 것은 내용이지 자리가 아니다(윈도 10 배치·단축키 유지).
- 디자인: 평평함(둥근 모서리·그림자·그라데이션 없음), 강조색 `#FF8080`, 흰색 바탕, 강조색 위 글씨 `#222222`.
- ISO 하나가 옛 BIOS·UEFI 모두 지원. 데비안 공식 live ISO 방식을 따른다(README.md "결정과 이유" → 부팅). grub-pc와 grub-efi-amd64는 서로 다른 `*.list.binary`에 둔다.
- 비자유는 펌웨어(`non-free-firmware`)만. `non-free`·`contrib` 프로그램은 쓰지 않는다.
- 재배포 권한이 없는 앱(Claude 데스크톱·마인크래프트)은 ISO에 넣지 않고 앱 설치 도우미로 공식 배포처에서 받는다.
- 문서에 적힌 것 밖은 채우지 않는다(VISION.md).

## 미정
- 라이선스 종류.
- "이제 ○○ 지원" 소식을 어디에 어떻게 쌓을지.
- 지원할 언어의 순서.

## 공통 규칙

이 저장소의 규칙이 공통 규칙과 다르면 저장소 규칙을 따른다.

### Git
- 새 프로젝트를 만들면 바로 Git 저장소로 만들고, `jinsu0947-hub`에 비공개(private)로 올린다.
- 폴더를 복사해서 사본을 만들지 않는다. 되돌릴 일은 Git 기록으로 한다.
- 작업 단위가 끝날 때마다 커밋하고 푸시한다.
- 작업을 시작하기 전에 git pull로 GitHub 최신본을 받는다.
- main이 아닌 브랜치(예: claude/로 시작하는 것)가 GitHub에 있으면 작업 전에 알려준다.

### 확인이 필요한 작업
- 파일 삭제와 Git 기록 되돌리기는 하기 전에 나에게 묻는다.

### 설계 결정
- 새로 정해진 설계 결정은 그 프로젝트의 CLAUDE.md나 docs에 적는다.
- 방향·기능·범위 결정은 내가 한다. 기술적 판단은 스스로 내리고 그 이유를 기록한다.

### 보고
- 보고는 한국어로, 짧게 한다.
