# Operant Box

English | [日本語](README.ja.md)

Control software for a two-port operant box. Subjects nose-poke at one of two ports (A and B) to receive water, delivered by a syringe pump with a configurable probability at each port. After each reward, the active port switches to the other side.

This repository contains the code used in the experiments reported in a doctoral dissertation.

<!-- TODO: add the dissertation's author, title, university, year and DOI or repository URL here and under "Citation". -->

## System overview

```text
                     USB serial               I2C
PC (Python UI) ──┬── Nose-poke Arduino A ──── Pump Arduino A ── TB6600 ── Syringe pump A
                 └── Nose-poke Arduino B ──── Pump Arduino B ── TB6600 ── Syringe pump B
```

| File | Runs on | Role |
|---|---|---|
| `PC/start_windows.bat` | PC | Starts the UI on Windows |
| `PC/UI.py` | PC | Graphical interface (in Japanese) |
| `PC/controller.py` | PC | Connects the UI to the experiment logic |
| `PC/Arduino_controller_byPC.py` | PC | Port switching, stopping rule and logging |
| `PC/nozepoking_double_LED_random_auto/` | Nose-poke Arduinos (A and B) | Detects nose pokes and decides whether to give a reward |
| `PC/combinationcode_20250418/` | Pump Arduinos (Arduino Mega) | Drives the syringe pump, LCD and buttons |

## Task

1. Both ports are active at the start of a session.
2. A nose poke counts once it has been held for 1 s.
3. At an active port, water is delivered with the probability set for that port (0–100%). If it is not delivered, the port stays active and the subject can poke again.
4. After water is delivered, that port becomes inactive and the other port becomes active.
5. The session ends when either port reaches 17 rewards, or when the experimenter pauses it.

## Requirements

- Python 3 with Tkinter and [pyserial](https://pypi.org/project/pyserial/)
- Arduino IDE with the `LiquidCrystal` library
- Two nose-poke Arduinos, each with a photointerrupter as the nose-poke sensor
- Two pump Arduinos (Arduino Mega), each with a TB6600 stepper driver and a 16×2 LCD

The UI only detects ports whose USB description contains `USB-SERIAL`, `USB SERIAL` or `USBSRL` (for example, "USB-SERIAL CH340"). To use other boards, edit `keywords` in `scan_ports_usbsrl_only()` in `PC/UI.py`.

## Setup

1. Install the Python dependency:

   ```bash
   pip install pyserial
   ```

2. Upload `nozepoking_double_LED_random_auto.ino` to both nose-poke Arduinos.
3. Upload `combinationcode_20250418.ino` to both pump Arduinos.
4. Connect the I2C lines (SDA, SCL) and ground between each nose-poke Arduino and its pump Arduino.

<details>
<summary>Pin assignments</summary>

**Nose-poke Arduino**

| Function | Pin |
|---|---|
| Nose-poke sensor (photointerrupter) | A2 |
| Second sensor (read but not used) | A1 |
| Reward LED | 2 |

**Pump Arduino (Mega)**

| Function | Pin |
|---|---|
| LCD RS, E, D4, D5, D6, D7 | 7, 8, 9, 10, 11, 12 |
| Volume − / + buttons | 2 / 3 |
| Syringe size button | 4 |
| Stop / Run buttons | 5 / 6 |
| Push / Pull switch | 25 / 26 |
| TB6600 direction, enable, pulse | 22, 23, 24 |
| Running, pull, push LEDs | 28, 29, 31 |

</details>

## Running an experiment

1. Power on the pumps, then connect both nose-poke Arduinos to the PC by USB. Do not connect the pump Arduinos to the PC, because the UI could mistake them for port A or B.
2. On each pump, select the syringe size (20, 10 or 1 mL), set the volume per reward in 50 µL steps, and set the direction to push. The volume is 0 at power-on, so no water is delivered until it is set.
3. On Windows, double-click `PC/start_windows.bat` to start the UI. You can also start it from a terminal, which shows error messages if the UI does not open:

   ```bash
   cd PC
   python UI.py
   ```

4. Click **準備完了 → 実験画面へ** (Ready → experiment screen). The detected board with the lower COM port number becomes A, and the other becomes B. Check that this matches your box.
5. Enter the reward probability for A and B, then click **開始/再開** (Start/Resume).
6. Click **一時停止** (Pause) to stop early. Starting again begins a new session: reward counts return to 0 and both ports become active.

## Output

Each session creates `nosepoke_log_YYYYMMDD.csv` on the desktop, with `_2`, `_3` and so on added for later sessions on the same day. The same events are also appended to `PC/nosepoke_log.csv`.

Both files have two columns: `timestamp` (PC clock, 1 s resolution) and `event`. The main events are:

| Event | Meaning |
|---|---|
| `[A] nozepoke_WATER (A_count=n)` | Rewarded poke at A; *n* is the number of rewards at A so far |
| `[A] 水が出ない (確率外)` | Valid poke at A while active, but no water because of the probability setting |
| `[A] nozepoke_ONLY` | Poke of at least 1 s at A while it was inactive |
| `=== 実験終了: ... ===` | Session ended because a port reached the reward limit |
| `stop -> 終了します...` | Session stopped by the experimenter |

Port B events use `[B]`. `nozepoke_WATER` records the command to deliver water; the delivered volume is not measured.

## Main parameters

| Parameter | Value | Location |
|---|---|---|
| Rewards per port before the session ends | 17 | `WATER_LIMIT` in `Arduino_controller_byPC.py` |
| Required poke duration | 1000 ms | `POKE_TIME_MS` in the nose-poke sketch |
| Sensor threshold (0–1023) | 800 | `S2_TH` in the nose-poke sketch |
| Reward LED duration | 1500 ms | `LED_DURATION_MS` in the nose-poke sketch |
| Motor steps per 50 µL (20 / 10 / 1 mL syringe) | 40 / 65 / 736 | `spinvol` in the pump sketch |

The motor step values depend on the syringe and pump mechanism. Recalibrate them if your hardware differs.

## Citation

If you use this software, please cite it using the metadata in [CITATION.cff](CITATION.cff).
