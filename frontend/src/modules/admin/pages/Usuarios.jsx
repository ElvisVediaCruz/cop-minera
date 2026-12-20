import { useState } from 'react'
import { Button, Card, Space, Table, Tag } from 'antd'
import { PlusOutlined } from '@ant-design/icons'

import FormModal from '../../../components/FormModal'
import { Encabezado, SubMenu } from '../../../components/Comunes'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { useAuth } from '../../../auth/AuthContext'
import { formatearFechaHora } from '../../../utils/formato'
import { MENU_ADMIN } from '../menu'

const ROLES = [
  { value: 'presidente', label: 'Presidente' },
  { value: 'cajero', label: 'Cajero' },
  { value: 'secretario_actas', label: 'Secretario de actas' },
  { value: 'capataz', label: 'Capataz' },
  { value: 'consejo_vigilancia', label: 'Consejo de vigilancia' },
]

export default function Usuarios() {
  const { usuario: yo, puede } = useAuth()
  const { data, isFetching } = useApi('/usuarios')
  const { accion, guardar } = useAcciones()
  const [creando, setCreando] = useState(false)
  const [editando, setEditando] = useState(null)
  const [restableciendo, setRestableciendo] = useState(null)
  const gestiona = puede('usuarios.gestionar')

  const columnas = [
    { title: 'Persona', render: (_, u) => u.persona?.nombre || '—' },
    { title: 'Usuario', dataIndex: 'nombre_usuario' },
    { title: 'Rol', dataIndex: 'rol_etiqueta' },
    { title: 'Último acceso', dataIndex: 'ultimo_acceso', render: formatearFechaHora },
    {
      title: 'Estado',
      render: (_, u) => (
        <Space size={4} wrap>
          <Tag color={u.estado === 'activo' ? 'success' : 'default'}>{u.estado === 'activo' ? 'Activo' : 'Deshabilitado'}</Tag>
          {u.bloqueado && <Tag color="error">Bloqueado</Tag>}
          {u.debe_cambiar_password && <Tag color="warning">Clave temporal</Tag>}
        </Space>
      ),
    },
    gestiona && {
      title: 'Acciones',
      render: (_, u) => (u.id === yo.id ? <span style={{ color: '#595959' }}>Cuenta propia</span> : (
        <Space size={0} wrap>
          <Button type="link" size="small" onClick={() => setEditando(u)}>Cambiar rol</Button>
          <Button type="link" size="small" onClick={() => setRestableciendo(u)}>Restablecer clave</Button>
          <Button type="link" size="small" danger={u.estado === 'activo'}
            onClick={() => accion(() => api.patch(`/usuarios/${u.id}`, { estado: u.estado === 'activo' ? 'deshabilitado' : 'activo' }),
              u.estado === 'activo' ? 'Cuenta deshabilitada.' : 'Cuenta habilitada.')}>
            {u.estado === 'activo' ? 'Deshabilitar' : 'Habilitar'}
          </Button>
        </Space>
      )),
    },
  ].filter(Boolean)

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Administración"
        acciones={gestiona && <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreando(true)}>Nueva cuenta</Button>} />
      <SubMenu items={MENU_ADMIN} />
      <Card>
        <Table rowKey="id" columns={columnas} dataSource={data?.datos} loading={isFetching} pagination={false} scroll={{ x: 800 }} />
        <p style={{ color: '#595959', fontSize: 13, marginBottom: 0, marginTop: 12 }}>
          Solo el presidente crea cuentas y asigna roles. Siempre debe quedar al menos un presidente activo.
        </p>
      </Card>

      <FormModal
        abierto={creando}
        titulo="Nueva cuenta"
        textoOk="Crear cuenta"
        aviso="La cuenta se vincula a una persona ya registrada (socio o empleado). Deberá cambiar la clave al ingresar."
        campos={[
          { name: 'persona_id', label: 'Persona', tipo: 'persona', excluir: 'tiene_usuario' },
          { name: 'nombre_usuario', label: 'Nombre de usuario', ayuda: 'Minúsculas, números, punto o guion.', min: 3, max: 30 },
          { name: 'rol', label: 'Rol', tipo: 'select', opciones: ROLES },
          { name: 'password_temporal', label: 'Contraseña temporal', tipo: 'password', min: 8 },
        ]}
        onCerrar={() => setCreando(false)}
        onEnviar={async (v) => {
          await guardar(() => api.post('/usuarios', v), 'Cuenta creada.')
          setCreando(false)
        }}
      />
      <FormModal
        abierto={Boolean(editando)}
        titulo={`Cambiar rol de ${editando?.nombre_usuario}`}
        iniciales={{ rol: editando?.rol }}
        campos={[{ name: 'rol', label: 'Rol', tipo: 'select', opciones: ROLES }]}
        onCerrar={() => setEditando(null)}
        onEnviar={async (v) => {
          await guardar(() => api.patch(`/usuarios/${editando.id}`, v), 'Rol actualizado.')
          setEditando(null)
        }}
      />
      <FormModal
        abierto={Boolean(restableciendo)}
        titulo={`Restablecer contraseña de ${restableciendo?.nombre_usuario}`}
        aviso="La persona deberá cambiarla al ingresar. También se desbloquea la cuenta."
        campos={[{ name: 'password_temporal', label: 'Contraseña temporal', tipo: 'password', min: 8 }]}
        onCerrar={() => setRestableciendo(null)}
        onEnviar={async (v) => {
          await guardar(() => api.post(`/usuarios/${restableciendo.id}/restablecer-password`, v), 'Contraseña restablecida.')
          setRestableciendo(null)
        }}
      />
    </Space>
  )
}
