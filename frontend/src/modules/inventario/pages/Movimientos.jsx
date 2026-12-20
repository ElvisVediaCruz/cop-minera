import { useState } from 'react'
import { Button, Card, DatePicker, Select, Space, Switch, Table, Tag } from 'antd'

import ModalAnular from '../../../components/ModalAnular'
import Puede from '../../../auth/Puede'
import { Encabezado, SubMenu, estilosAnulado } from '../../../components/Comunes'
import { SelectorProducto } from '../../../components/Selectores'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { aFechaApi, formatearFecha, numero } from '../../../utils/formato'
import { MENU_INVENTARIO } from './Existencias'

const TIPOS = {
  entrada: { etiqueta: 'Entrada', color: 'success' },
  salida: { etiqueta: 'Salida', color: 'error' },
  ajuste: { etiqueta: 'Ajuste', color: 'processing' },
}

export default function Movimientos() {
  const [filtros, setFiltros] = useState({})
  const { data, isFetching } = useApi('/movimientos', filtros)
  const { guardar } = useAcciones()
  const [aAnular, setAAnular] = useState(null)
  const cambiar = (clave, valor) => setFiltros((f) => ({ ...f, [clave]: valor ?? undefined }))

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Inventario" />
      <SubMenu items={MENU_INVENTARIO} />
      <Card>
        <Space wrap style={{ marginBottom: 16 }}>
          <div style={{ width: 280 }}><SelectorProducto value={filtros.producto_id} onChange={(v) => cambiar('producto_id', v)} /></div>
          <Select allowClear placeholder="Tipo" style={{ width: 140 }} onChange={(v) => cambiar('tipo_movimiento', v)}
            options={Object.entries(TIPOS).map(([value, t]) => ({ value, label: t.etiqueta }))} />
          <DatePicker.RangePicker format="DD/MM/YYYY" onChange={(r) => setFiltros((f) => ({ ...f, desde: aFechaApi(r?.[0]) || undefined, hasta: aFechaApi(r?.[1]) || undefined }))} />
          <Space><Switch size="small" onChange={(v) => cambiar('incluir_anulados', v || undefined)} /> Ver anulados</Space>
        </Space>
        <Table rowKey="id" dataSource={data?.datos} loading={isFetching} pagination={{ pageSize: 30 }} scroll={{ x: 1000 }} onRow={estilosAnulado}
          columns={[
            { title: 'Fecha', dataIndex: 'fecha', render: formatearFecha, width: 110 },
            { title: 'Producto', render: (_, m) => m.producto.nombre },
            { title: 'Tipo', dataIndex: 'tipo_movimiento', render: (t) => <Tag color={TIPOS[t].color}>{TIPOS[t].etiqueta}</Tag>, width: 100 },
            { title: 'Cantidad', render: (_, m) => `${m.tipo_movimiento === 'salida' ? '−' : m.tipo_movimiento === 'entrada' ? '+' : ''}${numero(m.cantidad)} ${m.producto.unidad_medida}`, align: 'right', width: 130 },
            { title: 'Motivo o equipo', render: (_, m) => [m.motivo, m.equipo].filter(Boolean).join(' · ') || '—' },
            { title: 'Responsable', dataIndex: 'responsable', render: (r) => r || '—', width: 170 },
            { title: 'Stock después', render: (_, m) => numero(m.stock_resultante), align: 'right', width: 120 },
            { title: '', width: 90, render: (_, m) => !m.anulado && m.tipo_movimiento !== 'entrada' && (
              <Puede permiso="inventario.gestionar"><Button type="link" size="small" danger onClick={() => setAAnular(m)}>Anular</Button></Puede>
            ) },
          ]} />
      </Card>
      <ModalAnular abierto={Boolean(aAnular)} titulo="Anular movimiento"
        descripcion={aAnular && `${TIPOS[aAnular.tipo_movimiento].etiqueta} de ${numero(aAnular.cantidad)} ${aAnular.producto.unidad_medida} · ${aAnular.producto.nombre}`}
        efectos="Se deshace su efecto en el stock."
        onCancelar={() => setAAnular(null)}
        onConfirmar={async (motivo) => {
          await guardar(() => api.post(`/movimientos/${aAnular.id}/anular`, { motivo }), 'Movimiento anulado.')
          setAAnular(null)
        }} />
    </Space>
  )
}
