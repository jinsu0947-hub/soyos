#!/usr/bin/python3
"""윈도7과 함께 쓰기 시험 — 옛 BIOS로 켠 SOYOS ISO(체험 모드) 안에서 root로 돈다.

바깥(boot-test.py --disk)이 가짜 윈도7 디스크를 붙여 준다(build/fake-windows7-disk.py, 일련번호 SOYOSWIN7):
MBR 표, 1번 칸 NTFS "System Reserved"(bootmgr·Boot/BCD), 2번 칸 NTFS "Windows", 나머지는 빈 자리.
줄마다 직렬 포트(/dev/ttyS0)에도 써서 바깥이 serial.log로 결과를 읽는다.
마지막 줄: "SOYOS-TEST-RESULT: PASS" 또는 "SOYOS-TEST-RESULT: FAIL".

보는 것
  체험 모드   os-prober·ntfs-3g가 있고, os-prober가 디스크의 윈도7을 찾는지(설치기 "옆에 설치"가 쓰는 것)
  설치        빈 자리에 SOYOS 칸을 만들고, 설치기(Calamares)의 설치 단계 중 부트로더에 닿는 것을
              설치기와 같은 순서·같은 코드로 돌린다:
                unpackfs(라이브 원본 복사) → sources-media → bootloader-config(데비안 도우미)
                → grubcfg·bootloader(Calamares의 Python 단계를 가짜 libcalamares로) → packages(라이브 패키지 지우기)
                → sources-media-unmount
              옛 BIOS에서 Calamares 파티션 화면은 부트로더 자리를 "고른 디스크"(여기서는 윈도 디스크)로 정한다
              (Calamares 3.3.14 ChoicePage.cpp). 그래서 bootLoader.installPath를 그 디스크로 준다.
  결과        /etc/default/grub에 GRUB_DISABLE_OS_PROBER=false, 설치된 시스템에 os-prober·ntfs-3g,
              grub.cfg에 "Windows 7" 메뉴, 디스크 MBR에 GRUB, 윈도 칸은 그대로인지
  복구 명령   일부러 망가뜨린 뒤(윈도 탐색 끄기, MBR 부트 코드 지우기) ROADMAP.md의 "윈도가 안 보일 때" 명령을
              그대로 돌려 다시 "Windows 7" 메뉴와 MBR의 GRUB이 돌아오는지
Calamares 화면 클릭과 initramfs 만들기는 하지 않는다. 바깥은 이 시험이 끝난 뒤 디스크만으로 켜서
GRUB 메뉴에 "Windows 7"이 보이는지 화면으로 한 번 더 본다.
"""
import glob
import importlib.util
import os
import re
import subprocess
import sys
import time
import traceback
import types

DISK_ID = "/dev/disk/by-id/ata-QEMU_HARDDISK_SOYOSWIN7"
# 데비안 도우미는 'calamares'가 든 proc 마운트로 설치 대상을 찾는다(mount | grep proc | grep calamares).
ROOT = "/tmp/calamares-root-soyostest"
RESCUE = "/tmp/soyos-rescue"   # 복구 명령의 /mnt 자리(/mnt에는 시험용 CD가 붙어 있다)
HELPERS = "/usr/share/calamares/helpers"
WIN_MENU = re.compile(r"^menuentry ['\"]Windows 7", re.M)

try:
    SERIAL = open("/dev/ttyS0", "w")
except OSError:
    SERIAL = None
FAILED = []


def log(msg):
    for line in str(msg).splitlines() or [""]:
        print(line, flush=True)
        if SERIAL:
            SERIAL.write("SOYOS-TEST: " + line + "\n")
            SERIAL.flush()


def sh(cmd, check=False, timeout=1800, **kw):
    e = dict(os.environ, LC_ALL="C.UTF-8", DEBIAN_FRONTEND="noninteractive")
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e, **kw)
    if check and r.returncode != 0:
        raise AssertionError(f"{' '.join(cmd)} → {r.returncode}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")
    return r


def step(name):
    def deco(fn):
        log(f"--- {name}")
        t = time.time()
        try:
            fn()
            log(f"통과: {name} ({time.time() - t:.0f}초)")
        except Exception as e:  # noqa: BLE001
            FAILED.append(name)
            log(f"실패: {name}\n{e}\n{traceback.format_exc()[-1500:]}")
        return fn
    return deco


def disk():
    return os.path.realpath(DISK_ID)


def part(n):
    return disk() + str(n)


def mbr_has_grub():
    with open(disk(), "rb") as f:
        return b"GRUB" in f.read(440)


def active_value(path, key):
    """셸 설정 파일에서 주석이 아닌 마지막 key= 값."""
    val = None
    for line in open(path):
        m = re.match(rf"\s*{key}=(.*)$", line)
        if m:
            val = m.group(1).strip().strip("'\"")
    return val


