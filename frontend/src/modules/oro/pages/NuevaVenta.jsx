import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Alert, App, Button, Card, Checkbox, Col, DatePicker, Empty, Form, Input, Row, Space, Typography } from 'antd'
import dayjs from 'dayjs'

import { Encabezado, SubMenu } from '../../../components/Comunes'
import { api, erroresDeCampos, mensajeDeError } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { bs, formatearFecha, gramos, numero } from '../../../utils/formato'
import { MENU_ORO } from './Semanas'

export default function NuevaVenta() {
  const navigate = useNavigate()
  const { message, modal } = App.useApp()
  const { guardar } = useAcciones()
  const { data } = useApi('/semanas', { estado: 'disponible' })
  const [elegidas, setElegidas] = useState([])
  const [precio, setPrecio] = useState('')
  const [total, setTotal] = useState('')
  const [fecha, setFecha] = useState(dayjs())
  const [comprador, setComprador] = useState('')
  const [comprobante, setComprobante] = useState('')
  const [errores, setErrores] = useState({})

  const semanas = data?.datos || []
  const seleccion = semanas.filter((s) => elegidas.includes(s.id))
  const totalGramos = useMemo(() => seleccion.reduce((a, s) => a + Number(s.gramos), 0), [seleccion])
  const pendiente = semanas.reduce((a, s) => a + Number(s.gramos), 0) - totalGramos

  const recalcular = (p, g) => {
    const n = Number(String(p).replace(',', '.'))
    if (n > 0 && g > 0) setTotal((n * g).toFixed(2))
  }
  const alternar = (id) => {
    const nuevas = elegidas.includes(id) ? elegidas.filter((x) => x !== id) : [...elegidas, id]
    setElegidas(nuevas)
    recalcular(precio, semanas.filter((s) => nuevas.includes(s.id)).reduce((a, s) => a + Number(s.gramos), 0))
  }
  const calcularTotal = (p) => {
    setPrecio(p)
    recalcular(p, totalGramos)
  }

  const registrar = () => {
    const faltan = {}
    if (!elegidas.length) faltan.produccion_ids = 'Marque al menos una semana.'
    if (!(Number(String(precio).replace(',', '.')) > 0)) faltan.precio_por_gramo = 'Indique el precio por gramo.'
    if (!(Number(String(total).replace(',', '.')) > 0)) faltan.total_bs = 'Indique el total recibido.'
    if (!comprador.trim() || comprador.trim().length < 2) faltan.comprador = 'Indique el comprador.'
    setErrores(faltan)
    if (Object.keys(faltan).length) return
    modal.confirm({
      title: 'Confirmar venta',
      content: (
        <div>
          <p>{seleccion.map((s) => s.etiqueta).join(', ')}</p>
          <p><strong>{gramos(totalGramos)}</strong> a {bs(String(precio).replace(',', '.'))} por gramo</p>
          <p>Total recibido: <strong>{bs(String(total).replace(',', '.'))}</strong> · {comprador}</p>
        </div>
      ),
      okText: 'Registrar venta',
      cancelText: 'Revisar',
      onOk: async () => {
        try {
          const venta = await guardar(() => api.post('/ventas', {
            produccion_ids: elegidas, precio_por_gramo: String(precio).replace(',', '.'), total_bs: String(total).replace(',', '.'),
            fecha_venta: fecha.format('YYYY-MM-DD'), comprador: comprador.trim(), comprobante: comprobante.trim() || null,
          }), `Venta registrada: ${gramos(totalGramos)}.`)
          if (venta) navigate('/oro/ventas')
        } catch (e) {
          setErrores(erroresDeCampos(e))
          message.error(mensajeDeError(e))
        }
      },
    })
  }

  const campo = (nombre) => ({ validateStatus: errores[nombre] ? 'error' : '', help: errores[nombre] })

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Oro" />
      <SubMenu items={MENU_ORO} />
      <Row gutter={[16, 16]} align="top">
        <Col xs={24} lg={14}>
          <Card title="Semanas disponibles">
            <Typography.Paragraph type="secondary">Marque las semanas que vende. Cada semana cerrada se vende completa, sin esperar a que se forme su periodo, y puede combinarse con otras semanas.</Typography.Paragraph>
            {errores.produccion_ids && <Alert type="error" showIcon message={errores.produccion_ids} style={{ marginBottom: 12 }} />}
            {!semanas.length ? <Empty description="No hay semanas pendientes de venta." /> : (
              <Space direction="vertical" style={{ width: '100%' }}>
                {semanas.map((s) => {
                  const activa = elegidas.includes(s.id)
                  return (
                    <label key={s.id} style={{
                      display: 'flex', alignItems: 'center', gap: 14, padding: '14px 16px', borderRadius: 8, cursor: 'pointer',
                      border: activa ? '2px solid #1677ff' : '1px solid #d9d9d9', background: activa ? '#e6f4ff' : '#fff',
                    }}>
                      <Checkbox checked={activa} onChange={() => alternar(s.id)} />
                      <span style={{ flex: 1 }}>
                        <div style={{ fontWeight: 500 }}>Semana {s.numero}{s.periodo_numero ? ` · Periodo ${s.periodo_numero}` : ''}</div>
                        <Typography.Text type="secondary" style={{ fontSize: 13 }}>{formatearFecha(s.fecha_inicio)} – {formatearFecha(s.fecha_fin)} · {s.socios.length} socio(s)</Typography.Text>
                      </span>
                      <strong>{gramos(s.gramos)}</strong>
                    </label>
                  )
                })}
                <Typography.Text type="secondary">Quedan pendientes de venta: {gramos(pendiente)} en {semanas.length - elegidas.length} semana(s).</Typography.Text>
              </Space>
            )}
          </Card>
        </Col>
        <Col xs={24} lg={10}>
          <Card title="Resumen de la venta">
            <div style={{ background: '#f5f5f5', borderRadius: 8, padding: 16, marginBottom: 16 }}>
              <Typography.Text type="secondary">Total de oro (calculado por el sistema)</Typography.Text>
              <div style={{ fontSize: 28, fontWeight: 600 }}>{gramos(totalGramos)}</div>
              <Typography.Text type="secondary">{elegidas.length ? `${elegidas.length} semana(s)` : 'Ninguna semana marcada'}</Typography.Text>
            </div>
            <Form layout="vertical" component="div">
              <Form.Item label="Precio por gramo (Bs)" {...campo('precio_por_gramo')}>
                <Input inputMode="decimal" value={precio} onChange={(e) => calcularTotal(e.target.value)} prefix="Bs" />
              </Form.Item>
              <Form.Item label="Total recibido (Bs)" {...campo('total_bs')} extra={precio && totalGramos ? `Precio × gramos = ${bs(Number(String(precio).replace(',', '.')) * totalGramos)}` : null}>
                <Input inputMode="decimal" value={total} onChange={(e) => setTotal(e.target.value)} prefix="Bs" />
              </Form.Item>
              <Row gutter={12}>
                <Col span={12}>
                  <Form.Item label="Fecha de venta" {...campo('fecha_venta')}>
                    <DatePicker value={fecha} onChange={setFecha} format="DD/MM/YYYY" allowClear={false} style={{ width: '100%' }}
                      disabledDate={(d) => d.isAfter(dayjs(), 'day')} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item label="N.º de comprobante" {...campo('comprobante')}>
                    <Input value={comprobante} onChange={(e) => setComprobante(e.target.value)} maxLength={50} />
                  </Form.Item>
                </Col>
              </Row>
              <Form.Item label="Comprador" {...campo('comprador')}>
                <Input value={comprador} onChange={(e) => setComprador(e.target.value)} maxLength={150} placeholder="Nombre o empresa" />
              </Form.Item>
            </Form>
            <Button type="primary" block size="large" disabled={!elegidas.length} onClick={registrar}>Registrar venta</Button>
            <Typography.Paragraph type="secondary" style={{ marginTop: 12, marginBottom: 0, fontSize: 13 }}>
              Antes de registrar se muestra un resumen. Si alguien ya vendió una de las semanas, la venta se rechaza completa.
              {totalGramos > 0 && ` (${numero(totalGramos)} g)`}
            </Typography.Paragraph>
          </Card>
        </Col>
      </Row>
    </Space>
  )
}
