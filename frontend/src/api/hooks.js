import { useCallback } from 'react'
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'
import { App } from 'antd'

import { api, mensajeDeError } from './cliente'

/** GET con caché. La clave es la URL + los parámetros. */
export function useApi(url, params, { enabled = true } = {}) {
  return useQuery({
    queryKey: [url, params],
    queryFn: () => api.get(url, { params }).then((r) => r.data),
    placeholderData: keepPreviousData,
    enabled: enabled && Boolean(url),
  })
}

/**
 * Ejecuta una acción (POST/PATCH), muestra el aviso y refresca todas las consultas abiertas.
 * - `accion(fn, 'Mensaje')`: muestra el error con un aviso.
 * - `guardar(fn, 'Mensaje')`: relanza el error para que el formulario marque los campos.
 */
export function useAcciones() {
  const queryClient = useQueryClient()
  const { message } = App.useApp()

  const guardar = useCallback(async (fn, exito) => {
    const respuesta = await fn()
    await queryClient.invalidateQueries()
    if (exito) message.success(exito)
    return respuesta?.data
  }, [queryClient, message])

  const accion = useCallback(async (fn, exito) => {
    try {
      return await guardar(fn, exito)
    } catch (error) {
      message.error(mensajeDeError(error))
      return undefined
    }
  }, [guardar, message])

  return { accion, guardar }
}

/** Abre (o descarga) un PDF u otro archivo protegido por la sesión. */
export async function abrirArchivo(url, params, nombre) {
  const respuesta = await api.get(url, { params, responseType: 'blob' })
  const enlace = URL.createObjectURL(respuesta.data)
  if (nombre) {
    const a = document.createElement('a')
    a.href = enlace
    a.download = nombre
    a.click()
  } else {
    window.open(enlace, '_blank', 'noopener')
  }
  setTimeout(() => URL.revokeObjectURL(enlace), 60_000)
}
