"""Đóng gói bản Windows không cần cài Python: dist/LUNA_Image_Tool_<bản>_Windows.zip

Cần: pip install -r requirements.txt pyinstaller
"""
import hashlib, importlib.metadata as md, shutil, subprocess, sys, zipfile
from pathlib import Path

GOC = Path(__file__).resolve().parent
sys.path.insert(0, str(GOC))
from app import APP_VERSION as BAN

LAM, RA = GOC / 'build', GOC / 'dist'
TEN = 'LUNA_Image_Tool'

THONG_TIN = f'''VSVersionInfo(
  ffi=FixedFileInfo(filevers=({BAN.replace('.', ',')},0), prodvers=({BAN.replace('.', ',')},0), mask=0x3f, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0,0)),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('FileDescription', 'LUNA Image Tool'), StringStruct('ProductName', 'LUNA Image Tool'),
    StringStruct('FileVersion', '{BAN}'), StringStruct('ProductVersion', '{BAN}'),
    StringStruct('LegalCopyright', 'MIT License'), StringStruct('OriginalFilename', '{TEN}.exe')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])])'''


def giay_phep() -> str:
    phan = [('Python', (Path(sys.base_prefix) / 'LICENSE.txt').read_text('utf-8'))]
    for goi in ('flask', 'werkzeug', 'jinja2', 'markupsafe', 'itsdangerous', 'blinker', 'click', 'pillow', 'pyinstaller'):
        d = md.distribution(goi)
        van = [f.locate().read_text('utf-8') for f in d.files or [] if '.dist-info' in str(f) and any(t in f.name.upper() for t in ('LICEN', 'COPYING'))]
        if not van:
            raise SystemExit(f'Không thấy giấy phép của {goi}')
        phan.append((f'{d.name} {d.version}', '\n\n'.join(van)))
    return '\n\n'.join(f'{"=" * 70}\n{ten}\n{"=" * 70}\n{van}' for ten, van in phan)


def main() -> None:
    for d in (LAM, RA):
        shutil.rmtree(d, ignore_errors=True)
    LAM.mkdir()
    (LAM / 'ban.txt').write_text(THONG_TIN, 'utf-8')
    lenh = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir', '--console', '--noupx', '--log-level', 'WARN',
            '--name', TEN, '--icon', str(GOC / 'LunaImageTool.ico'), '--version-file', str(LAM / 'ban.txt'),
            '--add-data', f'{GOC / "web"};web', '--specpath', str(LAM), '--workpath', str(LAM / 'w'), '--distpath', str(RA)]
    for bo in ('tkinter', 'PIL._avif', 'PIL.ImageTk', 'numpy'):
        lenh += ['--exclude-module', bo]
    subprocess.run([*lenh, str(GOC / 'app.py')], check=True)
    thu_muc = RA / TEN
    shutil.copy(GOC / 'LICENSE', thu_muc / 'LICENSE.txt')
    (thu_muc / 'HUONG_DAN.txt').write_text((GOC / 'HUONG_DAN_EXE.txt').read_text('utf-8'), 'utf-8-sig')
    (thu_muc / 'THIRD_PARTY_LICENSES.txt').write_text(giay_phep(), 'utf-8-sig')
    zipf = RA / f'{TEN}_{BAN}_Windows.zip'
    with zipfile.ZipFile(zipf, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(thu_muc.rglob('*')):
            if f.is_file():
                z.write(f, f.relative_to(RA).as_posix())
    print(zipf.name, zipf.stat().st_size, hashlib.sha256(zipf.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
