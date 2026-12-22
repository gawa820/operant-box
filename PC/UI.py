import tkinter as tk
import threading
from tkinter import ttk, messagebox
from serial.tools import list_ports
import sys
import queue


def scan_ports():
    """
    すべてのシリアルポートを取得し、USBっぽいものを優先できるようにフラグを付けて返す。
    returns: List[ (device:str, label:str, is_usb:bool) ]
    """
    items = []
    for p in list_ports.comports():
        dev = p.device or ""
        desc = p.description or ""
        device_l = dev.lower()
        desc_l = desc.lower()

        is_usb = ("usb" in device_l) or ("usb" in desc_l)
        label = f"{dev} - {desc}".strip(" -")
        items.append((dev, label, is_usb))
    return items


def scan_ports_usbsrl_only():
    """
    USB-SERIAL系だけを対象に列挙。
    description/hwid/manufacturer/product などに
    'usb-serial' / 'usb serial' / 'usbsrl' が入るもののみ採用。
    """
    items = []
    keywords = ("usb-serial", "usb serial", "usbsrl")

    for p in list_ports.comports():
        dev = p.device or ""
        desc = p.description or ""
        meta = " ".join([
            desc or "",
            getattr(p, "hwid", "") or "",
            getattr(p, "manufacturer", "") or "",
            getattr(p, "product", "") or "",
            getattr(p, "interface", "") or "",
        ]).lower()

        if any(k in meta for k in keywords):
            label = f"{dev} - {desc}".strip(" -")
            items.append((dev, label))

    return items


def _sort_ports_stably(devices):
    """
    COM3/COM10 みたいな時に自然順に近づける（簡易）。
    """
    def key(d):
        dl = d.lower()
        if dl.startswith("com"):
            num = ""
            for ch in dl[3:]:
                if ch.isdigit():
                    num += ch
                else:
                    break
            return (0, int(num) if num else 9999, dl)
        return (1, 9999, dl)

    return sorted(devices, key=key)


