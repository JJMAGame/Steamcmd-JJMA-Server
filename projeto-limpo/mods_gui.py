#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Interface grafica para listar e atualizar os addons do servidor GMod.

Uso normal:
    python mods_gui.py

Uso de teste (imprime a lista no terminal, sem abrir janela):
    python mods_gui.py --list

A lista mostra Nome, Tipo e Peso de cada addon presente no cache do Workshop.
Ha dois modos de atualizacao:
- "Baixar / atualizar (sem apagar)": baixa/atualiza a colecao e sincroniza a GUI.
- "Baixar, atualizar e limpar": alem disso, apaga do cache os addons que nao
  estao mais na colecao do Steam (via limpar_addons_ausentes.py).
Os dois executam o baixar_addons.bat com /sem-pausa; o segundo adiciona /limpar.
"""

from __future__ import annotations

import io
import lzma
import pathlib
import queue
import struct
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk

try:
    from limpar_addons_ausentes import read_log_text
except ImportError:
    def read_log_text(path):
        return path.read_text(encoding="utf-8", errors="replace")

GMOD_DIR = pathlib.Path(__file__).resolve().parent
CACHE_DIR = GMOD_DIR / "steam_cache" / "content" / "4000"
UPDATER_BAT = GMOD_DIR / "baixar_addons.bat"
UPDATE_LOG = GMOD_DIR / "garrysmod" / "data" / "workshop_download_last.log"
COLLECTION_ID = "3856406780"
COLLECTION_NAME = "Pill Caos"

APP_BG = "#f3f5f8"
CARD_BG = "#ffffff"
TEXT = "#0f172a"
MUTED = "#64748b"
ACCENT = "#2563eb"
ACCENT_ACTIVE = "#1d4ed8"
BORDER = "#e2e8f0"


# ---------------------------------------------------------------------------
# Leitura dos addons do cache do Workshop
# ---------------------------------------------------------------------------

def _read_cstr(fh):
    data = bytearray()
    while True:
        byte = fh.read(1)
        if not byte or byte == b"\x00":
            return data.decode("utf-8", "replace")
        data += byte
        if len(data) > 16384:
            raise ValueError("string muito longa no cabecalho GMA")


def _parse_gma_stream(fh):
    """Retorna (nome_do_addon, [(caminho, tamanho), ...])."""
    if fh.read(4) != b"GMAD":
        raise ValueError("assinatura GMAD ausente")
    version = fh.read(1)
    if not version:
        raise ValueError("cabecalho GMA incompleto")
    fh.read(16)  # steamid + timestamp
    _read_cstr(fh)  # required content
    name = _read_cstr(fh)
    _read_cstr(fh)  # descricao
    _read_cstr(fh)  # autor
    fh.read(4)  # versao do addon
    entries = []
    while True:
        raw = fh.read(4)
        if len(raw) < 4:
            break
        number = struct.unpack("<I", raw)[0]
        if number == 0:
            break
        entry = _read_cstr(fh).replace("\\", "/")
        raw_size = fh.read(8)
        raw_crc = fh.read(4)
        if len(raw_size) != 8 or len(raw_crc) != 4:
            raise ValueError("entrada GMA truncada")
        entries.append((entry, struct.unpack("<q", raw_size)[0]))
    return name, entries


def _read_archive(path):
    """Le um GMA (normal ou legacy.bin comprimido com LZMA) e retorna nome e arquivos."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(4)
        if head == b"GMAD":
            with open(path, "rb") as fh:
                return _parse_gma_stream(fh)
        if head[:1] == b"\x5d" or path.suffix.lower() == ".bin":
            with lzma.open(path, "rb") as fh:
                data = fh.read()
            if data[:4] != b"GMAD":
                return None
            return _parse_gma_stream(io.BytesIO(data))
    except (OSError, EOFError, lzma.LZMAError, ValueError, struct.error):
        return None
    return None


