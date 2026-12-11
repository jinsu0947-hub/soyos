# SOYOS

동아커렌씨(DongAh Currency)가 만드는 무료·오픈소스 경량 운영체제. 방향은 [VISION.md](VISION.md)에,
이번에 만들지 않은 것과 남은 일은 [ROADMAP.md](ROADMAP.md)에 있다.

이 저장소는 **첫 설치 이미지(ISO) 구성**이다. 데비안 13을 바탕으로 하고, x86_64(일반 PC·노트북)용이다.
ISO는 GitHub 서버가 만들어 Releases에 올린다. **내 PC에서 리눅스 명령을 칠 일은 없다.**

> 상태: 2026-12-11, 이 구성 그대로 만든 ISO를 가상 PC(QEMU)에서 옛 BIOS·UEFI 양쪽으로 켜서 체험 모드 바탕 화면,
> Calamares 설치, 설치 뒤 USB 없이 재부팅해 로그인 화면까지 확인했다. 실제 노트북에서는 아직 켜 보지 않았다.
> 남은 확인 목록은 ROADMAP.md에 있다.

---

## ISO 받아서 USB 굽고 설치하는 법

처음 해 보는 사람 기준이다. 윈도 PC 한 대, **8GB 이상 USB 메모리** 하나, 설치할 노트북이 필요하다.

> ⚠️ USB 메모리 안의 파일은 **모두 지워진다.** 설치할 노트북의 저장장치도 "디스크 지우기"를 고르면
> **모두 지워진다.** 프리도스 노트북은 원래 비어 있으니 걱정할 것이 없지만, 다른 컴퓨터라면 먼저 백업하자.

### 1. ISO 받기

1. 이 저장소의 GitHub 페이지 오른쪽 **Releases**를 누른다.
2. 맨 위 릴리스에서 `soyos-…-amd64.iso`와 `SHA256SUMS` 두 파일을 받는다. ISO는 1~2GB다.
3. (권장) 파일이 제대로 받아졌는지 확인한다. 윈도 시작 메뉴에서 **PowerShell**을 열고:
   ```
   Get-FileHash "$env:USERPROFILE\Downloads\soyos-…-amd64.iso"
   ```
   (`…` 부분은 받은 파일 이름 그대로.) 나온 긴 글자(Hash)가 `SHA256SUMS`를 메모장으로 열었을 때의
   글자와 같으면 된다. 다르면 다시 받는다.

### 2. USB에 굽기 (Rufus)

1. **Rufus** 공식 사이트 <https://rufus.ie> 에서 Rufus를 받아 실행한다(설치 필요 없음).
2. **장치**: USB 메모리를 고른다. 다른 USB·외장 디스크는 미리 뽑아 두면 헷갈리지 않는다.
3. **부트 선택** 옆 **선택** → 받은 ISO 파일.
4. 나머지는 그대로 두고 **시작**.
5. "ISOHybrid 이미지가 감지되었습니다" 창이 뜨면 **DD 이미지 모드로 쓰기**를 고르고 확인.
6. "모든 데이터가 지워집니다"에 확인. 끝나면(상태 막대에 "준비") USB를 뽑는다.

### 3. USB로 켜기

1. 노트북을 끈 상태에서 USB를 꽂는다.
2. 전원을 켜자마자 **부팅 메뉴 키**를 여러 번 누른다. 제조사마다 다르다.
   흔히 **F12, F10, F9, F11, Esc** 중 하나다. 모르겠으면 "노트북 모델명 + 부팅 메뉴 키"로 찾는다.
3. 목록에서 USB 이름(또는 `UEFI: …USB…`)을 고른다. 옛 BIOS 컴퓨터와 UEFI 컴퓨터 모두 같은 USB로 된다.
4. 부팅 메뉴가 나오면 첫 줄 **Live system (amd64)** 에서 엔터. (기다려도 저절로 시작하지 않는다.
   메뉴 화면의 로고·글자는 아직 데비안 것이다.)
5. 잠시 뒤 SOYOS 바탕 화면이 나온다. 이것은 **체험 모드**다. 여기서 해 보는 것은 끄면 사라진다.

