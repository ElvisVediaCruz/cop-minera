import { Navigate, Route, Routes } from 'react-router-dom'

import { useAuth } from './auth/AuthContext'
import RutaProtegida from './auth/RutaProtegida'
import AppLayout from './layout/AppLayout'
import Auditoria from './modules/admin/pages/Auditoria'
import Configuracion from './modules/admin/pages/Configuracion'
import Usuarios from './modules/admin/pages/Usuarios'
import { MENU_ADMIN } from './modules/admin/menu'
import Asistencia from './modules/asistencia/pages/Asistencia'
import LlamadoLista from './modules/asistencia/pages/LlamadoLista'
import Login from './modules/auth/pages/Login'
import Perfil from './modules/auth/pages/Perfil'
import Ajam from './modules/compras/pages/Ajam'
import Compras from './modules/compras/pages/Compras'
import Gastos from './modules/compras/pages/Gastos'
import NuevaCompra from './modules/compras/pages/NuevaCompra'
import Proveedores from './modules/compras/pages/Proveedores'
import Distribucion from './modules/dividendos/pages/Distribucion'
import Distribuciones from './modules/dividendos/pages/Distribuciones'
import Empleados from './modules/empleados/pages/Empleados'
import Fallas from './modules/fallas/pages/Fallas'
import Comisiones from './modules/finanzas/pages/Comisiones'
import MultasReuniones from './modules/finanzas/pages/MultasReuniones'
import Inicio from './modules/inicio/pages/Inicio'
import Combustible from './modules/inventario/pages/Combustible'
import Existencias from './modules/inventario/pages/Existencias'
import Movimientos from './modules/inventario/pages/Movimientos'
import RegistrarSalida from './modules/inventario/pages/RegistrarSalida'
import NuevaVenta from './modules/oro/pages/NuevaVenta'
import Semanas from './modules/oro/pages/Semanas'
import Ventas from './modules/oro/pages/Ventas'
import Reportes from './modules/reportes/pages/Reportes'
import FichaSocio from './modules/socios/pages/FichaSocio'
import SociosLista from './modules/socios/pages/SociosLista'
import NoEncontrada from './pages/NoEncontrada'
import SinAcceso from './pages/SinAcceso'

/** Lleva a la primera pantalla de administración que el rol puede ver. */
function InicioAdmin() {
  const { puede } = useAuth()
  const destino = MENU_ADMIN.find((i) => puede(i.permiso))
  return destino ? <Navigate to={destino.ruta} replace /> : <SinAcceso />
}

/** Agrupa rutas que exigen un permiso (o uno de varios). */
const Con = (permiso) => <RutaProtegida permiso={permiso} />

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<RutaProtegida />}>
        <Route element={<AppLayout />}>
          <Route index element={<Inicio />} />
          <Route path="perfil" element={<Perfil />} />

          <Route element={Con('socios.ver')}>
            <Route path="socios" element={<SociosLista />} />
            <Route path="socios/:id" element={<FichaSocio />} />
          </Route>

          <Route element={Con('asistencia.ver')}>
            <Route path="asistencia" element={<Asistencia />} />
            <Route path="asistencia/:id" element={<LlamadoLista />} />
          </Route>

          <Route element={Con('finanzas.ver')}>
            <Route path="finanzas" element={<Navigate to="/finanzas/multas" replace />} />
            <Route path="finanzas/multas" element={<MultasReuniones />} />
            <Route path="finanzas/comisiones" element={<Comisiones />} />
          </Route>

          <Route element={Con('oro.ver')}>
            <Route path="oro" element={<Navigate to="/oro/semanas" replace />} />
            <Route path="oro/periodos" element={<Navigate to="/oro/semanas" replace />} />
            <Route path="oro/semanas" element={<Semanas />} />
            <Route path="oro/ventas" element={<Ventas />} />
          </Route>
          <Route element={Con('oro.gestionar')}>
            <Route path="oro/nueva-venta" element={<NuevaVenta />} />
          </Route>

          <Route element={Con('dividendos.ver')}>
            <Route path="dividendos" element={<Distribuciones />} />
            <Route path="dividendos/:id" element={<Distribucion />} />
          </Route>

          <Route element={Con('compras.ver')}>
            <Route path="compras" element={<Navigate to="/compras/lista" replace />} />
            <Route path="compras/lista" element={<Compras />} />
            <Route path="compras/proveedores" element={<Proveedores />} />
            <Route path="compras/gastos" element={<Gastos />} />
            <Route path="compras/ajam" element={<Ajam />} />
          </Route>
          <Route element={Con('compras.gestionar')}>
            <Route path="compras/nueva" element={<NuevaCompra />} />
          </Route>

          <Route element={Con('inventario.ver')}>
            <Route path="inventario" element={<Navigate to="/inventario/existencias" replace />} />
            <Route path="inventario/existencias" element={<Existencias />} />
            <Route path="inventario/movimientos" element={<Movimientos />} />
          </Route>
          <Route element={Con(['inventario.salida', 'inventario.gestionar'])}>
            <Route path="inventario/salida" element={<RegistrarSalida />} />
          </Route>

          <Route element={Con('combustible.ver')}><Route path="combustible" element={<Combustible />} /></Route>
          <Route element={Con('fallas.ver')}><Route path="fallas" element={<Fallas />} /></Route>
          <Route element={Con('empleados.ver')}><Route path="empleados" element={<Empleados />} /></Route>
          <Route element={Con('reportes.ver')}><Route path="reportes" element={<Reportes />} /></Route>

          <Route path="admin" element={<InicioAdmin />} />
          <Route element={Con('usuarios.ver')}><Route path="admin/usuarios" element={<Usuarios />} /></Route>
          <Route element={Con('configuracion.ver')}><Route path="admin/configuracion" element={<Configuracion />} /></Route>
          <Route element={Con('auditoria.ver')}><Route path="admin/auditoria" element={<Auditoria />} /></Route>

          <Route path="*" element={<NoEncontrada />} />
        </Route>
      </Route>
    </Routes>
  )
}
