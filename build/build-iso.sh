#!/bin/bash
# 데비안 13(trixie) 컨테이너 안에서 SOYOS ISO를 만든다.
# GitHub Actions가 부른다. 저장소 맨 위에서 실행해야 한다.
#   결과: out/soyos-amd64.iso, out/build.log
set -euo pipefail

REPO="$(pwd)"
WORK=/tmp/soyos-build
OUT="$REPO/out"

apt-get update
apt-get install -y live-build

rm -rf "$WORK" "$OUT"
mkdir -p "$WORK" "$OUT"
cd "$WORK"

# 각 선택의 이유는 README.md "결정과 이유"에 있다.
lb config \
  --distribution trixie \
  --architecture amd64 \
  --archive-areas "main non-free-firmware" \
  --binary-image iso-hybrid \
  --bootloaders "syslinux grub-efi" \
  --debian-installer none \
  --firmware-chroot false \
  --firmware-binary false \
  --security true \
  --updates true \
  --apt-recommends true \
  --chroot-squashfs-compression-type xz \
  --image-name soyos \
  --iso-application "SOYOS" \
  --iso-publisher "DongAh Currency" \
  --iso-volume "SOYOS" \
  --bootappend-live "boot=live components quiet locales=ko_KR.UTF-8 keyboard-layouts=kr keyboard-variants=kr104 timezone=Asia/Seoul hostname=soyos username=soyos user-fullname=SOYOS"

# 저장소의 설정(패키지 목록·훅·넣을 파일)을 덮어 넣는다.
cp -a "$REPO/live/config/." config/

# 윈도에서 커밋하면 실행 권한이 빠질 수 있어 여기서 다시 준다.
chmod +x config/hooks/normal/*.hook.chroot
chmod +x config/includes.chroot/usr/bin/soyos-welcome
chmod +x config/includes.chroot/usr/lib/soyos/soyos-app-installer
chmod +x config/includes.chroot/usr/bin/soyos-always-on
chmod +x config/includes.chroot/usr/lib/soyos/soyos-always-on

lb build 2>&1 | tee "$OUT/build.log"

if [ ! -f soyos-amd64.hybrid.iso ]; then
  echo "ISO가 만들어지지 않았습니다. build.log를 보세요." >&2
  exit 1
fi
mv soyos-amd64.hybrid.iso "$OUT/soyos-amd64.iso"
ls -l "$OUT"
