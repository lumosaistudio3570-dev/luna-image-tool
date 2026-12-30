"""LUNA Image Tool: máy chủ nhỏ chạy trên máy bạn, giao diện mở trong trình duyệt. Ảnh không rời khỏi máy."""
from __future__ import annotations
import csv, os, re, shutil, socket, subprocess, sys, tempfile, threading, time, webbrowser
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
LOCAL_PACKAGES = ROOT / '_LUNA_RUNTIME' / 'packages'
if LOCAL_PACKAGES.exists():
    sys.path.insert(0, str(LOCAL_PACKAGES))

from flask import Flask, jsonify, request, send_from_directory
from PIL import Image
from nen import DUOI, don_cho_du, nen_anh

APP_VERSION = '4.0.0'
WEB = ROOT / 'web'
EXTS = {'.jpg', '.jpeg', '.jfif', '.png', '.bmp', '.gif', '.tif', '.tiff', '.webp'}
app = Flask(__name__, static_folder=str(WEB), static_url_path='')
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0
app.json.ensure_ascii = False
lock = threading.Lock()
huy = threading.Event()
state: dict[str, Any] = {'running': False, 'progress': 0, 'status': 'Sẵn sàng', 'done': 0, 'total': 0, 'output': '', 'version': APP_VERSION, 'ok': 0, 'failed': 0, 'saved': 0, 'errors': []}
_tam: Path | None = None


# ---------------- Hộp chọn của Windows
dialog_lock = threading.Lock()


