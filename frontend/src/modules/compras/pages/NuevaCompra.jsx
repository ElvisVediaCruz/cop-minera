import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Alert, App, Button, Card, Col, DatePicker, Form, Input, Row, Select, Space, Table, Typography } from 'antd'
import { DeleteOutlined, PlusOutlined } from '@ant-design/icons'
import dayjs from 'dayjs'

import { SelectorProducto } from '../../../components/Selectores'
import { Encabezado, METODOS_PAGO, SubMenu } from '../../../components/Comunes'
import { api, erroresDeCampos, mensajeDeError } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { bs } from '../../../utils/formato'
import { MENU_COMPRAS, TIPOS_COMPRA } from './Compras'

let siguienteClave = 1
const lineaVacia = () => ({ clave: siguienteClave++, producto_id: null, cantidad: '', precio_unitario: '' })
const n = (v) => Number(String(v || '').replace(',', '.')) || 0

export default function NuevaCompra() {
  const navigate = useNavigate()
  const { message } = App.useApp()
  const { guardar } = useAcciones()
  const { data: proveedores } = useApi('/proveedores', { estado: 'activo' })
  const [cabecera, setCabecera] = useState({ proveedor_id: null, fecha_compra: dayjs(), numero_comprobante: '', tipo_compra: 'materiales', metodo_pago: 'efectivo', observaciones: '' })
  const [lineas, setLineas] = useState([lineaVacia()])
  const [errores, setErrores] = useState({})
  const [enviando, setEnviando] = useState(false)

  const total = lineas.reduce((a, l) => a + n(l.cantidad) * n(l.precio_unitario), 0)
  const cambiarLinea = (clave, campo, valor) => setLineas((ls) => ls.map((l) => (l.clave === clave ? { ...l, [campo]: valor } : l)))
  const set = (campo) => (valor) => setCabecera((c) => ({ ...c, [campo]: valor?.target ? valor.target.value : valor }))

  const enviar = async () => {
    const faltan = {}
    if (!cabecera.proveedor_id) faltan.proveedor_id = 'Elija el proveedor.'
    lineas.forEach((l, i) => {
      if (!l.producto_id) faltan[`lineas.${i}.producto_id`] = 'Elija el producto.'
      if (!(n(l.cantidad) > 0)) faltan[`lineas.${i}.cantidad`] = 'Cantidad inválida.'
      if (!(n(l.precio_unitario) > 0)) faltan[`lineas.${i}.precio_unitario`] = 'Precio inválido.'
    })
    setErrores(faltan)
    if (Object.keys(faltan).length) return
    setEnviando(true)
    try {
      await guardar(() => api.post('/compras', {
        ...cabecera,
        fecha_compra: cabecera.fecha_compra.format('YYYY-MM-DD'),
        numero_comprobante: cabecera.numero_comprobante || null,
        observaciones: cabecera.observaciones || null,
        lineas: lineas.map((l) => ({ producto_id: l.producto_id, cantidad: String(l.cantidad).replace(',', '.'), precio_unitario: String(l.precio_unitario).replace(',', '.') })),
      }), `Compra registrada por ${bs(total)}.`)
      navigate('/compras/lista')
    } catch (e) {
      const detalles = erroresDeCampos(e)
      setErrores(detalles)
      if (!Object.keys(detalles).length) message.error(mensajeDeError(e))
    } finally {
      setEnviando(false)
    }
  }

  const err = (k) => ({ validateStatus: errores[k] ? 'error' : '', help: errores[k] })

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Registrar compra" />
      <SubMenu items={MENU_COMPRAS} />
      <Card>
        <Form layout="vertical" component="div">
          <Row gutter={16}>
            <Col xs={24} md={8}>
              <Form.Item label="Proveedor" {...err('proveedor_id')}>
                <Select showSearch optionFilterProp="label" value={cabecera.proveedor_id} onChange={set('proveedor_id')} placeholder="Elija el proveedor"
                  options={(proveedores?.datos || []).map((p) => ({ value: p.id, label: p.nombre_razon_social }))} />
              </Form.Item>
            </Col>
            <Col xs={12} md={4}><Form.Item label="Fecha" {...err('fecha_compra')}><DatePicker value={cabecera.fecha_compra} onChange={set('fecha_compra')} format="DD/MM/YYYY" allowClear={false} style={{ width: '100%' }} disabledDate={(d) => d.isAfter(dayjs(), 'day')} /></Form.Item></Col>
            <Col xs={12} md={4}><Form.Item label="N.º de factura o recibo"><Input value={cabecera.numero_comprobante} onChange={set('numero_comprobante')} maxLength={50} /></Form.Item></Col>
            <Col xs={12} md={4}><Form.Item label="Tipo de compra"><Select value={cabecera.tipo_compra} onChange={set('tipo_compra')} options={TIPOS_COMPRA} /></Form.Item></Col>
            <Col xs={12} md={4}><Form.Item label="Pago"><Select value={cabecera.metodo_pago} onChange={set('metodo_pago')} options={METODOS_PAGO} /></Form.Item></Col>
          </Row>
        </Form>
      </Card>
      <Card title="Productos comprados">
        <Table rowKey="clave" dataSource={lineas} pagination={false} scroll={{ x: 820 }} columns={[
          { title: 'Producto del inventario', render: (_, l, i) => (
            <Form.Item style={{ margin: 0 }} {...err(`lineas.${i}.producto_id`)}>
              <SelectorProducto value={l.producto_id} onChange={(v) => cambiarLinea(l.clave, 'producto_id', v)} />
            </Form.Item>
          ) },
          { title: 'Cantidad', width: 140, render: (_, l, i) => (
            <Form.Item style={{ margin: 0 }} {...err(`lineas.${i}.cantidad`)}>
              <Input inputMode="decimal" value={l.cantidad} onChange={(e) => cambiarLinea(l.clave, 'cantidad', e.target.value)} />
            </Form.Item>
          ) },
          { title: 'Precio unitario (Bs)', width: 170, render: (_, l, i) => (
            <Form.Item style={{ margin: 0 }} {...err(`lineas.${i}.precio_unitario`)}>
              <Input inputMode="decimal" value={l.precio_unitario} onChange={(e) => cambiarLinea(l.clave, 'precio_unitario', e.target.value)} />
            </Form.Item>
          ) },
          { title: 'Subtotal', width: 130, align: 'right', render: (_, l) => bs(n(l.cantidad) * n(l.precio_unitario)) },
          { title: '', width: 60, render: (_, l) => (
            <Button type="text" danger icon={<DeleteOutlined />} aria-label="Quitar" disabled={lineas.length === 1}
              onClick={() => setLineas((ls) => ls.filter((x) => x.clave !== l.clave))} />
          ) },
        ]} />
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 16, flexWrap: 'wrap', gap: 12 }}>
          <Button type="dashed" icon={<PlusOutlined />} onClick={() => setLineas((ls) => [...ls, lineaVacia()])}>Agregar producto</Button>
          <Typography.Text style={{ fontSize: 20 }}>Total: <strong>{bs(total)}</strong></Typography.Text>
        </div>
        <Form layout="vertical" component="div" style={{ marginTop: 16 }}>
          <Form.Item label="Observaciones (opcional)"><Input.TextArea rows={2} maxLength={300} value={cabecera.observaciones} onChange={set('observaciones')} /></Form.Item>
        </Form>
      </Card>
      <Alert type="info" showIcon message={`Al guardar, los productos entran al inventario y se registra un gasto de ${bs(total)}. Todo ocurre en una sola operación.`} />
      <div style={{ textAlign: 'right' }}>
        <Space>
          <Button onClick={() => navigate('/compras/lista')}>Cancelar</Button>
          <Button type="primary" size="large" loading={enviando} onClick={enviar}>Guardar compra</Button>
        </Space>
      </div>
    </Space>
  )
}
