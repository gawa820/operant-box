"""
UI.py から呼ばれるための橋渡しモジュール。
Arduino_controller_byPC.py の main / request_stop を呼ぶ。
"""

import Arduino_controller_byPC as core


def request_stop():
    core.request_stop()


def main(portA: str, portB: str, pA: int, pB: int, baud: int = 57600):
    core.main(portA=portA, portB=portB, pA=pA, pB=pB, baud=baud)


if __name__ == "__main__":
    print("Please run UI.py and start from the UI.")