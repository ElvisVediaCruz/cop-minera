import { useState } from 'react'
import { Button, Card, Col, DatePicker, Empty, Row, Space, Table, Typography } from 'antd'
import dayjs from 'dayjs'

import FormModal from '../../../components/FormModal'
import Puede from '../../../auth/Puede'
import { BotonPDF, Dato, Encabezado } from '../../../components/Comunes'
import { SelectorPersona } from '../../../components/Selectores'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { useAuth } from '../../../auth/AuthContext'
import { aFechaApi, bs, litros } from '../../../utils/formato'
import { EtiquetaAgotamiento } from './Existencias'

export default function Combustible() {
  const { puede } = useAuth()
  const [rango, setRango] = useState([dayjs().startOf('month'), dayjs()])
  const params = { desde: aFechaApi(rango[0]), hasta: aFechaApi(rango[1]) }
  const { data } = useApi('/combustible/resumen', params)
  const { data: movimientos } = useApi('/movimientos', { categoria: 'combustible', ...params })
  const { guardar } = useAcciones()
  const [saliendo, setSaliendo] = useState(false)
  const productos = data?.productos || []

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Combustible" acciones={<>
        <BotonPDF tipo="combustible" desde={params.desde} hasta={params.hasta} />
        {(puede('combustible.salida') || puede('combustible.gestionar')) && (
          <Button type="primary" disabled={!productos.length} onClick={() => setSaliendo(true)}>Registrar salida de combustible</Button>
        )}
      </>} />
      <DatePicker.RangePicker format="DD/MM/YYYY" value={rango} allowClear={false} onChange={(r) => setRango(r)} />
      {!productos.length ? (
        <Card><Empty description="No hay productos de categoría combustible. Créelos en Inventario." /></Card>
      ) : (
        <>
          <Row gutter={[16, 16]}>
            {productos.map((p) => (
              <Col xs={24} md={8} key={p.id}>
                <Dato titulo={`${p.nombre} disponible`} valor={litros(p.stock_actual)} pie={<>Se agota en <EtiquetaAgotamiento estimacion={p.estimacion} /></>} />
              </Col>
            ))}
            <Col xs={12} md={4}><Dato titulo="Comprado" valor={litros(data.litros_comprados)} /></Col>
            <Col xs={12} md={4}><Dato titulo="Consumido" valor={litros(data.litros_consumidos)} /></Col>
            {data.gasto_bs !== null && <Col xs={24} md={8}><Dato titulo="Gasto en combustible" valor={bs(data.gasto_bs)} /></Col>}
          </Row>
          <Row gutter={[16, 16]}>
            <Col xs={24} lg={10}>
              <Card title="Consumo por equipo">
                <Table rowKey="equipo" size="small" pagination={false} dataSource={data.por_equipo} columns={[
                  { title: 'Equipo', dataIndex: 'equipo' },
                  { title: 'Litros', dataIndex: 'litros', render: litros, align: 'right' },
                  { title: 'Salidas', dataIndex: 'salidas', align: 'right' },
                ]} />
              </Card>
            </Col>
            <Col xs={24} lg={14}>
              <Card title="Movimientos">
                <Table rowKey="id" size="small" pagination={{ pageSize: 10 }} dataSource={movimientos?.datos} columns={[
                  { title: 'Fecha', dataIndex: 'fecha', render: (f) => dayjs(f).format('DD/MM') },
                  { title: 'Tipo', dataIndex: 'tipo_movimiento' },
                  { title: 'Detalle', render: (_, m) => [m.equipo, m.motivo].filter(Boolean).join(' · ') },
                  { title: 'Litros', render: (_, m) => `${m.tipo_movimiento === 'salida' ? '−' : '+'}${litros(m.cantidad)}`, align: 'right' },
                ]} />
              </Card>
            </Col>
          </Row>
          <Typography.Text type="secondary" style={{ fontSize: 13 }}>
            La salida es consumo: descuenta litros del inventario, pero no crea ningún gasto (el gasto se registró con la compra).
          </Typography.Text>
        </>
      )}
      <Puede permiso="combustible.ver">
        <FormModal abierto={saliendo} lateral titulo="Salida de combustible" textoOk="Registrar salida"
          iniciales={{ producto_id: productos[0]?.id, fecha: dayjs() }}
          campos={[
            productos.length > 1 && { name: 'producto_id', label: 'Combustible', tipo: 'select', opciones: productos.map((p) => ({ value: p.id, label: `${p.nombre} (${litros(p.stock_actual)})` })) },
            { name: 'cantidad', label: 'Litros', tipo: 'cantidad', unidad: 'L', ayuda: productos.length === 1 ? `Disponible: ${litros(productos[0].stock_actual)}` : null },
            { name: 'equipo', label: 'Maquinaria o equipo', max: 100, placeholder: 'Ej.: Retroexcavadora' },
            { name: 'responsable_id', label: 'Responsable', opcional: true, render: (f) => <SelectorPersona {...f} /> },
            { name: 'motivo', label: 'Motivo', min: 3, max: 200, placeholder: 'Ej.: carguío de mineral' },
            { name: 'fecha', label: 'Fecha', tipo: 'fecha', noFutura: true },
          ]}
          onCerrar={() => setSaliendo(false)}
          onEnviar={async (v) => {
            await guardar(() => api.post('/movimientos/salidas', { ...v, producto_id: v.producto_id || productos[0].id, responsable_id: v.responsable_id || null }), 'Salida de combustible registrada.')
            setSaliendo(false)
          }} />
      </Puede>
    </Space>
  )
}
