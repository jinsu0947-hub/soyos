#!/usr/bin/env python3
"""SOYOS ISO를 QEMU로 켜서 부팅되는지 자동으로 판정한다.

GitHub Actions(우분투 러너)가 ISO를 만든 뒤 부른다. 한 번 실행에 한 가지 방식만 시험한다.

  python3 build/boot-test.py --iso out/soyos-amd64.iso --firmware bios --media usb --out out/boot-test

판정은 두 단계이고, 둘 다 통과해야 성공(종료 코드 0)이다.
  1. 부팅 메뉴: 화면을 몇 초마다 찍어 글자 인식(tesseract)으로 메뉴의 "Live system" 줄을 찾는다.
     BIOS는 ISOLINUX, UEFI는 GRUB 메뉴다(둘 다 live-build가 만든 것).
  2. 라이브 시스템: 메뉴에서 엔터를 누른 뒤, 라이브 시스템의 NetworkManager가 보내는
     DHCP 요청이 가상 랜에 나타나는지 본다. 커널·initramfs·live-boot·systemd를 지나
     사용자 공간까지 올라왔다는 뜻이다. (ISO에 시험용 장치를 넣지 않으려고 이 방법을 쓴다.)
  3. 바탕 화면: 화면이 검은 화면·글자 화면에서 밝은 바탕 화면으로 바뀌는지(화면 평균 밝기) 본다.
  4. (--guest-test 폴더를 주었을 때만) ISO 안에서 시험: 그 폴더를 시험용 CD(이름 SOYOSTEST)로 붙여 두고,
     바탕 화면에서 터미널을 열어(Ctrl+Alt+T, 안 되면 Alt+F2) 다음을 자판으로 입력한다.
         sudo mount -o ro -L SOYOSTEST /mnt && sudo sh /mnt/run.sh
     시험은 결과를 직렬 포트로 내보내고, 여기서는 serial.log에서 "SOYOS-TEST-RESULT: PASS"를 기다린다.
     ISO에는 시험용 장치를 넣지 않는다. (상시 가동 도우미 시험: build/guest-tests/always-on)
     --guest-extra 파일은 시험용 CD에 함께 넣는다(예: ROADMAP.md의 명령을 그대로 돌려 볼 때).
  5. (--disk와 --disk-menu를 주었을 때만) 4단계가 통과하면 끄고, ISO 없이 그 디스크만으로 다시 켜서
     부팅 메뉴(GRUB)에 --disk-menu 글자가 보이는지 본다. (윈도 같이 쓰기 시험: build/guest-tests/dual-boot,
     디스크는 build/fake-windows7-disk.py로 만든다. 디스크는 일련번호 SOYOSWIN7인 SATA 디스크로 붙는다.)
화면 사진(menu.png, desktop.png 또는 final.png, guest.png)과 QEMU·직렬 기록은 --out 폴더에 남긴다.
"""
import argparse
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import time

OVMF_CODE = "/usr/share/OVMF/OVMF_CODE_4M.fd"
OVMF_VARS = "/usr/share/OVMF/OVMF_VARS_4M.fd"
MENU_TEXT = re.compile(r"live\s*system", re.IGNORECASE)
# 검은 화면은 0, 콘솔 글자 화면은 0.05쯤, XFCE 바탕 화면은 0.25쯤이었다(2026-12-11).
DESKTOP_BRIGHTNESS = 0.15


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


class QMP:
    def __init__(self, path, timeout=30):
        deadline = time.time() + timeout
        while True:
            try:
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                self.sock.connect(path)
                break
            except OSError:
                if time.time() > deadline:
                    raise
                time.sleep(0.5)
        self.buf = b""
        self._read()  # 인사말
        self.cmd("qmp_capabilities")

    def _read(self):
        while b"\n" not in self.buf:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("QMP 연결이 끊겼습니다 (QEMU가 꺼짐)")
            self.buf += chunk
        line, self.buf = self.buf.split(b"\n", 1)
        return json.loads(line)

    def cmd(self, name, **args):
        self.sock.sendall(json.dumps({"execute": name, "arguments": args}).encode() + b"\n")
        while True:
            msg = self._read()
            if "return" in msg:
                return msg["return"]
            if "error" in msg:
                raise RuntimeError(f"QMP {name}: {msg['error']}")
            # 그 밖은 이벤트: 무시


