#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sincroniza mapas e gamemodes do Workshop para as pastas que a GUI do srcds le.

Uso:
    python sincronizar_gui.py
    python sincronizar_gui.py --dry-run

O script varre o cache da colecao (GMA e legacy.bin), encontra mapas (.bsp/.nav)
dentro de mapas/ e gamemodes com <nome>.txt, extrai e copia esses arquivos para
garrysmod/maps e garrysmod/gamemodes. Um manifesto em
garrysmod/data/gui_sync_manifest.json registra o que foi copiado pelo script,
para atualizar/remover somente o que foi gerenciado por ele.

O gmad.exe e procurado automaticamente. Se nao for encontrado, o script abre um
seletor pedindo o executavel do Garry's Mod (gmod.exe/gmod_win64.exe) ou o
proprio gmad.exe, descobre a pasta bin a partir dele e salva o caminho em
garrysmod/data/gui_sync_config.json para as proximas execucoes.
"""

from __future__ import annotations

import filecmp
import json
import lzma
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile
import time

GMOD_DIR = pathlib.Path(__file__).resolve().parent
GARRY_DIR = GMOD_DIR / "garrysmod"
CACHE_DIR = GMOD_DIR / "steam_cache" / "content" / "4000"
MAPS_DIR = GARRY_DIR / "maps"
GAMEMODES_DIR = GARRY_DIR / "gamemodes"
MANIFEST_PATH = GARRY_DIR / "data" / "gui_sync_manifest.json"
CONFIG_PATH = GARRY_DIR / "data" / "gui_sync_config.json"

BASE_MAPS = {
    "gm_construct.bsp", "gm_construct.nav",
    "gm_flatgrass.bsp", "gm_flatgrass.nav",
}
BASE_GAMEMODES = {"base", "sandbox", "terrortown"}

def _gmad_candidate(env_var, fallback):
    base = os.environ.get(env_var) or fallback
    return pathlib.Path(base) / "Steam" / "steamapps" / "common" / "GarrysMod" / "bin" / "gmad.exe"


GMAD_CANDIDATES = [
    _gmad_candidate("ProgramFiles(x86)", r"C:\Program Files (x86)"),
    _gmad_candidate("ProgramFiles", r"C:\Program Files"),
]


class SyncError(Exception):
    pass


def log(message=""):
    print(message, flush=True)


def gmad_from_selection(selected):
    """A partir do executavel do GMod (ou de outro exe da instalacao), acha o gmad.exe."""
    try:
        path = pathlib.Path(selected).expanduser()
        if not path.exists():
            return None
        if path.is_file() and path.name.lower() == "gmad.exe":
            return path.resolve()
        base = path if path.is_dir() else path.parent
        # Ex.: ...\GarrysMod\gmod.exe -> ...\GarrysMod\bin\gmad.exe
        # Ex.: ...\GarrysMod\bin\gmod.exe -> ...\GarrysMod\bin\gmad.exe
        for ancestor in [base] + list(base.parents)[:3]:
            candidates = []
            if ancestor.name.lower() == "bin":
                candidates.extend([
                    ancestor / "gmad.exe",
                    ancestor / "win64" / "gmad.exe",
                ])
            candidates.extend([
                ancestor / "bin" / "gmad.exe",
                ancestor / "bin" / "win64" / "gmad.exe",
                ancestor / "gmad.exe",
            ])
            for candidate in candidates:
                try:
                    if candidate.is_file():
                        return candidate.resolve()
                except OSError:
                    pass
    except OSError:
        pass
    return None


def load_gui_config():
    if not CONFIG_PATH.is_file():
        return {}
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_gui_config(gmad_exe, selected_exe=None):
    data = load_gui_config()
    data["gmad_exe"] = str(pathlib.Path(gmad_exe).resolve())
    if selected_exe:
        data["gmod_exe"] = str(pathlib.Path(selected_exe).resolve())
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_PATH.with_name(CONFIG_PATH.name + ".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    os.replace(tmp, CONFIG_PATH)


def choose_gmod_executable():
    """Pede o executavel do GMod; retorna (executavel_escolhido, gmad) ou (None, None)."""
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox
    except Exception as exc:
        raise SyncError(
            "gmad.exe nao foi encontrado e o seletor grafico (Tkinter) nao esta "
            "disponivel neste Python. Use um Python com Tkinter ou defina a "
            "variavel de ambiente GMOD_GMAD apontando para o gmad.exe."
        ) from exc

    root = tk.Tk()
    root.withdraw()
    try:
        root.attributes("-topmost", True)
        filetypes = [
            (
                "Executaveis do GMod (gmod.exe, gmod_win64.exe, gmad.exe)",
                "gmod.exe gmod_win64.exe gmad.exe",
            ),
            ("Executaveis (*.exe)", "*.exe"),
            ("Todos os arquivos", "*.*"),
        ]
        while True:
            selected = filedialog.askopenfilename(
                parent=root,
                title="Onde esta o seu Garry's Mod? Selecione o executavel gmod.exe",
                filetypes=filetypes,
            )
            if not selected:
                return None, None
            gmad = gmad_from_selection(selected)
            if gmad:
                return selected, gmad
            messagebox.showerror(
                "Garry's Mod",
                "Nao encontrei bin\\gmad.exe a partir desse arquivo.\n\n"
                "Selecione o gmod.exe (ou gmod_win64.exe) na pasta do Garry's Mod, "
                "ou o gmad.exe dentro da pasta bin.",
                parent=root,
            )
    finally:
        root.destroy()


def find_gmad():
    env_path = os.environ.get("GMOD_GMAD")
    if env_path:
        candidate = pathlib.Path(env_path)
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            pass

    config = load_gui_config()
    saved_gmad = config.get("gmad_exe")
    if isinstance(saved_gmad, str):
        candidate = pathlib.Path(saved_gmad)
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            pass
    saved_gmod = config.get("gmod_exe")
    if isinstance(saved_gmod, str):
        found = gmad_from_selection(saved_gmod)
        if found:
            try:
                save_gui_config(found, saved_gmod)
            except OSError:
                pass
            return found

    for path in GMAD_CANDIDATES:
        try:
            if path.is_file():
                return path
        except OSError:
            pass

    log("gmad.exe nao encontrado automaticamente.")
    log("Abrindo seletor: onde esta o seu Garry's Mod? Selecione o executavel do GMod (gmod.exe).")
    selected, gmad = choose_gmod_executable()
    if not selected or not gmad:
        raise SyncError(
            "Selecao cancelada. Sem o gmad.exe nao e possivel sincronizar os "
            "mapas/gamemodes da GUI. Rode o atualizar addons novamente ou "
            "defina GMOD_GMAD."
        )
    try:
        save_gui_config(gmad, selected)
    except OSError as exc:
        log(f"AVISO: nao consegui salvar o caminho do gmad.exe: {exc}")
    log(f"gmad.exe selecionado: {gmad}")
    log(f"Caminho salvo em: {CONFIG_PATH}")
    return gmad


def read_cstr(fh):
    data = bytearray()
    while True:
        byte = fh.read(1)
        if not byte or byte == b"\x00":
            return data.decode("utf-8", "replace")
        data += byte
        if len(data) > 8192:
            raise ValueError("string muito longa no cabecalho GMA")


def parse_gma_entries(path):
    """Le apenas o indice do GMA e retorna [(caminho, tamanho), ...]."""
    with open(path, "rb") as fh:
        if fh.read(4) != b"GMAD":
            raise ValueError("assinatura GMAD ausente")
        version = fh.read(1)
        if not version:
            raise ValueError("cabecalho GMA incompleto")
        fh.read(16)  # steamid + timestamp
        for _ in range(4):  # required content, nome, descricao, autor
            read_cstr(fh)
        fh.read(4)  # versao do addon
        entries = []
        while True:
            raw = fh.read(4)
            if len(raw) != 4:
                raise ValueError("indice GMA truncado")
            number = struct.unpack("<I", raw)[0]
            if number == 0:
                break
            name = read_cstr(fh).replace("\\", "/")
            raw_size = fh.read(8)
            raw_crc = fh.read(4)
            if len(raw_size) != 8 or len(raw_crc) != 4:
                raise ValueError("entrada GMA truncada")
            size = struct.unpack("<q", raw_size)[0]
            entries.append((name, size))
        return entries


def scan_archives(work):
    """Le todos os addons do cache, descompactando legacy.bin (LZMA) em temporarios."""
    if not CACHE_DIR.is_dir():
        raise SyncError(f"Pasta do cache do Workshop nao encontrada: {CACHE_DIR}")
    addon_dirs = sorted(
        (p for p in CACHE_DIR.iterdir() if p.is_dir()), key=lambda p: p.name
    )
    archives = []
    for addon_dir in addon_dirs:
        files = sorted(
            (p for p in addon_dir.iterdir() if p.is_file()), key=lambda p: p.name
        )
        for source in files:
            try:
                if source.stat().st_size < 8:
                    continue
                with open(source, "rb") as fh:
                    magic = fh.read(4)
            except OSError as exc:
                log(f"AVISO: nao consegui ler {source.name}: {exc}")
                continue

            gma_path = None
            is_legacy = False
            if magic == b"GMAD":
                gma_path = source
            elif magic[:1] == b"\x5d" or source.suffix.lower() == ".bin":
                # Addons antigos vindos do Workshop podem ser GMAs comprimidos com LZMA.
                candidate = work / f"legacy_{addon_dir.name}_{len(archives)}.gma"
                try:
                    with lzma.open(source, "rb") as src, open(candidate, "wb") as dst:
                        shutil.copyfileobj(src, dst, length=1024 * 1024)
                    with open(candidate, "rb") as fh:
                        if fh.read(4) != b"GMAD":
                            raise ValueError("nao comeca com GMAD apos descompactar")
                except (lzma.LZMAError, EOFError, OSError, ValueError):
                    try:
                        candidate.unlink()
                    except OSError:
                        pass
                    if source.suffix.lower() == ".bin":
                        log(f"AVISO: {source.name} nao e um addon LZMA legivel; ignorado.")
                    continue
                gma_path = candidate
                is_legacy = True
            else:
                continue

            try:
                entries = parse_gma_entries(gma_path)
            except Exception as exc:
                log(f"AVISO: indice de {source.name} ignorado: {exc}")
                if is_legacy:
                    try:
                        gma_path.unlink()
                    except OSError:
                        pass
                continue

            archives.append({
                "addon": addon_dir.name,
                "file": source.name,
                "gma": gma_path,
                "legacy": is_legacy,
                "entries": entries,
            })

    if not archives:
        raise SyncError(
            "Nenhum addon GMA/legado encontrado no cache da colecao. "
            "Rode o download dos addons primeiro."
        )
    log(f"Addons analisados: {len(archives)} arquivo(s) em {len(addon_dirs)} pasta(s).")
    return archives


def discover_assets(archives):
    """Descobre mapas e gamemodes reais (com metadata <nome>.txt) em todos os addons."""
    gamemode_names = {}  # chave minuscula -> nome original
    for archive in archives:
        for name, _size in archive["entries"]:
            parts = name.split("/")
            if (
                len(parts) == 3
                and parts[0].lower() == "gamemodes"
                and parts[2].lower() == parts[1].lower() + ".txt"
            ):
                key = parts[1].lower()
                if key in BASE_GAMEMODES:
                    continue
                gamemode_names[key] = parts[1]

    map_sources = {}  # chave minuscula -> dados da origem
    duplicate_warnings = []
    for index, archive in enumerate(archives):
        for name, size in archive["entries"]:
            parts = name.split("/")
            lower_name = parts[-1].lower()
            if not lower_name.endswith((".bsp", ".nav")):
                continue
            # Mapas podem ficar em maps/ ou em gamemodes/<nome>/content/maps/.
            if not any(part.lower() == "maps" for part in parts[:-1]):
                continue
            if lower_name in BASE_MAPS:
                continue
            key = lower_name
            if key in map_sources:
                previous = map_sources[key]
                duplicate_warnings.append(
                    f"mapa '{parts[-1]}' aparece em {previous['addon']} e "
                    f"{archive['addon']}; usando o de {archive['addon']}."
                )
            map_sources[key] = {
                "addon": archive["addon"],
                "arc_index": index,
                "entry": name,
                "name": parts[-1],
                "size": size,
            }

    for warning in duplicate_warnings:
        log("AVISO: " + warning)

    gamemode_files = []
    for index, archive in enumerate(archives):
        for name, size in archive["entries"]:
            parts = name.split("/")
            if len(parts) < 3 or parts[0].lower() != "gamemodes":
                continue
            key = parts[1].lower()
            if key in gamemode_names:
                gamemode_files.append(
                    (index, name, size, gamemode_names[key])
                )

    return map_sources, gamemode_files, gamemode_names


def stage_assets(archives, map_sources, gamemode_files, gmad, work):
    """Extrai cada addon relevante para uma area temporaria (staging)."""
    stage_maps = work / "stage_maps"
    stage_gamemodes = work / "stage_gamemodes"
    stage_maps.mkdir()
    stage_gamemodes.mkdir()

    map_by_archive = {}
    for info in map_sources.values():
        map_by_archive.setdefault(info["arc_index"], []).append(info)

    gamemode_by_archive = {}
    for index, entry, _size, gm_name in gamemode_files:
        gamemode_by_archive.setdefault(index, []).append((entry, gm_name))

    relevant = sorted(set(map_by_archive) | set(gamemode_by_archive))
    for index in relevant:
        archive = archives[index]
        out_dir = work / f"extract_{index}"
        if out_dir.exists():
            shutil.rmtree(out_dir)
        log(f"Extraindo {archive['file']} (addon {archive['addon']})...")
        proc = subprocess.run(
            [
                str(gmad), "extract",
                "-file", str(archive["gma"]),
                "-out", str(out_dir),
                "-quiet",
            ],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip()
            raise SyncError(
                f"gmad falhou ao extrair {archive['file']} "
                f"(addon {archive['addon']}): {detail}"
            )

        for info in map_by_archive.get(index, []):
            src = out_dir / pathlib.PurePosixPath(info["entry"])
            if not src.is_file():
                raise SyncError(
                    f"Arquivo {info['entry']} nao encontrado na extracao de {archive['file']}."
                )
            if src.stat().st_size != info["size"]:
                raise SyncError(
                    f"Tamanho inesperado para {info['entry']}: "
                    f"{src.stat().st_size}, esperado {info['size']}."
                )
            dst = stage_maps / info["name"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

        for entry, gm_name in gamemode_by_archive.get(index, []):
            parts = pathlib.PurePosixPath(entry).parts
            if len(parts) < 3 or ".." in parts:
                continue
            src = out_dir / pathlib.PurePosixPath(entry)
            if not src.is_file():
                raise SyncError(
                    f"Arquivo {entry} nao encontrado na extracao de {archive['file']}."
                )
            dst = stage_gamemodes / gm_name / pathlib.Path(*parts[2:])
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

        shutil.rmtree(out_dir, ignore_errors=True)

    return stage_maps, stage_gamemodes


def same_file(a, b):
    try:
        return filecmp.cmp(a, b, shallow=False)
    except OSError as exc:
        raise SyncError(f"Nao consegui comparar {a} com {b}: {exc}") from exc


def tree_paths(root):
    return sorted(
        str(p.relative_to(root)).replace("\\", "/").lower()
        for p in root.rglob("*") if p.is_file()
    )


def same_tree(a, b):
    try:
        if tree_paths(a) != tree_paths(b):
            return False
        files_a = {str(p.relative_to(a)).replace("\\", "/").lower(): p
                   for p in a.rglob("*") if p.is_file()}
        files_b = {str(p.relative_to(b)).replace("\\", "/").lower(): p
                   for p in b.rglob("*") if p.is_file()}
        for key in files_a:
            if not filecmp.cmp(files_a[key], files_b[key], shallow=False):
                return False
        return True
    except OSError as exc:
        raise SyncError(f"Nao consegui comparar as pastas {a} e {b}: {exc}") from exc


def load_manifest():
    if not MANIFEST_PATH.is_file():
        return {"maps": [], "gamemodes": []}
    try:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        result = {}
        for key in ("maps", "gamemodes"):
            values = data.get(key, [])
            if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
                raise ValueError(f"campo '{key}' invalido")
            for value in values:
                if (
                    not value or "/" in value or "\\" in value
                    or value in (".", "..")
                ):
                    raise ValueError(f"nome invalido no manifesto: {value!r}")
            result[key] = values
        return result
    except Exception as exc:
        raise SyncError(f"Manifesto invalido em {MANIFEST_PATH}: {exc}") from exc


def write_manifest(maps, gamemodes):
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "version": 1,
        "maps": sorted(maps),
        "gamemodes": sorted(gamemodes),
    }
    tmp = MANIFEST_PATH.with_name(MANIFEST_PATH.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, MANIFEST_PATH)


def plan_changes(stage_maps, stage_gamemodes, manifest):
    prev_maps = set(manifest.get("maps", []))
    prev_gamemodes = set(manifest.get("gamemodes", []))
    plans = {"maps": {}, "gamemodes": {}}
    skipped = {"maps": [], "gamemodes": []}

    new_maps = sorted(p.name for p in stage_maps.iterdir() if p.is_file())
    new_gamemodes = sorted(p.name for p in stage_gamemodes.iterdir() if p.is_dir())

    for name in new_maps:
        if name.lower() in BASE_MAPS:
            continue
        src = stage_maps / name
        dst = MAPS_DIR / name
        if dst.exists():
            if not dst.is_file():
                skipped["maps"].append(name)
                log(f"AVISO: {name} existe em maps/ mas nao e arquivo; ignorado.")
                continue
            equal = same_file(src, dst)
            if name in prev_maps:
                plans["maps"][name] = "unchanged" if equal else "update"
            elif equal:
                plans["maps"][name] = "adopt"
            else:
                skipped["maps"].append(name)
                log(
                    f"AVISO: '{name}' ja existe em maps/ e difere do Workshop; "
                    "mantendo o arquivo local e ignorando a versao do Workshop."
                )
        else:
            plans["maps"][name] = "add"

    # Se um .bsp foi ignorado por conflito, nao sincronize o .nav orfao dele.
    new_map_set = set(new_maps)
    for name in list(new_maps):
        if not name.lower().endswith(".nav"):
            continue
        bsp_name = name[:-4] + ".bsp"
        if bsp_name in new_map_set and bsp_name not in plans["maps"]:
            if plans["maps"].pop(name, None) is not None:
                skipped["maps"].append(name)

    for name in new_gamemodes:
        if name.lower() in BASE_GAMEMODES:
            continue
        src = stage_gamemodes / name
        dst = GAMEMODES_DIR / name
        if dst.exists():
            if not dst.is_dir():
                skipped["gamemodes"].append(name)
                log(f"AVISO: {name} existe em gamemodes/ mas nao e pasta; ignorado.")
                continue
            equal = same_tree(src, dst)
            if name in prev_gamemodes:
                plans["gamemodes"][name] = "unchanged" if equal else "update"
            elif equal:
                plans["gamemodes"][name] = "adopt"
            else:
                skipped["gamemodes"].append(name)
                log(
                    f"AVISO: a pasta gamemodes/{name} ja existe, difere do Workshop "
                    "e nao foi criada por esta sincronizacao; mantendo a local."
                )
        else:
            plans["gamemodes"][name] = "add"

    return plans, prev_maps, prev_gamemodes, skipped


def report_plan(plans, prev_maps, prev_gamemodes, dry_run):
    def names_of(action, only_bsp=False):
        out = []
        for name, act in plans["maps"].items():
            if act != action:
                continue
            if only_bsp and not name.lower().endswith(".bsp"):
                continue
            out.append(name)
        return sorted(out)

    bsp_total = sum(1 for n in plans["maps"] if n.lower().endswith(".bsp"))
    log(f"Mapas do Workshop encontrados: {bsp_total} BSP(s).")
    for action, label in (("add", "Novos"), ("update", "Atualizados")):
        values = names_of(action, only_bsp=True)
        if values:
            log(f"  {label}: {', '.join(values)}")
    removed_maps = sorted(
        n for n in prev_maps - set(plans["maps"]) if n.lower().endswith(".bsp")
    )
    if removed_maps:
        log(f"  Removidos: {', '.join(removed_maps)}")

    log(f"Gamemodes do Workshop encontrados: {len(plans['gamemodes'])}.")
    for action, label in (("add", "Novos"), ("update", "Atualizados")):
        values = sorted(n for n, act in plans["gamemodes"].items() if act == action)
        if values:
            log(f"  {label}: {', '.join(values)}")
    removed_gamemodes = sorted(prev_gamemodes - set(plans["gamemodes"]))
    if removed_gamemodes:
        log(f"  Removidos: {', '.join(removed_gamemodes)}")

    has_changes = any(
        action in ("add", "update") for action in plans["maps"].values()
    ) or any(
        action in ("add", "update") for action in plans["gamemodes"].values()
    ) or bool(removed_maps) or bool(removed_gamemodes)
    if not has_changes:
        log("Nenhum mapa ou gamemode precisou ser alterado.")
    if dry_run:
        log("[SIMULACAO] Nada foi gravado; a lista final nao foi alterada.")


def copy_map_atomic(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".sync_tmp")
    try:
        shutil.copy2(src, tmp)
        os.replace(tmp, dst)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def replace_dir(src, dst):
    """Troca a pasta de um gamemode usando uma copia nova, preservando a antiga ate dar certo."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_new = dst.parent / f".{dst.name}.sync_new"
    tmp_old = dst.parent / f".{dst.name}.sync_old"
    for path in (tmp_new, tmp_old):
        if path.exists():
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
    shutil.copytree(src, tmp_new)
    had_old = dst.exists()
    moved_old = False
    try:
        if had_old:
            os.replace(dst, tmp_old)
            moved_old = True
        os.replace(tmp_new, dst)
    except Exception:
        if moved_old and tmp_old.exists() and not dst.exists():
            os.replace(tmp_old, dst)
        if tmp_new.exists():
            shutil.rmtree(tmp_new, ignore_errors=True)
        raise
    if tmp_old.exists():
        shutil.rmtree(tmp_old, ignore_errors=True)


