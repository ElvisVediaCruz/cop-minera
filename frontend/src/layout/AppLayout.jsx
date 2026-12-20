import { Avatar, Dropdown, Layout, Menu, Space, Typography } from 'antd'
import { DownOutlined, KeyOutlined, LogoutOutlined } from '@ant-design/icons'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/AuthContext'
import { seccionActiva, seccionesVisibles } from './menu'

const { Sider, Header, Content } = Layout

function Marca() {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '20px 20px 16px' }}>
      <div
        style={{
          width: 32, height: 32, borderRadius: 8, background: '#1677ff', color: '#fff',
          display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700,
        }}
      >
        A
      </div>
      <div style={{ lineHeight: 1.3 }}>
        <div style={{ color: '#fff', fontWeight: 600, fontSize: 14 }}>El Azulejo R.L.</div>
        <div style={{ color: '#a6b0bb', fontSize: 12 }}>Cooperativa minera</div>
      </div>
    </div>
  )
}

export default function AppLayout() {
  const { usuario, puede, logout } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()

  const items = seccionesVisibles(puede).map((s) => ({ key: s.clave, icon: s.icono, label: s.etiqueta, ruta: s.ruta }))
  const activa = seccionActiva(pathname)

  const menuUsuario = {
    items: [
      { key: 'perfil', icon: <KeyOutlined />, label: 'Cambiar contraseña' },
      { type: 'divider' },
      { key: 'salir', icon: <LogoutOutlined />, label: 'Cerrar sesión', danger: true },
    ],
    onClick: async ({ key }) => {
      if (key === 'perfil') navigate('/perfil')
      if (key === 'salir') {
        await logout()
        navigate('/login', { replace: true })
      }
    },
  }

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider width={220} style={{ background: '#001529' }}>
        <Marca />
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={activa ? [activa] : []}
          items={items.map(({ ruta, ...item }) => item)}
          onClick={({ key }) => navigate(items.find((i) => i.key === key).ruta)}
        />
      </Sider>
      <Layout>
        <Header
          style={{
            background: '#fff', padding: '0 24px', display: 'flex', alignItems: 'center',
            justifyContent: 'flex-end', borderBottom: '1px solid #f0f0f0',
          }}
        >
          <Dropdown menu={menuUsuario} trigger={['click']}>
            <a onClick={(e) => e.preventDefault()} style={{ color: 'inherit' }}>
              <Space>
                <Avatar style={{ background: '#e6f4ff', color: '#0958d9' }}>
                  {usuario.nombre.charAt(0).toUpperCase()}
                </Avatar>
                <span style={{ lineHeight: 1.2, display: 'inline-flex', flexDirection: 'column' }}>
                  <Typography.Text strong>{usuario.nombre}</Typography.Text>
                  <Typography.Text type="secondary" style={{ fontSize: 12 }}>{usuario.rol_etiqueta}</Typography.Text>
                </span>
                <DownOutlined style={{ fontSize: 10 }} />
              </Space>
            </a>
          </Dropdown>
        </Header>
        <Content style={{ padding: 24 }}>
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  )
}
