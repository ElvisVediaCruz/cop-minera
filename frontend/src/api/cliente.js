import axios from 'axios'

// En desarrollo, Vite reenvía /api al backend. En producción (Vercel) VITE_API_URL apunta a
// Render, p. ej. https://cop-minera-api.onrender.com/api/v1
const BASE = import.meta.env.VITE_API_URL || '/api/v1'
const CLAVE_REFRESH = 'cop_minera_refresh'

// El access token vive solo en memoria; el refresh token en localStorage
// para mantener la sesión al recargar la página.
let accessToken = null
let alCerrarSesion = null
let renovacionEnCurso = null

export const sesion = {
  getAccess: () => accessToken,
  setAccess: (token) => { accessToken = token },
  getRefresh() {
    try { return localStorage.getItem(CLAVE_REFRESH) } catch { return null }
  },
  setRefresh(token) {
    try {
      if (token) localStorage.setItem(CLAVE_REFRESH, token)
      else localStorage.removeItem(CLAVE_REFRESH)
    } catch { /* almacenamiento no disponible */ }
  },
  limpiar() {
    accessToken = null
    this.setRefresh(null)
  },
}

export function alExpirarSesion(fn) {
  alCerrarSesion = fn
}

export const api = axios.create({ baseURL: BASE })

api.interceptors.request.use((config) => {
  if (accessToken && !config.headers.Authorization) {
    config.headers.Authorization = `Bearer ${accessToken}`
  }
  return config
})

/** Pide un access token nuevo con el refresh token. Varias llamadas a la vez comparten la misma petición. */
export function renovarAccess() {
  const refresh = sesion.getRefresh()
  if (!refresh) return Promise.reject(new Error('Sin sesión'))
  if (!renovacionEnCurso) {
    renovacionEnCurso = axios
      .post(`${BASE}/auth/refresh`, null, { headers: { Authorization: `Bearer ${refresh}` } })
      .then((r) => {
        accessToken = r.data.access_token
        return accessToken
      })
      .finally(() => { renovacionEnCurso = null })
  }
  return renovacionEnCurso
}

api.interceptors.response.use(
  (respuesta) => respuesta,
  async (error) => {
    const original = error.config
    const esRutaDeSesion = original?.url?.startsWith('/auth/login') || original?.url?.startsWith('/auth/refresh')
    if (error.response?.status === 401 && original && !original._reintento && !esRutaDeSesion && sesion.getRefresh()) {
      original._reintento = true
      try {
        const nuevo = await renovarAccess()
        original.headers.Authorization = `Bearer ${nuevo}`
        return api(original)
      } catch {
        sesion.limpiar()
        alCerrarSesion?.()
      }
    }
    return Promise.reject(error)
  },
)

export function cerrarSesionEnServidor() {
  const refresh = sesion.getRefresh()
  if (!refresh) return Promise.resolve()
  return axios.post(`${BASE}/auth/logout`, null, { headers: { Authorization: `Bearer ${refresh}` } })
}

/** Mensaje legible para mostrar al usuario. */
export function mensajeDeError(error) {
  const mensaje = error?.response?.data?.error?.mensaje
  if (mensaje) return mensaje
  if (error?.request && !error?.response) return 'No se pudo conectar con el servidor. Revise su conexión.'
  return 'Ocurrió un error inesperado.'
}

/** Errores por campo devueltos por el servidor: { campo: mensaje }. */
export function erroresDeCampos(error) {
  return error?.response?.data?.error?.detalles || {}
}
