import { useAuth } from './AuthContext'

/** Muestra su contenido solo si el usuario tiene el permiso. Ej.: <Puede permiso="socios.gestionar">…</Puede> */
export default function Puede({ permiso, children }) {
  const { puede } = useAuth()
  return puede(permiso) ? children : null
}
