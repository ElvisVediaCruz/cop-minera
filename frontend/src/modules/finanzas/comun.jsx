import { METODOS_PAGO } from '../../components/Comunes'

export const MENU_FINANZAS = [
  { ruta: '/finanzas/multas', etiqueta: 'Multas de reuniones' },
  { ruta: '/finanzas/comisiones', etiqueta: 'Comisiones' },
]

export const ESTADOS_MULTA = {
  pendiente: { etiqueta: 'Sin pagar', color: 'error' },
  parcial: { etiqueta: 'Parcial', color: 'warning' },
  pagada: { etiqueta: 'Pagada', color: 'success' },
}

export const TIPOS_ACTIVIDAD = { reunion: 'Reunión', congreso: 'Congreso', ampliado: 'Ampliado' }

/** Etiqueta del método de pago; «dividendo» lo pone el sistema al descontar del dividendo. */
export function metodoTexto(metodo) {
  if (metodo === 'dividendo') return 'Descontado del dividendo'
  return METODOS_PAGO.find((x) => x.value === metodo)?.label || metodo || '—'
}

export function socioTexto(fila) {
  return fila.socio ? `${fila.socio.numero_socio} · ${fila.socio.nombre}` : '—'
}
