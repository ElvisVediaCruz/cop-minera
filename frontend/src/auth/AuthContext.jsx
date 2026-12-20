import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'

import { alExpirarSesion, api, cerrarSesionEnServidor, renovarAccess, sesion } from '../api/cliente'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const queryClient = useQueryClient()
  const [usuario, setUsuario] = useState(null)
  const [cargando, setCargando] = useState(true)

  const limpiarLocal = useCallback(() => {
    sesion.limpiar()
    queryClient.clear()
    setUsuario(null)
  }, [queryClient])

  // Al abrir la página: si hay refresh token, recupera la sesión.
  useEffect(() => {
    alExpirarSesion(() => setUsuario(null))
    let activo = true
    ;(async () => {
      if (!sesion.getRefresh()) {
        setCargando(false)
        return
      }
      try {
        await renovarAccess()
        const { data } = await api.get('/auth/yo')
        if (activo) setUsuario(data)
      } catch {
        sesion.limpiar()
      } finally {
        if (activo) setCargando(false)
      }
    })()
    return () => { activo = false }
  }, [])

  const login = useCallback(async (nombre_usuario, password) => {
    const { data } = await api.post('/auth/login', { nombre_usuario, password })
    sesion.setAccess(data.access_token)
    sesion.setRefresh(data.refresh_token)
    setUsuario(data.usuario)
    return data.usuario
  }, [])

  const logout = useCallback(async () => {
    try {
      await cerrarSesionEnServidor()
    } catch {
      // Aunque falle el servidor, la sesión local se cierra igual.
    } finally {
      limpiarLocal()
    }
  }, [limpiarLocal])

  const recargarUsuario = useCallback(async () => {
    const { data } = await api.get('/auth/yo')
    setUsuario(data)
    return data
  }, [])

  const puede = useCallback((permiso) => Boolean(usuario?.permisos?.includes(permiso)), [usuario])

  const valor = useMemo(
    () => ({ usuario, cargando, login, logout, recargarUsuario, puede }),
    [usuario, cargando, login, logout, recargarUsuario, puede],
  )

  return <AuthContext.Provider value={valor}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const contexto = useContext(AuthContext)
  if (!contexto) throw new Error('useAuth debe usarse dentro de AuthProvider')
  return contexto
}