def ocr(png):
    """화면 사진의 글자를 읽는다. 작은 글꼴이 많아 두 배로 키워 읽는다."""
    big = png + ".x2.png"
    subprocess.run(["convert", png, "-resize", "200%", "-colorspace", "Gray", big],
                   check=True, capture_output=True)
    r = subprocess.run(["tesseract", big, "-", "--psm", "11"], capture_output=True, text=True)
    os.remove(big)
    return r.stdout


def brightness(png):
    r = subprocess.run(["convert", png, "-colorspace", "Gray", "-format", "%[fx:mean]", "info:"],
                       check=True, capture_output=True, text=True)
    return float(r.stdout.strip())


# 자판 입력: 글자 → QEMU 키 이름. 한국어 104키 배열도 영문·기호 자리는 미국식과 같다.
KEYS = {" ": ["spc"], "-": ["minus"], "/": ["slash"], ".": ["dot"], "=": ["equal"], ";": ["semicolon"],
        "&": ["shift", "7"], "_": ["shift", "minus"], ">": ["shift", "dot"], ":": ["shift", "semicolon"],
        "|": ["shift", "backslash"], "'": ["apostrophe"], '"': ["shift", "apostrophe"]}


def keys_for(ch):
    if ch.isascii() and ch.isalpha():
        return ["shift", ch.lower()] if ch.isupper() else [ch]
    if ch.isdigit():
        return [ch]
    return KEYS[ch]


def press(qmp, *names):
    qmp.cmd("send-key", keys=[{"type": "qcode", "data": n} for n in names], **{"hold-time": 80})
    time.sleep(0.12)


def type_text(qmp, text):
    for ch in text:
        press(qmp, *keys_for(ch))


def serial_text(path):
    try:
        return open(path, errors="replace").read()
    except FileNotFoundError:
        return ""


def make_guest_cd(src, dst, extras=()):
    tree = dst + ".d"
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(src, tree)
    for f in extras:
        shutil.copy(f, tree)
    subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-V", "SOYOSTEST", "-r", "-J", "-o", dst, tree],
                   check=True)
    shutil.rmtree(tree)


def dhcp_from_guest(pcap):
    """pcap 파일에서 손님(가상 PC)이 보낸 DHCP 요청을 찾는다. 찾으면 설명 문자열을 돌려준다."""
    try:
        data = open(pcap, "rb").read()
    except FileNotFoundError:
        return None
    if len(data) < 24:
        return None
    endian = "<" if data[:4] == b"\xd4\xc3\xb2\xa1" else ">"
    off = 24
    while off + 16 <= len(data):
        _, _, incl, _ = struct.unpack(endian + "IIII", data[off:off + 16])
        pkt = data[off + 16:off + 16 + incl]
        off += 16 + incl
        if len(pkt) < 14 + 20 + 8 + 240 or pkt[12:14] != b"\x08\x00":
            continue
        ip = pkt[14:]
        ihl = (ip[0] & 0x0F) * 4
        if ip[9] != 17:  # UDP
            continue
        udp = ip[ihl:]
        sport, dport = struct.unpack("!HH", udp[:4])
        if not (sport == 68 and dport == 67):
            continue
        bootp = udp[8:]
        if bootp[0] != 1 or bootp[236:240] != b"\x63\x82\x53\x63":
            continue
        # 선택 항목에서 메시지 종류(53)와 호스트 이름(12)을 꺼낸다.
        opts, i, info = bootp[240:], 0, {}
        while i < len(opts) and opts[i] != 255:
            if opts[i] == 0:
                i += 1
                continue
            if i + 1 >= len(opts):
                break
            code, ln = opts[i], opts[i + 1]
            info[code] = opts[i + 2:i + 2 + ln]
            i += 2 + ln
        kind = {1: "DISCOVER", 3: "REQUEST"}.get(info.get(53, b"\0")[0], "기타")
        host = info.get(12, b"").decode(errors="replace") or "(이름 없음)"
        return f"DHCP {kind}, 호스트 이름 {host}"
    return None


GUEST_CMD = "sudo mount -o ro -L SOYOSTEST /mnt && sudo sh /mnt/run.sh"