class TextRedirector:
    """print() の出力をキューへ（UIスレッドで表示）"""
    def __init__(self, q: queue.Queue, stream_name="stdout"):
        self.q = q
        self.stream_name = stream_name

    def write(self, s: str):
        if s:
            self.q.put((self.stream_name, s))

    def flush(self):
        pass


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("実験コントローラ")
        self.geometry("900x560")
        self.resizable(True, True)

        # 自動割当されたポート（A/B）
        self.portA = None
        self.portB = None
        self.port_items = []

        # 確率
        self.var_pA = tk.StringVar()
        self.var_pB = tk.StringVar()
        self.placeholder_pA = "確率を入力（0〜100）"
        self.placeholder_pB = "確率を入力（0〜100）"

        # 実行状態
        self.ctrl_thread = None
        self.controller_loaded = False

        # stdout/stderr の退避（ログ画面で上書きする）
        self._orig_stdout = sys.stdout
        self._orig_stderr = sys.stderr

        # 画面参照
        self.setup_frame = None
        self.main_frame = None
        self.trouble_frame = None

        # ========= 立ち上げ手順（1画面表示） =========
        self.setup_text = (
            "手順1：ACアダプタを接続して電源を入れてください。\n\n"
            "手順2：USBケーブルでPCと接続してください。\n\n"
            "手順3：コントローラーを操作してシリンジサイズと水の量を設定してください。"
        )

        # ========= トラブルシューティング（2ページ） =========
        self.trouble_page = 0

        self.trouble_check_text = (
            "以下のようなトラブルの場合、再起動が必要です。\n\n"
            "・コントローラーが固まっている\n"
            "・「引く / 出す」スイッチを変更しても表示が変わらない\n"
            "・RUNを押しても装置が動かない"
        )

        self.trouble_procedure_text = (
            "1. 2台両方のコントローラーとPC接続ユニットの\n"
            "   ケーブル接続を確認してください。\n\n"
            "2. 2台両方のUSBケーブルを抜いてください。\n\n"
            "3. 2台両方のACアダプタを抜いて電源を切ってください。\n\n"
            "次へを押すと再起動し、準備画面へ戻ります。"
        )

        self.setup_frame = ttk.Frame(self, padding=24)
        self.setup_frame.pack(fill="both", expand=True)

        self._build_setup_ui()

    # ---------------- 自動接続（A/B割当） ----------------
    def _auto_assign_ports(self) -> bool:
        """
        USBSERIAL(USB-Serial)として認識されたポートだけから2本取る。
        2本無ければ失敗。
        """
        items = scan_ports_usbsrl_only()
        self.port_items = [(d, lbl, True) for (d, lbl) in items]

        devices = [d for (d, _lbl) in items if d]

        uniq = []
        seen = set()
        for d in devices:
            if d not in seen:
                uniq.append(d)
                seen.add(d)

        uniq = _sort_ports_stably(uniq)

        if len(uniq) < 2:
            self.portA = None
            self.portB = None
            return False

        self.portA = uniq[0]
        self.portB = uniq[1]
        return True

    # ---------------- セットアップ画面（1画面表示） ----------------
    def _build_setup_ui(self):
        title = ttk.Label(self.setup_frame, text="準備手順", font=("Meiryo UI", 15))
        title.pack(anchor="w")

        body = ttk.Label(
            self.setup_frame,
            text=self.setup_text,
            font=("Meiryo UI", 20),
            wraplength=820,
            justify="left"
        )
        body.pack(anchor="w", pady=(24, 24))

        btn_row = ttk.Frame(self.setup_frame)
        btn_row.pack(fill="x", pady=(10, 0))
        btn_row.columnconfigure(0, weight=1)

        self.next_btn = ttk.Button(
            btn_row,
            text="準備完了 → 実験画面へ",
            command=self._finish_setup
        )
        self.next_btn.grid(row=0, column=0, sticky="ew", ipady=12)

        hint = ttk.Label(
            self.setup_frame,
            text="※ 上の手順がすべて完了したら押してください。",
            font=("Meiryo UI", 10),
            foreground="#666666"
        )
        hint.pack(anchor="w", pady=(18, 0))

    def _finish_setup(self):
        ok = self._auto_assign_ports()
        if not ok:
            messagebox.showwarning(
                "USB接続",
                "USBがうまく接続されませんでした。接続を確認して、もう一度お試しください。"
            )
            return

        self.setup_frame.destroy()
        self.setup_frame = None
        self.build_main_ui()

    # ---------------- 実験画面 ----------------
    def build_main_ui(self):
        self.main_frame = ttk.Frame(self, padding=12)
        self.main_frame.pack(fill="both", expand=True)

        frm = self.main_frame

        frm.columnconfigure(0, weight=0)
        frm.columnconfigure(1, weight=1)
        frm.grid_columnconfigure(0, minsize=170)
        frm.rowconfigure(6, weight=1)

        # ===== スタイル =====
        status_font = ("Meiryo UI", 26)
        prob_font = ("Meiryo UI", 20)
        button_font = ("Meiryo UI", 12)
        small_button_font = ("Meiryo UI", 8)

        style = ttk.Style(self)
        style.configure("Status.TLabel", font=status_font)
        style.configure("Prob.TLabel", font=prob_font, foreground="black")
        style.configure("Dim.TLabel", font=prob_font, foreground="#999999")
        style.configure("Prob.TEntry", font=prob_font)
        style.configure("Big.TButton", font=button_font)
        style.configure("Small.TButton", font=small_button_font)

        # ===== 指示文 =====
        self.var_status = tk.StringVar(value="確率（0〜100）を入力してください。")
        self.status_lbl = ttk.Label(frm, textvariable=self.var_status, style="Status.TLabel")
        self.status_lbl.configure(anchor="w")
        self.status_lbl.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))

        label_padx = (0, 12)
        common_pady = (6, 8)

        # --- 確率A ---
        self.lbl_pA = ttk.Label(frm, text="装置Aの確率（％）", style="Prob.TLabel")
        self.lbl_pA.grid(row=2, column=0, sticky="w", padx=label_padx, pady=common_pady)

        self.ent_pA = ttk.Entry(
            frm,
            textvariable=self.var_pA,
            style="Prob.TEntry",
            font=("Meiryo UI", 18)   # ← これを追加！
        )        
        self.ent_pA.grid(row=2, column=1, sticky="ew", pady=common_pady)

        # --- 確率B ---
        self.lbl_pB = ttk.Label(frm, text="装置Bの確率（％）", style="Prob.TLabel")
        self.lbl_pB.grid(row=3, column=0, sticky="w", padx=label_padx, pady=common_pady)

        self.ent_pB = ttk.Entry(
            frm,
            textvariable=self.var_pB,
            style="Prob.TEntry",
            font=("Meiryo UI", 18)
        )
        self.ent_pB.grid(row=3, column=1, sticky="ew", pady=common_pady)

        # ===== ボタン＋ログ =====
        self.btns = ttk.Frame(frm)
        self.btns.grid(row=6, column=0, columnspan=2, sticky="nsew", pady=(10, 0))
        self.btns.columnconfigure(0, weight=1)
        self.btns.columnconfigure(1, weight=1)
        self.btns.rowconfigure(2, weight=1)

        self.start_btn = ttk.Button(self.btns, text="開始/再開", command=self.start, style="Big.TButton")
        self.start_btn.grid(row=0, column=0, sticky="ew", padx=(0, 10), ipady=15)

        self.pause_btn = ttk.Button(self.btns, text="一時停止", command=self.pause, style="Big.TButton")
        self.pause_btn.grid(row=0, column=1, sticky="ew", ipady=15)

        self._setup_console(self.btns, row=2)

        # 一番下・小さめのトラブルシューティングボタン
        trouble_row = ttk.Frame(frm)
        trouble_row.grid(row=7, column=0, columnspan=2, sticky="e", pady=(6, 0))

        self.trouble_btn = ttk.Button(
            trouble_row,
            text="トラブルシューティング",
            command=self.open_troubleshooting,
            style="Small.TButton"
        )
        self.trouble_btn.pack(anchor="e", ipadx=6, ipady=2)

        self.protocol("WM_DELETE_WINDOW", self.on_exit)

        # 入力制限（0〜100）
        vcmd = (self.register(self._validate_prob), "%P")
        self.ent_pA.configure(validate="key", validatecommand=vcmd)
        self.ent_pB.configure(validate="key", validatecommand=vcmd)

        # プレースホルダー
        self._add_placeholder(self.ent_pA, self.var_pA, self.placeholder_pA)
        self._add_placeholder(self.ent_pB, self.var_pB, self.placeholder_pB)

        self.var_pA.trace_add("write", lambda *_: self._update_status_and_buttons())
        self.var_pB.trace_add("write", lambda *_: self._update_status_and_buttons())

        self._set_running(False)
        self.after(100, self._update_status_and_buttons)

    # ---------------- トラブルシューティング画面 ----------------
    def open_troubleshooting(self):
        # 実行中なら停止
        try:
            self.pause()
        except Exception:
            pass

        if self.main_frame is not None:
            self.main_frame.pack_forget()

        self.trouble_page = 0
        self._build_trouble_ui()
        self._show_trouble_page()

    def _build_trouble_ui(self):
        if self.trouble_frame is not None:
            try:
                self.trouble_frame.destroy()
            except Exception:
                pass

        self.trouble_frame = ttk.Frame(self, padding=24)
        self.trouble_frame.pack(fill="both", expand=True)

        self.trouble_title = ttk.Label(
            self.trouble_frame,
            text="",
            font=("Meiryo UI", 18)
        )
        self.trouble_title.pack(anchor="w")

        self.trouble_text_label = ttk.Label(
            self.trouble_frame,
            text="",
            font=("Meiryo UI", 20),
            wraplength=820,
            justify="left"
        )
        self.trouble_text_label.pack(anchor="w", pady=(24, 24))

        btn_row = ttk.Frame(self.trouble_frame)
        btn_row.pack(fill="x", pady=(10, 0))
        btn_row.columnconfigure(0, weight=1)
        btn_row.columnconfigure(1, weight=1)

        self.trouble_back_btn = ttk.Button(
            btn_row,
            text="戻る",
            command=self._prev_trouble_page
        )
        self.trouble_back_btn.grid(row=0, column=0, sticky="ew", padx=(0, 10), ipady=12)

        self.trouble_next_btn = ttk.Button(
            btn_row,
            text="次へ",
            command=self._next_trouble_page
        )
        self.trouble_next_btn.grid(row=0, column=1, sticky="ew", ipady=12)

        self.trouble_hint = ttk.Label(
            self.trouble_frame,
            text="",
            font=("Meiryo UI", 10),
            foreground="#666666"
        )
        self.trouble_hint.pack(anchor="w", pady=(18, 0))

    def _show_trouble_page(self):
        if self.trouble_page == 0:
            self.trouble_title.configure(text="トラブルを確認してください")
            self.trouble_text_label.configure(text=self.trouble_check_text)
            self.trouble_next_btn.configure(text="次へ")
            self.trouble_hint.configure(
                text="※ このようにコントローラーがフリーズした場合は、「次へ」を押してください。"
            )
        else:
            self.trouble_title.configure(text="トラブルシューティングの手順")
            self.trouble_text_label.configure(text=self.trouble_procedure_text)
            self.trouble_next_btn.configure(text="次へ")
            self.trouble_hint.configure(
                text="※ 手順を確認後、「次へ」を押すと再起動して準備画面へ戻ります。"
            )

    def _prev_trouble_page(self):
        if self.trouble_page == 0:
            self._return_to_main_from_trouble()
            return

        self.trouble_page = 0
        self._show_trouble_page()

    def _next_trouble_page(self):
        if self.trouble_page == 0:
            self.trouble_page = 1
            self._show_trouble_page()
            return

        self._restart_to_setup()

    def _return_to_main_from_trouble(self):
        if self.trouble_frame is not None:
            try:
                self.trouble_frame.destroy()
            except Exception:
                pass
            self.trouble_frame = None

        if self.main_frame is not None:
            self.main_frame.pack(fill="both", expand=True)

        self._update_status_and_buttons()

    def _restart_to_setup(self):
        if self.trouble_frame is not None:
            try:
                self.trouble_frame.destroy()
            except Exception:
                pass
            self.trouble_frame = None

        if self.main_frame is not None:
            try:
                self.main_frame.destroy()
            except Exception:
                pass
            self.main_frame = None

        self.portA = None
        self.portB = None
        self.port_items = []
        self.ctrl_thread = None
        self.controller_loaded = False

        self.var_pA.set("")
        self.var_pB.set("")

        self.setup_frame = ttk.Frame(self, padding=24)
        self.setup_frame.pack(fill="both", expand=True)
        self._build_setup_ui()

        messagebox.showinfo("再起動", "準備画面に戻りました。最初から接続し直してください。")

    # ---------- ログ表示 ----------
    def _setup_console(self, parent, row: int):
        parent.rowconfigure(row, weight=1)

        box = ttk.Frame(parent, relief="flat", borderwidth=0)
        box.grid(row=row, column=0, columnspan=2, sticky="nsew", pady=(10, 12))
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, weight=1)

        self.log_text = tk.Text(
            box,
            wrap="word",
            bg="white",
            fg="black",
            insertbackground="black",
            font=("Consolas", 10),
            relief="solid",
            borderwidth=1,
            padx=8,
            pady=6
        )
        self.log_text.grid(row=0, column=0, sticky="nsew")

        sb = ttk.Scrollbar(box, orient="vertical", command=self.log_text.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=sb.set)

        self.log_queue = queue.Queue()
        sys.stdout = TextRedirector(self.log_queue, "stdout")
        sys.stderr = TextRedirector(self.log_queue, "stderr")

        self.after(50, self._drain_log_queue)

    def _drain_log_queue(self):
        try:
            while True:
                _stream, s = self.log_queue.get_nowait()
                self.log_text.insert("end", s)
                self.log_text.see("end")
        except queue.Empty:
            pass
        self.after(50, self._drain_log_queue)

    # ---------- UI補助 ----------
    def _set_running(self, running: bool):
        if running:
            self.start_btn.state(["disabled"])
            self.pause_btn.state(["!disabled"])
        else:
            self.pause_btn.state(["disabled"])

    def _validate_prob(self, proposed: str) -> bool:
        if proposed == "":
            return True
        if not proposed.isdigit():
            return False
        if len(proposed) > 3:
            return False
        v = int(proposed)
        return 0 <= v <= 100

    def _add_placeholder(self, entry: ttk.Entry, var: tk.StringVar, text: str):
        style = ttk.Style(self)
        style.configure("Normal.TEntry", foreground="black")
        style.configure("Placeholder.TEntry", foreground="gray")

        def set_placeholder():
            entry.configure(validate="none")
            var.set(text)
            entry.configure(style="Placeholder.TEntry")
            entry.configure(validate="key")

        def clear_placeholder():
            if var.get() == text:
                entry.configure(validate="none")
                var.set("")
                entry.configure(style="Normal.TEntry")
                entry.configure(validate="key")

        entry.bind("<FocusIn>", lambda e: clear_placeholder())
        entry.bind("<FocusOut>", lambda e: set_placeholder() if not var.get() else None)
        set_placeholder()

    def _is_prob_ready(self, var: tk.StringVar, placeholder: str) -> bool:
        v = var.get()
        if v in ("", placeholder):
            return False
        if not v.isdigit():
            return False
        n = int(v)
        return 0 <= n <= 100

    def _update_status_and_buttons(self):
        if not hasattr(self, "start_btn") or not hasattr(self, "pause_btn"):
            return

        running = (self.ctrl_thread is not None and self.ctrl_thread.is_alive())
        probs_ok = (
            self._is_prob_ready(self.var_pA, self.placeholder_pA)
            and self._is_prob_ready(self.var_pB, self.placeholder_pB)
        )

        if running:
            self.var_status.set("実行中です。必要なら一時停止してください。")
            self.start_btn.state(["disabled"])
            self.pause_btn.state(["!disabled"])
            return

        if not (self.portA and self.portB):
            self.var_status.set("USBが検出できません。接続を確認してください。")
            self.start_btn.state(["disabled"])
            self.pause_btn.state(["disabled"])
            return

        if not probs_ok:
            self.var_status.set("確率（0〜100）を入力してください。")
            self.start_btn.state(["disabled"])
            self.pause_btn.state(["disabled"])
            return

        self.var_status.set("準備OK：開始/再開を押してください。")
        self.start_btn.state(["!disabled"])
        self.pause_btn.state(["disabled"])

    # ---------- controller起動 ----------
    def _get_params(self):
        if not self.portA or not self.portB:
            raise ValueError("USBが検出できません。接続を確認してください。")
        if self.portA == self.portB:
            raise ValueError("USB機器が2つ検出できていない可能性があります。接続を確認してください。")

        if self.var_pA.get() in ("", self.placeholder_pA):
            raise ValueError("装置Aの確率を入力してください。")
        if self.var_pB.get() in ("", self.placeholder_pB):
            raise ValueError("装置Bの確率を入力してください。")

        pA = int(self.var_pA.get())
        pB = int(self.var_pB.get())
        if not (0 <= pA <= 100 and 0 <= pB <= 100):
            raise ValueError("確率は 0〜100 の範囲で入力してください。")

        return self.portA, self.portB, pA, pB

    def _start_controller(self, portA, portB, pA, pB):
        import controller
        self.controller_loaded = True
        self.ctrl_thread = threading.Thread(
            target=controller.main,
            kwargs=dict(portA=portA, portB=portB, pA=pA, pB=pB),
            daemon=True
        )
        self.ctrl_thread.start()

    def start(self):
        if self.ctrl_thread and self.ctrl_thread.is_alive():
            messagebox.showinfo("情報", "すでに開始しています。")
            return

        self._auto_assign_ports()

        try:
            portA, portB, pA, pB = self._get_params()
            self._start_controller(portA, portB, pA, pB)
            self._update_status_and_buttons()
            print(f"=== UI: 開始しました ===\n(A={portA}, B={portB})\n")
        except Exception as e:
            messagebox.showerror("エラー", str(e))
            self._update_status_and_buttons()

    def pause(self):
        if not (self.ctrl_thread and self.ctrl_thread.is_alive()):
            self._update_status_and_buttons()
            return

        try:
            import controller
            if hasattr(controller, "request_stop"):
                controller.request_stop()
            elif hasattr(controller, "STOP"):
                controller.STOP = True
        except Exception:
            pass

        try:
            self.ctrl_thread.join(timeout=2.0)
        except Exception:
            pass

        self.ctrl_thread = None
        print("=== UI: 一時停止しました ===\n")
        self._update_status_and_buttons()

    def on_exit(self):
        if self.controller_loaded:
            try:
                import controller
                if hasattr(controller, "request_stop"):
                    controller.request_stop()
                elif hasattr(controller, "STOP"):
                    controller.STOP = True
            except Exception:
                pass

        try:
            sys.stdout = self._orig_stdout
            sys.stderr = self._orig_stderr
        except Exception:
            pass

        self.destroy()


if __name__ == "__main__":
    App().mainloop()