> 부팅 메뉴에 USB가 안 보이면: 바이오스 설정(흔히 F2 또는 Del)에서 "Boot" 항목의 USB 부팅을 켠다.
> 프리도스 노트북은 대부분 손댈 필요가 없다.

### 4. 설치하기

1. 바탕 화면의 **SOYOS 설치하기**를 두 번 누른다. (설치기 안의 로고는 아직 데비안 것이다.)
2. 순서대로:
   - **환영** — 언어는 한국어로 되어 있다. 다음.
   - **위치** — 아시아/서울로 되어 있다. 다음.
   - **키보드** — 한국어 그대로. 다음.
   - **파티션** — 이 노트북에 SOYOS만 쓸 거면 **디스크 지우기**. 다음.
   - **사용자** — 이름, 컴퓨터 이름, 비밀번호. **비밀번호는 꼭 기억하자.** 프로그램을 설치할 때 묻는다.
   - **상시 가동** — "이 컴퓨터를 집 서버처럼 항상 켜 두고 쓰시나요?" 보통은 **아니요**(기본값) 그대로 다음.
     **예**를 고르면 뚜껑을 닫아도 꺼지지 않고 절전하지 않게 설치된다. 나중에 시작 메뉴 → **상시 가동 도우미**에서 바꿀 수 있다.
   - **요약** — 확인하고 **설치**.
3. 10~30분 걸린다. 끝나면 **지금 다시 시작**에 체크하고 완료.
4. 화면이 꺼지면 USB를 뽑는다. 켜지면 방금 만든 이름·비밀번호로 로그인.

### 5. 처음 로그인하면

**앱 설치 도우미**가 한 번 뜬다. 인터넷(와이파이는 오른쪽 아래 네트워크 아이콘)을 연결한 뒤 버튼을 누른다.

- **Claude 데스크톱** (Claude Code 포함) — Anthropic 공식 저장소에서 설치. 리눅스판은 아직 베타.
- **마인크래프트 런처** — Mojang 공식 배포처에서 설치.

비밀번호를 물으면 설치 때 정한 비밀번호를 넣는다. 나중에는 **시작 메뉴 → 앱 설치 도우미**에서 다시 열 수 있다.

설치 때 상시 가동에 **예**를 골랐다면 **상시 가동 도우미**도 한 번 뜬다. 점검표가 모두 ✔인지 보고,
밖에서 이 컴퓨터에 접속하려면 **Tailscale → 설치 → 로그인**을 누른다.

### 알아 두면 좋은 것

| 하고 싶은 것 | 방법 |
| --- | --- |
| 한글 ↔ 영문 | **한/영** 키 (또는 오른쪽 Alt, Ctrl+Space) |
| 시작 메뉴 | 윈도 키, 또는 왼쪽 아래 버튼 |
| 파일 탐색기 | 윈도+E |
| 바탕 화면 보기 | 윈도+D, 또는 작업 표시줄 오른쪽 끝 |
| 잠금 | 윈도+L |
| 실행 | 윈도+R |
| 작업 관리자 | Ctrl+Shift+Esc |
| 창을 왼쪽/오른쪽 절반으로 | 윈도+← / 윈도+→ |
| 화면 캡처 | PrtSc |

보안 업데이트는 자동으로 설치된다(다시 시작은 직접). 방화벽이 켜져 있어 밖에서 들어오는 연결은 막힌다
(Tailscale로 들어오는 연결은 허용). 바꾸려면 시작 메뉴 → **상시 가동 도우미**.

---

## ISO를 새로 만드는 법 (GitHub에서)

### 처음 한 번: 저장소 올리기

1. <https://github.com/new> 에서 새 저장소를 만든다(예: `soyos`). README 추가 같은 체크는 모두 끈다.
   공개(Public) 저장소면 빌드 시간이 무료로 무제한이다. 비공개는 매달 무료 시간이 정해져 있다.
2. 이 폴더에서 (윈도 Git으로):
   ```
   git add .
   git commit -m "첫 ISO 구성"
   git remote add origin https://github.com/<내 계정>/soyos.git
   git push -u origin master
   ```

