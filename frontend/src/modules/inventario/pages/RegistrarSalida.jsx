import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Card, Col, Empty, Input, Row, Space, Typography } from 'antd'
import dayjs from 'dayjs'

import FormModal from '../../../components/FormModal'
import { Encabezado, SubMenu } from '../../../components/Comunes'
import { SelectorPersona } from '../../../components/Selectores'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { numero } from '../../../utils/formato'
import { EtiquetaAgotamiento, MENU_INVENTARIO } from './Existencias'

/** Salida de materiales, herramientas e insumos (el combustible tiene su pantalla). */
export default function RegistrarSalida() {
  const navigate = useNavigate()
  const [buscar, setBuscar] = useState('')
  const { data } = useApi('/productos', { buscar: buscar || undefined })
  const { guardar } = useAcciones()
  const [producto, setProducto] = useState(null)
  const productos = (data?.datos || []).filter((p) => p.categoria !== 'combustible')

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Inventario" />
      <SubMenu items={MENU_INVENTARIO} />
      <Card title="1. Elija el material">
        <Input.Search allowClear placeholder="Buscar por código o nombre" style={{ maxWidth: 360, marginBottom: 16 }} onSearch={setBuscar} />
        {!productos.length ? <Empty description="No hay productos." /> : (
          <Row gutter={[12, 12]}>
            {productos.map((p) => (
              <Col xs={24} sm={12} lg={8} key={p.id}>
                <Card size="small" hoverable onClick={() => setProducto(p)} style={{ height: '100%' }}>
                  <Typography.Text strong>{p.nombre}</Typography.Text>
                  <div style={{ fontSize: 20, fontWeight: 600, margin: '4px 0' }}>{numero(p.stock_actual)} {p.unidad_medida}</div>
                  <Space size={6}><Typography.Text type="secondary" style={{ fontSize: 13 }}>{p.codigo} · se agota en</Typography.Text><EtiquetaAgotamiento estimacion={p.estimacion} /></Space>
                </Card>
              </Col>
            ))}
          </Row>
        )}
      </Card>
      <FormModal abierto={Boolean(producto)} lateral titulo={`2. Salida de ${producto?.nombre}`} textoOk="Registrar salida"
        aviso={producto && `Disponible: ${numero(producto.stock_actual)} ${producto.unidad_medida}. No se puede sacar más de lo disponible.`}
        iniciales={{ fecha: dayjs() }}
        campos={[
          { name: 'cantidad', label: `Cantidad (${producto?.unidad_medida || ''})`, tipo: 'cantidad', unidad: producto?.unidad_medida },
          { name: 'motivo', label: 'Motivo', min: 3, max: 200, placeholder: 'Ej.: frente de trabajo norte' },
          { name: 'responsable_id', label: 'Responsable que lo recibe', opcional: true, render: (f) => <SelectorPersona {...f} /> },
          { name: 'fecha', label: 'Fecha', tipo: 'fecha', noFutura: true },
        ]}
        onCerrar={() => setProducto(null)}
        onEnviar={async (v) => {
          await guardar(() => api.post('/movimientos/salidas', { ...v, producto_id: producto.id, responsable_id: v.responsable_id || null }), 'Salida registrada.')
          setProducto(null)
          navigate('/inventario/movimientos')
        }} />
    </Space>
  )
}
