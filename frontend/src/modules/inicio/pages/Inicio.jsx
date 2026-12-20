import { Link, useNavigate } from 'react-router-dom'
import { Button, Card, Col, Empty, List, Row, Skeleton, Space, Table, Tag, Typography } from 'antd'
import { AlertOutlined, InboxOutlined, ToolOutlined } from '@ant-design/icons'

import { Dato } from '../../../components/Comunes'
import { useApi } from '../../../api/hooks'
import { useAuth } from '../../../auth/AuthContext'
import { bs, formatearFecha, formatearFechaHora, gramos, litros, numero } from '../../../utils/formato'

function saludo() {
  const hora = new Date().getHours()
  return hora < 12 ? 'Buenos días' : hora < 19 ? 'Buenas tardes' : 'Buenas noches'
}

function TablaAlertas({ alertas }) {
  if (!alertas?.length) return <Empty description="Sin materiales por agotarse." image={Empty.PRESENTED_IMAGE_SIMPLE} />
  return (
    <Table rowKey="id" size="small" pagination={false} dataSource={alertas} columns={[
      { title: 'Material', render: (_, a) => a.producto.nombre },
      { title: 'Stock', render: (_, a) => `${numero(a.stock_actual)} ${a.producto.unidad_medida}`, align: 'right' },
      { title: 'Se agota en', render: (_, a) => <Tag color={a.nivel_alerta === 'critica' ? 'error' : 'warning'}>
        {a.dias_estimados_restantes != null ? `aprox. ${a.dias_estimados_restantes} días` : 'bajo el mínimo'}</Tag> },
    ]} />
  )
}

function PanelEconomico({ d }) {
  const navigate = useNavigate()
  const pendientes = [
    d.distribucion_borrador && { texto: 'Hay una distribución de dividendos en borrador', accion: 'Abrir', ruta: `/dividendos/${d.distribucion_borrador}` },
    d.comisiones?.socios > 0 && { texto: `Comisiones por cobrar: ${bs(d.comisiones.total)}`, detalle: `${d.comisiones.socios} socio(s); se suman al próximo dividendo`, accion: 'Ver', ruta: '/finanzas/comisiones' },
    d.entregas_sin_cobrar > 0 && { texto: `${d.entregas_sin_cobrar} socio(s) no cobraron su dividendo`, accion: 'Ver', ruta: '/dividendos' },
    d.salarios_pendientes && Number(d.salarios_pendientes) > 0 && { texto: `Salarios pendientes del mes: ${bs(d.salarios_pendientes)}`, accion: 'Ver', ruta: '/empleados' },
  ].filter(Boolean)

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Row gutter={[16, 16]}>
        {d.oro && <Col xs={24} sm={12} lg={6}><Dato titulo="Oro pendiente de venta" valor={gramos(d.oro.gramos_pendientes)} pie={`${d.oro.semanas_pendientes} semana(s)`} onClick={() => navigate('/oro/semanas')} /></Col>}
        {d.oro && <Col xs={24} sm={12} lg={6}><Dato titulo="Ventas sin repartir" valor={bs(d.oro.monto_sin_distribuir)} pie={d.oro.semana_abierta ? `Semana ${d.oro.semana_abierta.numero} en curso` : 'Ninguna semana abierta'} onClick={() => navigate('/dividendos')} /></Col>}
        {d.multas && <Col xs={24} sm={12} lg={6}><Dato titulo="Multas de reuniones" valor={bs(d.multas.total)} pie={`${d.multas.socios} socio(s) con saldo`} onClick={() => navigate('/finanzas/multas')} /></Col>}
        {d.alertas && <Col xs={24} sm={12} lg={6}><Dato titulo="Alertas de inventario" valor={d.alertas.length} color={d.alertas.length ? '#cf1322' : undefined} pie="materiales por agotarse" onClick={() => navigate('/inventario/existencias')} /></Col>}
      </Row>
      <Row gutter={[16, 16]}>
        <Col xs={24} lg={12}>
          <Card title="Pendientes" style={{ height: '100%' }}>
            {pendientes.length ? (
              <List dataSource={pendientes} renderItem={(p) => (
                <List.Item actions={[<Link key="a" to={p.ruta}>{p.accion}</Link>]}>
                  <List.Item.Meta title={p.texto} description={p.detalle} />
                </List.Item>
              )} />
            ) : <Empty description="No hay pendientes." image={Empty.PRESENTED_IMAGE_SIMPLE} />}
          </Card>
        </Col>
        <Col xs={24} lg={12}>
          <Card title="Materiales por agotarse" style={{ height: '100%' }}><TablaAlertas alertas={d.alertas} /></Card>
        </Col>
      </Row>
      {d.ultimos_cambios && (
        <Card title="Últimos cambios" extra={<Link to="/admin/auditoria">Ver auditoría</Link>}>
          <List size="small" dataSource={d.ultimos_cambios} renderItem={(c) => (
            <List.Item extra={<Typography.Text type="secondary">{formatearFechaHora(c.fecha_hora)}</Typography.Text>}>
              <span><strong>{c.rol_etiqueta}</strong> · {c.accion} en {c.coleccion}{c.motivo ? ` · motivo: ${c.motivo}` : ''}</span>
            </List.Item>
          )} />
        </Card>
      )}
    </Space>
  )
}