def guest_stage(qmp, proc, serial, timeout, screenshot, out):
    """4단계: 바탕 화면에서 터미널을 열고 시험을 부른 뒤, 직렬 포트로 오는 결과를 기다린다."""
    openers = [("Ctrl+Alt+T", lambda: press(qmp, "ctrl", "alt", "t")),
               ("Alt+F2 → xfce4-terminal", lambda: (press(qmp, "esc"), press(qmp, "alt", "f2"), time.sleep(4),
                                                    type_text(qmp, "xfce4-terminal"), press(qmp, "ret")))]
    started = False
    for how, open_terminal in openers:
        open_terminal()
        time.sleep(8)
        type_text(qmp, GUEST_CMD)
        press(qmp, "ret")
        log(f"4단계: 터미널({how})에 시험 명령을 입력했습니다.")
        try:
            wait = time.time()
            while time.time() - wait < 60:
                time.sleep(3)
                if "SOYOS-TEST-START" in serial_text(serial):
                    started = True
                    break
        finally:
            screenshot(os.path.join(out, "guest.png"))
        if started:
            break
    if not started:
        raise RuntimeError("ISO 안 시험이 시작되지 않았습니다(터미널을 열지 못했거나 시험용 CD를 붙이지 못함). "
                           "guest.png를 보세요.")
    start, shown = time.time(), 0
    while time.time() - start < timeout:
        time.sleep(5)
        if proc.poll() is not None:
            raise RuntimeError("QEMU가 먼저 꺼졌습니다. qemu.log를 보세요.")
        lines = [l[len("SOYOS-TEST: "):] for l in serial_text(serial).splitlines() if l.startswith("SOYOS-TEST: ")]
        for l in lines[shown:]:
            log("  | " + l)
        shown = len(lines)
        result = [l for l in lines if l.startswith("SOYOS-TEST-RESULT:")]
        if result:
            screenshot(os.path.join(out, "guest.png"))
            with open(os.path.join(out, "guest-test.log"), "w") as f:
                f.write("\n".join(lines) + "\n")
            if result[-1].endswith("PASS"):
                log(f"4단계 통과: ISO 안 시험이 {time.time() - start:.0f}초 만에 모두 통과했습니다.")
                return
            raise RuntimeError("ISO 안 시험 실패. 위 기록이나 Artifacts의 guest-test.log·guest.png를 보세요.")
        if int(time.time() - start) % 60 < 5:
            screenshot(os.path.join(out, "guest.png"))
    screenshot(os.path.join(out, "guest.png"))
    raise RuntimeError(f"ISO 안 시험이 {timeout}초 안에 끝나지 않았습니다. guest.png를 보세요.")


def firmware_args(firmware, out):
    if firmware != "uefi":
        return []
    vars_copy = os.path.join(out, "OVMF_VARS.fd")
    shutil.copy(OVMF_VARS, vars_copy)
    return ["-drive", f"if=pflash,format=raw,readonly=on,file={OVMF_CODE}",
            "-drive", f"if=pflash,format=raw,file={vars_copy}"]


def disk_args(disk, bootindex=None):
    # q35의 SATA(AHCI) 포트는 장치 하나씩이다. 시험용 CD가 비어 있는 첫 포트를 쓰므로 디스크는 3번(ide.2)에 둔다.
    dev = "ide-hd,drive=hd0,bus=ide.2,serial=SOYOSWIN7" + (f",bootindex={bootindex}" if bootindex is not None else "")
    return ["-drive", f"file={disk},format=raw,if=none,id=hd0", "-device", dev]


