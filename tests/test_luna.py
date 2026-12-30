"""python -m unittest discover -s tests   (cần Pillow và Flask)"""
import csv, io, sys, tempfile, threading, time, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image, ImageCms, ImageDraw
import app as A
from nen import chuan_bi, nen_anh


def anh(w=900, h=700, mode='RGB'):
    im = Image.linear_gradient('L').resize((w, h)); im = Image.merge('RGB', (im, im.rotate(180), im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)))
    im = Image.blend(im, Image.effect_noise((w, h), 60).convert('RGB'), .4); ImageDraw.Draw(im).ellipse((w // 4, h // 4, w // 2, h // 2), fill=(230, 60, 20)); return im.convert(mode)


class LoiCu(unittest.TestCase):
    """Mỗi bài là một lỗi có thật của bản 3.0.7."""
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.d = Path(self.t.name); self.o = self.d / 'ra'; self.c = A.app.test_client(); A.state.update(running=False)

    def tearDown(self): self.cho(); self.t.cleanup()

    def cho(self):
        for _ in range(600):
            if not A.state['running']: return
            time.sleep(.02)
        self.fail('kẹt ở trạng thái đang chạy')

    def chay(self, *ten, **k):
        r = self.c.post('/api/start', json={'files': [{'path': str(self.d / t), 'name': t} for t in ten], 'output': str(self.o), 'base': 'a', 'targetKB': 100, **k})
        if r.status_code == 200: self.cho()
        return r

    def test_anh_nho_khong_bi_phinh_to(self):
        anh(200, 150).save(self.d / 'n.jpg', quality=60); self.chay('n.jpg'); self.assertEqual((self.o / 'a-001.jpg').read_bytes(), (self.d / 'n.jpg').read_bytes())

    def test_khong_vuot_qua_muc_dat(self):
        anh(2400, 1800).save(self.d / 'to.png')
        for f in ('jpg', 'webp'):
            for kb in (30, 100, 700): self.chay('to.png', targetKB=kb, format=f, base=f'{f}{kb}'); p = self.o / f'{f}{kb}-001.{f}'; self.assertLessEqual(p.stat().st_size, kb * 1024); self.assertGreater(p.stat().st_size, kb * 1024 * .6); Image.open(p).load()

    def test_dung_chinh_xac_van_con(self):
        anh().save(self.d / 'a.png'); self.chay('a.png', exact=True); p = self.o / 'a-001.jpg'; self.assertEqual(p.stat().st_size, 102400); Image.open(p).load()

    def test_png_16_bit_khong_trang_xoa(self):
        im = Image.new('I;16', (256, 256)); im.putdata([x * 257 for y in range(256) for x in range(256)]); im.save(self.d / 'x.png')
        with Image.open(self.d / 'x.png') as f: px = chuan_bi(f)
        self.assertEqual([px.getpixel((x, 9))[0] for x in (0, 128, 255)], [0, 128, 255])

    def test_bao_cao_dang_mo_thi_ghi_ten_khac(self):
        if sys.platform != 'win32': self.skipTest('khoá tệp kiểu Windows')
        import ctypes
        anh(50, 50).save(self.d / 'n.jpg'); self.chay('n.jpg'); k = ctypes.windll.kernel32; k.CreateFileW.restype = ctypes.c_void_p
        h = k.CreateFileW(str(self.o / 'bao-cao-xu-ly.csv'), 0x80000000, 0, None, 3, 0, None)
        try: self.chay('n.jpg'); self.assertTrue((self.o / 'bao-cao-xu-ly-2.csv').exists()); self.assertIn('Hoàn tất', A.state['status'])
        finally: k.CloseHandle(ctypes.c_void_p(h))

    def test_nhap_sai_thi_noi_ro(self):
        anh(50, 50).save(self.d / 'n.jpg')
        for k, chu in (({'targetKB': ''}, 'con số'), ({'targetKB': 0}, 'từ 1'), ({'output': 'Q:\\khong-co' if sys.platform == 'win32' else '/dev/null/x'}, 'Không ghi được'), ({'files': []}, 'Chưa có ảnh'), ({'output': ''}, 'Chưa chọn')):
            r = self.chay('n.jpg', **k); self.assertEqual(r.status_code, 400); self.assertIn(chu, r.json['error']); self.assertFalse(A.state['running'])

    def test_bam_dup_chi_chay_mot_luot(self):
        anh(1500, 1500).save(self.d / 'a.png'); ma = []
        def go(): ma.append(A.app.test_client().post('/api/start', json={'files': [{'path': str(self.d / 'a.png'), 'name': 'a.png'}] * 3, 'output': str(self.o)}).status_code)
        T = [threading.Thread(target=go) for _ in range(6)]; [t.start() for t in T]; [t.join() for t in T]; self.assertEqual(sorted(ma), [200] + [409] * 5)

    def test_keo_tha(self):
        b = io.BytesIO(); anh(80, 60).save(b, 'PNG'); b.seek(0)
        r = self.c.post('/api/upload', data={'files': [(b, 'Ảnh của tôi.png'), (io.BytesIO(b'x'), 'ghi-chu.txt')]}); self.assertEqual([x['name'] for x in r.json], ['Ảnh của tôi.png'])
        self.c.post('/api/start', json={'files': r.json, 'output': str(self.o), 'keepNames': True}); self.cho(); self.assertTrue((self.o / 'Ảnh-của-tôi.jpg').exists())


class ConLai(LoiCu):
    for _n in [n for n in dir(LoiCu) if n.startswith('test_')]: locals()[_n] = None

    def test_anh_hong_khong_lam_hong_ca_me(self):
        anh(50, 50).save(self.d / 'n.jpg'); (self.d / 'h.jpg').write_bytes(b'khong phai anh'); self.chay('h.jpg', 'n.jpg', 'mat.jpg'); s = A.state; self.assertEqual((s['ok'], s['failed']), (1, 2)); self.assertIn('không tìm thấy', s['errors'][1])
        with (self.o / 'bao-cao-xu-ly.csv').open(encoding='utf-8-sig') as f: self.assertEqual(len(list(csv.reader(f))), 4)

    def test_khong_ghi_de(self):
        anh(50, 50).save(self.d / 'n.jpg'); self.chay('n.jpg'); self.chay('n.jpg'); self.assertEqual(len(list(self.o.glob('*.jpg'))), 2)

    def test_nen_trong_suot(self):
        im = Image.new('RGBA', (300, 300)); ImageDraw.Draw(im).ellipse((50, 50, 250, 250), fill=(255, 0, 0, 255))
        g = lambda f: Image.open(io.BytesIO(nen_anh(im, 50000, f)['data'])); self.assertEqual(g('webp').convert('RGBA').getpixel((2, 2))[3], 0); self.assertGreater(min(g('jpg').getpixel((2, 2))), 250)

    def test_ho_so_mau_ve_srgb(self):
        p = ImageCms.ImageCmsProfile(ImageCms.createProfile('LAB')).tobytes(); im = anh(20, 20); im.info['icc_profile'] = p; self.assertEqual(chuan_bi(im).mode, 'RGB')      # hồ sơ lạ thì bỏ qua, không được nổ

    def test_xoay_theo_dien_thoai(self):
        im = anh(40, 20); e = im.getexif(); e[274] = 6; im.save(self.d / 'x.jpg', exif=e)
        with Image.open(self.d / 'x.jpg') as f: self.assertEqual(chuan_bi(f).size, (20, 40))

    def test_canh_dai(self): r = nen_anh(anh(1600, 800), 10**7, canh_dai=400); self.assertEqual((r['width'], r['height']), (400, 200))

    def test_ten_an_toan(self): self.assertEqual([A.safe_name(x) for x in ('a/b:c', '  ', 'CON', 'ảnh  đẹp')], ['abc', 'anh', 'CON-anh', 'ảnh-đẹp'])

    def test_trang_web_la_khong_ra_lenh_duoc(self):
        self.assertEqual(self.c.post('/api/cancel', headers={'Origin': 'https://trang-la.example'}).status_code, 403); self.assertEqual(self.c.get('/api/status', headers={'Host': 'trang-la.example'}).status_code, 403)


if __name__ == '__main__': unittest.main()
