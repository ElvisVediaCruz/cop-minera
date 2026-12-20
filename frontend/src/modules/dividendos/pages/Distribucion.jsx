import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Alert, App, Breadcrumb, Button, Card, Col, Form, Input, Modal, Progress, Row, Segmented, Skeleton, Space, Steps, Table, Tag, Typography } from 'antd'
import { DeleteOutlined, PlusOutlined } from '@ant-design/icons'

import ModalAnular from '../../../components/ModalAnular'
import Puede from '../../../auth/Puede'
import { Encabezado } from '../../../components/Comunes'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { useAuth } from '../../../auth/AuthContext'
import { bs, bsEntero, formatearFecha, gramos } from '../../../utils/formato'
import { TablaVentas } from './Distribuciones'

const COBRO = {
  pendiente: { etiqueta: 'Sin cobrar', color: 'warning' },
  cobrado: { etiqueta: 'Cobrado', color: 'success' },
  sin_monto: { etiqueta: 'Sin monto', color: 'default' },
}
const COMBUSTIBLE = 'Reserva de combustible'
const AJAM = 'Aporte AJAM'
const FIJOS = [COMBUSTIBLE, AJAM]
const MONTO = /^\d{1,12}([.,]\d{1,2})?$/
const aNumero = (v) => String(v ?? '').trim().replace(',', '.')

function Linea({ etiqueta, valor, fuerte, tenue }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', padding: '4px 0', fontWeight: fuerte ? 600 : 400, color: tenue ? '#595959' : undefined }}>
      <span>{etiqueta}</span><span>{valor}</span>
    </div>
  )
}

/** Gastos que se descuentan antes de repartir: combustible y AJAM fijos, más una lista libre (tipo + monto). */
function Gastos({ dist }) {
  const { accion } = useAcciones()
  const { message } = App.useApp()
  const { puede } = useAuth()
  const editable = puede('dividendos.gestionar')
  const [combustible, setCombustible] = useState('')
  const [ajam, setAjam] = useState('')
  const [otros, setOtros] = useState([])
  const [tipo, setTipo] = useState('')
  const [monto, setMonto] = useState('')

  useEffect(() => {
    const buscar = (t) => dist.gastos.find((g) => g.tipo === t)?.monto || ''
    setCombustible(buscar(COMBUSTIBLE))
    setAjam(buscar(AJAM))
    setOtros(dist.gastos.filter((g) => !FIJOS.includes(g.tipo)))
  }, [dist.gastos])

  const agregar = () => {
    if (tipo.trim().length < 2) return message.warning('Escriba el tipo de gasto.')
    if (!MONTO.test(aNumero(monto)) || !(Number(aNumero(monto)) > 0)) return message.warning('Escriba un monto válido.')
    setOtros((o) => [...o, { tipo: tipo.trim(), monto: aNumero(monto) }])
    setTipo('')
    setMonto('')
    return undefined
  }

  const guardar = () => {
    for (const v of [combustible, ajam]) {
      if (aNumero(v) && !MONTO.test(aNumero(v))) return message.warning('Revise los montos (máximo 2 decimales).')
    }
    const gastos = [
      { tipo: COMBUSTIBLE, monto: aNumero(combustible) || '0' },
      { tipo: AJAM, monto: aNumero(ajam) || '0' },
      ...otros,
    ]
    return accion(() => api.patch(`/distribuciones/${dist.id}`, { gastos }), 'Gastos guardados y cálculo actualizado.')
  }

  return (
    <Card title="Gastos que se descuentan" style={{ height: '100%' }}>
      <Form layout="vertical" component="div">
        <Row gutter={12}>
          <Col span={12}><Form.Item label="Reserva de combustible"><Input inputMode="decimal" prefix="Bs" value={combustible} onChange={(e) => setCombustible(e.target.value)} disabled={!editable} /></Form.Item></Col>
          <Col span={12}><Form.Item label="Aporte AJAM"><Input inputMode="decimal" prefix="Bs" value={ajam} onChange={(e) => setAjam(e.target.value)} disabled={!editable} /></Form.Item></Col>
        </Row>
        <Typography.Text strong>Otros gastos</Typography.Text>
        {editable && (
          <Row gutter={8} style={{ margin: '8px 0' }} wrap={false}>
            <Col flex="auto"><Input placeholder="Tipo (ej. alimentación, repuestos)" maxLength={80} value={tipo} onChange={(e) => setTipo(e.target.value)} onPressEnter={agregar} /></Col>
            <Col flex="140px"><Input placeholder="Monto" inputMode="decimal" prefix="Bs" value={monto} onChange={(e) => setMonto(e.target.value)} onPressEnter={agregar} /></Col>
            <Col><Button icon={<PlusOutlined />} onClick={agregar}>Agregar</Button></Col>
          </Row>
        )}
        <Table rowKey={(_, i) => i} size="small" pagination={false} dataSource={otros} locale={{ emptyText: 'Sin otros gastos.' }}
          columns={[
            { title: 'Tipo', dataIndex: 'tipo' },
            { title: 'Monto', dataIndex: 'monto', render: bs, align: 'right' },
            ...(editable ? [{ title: '', width: 50, render: (_, __, i) => <Button type="text" danger size="small" icon={<DeleteOutlined />} aria-label="Quitar" onClick={() => setOtros((o) => o.filter((_x, j) => j !== i))} /> }] : []),
          ]} />
      </Form>
      {editable && <Button type="primary" style={{ marginTop: 12 }} onClick={guardar}>Guardar gastos y recalcular</Button>}
    </Card>
  )
}

