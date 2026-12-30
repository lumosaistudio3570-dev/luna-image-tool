// Một giao diện, hai cách chạy: mở từ phần mềm Windows thì Python xử lý, mở trên mạng thì trình duyệt tự xử lý.
import { nenTep, datTen, goiZip } from './nen.js'
const $ = s => document.querySelector(s), EXT = /\.(jpe?g|jfif|png|bmp|gif|tiff?|webp)$/i
const co = b => Math.abs(b) >= 1048576 ? (b / 1048576).toFixed(2).replace('.', ',') + ' MB' : Math.round(b / 1024) + ' KB'
let files = [], ban = false, dung = false, ketQua = null
const MAY = ['127.0.0.1', 'localhost'].includes(location.hostname) && await fetch('api/version', { cache: 'no-store' }).then(r => r.ok && r.json()).then(v => !!v?.version).catch(() => false)
document.documentElement.dataset.kieu = MAY ? 'may' : 'web'
const noi = (s, loi) => { const e = $('#status'); e.textContent = s; e.classList.toggle('loi', !!loi) }

function ve() {
  $('#count').textContent = `${files.length} ảnh`; $('#clear').hidden = !files.length
  const l = $('#list'); l.replaceChildren(...files.slice(0, 200).map((f, i) => { const d = document.createElement('div'), a = document.createElement('span'), b = document.createElement('span'), x = document.createElement('button'); d.className = 'file-item'; a.textContent = f.name; b.textContent = f.ra != null ? `${co(f.bytes)} → ${co(f.ra)}` : co(f.bytes); x.type = 'button'; x.className = 'bo'; x.textContent = '×'; x.setAttribute('aria-label', 'Bỏ ' + f.name); x.disabled = ban; x.onclick = () => { files.splice(i, 1); ve() }; d.append(a, b, x); return d }))
  if (files.length > 200) { const d = document.createElement('div'); d.className = 'file-item'; d.textContent = `... và ${files.length - 200} ảnh khác`; l.append(d) }
  $('#s2').classList.toggle('active', files.length > 0)
}
const them = ds => { const cu = new Set(files.map(f => f.path || f.name + f.bytes)), moi = ds.filter(f => !cu.has(f.path || f.name + f.bytes)); files.push(...moi); ve(); noi(moi.length ? `Đã thêm ${moi.length} ảnh.` : ds.length ? 'Các ảnh này đã có trong danh sách.' : 'Không thấy ảnh nào đọc được.', !ds.length) }

async function goi(duong, body) { const r = await fetch('api/' + duong, { method: 'POST', cache: 'no-store', ...(body instanceof FormData ? { body } : { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) }) }), d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.error || 'Phần mềm không trả lời. Cửa sổ đen còn mở không?'); return d }

// ---- Thêm ảnh: kéo thả, chọn tệp, chọn thư mục, dán
async function nhanTep(ds) {
  const anh = ds.filter(f => EXT.test(f.name) || f.type.startsWith('image/')); if (!anh.length) return them([])
  if (!MAY) return them(anh.map(f => ({ name: f.name, bytes: f.size, tep: f })))
  noi(`Đang nhận ${anh.length} ảnh...`); const ra = []
  for (let i = 0; i < anh.length; i += 20) { const fd = new FormData(); anh.slice(i, i + 20).forEach(f => fd.append('files', f, f.name)); ra.push(...await goi('upload', fd)) }
  them(ra)
}
async function moThuMuc(e) { if (e.isFile) return [await new Promise((ok, no) => e.file(ok, no))]; const r = e.createReader(), ra = []; for (;;) { const m = await new Promise((ok, no) => r.readEntries(ok, no)); if (!m.length) break; for (const x of m) ra.push(...await moThuMuc(x)) } return ra }
const drop = $('#drop'); let sau = 0
addEventListener('dragover', e => e.preventDefault()); addEventListener('drop', e => e.preventDefault())
drop.addEventListener('dragenter', () => { sau++; drop.classList.add('drag') }); drop.addEventListener('dragleave', () => { if (--sau <= 0) { sau = 0; drop.classList.remove('drag') } })
drop.addEventListener('drop', async e => { sau = 0; drop.classList.remove('drag'); if (ban) return; const ms = [...e.dataTransfer.items].map(i => i.webkitGetAsEntry?.()).filter(Boolean), th = [...e.dataTransfer.files]; try { await nhanTep(ms.length ? (await Promise.all(ms.map(moThuMuc))).flat() : th) } catch (x) { noi(x.message, 1) } })
addEventListener('paste', e => { const f = [...(e.clipboardData?.files || [])]; if (f.length && !ban) nhanTep(f).catch(x => noi(x.message, 1)) })
for (const [nut, o, mode] of [['#addFiles', '#pickFiles', 'files'], ['#addFolder', '#pickFolder', 'folder']]) {
  $(nut).onclick = async e => { if (!MAY) return $(o).click(); const b = e.currentTarget; b.disabled = true; noi('Đang mở hộp chọn...'); try { const d = await goi('dialog/' + mode); d.length ? them(d) : noi('Bạn chưa chọn ảnh.') } catch (x) { noi(x.message, 1) } finally { b.disabled = false } }
  $(o).onchange = e => { nhanTep([...e.target.files]).catch(x => noi(x.message, 1)); e.target.value = '' }
}
$('#clear').onclick = () => { if (!ban) { files = []; ve(); noi('Đã xoá danh sách. Ảnh gốc vẫn còn nguyên.') } }
$('#chooseOutput').onclick = async () => { try { const d = await goi('dialog/output'); if (d.path) $('#output').value = d.path } catch (x) { noi(x.message, 1) } }

