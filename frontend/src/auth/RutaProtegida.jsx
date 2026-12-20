import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { Spin } from 'antd'

import { useAuth } from './AuthContext'
import SinAcceso from '../pages/SinAcceso'

/**
 * Exige sesión y, si se indica, un permiso.
 * Ocultar pantallas es solo comodidad: el servidor valida los permisos de verdad.
 */
export default function RutaProtegida({ permiso, children }) {
  const { usuario, cargando, puede } = useAuth()
  const location = useLocation()

  if (cargando) {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <Spin size="large" />
      </div>
    )
  }
  if (!usuario) {
    return <Navigate to="/login" replace state={{ desde: location }} />
  }
  if (usuario.debe_cambiar_password && location.pathname !== '/perfil') {
    return <Navigate to="/perfil" replace />
  }
  const permitido = !permiso || (Array.isArray(permiso) ? permiso.some(puede) : puede(permiso))
  if (!permitido) {
    return <SinAcceso />
  }
  return children ?? <Outlet />
}
