import os
import csv
import time
import threading
from datetime import datetime

import serial


# ===== Arduinoから来る文字列（あなたの現行仕様に合わせる）=====
NOZE_ONLY_KEYWORD = "nozepoke_ONLY"
WATER_KEYWORD = "nozepoke_WATER"
MISS_KEYWORD = "水が出ない (確率外)"
FIRST_START_KEYWORD = WATER_KEYWORD

WATER_LIMIT = 17  # AまたはBがこの回数に達したら終了


# ===== 停止制御（UIの一時停止ボタン互換）=====
STOP_EVENT = threading.Event()
STOP = False


def request_stop():
    """UI側から呼べる停止要求"""
    global STOP
    STOP = True
    STOP_EVENT.set()


# ===== パス関連 =====
try:
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
except NameError:
    SCRIPT_DIR = os.getcwd()

MASTER_LOG_FILE = os.path.join(SCRIPT_DIR, "nosepoke_log.csv")


def _desktop_dir() -> str:
    """DesktopパスをOSごとにそれっぽく解決（OneDrive + 日本語「デスクトップ」も考慮）"""
    home = os.path.expanduser("~")

    cand = [
        # まず標準
        os.path.join(home, "Desktop"),
        os.path.join(home, "デスクトップ"),

        # OneDrive（英語/日本語）
        os.path.join(home, "OneDrive", "Desktop"),
        os.path.join(home, "OneDrive", "デスクトップ"),
        os.path.join(home, "OneDrive - Personal", "Desktop"),
        os.path.join(home, "OneDrive - Personal", "デスクトップ"),
    ]

    # "OneDrive - XXXX" を総当たり（英語/日本語両方）
    try:
        for name in os.listdir(home):
            if name.lower().startswith("onedrive - "):
                cand.append(os.path.join(home, name, "Desktop"))
                cand.append(os.path.join(home, name, "デスクトップ"))
    except Exception:
        pass

    for d in cand:
        if os.path.isdir(d):
            return d

    # 最後の手段：ホーム直下
    return home


def _session_log_path() -> str:
    """
    デスクトップに日付ベースのログを作成
    既存があれば _1, _2 ... を追加（絶対上書きしない）
    """

    desktop = _desktop_dir()

    # 日付のみ
    date_str = datetime.now().strftime("%Y%m%d")

    base_name = f"nosepoke_log_{date_str}"
    path = os.path.join(desktop, f"{base_name}.csv")

    # 既に存在する場合は連番を追加
    if not os.path.exists(path):
        return path

    i = 2
    while True:
        new_path = os.path.join(desktop, f"{base_name}_{i}.csv")
        if not os.path.exists(new_path):
            return new_path
        i += 1


def init_logger_twofiles(master_path: str):
    """
    master: 既存のnosepoke_log.csv（追記）
    session: デスクトップに毎回新規作成
    """
    # master（追記）
    master_new = (not os.path.isfile(master_path)) or os.stat(master_path).st_size == 0
    master_f = open(master_path, "a", newline="", encoding="utf-8")
    master_w = csv.writer(master_f)
    if master_new:
        master_w.writerow(["timestamp", "event"])
        master_f.flush()

    # session（毎回新規）
    session_path = _session_log_path()
    session_f = open(session_path, "w", newline="", encoding="utf-8")
    session_w = csv.writer(session_f)
    session_w.writerow(["timestamp", "event"])
    session_f.flush()

    return (master_f, master_w), (session_f, session_w), session_path


def log_event_two(writers, message: str):
    """
    writers: [(fh, writer), (fh, writer)] のような配列
    """
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"{ts} {message}")

    for fh, w in writers:
        try:
            w.writerow([ts, message])
            fh.flush()
        except Exception:
            pass


def send_cmd(dev, on: bool, param: int):
    msg = f"{1 if on else 0} {param}\n"
    dev.write(msg.encode("ascii"))