def _classify_mod(name, entries):
    lower = name.casefold()
    paths = [entry.casefold() for entry, _size in entries]

    for path in paths:
        parts = path.split("/")
        if (
            len(parts) == 3
            and parts[0] == "gamemodes"
            and parts[2] == parts[1] + ".txt"
        ):
            return "Gamemode"

    if any(
        path.endswith(".bsp") and "maps" in path.split("/")[:-1]
        for path in paths
    ):
        return "Mapa"

    if lower.startswith("[pill pack]") or (
        "pill pack" in lower and "materials" not in lower
    ):
        return "Pill Pack"
    if "pill base" in lower:
        return "Base de Pills"
    if "pill climbing" in lower:
        return "Addon de Pills"
    if "materials" in lower:
        return "Materiais"
    if "shader" in lower:
        return "Shaders"
    if "camera system" in lower:
        return "Sistema de Câmeras"
    if "workshop downloader" in lower or "addon share" in lower:
        return "Ferramenta"
    if "playermodel selector" in lower:
        return "Seletor de Modelos"
    if "fix" in lower:
        return "Correção de Mapa"
    if any(token in lower for token in ("swep", "drinks", "beer", "lantern", "motion tracker")):
        return "SWEP"
    if " pet" in lower:
        return "Pet"

    if any(path.startswith("lua/weapons/") for path in paths):
        return "SWEP"
    if any(path.startswith("models/") for path in paths):
        return "Modelos"
    if any(path.startswith("materials/") or path.startswith("sound/") for path in paths):
        return "Conteúdo"
    return "Mod"


def format_size(size):
    if size >= 1024 ** 3:
        return f"{size / 1024 ** 3:.2f}".replace(".", ",") + " GB"
    if size >= 1024 ** 2:
        return f"{size / 1024 ** 2:.1f}".replace(".", ",") + " MB"
    if size >= 1024:
        return f"{size / 1024:.0f} KB"
    return f"{size} B"


def scan_mods():
    """Le o cache e devolve [{id, name, type, size}, ...]."""
    if not CACHE_DIR.is_dir():
        raise RuntimeError(f"Pasta do cache nao encontrada: {CACHE_DIR}")

    mods = []
    folders = [
        p for p in CACHE_DIR.iterdir()
        if p.is_dir() and p.name.strip().isdigit()
    ]
    for folder in sorted(folders, key=lambda p: int(p.name.strip())):
        addon_id = folder.name.strip()
        size = 0
        title = ""
        all_entries = []
        archive_found = False
        for path in sorted(folder.rglob("*")):
            if not path.is_file():
                continue
            try:
                size += path.stat().st_size
            except OSError:
                pass
            if path.parent != folder:
                continue
            parsed = _read_archive(path)
            if parsed is None:
                continue
            archive_found = True
            name, entries = parsed
            if not title and name.strip():
                title = name.strip()
            all_entries.extend(entries)
        if not title:
            title = addon_id
        mod_type = _classify_mod(title, all_entries) if archive_found else "Desconhecido"
        mods.append({
            "id": addon_id,
            "name": title,
            "type": mod_type,
            "size": size,
        })

    mods.sort(key=lambda m: (m["name"].casefold(), int(m["id"])))
    return mods


# ---------------------------------------------------------------------------
# Acoes do sistema
# ---------------------------------------------------------------------------

def server_is_running():
    """True se houver qualquer srcds*.exe rodando (servidor ou downloader)."""
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        out = subprocess.check_output(
            ["tasklist", "/FO", "CSV", "/NH"],
            stderr=subprocess.DEVNULL,
            creationflags=flags,
        )
        text = out.decode("mbcs", "replace")
        return any(
            line.lstrip('"').lower().startswith("srcds")
            for line in text.splitlines()
        )
    except Exception:
        return False


def _tail_text(text, limit=1400):
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return "..." + text[-limit:]


# ---------------------------------------------------------------------------
# Interface
# ---------------------------------------------------------------------------