def powershell_dialog(mode: str):
    """Mở hộp chọn Windows bằng WinForms/STA."""
    if os.name != 'nt':
        raise RuntimeError('Chỉ dùng trên Windows')
    dau = "Add-Type -AssemblyName System.Windows.Forms\n[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)\n"
    if mode == 'files':
        script = dau + r'''$d = New-Object System.Windows.Forms.OpenFileDialog
$d.Title = 'Chọn ảnh'
$d.Filter = 'Ảnh|*.jpg;*.jpeg;*.jfif;*.png;*.bmp;*.gif;*.tif;*.tiff;*.webp|Tất cả tệp|*.*'
$d.Multiselect = $true
if ($d.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { [Console]::Write(($d.FileNames -join "`n")) }'''
    else:
        ten = 'Chọn thư mục chứa ảnh' if mode == 'folder' else 'Chọn thư mục lưu ảnh'
        script = dau + f'''$d = New-Object System.Windows.Forms.FolderBrowserDialog
$d.Description = '{ten}'
$d.ShowNewFolderButton = $true
if ($d.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {{ [Console]::Write($d.SelectedPath) }}'''
    r = subprocess.run(['powershell.exe', '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-STA', '-Command', script],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if r.returncode != 0:
        raise RuntimeError((r.stderr or 'Hộp chọn bị lỗi').strip())
    value = r.stdout.strip('\ufeff\r\n ')
    return [x for x in value.splitlines() if x.strip()] if mode == 'files' else value


def tkinter_dialog(mode: str):
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk(); root.withdraw(); root.attributes('-topmost', True); root.update_idletasks(); root.lift(); root.focus_force()
    try:
        if mode == 'files':
            return list(filedialog.askopenfilenames(title='Chọn ảnh', filetypes=[('Ảnh', ' '.join('*' + e for e in sorted(EXTS))), ('Tất cả', '*.*')], parent=root))
        return filedialog.askdirectory(title='Chọn thư mục chứa ảnh' if mode == 'folder' else 'Chọn thư mục lưu ảnh', parent=root) or ''
    finally:
        root.destroy()


def native_dialog(mode: str):
    with dialog_lock:
        try:
            return powershell_dialog(mode)
        except Exception as loi_goc:
            try:
                return tkinter_dialog(mode)
            except ImportError:                      # bản .exe không kèm tkinter: báo lỗi thật chứ không báo thiếu tkinter
                raise loi_goc from None


# ---------------- Danh sách ảnh
def collect(paths: list[str]) -> list[dict[str, Any]]:
    found: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            found.extend(x for x in p.rglob('*') if x.is_file() and x.suffix.lower() in EXTS)
        elif p.is_file() and p.suffix.lower() in EXTS:
            found.append(p)
    unique, seen = [], set()
    for p in sorted(found, key=lambda x: str(x).lower()):
        key = str(p.resolve()).lower()
        if key not in seen:
            seen.add(key)
            unique.append({'path': str(p.resolve()), 'name': p.name, 'bytes': p.stat().st_size})
    return unique


def safe_name(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', '', str(name).strip())
    name = re.sub(r'-{2,}', '-', re.sub(r'\s+', '-', name)).strip(' .-')
    if re.fullmatch(r'(?i)(con|prn|aux|nul|com\d|lpt\d)', name):
        name += '-anh'                               # tên Windows giữ riêng, không tạo tệp được
    return name or 'anh'


def thu_muc_tam() -> Path:
    global _tam
    if _tam is None or not _tam.exists():
        _tam = Path(tempfile.mkdtemp(prefix='luna-anh-'))
    return _tam


# ---------------- Kiểm tra yêu cầu trước khi chạy: sai chỗ nào nói rõ chỗ đó
def so_nguyen(p: dict, khoa: str, ten: str, thap: int, cao: int, mac_dinh: int) -> int:
    v = p.get(khoa, mac_dinh)
    try:
        v = int(v)
    except (TypeError, ValueError):
        raise ValueError(f'{ten} phải là một con số') from None
    if not thap <= v <= cao:
        raise ValueError(f'{ten} phải từ {thap} đến {cao}')
    return v


def kiem_tra(p: dict) -> dict:
    files = p.get('files')
    if not isinstance(files, list) or not files:
        raise ValueError('Chưa có ảnh nào')
    out = str(p.get('output') or '').strip().strip('"')
    if not out:
        raise ValueError('Chưa chọn thư mục lưu')
    try:
        Path(out).mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=out):        # thử ghi thật, tệp tự biến mất
            pass
    except OSError:
        raise ValueError(f'Không ghi được vào thư mục "{out}". Hãy chọn thư mục khác') from None
    if p.get('format', 'jpg') not in DUOI:
        raise ValueError('Định dạng phải là JPG hoặc WebP')
    exact = bool(p.get('exact')) and p.get('format', 'jpg') == 'jpg'
    return {'files': files, 'output': out, 'base': safe_name(p.get('base', 'anh')), 'start': so_nguyen(p, 'start', 'Số bắt đầu', 0, 10**6, 1),
            'digits': so_nguyen(p, 'digits', 'Số chữ số', 1, 6, 3), 'kb': so_nguyen(p, 'targetKB', 'Dung lượng', 1, 102400, 200),
            'side': so_nguyen(p, 'maxSide', 'Cạnh dài', 0, 20000, 0), 'format': p.get('format', 'jpg'), 'exact': exact, 'keep': bool(p.get('keepNames'))}


def xu_ly_mot(src: Path, dest: Path, v: dict) -> dict:
    goc = src.stat().st_size
    dich = v['kb'] * 1024
    with Image.open(src) as im:
        dung_loai = im.format == {'jpg': 'JPEG', 'webp': 'WEBP'}[v['format']]
        gon = goc <= dich and dung_loai and not (v['side'] and max(im.size) > v['side']) and getattr(im, 'n_frames', 1) == 1
        kich = im.size
        kq = None if gon else nen_anh(im, dich, v['format'], v['side'])
    # Ảnh vốn đã nhẹ hơn yêu cầu thì giữ y nguyên, nén lại chỉ làm xấu đi.
    data = src.read_bytes() if gon else kq['data']
    if v['exact']:
        data = don_cho_du(data, dich)
    with dest.open('xb') as f:                       # 'x': không bao giờ ghi đè tệp có sẵn
        f.write(data)
    return {'goc': goc, 'ra': len(data), 'size': f'{kich[0]}x{kich[1]}' if gon else f"{kq['width']}x{kq['height']}", 'q': 'giữ nguyên' if gon else kq['quality']}


def ghi_bao_cao(out: Path, rows: list) -> str:
    """Excel khoá tệp đang mở. Gặp thế thì ghi sang tên khác thay vì đứng máy."""
    for i in range(1, 100):
        f = out / ('bao-cao-xu-ly.csv' if i == 1 else f'bao-cao-xu-ly-{i}.csv')
        try:
            with f.open('w', newline='', encoding='utf-8-sig') as h:
                w = csv.writer(h)
                w.writerow(['STT', 'Ảnh gốc', 'Ảnh xuất', 'Byte gốc', 'Byte sau nén', 'Kích thước', 'Chất lượng', 'Trạng thái'])
                w.writerows(rows)
            return f.name
        except PermissionError:
            continue
    return ''


def worker(v: dict) -> None:
    out, files, rows, ok, failed, tiet_kiem, loi = Path(v['output']), v['files'], [], 0, 0, 0, []
    cuoi = 'Đã dừng vì lỗi ngoài dự kiến'
    try:
        for i, item in enumerate(files):
            if huy.is_set():
                break
            src = Path(item['path'])
            with lock:
                state.update(status=f'Đang xử lý {i + 1}/{len(files)}: {item.get("name", src.name)}')
            ten = safe_name(Path(item.get('name', src.name)).stem) if v['keep'] else f"{v['base']}-{v['start'] + i:0{v['digits']}d}"
            duoi = DUOI[v['format']]
            dest, n = out / (ten + duoi), 2
            while dest.exists():
                dest = out / f'{ten}-{n}{duoi}'; n += 1
            try:
                r = xu_ly_mot(src, dest, v)
                ok += 1; tiet_kiem += r['goc'] - r['ra']
                rows.append([i + 1, src, dest, r['goc'], r['ra'], r['size'], r['q'], 'Xong'])
            except Exception as exc:
                failed += 1
                ly_do = 'không tìm thấy tệp' if isinstance(exc, FileNotFoundError) else 'tệp hỏng hoặc không phải ảnh' if isinstance(exc, (Image.UnidentifiedImageError, OSError, SyntaxError)) else str(exc)
                loi.append(f'{item.get("name", src.name)}: {ly_do}')
                rows.append([i + 1, src, '', '', '', '', '', f'Lỗi: {ly_do}'])
            with lock:
                state.update(progress=round((i + 1) / len(files) * 100), done=i + 1, ok=ok, failed=failed, saved=tiet_kiem, errors=loi[:50])
        bc = ghi_bao_cao(out, rows)
        cuoi = ('Đã dừng' if huy.is_set() else 'Hoàn tất') + f': {ok} ảnh xong' + (f', {failed} ảnh lỗi' if failed else '') + (f'. Báo cáo: {bc}' if bc else '')
    except Exception as exc:
        cuoi = f'Đã dừng vì lỗi: {exc}'
    finally:
        with lock:                                   # chuyện gì xảy ra thì nút chạy cũng phải bấm lại được
            state.update(running=False, status=cuoi)


# ---------------- Đường dẫn
@app.before_request
def chi_nhan_tu_may_nay():
    """Trang web lạ mở trong cùng trình duyệt không được ra lệnh cho phần mềm này."""
    host = request.host.split(':')[0]
    nguon = request.headers.get('Origin')
    if host not in ('127.0.0.1', 'localhost') or (nguon and nguon != f'http://{request.host}'):
        return jsonify({'error': 'Không được phép'}), 403


@app.after_request
def khong_luu_dem(r):
    if r.mimetype.startswith('text/') or r.mimetype in {'application/javascript', 'application/json'}:
        r.headers['Content-Type'] = f'{r.mimetype}; charset=utf-8'
    r.headers['Cache-Control'] = 'no-store'
    return r


@app.get('/api/version')
def version():
    return jsonify({'version': APP_VERSION})


@app.get('/')
def index():
    return send_from_directory(WEB, 'index.html', max_age=0)


@app.post('/api/dialog/<mode>')
def dialog(mode):
    if mode not in {'files', 'folder', 'output'}:
        return jsonify({'error': 'Hộp chọn không hợp lệ'}), 400
    try:
        value = native_dialog(mode)
    except Exception as exc:
        return jsonify({'error': f'Không thể mở hộp chọn: {exc}'}), 500
    if mode == 'output':
        return jsonify({'path': value})
    return jsonify(collect(value if mode == 'files' else [value] if value else []))


@app.post('/api/upload')
def upload():
    """Ảnh kéo thả: trình duyệt không cho biết đường dẫn, nên chép vào thư mục tạm trên chính máy này."""
    ra = []
    for f in request.files.getlist('files'):
        goc = Path((f.filename or 'anh').replace('\\', '/')).name
        if Path(goc).suffix.lower() not in EXTS:
            continue
        d = thu_muc_tam() / f'{time.time_ns()}{Path(goc).suffix.lower()}'
        f.save(d)
        ra.append({'path': str(d), 'name': goc, 'bytes': d.stat().st_size})
    return jsonify(ra)


@app.post('/api/start')
def start():
    try:
        v = kiem_tra(request.get_json(silent=True) or {})
    except ValueError as exc:
        return jsonify({'ok': False, 'error': str(exc)}), 400
    with lock:                                       # kiểm tra và giữ chỗ trong cùng một nhịp, bấm đúp cũng chỉ chạy một lượt
        if state['running']:
            return jsonify({'ok': False, 'error': 'Đang xử lý, chờ xong đã nhé'}), 409
        state.update(running=True, progress=0, status='Đang chuẩn bị...', done=0, total=len(v['files']), output=v['output'], ok=0, failed=0, saved=0, errors=[])
    huy.clear()
    threading.Thread(target=worker, args=(v,), daemon=True).start()
    return jsonify({'ok': True})


@app.post('/api/cancel')
def cancel():
    huy.set()
    return jsonify({'ok': True})


@app.get('/api/status')
def status():
    with lock:
        return jsonify(dict(state))


@app.post('/api/open-output')
def open_output():
    p = Path(str((request.get_json(silent=True) or {}).get('path') or state.get('output') or ''))
    if str(p) != '.' and p.is_dir():
        subprocess.Popen(['explorer', str(p)])
        return jsonify({'ok': True})
    return jsonify({'ok': False, 'error': 'Chưa có thư mục để mở'}), 404


def xoa_tam() -> None:
    if _tam:
        shutil.rmtree(_tam, ignore_errors=True)


def xoa_tam_khi_dong_cua_so() -> None:
    """Bấm X trên cửa sổ đen thì Windows tắt thẳng, atexit không kịp chạy. Phải tự dọn bản chép của ảnh kéo thả."""
    if os.name != 'nt':
        return
    import ctypes
    @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)
    def khi_dong(su_kien):
        if su_kien in (2, 5, 6):                     # đóng cửa sổ, đăng xuất, tắt máy
            huy.set()
            xoa_tam()
        return 0
    xoa_tam_khi_dong_cua_so.giu = khi_dong           # giữ tham chiếu, mất là Windows gọi vào chỗ trống
    ctypes.windll.kernel32.SetConsoleCtrlHandler(khi_dong, 1)


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', 0))
        return int(s.getsockname()[1])


def open_browser_when_ready(port: int, url: str) -> None:
    for _ in range(80):
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=.15):
                webbrowser.open(url)
                return
        except OSError:
            time.sleep(.1)


if __name__ == '__main__':
    import atexit, logging
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    for stream in (sys.stdout, sys.stderr):
        if stream is not None:
            stream.reconfigure(encoding='utf-8', errors='replace')
    atexit.register(xoa_tam)
    xoa_tam_khi_dong_cua_so()
    port = int(os.environ.get('LUNA_PORT') or find_free_port())
    url = f'http://127.0.0.1:{port}/'
    if not os.environ.get('LUNA_KHONG_MO'):
        threading.Thread(target=open_browser_when_ready, args=(port, url), daemon=True).start()
    print(f'LUNA Image Tool v{APP_VERSION}\n\nĐang chạy tại {url}\nGiữ cửa sổ này mở khi sử dụng. Đóng cửa sổ này để thoát phần mềm.\n', flush=True)
    app.run('127.0.0.1', port, debug=False, threaded=True, use_reloader=False)