# ------------------------------------------------------------ Calamares 설정·Python 단계

def load_conf(name):
    """Calamares가 읽는 순서대로 설정 파일을 찾는다: /etc/calamares/modules → /usr/share/calamares/modules.
    없으면 Calamares처럼 빈 설정으로 돌린다(Calamares 3.3.14 Module::loadConfigurationFile: 경고만 남김).
    데비안 calamares 꾸러미는 기본 설정 파일을 깔지 않아, 예를 들어 grubcfg는 빈 설정(코드 안 기본값)으로 돈다."""
    for d in ("/etc/calamares/modules", "/usr/share/calamares/modules"):
        p = os.path.join(d, name + ".conf")
        if os.path.exists(p):
            return p, parse_yaml(open(p).read())
    return "(없음 → 빈 설정)", {}


def parse_yaml(text):
    try:
        import yaml
        return yaml.safe_load(text) or {}
    except ImportError:
        pass
    # python3-yaml이 없을 때: 이 단계들이 쓰는 꼴(최상위 key: 값, [목록], 한 단계 들여쓴 사전)만 읽는다.
    conf, cur = {}, None

    def scalar(v):
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            return [scalar(x) for x in v[1:-1].split(",") if x.strip()]
        if v.lower() in ("true", "false"):
            return v.lower() == "true"
        if re.fullmatch(r"-?\d+", v):
            return int(v)
        return v.strip("\"'")
    for line in text.splitlines():
        line = re.sub(r"\s+#.*$", "", line) if not line.lstrip().startswith("#") else ""
        if not line.strip() or line.strip() == "---":
            continue
        m = re.match(r"^(\s*)([A-Za-z_][\w-]*)\s*:\s*(.*)$", line)
        if not m:
            continue
        indent, k, v = m.groups()
        if indent and isinstance(cur, dict):
            cur[k] = scalar(v)
        elif not indent:
            if v.strip():
                conf[k], cur = scalar(v), None
            else:
                conf[k] = cur = {}
    return conf


def module_main(name):
    found = glob.glob(f"/usr/lib/*/calamares/modules/{name}/main.py") + \
        glob.glob(f"/usr/lib/calamares/modules/{name}/main.py")
    assert found, f"Calamares {name} 단계(main.py)를 찾지 못함"
    return found[0]


def run_calamares_module(name, gs):
    conf_path, conf = load_conf(name)
    log(f"  {name}: {module_main(name)}, 설정 {conf_path}")

    def target_env_call(cmd, stdin=None, timeout=0):
        r = sh(["chroot", ROOT, *cmd], timeout=1800)
        out = (r.stdout + r.stderr).strip()
        if out:
            log("    " + out[-1500:].replace("\n", "\n    "))
        return r.returncode

    def check_target_env_call(cmd, stdin=None, timeout=0):
        log("  $ " + " ".join(cmd))
        rc = target_env_call(cmd)
        if rc != 0:
            raise subprocess.CalledProcessError(rc, cmd)
        return 0

    def target_env_process_output(cmd, *a, **kw):
        return check_target_env_call(cmd)

    class GS:
        def contains(self, k):
            return k in gs

        def value(self, k):
            return gs.get(k)

        def insert(self, k, v):
            gs[k] = v

    utils = types.ModuleType("libcalamares.utils")
    utils.debug = lambda m: log("    [debug] " + str(m))
    utils.warning = lambda m: log("    [warn] " + str(m))
    utils.target_env_call = target_env_call
    utils.check_target_env_call = check_target_env_call
    utils.target_env_process_output = target_env_process_output
    utils.gettext_path = lambda: None
    utils.gettext_languages = lambda: []
    lib = types.ModuleType("libcalamares")
    lib.utils = utils
    lib.globalstorage = GS()
    lib.job = types.SimpleNamespace(configuration=conf, setprogress=lambda p: None)
    sys.modules["libcalamares"] = lib
    sys.modules["libcalamares.utils"] = utils
    spec = importlib.util.spec_from_file_location(f"calamares_{name}", module_main(name))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    result = mod.run()
    assert result is None, f"{name} 단계가 실패를 돌려줌 → 설치가 멈춤: {result!r}"


def helper(*args):
    """데비안 설정의 'process' 단계(셸 도우미)를 Calamares처럼 부른다."""
    log("  $ " + " ".join(args))
    r = sh(list(args), timeout=1800)
    out = (r.stdout + r.stderr).strip()
    if out:
        log("    " + out[-2000:].replace("\n", "\n    "))
    assert r.returncode == 0, f"{args[0]} → {r.returncode} (설치가 멈춤)"


