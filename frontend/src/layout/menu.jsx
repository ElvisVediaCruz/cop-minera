import {
  CalendarOutlined,
  FilePdfOutlined,
  FireOutlined,
  GoldOutlined,
  HomeOutlined,
  IdcardOutlined,
  InboxOutlined,
  PieChartOutlined,
  SettingOutlined,
  ShoppingCartOutlined,
  TeamOutlined,
  ToolOutlined,
  WalletOutlined,
} from '@ant-design/icons'

/**
 * Secciones del menú lateral. Cada una se muestra solo si el usuario tiene su permiso.
 * `ruta` es a dónde lleva el clic; `prefijo` marca la sección como activa.
 */
export const SECCIONES = [
  { clave: 'inicio', etiqueta: 'Inicio', ruta: '/', prefijo: '/', icono: <HomeOutlined /> },
  { clave: 'asistencia', etiqueta: 'Asistencia', ruta: '/asistencia', permiso: 'asistencia.ver', icono: <CalendarOutlined /> },
  { clave: 'socios', etiqueta: 'Socios', ruta: '/socios', permiso: 'socios.ver', icono: <TeamOutlined /> },
  { clave: 'finanzas', etiqueta: 'Finanzas de socios', ruta: '/finanzas/multas', prefijo: '/finanzas', permiso: 'finanzas.ver', icono: <WalletOutlined /> },
  { clave: 'oro', etiqueta: 'Oro', ruta: '/oro/semanas', prefijo: '/oro', permiso: 'oro.ver', icono: <GoldOutlined /> },
  { clave: 'dividendos', etiqueta: 'Dividendos', ruta: '/dividendos', permiso: 'dividendos.ver', icono: <PieChartOutlined /> },
  { clave: 'compras', etiqueta: 'Compras y gastos', ruta: '/compras/lista', prefijo: '/compras', permiso: 'compras.ver', icono: <ShoppingCartOutlined /> },
  { clave: 'inventario', etiqueta: 'Inventario', ruta: '/inventario/existencias', prefijo: '/inventario', permiso: 'inventario.ver', icono: <InboxOutlined /> },
  { clave: 'combustible', etiqueta: 'Combustible', ruta: '/combustible', permiso: 'combustible.ver', icono: <FireOutlined /> },
  { clave: 'fallas', etiqueta: 'Fallas', ruta: '/fallas', permiso: 'fallas.ver', icono: <ToolOutlined /> },
  { clave: 'empleados', etiqueta: 'Empleados', ruta: '/empleados', permiso: 'empleados.ver', icono: <IdcardOutlined /> },
  { clave: 'reportes', etiqueta: 'Reportes', ruta: '/reportes', permiso: 'reportes.ver', icono: <FilePdfOutlined /> },
  {
    clave: 'admin',
    etiqueta: 'Administración',
    ruta: '/admin',
    permiso: ['usuarios.ver', 'configuracion.ver', 'auditoria.ver'],
    icono: <SettingOutlined />,
  },
]

export function tienePermiso(puede, permiso) {
  if (!permiso) return true
  return Array.isArray(permiso) ? permiso.some(puede) : puede(permiso)
}

export function seccionesVisibles(puede) {
  return SECCIONES.filter((s) => tienePermiso(puede, s.permiso))
}

export function seccionActiva(pathname) {
  if (pathname === '/') return 'inicio'
  const encontrada = SECCIONES.find((s) => s.clave !== 'inicio' && pathname.startsWith(s.prefijo || s.ruta))
  return encontrada?.clave ?? null
}
