# UI.py
import tkinter as tk
import threading
from tkinter import ttk, messagebox
from serial.tools import list_ports


def get_ports():
    ports = []
    for p in list_ports.comports():
        label = f"{p.device} - {p.description}"
        ports.append((p.device, label))
    return ports


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Arduino Controller UI")
        self.geometry("900x500")
        self.resizable(True,True)

        self.port_items = get_ports()

        self.var_pA = tk.StringVar(value="80")
        self.var_pB = tk.StringVar(value="80")

        # 実行状態
        self.ctrl_thread = None
        self.controller_loaded = False

        # --- UI ---
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)

        frm.columnconfigure(1, weight=1)  # ← 追加

        ttk.Label(frm, text="Arduino A (Port):").grid(row=0, column=0, sticky="w", pady=6)
        self.cmbA = ttk.Combobox(
            frm, state="readonly", 
            values=[label for _, label in self.port_items]
        )
        self.cmbA.grid(row=0, column=1, sticky="ew", pady=6)

        ttk.Label(frm, text="Arduino B (Port):").grid(row=1, column=0, sticky="w", pady=6)
        self.cmbB = ttk.Combobox(
            frm, state="readonly", 
            values=[label for _, label in self.port_items]
        )
        self.cmbB.grid(row=1, column=1, sticky="ew", pady=6)

        ttk.Label(frm, text="pA (0-100):").grid(row=2, column=0, sticky="w", pady=6)
        ttk.Entry(frm, textvariable=self.var_pA, width=10).grid(row=2, column=1, sticky="ew", pady=6)

        ttk.Label(frm, text="pB (0-100):").grid(row=3, column=0, sticky="w", pady=6)
        ttk.Entry(frm, textvariable=self.var_pB, width=10).grid(row=3, column=1, sticky="ew", pady=6)

        self.btns = ttk.Frame(frm)
        self.btns.grid(row=4, column=0, columnspan=2, sticky="ew", pady=12)

        ttk.Button(self.btns, text="更新（COM再取得）", command=self.refresh_ports)\
            .pack(side="left", padx=(0, 8))
        ttk.Button(self.btns, text="開始", command=self.start)\
            .pack(side="left", padx=(0, 8))
        ttk.Button(self.btns, text="一時停止", command=self.restart)\
            .pack(side="left", padx=(0, 8))
        ttk.Button(self.btns, text="終了", command=self.on_exit)\
            .pack(side="left")

        # × ボタンでも安全終了
        self.protocol("WM_DELETE_WINDOW", self.on_exit)

        self.refresh_ports()

    # ---------- 共通処理 ----------
    def refresh_ports(self):
        self.port_items = get_ports()
        labels = [label for _, label in self.port_items]
        self.cmbA["values"] = labels
        self.cmbB["values"] = labels

        if labels:
            if not self.cmbA.get():
                self.cmbA.current(0)
            if not self.cmbB.get():
                self.cmbB.current(0)

    def _selected_device(self, combo: ttk.Combobox):
        label = combo.get()
        for dev, lbl in self.port_items:
            if lbl == label:
                return dev
        return None

    def _get_params(self):
        portA = self._selected_device(self.cmbA)
        portB = self._selected_device(self.cmbB)

        if not portA or not portB:
            raise ValueError("COMポートを選択してください。")
        if portA == portB:
            raise ValueError("Arduino A と B は別のCOMポートを選んでください。")

        pA = int(self.var_pA.get())
        pB = int(self.var_pB.get())

        if not (0 <= pA <= 100 and 0 <= pB <= 100):
            raise ValueError("pA / pB は 0〜100 の範囲で入力してください。")

        return portA, portB, pA, pB

    def _start_controller(self, portA, portB, pA, pB):
        import controller
        self.controller_loaded = True

        self.ctrl_thread = threading.Thread(
            target=controller.main,
            kwargs=dict(portA=portA, portB=portB, pA=pA, pB=pB),
            daemon=True
        )
        self.ctrl_thread.start()

    # ---------- ボタン処理 ----------
    def start(self):
        if self.ctrl_thread and self.ctrl_thread.is_alive():
            messagebox.showinfo("情報", "すでに開始しています。")
            return

        try:
            portA, portB, pA, pB = self._get_params()
            self._start_controller(portA, portB, pA, pB)
            messagebox.showinfo("開始", "Arduino制御を開始しました。")
        except Exception as e:
            messagebox.showerror("エラー", str(e))

    def restart(self):
        """リセットボタン：再スタートせず『停止だけ』する"""
        if not (self.ctrl_thread and self.ctrl_thread.is_alive()):
            messagebox.showinfo("情報", "すでに停止しています。")
            return

        # 停止要求
        try:
            import controller
            if hasattr(controller, "request_stop"):
                controller.request_stop()
            elif hasattr(controller, "STOP"):
                controller.STOP = True
        except Exception:
            pass

        # 少し待ってスレッド終了を待つ
        try:
            self.ctrl_thread.join(timeout=2.0)
        except Exception:
            pass

        self.ctrl_thread = None
        messagebox.showinfo("停止", "Arduino制御を停止しました。")

    def on_exit(self):
        # 終了時も止めてから閉じる
        if self.controller_loaded:
            try:
                import controller
                if hasattr(controller, "request_stop"):
                    controller.request_stop()
                elif hasattr(controller, "STOP"):
                    controller.STOP = True
            except Exception:
                pass

        self.destroy()


if __name__ == "__main__":
    App().mainloop()