function PanelSecretario({ d }) {
  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <div><Link to="/asistencia"><Button type="primary">+ Nueva actividad</Button></Link></div>
      <Row gutter={[16, 16]}>
        <Col xs={24} md={8}><Dato titulo="Listas abiertas" valor={d.listas_abiertas.length} color="#0958d9" /></Col>
        <Col xs={24} md={8}><Dato titulo="Próxima actividad" valor={d.proxima ? d.proxima.titulo : '—'} pie={d.proxima && `${formatearFecha(d.proxima.fecha)} · ${d.proxima.hora_inicio}`} /></Col>
        <Col xs={24} md={8}><Dato titulo="Faltas del último mes" valor={d.faltas_ultimo_mes} pie={`${d.justificadas_ultimo_mes} justificadas`} /></Col>
      </Row>
      <Card title="Listas abiertas">
        {d.listas_abiertas.length ? (
          <List dataSource={d.listas_abiertas} renderItem={(r) => (
            <List.Item actions={[<Link key="c" to={`/asistencia/${r.id}`}><Button type="primary">Continuar llamado</Button></Link>]}>
              <List.Item.Meta title={`${r.titulo} · ${formatearFecha(r.fecha)} · ${r.hora_inicio}`}
                description={`${r.total - r.sin_registro} de ${r.total} socios registrados · ${r.sin_registro} sin registro`} />
            </List.Item>
          )} />
        ) : <Empty description="No hay listas abiertas." image={Empty.PRESENTED_IMAGE_SIMPLE} />}
      </Card>
    </Space>
  )
}

function PanelCapataz({ d }) {
  const accion = (ruta, icono, titulo, texto, principal) => (
    <Col xs={24} md={8}>
      <Link to={ruta}>
        <Card hoverable style={{ background: principal ? '#1677ff' : undefined, height: '100%' }}>
          <Space size={16} align="center">
            <span style={{ fontSize: 28, color: principal ? '#fff' : '#1677ff' }}>{icono}</span>
            <div>
              <div style={{ fontSize: 18, fontWeight: 600, color: principal ? '#fff' : undefined }}>{titulo}</div>
              <div style={{ color: principal ? '#e6f4ff' : '#595959' }}>{texto}</div>
            </div>
          </Space>
        </Card>
      </Link>
    </Col>
  )
  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Row gutter={[16, 16]}>
        {accion('/inventario/salida', <InboxOutlined />, 'Registrar salida', 'Materiales, herramientas e insumos', true)}
        {accion('/combustible', <AlertOutlined />, 'Salida de combustible', 'Litros, equipo y motivo')}
        {accion('/fallas', <ToolOutlined />, 'Reportar falla', 'Maquinaria o molino')}
      </Row>
      <Row gutter={[16, 16]}>
        <Col xs={24} md={8}><Dato titulo="Materiales en alerta" valor={d.alertas.length} color={d.alertas.length ? '#cf1322' : undefined} /></Col>
        <Col xs={24} md={8}><Dato titulo="Combustible disponible" valor={litros(d.combustible_disponible)} /></Col>
        <Col xs={24} md={8}><Dato titulo="Fallas abiertas" valor={d.fallas_abiertas.length} color={d.fallas_abiertas.length ? '#ad6800' : undefined} /></Col>
      </Row>
      <Row gutter={[16, 16]}>
        <Col xs={24} lg={12}><Card title="Por agotarse (aproximado)" style={{ height: '100%' }}><TablaAlertas alertas={d.alertas} /></Card></Col>
        <Col xs={24} lg={12}>
          <Card title="Fallas abiertas" style={{ height: '100%' }}>
            {d.fallas_abiertas.length ? (
              <Table rowKey="id" size="small" pagination={false} dataSource={d.fallas_abiertas} columns={[
                { title: 'Equipo', dataIndex: 'nombre_equipo' },
                { title: 'Falla', dataIndex: 'descripcion_falla', ellipsis: true },
                { title: 'Prioridad', dataIndex: 'prioridad' },
              ]} />
            ) : <Empty description="Sin fallas abiertas." image={Empty.PRESENTED_IMAGE_SIMPLE} />}
          </Card>
        </Col>
      </Row>
    </Space>
  )
}

export default function Inicio() {
  const { usuario } = useAuth()
  const { data, isLoading } = useApi('/panel')
  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Typography.Title level={3} style={{ margin: 0 }}>{saludo()}, {usuario.nombre.split(' ')[0]}</Typography.Title>
      {isLoading || !data ? <Card><Skeleton active /></Card> : (
        <>
          {data.rol === 'secretario_actas' && <PanelSecretario d={data} />}
          {data.rol === 'capataz' && <PanelCapataz d={data} />}
          {['presidente', 'cajero', 'consejo_vigilancia'].includes(data.rol) && <PanelEconomico d={data} />}
        </>
      )}
    </Space>
  )
}
