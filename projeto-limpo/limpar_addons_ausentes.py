#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Remove do cache local os addons do Workshop que nao estao mais na colecao.

Uso normal (chamado pelo baixar_addons.bat no modo /limpar):
    python limpar_addons_ausentes.py

O script le o log de saida da execucao atual do downloader
(garrysmod/data/workshop_download_last.log), identifica os IDs que a colecao
informou, valida a contagem e remove apenas pastas numericas de
steam_cache/content/4000 cujo ID nao aparece nessa lista.
Nunca apaga base do jogo, mapas locais, logs ou dados de configuracao.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import shutil
import sys

GMOD_DIR = pathlib.Path(__file__).resolve().parent
DEFAULT_LOG = GMOD_DIR / "garrysmod" / "data" / "workshop_download_last.log"
DEFAULT_CACHE_DIR = GMOD_DIR / "steam_cache" / "content" / "4000"
DEFAULT_COLLECTION_ID = "3856406780"

COLLECTION_RE = re.compile(r"Processing\s+collection\s+(\d+)\.\.\.", re.IGNORECASE)
COUNT_RE = re.compile(r"Collection\s+.*\s+\((\d+)\s+items?\)")
PROCESSING_RE = re.compile(r"WS:\s*Processing\s+(\d+)\s+addons?\.\.\.", re.IGNORECASE)
ADDON_RE = re.compile(r"^\s*Processing\s+addon\s+\d+:\s*.*\((\d+)\)\.\.\.\s*$")


def read_log_text(log_path):
    """Le o log aceitando UTF-8, UTF-16 com BOM e paginas de codigo do Windows."""
    data = log_path.read_bytes()
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        encodings = ("utf-16", "utf-8", "latin-1")
    elif data.startswith(b"\xef\xbb\xbf"):
        encodings = ("utf-8-sig", "utf-8", "latin-1")
    elif b"\x00" in data[:200]:
        encodings = ("utf-16-le", "utf-16-be", "latin-1")
    else:
        encodings = ("utf-8", "cp1252", "cp850", "latin-1")
    for encoding in encodings:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def parse_collection_ids(log_text, collection_id=DEFAULT_COLLECTION_ID):
    """Le os IDs da ultima execucao da colecao e valida contagem/duplicidade."""
    lines = log_text.splitlines()
    start = None
    for index, line in enumerate(lines):
        match = COLLECTION_RE.search(line)
        if match and match.group(1) == str(collection_id):
            start = index
    if start is None:
        raise ValueError(
            f"Nao encontrei 'Processing collection {collection_id}...' no log do downloader."
        )

    expected = None
    processing_count = None
    ids = []
    for line in lines[start:]:
        if expected is None:
            match = COUNT_RE.search(line)
            if match:
                expected = int(match.group(1))
                continue
        match = PROCESSING_RE.search(line)
        if match and processing_count is None:
            processing_count = int(match.group(1))
            continue
        match = ADDON_RE.match(line)
        if match:
            ids.append(match.group(1))
            continue
        if ids and "WS: Finished!" in line:
            break

    if expected is None:
        raise ValueError("Nao encontrei a contagem de itens da colecao no log do downloader.")
    if not ids:
        raise ValueError("Nenhum 'Processing addon ... (ID)' encontrado apos a colecao.")
    if len(set(ids)) != len(ids):
        raise ValueError("IDs duplicados nas linhas da colecao; limpeza abortada.")
    if len(ids) != expected:
        raise ValueError(
            f"Contagem inesperada: a colecao informa {expected} itens, "
            f"mas encontrei {len(ids)} addon(s)."
        )
    if processing_count is not None and processing_count != expected:
        raise ValueError(
            f"Contagem inesperada: 'WS: Processing' informa {processing_count}, "
            f"a colecao informa {expected}."
        )
    return ids


def numeric_cache_dirs(cache_dir):
    if not cache_dir.is_dir():
        raise ValueError(f"Pasta de cache nao encontrada: {cache_dir}")
    result = {}
    for entry in cache_dir.iterdir():
        if entry.is_dir() and entry.name.strip().isdigit():
            result[entry.name.strip()] = entry
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Remove do cache addons do Workshop que nao estao mais na colecao."
    )
    parser.add_argument(
        "--log", default=str(DEFAULT_LOG),
        help="Caminho do log de saida do downloader",
    )
    parser.add_argument(
        "--cache-dir", default=str(DEFAULT_CACHE_DIR),
        help="Pasta content/4000 do cache do Workshop",
    )
    parser.add_argument(
        "--collection-id", default=DEFAULT_COLLECTION_ID,
        help="ID da colecao a validar no console.log",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Apenas mostrar o que seria removido; nao apagar nada",
    )
    args = parser.parse_args(argv)

    log_path = pathlib.Path(args.log)
    cache_dir = pathlib.Path(args.cache_dir)

    try:
        if not log_path.is_file():
            raise ValueError(f"Log do downloader nao encontrado: {log_path}")
        text = read_log_text(log_path)
        ids = parse_collection_ids(text, args.collection_id)
        folders = numeric_cache_dirs(cache_dir)
    except (OSError, ValueError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        print("Nenhum addon foi removido.", file=sys.stderr)
        return 1

    known = set(ids)
    orphans = sorted((i for i in folders if i not in known), key=lambda s: int(s))
    print(f"Colecao {args.collection_id}: {len(ids)} itens; cache: {len(folders)} addon(s).")

    if not orphans:
        print("Nenhum addon fora da colecao. Nada a remover.")
        return 0

    if args.dry_run:
        print("[SIMULACAO] Nada sera apagado. Addons fora da colecao:")
        for addon_id in orphans:
            print(f"  {addon_id}  {folders[addon_id]}")
        return 0

    failures = []
    for addon_id in orphans:
        path = folders[addon_id]
        try:
            shutil.rmtree(path)
        except OSError as exc:
            failures.append(addon_id)
            print(f"ERRO ao remover {addon_id}: {exc}", file=sys.stderr)
        else:
            print(f"Removido addon fora da colecao: {addon_id}")

    if failures:
        print(
            f"Falha: {len(failures)} de {len(orphans)} addon(s) nao puderam ser removidos.",
            file=sys.stderr,
        )
        return 1

    print(f"Limpeza concluida: {len(orphans)} addon(s) removido(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