def mount_target_extras(root):
    """Calamares mount 단계의 추가 마운트(데비안 13 기본)와 같게."""
    for fs, src, dst in (("proc", "proc", "/proc"), ("sysfs", "sys", "/sys"), ("devtmpfs", "udev", "/dev"),
                         ("tmpfs", "tmpfs", "/run")):
        sh(["mount", "-t", fs, src, root + dst], check=True)
    os.makedirs(root + "/run/udev", exist_ok=True)
    sh(["mount", "--bind", "/run/udev", root + "/run/udev"], check=True)


def umount_all(root):
    if os.path.ismount(root):
        sh(["umount", "-R", root], check=True)


def remove_list():
    """설치기 packages 단계가 지우는 라이브 패키지(remove 목록). try_remove는 없어도 넘어가는 것이라 뺀다."""
    _, conf = load_conf("packages")
    pkgs = []
    for op in conf.get("operations") or []:
        pkgs += op.get("remove", []) if isinstance(op, dict) else []
    if pkgs:
        return pkgs
    # yaml 없이 읽었을 때: 목록 꼴은 위 파서가 못 읽으므로 글자로 찾는다.
    text = open("/etc/calamares/modules/packages.conf").read()
    block = re.search(r"-\s*remove:\s*\n((?:\s+-\s*'[^']+'\s*\n)+)", text)
    return re.findall(r"'([^']+)'", block.group(1))


# ------------------------------------------------------------ 시험

