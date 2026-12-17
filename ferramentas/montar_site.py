"""Monta o site público do LIMO a partir do pacote versionado."""
from pathlib import Path, PurePosixPath
import base64
import hashlib
import json
import re
import shutil
import stat
import tempfile
import zipfile
import zlib

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / 'limo_publicacao.zip'
OUT = ROOT / 'publicacao'
PAGE_SOURCE = ROOT / 'cenas.html'
REQUIRED = {'index.html', 'jogo/index.html', 'jogo/js/main.js', 'jogo/js/build-profile.js'}
SITE_ASSETS = ('inicio.css', 'experiencia.js', 'galeria.css', 'galeria.js')


def safe_archive_name(info):
    """Return a canonical safe POSIX name; reject links, special files and aliases."""
    raw = info.filename
    is_dir = info.is_dir()
    name = raw[:-1] if is_dir and raw.endswith('/') else raw
    path = PurePosixPath(name)
    mode = (info.external_attr >> 16) & 0o170000
    if (not name or '\\' in raw or '\x00' in raw or path.is_absolute()
            or any(part in ('', '.', '..') for part in name.split('/'))
            or re.match(r'^[A-Za-z]:', name)
            or path.as_posix() != name
            or (mode not in (0, stat.S_IFREG, stat.S_IFDIR))
            or (mode == stat.S_IFDIR and not is_dir)
            or (mode == stat.S_IFREG and is_dir)):
        raise SystemExit(f'Caminho ou tipo inseguro no pacote: {raw!r}')
    return name, is_dir


def load_manifest():
    try:
        manifest = json.loads((ROOT / 'jogo-publicacao.manifest.json').read_text(encoding='utf-8'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise SystemExit(f'Manifesto do jogo inválido: {exc}') from exc
    entries = manifest.get('files') if isinstance(manifest, dict) else None
    count = manifest.get('count') if isinstance(manifest, dict) else None
    if (not isinstance(entries, list) or isinstance(count, bool)
            or not isinstance(count, int) or count != len(entries)):
        raise SystemExit('Manifesto do jogo inválido: contagem não corresponde às entradas')
    expected = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get('path'), str):
            raise SystemExit('Entrada inválida no manifesto do jogo')
        raw = entry['path']
        rel = PurePosixPath(raw)
        digest, size = entry.get('sha256'), entry.get('bytes')
        if (not raw or '\\' in raw or '\x00' in raw or rel.is_absolute()
                or any(part in ('', '.', '..') for part in raw.split('/'))
                or re.match(r'^[A-Za-z]:', raw) or rel.as_posix() != raw
                or not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest)
                or not isinstance(size, int) or isinstance(size, bool) or size < 0):
            raise SystemExit(f'Caminho ou entrada inválida no manifesto: {raw!r}')
        name = f'jogo/{raw}'
        if name in expected:
            raise SystemExit(f'Entrada duplicada no manifesto: {name}')
        expected[name] = (digest, size)
    return expected


def validate_archive(archive, expected_game):
    infos = archive.infolist()
    names = {}
    files = set()
    for info in infos:
        name, is_dir = safe_archive_name(info)
        if name in names:
            raise SystemExit(f'Pacote contém caminhos duplicados: {name}')
        names[name] = is_dir
        if not is_dir:
            files.add(name)
    if not REQUIRED.issubset(files):
        raise SystemExit('Pacote incompleto: faltam arquivos essenciais')
    for name in files:
        parts = name.split('/')
        if any('/'.join(parts[:i]) in files for i in range(1, len(parts))):
            raise SystemExit(f'Conflito de caminhos no pacote: {name}')
    actual_game = {name for name in files if name.startswith('jogo/')}
    if actual_game != set(expected_game):
        raise SystemExit('Conjunto de arquivos do jogo diverge do manifesto')
    try:
        damaged = archive.testzip()
    except (OSError, RuntimeError, EOFError, ValueError, zlib.error, zipfile.BadZipFile) as exc:
        raise SystemExit(f'Falha ao verificar integridade do ZIP: {exc}') from exc
    if damaged:
        raise SystemExit(f'CRC inválido no pacote: {damaged}')
    return infos


