import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Button, Card, Col, Empty, Row, Select, Space, Table, Tag, Typography } from 'antd'

import CerrarSemanaModal from '../components/CerrarSemanaModal'
import FormModal from '../../../components/FormModal'
import ModalAnular from '../../../components/ModalAnular'
import Puede from '../../../auth/Puede'
import { BotonPDF, Dato, Encabezado, SubMenu } from '../../../components/Comunes'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { bs, formatearFecha, gramos } from '../../../utils/formato'

export const MENU_ORO = [
  { ruta: '/oro/semanas', etiqueta: 'Semanas y producción' },
  { ruta: '/oro/ventas', etiqueta: 'Ventas' },
  { ruta: '/oro/nueva-venta', etiqueta: 'Nueva venta', permiso: 'oro.gestionar' },
]

const ESTADOS = {
  abierta: { texto: 'En curso', color: 'gold' },
  disponible: { texto: 'Disponible', color: 'processing' },
  vendida: { texto: 'Vendida', color: 'default' },
}

export default function Semanas() {
  const [periodoId, setPeriodoId] = useState('')
  const { data: semanas, isFetching } = useApi('/semanas', periodoId ? { periodo_id: periodoId } : undefined)
  const { data: periodos } = useApi('/periodos')
  const { data: resumen } = useApi('/oro/resumen')
  const { guardar } = useAcciones()
  const [abriendo, setAbriendo] = useState(false)
  const [cerrando, setCerrando] = useState(null)
  const [aAnular, setAAnular] = useState(null)

  const abierta = resumen?.semana_abierta
  const lista = semanas?.datos || []
  // Solo la última semana (sin periodo y sin vender) se puede anular.
  const ultimaId = !periodoId && lista[0] && !lista[0].periodo_numero && lista[0].estado !== 'vendida' ? lista[0].id : null

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Oro" acciones={<>
        <BotonPDF tipo="produccion" desde="2020-01-01" />
        <Puede permiso="oro.produccion">
          {!abierta && <Button type="primary" onClick={() => setAbriendo(true)}>Abrir semana</Button>}
        </Puede>
        <Puede permiso="oro.gestionar">
          <Link to="/oro/nueva-venta"><Button>Vender semanas</Button></Link>
        </Puede>
      </>} />
      <SubMenu items={MENU_ORO} />

      {abierta ? (
        <Card style={{ borderColor: '#ffd666', background: '#fffbe6' }}>
          <Space style={{ width: '100%', justifyContent: 'space-between' }} wrap>
            <div>
              <Typography.Text strong style={{ fontSize: 16 }}>Semana {abierta.numero} en curso</Typography.Text>
              <div><Typography.Text type="secondary">Desde el {formatearFecha(abierta.fecha_inicio)}. El cajero la cierra cuando recibe el oro.</Typography.Text></div>
            </div>
            <Puede permiso="oro.produccion">
              <Button type="primary" onClick={() => setCerrando(abierta)}>Cerrar semana</Button>
            </Puede>
          </Space>
        </Card>
      ) : (
        <Card size="small"><Typography.Text type="secondary">No hay ninguna semana en curso.</Typography.Text></Card>
      )}

      {resumen && (
        <Row gutter={[16, 16]}>
          <Col xs={12} md={6}><Dato titulo="Producido" valor={gramos(resumen.gramos_producidos)} /></Col>
          <Col xs={12} md={6}><Dato titulo="Vendido" valor={gramos(resumen.gramos_vendidos)} /></Col>
          <Col xs={12} md={6}><Dato titulo="Pendiente de venta" valor={gramos(resumen.gramos_pendientes)} pie={`${resumen.semanas_pendientes} semana(s)`} color="#0958d9" /></Col>
          <Col xs={12} md={6}><Dato titulo="Total vendido" valor={bs(resumen.total_ventas_bs)} pie={`${resumen.ventas_sin_distribuir} venta(s) sin repartir`} /></Col>
        </Row>
      )}

      <Card title="Semanas" extra={
        <Select value={periodoId} onChange={setPeriodoId} style={{ width: 280 }} aria-label="Periodo" options={[
          { value: '', label: 'Todas las semanas' },
          ...(periodos?.datos || []).map((p) => ({ value: p.id, label: `Periodo ${p.numero} · ${formatearFecha(p.fecha_inicio)} – ${formatearFecha(p.fecha_fin)}` })),
        ]} />
      }>
        <Table rowKey="id" dataSource={lista} loading={isFetching} pagination={{ pageSize: 20 }} scroll={{ x: 900 }}
          locale={{ emptyText: <Empty description="Todavía no hay semanas. El cajero abre la primera con «Abrir semana»." /> }}
          expandable={{
            rowExpandable: (s) => s.socios.length > 0,
            expandedRowRender: (s) => (
              <div>
                <Typography.Text strong>Socios que trabajaron ({s.socios.length}):</Typography.Text>{' '}
                {s.socios.map((x) => x.nombre).join(', ')}
                {s.observaciones && <div><Typography.Text type="secondary">Observaciones: {s.observaciones}</Typography.Text></div>}
              </div>
            ),
          }}
          columns={[
            { title: 'Semana', dataIndex: 'numero', render: (n) => <strong>S{n}</strong>, width: 80 },
            { title: 'Periodo', dataIndex: 'periodo_numero', render: (n) => (n ? `Periodo ${n}` : '—'), width: 100 },
            { title: 'Fechas', render: (_, s) => `${formatearFecha(s.fecha_inicio)} – ${s.fecha_fin ? formatearFecha(s.fecha_fin) : '…'}` },
            { title: 'Entregó', render: (_, s) => s.entregado_por?.nombre || '—' },
            { title: 'Socios', render: (_, s) => (s.estado === 'abierta' ? '—' : s.socios.length), align: 'right', width: 80 },
            { title: 'Gramos', dataIndex: 'gramos', render: (g) => (g ? gramos(g) : '—'), align: 'right', width: 120 },
            { title: 'Estado', dataIndex: 'estado', render: (e) => <Tag color={ESTADOS[e].color}>{ESTADOS[e].texto}</Tag>, width: 110 },
            { title: '', width: 90, render: (_, s) => s.id === ultimaId && (
              <Puede permiso="oro.produccion"><Button type="link" size="small" danger onClick={() => setAAnular(s)}>Anular</Button></Puede>
            ) },
          ]} />
        <Typography.Text type="secondary" style={{ fontSize: 13 }}>
          Cada 4 semanas cerradas se forma un periodo automáticamente. Una semana cerrada se puede vender sin esperar al periodo.
        </Typography.Text>
      </Card>

      <FormModal abierto={abriendo} titulo="Abrir semana" textoOk="Abrir semana"
        aviso="Solo puede haber una semana en curso. La cierra cuando reciba el oro."
        campos={[
          { name: 'fecha_inicio', label: 'Fecha de inicio', tipo: 'fecha', noFutura: true },
          { name: 'observaciones', label: 'Observaciones', tipo: 'textarea', opcional: true, max: 300, filas: 2 },
        ]}
        onCerrar={() => setAbriendo(false)}
        onEnviar={async (v) => {
          await guardar(() => api.post('/semanas', v), 'Semana abierta.')
          setAbriendo(false)
        }} />
      <CerrarSemanaModal semana={cerrando} onCerrar={() => setCerrando(null)} />
      <ModalAnular abierto={Boolean(aAnular)} titulo="Anular semana"
        descripcion={aAnular && `Semana ${aAnular.numero}${aAnular.gramos ? ` · ${gramos(aAnular.gramos)}` : ''}`}
        onCancelar={() => setAAnular(null)}
        onConfirmar={async (motivo) => {
          await guardar(() => api.post(`/semanas/${aAnular.id}/anular`, { motivo }), 'Semana anulada.')
          setAAnular(null)
        }} />
    </Space>
  )
}