def disk_menu_stage(disk, firmware, want, out, kvm):
    """5단계: ISO 없이 디스크만으로 켜서 부팅 메뉴에 want(정규식) 글자가 보이는지 본다."""
    qmp_path = os.path.join(out, "qmp-disk.sock")
    cmd = ["qemu-system-x86_64", "-machine", "q35,accel=kvm:tcg", "-m", "2048", "-smp", "2",
           "-display", "none", "-vga", "std", "-qmp", f"unix:{qmp_path},server=on,wait=off",
           "-nic", "none"] + (["-cpu", "host"] if kvm else []) + firmware_args(firmware, out) + disk_args(disk, 0)
    log("QEMU(디스크만): " + " ".join(cmd))
    qlog = open(os.path.join(out, "qemu-disk.log"), "w")
    proc = subprocess.Popen(cmd, stdout=qlog, stderr=subprocess.STDOUT)
    shot = os.path.join(out, "screen.png")
    try:
        qmp = QMP(qmp_path)
        start, text, timeout = time.time(), "", (120 if kvm else 600)
        while time.time() - start < timeout:
            # 메뉴의 시간 제한(몇 초)이 지나 그냥 켜지지 않게, 위 화살표를 눌러 세운다(BIOS 화면에서는 아무 일 없음).
            press(qmp, "up")
            time.sleep(1)
            if proc.poll() is not None:
                raise RuntimeError("QEMU가 먼저 꺼졌습니다. qemu-disk.log를 보세요.")
            qmp.cmd("screendump", filename=os.path.abspath(shot), format="png")
            text = ocr(shot)
            if re.search(want, text, re.IGNORECASE):
                break
        else:
            shutil.copy(shot, os.path.join(out, "disk-menu.png"))
            log("마지막 화면에서 읽은 글자:\n" + text.strip())
            raise RuntimeError(f"디스크로 켠 부팅 메뉴에 {want!r}가 {timeout}초 안에 보이지 않았습니다. "
                               "disk-menu.png를 보세요.")
        time.sleep(2)
        qmp.cmd("screendump", filename=os.path.abspath(shot), format="png")
        shutil.copy(shot, os.path.join(out, "disk-menu.png"))
        log("5단계 통과: 디스크로 켠 부팅 메뉴에서 읽은 글자:\n" + "\n".join(l for l in text.splitlines() if l.strip()))
    finally:
        proc.kill()
        proc.wait()
        for f in (shot, qmp_path):
            try:
                os.remove(f)
            except FileNotFoundError:
                pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iso", required=True)
    ap.add_argument("--firmware", choices=["bios", "uefi"], required=True)
    ap.add_argument("--media", choices=["usb", "cd"], default="usb",
                    help="usb: USB 메모리에 DD로 구운 것처럼, cd: 광학 드라이브처럼")
    ap.add_argument("--out", required=True)
    ap.add_argument("--menu-timeout", type=int, default=0, help="초. 0이면 KVM 유무로 정함")
    ap.add_argument("--boot-timeout", type=int, default=0, help="초. 0이면 KVM 유무로 정함")
    ap.add_argument("--guest-test", help="ISO 안에서 돌릴 시험 폴더(run.sh가 있어야 함)")
    ap.add_argument("--guest-timeout", type=int, default=1500, help="ISO 안 시험 시간 한도(초)")
    ap.add_argument("--name", help="결과 폴더 이름(기본: 펌웨어-매체)")
    ap.add_argument("--guest-extra", action="append", default=[], help="시험용 CD에 함께 넣을 파일")
    ap.add_argument("--disk", help="함께 붙일 하드 디스크(raw). 시험이 쓰므로 원본이 바뀐다")
    ap.add_argument("--disk-menu", help="4단계 뒤 디스크만으로 켜서 부팅 메뉴에 보여야 할 글자(정규식)")
    a = ap.parse_args()

    name = a.name or f"{a.firmware}-{a.media}"
    out = os.path.join(a.out, name)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    kvm = os.access("/dev/kvm", os.R_OK | os.W_OK)
    menu_timeout = a.menu_timeout or (180 if kvm else 600)
    boot_timeout = a.boot_timeout or (420 if kvm else 1800)
    log(f"시험 {name}: KVM {'사용' if kvm else '없음(느린 에뮬레이션)'}, "
        f"메뉴 {menu_timeout}초·라이브 {boot_timeout}초 안에 나와야 함")

    qmp_path = os.path.join(out, "qmp.sock")
    pcap = os.path.join(out, "net.pcap")
    cmd = ["qemu-system-x86_64",
           "-machine", "q35,accel=kvm:tcg", "-m", "3072", "-smp", "2",
           "-display", "none", "-vga", "std",
           "-qmp", f"unix:{qmp_path},server=on,wait=off",
           "-serial", f"file:{os.path.join(out, 'serial.log')}",  # ISO 안 시험이 결과를 여기로 보낸다
           "-netdev", "user,id=n0", "-device", "e1000,netdev=n0",
           "-object", f"filter-dump,id=f0,netdev=n0,file={pcap}"]
    if kvm:
        cmd += ["-cpu", "host"]
    cmd += firmware_args(a.firmware, out)
    if a.disk:
        cmd += disk_args(a.disk)
    if a.media == "usb":
        cmd += ["-device", "qemu-xhci,id=xhci",
                "-drive", f"file={a.iso},format=raw,if=none,id=stick,snapshot=on",
                "-device", "usb-storage,bus=xhci.0,drive=stick,bootindex=0"]
    else:
        cmd += ["-drive", f"file={a.iso},media=cdrom,readonly=on,if=none,id=cd",
                "-device", "ide-cd,drive=cd,bootindex=0"]
    serial = os.path.join(out, "serial.log")
    if a.guest_test:
        guest_cd = os.path.join(out, "guest-test.iso")
        make_guest_cd(a.guest_test, guest_cd, a.guest_extra)
        cmd += ["-drive", f"file={guest_cd},media=cdrom,readonly=on,if=none,id=gt",
                "-device", "ide-cd,drive=gt"]

    log("QEMU: " + " ".join(cmd))
    qlog = open(os.path.join(out, "qemu.log"), "w")
    proc = subprocess.Popen(cmd, stdout=qlog, stderr=subprocess.STDOUT)
    ok = False
    try:
        qmp = QMP(qmp_path)
        shot = os.path.join(out, "screen.png")

        def screenshot(path=shot):
            qmp.cmd("screendump", filename=os.path.abspath(path), format="png")
            return path

        # 1단계: 부팅 메뉴
        start, text = time.time(), ""
        while time.time() - start < menu_timeout:
            time.sleep(3)
            if proc.poll() is not None:
                raise RuntimeError("QEMU가 먼저 꺼졌습니다. qemu.log를 보세요.")
            text = ocr(screenshot())
            if MENU_TEXT.search(text):
                break
        else:
            shutil.copy(shot, os.path.join(out, "final.png"))
            log("마지막 화면에서 읽은 글자:\n" + text.strip())
            raise RuntimeError(f"{menu_timeout}초 안에 부팅 메뉴(\"Live system\")가 보이지 않았습니다.")
        shutil.copy(shot, os.path.join(out, "menu.png"))
        log(f"1단계 통과: 부팅 메뉴가 {time.time() - start:.0f}초 만에 보였습니다.")
        log("메뉴에서 읽은 글자:\n" + "\n".join(l for l in text.splitlines() if l.strip()))

        # 2단계: 첫 줄(기본 선택) 그대로 엔터 → 라이브 시스템
        qmp.cmd("send-key", keys=[{"type": "qcode", "data": "ret"}])
        start = time.time()
        found = None
        while time.time() - start < boot_timeout:
            time.sleep(5)
            if proc.poll() is not None:
                raise RuntimeError("QEMU가 먼저 꺼졌습니다. qemu.log를 보세요.")
            found = dhcp_from_guest(pcap)
            if found:
                break
        screenshot(os.path.join(out, "final.png"))
        if not found:
            raise RuntimeError(f"엔터 후 {boot_timeout}초 안에 라이브 시스템이 네트워크를 켜지 않았습니다 "
                               "(DHCP 요청 없음). final.png를 보세요.")
        log(f"2단계 통과: {time.time() - start:.0f}초 만에 라이브 시스템이 올라왔습니다 ({found}).")

        # 3단계: 바탕 화면 (2단계와 같은 시간 한도 안에서)
        level = 0.0
        while time.time() - start < boot_timeout:
            time.sleep(10)
            level = brightness(screenshot())
            if level >= DESKTOP_BRIGHTNESS:
                break
        else:
            shutil.copy(shot, os.path.join(out, "final.png"))
            raise RuntimeError(f"엔터 후 {boot_timeout}초 안에 바탕 화면이 보이지 않았습니다 "
                               f"(화면 밝기 {level:.2f}). final.png를 보세요.")
        # 작업 표시줄·아이콘이 다 그려질 시간을 조금 주고 남긴다.
        time.sleep(15)
        screenshot(os.path.join(out, "desktop.png"))
        log(f"3단계 통과: 엔터 후 {time.time() - start:.0f}초 만에 바탕 화면이 보였습니다.")

        if a.guest_test:
            guest_stage(qmp, proc, serial, a.guest_timeout, screenshot, out)
        if a.disk and a.disk_menu:
            proc.kill()
            proc.wait()
            disk_menu_stage(a.disk, a.firmware, a.disk_menu, out, kvm)
        ok = True
    except Exception as e:  # noqa: BLE001
        log(f"실패 ({name}): {e}")
    finally:
        proc.kill()
        proc.wait()
        for f in ("screen.png", "qmp.sock"):
            try:
                os.remove(os.path.join(out, f))
            except FileNotFoundError:
                pass
    log(f"결과 {name}: {'성공' if ok else '실패'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