### 빌드할 때마다

- **시험판:** 저장소 → **Actions** → 왼쪽 **ISO 빌드** → **Run workflow**. 40~90분쯤 뒤
  Releases에 `build-날짜-번호` 시험판(Pre-release)으로 올라간다.
- **정식판:** `v0.1.0`처럼 v로 시작하는 태그를 올리면 정식 릴리스로 올라간다.
  ```
  git tag v0.1.0
  git push origin v0.1.0
  ```
- **부팅 시험:** ISO를 만든 뒤 GitHub 서버가 가상 PC(QEMU)로 **옛 BIOS·UEFI × USB·CD 네 가지**로 켜 본다.
  하나라도 부팅 메뉴나 라이브 시스템까지 가지 못하면 빌드가 실패하고 Releases에 올리지 않는다.
  각 시험의 화면 사진은 **Artifacts → boot-test**에 남는다(설치 과정은 시험하지 않는다).
- **상시 가동 도우미 시험:** 이어서 같은 ISO를 한 번 더 켜고, 그 안에서 도우미의 적용 → 점검표 → 되돌리기,
  설치기 질문·적용 단계, 기본 방화벽·자동 업데이트, Tailscale 설치를 자동으로 돌린다(ROADMAP.md "자동 시험").
  기록은 **Artifacts → boot-test → always-on**의 `guest-test.log`·`guest.png`.
- **윈도7 함께 쓰기 시험:** 윈도7이 깔린 옛 BIOS(MBR) PC처럼 꾸민 가짜 디스크를 붙여 ISO를 켜고, 윈도를 찾는지,
  설치기의 부트로더 단계 뒤 부팅 메뉴(GRUB)에 "Windows 7"이 들어가는지, 복구 명령이 되는지 본다(ROADMAP.md
  "[윈도 함께 깔기]"). 기록은 **Artifacts → boot-test → dual-boot**의 `guest-test.log`·`disk-menu.png`.
- **실패하면:** Actions의 그 실행 화면 아래 **Artifacts → build-log**(빌드 실패)나 **boot-test**(부팅 시험 실패)를
  받아 전달하면 원인을 볼 수 있다.

---

## 결정과 이유

### 바탕: 데비안 13 + live-build

- VISION.md의 "아직 정하지 않은 것" 중 **커널과 기반**을 여기서 정했다: 리눅스, 데비안 13(trixie).
- 데비안은 오래 지원되고(약 5년), 바뀜이 적어 업무용 기기에 깔아 나눠 주기에 맞다.
  Claude 데스크톱 리눅스판이 공식 지원하는 배포판(데비안 12 이상)이기도 하다.
- live-build는 데비안이 자기 공식 라이브 ISO를 만드는 도구다. 같은 도구를 써야 데비안의 설치기 설정을 그대로 물려받는다.

### 빌드: GitHub Actions → Releases

- 리눅스 PC 없이 만들 수 있게. 빌드는 GitHub 서버(우분투) 위의 **데비안 13 컨테이너** 안에서 한다.
  바깥이 우분투여도 결과물이 데비안 13과 어긋나지 않게 하려는 것이다.
- Releases는 파일 하나에 2GB까지만 받는다. ISO가 넘으면 빌드가 실패하고 그렇다고 알린다.
- ISO와 함께 `SHA256SUMS`를 올려 받은 파일을 확인할 수 있게 했다.

### 화면: XFCE를 윈도 10 배치로

- XFCE는 가볍고(낮은 성능 살리기) 배치를 자유롭게 바꿀 수 있다.
- 작업 표시줄은 아래 하나: 왼쪽부터 시작 메뉴, 열린 창(아이콘만, 같은 프로그램은 묶음),
  알림 영역, 소리, 전원, 시계(시간 위·날짜 아래), 맨 오른쪽 바탕 화면 보기 — 윈도 10과 같은 자리.
- 시작 메뉴는 Whisker Menu(검색창이 있는 윈도식 메뉴). 윈도 키로 열린다.
- 윈도 단축키(윈도+E/D/L/R, Ctrl+Shift+Esc 등)를 같은 뜻으로 맞췄다. "덜어내는 것은 내용이지 자리가 아니다."
  기존 XFCE 단축키(Alt+Tab 등)는 지우지 않고 더하기만 했다.
