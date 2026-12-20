import { useState } from 'react'
import { Button, Card, Input, Select, Space, Table, Tag } from 'antd'
import { PlusOutlined } from '@ant-design/icons'

import FormModal from '../../../components/FormModal'
import Puede from '../../../auth/Puede'
import { Encabezado, SubMenu } from '../../../components/Comunes'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { MENU_COMPRAS } from './Compras'

const TIPOS = [
  { value: 'materiales', label: 'Materiales' },
  { value: 'combustible', label: 'Combustible' },
  { value: 'repuestos', label: 'Repuestos' },
  { value: 'servicios', label: 'Servicios' },
  { value: 'otro', label: 'Otro' },
]

const CAMPOS = [
  { name: 'nombre_razon_social', label: 'Nombre o razón social', min: 2, max: 150 },
  { name: 'nit_ci', label: 'NIT / CI', opcional: true, max: 20, ancho: 12 },
  { name: 'telefono', label: 'Teléfono', opcional: true, max: 20, ancho: 12 },
  { name: 'direccion', label: 'Dirección', opcional: true, max: 200 },
  { name: 'tipo_proveedor', label: 'Tipo', tipo: 'select', opciones: TIPOS, ancho: 12 },
  { name: 'estado', label: 'Estado', tipo: 'select', opciones: [{ value: 'activo', label: 'Activo' }, { value: 'inactivo', label: 'Inactivo' }], ancho: 12 },
]

export default function Proveedores() {
  const [filtros, setFiltros] = useState({})
  const { data, isFetching } = useApi('/proveedores', filtros)
  const { guardar } = useAcciones()
  const [editando, setEditando] = useState(null)

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Compras y gastos" acciones={
        <Puede permiso="compras.gestionar"><Button type="primary" icon={<PlusOutlined />} onClick={() => setEditando({})}>Nuevo proveedor</Button></Puede>
      } />
      <SubMenu items={MENU_COMPRAS} />
      <Card>
        <Space wrap style={{ marginBottom: 16 }}>
          <Input.Search allowClear placeholder="Nombre o NIT" style={{ width: 240 }} onSearch={(v) => setFiltros((f) => ({ ...f, buscar: v || undefined }))} />
          <Select allowClear placeholder="Tipo" style={{ width: 160 }} options={TIPOS} onChange={(v) => setFiltros((f) => ({ ...f, tipo_proveedor: v }))} />
        </Space>
        <Table rowKey="id" dataSource={data?.datos} loading={isFetching} pagination={{ pageSize: 20 }} scroll={{ x: 700 }} columns={[
          { title: 'Nombre o razón social', dataIndex: 'nombre_razon_social' },
          { title: 'NIT / CI', dataIndex: 'nit_ci', render: (v) => v || '—' },
          { title: 'Tipo', dataIndex: 'tipo_proveedor', render: (t) => TIPOS.find((x) => x.value === t)?.label },
          { title: 'Teléfono', dataIndex: 'telefono', render: (v) => v || '—' },
          { title: 'Estado', dataIndex: 'estado', render: (e) => <Tag color={e === 'activo' ? 'success' : 'default'}>{e === 'activo' ? 'Activo' : 'Inactivo'}</Tag> },
          { title: '', render: (_, p) => <Puede permiso="compras.gestionar"><Button type="link" size="small" onClick={() => setEditando(p)}>Editar</Button></Puede> },
        ]} />
      </Card>
      <FormModal abierto={Boolean(editando)} titulo={editando?.id ? 'Editar proveedor' : 'Nuevo proveedor'}
        iniciales={editando?.id ? { ...editando, nit_ci: editando.nit_ci || '', telefono: editando.telefono || '', direccion: editando.direccion || '' } : { estado: 'activo', tipo_proveedor: 'materiales' }}
        campos={CAMPOS}
        onCerrar={() => setEditando(null)}
        onEnviar={async (v) => {
          const datos = Object.fromEntries(CAMPOS.map((c) => [c.name, v[c.name]]))
          await guardar(() => (editando.id ? api.patch(`/proveedores/${editando.id}`, datos) : api.post('/proveedores', datos)), 'Proveedor guardado.')
          setEditando(null)
        }} />
    </Space>
  )
}