def extract_checked(archive, infos, stage, expected_game):
    for info in infos:
        name, is_dir = safe_archive_name(info)
        target = stage.joinpath(*PurePosixPath(name).parts)
        if is_dir:
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256()
        size = 0
        try:
            with archive.open(info, 'r') as src, target.open('wb') as dst:
                while True:
                    block = src.read(1024 * 1024)
                    if not block:
                        break
                    dst.write(block)
                    digest.update(block)
                    size += len(block)
        except (OSError, RuntimeError, EOFError, ValueError, zlib.error, zipfile.BadZipFile) as exc:
            raise SystemExit(f'Falha ao extrair {name}: {exc}') from exc
        if name in expected_game:
            wanted_hash, wanted_size = expected_game[name]
            if size != wanted_size or digest.hexdigest() != wanted_hash:
                raise SystemExit(f'Hash/tamanho divergente no jogo: {name}')


def publish(stage):
    """Swap a completed sibling tree in; restore the previous tree on failure."""
    if OUT.is_symlink() or (OUT.exists() and not OUT.is_dir()):
        raise SystemExit('Destino de publicação existe e não é uma pasta segura')
    backup = None
    if OUT.exists():
        backup = Path(tempfile.mkdtemp(prefix='.publicacao-backup-', dir=ROOT))
        backup.rmdir()
        OUT.rename(backup)
    try:
        stage.rename(OUT)
    except Exception:
        if backup is not None and backup.exists() and not OUT.exists():
            backup.rename(OUT)
        raise
    if backup is not None:
        try:
            shutil.rmtree(backup)
        except OSError as exc:
            print(f'Aviso: montagem anterior preservada em {backup.name}: {exc}')


def build():
    if not PAGE_SOURCE.is_file():
        raise SystemExit('Falta a página cenas.html necessária para a publicação')
    for asset in SITE_ASSETS:
        if not (ROOT / asset).is_file():
            raise SystemExit(f'Falta o recurso necessário: {asset}')
    expected_game = load_manifest()
    if OUT.is_symlink() or (OUT.exists() and not OUT.is_dir()):
        raise SystemExit('Destino de publicação existe e não é uma pasta segura')

    stage = Path(tempfile.mkdtemp(prefix='.publicacao-stage-', dir=ROOT))
    try:
        try:
            with zipfile.ZipFile(PACKAGE) as archive:
                infos = validate_archive(archive, expected_game)
                extract_checked(archive, infos, stage, expected_game)
        except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile) as exc:
            raise SystemExit(f'Falha ao ler pacote de publicação: {exc}') from exc

        # As páginas do site são fontes da cópia isolada e prevalecem sobre o pacote.
        shutil.copyfile(ROOT / 'index.html', stage / 'index.html')
        shutil.copyfile(PAGE_SOURCE, stage / 'cenas.html')
        for asset in SITE_ASSETS:
            shutil.copyfile(ROOT / asset, stage / asset)

        # Reconstrói os arquivos de imagem a partir dos fragmentos versionados.
        images = stage / 'imagens'
        images.mkdir(exist_ok=True)
        for number in (1, 2):
            chunks = sorted((ROOT / 'imagens-fonte').glob(f'cena-{number:02d}-*.txt'))
            if not chunks:
                raise SystemExit(f'Faltam imagens da cena {number}')
            try:
                data = base64.b64decode(''.join(p.read_text(encoding='ascii') for p in chunks), validate=True)
            except (OSError, UnicodeError, ValueError) as exc:
                raise SystemExit(f'Fragmentos inválidos da imagem {number}: {exc}') from exc
            if not (data[:4] == b'RIFF' and data[8:12] == b'WEBP'):
                raise SystemExit(f'Imagem inválida: {number}')
            (images / f'cena-{number:02d}.webp').write_bytes(data)

        # Captura real enviada por Artur; o recorte mantém os pixels originais.
        screenshot = ROOT / 'imagens-fonte' / 'limo-e-tecela.webp'
        if not screenshot.is_file():
            raise SystemExit('Falta a captura do Limo e da Tecelã')
        shutil.copyfile(screenshot, images / screenshot.name)
        publish(stage)
        print(f'Site montado: {len(infos)} arquivos no pacote')
    finally:
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)


if __name__ == '__main__':
    build()