class ModsWindow:
    def __init__(self, root):
        self.root = root
        self.mods = []
        self.busy = False
        self.queue = queue.Queue()
        self._sort_col = "name"
        self._sort_dir = 1

        self.root.title("Mods do Servidor — GMod Playtest")
        self.root.configure(bg=APP_BG)
        self.root.minsize(760, 480)
        self.root.geometry("920x620")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._build_ui()
        self.root.update_idletasks()
        width, height = 920, 620
        x = max(0, (self.root.winfo_screenwidth() - width) // 2)
        y = max(0, (self.root.winfo_screenheight() - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

        self.root.after(50, self._begin_scan)
        self.root.after(100, self._poll_queue)

    def _build_ui(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("Root.TFrame", background=APP_BG)
        style.configure(
            "Title.TLabel", background=APP_BG, foreground=TEXT,
            font=("Segoe UI", 18, "bold"),
        )
        style.configure(
            "Sub.TLabel", background=APP_BG, foreground=MUTED,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Status.TLabel", background=APP_BG, foreground=MUTED,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Mods.Treeview",
            background=CARD_BG, fieldbackground=CARD_BG, foreground=TEXT,
            rowheight=30, font=("Segoe UI", 10), borderwidth=0,
        )
        style.map(
            "Mods.Treeview",
            background=[("selected", "#dbeafe")],
            foreground=[("selected", "#1e3a8a")],
        )
        style.configure(
            "Mods.Treeview.Heading",
            background="#e8edf4", foreground="#334155",
            font=("Segoe UI", 10, "bold"), relief="flat", padding=(8, 8),
        )
        style.map("Mods.Treeview.Heading", background=[("active", "#d6dee9")])
        style.configure(
            "Primary.TButton",
            background=ACCENT, foreground="#ffffff",
            font=("Segoe UI", 10, "bold"), padding=(16, 10), borderwidth=0,
        )
        style.map(
            "Primary.TButton",
            background=[("active", ACCENT_ACTIVE), ("disabled", "#93c5fd")],
            foreground=[("disabled", "#eff6ff")],
        )
        style.configure(
            "Danger.TButton",
            background="#dc2626", foreground="#ffffff",
            font=("Segoe UI", 10, "bold"), padding=(16, 10), borderwidth=0,
        )
        style.map(
            "Danger.TButton",
            background=[("active", "#b91c1c"), ("disabled", "#fca5a5")],
            foreground=[("disabled", "#fef2f2")],
        )
        style.configure(
            "Secondary.TButton",
            background="#e2e8f0", foreground=TEXT,
            font=("Segoe UI", 10), padding=(14, 10), borderwidth=0,
        )
        style.map(
            "Secondary.TButton",
            background=[("active", "#cbd5e1"), ("disabled", "#f1f5f9")],
            foreground=[("disabled", "#94a3b8")],
        )
        style.configure(
            "Accent.Horizontal.TProgressbar",
            troughcolor="#e2e8f0", background=ACCENT, borderwidth=0,
            lightcolor=ACCENT, darkcolor=ACCENT,
        )

        header = ttk.Frame(self.root, style="Root.TFrame", padding=(24, 20, 24, 10))
        header.pack(fill="x")
        ttk.Label(header, text="Mods do Servidor", style="Title.TLabel").pack(anchor="w")
        self.subtitle_var = tk.StringVar(value="Carregando addons...")
        ttk.Label(header, textvariable=self.subtitle_var, style="Sub.TLabel").pack(
            anchor="w", pady=(6, 0)
        )

        table_frame = ttk.Frame(self.root, style="Root.TFrame")
        table_frame.pack(fill="both", expand=True, padx=24, pady=(4, 10))
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        self.headings = {"name": "Nome", "type": "Tipo", "size": "Peso"}
        self.tree = ttk.Treeview(
            table_frame,
            columns=("name", "type", "size"),
            show="headings",
            selectmode="browse",
            style="Mods.Treeview",
        )
        for column, label in self.headings.items():
            self.tree.heading(
                column, text=label,
                anchor="e" if column == "size" else "w",
                command=lambda c=column: self._sort_by(c),
            )
        self.tree.column("name", width=490, minwidth=260, stretch=True, anchor="w")
        self.tree.column("type", width=190, minwidth=150, stretch=False, anchor="w")
        self.tree.column("size", width=110, minwidth=90, stretch=False, anchor="e")
        self.tree.tag_configure("odd", background="#f8fafc")
        self.tree.tag_configure("even", background=CARD_BG)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        footer = ttk.Frame(self.root, style="Root.TFrame", padding=(24, 0, 24, 16))
        footer.pack(fill="x")
        button_row = ttk.Frame(footer, style="Root.TFrame")
        button_row.pack(fill="x")

        self.update_btn = ttk.Button(
            button_row,
            text="Baixar / atualizar (sem apagar)",
            style="Primary.TButton",
            command=self._on_update,
        )
        self.update_btn.pack(side="left")
        self.clean_update_btn = ttk.Button(
            button_row,
            text="Baixar, atualizar e limpar",
            style="Danger.TButton",
            command=self._on_update_and_clean,
        )
        self.clean_update_btn.pack(side="left", padx=(10, 0))
        self.reload_btn = ttk.Button(
            button_row,
            text="Recarregar lista",
            style="Secondary.TButton",
            command=self._on_reload,
        )
        self.reload_btn.pack(side="left", padx=(10, 0))
        self.progress = ttk.Progressbar(
            button_row, mode="indeterminate",
            style="Accent.Horizontal.TProgressbar", length=160,
        )

        ttk.Label(
            footer,
            text="Feche o servidor antes de atualizar. O modo 'limpar' apaga addons que não estão mais na coleção do Steam.",
            style="Status.TLabel",
        ).pack(anchor="w", pady=(12, 3))
        self.status_var = tk.StringVar(value="Pronto.")
        ttk.Label(footer, textvariable=self.status_var, style="Status.TLabel").pack(anchor="w")

        self.update_btn.configure(state="disabled")
        self.clean_update_btn.configure(state="disabled")
        self.reload_btn.configure(state="disabled")

    # -- estado -------------------------------------------------------------

    def _set_busy(self, busy):
        self.busy = busy
        state = "disabled" if busy else "normal"
        self.update_btn.configure(state=state)
        self.clean_update_btn.configure(state=state)
        self.reload_btn.configure(state=state)
        if busy:
            if not self.progress.winfo_manager():
                self.progress.pack(side="right", padx=(12, 0))
            self.progress.start(12)
        else:
            self.progress.stop()
            self.progress.pack_forget()

    def _start_worker(self, job):
        threading.Thread(target=job, daemon=True).start()

    def _poll_queue(self):
        while True:
            try:
                kind, payload = self.queue.get_nowait()
            except queue.Empty:
                break
            self._handle_result(kind, payload)
        self.root.after(100, self._poll_queue)

    def _handle_result(self, kind, payload):
        if kind == "scan_done":
            self.mods = payload
            self._render_tree()
            self._set_busy(False)
            if self.mods:
                self.status_var.set("Lista carregada.")
            else:
                self.status_var.set(
                    "Nenhum addon encontrado. Use Baixar / atualizar."
                )
        elif kind == "scan_error":
            self._set_busy(False)
            self.status_var.set("Falha ao carregar a lista.")
            messagebox.showerror(
                "Mods do Servidor",
                "Não foi possível carregar a lista de addons:\n\n" + str(payload),
                parent=self.root,
            )
        elif kind == "update_done":
            returncode, output, limpar = payload
            if returncode == 0:
                if limpar:
                    self.status_var.set(
                        "Atualização e limpeza concluídas. Recarregando a lista..."
                    )
                else:
                    self.status_var.set("Atualização concluída. Recarregando a lista...")
                self._begin_scan(force=True)
            else:
                self._set_busy(False)
                self.status_var.set("Falha ao atualizar os addons.")
                tail = _tail_text(output)
                if tail:
                    message = (
                        "Não foi possível atualizar os addons. Veja as mensagens abaixo."
                        + "\n\n" + tail
                    )
                else:
                    message = (
                        "Não foi possível atualizar os addons "
                        f"(código de saída {returncode}).\n\n"
                        "Nenhuma mensagem foi capturada no log do atualizador."
                    )
                messagebox.showerror(
                    "Mods do Servidor",
                    message,
                    parent=self.root,
                )
        elif kind == "update_error":
            self._set_busy(False)
            self.status_var.set("Falha ao iniciar a atualização.")
            messagebox.showerror(
                "Mods do Servidor",
                "Erro ao executar baixar_addons.bat:\n\n" + str(payload),
                parent=self.root,
            )

    # -- lista --------------------------------------------------------------

    def _sort_by(self, column):
        if self._sort_col == column:
            self._sort_dir *= -1
        else:
            self._sort_col = column
            self._sort_dir = 1
        self._render_tree()

    def _render_tree(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        def key(mod):
            value = mod[self._sort_col]
            return value.casefold() if isinstance(value, str) else value

        ordered = sorted(self.mods, key=key, reverse=self._sort_dir < 0)
        for index, mod in enumerate(ordered):
            self.tree.insert(
                "", "end", iid=mod["id"],
                values=(mod["name"], mod["type"], format_size(mod["size"])),
                tags=("odd" if index % 2 else "even",),
            )
        self.tree.yview_moveto(0.0)

        for column, label in self.headings.items():
            suffix = ""
            if column == self._sort_col:
                suffix = "  ▼" if self._sort_dir < 0 else "  ▲"
            self.tree.heading(column, text=label + suffix)

        count = len(self.mods)
        total = sum(m["size"] for m in self.mods)
        if count:
            plural = "s" if count != 1 else ""
            self.subtitle_var.set(
                f"{count} mod{plural}  •  {format_size(total)}  •  "
                f"Coleção {COLLECTION_NAME} ({COLLECTION_ID})"
            )
        else:
            self.subtitle_var.set("Nenhum addon encontrado no cache")

    # -- operacoes ----------------------------------------------------------

    def _begin_scan(self, force=False):
        if self.busy and not force:
            return
        self._set_busy(True)
        self.status_var.set("Carregando lista de mods...")
        self._start_worker(self._scan_job)

    def _scan_job(self):
        try:
            mods = scan_mods()
        except Exception as exc:
            self.queue.put(("scan_error", str(exc)))
        else:
            self.queue.put(("scan_done", mods))

    def _on_reload(self):
        if self.busy:
            return
        self.status_var.set("Atualizando lista...")
        self._begin_scan()

    def _on_update(self):
        self._start_update(limpar=False)

    def _on_update_and_clean(self):
        if self.busy:
            return
        confirmed = messagebox.askyesno(
            "Baixar, atualizar e limpar",
            "Isso vai baixar/atualizar a coleção e depois APAGAR do cache local "
            "os addons que não estão mais na coleção do Steam.\n\n"
            "Mapas e gamemodes extraídos desses addons também serão removidos. "
            "O servidor precisa estar fechado.\n\nContinuar?",
            parent=self.root,
        )
        if confirmed:
            self._start_update(limpar=True)

    def _start_update(self, limpar):
        if self.busy:
            return
        if not UPDATER_BAT.is_file():
            messagebox.showerror(
                "Mods do Servidor",
                "Arquivo baixar_addons.bat não encontrado na pasta do servidor.",
                parent=self.root,
            )
            return
        if server_is_running():
            messagebox.showwarning(
                "Servidor em execução",
                "Feche o servidor antes de atualizar os addons.",
                parent=self.root,
            )
            return
        self._set_busy(True)
        if limpar:
            self.status_var.set(
                "Baixando/atualizando e limpando addons ausentes... "
                "aguarde na janela do atualizador."
            )
        else:
            self.status_var.set(
                "Atualizando e baixando addons... aguarde na janela do atualizador."
            )
        self._start_worker(lambda: self._update_job(limpar))
        self.root.update_idletasks()

    def _update_job(self, limpar):
        try:
            args = ["cmd.exe", "/c", str(UPDATER_BAT), "/sem-pausa"]
            if limpar:
                args.append("/limpar")
            proc = subprocess.run(
                args,
                cwd=str(GMOD_DIR),
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
            try:
                output = read_log_text(UPDATE_LOG)
            except OSError:
                output = ""
            self.queue.put(
                ("update_done", (proc.returncode, output, limpar))
            )
        except Exception as exc:
            self.queue.put(("update_error", str(exc)))

    def _on_close(self):
        if self.busy:
            messagebox.showinfo(
                "Mods do Servidor",
                "Aguarde a operação em andamento terminar antes de fechar.",
                parent=self.root,
            )
            return
        self.root.destroy()


def _print_list():
    mods = scan_mods()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    for mod in mods:
        print(f"{mod['id']:>10}  {mod['type']:<20}  {format_size(mod['size']):>10}  {mod['name']}")
    print()
    print(f"{len(mods)} mods, total {format_size(sum(m['size'] for m in mods))}")
    return 0


def main(argv):
    if "--list" in argv:
        return _print_list()
    root = tk.Tk()
    ModsWindow(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
