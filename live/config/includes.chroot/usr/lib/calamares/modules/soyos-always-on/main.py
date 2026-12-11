# SOYOS: 설치 중 질문("이 컴퓨터를 집 서버처럼 항상 켜 두고 쓰시나요?")의 답을 설치된 시스템에 적용한다.
#
# - 답은 packagechooser@soyosalwayson이 전역 저장소 packagechooser_soyosalwayson에 "yes"/"no"로 남긴다.
#   없거나 다른 값이면 "아니요"로 본다.
# - "예"면 설치된 시스템 안(chroot)에서 /usr/lib/soyos/soyos-always-on install-time yes 를 부른다.
#   그 스크립트도 실패해도 0으로 끝난다.
# - 이 단계는 무엇이 잘못돼도 항상 성공(None)을 돌려준다. 상시 가동 설정 때문에 설치가 멈추면 안 된다.
#   실패는 설치기 기록(session.log)에 경고로만 남고, 설치 뒤 도우미의 점검표에서 ✖로 보인다.
import libcalamares

KEY = "packagechooser_soyosalwayson"
SCRIPT = "/usr/lib/soyos/soyos-always-on"


def pretty_name():
    return "상시 가동 설정 적용"


def _warn(msg):
    try:
        libcalamares.utils.warning("soyos-always-on: " + msg)
    except Exception:  # noqa: BLE001
        pass


def run():
    try:
        gs = libcalamares.globalstorage
        answer = gs.value(KEY) if gs.contains(KEY) else None
        user = gs.value("username") if gs.contains("username") else None
        if answer != "yes":
            libcalamares.utils.debug(f"soyos-always-on: 답 {answer!r} — 적용할 것 없음")
            return None
        cmd = [SCRIPT, "install-time", "yes"]
        if user:
            cmd += ["--user", str(user)]
        code = libcalamares.utils.target_env_call(cmd)
        if code != 0:
            _warn(f"{' '.join(cmd)} 종료 코드 {code} (설치는 계속)")
    except Exception as e:  # noqa: BLE001
        _warn(f"적용 중 오류 (설치는 계속): {e!r}")
    return None
