import { z } from 'zod'
import dayjs from 'dayjs'

const obligatorio = (max) => z.string().trim().min(1, 'Este campo es obligatorio.').max(max, `Máximo ${max} caracteres.`)
const opcionalTexto = (max) => z.string().trim().max(max, `Máximo ${max} caracteres.`).optional().or(z.literal(''))
const noEsFutura = (v) => !v || !dayjs(v).isAfter(dayjs(), 'day')
const FUTURA = 'La fecha no puede ser futura.'

export const socioSchema = z.object({
  nombres: obligatorio(80),
  apellidos: obligatorio(80),
  ci: z
    .string()
    .trim()
    .min(4, 'Debe tener al menos 4 caracteres.')
    .max(20, 'Máximo 20 caracteres.')
    .regex(/^[0-9A-Za-z-]+$/, 'Solo números, letras y guion (ej. 4567123-1A).'),
  fecha_nacimiento: z.any().nullable().refine(noEsFutura, FUTURA),
  telefono: opcionalTexto(20).refine((v) => !v || /^[0-9+\- ]*$/.test(v), 'Solo números, espacios, + y -.'),
  numero_socio: z.string().trim().min(1, 'Este campo es obligatorio.').max(10).regex(/^[0-9]+$/, 'Solo números.'),
  fecha_ingreso: z.any().refine((v) => Boolean(v), 'Este campo es obligatorio.').refine(noEsFutura, FUTURA),
  estado: z.enum(['activo', 'inactivo', 'retirado']),
  habilitado: z.boolean(),
  observaciones: opcionalTexto(500),
})

export const documentoSchema = z.object({
  tipo_documento: z.string({ required_error: 'Elija el tipo.' }).min(1, 'Elija el tipo.'),
  fecha_emision: z.any().nullable().refine(noEsFutura, FUTURA),
  observaciones: opcionalTexto(300),
  archivo: z.any().refine((v) => Boolean(v), 'Seleccione un archivo.'),
})