- 테마는 평평하고 흰 GTK 기본 테마(Adwaita). 강조색 `#FF8080` 입히기는 다음 단계.
- 작업 공간 전환기(pager)는 뺐다. 윈도 10 기본 작업 표시줄에 없다.

### 한국어

- 기본 언어 한국어(`ko_KR.UTF-8`), 시간대 Asia/Seoul. 라이브 체험 모드, 설치기, 설치된 시스템 모두.
- 자판은 한국어 104키(`kr104`): 오른쪽 Alt가 한/영, 오른쪽 Ctrl이 한자 키가 된다.
  한/영 키가 따로 없는 노트북에서도 한글을 바꿀 수 있다.
- 한글 입력은 **fcitx5 + fcitx5-hangul**. 요즘 데비안에서 가장 잘 관리되는 입력기이고,
  GTK·Qt 앱(Firefox, 설치기 등) 모두에서 쓰려고 GTK3·GTK4·Qt5·Qt6 연결 모듈을 다 넣었다.
- 글꼴 **Noto Sans CJK KR**를 화면 기본·고정폭 글꼴로 지정하고, 다른 프로그램도 한글을 이 글꼴로 그리게 했다.
- Firefox는 한국어 언어 팩을 넣고 시스템 언어를 따르게 했다.

### 부팅: 옛 BIOS와 UEFI를 한 ISO로

데비안 13 공식 라이브 ISO(Calamares판)와 같은 방식이다. 2026-12-11에 공식 소스로 확인했다:
`live-build`(공식 이미지를 만드는 `test/rebuild.sh`, `functions/configuration.sh`, `scripts/build/binary_package-lists`,
`scripts/build/installer_debian-installer`), `calamares-settings-debian` 13.0.13(데비안 13에 든 판)의
`helpers/calamares-bootloader-config`·`helpers/calamares-sources-media`, Calamares 3.3.14의 파티션 코드,
그리고 공식 `debian-live-13.8.0-amd64-xfce.iso`의 파일 목록(`.contents`)·빌드 기록(`.log`).

- **USB·DVD로 켤 때(라이브):** live-build의 amd64 기본값 그대로, 옛 BIOS는 **ISOLINUX(syslinux)**,
  UEFI는 **GRUB(grub-efi, 서명된 shim 포함)** 가 맡는다. 공식 ISO도 같다(`--bootloaders`를 주지 않아 기본값).
  SOYOS는 기본값이 바뀌어도 흔들리지 않게 `--bootloaders "syslinux grub-efi"`로 적어 두었다.
  ISO는 `iso-hybrid`라 USB에 DD로 구워도, DVD로 구워도 양쪽 방식으로 켜진다.
- **설치된 시스템의 부트로더:** 설치기(Calamares)가 설치 도중 **지금 켜진 방식을 보고** 하나만 깐다.
  데비안 설정의 `calamares-bootloader-config`가 `/sys/firmware/efi/efivars`가 있으면 `apt-get install grub-efi`,
  없으면 `apt-get install grub-pc`를 한다. 인터넷 없이 되도록 `calamares-sources-media`가
  USB 안의 패키지 저장소(`pool`)를 설치 대상의 apt 저장소로 잠시 붙인다.
  그래서 USB를 UEFI로 켜고 설치하면 UEFI용, 옛 BIOS로 켜고 설치하면 BIOS용으로 깔린다.
- **pool에 둘 다 담기:** `grub-pc`와 `grub-efi-amd64`는 서로 충돌하는 패키지라 apt 한 번으로 함께 받을 수 없다
  (2026-10-11 첫 빌드가 이것으로 깨졌다). 공식 이미지는 이 패키지들을 "충돌할 수 있으니 하나씩 따로" 받는다.
  SOYOS는 데비안 설치기(debian-installer)를 넣지 않아 그 단계를 쓰지 않으므로, 같은 효과를 내려고
  **목록 파일을 둘로 나눴다**: live-build의 `binary_package-lists`는 `*.list.binary` 파일마다 apt를 따로 돌린다.
  `installer.list.binary`(UEFI용·공통)와 `installer-bios.list.binary`(grub-pc). 패키지 이름은 공식 live-build가
  Calamares용으로 담는 목록을 따랐다.