// ---- Thiết lập, nhớ cho lần sau
const O = ['base', 'start', 'digits', 'target', 'side', 'format', 'exact', 'keep'], gt = e => e.type === 'checkbox' ? e.checked : e.value
try { const s = JSON.parse(localStorage.lunaAnh || '{}'); for (const k of O) if (k in s) $('#' + k)[$('#' + k).type === 'checkbox' ? 'checked' : 'value'] = s[k] } catch {}
const doi = () => { const jpg = $('#format').value === 'jpg'; $('#exact').disabled = !jpg; for (const k of ['base', 'start', 'digits']) $('#' + k).disabled = $('#keep').checked; $('#hint').textContent = jpg && $('#exact').checked ? `Mỗi ảnh đúng ${($('#target').value * 1024).toLocaleString('vi-VN')} byte. Phần thiếu được thêm byte rỗng, chỉ nên dùng khi nơi nhận bắt buộc.` : 'Mỗi ảnh nhẹ hơn hoặc bằng mức này. Ảnh vốn đã nhẹ thì giữ nguyên.'; try { localStorage.lunaAnh = JSON.stringify(Object.fromEntries(O.map(k => [k, gt($('#' + k))]))) } catch {} }
O.forEach(k => $('#' + k).addEventListener('input', doi)); doi()
function docThietLap() { const so = (k, ten, a, b) => { const v = $('#' + k).value.trim(), n = Number(v || (k === 'side' ? 0 : NaN)); if (!Number.isInteger(n) || n < a || n > b) { $('#' + k).focus(); throw new Error(`${ten} phải là số từ ${a} đến ${b}`) } return n }; return { targetKB: so('target', 'Dung lượng', 1, 102400), start: so('start', 'Số bắt đầu', 0, 1e6), digits: so('digits', 'Số chữ số', 1, 6), maxSide: so('side', 'Cạnh dài', 0, 20000), base: $('#base').value, format: $('#format').value, exact: $('#exact').checked && $('#format').value === 'jpg', keepNames: $('#keep').checked } }

const chay = b => { ban = b; $('#run span').textContent = b ? 'DỪNG LẠI' : 'BẮT ĐẦU XỬ LÝ'; $('#run').classList.toggle('dung', b); $('#s3').classList.toggle('active', b || !!ketQua); ve() }
const tienDo = (p, ok, saved) => { $('#percent').textContent = p + '%'; $('#bar').style.width = p + '%'; $('#exactCount').textContent = ok; $('#saved').textContent = saved > 0 ? 'Nhẹ đi ' + co(saved) : '' }
const loiRa = ds => { $('#errors').hidden = !ds.length; $('#errors').replaceChildren(...ds.map(s => { const p = document.createElement('p'); p.textContent = s; return p })) }

$('#run').onclick = async () => {
  if (ban) { dung = true; if (MAY) goi('cancel').catch(() => {}); return noi('Đang dừng sau ảnh này...') }
  try {
    if (!files.length) throw new Error('Hãy thêm ảnh trước.'); const v = docThietLap(); loiRa([]); tienDo(0, 0, 0)
    if (MAY) { await goi('start', { ...v, output: $('#output').value, files: files.map(({ path, name }) => ({ path, name })) }); chay(true); theoDoi() } else await chayWeb(v)
  } catch (x) { noi(x.message, 1) }
}
async function theoDoi() { for (;;) { try { const s = await (await fetch('api/status', { cache: 'no-store' })).json(); tienDo(s.progress, s.ok, s.saved); noi(s.status, !s.running && s.failed); loiRa(s.errors); if (!s.running) { ketQua = s; return chay(false) } } catch { chay(false); return noi('Mất kết nối với phần mềm. Cửa sổ đen còn mở không?', 1) } await new Promise(r => setTimeout(r, 250)) } }
async function chayWeb(v) {
  dung = false; ketQua = null; $('#save').hidden = true; files.forEach(f => delete f.ra); chay(true); const ten = datTen(files, v), ra = [], loi = []; let ok = 0, nhe = 0
  try {
    for (let i = 0; i < files.length && !dung; i++) {
      const f = files[i]; noi(`Đang xử lý ${i + 1}/${files.length}: ${f.name}`); await new Promise(r => setTimeout(r))
      try { const r = await nenTep(f.tep, { kb: v.targetKB, format: v.format, maxSide: v.maxSide, exact: v.exact }); ra.push({ name: ten[i], blob: r.blob }); f.ra = r.blob.size; ok++; nhe += f.bytes - r.blob.size } catch (x) { loi.push(`${f.name}: ${x.message}`); loiRa(loi) }
      tienDo(Math.round((i + 1) / files.length * 100), ok, nhe)
    }
    ketQua = ra.length ? ra : null; $('#save').hidden = !ra.length; noi(`${dung ? 'Đã dừng' : 'Hoàn tất'}: ${ok} ảnh xong${loi.length ? `, ${loi.length} ảnh lỗi` : ''}.${ok ? ' Bấm "Tải về".' : ''}`, loi.length)
  } finally { chay(false) }
}
const taiVe = (b, ten) => { const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = ten; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60000) }
$('#save').onclick = async () => { if (!Array.isArray(ketQua)) return; if (ketQua.length === 1) return taiVe(ketQua[0].blob, ketQua[0].name); taiVe(goiZip(await Promise.all(ketQua.map(async r => ({ name: r.name, data: new Uint8Array(await r.blob.arrayBuffer()) })))), 'luna-anh.zip') }
$('#openOutput').onclick = () => goi('open-output', { path: $('#output').value }).catch(x => noi(x.message, 1))
addEventListener('beforeunload', e => { if (ban) e.preventDefault() })
noi('Sẵn sàng'); document.documentElement.dataset.san = '1'
