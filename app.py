"""
app.py
======
Frontend gráfico (Tkinter) para automação de switch Cisco.

Integra:
    - configure_switch.py  -> configura hostname + VLANs e salva na NVRAM
    - backup_switch.py     -> realiza backup da running-config
    - validation.py        -> valida hostname/VLANs aplicados

Todas as operações de rede rodam em uma thread separada para não travar
a interface enquanto o Netmiko está conectado ao switch.
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import threading
import queue
import datetime

from config import SWITCH
from configure_switch import configure_switch
from backup_switch import backup_switch
from validation import validate_switch


# =====================================================================
# PALETA DE CORES / ESTILO
# =====================================================================

BG_DARK = "#1e2530"        # fundo principal (sidebar/header)
BG_PANEL = "#f4f6f9"       # fundo dos painéis de conteúdo
BG_CARD = "#ffffff"        # fundo dos cards
ACCENT = "#2f80ed"         # azul destaque (Cisco-like)
ACCENT_DARK = "#1c5fc7"
SUCCESS = "#1e9e5c"
ERROR = "#d64545"
WARNING = "#e0a72a"
TEXT_MUTED = "#7d8695"
TEXT_DARK = "#1f2937"
CONSOLE_BG = "#0f1720"
CONSOLE_FG = "#d7e0ea"
CONSOLE_OK = "#4ade80"
CONSOLE_ERR = "#f87171"
CONSOLE_WARN = "#fbbf24"
CONSOLE_INFO = "#60a5fa"

FONT_FAMILY = "Segoe UI"


class StatusBadge(ttk.Frame):
    """Pequeno indicador visual de status (bolinha colorida + texto)."""

    STATES = {
        "idle": (TEXT_MUTED, "Aguardando"),
        "running": (WARNING, "Executando..."),
        "success": (SUCCESS, "OK"),
        "error": (ERROR, "Falhou"),
    }

    def __init__(self, master, **kwargs):
        super().__init__(master, style="Card.TFrame", **kwargs)
        self.canvas = tk.Canvas(self, width=12, height=12, highlightthickness=0,
                                 bg=BG_CARD)
        self.canvas.pack(side="left", padx=(0, 6))
        self.dot = self.canvas.create_oval(2, 2, 10, 10, fill=TEXT_MUTED, outline="")
        self.label = ttk.Label(self, text="Aguardando", style="Muted.TLabel")
        self.label.pack(side="left")
        self.set_state("idle")

    def set_state(self, state):
        color, text = self.STATES.get(state, self.STATES["idle"])
        self.canvas.itemconfig(self.dot, fill=color)
        self.label.configure(text=text, foreground=color if state != "idle" else TEXT_MUTED)


class SwitchAutomationApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Automação de Switch Cisco • VLAN Manager")
        self.geometry("1100x760")
        self.minsize(940, 600)
        self.configure(bg=BG_PANEL)

        # Abre já maximizada quando possível (evita conteúdo cortado
        # em telas menores). Em sistemas onde "zoomed" não existe
        # (ex: algumas distros Linux), o try/except evita erro.
        try:
            self.state("zoomed")
        except tk.TclError:
            pass

        self.result_queue = queue.Queue()
        self.vlan_rows = []
        self.task_running = False

        self._build_style()
        self._build_layout()
        self._poll_queue()

    # -----------------------------------------------------------------
    # ESTILO (ttk)
    # -----------------------------------------------------------------
    def _build_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure("TFrame", background=BG_PANEL)
        style.configure("Card.TFrame", background=BG_CARD)
        style.configure("Header.TFrame", background=BG_DARK)

        style.configure("TLabel", background=BG_PANEL, foreground=TEXT_DARK,
                         font=(FONT_FAMILY, 10))
        style.configure("Card.TLabel", background=BG_CARD, foreground=TEXT_DARK,
                         font=(FONT_FAMILY, 10))
        style.configure("Muted.TLabel", background=BG_CARD, foreground=TEXT_MUTED,
                         font=(FONT_FAMILY, 9))
        style.configure("Title.TLabel", background=BG_DARK, foreground="#ffffff",
                         font=(FONT_FAMILY, 16, "bold"))
        style.configure("Subtitle.TLabel", background=BG_DARK, foreground="#9fb0c9",
                         font=(FONT_FAMILY, 9))
        style.configure("SectionTitle.TLabel", background=BG_PANEL, foreground=TEXT_DARK,
                         font=(FONT_FAMILY, 11, "bold"))
        style.configure("CardTitle.TLabel", background=BG_CARD, foreground=TEXT_DARK,
                         font=(FONT_FAMILY, 11, "bold"))

        style.configure("TEntry", padding=5, fieldbackground="#ffffff")

        style.configure("Accent.TButton", background=ACCENT, foreground="#ffffff",
                         font=(FONT_FAMILY, 10, "bold"), padding=8, borderwidth=0)
        style.map("Accent.TButton",
                  background=[("active", ACCENT_DARK), ("disabled", "#a9c3ef")])

        style.configure("Neutral.TButton", background="#e7ebf1", foreground=TEXT_DARK,
                         font=(FONT_FAMILY, 10), padding=8, borderwidth=0)
        style.map("Neutral.TButton",
                  background=[("active", "#d7dee7"), ("disabled", "#f0f2f5")])

        style.configure("Danger.TButton", background=ERROR, foreground="#ffffff",
                         font=(FONT_FAMILY, 10, "bold"), padding=8, borderwidth=0)
        style.map("Danger.TButton", background=[("active", "#b13636")])

    # -----------------------------------------------------------------
    # LAYOUT GERAL
    # -----------------------------------------------------------------
    def _build_layout(self):
        self._build_header()

        body = ttk.Frame(self, style="TFrame")
        body.pack(fill="both", expand=True, padx=20, pady=(15, 20))
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        left_outer = ttk.Frame(body, style="TFrame")
        left_outer.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        right = ttk.Frame(body, style="TFrame")
        right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        # ------------------------------------------------------------
        # A coluna esquerda vira uma área ROLÁVEL: garante que, mesmo
        # em telas menores ou janelas redimensionadas, os cards de
        # baixo (como "Ações", com os botões) nunca fiquem escondidos
        # fora da área visível.
        # ------------------------------------------------------------
        left_canvas = tk.Canvas(left_outer, bg=BG_PANEL, highlightthickness=0)
        left_scrollbar = ttk.Scrollbar(left_outer, orient="vertical",
                                        command=left_canvas.yview)
        left = ttk.Frame(left_canvas, style="TFrame")

        left_window = left_canvas.create_window((0, 0), window=left, anchor="nw")

        def _update_scrollregion(event=None):
            left_canvas.configure(scrollregion=left_canvas.bbox("all"))

        def _match_inner_width(event):
            left_canvas.itemconfig(left_window, width=event.width)

        left.bind("<Configure>", _update_scrollregion)
        left_canvas.bind("<Configure>", _match_inner_width)
        left_canvas.configure(yscrollcommand=left_scrollbar.set)

        left_canvas.pack(side="left", fill="both", expand=True)
        left_scrollbar.pack(side="right", fill="y")

        def _on_mousewheel(event):
            left_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        left_canvas.bind("<Enter>", lambda e: left_canvas.bind_all("<MouseWheel>", _on_mousewheel))
        left_canvas.bind("<Leave>", lambda e: left_canvas.unbind_all("<MouseWheel>"))

        self._build_connection_card(left)
        self._build_vlan_card(left)
        self._build_hostname_card(left)
        self._build_actions_card(left)

        self._build_status_card(right)
        self._build_console(right)

    # -----------------------------------------------------------------
    # HEADER
    # -----------------------------------------------------------------
    def _build_header(self):
        header = ttk.Frame(self, style="Header.TFrame")
        header.pack(fill="x")

        inner = ttk.Frame(header, style="Header.TFrame")
        inner.pack(fill="x", padx=20, pady=14)

        ttk.Label(inner, text="🔧  Automação de Switch Cisco",
                  style="Title.TLabel").pack(anchor="w")
        ttk.Label(inner, text="Configuração de VLANs • Hostname • Backup • Validação (Netmiko)",
                  style="Subtitle.TLabel").pack(anchor="w")

    # -----------------------------------------------------------------
    # CARD: CONEXÃO
    # -----------------------------------------------------------------
    def _build_connection_card(self, parent):
        card = self._make_card(parent, "🔌  Conexão com o Switch")
        card.pack(fill="x", pady=(0, 14))

        info = ttk.Frame(card, style="Card.TFrame")
        info.pack(fill="x", padx=16, pady=(0, 14))

        self._info_row(info, "Endereço IP:", SWITCH.get("host", "-"))
        self._info_row(info, "Usuário:", SWITCH.get("username", "-"))
        self._info_row(info, "Tipo de dispositivo:", SWITCH.get("device_type", "-"))

        ttk.Label(card,
                  text="Definido em config.py — altere lá caso o switch mude de endereço.",
                  style="Muted.TLabel").pack(anchor="w", padx=16, pady=(0, 14))

    def _info_row(self, parent, label, value):
        row = ttk.Frame(parent, style="Card.TFrame")
        row.pack(fill="x", pady=2)
        ttk.Label(row, text=label, style="Muted.TLabel", width=18).pack(side="left")
        ttk.Label(row, text=value, style="Card.TLabel",
                  font=(FONT_FAMILY, 10, "bold")).pack(side="left")

    # -----------------------------------------------------------------
    # CARD: VLANS
    # -----------------------------------------------------------------
    def _build_vlan_card(self, parent):
        card = self._make_card(parent, "🧩  VLANs a Configurar")
        card.pack(fill="x", pady=(0, 14))

        table = ttk.Frame(card, style="Card.TFrame")
        table.pack(fill="x", padx=16, pady=(0, 8))

        header = ttk.Frame(table, style="Card.TFrame")
        header.pack(fill="x", pady=(0, 6))
        ttk.Label(header, text="ID", style="Muted.TLabel", width=8).pack(side="left")
        ttk.Label(header, text="Nome da VLAN", style="Muted.TLabel").pack(side="left")

        self.vlan_container = ttk.Frame(table, style="Card.TFrame")
        self.vlan_container.pack(fill="x")

        defaults = [(10, "VLAN_DADOS"), (20, "VLAN_VOZ"), (50, "VLAN_SEGURANCA")]
        for vlan_id, vlan_nome in defaults:
            self._add_vlan_row(vlan_id, vlan_nome)

        btns = ttk.Frame(card, style="Card.TFrame")
        btns.pack(fill="x", padx=16, pady=(4, 14))
        ttk.Button(btns, text="+ Adicionar VLAN", style="Neutral.TButton",
                   command=self._add_vlan_row).pack(side="left")

    def _add_vlan_row(self, vlan_id="", vlan_nome=""):
        row = ttk.Frame(self.vlan_container, style="Card.TFrame")
        row.pack(fill="x", pady=3)

        id_var = tk.StringVar(value=str(vlan_id) if vlan_id != "" else "")
        nome_var = tk.StringVar(value=vlan_nome)

        id_entry = ttk.Entry(row, textvariable=id_var, width=8)
        id_entry.pack(side="left", padx=(0, 8))

        nome_entry = ttk.Entry(row, textvariable=nome_var)
        nome_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        remove_btn = ttk.Button(row, text="✕", width=3, style="Neutral.TButton",
                                 command=lambda: self._remove_vlan_row(row, entry_tuple))
        remove_btn.pack(side="left")

        entry_tuple = (row, id_var, nome_var)
        self.vlan_rows.append(entry_tuple)

    def _remove_vlan_row(self, row, entry_tuple):
        if len(self.vlan_rows) <= 1:
            messagebox.showwarning("Aviso", "É necessário manter ao menos uma VLAN.")
            return
        row.destroy()
        self.vlan_rows.remove(entry_tuple)

    def _get_vlans(self):
        """Lê e valida as VLANs digitadas na interface."""
        vlans = []
        for _, id_var, nome_var in self.vlan_rows:
            id_str = id_var.get().strip()
            nome = nome_var.get().strip()

            if not id_str and not nome:
                continue

            if not id_str.isdigit():
                raise ValueError(f"ID de VLAN inválido: '{id_str}'")

            vlan_id = int(id_str)
            if not (1 <= vlan_id <= 4094):
                raise ValueError(f"ID de VLAN fora do intervalo (1-4094): {vlan_id}")

            if not nome:
                raise ValueError(f"VLAN {vlan_id} está sem nome.")

            vlans.append((vlan_id, nome))

        if not vlans:
            raise ValueError("Nenhuma VLAN válida foi informada.")

        return vlans

    # -----------------------------------------------------------------
    # CARD: HOSTNAME
    # -----------------------------------------------------------------
    def _build_hostname_card(self, parent):
        card = self._make_card(parent, "🏷️  Hostname do Switch")
        card.pack(fill="x", pady=(0, 14))

        row = ttk.Frame(card, style="Card.TFrame")
        row.pack(fill="x", padx=16, pady=(0, 14))

        self.hostname_var = tk.StringVar(value="SWITCH_AUTOMATIZADO")
        entry = ttk.Entry(row, textvariable=self.hostname_var, font=(FONT_FAMILY, 10))
        entry.pack(fill="x")

    # -----------------------------------------------------------------
    # CARD: AÇÕES
    # -----------------------------------------------------------------
    def _build_actions_card(self, parent):
        card = self._make_card(parent, "⚙️  Ações")
        card.pack(fill="x")

        grid = ttk.Frame(card, style="Card.TFrame")
        grid.pack(fill="x", padx=16, pady=(0, 16))

        self.btn_configure = ttk.Button(
            grid, text="▶  Aplicar Configuração", style="Accent.TButton",
            command=self.run_configure)
        self.btn_configure.pack(fill="x", pady=4)

        self.btn_backup = ttk.Button(
            grid, text="💾  Executar Backup", style="Neutral.TButton",
            command=self.run_backup)
        self.btn_backup.pack(fill="x", pady=4)

        self.btn_validate = ttk.Button(
            grid, text="✔  Validar Configuração", style="Neutral.TButton",
            command=self.run_validate)
        self.btn_validate.pack(fill="x", pady=4)

        ttk.Separator(grid).pack(fill="x", pady=8)

        self.btn_all = ttk.Button(
            grid, text="⚡  Executar Tudo (Config → Backup → Validação)",
            style="Accent.TButton", command=self.run_all)
        self.btn_all.pack(fill="x", pady=4)

    # -----------------------------------------------------------------
    # CARD: STATUS
    # -----------------------------------------------------------------
    def _build_status_card(self, parent):
        card = self._make_card(parent, "📊  Status das Operações")
        card.pack(fill="x", pady=(0, 14))

        box = ttk.Frame(card, style="Card.TFrame")
        box.pack(fill="x", padx=16, pady=(0, 14))

        self.status_configure = self._status_line(box, "Configuração (VLANs + Hostname)")
        self.status_save = self._status_line(box, "Salvar na NVRAM")
        self.status_backup = self._status_line(box, "Backup da configuração")
        self.status_validate = self._status_line(box, "Validação final")

    def _status_line(self, parent, label_text):
        row = ttk.Frame(parent, style="Card.TFrame")
        row.pack(fill="x", pady=5)
        ttk.Label(row, text=label_text, style="Card.TLabel").pack(side="left")
        badge = StatusBadge(row)
        badge.pack(side="right")
        return badge

    # -----------------------------------------------------------------
    # CONSOLE DE LOG
    # -----------------------------------------------------------------
    def _build_console(self, parent):
        card = self._make_card(parent, "🖥️  Console de Saída")
        card.pack(fill="both", expand=True)

        console_frame = tk.Frame(card, bg=CONSOLE_BG)
        console_frame.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        self.console = scrolledtext.ScrolledText(
            console_frame, bg=CONSOLE_BG, fg=CONSOLE_FG,
            insertbackground=CONSOLE_FG, font=("Consolas", 9),
            wrap="word", borderwidth=0, relief="flat", padx=10, pady=10)
        self.console.pack(fill="both", expand=True)

        self.console.tag_config("ok", foreground=CONSOLE_OK)
        self.console.tag_config("err", foreground=CONSOLE_ERR)
        self.console.tag_config("warn", foreground=CONSOLE_WARN)
        self.console.tag_config("info", foreground=CONSOLE_INFO)
        self.console.tag_config("muted", foreground=TEXT_MUTED)

        self.console.configure(state="disabled")

        clear_row = ttk.Frame(card, style="Card.TFrame")
        clear_row.pack(fill="x", padx=16, pady=(0, 14))
        ttk.Button(clear_row, text="Limpar console", style="Neutral.TButton",
                   command=self._clear_console).pack(side="right")

        self._log("Console pronto. Selecione uma ação para começar.", "muted")

    def _clear_console(self):
        self.console.configure(state="normal")
        self.console.delete("1.0", tk.END)
        self.console.configure(state="disabled")

    def _log(self, message, tag="info"):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        self.console.configure(state="normal")
        self.console.insert(tk.END, f"[{timestamp}] ", "muted")
        self.console.insert(tk.END, f"{message}\n", tag)
        self.console.see(tk.END)
        self.console.configure(state="disabled")

    # -----------------------------------------------------------------
    # HELPERS DE LAYOUT
    # -----------------------------------------------------------------
    def _make_card(self, parent, title):
        card = ttk.Frame(parent, style="Card.TFrame")
        ttk.Label(card, text=title, style="CardTitle.TLabel").pack(
            anchor="w", padx=16, pady=(14, 10))
        return card

    # -----------------------------------------------------------------
    # CONTROLE DE ESTADO DOS BOTÕES
    # -----------------------------------------------------------------
    def _set_running(self, running):
        self.task_running = running
        state = "disabled" if running else "normal"
        for btn in (self.btn_configure, self.btn_backup, self.btn_validate, self.btn_all):
            btn.configure(state=state)

    # -----------------------------------------------------------------
    # AÇÃO: APLICAR CONFIGURAÇÃO
    # -----------------------------------------------------------------
    def run_configure(self):
        if self.task_running:
            return
        try:
            vlans = self._get_vlans()
        except ValueError as erro:
            messagebox.showerror("Dados inválidos", str(erro))
            return

        hostname = self.hostname_var.get().strip()
        if not hostname:
            messagebox.showerror("Dados inválidos", "Informe um hostname válido.")
            return

        self._set_running(True)
        self.status_configure.set_state("running")
        self.status_save.set_state("running")
        self._log(f"Iniciando configuração do switch ({SWITCH['host']})...", "info")
        self._log(f"Hostname alvo: {hostname}", "info")
        for vlan_id, vlan_nome in vlans:
            self._log(f"  • VLAN {vlan_id} -> {vlan_nome}", "info")

        thread = threading.Thread(
            target=self._worker_configure, args=(hostname, vlans), daemon=True)
        thread.start()

    def _worker_configure(self, hostname, vlans):
        sucesso, resultado = configure_switch(hostname, vlans)
        self.result_queue.put(("configure", sucesso, resultado))

    # -----------------------------------------------------------------
    # AÇÃO: BACKUP
    # -----------------------------------------------------------------
    def run_backup(self):
        if self.task_running:
            return
        self._set_running(True)
        self.status_backup.set_state("running")
        self._log("Iniciando backup da configuração...", "info")

        thread = threading.Thread(target=self._worker_backup, daemon=True)
        thread.start()

    def _worker_backup(self):
        sucesso, resultado = backup_switch()
        self.result_queue.put(("backup", sucesso, resultado))

    # -----------------------------------------------------------------
    # AÇÃO: VALIDAÇÃO
    # -----------------------------------------------------------------
    def run_validate(self):
        if self.task_running:
            return
        try:
            vlans = self._get_vlans()
        except ValueError as erro:
            messagebox.showerror("Dados inválidos", str(erro))
            return

        hostname = self.hostname_var.get().strip()
        if not hostname:
            messagebox.showerror("Dados inválidos", "Informe um hostname válido.")
            return

        self._set_running(True)
        self.status_validate.set_state("running")
        self._log("Validando configuração aplicada no switch...", "info")

        thread = threading.Thread(
            target=self._worker_validate, args=(hostname, vlans), daemon=True)
        thread.start()

    def _worker_validate(self, hostname, vlans):
        sucesso, resultado = validate_switch(hostname, vlans)
        self.result_queue.put(("validate", sucesso, resultado))

    # -----------------------------------------------------------------
    # AÇÃO: EXECUTAR TUDO (sequência automática)
    # -----------------------------------------------------------------
    def run_all(self):
        if self.task_running:
            return
        try:
            vlans = self._get_vlans()
        except ValueError as erro:
            messagebox.showerror("Dados inválidos", str(erro))
            return

        hostname = self.hostname_var.get().strip()
        if not hostname:
            messagebox.showerror("Dados inválidos", "Informe um hostname válido.")
            return

        self._set_running(True)
        self.status_configure.set_state("running")
        self.status_save.set_state("running")
        self._log("Executando fluxo completo: Configuração → Backup → Validação", "info")

        thread = threading.Thread(
            target=self._worker_run_all, args=(hostname, vlans), daemon=True)
        thread.start()

    def _worker_run_all(self, hostname, vlans):
        sucesso, resultado = configure_switch(hostname, vlans)
        self.result_queue.put(("configure", sucesso, resultado))
        if not sucesso:
            return  # aborta o fluxo se a configuração falhar

        self.result_queue.put(("__log__", True, ("Iniciando backup...", "info")))
        sucesso_backup, resultado_backup = backup_switch()
        self.result_queue.put(("backup", sucesso_backup, resultado_backup))

        self.result_queue.put(("__log__", True, ("Validando configuração...", "info")))
        sucesso_val, resultado_val = validate_switch(hostname, vlans)
        self.result_queue.put(("validate", sucesso_val, resultado_val))

    # -----------------------------------------------------------------
    # FILA DE RESULTADOS (thread -> interface)
    # -----------------------------------------------------------------
    def _poll_queue(self):
        try:
            while True:
                origem, sucesso, resultado = self.result_queue.get_nowait()
                self._handle_result(origem, sucesso, resultado)
        except queue.Empty:
            pass
        self.after(150, self._poll_queue)

    def _handle_result(self, origem, sucesso, resultado):
        if origem == "__log__":
            texto, tag = resultado
            self._log(texto, tag)
            return

        if origem == "configure":
            if sucesso:
                self.status_configure.set_state("success")
                self.status_save.set_state("success")
                self._log(resultado, "ok")
            else:
                self.status_configure.set_state("error")
                self.status_save.set_state("error")
                self._log(f"Erro na configuração: {resultado}", "err")
                messagebox.showerror("Erro na configuração", str(resultado))
            self._set_running(False)

        elif origem == "backup":
            if sucesso:
                self.status_backup.set_state("success")
                self._log(f"Backup salvo em: {resultado}", "ok")
            else:
                self.status_backup.set_state("error")
                self._log(f"Erro no backup: {resultado}", "err")
                messagebox.showerror("Erro no backup", str(resultado))
            self._set_running(False)

        elif origem == "validate":
            if sucesso:
                self.status_validate.set_state("success")
                self._log(str(resultado), "ok")
            else:
                self.status_validate.set_state("error")
                if isinstance(resultado, list):
                    self._log("Divergências encontradas na validação:", "warn")
                    for item in resultado:
                        self._log(f"  ❌ {item}", "err")
                    aviso = "\n".join(resultado)
                    messagebox.showwarning(
                        "Configuração fora do padrão",
                        f"Foram encontradas divergências:\n\n{aviso}")
                else:
                    self._log(f"Erro na validação: {resultado}", "err")
                    messagebox.showerror("Erro na validação", str(resultado))
            self._set_running(False)


if __name__ == "__main__":
    app = SwitchAutomationApp()
    app.mainloop()