- **파티션:** 손대지 않았다. Calamares는 "디스크 지우기"에서 UEFI면 GPT+EFI 파티션, 옛 BIOS면 MBR(msdos) 표를 만들어
  각 부트로더가 그대로 깔린다.
- 64비트(x86_64) 전용이다. 공식 ISO처럼 UEFI 시동 파일은 64비트용(`bootx64.efi`)만 들어가므로, 32비트 UEFI 펌웨어(일부 옛 태블릿)는 지원하지 않는다.
- 빌드 끝의 **부팅 시험**(`build/boot-test.py`): 가상 PC를 SeaBIOS(옛 BIOS)·OVMF(UEFI)로, ISO를 USB 메모리·CD로
  붙여 네 번 켠다. ① 화면을 찍어 글자 인식(tesseract)으로 부팅 메뉴의 "Live system" 줄을 찾고,
  ② 엔터를 눌러 라이브 시스템이 네트워크를 켜는지(가상 랜에 DHCP 요청이 나오는지) 본다. ISO에 시험용 장치를
  넣지 않으려고 이 방법을 골랐다. 설치 과정(Calamares 클릭)과 설치 후 재부팅은 자동화하지 않았다(ROADMAP.md).
- **이미 윈도가 있는 PC:** 데비안 기본 그대로 윈도가 부팅 메뉴에 들어간다. 설치기 단계 `bootloader-config`가
  데비안 13 GRUB의 꺼진 윈도 탐색(`GRUB_DISABLE_OS_PROBER`)을 켜고, 옛 BIOS에서는 고른 디스크의 MBR에 GRUB을 깐다.
  SOYOS는 os-prober(윈도 찾기)와 ntfs-3g(윈도 칸 열기)를 패키지 목록에 이름으로 적어 설치된 시스템에 꼭 남게 했다.
  확인한 근거·시험·복구 명령은 ROADMAP.md "[윈도 함께 깔기]".

### 설치기: Calamares

- 그래픽 설치기로, 초보자가 마우스로만 끝낼 수 있다. 데비안 공식 라이브 ISO도 이것을 쓴다.
- 데비안 설정(`calamares-settings-debian`)을 그대로 쓰고, 지역 기본값만 미국/뉴욕 → **아시아/서울**로 바꿨다.
  설치 도중 인터넷 없이 부트로더를 깔 수 있도록 GRUB 패키지(BIOS용·UEFI용 모두)를 ISO 안에 담았다.
- 설치 끝 무렵 라이브 전용 패키지를 지우는 단계(`packages.conf`)도 데비안 목록 그대로이되,
  SOYOS에 깔지 않는 `live-task-localisation`·`live-task-recommended` 둘은 없어도 넘어가게(`try_remove`) 했다.
  데비안 목록 그대로 두면 apt가 그 패키지를 찾지 못해 **설치가 마지막에 실패**한다(2026-12-11 시험에서 확인).
- 텍스트 방식 데비안 설치기(debian-installer)는 넣지 않았다. 두 설치기가 있으면 초보자가 헷갈린다.

### 펌웨어: 노트북용 비자유 펌웨어 포함

- 와이파이·블루투스·그래픽·소리가 설치 직후부터 되게 하려면 비자유 펌웨어가 필요하다.
- 데비안 공식 `non-free-firmware` 구역에서, 노트북에 흔한 것만 골랐다:
  인텔·리얼텍·퀄컴(Atheros)·브로드컴·미디어텍 무선, 인텔·AMD 그래픽, 인텔 소리(SOF), 블루투스, CPU 마이크로코드.
- 엔비디아 그래픽 펌웨어는 크기가 커서 이번엔 뺐다(ROADMAP.md).
- 펌웨어 말고 비자유 프로그램(`non-free`, `contrib`)은 쓰지 않는다.

### 앱: 덜어낸 것과 남긴 것

