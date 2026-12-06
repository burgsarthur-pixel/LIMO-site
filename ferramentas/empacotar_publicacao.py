"""Package the runtime game into the public-site ZIP without duplicate paths.

Usage: python3 ferramentas/empacotar_publicacao.py --candidate PATH --output PATH
The current site archive supplies non-game assets; the checkout's index.html
is authoritative for the homepage. Only runtime roots from the received game
are included. The game build profile is pinned to release in the output copy.
"""
from __future__ import annotations
import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import tempfile
import zipfile

RUNTIME_ROOTS = ("assets", "css", "data", "js")
REQUIRED = (
    "index.html", "js/main.js", "js/build-profile.js",
    "js/core/audio.js", "js/core/sample-bank.js", "assets/audio/manifest.json",
    "data/rooms/raizes_camara.json",
)
INTERNAL_PROFILE = b"export const BUILD_PROFILE = 'interno';"
RELEASE_PROFILE = b"export const BUILD_PROFILE = 'release';"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def unique(names: list[str], label: str) -> None:
    seen: set[str] = set()
    duplicates: list[str] = []
    for name in names:
        if name in seen:
            duplicates.append(name)
        seen.add(name)
    if duplicates:
        raise SystemExit(f"{label}: entradas duplicadas: {sorted(set(duplicates))}")


def safe_name(name: str) -> None:
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or "\\" in name or not name:
        raise SystemExit(f"Caminho inseguro: {name!r}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", required=True, type=Path, help="raiz extraída da cópia recebida")
    ap.add_argument("--base-package", required=True, type=Path, help="ZIP atual do site, apenas leitura")
    ap.add_argument("--site-root", required=True, type=Path, help="checkout local com index.html preservado")
    ap.add_argument("--output", required=True, type=Path, help="destino temporário no staging")
    args = ap.parse_args()
    candidate = args.candidate.resolve(strict=True)
    site_root = args.site_root.resolve(strict=True)
    base_package = args.base_package.resolve(strict=True)
    output = args.output.resolve()
    if not candidate.is_dir() or not site_root.is_dir():
        raise SystemExit("Raiz candidata ou raiz do site inválida")

    # Keep the base archive's non-game files; replace the old homepage with the
    # unchanged checkout copy and replace every old game member as one unit.
    with zipfile.ZipFile(base_package) as base:
        base_infos = base.infolist()
        unique([i.filename for i in base_infos], "Pacote-base")
        retained = [i for i in base_infos if i.filename != "index.html" and not i.filename.startswith("jogo/")]
        base_bytes = {i.filename: base.read(i) for i in retained}

    homepage = site_root / "index.html"
    if not homepage.is_file() or homepage.is_symlink():
        raise SystemExit("Homepage preservada ausente ou insegura")
    expected: dict[str, bytes] = {name: data for name, data in base_bytes.items()}
    expected["index.html"] = homepage.read_bytes()

    game_files: list[tuple[str, bytes]] = []
    for root in RUNTIME_ROOTS:
        source = candidate / root
        if not source.is_dir() or source.is_symlink():
            raise SystemExit(f"Pasta runtime ausente/insegura: {root}")
        for path in sorted(source.rglob("*")):
            if path.is_symlink():
                raise SystemExit(f"Symlink runtime recusado: {path}")
            if path.is_file():
                rel = path.relative_to(candidate).as_posix()
                safe_name(rel)
                game_files.append((f"jogo/{rel}", path.read_bytes()))
    game_index = candidate / "index.html"
    if not game_index.is_file() or game_index.is_symlink():
        raise SystemExit("index.html do jogo ausente ou inseguro")
    game_files.append(("jogo/index.html", game_index.read_bytes()))
    game_files.sort(key=lambda item: item[0])

    profile_name = "jogo/js/build-profile.js"
    changed_profile = False
    for i, (name, data) in enumerate(game_files):
        if name == profile_name:
            count = data.count(INTERNAL_PROFILE)
            if count != 1:
                raise SystemExit(f"Perfil candidato inesperado: declarações interno={count}")
            data = data.replace(INTERNAL_PROFILE, RELEASE_PROFILE, 1)
            game_files[i] = (name, data)
            changed_profile = True
            break
    if not changed_profile:
        raise SystemExit("build-profile.js não foi incluído")
    for name, data in game_files:
        safe_name(name)
        if name in expected:
            raise SystemExit(f"Colisão de caminho no pacote: {name}")
        expected[name] = data
    for rel in REQUIRED:
        if f"jogo/{rel}" not in expected:
            raise SystemExit(f"Pacote runtime incompleto: jogo/{rel}")
    if RELEASE_PROFILE not in expected[profile_name] or INTERNAL_PROFILE in expected[profile_name]:
        raise SystemExit("Perfil público não está exclusivamente em release")

    output.parent.mkdir(parents=True, exist_ok=True)
    fd, build_name = tempfile.mkstemp(prefix=output.name + ".", suffix=".building", dir=output.parent)
    os.close(fd)
    build_path = Path(build_name)
    try:
        with zipfile.ZipFile(build_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as out:
            for name, data in base_bytes.items():
                out.writestr(name, data)
            out.writestr("index.html", expected["index.html"])
            for name, data in game_files:
                out.writestr(name, data)
        with zipfile.ZipFile(build_path) as check:
            names = check.namelist()
            unique(names, "Pacote gerado")
            if check.testzip() is not None:
                raise SystemExit("CRC inválido no pacote gerado")
            if set(names) != set(expected):
                raise SystemExit("Conjunto de arquivos do ZIP diverge do manifesto montado")
            for name, data in expected.items():
                if sha(check.read(name)) != sha(data):
                    raise SystemExit(f"Hash divergente na montagem: {name}")
        os.replace(build_path, output)
    finally:
        if build_path.exists():
            build_path.unlink()
    print(f"Pacote temporário criado sem duplicatas: {len(expected)} arquivos; game={len(game_files)}; perfil=release")
    print(f"Homepage SHA-256: {sha(expected['index.html'])}")
    print(f"Arquivo: {output}")


if __name__ == "__main__":
    main()