def run(portA: str, portB: str, baud: int, pA: int, pB: int, stop_event=None):
    """
    実験本体
    - master: SCRIPT_DIR/nosepoke_log.csv に追記
    - session: Desktop/nosepoke_log_YYYYMMDD_HHMMSS.csv を毎回新規作成
    """
    (master_f, master_w), (sess_f, sess_w), session_path = init_logger_twofiles(MASTER_LOG_FILE)
    writers = [(master_f, master_w), (sess_f, sess_w)]

    log_event_two(writers, f"=== セッションログ作成: {session_path} ===")

    arduinoA = None
    arduinoB = None

    water_count_A = 0
    water_count_B = 0
    finished = False

    def finish(reason: str):
        """実験終了処理（ログ＋両方OFF＋フラグ）"""
        nonlocal finished
        finished = True
        log_event_two(writers, reason)
        # 安全のため両方OFF
        try:
            if arduinoA is not None:
                send_cmd(arduinoA, False, pA)
            if arduinoB is not None:
                send_cmd(arduinoB, False, pB)
        except Exception:
            pass

    try:
        arduinoA = serial.Serial(portA, baud, timeout=0.1)
        arduinoB = serial.Serial(portB, baud, timeout=0.1)
        time.sleep(2)

        arduinoA.reset_input_buffer()
        arduinoB.reset_input_buffer()

        # 両方ONで開始
        send_cmd(arduinoA, True, pA)
        send_cmd(arduinoB, True, pB)
        log_event_two(writers, "初期状態: A=ON, B=ON -> メッセージ待機")

        active = None

        while True:
            # 停止要求
            if STOP or STOP_EVENT.is_set() or (stop_event is not None and stop_event.is_set()):
                #log_event_two(writers, "stop -> 終了します...")
                finish("stop -> 終了します...") # Arduino停止処理追加　2026/5/26
                break

            if finished:
                break

            # ---- Arduino A ----
            if arduinoA.in_waiting:
                raw = arduinoA.readline()
                lineA = raw.decode(errors="ignore").strip() if raw else ""
                if lineA:
                    u = lineA.upper()

                    if u == NOZE_ONLY_KEYWORD.upper():
                        log_event_two(writers, "[A] nozepoke_ONLY")

                    if MISS_KEYWORD in lineA:
                        log_event_two(writers, "[A] 水が出ない (確率外)")

                    # WATER検出（初回/activeの条件に一致したら「AのWATER」として数える）
                    got_water_A = False
                    if active is None:
                        if FIRST_START_KEYWORD is None or u == FIRST_START_KEYWORD.upper():
                            got_water_A = True
                    elif u == WATER_KEYWORD.upper() and active == "A":
                        got_water_A = True

                    if got_water_A:
                        water_count_A += 1
                        log_event_two(writers, f"[A] nozepoke_WATER (A_count={water_count_A})")

                        if water_count_A >= WATER_LIMIT:
                            finish(f"=== 実験終了: A の nozepoke_WATER が {WATER_LIMIT} 回に達しました ===")
                            break

                        # 切替
                        send_cmd(arduinoA, False, pA)
                        send_cmd(arduinoB, True,  pB)
                        active = "B"

            # ---- Arduino B ----
            if arduinoB.in_waiting and not finished:
                raw = arduinoB.readline()
                lineB = raw.decode(errors="ignore").strip() if raw else ""
                if lineB:
                    u = lineB.upper()

                    if u == NOZE_ONLY_KEYWORD.upper():
                        log_event_two(writers, "[B] nozepoke_ONLY")

                    if MISS_KEYWORD in lineB:
                        log_event_two(writers, "[B] 水が出ない (確率外)")

                    got_water_B = False
                    if active is None:
                        if FIRST_START_KEYWORD is None or u == FIRST_START_KEYWORD.upper():
                            got_water_B = True
                    elif u == WATER_KEYWORD.upper() and active == "B":
                        got_water_B = True

                    if got_water_B:
                        water_count_B += 1
                        log_event_two(writers, f"[B] nozepoke_WATER (B_count={water_count_B})")

                        if water_count_B >= WATER_LIMIT:
                            finish(f"=== 実験終了: B の nozepoke_WATER が {WATER_LIMIT} 回に達しました ===")
                            break

                        send_cmd(arduinoB, False, pB)
                        send_cmd(arduinoA, True,  pA)
                        active = "A"

            time.sleep(0.05)

    finally:
        # シリアルを閉じる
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

        # ★ 2つのログファイルを閉じる（master + desktop session）
        try:
            for fh, _w in writers:
                try:
                    fh.close()
                except Exception:
                    pass
        except Exception:
            pass


def main(portA: str, portB: str, pA: int, pB: int, baud: int = 57600):
    """
    UIから呼ばれる入口
    """
    STOP_EVENT.clear()
    global STOP
    STOP = False
    run(portA=portA, portB=portB, baud=baud, pA=pA, pB=pB, stop_event=STOP_EVENT)