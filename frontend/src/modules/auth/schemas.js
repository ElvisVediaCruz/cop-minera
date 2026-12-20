import { z } from 'zod'

export const loginSchema = z.object({
  nombre_usuario: z.string().trim().min(1, 'Ingrese su usuario.'),
  password: z.string().min(1, 'Ingrese su contraseña.'),
})

export const cambiarPasswordSchema = z
  .object({
    password_actual: z.string().min(1, 'Ingrese su contraseña actual.'),
    password_nueva: z
      .string()
      .min(8, 'Debe tener al menos 8 caracteres.')
      .max(72, 'Debe tener como máximo 72 caracteres.'),
    confirmacion: z.string().min(1, 'Repita la contraseña nueva.'),
  })
  .refine((d) => d.password_nueva === d.confirmacion, {
    message: 'Las contraseñas no coinciden.',
    path: ['confirmacion'],
  })
  .refine((d) => d.password_nueva !== d.password_actual, {
    message: 'La contraseña nueva debe ser distinta de la actual.',
    path: ['password_nueva'],
  })
