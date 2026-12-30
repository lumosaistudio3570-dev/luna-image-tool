// Lõi nén chạy trong trình duyệt: cùng cách làm với nen.py. Không gửi ảnh đi đâu cả.
export const SAN = 25, TRAN = 95, DUOI = { jpg: '.jpg', webp: '.webp' }, MIME = { jpg: 'image/jpeg', webp: 'image/webp' }

/** Tìm cỡ ảnh và chất lượng tốt nhất mà không vượt `toiDa` byte. `ma(tiLe, q)` trả về { size } của ảnh đã mã hoá. */
export async function tim(ma, toiDa, canh) {
  let tiLe = 1, san = SAN, thu = await ma(tiLe, san)
  while (thu.size > toiDa) {
    if (canh * tiLe <= 64) { if (san === 1) throw new Error('Không thể nén ảnh này xuống mức yêu cầu'); san = Math.max(1, san - 20) }
    else tiLe *= Math.max(.35, Math.min(.95, Math.sqrt(toiDa / thu.size) * .98))
    thu = await ma(tiLe, san)
  }
  let thap = san, cao = TRAN, tot = thu, q0 = san
  while (thap < cao) { const q = (thap + cao + 1) >> 1, d = await ma(tiLe, q); if (d.size <= toiDa) { thap = q0 = q; tot = d } else cao = q - 1 }
  return { blob: tot, quality: q0, tiLe }
}

const veLen = (anh, w, h, nen) => { const c = new OffscreenCanvas(w, h), x = c.getContext('2d'); if (nen) { x.fillStyle = '#fff'; x.fillRect(0, 0, w, h) } x.imageSmoothingEnabled = true; x.imageSmoothingQuality = 'high'; x.drawImage(anh, 0, 0, w, h); return c }
// Trình duyệt thu nhỏ một phát quá sâu sẽ bị răng cưa, nên thu từng nấc một nửa.
const thuNho = (anh, w, h, nen) => { let a = anh, cw = anh.width, ch = anh.height; while (cw > w * 2 && ch > h * 2) { cw = Math.round(cw / 2); ch = Math.round(ch / 2); a = veLen(a, cw, ch, nen) } return veLen(a, w, h, nen) }

export async function nenTep(tep, { kb = 200, format = 'jpg', maxSide = 0, exact = false } = {}) {
  const dich = kb * 1024, anh = await createImageBitmap(tep, { imageOrientation: 'from-image' }).catch(() => { throw new Error('tệp hỏng hoặc trình duyệt không đọc được kiểu ảnh này') })
  try {
    const dai = Math.max(anh.width, anh.height), k0 = maxSide && dai > maxSide ? maxSide / dai : 1
    let blob, size, q
    if (tep.size <= dich && tep.type === MIME[format] && k0 === 1) { blob = tep; size = `${anh.width}x${anh.height}`; q = 'giữ nguyên' }
    else {
      const nho = new Map(), lay = t => { const w = Math.max(1, Math.round(anh.width * k0 * t)), h = Math.max(1, Math.round(anh.height * k0 * t)), key = w + 'x' + h; if (!nho.has(key)) { nho.clear(); nho.set(key, thuNho(anh, w, h, format === 'jpg')) } return nho.get(key) }
      const r = await tim(async (t, chat) => { const b = await lay(t).convertToBlob({ type: MIME[format], quality: chat / 100 }); if (b.type !== MIME[format]) throw new Error('Trình duyệt này không xuất được ' + format.toUpperCase()); return b }, dich, dai * k0)
      blob = r.blob; q = r.quality; const c = lay(r.tiLe); size = `${c.width}x${c.height}`
    }
    if (exact && format === 'jpg') blob = new Blob([blob, new Uint8Array(dich - blob.size)], { type: MIME.jpg })
    return { blob, size, q }
  } finally { anh.close() }
}

export const tenAnToan = s => { let n = String(s).trim().replace(/[<>:"/\\|?*\x00-\x1f]+/g, '').replace(/\s+/g, '-').replace(/-{2,}/g, '-').replace(/^[ .-]+|[ .-]+$/g, ''); if (/^(con|prn|aux|nul|com\d|lpt\d)$/i.test(n)) n += '-anh'; return n || 'anh' }
export function datTen(ds, { keepNames, base, start, digits, format }) { const co = new Set(); return ds.map((t, i) => { const g = keepNames ? tenAnToan(t.name.replace(/\.[^.]+$/, '')) : `${tenAnToan(base)}-${String(start + i).padStart(digits, '0')}`; let n = g + DUOI[format], k = 2; while (co.has(n.toLowerCase())) n = `${g}-${k++}${DUOI[format]}`; co.add(n.toLowerCase()); return n }) }

// ---- ZIP không nén (ảnh đã nén rồi, nén nữa chỉ tốn thời gian)
const BANG = Uint32Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0 })
export const crc32 = b => { let c = ~0; for (let i = 0; i < b.length; i++) c = BANG[(c ^ b[i]) & 255] ^ (c >>> 8); return ~c >>> 0 }
export function goiZip(tep) {           // [{ name, data: Uint8Array }]
  const ra = [], muc = [], n = new Date(), gio = (n.getHours() << 11) | (n.getMinutes() << 5) | (n.getSeconds() >> 1), ngay = ((n.getFullYear() - 1980) << 9) | ((n.getMonth() + 1) << 5) | n.getDate(); let vt = 0
  for (const t of tep) {
    const ten = new TextEncoder().encode(t.name), dau = (o, chuKy, kich, bu) => { const b = new Uint8Array(kich + ten.length), v = new DataView(b.buffer); v.setUint32(0, chuKy, true); v.setUint16(4, 20, true); if (bu) v.setUint16(6, 20, true); const p = 6 + bu; v.setUint16(p, 0x0800, true); v.setUint16(p + 4, gio, true); v.setUint16(p + 6, ngay, true); v.setUint32(p + 8, o, true); v.setUint32(p + 12, t.data.length, true); v.setUint32(p + 16, t.data.length, true); v.setUint16(p + 20, ten.length, true); if (bu) v.setUint32(42, vt, true); b.set(ten, kich); return b }, crc = crc32(t.data)
    const d = dau(crc, 0x04034b50, 30, 0); muc.push(dau(crc, 0x02014b50, 46, 2)); ra.push(d, t.data); vt += d.length + t.data.length
  }
  const dai = muc.reduce((a, b) => a + b.length, 0), het = new DataView(new ArrayBuffer(22)); het.setUint32(0, 0x06054b50, true); het.setUint16(8, tep.length, true); het.setUint16(10, tep.length, true); het.setUint32(12, dai, true); het.setUint32(16, vt, true)
  return new Blob([...ra, ...muc, het.buffer], { type: 'application/zip' })
}