def apply_plan(plans, prev_maps, prev_gamemodes, stage_maps, stage_gamemodes):
    MAPS_DIR.mkdir(parents=True, exist_ok=True)
    GAMEMODES_DIR.mkdir(parents=True, exist_ok=True)

    for name, action in plans["maps"].items():
        if action not in ("add", "update"):
            continue
        copy_map_atomic(stage_maps / name, MAPS_DIR / name)

    for name, action in plans["gamemodes"].items():
        if action not in ("add", "update"):
            continue
        replace_dir(stage_gamemodes / name, GAMEMODES_DIR / name)

    for name in sorted(prev_maps - set(plans["maps"])):
        if name.lower() in BASE_MAPS:
            continue
        path = MAPS_DIR / name
        if path.is_file():
            try:
                path.unlink()
            except OSError as exc:
                raise SyncError(f"Nao consegui remover o mapa antigo {path}: {exc}") from exc

    for name in sorted(prev_gamemodes - set(plans["gamemodes"])):
        if name.lower() in BASE_GAMEMODES:
            continue
        path = GAMEMODES_DIR / name
        if path.exists():
            try:
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()
            except OSError as exc:
                raise SyncError(f"Nao consegui remover o gamemode antigo {path}: {exc}") from exc

    write_manifest(sorted(plans["maps"]), sorted(plans["gamemodes"]))


