import { useState } from 'react'
import { Card, DatePicker, Select, Space, Table, Tag, Typography } from 'antd'

import { Encabezado, SubMenu } from '../../../components/Comunes'
import { useApi } from '../../../api/hooks'
import { aFechaApi, formatearFechaHora } from '../../../utils/formato'
import { MENU_ADMIN } from '../menu'

const ACCIONES = {
  crear: { etiqueta: 'Crear', color: 'success' },
  modificar: { etiqueta: 'Modificar', color: 'processing' },
  anular: { etiqueta: 'Anular', color: 'error' },
  cerrar: { etiqueta: 'Cerrar', color: 'purple' },
  reabrir: { etiqueta: 'Reabrir', color: 'warning' },
  iniciar_sesion: { etiqueta: 'Inicio de sesión', color: 'default' },
  cambiar_rol: { etiqueta: 'Cambio de rol', color: 'magenta' },
}

const MODULOS = ['auth', 'usuarios', 'socios', 'finanzas', 'asistencia', 'compras', 'gastos', 'inventario', 'oro',
  'dividendos', 'empleados', 'fallas', 'configuracion']

function resumir(valor) {
  if (!valor) return null
  return Object.entries(valor).map(([k, v]) => `${k}: ${typeof v === 'object' && v !== null ? JSON.stringify(v) : v}`).join(' · ')
}

export default function Auditoria() {
  const [filtros, setFiltros] = useState({ pagina: 1, por_pagina: 20 })
  const { data, isFetching } = useApi('/auditoria', filtros)
  const cambiar = (clave, valor) => setFiltros((f) => ({ ...f, [clave]: valor || undefined, pagina: 1 }))

  const columnas = [
    { title: 'Fecha y hora', dataIndex: 'fecha_hora', render: formatearFechaHora, width: 150 },
    { title: 'Usuario', render: (_, r) => <span>{r.usuario}<br /><Typography.Text type="secondary" style={{ fontSize: 12 }}>{r.rol_etiqueta}</Typography.Text></span>, width: 180 },
    { title: 'Acción', dataIndex: 'accion', render: (a) => <Tag color={ACCIONES[a]?.color}>{ACCIONES[a]?.etiqueta || a}</Tag>, width: 130 },
    { title: 'Registro', render: (_, r) => `${r.modulo} · ${r.coleccion}`, width: 180 },
    {
      title: 'Cambio',
      render: (_, r) => {
        const antes = resumir(r.valor_anterior)
        const despues = resumir(r.valor_nuevo)
        return <span style={{ fontSize: 13 }}>{antes && <><s style={{ color: '#737373' }}>{antes}</s><br /></>}{despues}</span>
      },
    },
    { title: 'Motivo', dataIndex: 'motivo', render: (m) => m || '—', width: 200 },
  ]

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Administración" />
      <SubMenu items={MENU_ADMIN} />
      <Card>
        <Space wrap style={{ marginBottom: 16 }}>
          <Select allowClear placeholder="Acción" style={{ width: 180 }} onChange={(v) => cambiar('accion', v)}
            options={Object.entries(ACCIONES).map(([value, a]) => ({ value, label: a.etiqueta }))} />
          <Select allowClear placeholder="Módulo" style={{ width: 180 }} onChange={(v) => cambiar('modulo', v)}
            options={MODULOS.map((m) => ({ value: m, label: m }))} />
          <DatePicker.RangePicker format="DD/MM/YYYY" onChange={(r) => {
            setFiltros((f) => ({ ...f, desde: aFechaApi(r?.[0]) || undefined, hasta: aFechaApi(r?.[1]) || undefined, pagina: 1 }))
          }} />
        </Space>
        <Table rowKey="id" columns={columnas} dataSource={data?.datos} loading={isFetching} scroll={{ x: 1000 }}
          pagination={{ current: filtros.pagina, pageSize: filtros.por_pagina, total: data?.total, showSizeChanger: false,
            onChange: (pagina) => setFiltros((f) => ({ ...f, pagina })) }} />
        <p style={{ color: '#595959', fontSize: 13, margin: 0 }}>El historial no se puede modificar ni borrar.</p>
      </Card>
    </Space>
  )
}
