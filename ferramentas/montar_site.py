"""Monta o site público do LIMO a partir do pacote versionado."""
from pathlib import Path, PurePosixPath
import base64
import hashlib
import json
import shutil
import zipfile

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / 'limo_publicacao.zip'
OUT = ROOT / 'publicacao'
PAGE_SOURCE = ROOT / 'cenas.html'
if not PAGE_SOURCE.is_file():
    raise SystemExit('Falta a página cenas.html necessária para a publicação')
with zipfile.ZipFile(PACKAGE) as archive:
    names = archive.namelist()
    if len(names) != len(set(names)):
        duplicates = sorted({name for name in names if names.count(name) > 1})
        raise SystemExit(f'Pacote contém caminhos duplicados: {duplicates}')
    required = {'index.html', 'jogo/index.html', 'jogo/js/main.js', 'jogo/js/build-profile.js'}
    if not required.issubset(names):
        raise SystemExit('Pacote incompleto: faltam arquivos essenciais')
    for item in archive.infolist():
        p = PurePosixPath(item.filename)
        if p.is_absolute() or '..' in p.parts or '\\' in item.filename or (item.external_attr >> 16) & 0o170000 == 0o120000:
            raise SystemExit(f'Caminho inseguro: {item.filename}')

    # A origem de publicação já contém a cópia final validada do jogo. Conferimos
    # todos os bytes antes da extração e não reaplicamos patches antigos, cujas
    # bases pertencem a outra revisão do jogo.
    manifest = json.loads((ROOT / 'jogo-publicacao.manifest.json').read_text(encoding='utf-8'))
    manifest_files = manifest.get('files')
    if not isinstance(manifest_files, list) or manifest.get('count') != 568 or len(manifest_files) != 568:
        raise SystemExit('Manifesto do jogo inválido: esperados 568 arquivos')
    expected_game = {}
    for entry in manifest_files:
        if not isinstance(entry, dict) or not isinstance(entry.get('path'), str):
            raise SystemExit('Entrada inválida no manifesto do jogo')
        rel = PurePosixPath(entry['path'])
        if rel.is_absolute() or '..' in rel.parts or '\\' in entry['path'] or not entry['path']:
            raise SystemExit('Caminho inseguro no manifesto do jogo')
        name = f'jogo/{entry["path"]}'
        digest = entry.get('sha256')
        size = entry.get('bytes')
        if (name in expected_game or not isinstance(digest, str) or len(digest) != 64
                or any(c not in '0123456789abcdef' for c in digest)
                or not isinstance(size, int) or isinstance(size, bool) or size < 0):
            raise SystemExit(f'Entrada duplicada/inválida no manifesto: {name}')
        expected_game[name] = (digest, size)
    actual_game = {name for name in names if name.startswith('jogo/') and not name.endswith('/')}
    if actual_game != set(expected_game):
        raise SystemExit('Conjunto de arquivos do jogo diverge do manifesto')
    for name, (digest, size) in expected_game.items():
        data = archive.read(name)
        if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(f'Hash/tamanho divergente no jogo: {name}')

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    archive.extractall(OUT)
# As páginas do site são fontes da cópia isolada e prevalecem sobre o pacote.
shutil.copyfile(ROOT / 'index.html', OUT / 'index.html')
shutil.copyfile(PAGE_SOURCE, OUT / 'cenas.html')
for asset in ('inicio.css', 'experiencia.js', 'galeria.css', 'galeria.js'):
    if not (ROOT / asset).is_file():
        raise SystemExit(f'Falta o recurso necessário: {asset}')
    shutil.copyfile(ROOT / asset, OUT / asset)

# Reconstrói os arquivos de imagem a partir dos fragmentos versionados.
images = OUT / 'imagens'
images.mkdir(exist_ok=True)
for number in (1, 2):
    chunks = sorted((ROOT / 'imagens-fonte').glob(f'cena-{number:02d}-*.txt'))
    if not chunks:
        raise SystemExit(f'Faltam imagens da cena {number}')
    data = base64.b64decode(''.join(p.read_text(encoding='ascii') for p in chunks), validate=True)
    if not (data[:4] == b'RIFF' and data[8:12] == b'WEBP'):
        raise SystemExit(f'Imagem inválida: {number}')
    (images / f'cena-{number:02d}.webp').write_bytes(data)

# Captura real enviada por Artur; o recorte mantém os pixels originais.
screenshot = ROOT / 'imagens-fonte' / 'limo-e-tecela.webp'
if not screenshot.is_file():
    raise SystemExit('Falta a captura do Limo e da Tecelã')
shutil.copyfile(screenshot, images / screenshot.name)

print(f'Site montado: {len(names)} arquivos')
