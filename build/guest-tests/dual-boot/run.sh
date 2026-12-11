#!/bin/sh
# 부팅한 SOYOS(체험 모드) 안에서 root로 돈다. boot-test.py가 터미널을 열고
#   sudo mount -o ro -L SOYOSTEST /mnt && sudo sh /mnt/run.sh
# 를 입력해 부른다. 결과는 직렬 포트(/dev/ttyS0)로 바깥(QEMU의 serial.log)에 알린다.
cd /
exec python3 /mnt/test.py