def print_available():
    maps = sorted(p.stem for p in MAPS_DIR.glob("*.bsp") if p.is_file())
    gamemodes = sorted(p.name for p in GAMEMODES_DIR.iterdir() if p.is_dir())
    log(f"Mapas disponiveis na GUI ({len(maps)}): " + ", ".join(maps))
    log(f"Gamemodes disponiveis na GUI ({len(gamemodes)}): " + ", ".join(gamemodes))


def main(argv):
    dry_run = "--dry-run" in argv
    unknown = [a for a in argv if a != "--dry-run"]
    if unknown:
        log("Uso: python sincronizar_gui.py [--dry-run]")
        return 2

    start = time.time()
    try:
        gmad = find_gmad()
        with tempfile.TemporaryDirectory(prefix="gmod_gui_sync_") as tmp:
            work = pathlib.Path(tmp)
            archives = scan_archives(work)
            map_sources, gamemode_files, gamemode_names = discover_assets(archives)
            if not map_sources and not gamemode_names:
                raise SyncError(
                    "Nenhum mapa ou gamemode foi encontrado nos addons da colecao."
                )
            log(
                f"Encontrados no Workshop: {len(map_sources)} arquivo(s) de mapa/nav "
                f"e {len(gamemode_names)} gamemode(s)."
            )
            stage_maps, stage_gamemodes = stage_assets(
                archives, map_sources, gamemode_files, gmad, work
            )
            manifest = load_manifest()
            plans, prev_maps, prev_gamemodes, _skipped = plan_changes(
                stage_maps, stage_gamemodes, manifest
            )
            report_plan(plans, prev_maps, prev_gamemodes, dry_run)
            if dry_run:
                return 0
            apply_plan(
                plans, prev_maps, prev_gamemodes, stage_maps, stage_gamemodes
            )
        log("Sincronizacao concluida.")
        print_available()
        log(f"Tempo: {time.time() - start:.1f}s")
        return 0
    except SyncError as exc:
        print(f"ERRO: {exc}", file=sys.stderr, flush=True)
        return 1
    except Exception as exc:
        print(f"ERRO inesperado: {exc!r}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