export default function Distribucion() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { modal } = App.useApp()
  const { data: dist, isLoading } = useApi(`/distribuciones/${id}`)
  const borrador = dist?.estado === 'borrador'
  const [filtroCobro, setFiltroCobro] = useState('')
  const { data: entregas } = useApi(dist?.estado === 'cerrada' ? `/distribuciones/${id}/entregas` : null,
    filtroCobro ? { estado_cobro: filtroCobro } : undefined)
  const { data: pendientes } = useApi(borrador ? '/ventas' : null, { sin_distribuir: true })
  const { accion, guardar } = useAcciones()
  const [agregando, setAgregando] = useState(false)
  const [nuevas, setNuevas] = useState([])
  const [descartando, setDescartando] = useState(false)

  if (isLoading || !dist) return <Card><Skeleton active /></Card>
  if (dist.estado === 'anulada') {
    return <Alert type="warning" showIcon message={`La distribución ${dist.numero} fue descartada.`} description={dist.motivo_anulacion}
      action={<Link to="/dividendos"><Button>Volver</Button></Link>} />
  }

  const idsVentas = dist.ventas.map((v) => v.id)
  const cambiarVentas = (ventas_ids) => accion(() => api.patch(`/distribuciones/${id}`, { ventas_ids }), 'Ventas actualizadas.')

  const cerrar = () => modal.confirm({
    title: 'Cerrar distribución',
    width: 520,
    content: (
      <div>
        <p>Se reparten <strong>{bs(dist.total_distribuido)}</strong> entre {dist.cantidad_socios} socios.</p>
        <p>Se sumarán las comisiones pendientes y se descontarán las multas sin pagar (hasta donde alcance el dividendo). <strong>No se puede deshacer.</strong></p>
      </div>
    ),
    okText: 'Cerrar distribución',
    cancelText: 'Cancelar',
    onOk: () => accion(() => api.post(`/distribuciones/${id}/cerrar`), 'Distribución cerrada.'),
  })

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Breadcrumb items={[{ title: <Link to="/dividendos">Dividendos</Link> }, { title: `Distribución ${dist.numero}` }]} />
      <Encabezado titulo={`Distribución ${dist.numero}`}
        etiqueta={<Tag color={borrador ? 'warning' : 'success'}>{borrador ? 'Borrador' : 'Cerrada'}</Tag>}
        subtitulo={dist.fecha_distribucion ? `Cerrada el ${formatearFecha(dist.fecha_distribucion)}` : 'Elija las ventas, cargue los gastos, revise y cierre.'}
        acciones={borrador && <Puede permiso="dividendos.gestionar"><Button danger onClick={() => setDescartando(true)}>Descartar borrador</Button></Puede>} />
      <Card size="small">
        <Steps current={borrador ? 1 : 3} items={[{ title: 'Elegir ventas' }, { title: 'Gastos y revisión' }, { title: 'Cerrar' }, { title: 'Entregar' }]} />
      </Card>

      <Card title={`Ventas incluidas (${dist.ventas.length})`} extra={borrador && (
        <Puede permiso="dividendos.gestionar">
          <Button icon={<PlusOutlined />} disabled={!pendientes?.datos?.length} onClick={() => { setNuevas([]); setAgregando(true) }}>Agregar ventas</Button>
        </Puede>
      )}>
        <Table rowKey="id" size="small" dataSource={dist.ventas} pagination={false} scroll={{ x: 700 }}
          columns={[
            { title: 'Fecha', dataIndex: 'fecha_venta', render: formatearFecha, width: 110 },
            { title: 'Semanas', dataIndex: 'semanas_texto' },
            { title: 'Comprador', dataIndex: 'comprador' },
            { title: 'Gramos', dataIndex: 'gramos_total', render: gramos, align: 'right' },
            { title: 'Total', dataIndex: 'total_bs', render: bs, align: 'right' },
            ...(borrador ? [{ title: '', width: 90, render: (_, v) => (
              <Puede permiso="dividendos.gestionar">
                <Button type="link" size="small" danger disabled={dist.ventas.length === 1} onClick={() => cambiarVentas(idsVentas.filter((x) => x !== v.id))}>Quitar</Button>
              </Puede>
            ) }] : []),
          ]} />
      </Card>

      <Row gutter={[16, 16]}>
        {borrador && <Col xs={24} lg={12}><Gastos dist={dist} /></Col>}
        <Col xs={24} lg={borrador ? 12 : 24}>
          <Card title="Cálculo" style={{ height: '100%' }}>
            <Linea etiqueta="Total de ventas" valor={bs(dist.total_ventas)} />
            {dist.gastos.map((g, i) => <Linea key={`${g.tipo}-${i}`} etiqueta={`− ${g.tipo}`} valor={bs(g.monto)} tenue />)}
            <div style={{ borderTop: '1px solid #f0f0f0', margin: '6px 0' }} />
            <Linea etiqueta="Saldo a repartir" valor={bs(dist.saldo_disponible)} fuerte />
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', background: '#e6f4ff', borderRadius: 6, padding: 12, margin: '8px 0' }}>
              <strong>Total que reciben los socios</strong>
              <span style={{ fontSize: 22, fontWeight: 700, color: '#0958d9' }}>{bs(dist.total_distribuido)}</span>
            </div>
            <Linea etiqueta="Socios que reciben" valor={dist.cantidad_socios} tenue />
            <Linea etiqueta="Saldo remanente (queda en la cooperativa)" valor={bs(dist.saldo_remanente)} tenue />
            <Typography.Paragraph type="secondary" style={{ fontSize: 13, marginTop: 8, marginBottom: 0 }}>
              El saldo de cada semana se divide en partes iguales entre los socios que trabajaron esa semana. Cada socio recibe Bs enteros; los centavos quedan en la cooperativa.
            </Typography.Paragraph>
          </Card>
        </Col>
      </Row>

      {borrador && dist.problemas.length > 0 && (
        <Alert type="error" showIcon message="Todavía no se puede cerrar" description={<ul style={{ margin: 0, paddingLeft: 18 }}>{dist.problemas.map((p) => <li key={p}>{p}</li>)}</ul>} />
      )}

      {borrador ? (
        <Card title="Vista previa por socio" extra={`${dist.vista_previa.filter((f) => f.multas_pendientes).length} quedan con multas sin cubrir`}>
          <Table rowKey="socio_id" dataSource={dist.vista_previa} pagination={{ pageSize: 50 }} size="middle" scroll={{ x: 800 }}
            onRow={(f) => ({ style: f.multas_pendientes ? { background: '#fff1f0' } : undefined })}
            columns={[
              { title: 'Socio', dataIndex: 'nombre' },
              { title: 'Semanas', dataIndex: 'semanas_trabajadas', align: 'right', width: 90 },
              { title: 'Bruto', dataIndex: 'monto_bruto', render: bsEntero, align: 'right' },
              { title: '+ Comisiones', dataIndex: 'total_comisiones', render: bs, align: 'right' },
              { title: '− Multas', dataIndex: 'total_multas', render: bs, align: 'right' },
              { title: 'Neto', dataIndex: 'monto_neto', render: (v) => <strong>{bs(v)}</strong>, align: 'right' },
              { title: 'Multas que quedan', dataIndex: 'multas_pendientes', render: (v) => (v ? <span style={{ color: '#cf1322', fontWeight: 600 }}>{bs(v)}</span> : '—'), align: 'right' },
            ]} />
          <Puede permiso="dividendos.gestionar">
            <div style={{ display: 'flex', justifyContent: 'flex-end', alignItems: 'center', gap: 12, marginTop: 16, flexWrap: 'wrap' }}>
              <Typography.Text type="secondary">Guarde los gastos antes de cerrar. Cerrar es definitivo: crea las entregas, suma las comisiones y descuenta las multas.</Typography.Text>
              <Button type="primary" size="large" disabled={dist.problemas.length > 0} onClick={cerrar}>Cerrar distribución</Button>
            </div>
          </Puede>
        </Card>
      ) : (
        <Card title="Entregas">
          <Space direction="vertical" style={{ width: '100%' }}>
            <div>
              <Typography.Text strong>{dist.avance.cobradas} de {dist.avance.total - dist.avance.sin_monto} socios cobraron</Typography.Text>
              <Progress percent={Math.round((dist.avance.cobradas / Math.max(1, dist.avance.total - dist.avance.sin_monto)) * 100)} />
            </div>
            <Segmented value={filtroCobro} onChange={setFiltroCobro} options={[
              { value: '', label: 'Todos' }, { value: 'pendiente', label: 'Sin cobrar' }, { value: 'cobrado', label: 'Cobrado' }, { value: 'sin_monto', label: 'Sin monto' }]} />
            <Table rowKey="id" dataSource={entregas?.datos} pagination={{ pageSize: 50 }} scroll={{ x: 900 }}
              columns={[
                { title: 'Socio', dataIndex: 'nombre' },
                { title: 'Semanas', dataIndex: 'semanas_trabajadas', align: 'right', width: 90 },
                { title: 'Bruto', dataIndex: 'monto_bruto', render: bsEntero, align: 'right' },
                { title: '+ Comisiones', dataIndex: 'total_comisiones', render: (v) => (v != null ? bs(v) : '—'), align: 'right' },
                { title: '− Multas', dataIndex: 'total_multas', render: bs, align: 'right' },
                { title: 'Neto', dataIndex: 'monto_neto', render: (v) => <strong>{bs(v)}</strong>, align: 'right' },
                { title: 'Estado', render: (_, e) => <Space size={4}><Tag color={COBRO[e.estado_cobro].color}>{COBRO[e.estado_cobro].etiqueta}</Tag>{e.fecha_entrega && formatearFecha(e.fecha_entrega)}</Space> },
                { title: '', render: (_, e) => e.estado_cobro === 'pendiente' && (
                  <Puede permiso="dividendos.gestionar">
                    <Button size="small" type="primary" onClick={() => accion(() => api.post(`/entregas-dividendos/${e.id}/cobrar`, {}), 'Entrega marcada como cobrada.')}>Marcar cobrado</Button>
                  </Puede>
                ) },
              ]} />
          </Space>
        </Card>
      )}

      <Modal open={agregando} title="Agregar ventas" width={760} onCancel={() => setAgregando(false)} okText="Agregar" cancelText="Cancelar"
        okButtonProps={{ disabled: !nuevas.length }}
        onOk={async () => { await cambiarVentas([...idsVentas, ...nuevas]); setAgregando(false) }}>
        <TablaVentas ventas={pendientes?.datos || []} elegidas={nuevas} onElegir={setNuevas} />
      </Modal>
      <ModalAnular abierto={descartando} titulo="Descartar borrador" descripcion={`Distribución ${dist.numero}`}
        efectos="Las ventas quedan libres para otra distribución."
        onCancelar={() => setDescartando(false)}
        onConfirmar={async (motivo) => {
          await guardar(() => api.post(`/distribuciones/${id}/anular`, { motivo }), 'Borrador descartado.')
          setDescartando(false)
          navigate('/dividendos')
        }} />
    </Space>
  )
}
