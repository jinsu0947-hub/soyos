#!/usr/bin/env python3
"""윈도7이 깔린 것처럼 보이는 가짜 디스크(raw)를 만든다. 윈도 같이 쓰기 시험(build/guest-tests/dual-boot)용.

GitHub Actions(우분투 러너)가 부른다. ntfs-3g(mkntfs·ntfs-3g)와 sudo가 필요하다.

  python3 build/fake-windows7-disk.py out/win7.img

윈도7을 옛 BIOS(MBR)로 기본 설치했을 때와 같은 모양으로 만든다.
  MBR 표  1번 칸 100 MiB NTFS "System Reserved"(부팅 표시) — bootmgr, Boot/BCD
          2번 칸   4 GiB NTFS "Windows"(C:) — Windows/System32/winload.exe
          나머지(약 20 GiB)는 비워 둔다. SOYOS를 "옆에 설치"할 자리.
진짜 윈도 파일은 넣지 않는다(재배포할 수 없고, 필요도 없다). os-prober가 윈도7로 알아보는 표시만 넣는다:
bootmgr 파일, Boot 폴더의 BCD 파일 안에 UTF-16 글자 "Windows 7"(진짜 BCD도 이렇게 들어 있다).
이 디스크로는 윈도가 켜지지 않는다. 시험은 GRUB 메뉴에 "Windows 7"이 나오는지까지만 본다.
"""
import os
import subprocess
import sys
import tempfile

SECTOR = 512
DISK_SIZE = 24 * 1024 ** 3
PARTS = [  # (이름, 시작 섹터, 섹터 수)
    ("System Reserved", 2048, 100 * 1024 ** 2 // SECTOR),
    ("Windows", 2048 + 100 * 1024 ** 2 // SECTOR, 4 * 1024 ** 3 // SECTOR),
]


def run(*cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def utf16(s):
    return s.encode("utf-16-le")


def fill_system_reserved(mnt):
    with open(os.path.join(mnt, "bootmgr"), "wb") as f:
        f.write(b"SOYOS-TEST fake bootmgr\0" * 64)
    os.makedirs(os.path.join(mnt, "Boot"))
    # BCD는 레지스트리 파일(regf)이다. 머리와 항목 이름만 흉내 낸다.
    with open(os.path.join(mnt, "Boot", "BCD"), "wb") as f:
        f.write(b"regf" + b"\0" * 508)
        for s in ("Windows Boot Manager", "Windows 7", "Windows Memory Diagnostic"):
            f.write(b"\0" * 32 + utf16(s) + b"\0\0")


def fill_windows(mnt):
    d = os.path.join(mnt, "Windows", "System32")
    os.makedirs(d)
    with open(os.path.join(d, "winload.exe"), "wb") as f:
        f.write(b"MZ" + b"\0" * 510)


def main():
    out = sys.argv[1]
    if os.path.exists(out):
        os.remove(out)
    with open(out, "wb") as f:
        f.truncate(DISK_SIZE)
    table = "label: dos\n"
    for i, (_, start, size) in enumerate(PARTS):
        table += f"start={start}, size={size}, type=7{', bootable' if i == 0 else ''}\n"
    run("sfdisk", "-q", out, input=table.encode())

    tmp = tempfile.mkdtemp()
    for (label, start, size), fill in zip(PARTS, (fill_system_reserved, fill_windows)):
        img, mnt = os.path.join(tmp, "part.ntfs"), os.path.join(tmp, "mnt")
        with open(img, "wb") as f:
            f.truncate(size * SECTOR)
        # -p: 디스크 안 시작 섹터(윈도 부트 섹터에 적히는 값), -H/-S: 윈도7이 쓰는 기하 값
        run("mkntfs", "-q", "-F", "-Q", "-L", label, "-p", str(start), "-H", "255", "-S", "63", img)
        os.makedirs(mnt, exist_ok=True)
        run("sudo", "ntfs-3g", "-o", f"uid={os.getuid()},gid={os.getgid()}", img, mnt)
        try:
            fill(mnt)
        finally:
            run("sudo", "umount", mnt)
        run("dd", f"if={img}", f"of={out}", "bs=1M", f"seek={start * SECTOR}", "oflag=seek_bytes",
            "conv=notrunc,sparse", "status=none")
        os.remove(img)
    os.rmdir(os.path.join(tmp, "mnt"))
    os.rmdir(tmp)
    run("sfdisk", "-l", out)


if __name__ == "__main__":
    main()
