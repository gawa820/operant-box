# controller.py
"""
UI.py から呼ばれるための「橋渡し」モジュール。

目的：
- Arduino_controller_byPC.py の run() を “改変せずそのまま” 使う
- UI.py の「終了」「リセット」から安全に停止できるようにする
"""

import threading

# Arduino_controller_byPC.py を読み込む
import Arduino_controller_byPC as core

_stop_event = threading.Event()


def request_stop():
    """UI.py から呼ばれて停止させる"""
    _stop_event.set()


def main(portA: str, portB: str, pA: int, pB: int, cA: int = 0, cB: int = 0, baud: int = 115200):
    """
    UI.py の開始ボタンから呼ばれる入口。
    Arduino_controller_byPC.run をそのまま呼ぶ。

    portA/portB: COMポート
    pA/pB: 0-100 の確率
    cA/cB: count（Arduino側プロトコルの count。Arduino_controller_byPC の nA/nB に渡す）
    baud: 通信速度
    """
    # リセット→再スタートで前回の停止状態を解除
    _stop_event.clear()

    # Arduino_controller_byPC 側のロジックをそのまま利用
    core.run(
        portA=portA,
        portB=portB,
        baud=baud,
        pA=pA,
        pB=pB,
        nA=cA,
        nB=cB,
        stop_event=_stop_event
    )


if __name__ == "__main__":
    print("Please run UI.py and start from the UI.")
