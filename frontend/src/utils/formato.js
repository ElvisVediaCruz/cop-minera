import dayjs from 'dayjs'

/** "2026-11-20" → "20/11/2026" */
export function formatearFecha(valor) {
  return valor ? dayjs(valor).format('DD/MM/YYYY') : '—'
}

/** Fecha ISO con hora → "20/11/2026 08:15" (hora del navegador = Bolivia) */
export function formatearFechaHora(valor) {
  return valor ? dayjs(valor).format('DD/MM/YYYY HH:mm') : '—'
}

/** dayjs | null → "AAAA-MM-DD" | null, para enviar a la API */
export function aFechaApi(valor) {
  return valor ? dayjs(valor).format('YYYY-MM-DD') : null
}

/** "AAAA-MM-DD" | null → dayjs | null, para los DatePicker */
export function aDayjs(valor) {
  return valor ? dayjs(valor) : null
}

export function formatearBytes(bytes) {
  if (bytes == null) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1).replace('.', ',')} MB`
}

export function iniciales(nombre) {
  return (nombre || '?')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join('')
}

/** 1234.5 o "1234.50" → "1.234,50" (formato boliviano). */
export function numero(valor, decimales = 2) {
  if (valor === null || valor === undefined || valor === '') return '—'
  const n = Number(valor)
  if (Number.isNaN(n)) return String(valor)
  const [entero, fraccion] = Math.abs(n).toFixed(decimales).split('.')
  const conPuntos = entero.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return `${n < 0 ? '−' : ''}${conPuntos}${fraccion ? `,${fraccion}` : ''}`
}

export const bs = (v) => (v === null || v === undefined ? '—' : `Bs ${numero(v)}`)
export const bsEntero = (v) => (v === null || v === undefined ? '—' : `Bs ${numero(v, 0)}`)
export const gramos = (v) => (v === null || v === undefined ? '—' : `${numero(v)} g`)
export const litros = (v) => (v === null || v === undefined ? '—' : `${numero(v)} L`)

/** "2026-11" → "noviembre 2026" */
export function formatearPeriodo(periodo) {
  return periodo ? dayjs(`${periodo}-01`).format('MMMM YYYY') : '—'
}

export function periodoActual() {
  return dayjs().format('YYYY-MM')
}
