#!/usr/bin/python3
"""상시 가동 도우미 시험 — 부팅한 SOYOS ISO(체험 모드) 안에서 root로 돈다.

boot-test.py --guest-test 가 시험용 CD(이 폴더)를 붙여 켜고, 바탕 화면에서 터미널을 열어 run.sh를 부른다.
줄마다 직렬 포트(/dev/ttyS0)에도 써서 바깥이 serial.log로 결과를 읽는다.
마지막 줄: "SOYOS-TEST-RESULT: PASS" 또는 "SOYOS-TEST-RESULT: FAIL".

보는 것 (ROADMAP.md "상시 가동 도우미"):
  기본 보호   방화벽(들어오는 연결 차단, tailscale0 허용)·보안 저장소만 자동 업데이트가 처음부터 켜져 있는지
  감시 목록   /etc/soyos-always-on/watch.d/*.conf에 적힌 서비스가 점검표에 한 줄씩 ✔/✖로 나오는지(비면 ―)
  적용        [상시 가동으로 바꾸기] → 점검표 ✔/―, 실제 설정 파일·타이머, 흔적 파일(/var/lib/soyos-always-on/applied)
  ✖와 다시 적용  설정 하나를 망가뜨리면 ✖와 이유가 뜨고, [다시 적용]으로 ✔가 되는지
  되돌리기    전체 되돌리기 뒤 점검표가 처음과 같은지, 흔적이 사라지는지, 다른 프로그램의 설정
              (자동 시작 서비스·설정 조각·방화벽 규칙·감시 목록)은 그대로인지, 항목별 되돌리기
  설치기      질문 화면·적용 단계가 Calamares에 문제없이 올라오는지, "예"/"아니요"/오류 때 설치된 시스템(chroot)에
              무엇이 적용되는지 (Calamares의 Python 단계를 가짜 libcalamares로 그대로 돌린다)
  화면        도우미 창이 만들어지는지
  Tailscale   공식 저장소에서 서명 확인 → 설치 → 점검표(로그인 필요 ✖) → 전체 되돌리기에도 남음 → [지우기](인터넷 필요)
뚜껑·배터리·실제 온도는 가상 PC에 없어 볼 수 없다. 실제 PC에서 볼 것은 ROADMAP.md에 따로 적었다.
"""
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import traceback
import types

H = "/usr/libexec/soyos-always-on"
GUI = "/usr/bin/soyos-always-on"
CAL_MODULE = "/usr/lib/calamares/modules/soyos-always-on/main.py"
LIVE_USER = "soyos"
X_ENV = {"DISPLAY": ":0", "XAUTHORITY": f"/home/{LIVE_USER}/.Xauthority"}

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


def sh(cmd, check=False, timeout=600, env=None, **kw):
    e = dict(os.environ, LC_ALL="C.UTF-8")
    if env:
        e.update(env)
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e, **kw)
    if check and r.returncode != 0:
        raise AssertionError(f"{' '.join(cmd)} → {r.returncode}\n{r.stdout[-800:]}\n{r.stderr[-800:]}")
    return r


def helper(*args, expect=0):
    r = sh([H, *args, "--allow-live"])
    if expect is not None and r.returncode != expect:
        raise AssertionError(f"soyos-always-on {' '.join(args)} → 종료 코드 {r.returncode} (기대 {expect})\n"
                             f"{r.stderr[-1500:]}")
    return r


