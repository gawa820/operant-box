import serial
import time
import csv
import os
from datetime import datetime

CMD_OFF = 0
CMD_ON = 1

NOZE_ONLY_KEYWORD = "nozepoke_ONLY"
WATER_KEYWORD = "nozepoke_WATER"
MISS_KEYWORD = "水が出ない (確率外)"
FIRST_START_KEYWORD = WATER_KEYWORD

try:
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
except NameError:
    SCRIPT_DIR = os.getcwd()

LOG_FILE = os.path.join(SCRIPT_DIR, "nosepoke_log.csv")


def init_logger(path: str):
    new_file = not os.path.isfile(path) or os.stat(path).st_size == 0
    f = open(path, "a", newline="", encoding="utf-8")
    writer = csv.writer(f)
    if new_file:
        writer.writerow(["timestamp", "event"])
        f.flush()
    return f, writer


def log_event(writer: csv.writer, fh, message: str):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"{ts} {message}")
    writer.writerow([ts, message])
    fh.flush()


def send_cmd(dev, on: bool, rnd: int, count: int):
    msg = f"{1 if on else 0} {rnd} {count}\n"
    dev.write(msg.encode("ascii"))


def run(portA: str, portB: str, baud: int, pA: int, pB: int, nA: int, nB: int, stop_event=None):
    """
    stop_event: threading.Event() を渡すと、stop_event.is_set() で安全に停止できる
    """
    log_fh, csv_writer = init_logger(LOG_FILE)

    arduinoA = None
    arduinoB = None

    try:
        arduinoA = serial.Serial(portA, baud, timeout=0.1)
        arduinoB = serial.Serial(portB, baud, timeout=0.1)
        time.sleep(2)

        arduinoA.reset_input_buffer()
        arduinoB.reset_input_buffer()

        send_cmd(arduinoA, True, pA, nA)
        send_cmd(arduinoB, True, pB, nB)
        log_event(csv_writer, log_fh, "初期状態: A=ON, B=ON -> メッセージ待機")

        active = None  # 'A' or 'B'

        while True:
            if stop_event is not None and stop_event.is_set():
                log_event(csv_writer, log_fh, "stop_event -> 終了します...")
                break

            # ---- Arduino A ----
            if arduinoA.in_waiting:
                raw = arduinoA.readline()
                try:
                    lineA = raw.decode(errors="ignore").strip()
                except Exception:
                    lineA = ""

                if lineA:
                    u = lineA.upper()

                    if u == NOZE_ONLY_KEYWORD.upper():
                        log_event(csv_writer, log_fh, "[A] nozepoke_ONLY")

                    if MISS_KEYWORD in lineA:
                        log_event(csv_writer, log_fh, "[A] 水が出ない (確率外)")

                    if active is None:
                        if FIRST_START_KEYWORD is None or u == FIRST_START_KEYWORD.upper():
                            log_event(csv_writer, log_fh, "[A] nozepoke_WATER")
                            send_cmd(arduinoA, False, pA, nA)
                            send_cmd(arduinoB, True,  pB, nB)
                            active = "B"
                    elif u == WATER_KEYWORD.upper() and active == "A":
                        log_event(csv_writer, log_fh, "[A] nozepoke_WATER")
                        send_cmd(arduinoA, False, pA, nA)
                        send_cmd(arduinoB, True,  pB, nB)
                        active = "B"

            # ---- Arduino B ----
            if arduinoB.in_waiting:
                raw = arduinoB.readline()
                try:
                    lineB = raw.decode(errors="ignore").strip()
                except Exception:
                    lineB = ""

                if lineB:
                    u = lineB.upper()

                    if u == NOZE_ONLY_KEYWORD.upper():
                        log_event(csv_writer, log_fh, "[B] nozepoke_ONLY")

                    if MISS_KEYWORD in lineB:
                        log_event(csv_writer, log_fh, "[B] 水が出ない (確率外)")

                    if active is None:
                        if FIRST_START_KEYWORD is None or u == FIRST_START_KEYWORD.upper():
                            log_event(csv_writer, log_fh, "[B] nozepoke_WATER")
                            send_cmd(arduinoB, False, pB, nB)
                            send_cmd(arduinoA, True,  pA, nA)
                            active = "A"
                    elif u == WATER_KEYWORD.upper() and active == "B":
                        log_event(csv_writer, log_fh, "[B] nozepoke_WATER")
                        send_cmd(arduinoB, False, pB, nB)
                        send_cmd(arduinoA, True,  pA, nA)
                        active = "A"

            time.sleep(0.05)

    except KeyboardInterrupt:
        log_event(csv_writer, log_fh, "KeyboardInterrupt -> 終了します...")
    finally:
        try:
            if arduinoA is not None:
                arduinoA.close()
        except Exception:
            pass
        try:
            if arduinoB is not None:
                arduinoB.close()
        except Exception:
            pass
        try:
            log_fh.close()
        except Exception:
            pass