데비안의 XFCE 묶음(`task-xfce-desktop`)을 쓰지 않고 하나씩 골랐다. 그 묶음은 LibreOffice, 음악·영상 플레이어,
인쇄·스캐너 도구 등을 함께 깐다.

| 남긴 것 | 윈도로 치면 |
| --- | --- |
| Firefox ESR | 브라우저 (ESR: 오래 지원되는 판, 큰 변화가 적다) |
| Thunar | 파일 탐색기 |
| Mousepad | 메모장 |
| Ristretto | 사진 |
| Xarchiver | 압축 풀기 |
| XFCE 터미널 | 명령 프롬프트 |
| 화면 캡처, 작업 관리자 | 캡처 도구, 작업 관리자 |
| 네트워크·블루투스·소리·전원 관리 | 알림 영역 아이콘들 |

뺀 것: 오피스(동아커렌씨가 직접 만들 차례 — VISION.md §6), 미디어 플레이어, 인쇄, 메일, 게임, 텍스트 설치기.

### Claude 데스크톱·마인크래프트: ISO에 넣지 않고 도우미로

- VISION.md에서 "꼭 돌아가야 할 것"이지만 ISO에 넣지 않았다.
  - 두 프로그램 모두 **재배포 권한이 없다.** 공식 배포처에서 사용자가 직접 받는 것이 맞다.
  - 넣으면 ISO가 커지고, ISO를 만든 날의 낡은 판이 깔린다.
- 대신 **앱 설치 도우미**가 첫 로그인 때 한 번 뜨고, 버튼 하나로 공식 배포처에서 받아 설치한다.
  VISION.md의 "Claude 앱·마인크래프트를 어떤 방식으로 돌릴지"를 여기서 정했다.
