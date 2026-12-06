"""Monta o site público do LIMO a partir do pacote versionado."""
from pathlib import Path, PurePosixPath
import shutil
import zipfile

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / 'limo_publicacao.zip'
OUT = ROOT / 'publicacao'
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
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    archive.extractall(OUT)
# Aplica diferenças versionadas só à cópia pública; falha se a base divergir.
import hashlib
import json
for patch_file in sorted((ROOT / 'ajustes-experimentais').glob('*.json')):
    patch = json.loads(patch_file.read_text(encoding='utf-8'))
    rel = PurePosixPath(patch['path'])
    if rel.is_absolute() or '..' in rel.parts or '\\' in patch['path']:
        raise SystemExit('Caminho de ajuste inseguro')
    target = OUT / 'jogo' / rel
    original = target.read_bytes()
    if hashlib.sha256(original).hexdigest() != patch['base_sha256']:
        raise SystemExit(f'Base divergente: {rel}')
    lines = original.decode('utf-8').splitlines(keepends=True)
    operations = patch['operations']
    previous = len(lines)
    for op in reversed(operations):
        start, end = op['start'], op['end']
        if not (0 <= start <= end <= previous):
            raise SystemExit(f'Ajuste inválido: {rel}')
        lines[start:end] = op['new']
        previous = start
    result = ''.join(lines).encode('utf-8')
    if hashlib.sha256(result).hexdigest() != patch['result_sha256']:
        raise SystemExit(f'Resultado divergente: {rel}')
    target.write_bytes(result)

# A página inicial versionada no repositório prevalece sobre a do pacote.
shutil.copyfile(ROOT / 'index.html', OUT / 'index.html')
print(f'Site montado: {len(names)} arquivos')