def status():
    r = sh([H, "status"], check=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


def states(st=None):
    return {i["id"]: i["state"] for i in (st or status())["items"]}


def expect_states(want, st=None):
    st = st or status()
    got = states(st)
    bad = {k: (got.get(k), v) for k, v in want.items() if got.get(k) != v}
    if bad:
        rows = "\n".join(f"  {i['id']}: {i['state']} {i['detail']} {i['reason']}" for i in st["items"])
        raise AssertionError(f"점검표가 기대와 다름 (실제, 기대): {bad}\n{rows}")
    return st


def wait_for(fn, timeout, what):
    end = time.time() + timeout
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(1)
    raise AssertionError(f"{timeout}초 안에 {what}")


def unit_prop(unit, prop):
    return sh(["systemctl", "show", "-P", prop, unit]).stdout.strip()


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


ITEM_IDS = ("firewall", "autoupdate", "lid", "sleep", "temp", "battery", "tailscale")
ALWAYS_ON_OK = {"firewall": "ok", "autoupdate": "ok", "lid": "ok", "sleep": "ok", "temp": "ok",
                "battery": "na", "tailscale": "na"}
INITIAL = {"firewall": "ok", "autoupdate": "ok", "lid": "na", "sleep": "na", "temp": "na",
           "battery": "na", "tailscale": "na", "watch": "na"}
TRACE_DIR = "/var/lib/soyos-always-on"
TRACE = TRACE_DIR + "/applied"
WATCH = "/etc/soyos-always-on/watch.d"
initial = {}

# 다른 프로그램(예: 집 서버 프로그램)이 자기 몫으로 만들어 두는 것들. 도우미의 되돌리기가 건드리면 안 된다.
OTHER_UNIT = "other-server.service"
OTHER_FILES = {
    "/etc/systemd/logind.conf.d/zz-other-server.conf": "# 다른 프로그램의 뚜껑 설정 (시험용, 내용 없음)\n",
    "/etc/systemd/sleep.conf.d/zz-other-server.conf": "# 다른 프로그램의 절전 설정 (시험용, 내용 없음)\n",
    "/etc/systemd/system/other-model.service.d/other.conf": "# 다른 프로그램의 모델 설정 (시험용)\n",
    WATCH + "/other-server.conf": "other-server.service\n",
}
OTHER_UFW = ["allow", "in", "on", "tailscale0", "to", "any", "port", "8765", "proto", "tcp", "comment", "other-server"]


def items_only(st=None):
    return {k: v for k, v in states(st).items() if k in ITEM_IDS}


def loose_trace_check():
    """다른 프로그램이 "도우미가 이미 적용됐다"고 볼 만한 흔적을 느슨하게 찾는다(신호 하나만 맞아도 참).
    아니요를 고른 SOYOS에서 거짓으로 참이 나오면 안 된다."""
    for d in ("/etc/soyos-always-on", TRACE_DIR):
        if os.path.isdir(d) and [n for n in os.listdir(d) if n != "watch.d"]:
            return f"{d}에 {os.listdir(d)}"
    for d in ("/etc/soyos", "/var/lib/soyos", "/usr/share/soyos", "/usr/lib/soyos"):
        if os.path.isdir(d):
            hit = [n for n in os.listdir(d) if re.search(r"always|server|상시|awake|alwayson", n, re.I)]
            if hit:
                return f"{d}에 {hit}"
    for d in ("/etc/systemd/logind.conf.d", "/etc/systemd/system"):
        if os.path.isdir(d):
            hit = [n for n in os.listdir(d) if re.search(r"soyos.*(always|server|awake|thermal|keepon)", n, re.I)]
            if hit:
                return f"{d}에 {hit}"
    return None


def trace_lines():
    try:
        return [l for l in open(TRACE).read().splitlines() if l and not l.startswith("#")]
    except FileNotFoundError:
        return None


def other_intact():
    for f, text in OTHER_FILES.items():
        assert os.path.exists(f) and open(f).read() == text, f"다른 프로그램의 파일이 바뀌거나 사라짐: {f}"
    assert sh(["systemctl", "is-active", OTHER_UNIT]).stdout.strip() == "active", "다른 프로그램의 서비스가 꺼짐"
    assert "8765/tcp on tailscale0" in sh(["ufw", "status"], check=True).stdout, "다른 프로그램의 방화벽 규칙이 사라짐"


def main():
    log("SOYOS-TEST-START 상시 가동 도우미")

    @step("ISO에 도우미 파일이 모두 들어 있음, '아니요' 상태에서 흔적이 없음")
    def _():
        for f in [H, GUI, "/usr/share/applications/soyos-always-on.desktop",
                  "/etc/xdg/autostart/soyos-always-on-firstrun.desktop",
                  "/usr/share/polkit-1/actions/kr.dongahcurrency.soyos.always-on.policy",
                  "/usr/lib/systemd/system/soyos-always-on-temp.timer",
                  "/usr/lib/systemd/system/soyos-always-on-temp.service",
                  "/usr/lib/systemd/system/soyos-always-on-battery.service",
                  "/etc/calamares/settings.conf", "/etc/calamares/modules/soyos-always-on-question.conf",
                  "/usr/lib/calamares/modules/soyos-always-on/module.desc", CAL_MODULE,
                  "/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-power-manager.xml"]:
            assert os.path.exists(f), f"없음: {f}"
        for f in (H, GUI):
            assert os.access(f, os.X_OK), f"실행 권한 없음: {f}"
        sh(["pkaction", "--action-id", "kr.dongahcurrency.soyos.always-on"], check=True)
        assert os.path.isdir(WATCH) and os.listdir(WATCH) == [], "감시 목록 폴더가 없거나 비어 있지 않음"
        assert os.listdir("/etc/soyos-always-on") == ["watch.d"], os.listdir("/etc/soyos-always-on")
        hit = loose_trace_check()
        assert hit is None, f"아무것도 적용하지 않았는데 흔적처럼 보이는 것: {hit}"

    @step("기본 보호: 방화벽이 켜져 있고 들어오는 연결을 막음, tailscale0은 허용")
    def _():
        v = sh(["ufw", "status", "verbose"], check=True).stdout
        log(v.strip())
        assert "Status: active" in v, "ufw가 꺼져 있음"
        assert "deny (incoming)" in v, "들어오는 연결 기본값이 차단이 아님"
        assert "allow (outgoing)" in v, "나가는 연결 기본값이 허용이 아님"
        for cmd, chain in ((["iptables"], "ufw-before-input"), (["ip6tables"], "ufw6-before-input")):
            rules = sh(cmd + ["-S", chain], check=True).stdout
            assert f"-A {chain} -i tailscale0 -j ACCEPT" in rules, f"{cmd[0]}에 tailscale0 허용이 없음\n{rules}"

    @step("기본 보호: 보안 업데이트만 자동 설치, 자동 재시작 없음")
    def _():
        dump = sh(["apt-config", "dump"], check=True).stdout
        assert 'APT::Periodic::Unattended-Upgrade "1";' in dump
        assert 'Unattended-Upgrade::Automatic-Reboot "false";' in dump
        pats = [l for l in dump.splitlines() if l.startswith("Unattended-Upgrade::Origins-Pattern:: ")]
        assert pats and all("label=Debian-Security" in l for l in pats), "\n".join(pats)
        assert sh(["systemctl", "is-enabled", "apt-daily-upgrade.timer"]).stdout.strip() == "enabled"

    @step("처음 점검표: 방화벽·자동 업데이트만 ✔, 나머지와 감시 목록은 ―")
    def _():
        st = expect_states(INITIAL)
        initial.update(items_only(st))
        log("\n".join(f"  {i['id']}: {i['state']} {i['detail']}" for i in st["items"]))
        r = sh(["runuser", "-u", LIVE_USER, "--", H, "status"], check=True)   # 관리자 권한 없이도 읽힘
        assert json.loads(r.stdout.strip().splitlines()[-1])["root"] is False

    @step("체험 모드에서는 바꾸지 않음 (--allow-live 없이)")
    def _():
        r = sh([H, "apply"])
        assert r.returncode == 5, f"종료 코드 {r.returncode}"
        assert items_only() == initial

    @step("감시 목록: watch.d/*.conf의 서비스마다 한 줄, 켜짐 ✔ / 꺼짐·없음·잘못된 이름 ✖")
    def _():
        sh(["systemd-run", "--unit=other-server", "--property=Restart=no", "sleep", "infinity"], check=True)
        for f, text in OTHER_FILES.items():
            os.makedirs(os.path.dirname(f), exist_ok=True)
            open(f, "w").write(text)
        sh(["systemctl", "daemon-reload"], check=True)
        sh(["ufw", *OTHER_UFW], check=True)
        st = expect_states({"watch:other-server.service": "ok", "firewall": "ok"})   # 다른 프로그램의 tailscale0 규칙은 ✖ 사유가 아님
        assert "watch" not in states(st)
        open(WATCH + "/more.conf", "w").write("# 주석과 빈 줄은 넘긴다\n\nmissing-thing.service\nbad name;rm\n")
        open(WATCH + "/ignored.txt", "w").write("not-read.service\n")     # .conf가 아니면 읽지 않는다
        st = expect_states({"watch:other-server.service": "ok", "watch:missing-thing.service": "fail",
                            "watch:bad name;rm": "fail"})
        assert "watch:not-read.service" not in states(st)
        for i in st["items"]:
            if i["id"].startswith("watch:"):
                log(f"  {i['state']} {i['name']} — {i['detail']} {i['reason']}")
        os.remove(WATCH + "/more.conf")
        os.remove(WATCH + "/ignored.txt")
        sh(["systemctl", "stop", OTHER_UNIT], check=True)
        st = expect_states({"watch:other-server.service": "fail"})
        log("  꺼졌을 때: " + next(i["reason"] for i in st["items"] if i["id"] == "watch:other-server.service"))
        sh(["systemd-run", "--unit=other-server", "--property=Restart=no", "sleep", "infinity"], check=True)
        expect_states({"watch:other-server.service": "ok"})
        other_intact()

    @step("상시 가동으로 바꾸기 → 점검표 ✔, 흔적 파일")
    def _():
        helper("apply", "--user", LIVE_USER)
        st = expect_states(ALWAYS_ON_OK)
        log("\n".join(f"  {i['id']}: {i['state']} {i['detail']}" for i in st["items"]))
        text = open("/etc/systemd/logind.conf.d/soyos-always-on.conf").read()
        for k in ("HandleLidSwitch=ignore", "HandleLidSwitchExternalPower=ignore", "HandleLidSwitchDocked=ignore"):
            assert k in text, k
        text = open("/etc/systemd/sleep.conf.d/soyos-always-on.conf").read()
        for k in ("AllowSuspend=no", "AllowHibernation=no", "AllowSuspendThenHibernate=no", "AllowHybridSleep=no"):
            assert k in text, k
        assert sh(["systemctl", "is-active", "soyos-always-on-temp.timer"]).stdout.strip() == "active"
        assert trace_lines() == ["lid", "sleep", "temp"], trace_lines()
        assert os.listdir(TRACE_DIR) == ["applied"], os.listdir(TRACE_DIR)
        assert os.listdir("/etc/soyos-always-on") == ["watch.d"]
        assert loose_trace_check(), "적용했는데 흔적이 보이지 않음"
        assert st["trace"] == ["lid", "sleep", "temp"]

    @step("절전이 정말 막혔는지 (CanSuspend=no, systemctl suspend 거절)")
    def _():
        r = sh(["busctl", "call", "org.freedesktop.login1", "/org/freedesktop/login1",
                "org.freedesktop.login1.Manager", "CanSuspend"])
        log(f"CanSuspend → {r.stdout.strip()}")
        assert r.stdout.strip() in ('s "no"', 's "na"'), r.stdout   # 설정으로 막으면 "no"(2026-12-11 확인)
        r = sh(["systemctl", "suspend"], timeout=60)
        log(f"systemctl suspend → {r.returncode} {r.stderr.strip()}")
        assert r.returncode != 0, "절전 요청이 받아들여졌음"

    @step("온도 검사 한 번 (가상 PC에는 센서가 없을 수 있음)")
    def _():
        log(helper("temp-check").stdout.strip() or "(출력 없음)")
        sh(["systemctl", "start", "soyos-always-on-temp.service"], check=True)

    @step("포트 열기·닫기, 다른 프로그램이 연 규칙은 닫지 않음")
    def _():
        helper("port-open", "8099/tcp")
        assert "8099/tcp" in sh(["ufw", "status"], check=True).stdout
        expect_states({"firewall": "ok"})
        r = helper("port-close", "8765/tcp", expect=2)
        log("  다른 프로그램의 포트 닫기 거절: " + r.stderr.strip())
        other_intact()

    @step("방화벽 포트가 목록과 다르면 ✖")
    def _():
        sh(["ufw", "allow", "9999/tcp"], check=True)        # 도우미 몰래 연 포트
        st = expect_states({"firewall": "fail"})
        log("  " + next(i for i in st["items"] if i["id"] == "firewall")["reason"])
        sh(["ufw", "delete", "allow", "9999/tcp"], check=True)
        expect_states({"firewall": "ok"})

    @step("설정이 망가지면 ✖와 이유 → [다시 적용]으로 ✔")
    def _():
        os.remove("/etc/systemd/logind.conf.d/soyos-always-on.conf")
        os.remove("/etc/systemd/sleep.conf.d/soyos-always-on.conf")
        sh(["systemctl", "stop", "soyos-always-on-temp.timer"], check=True)
        st = expect_states({"lid": "fail", "sleep": "fail", "temp": "fail"})
        for i in st["items"]:
            if i["state"] == "fail" and i["id"] in ITEM_IDS:
                assert i["reason"], f"{i['id']}: 이유가 비었음"
                log(f"  ✖ {i['id']}: {i['reason']}")
        for item in ("lid", "sleep", "temp"):
            helper("enable", item)
        expect_states(ALWAYS_ON_OK)

    @step("도우미 창이 만들어짐 (soyos-always-on --check)")
    def _():
        env = ["env", *[f"{k}={v}" for k, v in X_ENV.items()]]
        r = sh(["runuser", "-u", LIVE_USER, "--", *env, GUI, "--check"], timeout=60)
        log((r.stdout + r.stderr).strip()[-600:])
        assert r.returncode == 0
        r = sh(["runuser", "-u", LIVE_USER, "--", *env, GUI, "--first-run"], timeout=20)
        assert r.returncode == 0, "체험 모드 첫 실행은 창 없이 끝나야 함"

    @step("전체 되돌리기 → 점검표가 처음과 같음, 흔적 사라짐, 다른 프로그램 설정은 그대로")
    def _():
        helper("revert", "all")
        st = status()
        assert items_only(st) == initial, f"처음 {initial}\n지금 {items_only(st)}"
        for f in ("/etc/systemd/logind.conf.d/soyos-always-on.conf", "/etc/systemd/sleep.conf.d/soyos-always-on.conf",
                  TRACE):
            assert not os.path.exists(f), f"남음: {f}"
        assert sh(["systemctl", "is-enabled", "soyos-always-on-temp.timer"]).stdout.strip() == "disabled"
        assert "8099" not in sh(["ufw", "status"], check=True).stdout
        assert not glob.glob("/var/lib/soyos-always-on-state/backup/*.json"), "되돌리기 기록이 남음"
        assert all(not i["revertable"] for i in st["items"])
        assert not os.path.isdir(TRACE_DIR) or os.listdir(TRACE_DIR) == []
        hit = loose_trace_check()
        assert hit is None, f"되돌렸는데 흔적처럼 보이는 것: {hit}"
        other_intact()
        expect_states({"watch:other-server.service": "ok"})

    @step("항목별 끄기·되돌리기 (방화벽·자동 업데이트·뚜껑)")
    def _():
        helper("disable", "firewall")
        assert "Status: inactive" in sh(["ufw", "status"]).stdout
        expect_states({"firewall": "na"})
        helper("revert", "firewall")
        assert "Status: active" in sh(["ufw", "status"]).stdout
        helper("disable", "autoupdate")
        assert 'APT::Periodic::Unattended-Upgrade "0";' in sh(["apt-config", "dump"]).stdout
        expect_states({"autoupdate": "na"})
        helper("revert", "autoupdate")
        helper("enable", "lid")
        expect_states({"lid": "ok"})
        assert trace_lines() == ["lid"]
        helper("revert", "lid")
        assert trace_lines() is None
        assert items_only() == initial
        other_intact()

    @step("설치기: 질문 화면과 적용 단계가 Calamares에 올라옴")
    def _():
        env_x = ["env", *[f"{k}={v}" for k, v in X_ENV.items()]]
        sh(["runuser", "-u", LIVE_USER, "--", *env_x, "xhost", "+SI:localuser:root"])
        sh(["rm", "-rf", "/root/.cache/calamares"])
        env = dict(os.environ, HOME="/root", XDG_RUNTIME_DIR="/tmp/xdg-root", **X_ENV)
        os.makedirs("/tmp/xdg-root", mode=0o700, exist_ok=True)
        p = subprocess.Popen(["calamares", "-d"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
        logf = "/root/.cache/calamares/session.log"
        try:
            wait_for(lambda: os.path.exists(logf) and "Loaded PackageChooser" in open(logf, errors="replace").read(),
                     90, "Calamares가 질문 화면(packagechooser)을 올리지 않음")
            time.sleep(10)
        finally:
            p.terminate()
            try:
                p.wait(20)
            except subprocess.TimeoutExpired:
                p.kill()
        text = open(logf, errors="replace").read()
        bad = [l for l in text.splitlines()
               if any(s in l for s in ("loading FAILED", "not found in module search paths", "cannot be created",
                                       "Initialization Failed", "before it in sequence", "Missing variables"))]
        log("\n".join([l for l in text.splitlines() if "PackageChooser" in l or "soyos" in l.lower()][-12:]))
        assert not bad, "Calamares 기록에 오류:\n" + "\n".join(bad[-10:])
        assert "Loaded PackageChooser with 2 entries" in text
        # 적용 단계(soyos-always-on, Python)는 시작할 때 다른 모듈과 함께 찾아 올린다. 못 찾으면 위 오류 줄에 걸린다.
        # 스크립트 자체는 설치 때 돌므로 다음 시험에서 그대로 실행해 본다.

    @step("설치기: '예'/'아니요'/오류 때 설치된 시스템(chroot)에 적용되는 것")
    def _():
        calamares_chroot_test()

    @step("Tailscale: 공식 저장소에서 서명 확인 → 설치 → 로그인 필요 ✖ → 전체 되돌리기에도 남음 → [지우기]")
    def _():
        r = helper("tailscale-install", "--user", LIVE_USER, expect=None)
        log(r.stderr.strip()[-1500:])
        assert r.returncode == 0, f"설치 실패 (종료 코드 {r.returncode})"
        assert os.path.exists("/etc/apt/sources.list.d/soyos-always-on-tailscale.list")
        assert os.path.exists("/usr/share/keyrings/soyos-always-on-tailscale.gpg")
        log(sh(["tailscale", "version"], check=True).stdout.strip())
        st = expect_states({"tailscale": "fail", "firewall": "ok"})
        ts = next(i for i in st["items"] if i["id"] == "tailscale")
        log(f"  ✖ tailscale: {ts['detail']} — {ts['reason']}")
        assert trace_lines() == ["tailscale"], trace_lines()
        helper("revert", "all")      # Tailscale은 되돌리기 대상이 아니다(다른 프로그램도 쓸 수 있음)
        assert "install ok installed" in sh(["dpkg-query", "-W", "-f=${Status}", "tailscale"]).stdout
        helper("disable", "tailscale")
        assert "install ok installed" not in sh(["dpkg-query", "-W", "-f=${Status}", "tailscale"]).stdout
        assert not os.path.exists("/etc/apt/sources.list.d/soyos-always-on-tailscale.list")
        assert not os.path.exists("/usr/share/keyrings/soyos-always-on-tailscale.gpg")
        assert trace_lines() is None
        other_intact()

    @step("마지막: 다른 프로그램 설정을 치우면 점검표가 처음과 같음")
    def _():
        sh(["systemctl", "stop", OTHER_UNIT])
        sh(["ufw", "delete", *OTHER_UFW[:-2]])
        for f in OTHER_FILES:
            os.remove(f)
        st = status()
        assert states(st) == INITIAL, f"처음 {INITIAL}\n지금 {states(st)}"

    log(f"실패한 시험: {', '.join(FAILED)}" if FAILED else "모든 시험 통과")
    log("SOYOS-TEST-RESULT: " + ("FAIL" if FAILED else "PASS"))


# ------------------------------------------------------------------ 설치기 chroot 시험

def new_target(root):
    """라이브 시스템의 원본(squashfs) 위에 쓰기 가능한 층을 얹어 '설치된 시스템'을 흉내 낸다.
    Calamares도 squashfs를 그대로 복사해 설치하므로 같은 파일에서 시작한다."""
    lower = sh(["findmnt", "-n", "-o", "TARGET", "-t", "squashfs"], check=True).stdout.split()[0]
    base = os.path.dirname(root)
    sh(["umount", "-R", base])
    os.makedirs(base, exist_ok=True)
    sh(["mount", "-t", "tmpfs", "tmpfs", base], check=True)
    for d in ("upper", "work", "root"):
        os.makedirs(os.path.join(base, d))
    sh(["mount", "-t", "overlay", "overlay", "-o",
        f"lowerdir={lower},upperdir={base}/upper,workdir={base}/work", root], check=True)
    # Calamares mount.conf와 같게: proc, sys, dev는 그대로, run은 빈 tmpfs
    for src, fs in (("/proc", None), ("/sys", None), ("/dev", None)):
        sh(["mount", "--bind", src, root + src], check=True)
    sh(["mount", "-t", "tmpfs", "tmpfs", root + "/run"], check=True)
    sh(["chroot", root, "useradd", "-m", "-s", "/bin/bash", "tester"], check=True)


def run_calamares_module(root, gs, call=None):
    lib = types.ModuleType("libcalamares")

    class GS:
        def contains(self, k):
            return k in gs

        def value(self, k):
            return gs.get(k)
    calls = []

    def target_env_call(cmd):
        calls.append(cmd)
        if call:
            return call(cmd)
        r = sh(["chroot", root, *cmd])
        log(r.stderr.strip())
        return r.returncode
    lib.globalstorage = GS()
    lib.utils = types.SimpleNamespace(debug=lambda m: log("  [debug] " + m), warning=lambda m: log("  [warn] " + m),
                                      target_env_call=target_env_call)
    sys.modules["libcalamares"] = lib
    spec = importlib.util.spec_from_file_location("soyos_calamares", CAL_MODULE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    result = mod.run()
    assert result is None, f"run()이 성공(None)이 아닌 {result!r}를 돌려줌 → 설치가 멈춤"
    return calls


def applied(root):
    return {
        "lid": os.path.exists(root + "/etc/systemd/logind.conf.d/soyos-always-on.conf"),
        "sleep": os.path.exists(root + "/etc/systemd/sleep.conf.d/soyos-always-on.conf"),
        "temp": os.path.islink(root + "/etc/systemd/system/timers.target.wants/soyos-always-on-temp.timer"),
        "trace": os.path.exists(root + TRACE),
        "first_boot": os.path.exists(root + "/var/lib/soyos-always-on-state/first-boot"),
    }


def calamares_chroot_test():
    root = "/tmp/soyos-target/root"
    try:
        new_target(root)
        calls = run_calamares_module(root, {"packagechooser_soyosalwayson": "yes", "username": "tester"})
        a = applied(root)
        log(f"'예': 부른 명령 {calls}\n     적용된 것 {a}")
        assert calls == [[H, "install-time", "yes", "--user", "tester"]], calls
        assert all(a.values()), a
        r = sh(["chroot", root, H, "status"], check=True)
        st = json.loads(r.stdout.strip().splitlines()[-1])
        got = states(st)
        for k in ("firewall", "autoupdate", "lid", "sleep", "temp"):
            assert got[k] == "ok", f"설치된 시스템 점검표 {k}: {got[k]}"
        assert got["tailscale"] == "na", "Tailscale은 설치 중에 하지 않아야 함"
        assert st["trace"] == ["lid", "sleep", "temp"], st["trace"]
        assert os.listdir(root + TRACE_DIR) == ["applied"]
        assert os.path.exists(root + "/var/lib/soyos-always-on-state/backup/lid.json"), "되돌리기 기록 없음"

        for answer in ("no", None):
            new_target(root)
            gs = {"username": "tester"}
            if answer:
                gs["packagechooser_soyosalwayson"] = answer
            calls = run_calamares_module(root, gs)
            a = applied(root)
            log(f"답 {answer!r}: 부른 명령 {calls}, 적용된 것 {a}")
            assert calls == [] and not any(a.values()), a
            r = sh(["chroot", root, H, "status"], check=True)
            assert states(json.loads(r.stdout.strip().splitlines()[-1])) == INITIAL

        def boom(_cmd):
            raise RuntimeError("일부러 낸 오류")
        new_target(root)
        run_calamares_module(root, {"packagechooser_soyosalwayson": "yes"}, call=boom)
        log("오류가 나도 run()은 성공(None)을 돌려줌 → 설치는 계속")

        new_target(root)
        sh(["chroot", root, "chmod", "-x", H], check=True)      # 적용 스크립트가 아예 안 돌 때
        run_calamares_module(root, {"packagechooser_soyosalwayson": "yes", "username": "tester"})
        log("적용 스크립트가 실패해도 run()은 성공(None)을 돌려줌 → 설치는 계속")
    finally:
        sh(["umount", "-R", os.path.dirname(root)])


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        log(traceback.format_exc())
        log("SOYOS-TEST-RESULT: FAIL")
