import { Card, Col, Empty, Row, Space, Table, Tag } from 'antd'

import { Dato } from '../../../components/Comunes'
import { useApi } from '../../../api/hooks'
import { useAuth } from '../../../auth/AuthContext'
import { bs, bsEntero, formatearFecha } from '../../../utils/formato'

const SIN_PERMISO = <Empty description="Su rol no puede ver esta información." />

export function EstadoCuenta({ socioId }) {
  const { puede } = useAuth()
  const { data } = useApi(puede('finanzas.ver') ? `/socios/${socioId}/estado-cuenta` : null)
  if (!puede('finanzas.ver')) return SIN_PERMISO
  if (!data) return null
  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Row gutter={[16, 16]}>
        <Col xs={24} md={8}><Dato titulo="Multas sin pagar" valor={bs(data.multas_pendientes)} color={Number(data.multas_pendientes) > 0 ? '#cf1322' : undefined} /></Col>
        <Col xs={24} md={8}><Dato titulo="Comisiones por cobrar" valor={bs(data.comisiones_pendientes)} color={Number(data.comisiones_pendientes) > 0 ? '#237804' : undefined} /></Col>
        <Col xs={24} md={8}><Dato titulo="Último dividendo (neto)" valor={bs(data.ultimo_dividendo)} /></Col>
      </Row>
      <Card size="small" title="Multas de reuniones sin pagar">
        <Table rowKey="id" size="small" pagination={false} dataSource={data.multas} locale={{ emptyText: 'Sin multas pendientes.' }} scroll={{ x: 600 }} columns={[
          { title: 'Reunión', dataIndex: 'concepto' },
          { title: 'Fecha de la reunión', dataIndex: 'fecha_reunion', render: formatearFecha, width: 120 },
          { title: 'Multa agregada', dataIndex: 'fecha_registro', render: formatearFecha, width: 120 },
          { title: 'Monto', dataIndex: 'monto_inicial', render: bs, align: 'right' },
          { title: 'Pagado', dataIndex: 'monto_pagado', render: bs, align: 'right' },
          { title: 'Saldo', dataIndex: 'saldo_pendiente', render: (v) => <strong>{bs(v)}</strong>, align: 'right' },
        ]} />
      </Card>
      {data.comisiones.length > 0 && (
        <Card size="small" title="Comisiones por cobrar">
          <Table rowKey="id" size="small" pagination={false} dataSource={data.comisiones} columns={[
            { title: 'Fecha', dataIndex: 'fecha', render: formatearFecha, width: 110 },
            { title: 'Concepto', dataIndex: 'concepto' },
            { title: 'Monto', dataIndex: 'monto', render: bs, align: 'right' },
          ]} />
        </Card>
      )}
      <Card size="small" title="Últimos movimientos">
        <Table rowKey={(m, i) => `${m.tipo}-${i}`} size="small" pagination={false} dataSource={data.movimientos} locale={{ emptyText: 'Sin movimientos.' }} columns={[
          { title: 'Fecha', dataIndex: 'fecha', render: formatearFecha, width: 110 },
          { title: 'Tipo', dataIndex: 'tipo', width: 120 },
          { title: 'Detalle', dataIndex: 'detalle' },
          { title: 'Monto', dataIndex: 'monto', render: bs, align: 'right', width: 130 },
        ]} />
      </Card>
    </Space>
  )
}

const ESTADOS_ASISTENCIA = {
  presente: { t: 'Presente', c: 'success' }, atraso: { t: 'Atraso', c: 'warning' },
  falta: { t: 'Falta', c: 'error' }, sin_registro: { t: 'Sin registro', c: 'default' },
}

export function AsistenciaSocio({ socioId }) {
  const { puede } = useAuth()
  const { data } = useApi(puede('asistencia.ver') ? `/socios/${socioId}/asistencias` : null)
  if (!puede('asistencia.ver')) return SIN_PERMISO
  if (!data) return null
  return (
    <Space direction="vertical" style={{ width: '100%' }}>
      <Space wrap>
        <Tag color="success">{data.conteo.presente} presentes</Tag>
        <Tag color="warning">{data.conteo.atraso} atrasos</Tag>
        <Tag color="error">{data.conteo.falta} faltas</Tag>
        <Tag color="processing">{data.conteo.justificadas} justificadas</Tag>
      </Space>
      <Table rowKey="id" size="small" pagination={{ pageSize: 15 }} dataSource={data.datos} locale={{ emptyText: 'Sin actividades.' }} columns={[
        { title: 'Fecha', render: (_, a) => formatearFecha(a.reunion.fecha), width: 110 },
        { title: 'Actividad', render: (_, a) => `${a.reunion.tipo_etiqueta} · ${a.reunion.titulo}` },
        { title: 'Llegada', dataIndex: 'hora_llegada', render: (h) => h || '—', width: 90 },
        { title: 'Estado', render: (_, a) => (
          <Space size={4}><Tag color={ESTADOS_ASISTENCIA[a.estado_asistencia].c}>{ESTADOS_ASISTENCIA[a.estado_asistencia].t}</Tag>
            {a.justificada && <Tag color="processing">Justificada</Tag>}</Space>
        ), width: 200 },
      ]} />
    </Space>
  )
}

export function DividendosSocio({ socioId }) {
  const { puede } = useAuth()
  const { data } = useApi(puede('dividendos.ver') ? `/socios/${socioId}/dividendos` : null)
  if (!puede('dividendos.ver')) return SIN_PERMISO
  return (
    <Table rowKey="id" size="small" pagination={false} dataSource={data?.datos} locale={{ emptyText: 'Todavía no recibió dividendos.' }} columns={[
      { title: 'Distribución', render: (_, e) => `N° ${e.distribucion_numero ?? '—'} · ${formatearFecha(e.fecha_distribucion)}` },
      { title: 'Semanas', dataIndex: 'semanas_trabajadas', align: 'right' },
      { title: 'Bruto', dataIndex: 'monto_bruto', render: bsEntero, align: 'right' },
      { title: '+ Comisiones', dataIndex: 'total_comisiones', render: (v) => (v != null ? bs(v) : '—'), align: 'right' },
      { title: '− Multas', render: (_, e) => bs(e.total_multas ?? e.total_descuentos), align: 'right' },
      { title: 'Neto', dataIndex: 'monto_neto', render: (v) => <strong>{bs(v)}</strong>, align: 'right' },
      { title: 'Cobro', render: (_, e) => (e.estado_cobro === 'cobrado' ? `Cobrado ${formatearFecha(e.fecha_entrega)}` : e.estado_cobro === 'pendiente' ? 'Sin cobrar' : 'Sin monto') },
    ]} />
  )
}
