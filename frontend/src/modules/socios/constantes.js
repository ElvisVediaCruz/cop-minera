export const ESTADOS_SOCIO = {
  activo: { etiqueta: 'Activo', color: 'success' },
  inactivo: { etiqueta: 'Inactivo', color: 'default' },
  retirado: { etiqueta: 'Retirado', color: 'error' },
}

export const OPCIONES_ESTADO = Object.entries(ESTADOS_SOCIO).map(([value, { etiqueta }]) => ({ value, label: etiqueta }))

export const TIPOS_DOCUMENTO = {
  cedula_identidad: 'Cédula de identidad',
  contrato: 'Contrato',
  certificado: 'Certificado',
  otro: 'Otro',
}

export const OPCIONES_TIPO_DOCUMENTO = Object.entries(TIPOS_DOCUMENTO).map(([value, label]) => ({ value, label }))