- **Claude 데스크톱**: Anthropic 공식 apt 저장소(`downloads.claude.ai`)를 등록해 설치한다
  ([공식 안내](https://code.claude.com/docs/en/desktop-linux)). 서명 키를 받은 뒤 지문이 Anthropic이 공개한
  값(`31DD DE24 DDFA B679 F42D  7BD2 BAA9 29FF 1A7E CACE`)과 같을 때만 진행한다.
  저장소로 깔았으니 이후 업데이트는 시스템 업데이트로 같이 온다. Claude Code가 앱 안에 들어 있다.
- **마인크래프트 런처**: Mojang 공식 리눅스 런처(`launcher.mojang.com`의 tar.gz판)를 `/opt/minecraft-launcher`에 둔다.
  공식 `.deb`도 있지만 데비안 13에서 없어진 옛 패키지 이름(`libgcc1` 등)에 의존해 **깔리지 않는다.**
  런처는 실행할 때 스스로 최신판·자바를 받으므로 업데이트 걱정은 없다. 런처가 쓰는 라이브러리는 ISO에 미리 넣었다.
- 체험 모드(USB로 켠 상태)에서는 첫 로그인 창이 뜨지 않는다. 메뉴로 열면 "끄면 사라진다"고 알려 준다.
- 실제 설치는 고정된 주소만 받는 작은 관리자용 스크립트(`/usr/lib/soyos/soyos-app-installer`)가 하고,
  비밀번호 확인 창은 리눅스 표준 권한 확인(polkit)을 쓴다.

### 상시 가동 도우미·방화벽·자동 업데이트

- 노트북을 집 서버처럼 켜 두는 사람을 위한 **상시 가동 도우미**. 설치 중 질문 하나(기본 아니요)와 시작 메뉴의 도우미.
  기능·약속(흔적 파일 `/var/lib/soyos-always-on/applied`, 감시 목록 `/etc/soyos-always-on/watch.d/*.conf`)·이유·남은 확인은
  ROADMAP.md "상시 가동 도우미"에 모았다.
- 질문 화면은 데비안 Calamares에 든 `packagechooser` 모듈로 만들고, 적용 단계(`soyos-always-on`, Python)는 무엇이 실패해도
  설치를 멈추지 않는다. 설치 순서 전체는 `etc/calamares/settings.conf`(데비안 것 + 두 줄).
- **방화벽(`ufw`)을 모든 SOYOS에서 켰다**: 들어오는 연결은 막고, Tailscale 통로(`tailscale0`)로 들어오는 것은 허용.
- **보안 업데이트 자동 설치**(`unattended-upgrades`)를 켰다. 초보자는 업데이트를 따로 챙기지 않는다.
  데비안 13 기본은 일반 갱신까지 자동 설치하므로 **보안 저장소 것만** 받게 좁혔다(`51soyos-security-only`). 자동 재시작은 하지 않는다.
- XFCE 전원 관리자는 뚜껑 닫기를 systemd-logind에 맡긴다(모든 SOYOS). 도우미의 "뚜껑 닫아도 켜 두기"가 로그인 여부와 상관없이
  한 설정으로 적용되게 하려는 것이다. 도우미를 켜지 않으면 logind 기본값대로 뚜껑을 닫으면 절전한다.

### 그 밖

- 이번에 **만들지 않은 것**: 잠금 화면 위젯, [윈도 함께 깔기]. ROADMAP.md에 기록했다.
- 라이선스는 VISION.md대로 아직 정하지 않았다.

---

## 폴더 구조

```
.github/workflows/build-iso.yml   GitHub에서 ISO를 만들고 Releases에 올리는 순서
build/build-iso.sh                데비안 13 컨테이너 안에서 실제로 빌드하는 스크립트 (lb config 옵션이 여기)
build/boot-test.py                만든 ISO를 QEMU로 BIOS·UEFI 부팅 시험
live/config/
  package-lists/
    soyos.list.chroot             ISO에 깔리는 패키지
    installer.list.binary         설치기가 쓸 UEFI용 부트로더 패키지 (ISO 안 저장소에만)
    installer-bios.list.binary    설치기가 쓸 옛 BIOS용 부트로더 grub-pc (따로 둬야 충돌하지 않음)
  hooks/normal/
    0100-soyos-locale…            한국어·서울·자판·Firefox 언어
    0200-soyos-desktop…           작업 표시줄 배치 적용, 윈도식 단축키
    0300-soyos-protect…           방화벽(tailscale0 허용)·보안 자동 업데이트 기본 켜기, 감시 목록 빈 폴더
  includes.chroot/                ISO에 그대로 들어가는 파일
    etc/xdg/xfce4/panel/default.xml        작업 표시줄 배치
    etc/xdg/xfce4/xfconf/…/xsettings.xml  테마·아이콘·글꼴
    etc/fonts/local.conf                   한글 글꼴 우선
    etc/skel/.config/fcitx5/               한글 입력기 기본 설정 (새 사용자마다 복사)
    etc/calamares/modules/locale.conf      설치기 기본 지역 = 서울
    etc/calamares/modules/packages.conf    설치 끝에 라이브 전용 패키지 지우기 (SOYOS에 없는 것은 건너뜀)
    usr/bin/soyos-welcome                  앱 설치 도우미 (화면)
    usr/lib/soyos/soyos-app-installer      앱 설치 도우미 (실제 설치, 관리자 권한)
    usr/bin/soyos-always-on                상시 가동 도우미 (화면)
    usr/libexec/soyos-always-on            상시 가동 도우미 (실제 설정, 관리자 권한·설치기)
    usr/lib/systemd/system/soyos-always-on-*   온도 감시 타이머, 충전 상한 서비스 (기본 꺼짐)
    etc/calamares/settings.conf            설치기 순서 (상시 가동 질문·적용 단계 추가)
    etc/calamares/modules/soyos-always-on-question.conf   설치 중 질문
    usr/lib/calamares/modules/soyos-always-on/   설치 직후 적용 단계 (실패해도 설치 계속)
    etc/apt/apt.conf.d/51soyos-security-only    자동 업데이트는 보안 저장소만
build/guest-tests/always-on/      부팅한 ISO 안에서 도는 상시 가동 도우미 시험
build/guest-tests/dual-boot/      부팅한 ISO 안에서 도는 윈도7 함께 쓰기 시험
build/fake-windows7-disk.py       그 시험에 붙이는 가짜 윈도7 디스크(MBR·NTFS)를 만든다
```