def main():
    log("SOYOS-TEST-START")

    @step("옛 BIOS로 켜졌고 가짜 윈도7 디스크가 붙어 있는지")
    def _():
        assert not os.path.exists("/sys/firmware/efi"), "UEFI로 켜졌다. 이 시험은 옛 BIOS용"
        assert os.path.exists(DISK_ID), f"{DISK_ID} 없음"
        log(sh(["lsblk", "-o", "NAME,SIZE,FSTYPE,LABEL,PARTTYPE", disk()], check=True).stdout)
        assert sh(["blkid", "-o", "value", "-s", "LABEL", part(1)]).stdout.strip() == "System Reserved"

    @step("체험 모드: os-prober·ntfs-3g가 있고 윈도7을 찾는다")
    def _():
        for prog in ("os-prober", "ntfs-3g"):
            assert sh(["which", prog]).returncode == 0, f"{prog}가 ISO에 없다"
        out = sh(["os-prober"], check=True).stdout
        log("  os-prober: " + (out.strip() or "(아무것도 못 찾음)"))
        assert f"{part(1)}:Windows 7" in out, "os-prober가 윈도7을 찾지 못함"

    gs = {}

    @step("설치: 빈 자리에 SOYOS 칸 만들고 설치기의 부트로더 단계들을 같은 순서로 돌리기")
    def _():
        umount_all(ROOT)
        # 파티션: "옆에 설치"처럼 윈도 칸은 건드리지 않고 빈 자리에 ext4 하나
        sh(["sfdisk", "-q", "--append", disk()], check=True, input=",,L\n")
        sh(["partx", "-u", disk()])
        sh(["udevadm", "settle"])
        root_part = part(3)
        sh(["mkfs.ext4", "-q", "-F", "-L", "SOYOS", root_part], check=True)
        os.makedirs(ROOT, exist_ok=True)
        sh(["mount", root_part, ROOT], check=True)
        uuid = sh(["blkid", "-o", "value", "-s", "UUID", root_part], check=True).stdout.strip()
        # unpackfs: 라이브 원본(squashfs)을 그대로 복사
        lower = sh(["findmnt", "-n", "-o", "TARGET", "-t", "squashfs"], check=True).stdout.split()[0]
        t = time.time()
        sh(["cp", "-a", lower + "/.", ROOT], check=True, timeout=3600)
        log(f"  라이브 원본 복사 {time.time() - t:.0f}초")
        mount_target_extras(ROOT)
        with open(ROOT + "/etc/fstab", "w") as f:
            f.write(f"UUID={uuid} / ext4 defaults 0 1\n")

        gs.update({
            "firmwareType": "bios",
            "rootMountPoint": ROOT,
            "bootLoader": {"installPath": disk()},
            "partitions": [{"device": root_part, "mountPoint": "/", "fs": "ext4", "fsName": "ext4",
                            "uuid": uuid, "claimed": True}],
            "branding": {"bootloaderEntryName": "Debian"},
        })
        helper(HELPERS + "/calamares-sources-media")
        helper(HELPERS + "/calamares-bootloader-config")
        run_calamares_module("grubcfg", gs)
        run_calamares_module("bootloader", gs)
        pkgs = remove_list()
        log("  packages: " + " ".join(pkgs))
        for cmd in (["apt-get", "--purge", "-q", "-y", "remove", *pkgs],
                    ["apt-get", "--purge", "-q", "-y", "autoremove"]):
            r = sh(["chroot", ROOT, *cmd], timeout=1800)
            assert r.returncode == 0, f"{' '.join(cmd)} → {r.returncode}\n{r.stderr[-1500:]}"
        helper(HELPERS + "/calamares-sources-media", "-u")

    @step("결과: 윈도 탐색이 켜져 있고 GRUB 메뉴에 Windows 7, MBR에 GRUB")
    def _():
        val = active_value(ROOT + "/etc/default/grub", "GRUB_DISABLE_OS_PROBER")
        log(f"  /etc/default/grub GRUB_DISABLE_OS_PROBER={val}")
        assert val == "false", "설치된 시스템에서 윈도 탐색이 꺼져 있다"
        for p in ("os-prober", "ntfs-3g", "grub-pc"):
            r = sh(["chroot", ROOT, "dpkg-query", "-W", "-f=${Status}", p])
            assert r.stdout.strip() == "install ok installed", f"설치된 시스템에 {p} 없음: {r.stdout}{r.stderr}"
        cfg = open(ROOT + "/boot/grub/grub.cfg").read()
        entries = re.findall(r"^menuentry ['\"]([^'\"]+)", cfg, re.M)
        log("  grub.cfg 메뉴: " + " | ".join(entries))
        assert WIN_MENU.search(cfg), "grub.cfg에 Windows 7 메뉴가 없다"
        assert mbr_has_grub(), f"{disk()} MBR에 GRUB이 없다(부트로더가 다른 곳에 깔림)"
        log(sh(["sfdisk", "-l", disk()], check=True).stdout)
        fs = [sh(["blkid", "-o", "value", "-s", k, part(1)], check=True).stdout.strip() for k in ("TYPE", "LABEL")]
        assert fs == ["ntfs", "System Reserved"], f"윈도 칸이 바뀌었다: {fs}"
        assert f"{part(1)}:Windows 7" in sh(["os-prober"], check=True).stdout, "설치 뒤 윈도7을 찾지 못함"

    @step("복구 명령(ROADMAP.md): 윈도 탐색을 끄고 MBR을 지운 뒤 다시 살리기")
    def _():
        # 망가뜨리기: 윈도 탐색 끄기 + grub.cfg 다시 만들기 + MBR 부트 코드(파티션 표 앞 440바이트) 지우기
        sh(["sed", "-i", "s/^GRUB_DISABLE_OS_PROBER=.*/GRUB_DISABLE_OS_PROBER=true/", ROOT + "/etc/default/grub"],
           check=True)
        sh(["chroot", ROOT, "update-grub"], check=True)
        assert not WIN_MENU.search(open(ROOT + "/boot/grub/grub.cfg").read())
        umount_all(ROOT)
        with open(disk(), "r+b") as f:
            f.write(b"\0" * 440)
            f.flush()
            os.fsync(f.fileno())
        assert not mbr_has_grub()
        log("  망가뜨림: 윈도 메뉴 없음, MBR 부트 코드 없음")

        text = open("/mnt/ROADMAP.md").read()
        m = re.search(r"<!-- 윈도 복구 명령 시작 -->\s*```sh\n(.*?)```\s*<!-- 윈도 복구 명령 끝 -->", text, re.S)
        assert m, "ROADMAP.md에서 복구 명령을 찾지 못함"
        script = m.group(1)
        # 사용자 PC의 예(/dev/sda·/dev/sda3·/mnt)를 이 가상 PC의 값으로
        script = script.replace("/dev/sda3", part(3)).replace("/dev/sda", disk()).replace("/mnt", RESCUE)
        os.makedirs(RESCUE, exist_ok=True)
        log("  복구 명령:\n" + script)
        r = sh(["sh", "-e", "-c", script], timeout=1800)
        log("    " + (r.stdout + r.stderr).strip()[-2500:].replace("\n", "\n    "))
        assert r.returncode == 0, f"복구 명령 실패 → {r.returncode}"

        sh(["mount", "-o", "ro", part(3), ROOT], check=True)
        try:
            cfg = open(ROOT + "/boot/grub/grub.cfg").read()
            assert active_value(ROOT + "/etc/default/grub", "GRUB_DISABLE_OS_PROBER") == "false"
        finally:
            umount_all(ROOT)
        assert WIN_MENU.search(cfg), "복구 뒤에도 grub.cfg에 Windows 7 메뉴가 없다"
        assert mbr_has_grub(), "복구 뒤에도 MBR에 GRUB이 없다"

    @step("디스크 정리(바깥이 이 디스크로 다시 켠다)")
    def _():
        umount_all(ROOT)
        sh(["sync"])
        sh(["blockdev", "--flushbufs", disk()])

    log("실패한 항목: " + (", ".join(FAILED) if FAILED else "없음"))
    log("SOYOS-TEST-RESULT: " + ("FAIL" if FAILED else "PASS"))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        log(traceback.format_exc())
        log("SOYOS-TEST-RESULT: FAIL")
