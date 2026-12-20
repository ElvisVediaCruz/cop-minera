import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Alert, Button, Card, Modal, Space, Table, Tag, Typography } from 'antd'
import { PlusOutlined } from '@ant-design/icons'

import Puede from '../../../auth/Puede'
import { BotonPDF, Encabezado } from '../../../components/Comunes'
import { api, mensajeDeError } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { bs, formatearFecha, gramos } from '../../../utils/formato'

const ESTADO = { borrador: { texto: 'Borrador', color: 'warning' }, cerrada: { texto: 'Cerrada', color: 'success' } }

/** Tabla de ventas con casillas (también se usa en el detalle para agregar ventas al borrador). */
export function TablaVentas({ ventas, elegidas, onElegir }) {
  return (
    <Table rowKey="id" size="small" dataSource={ventas} pagination={false} scroll={{ x: 600 }}
      rowSelection={{ selectedRowKeys: elegidas, onChange: onElegir }}
      locale={{ emptyText: 'No hay ventas sin repartir.' }}
      columns={[
        { title: 'Fecha', dataIndex: 'fecha_venta', render: formatearFecha, width: 110 },
        { title: 'Semanas', dataIndex: 'semanas_texto' },
        { title: 'Comprador', dataIndex: 'comprador' },
        { title: 'Gramos', dataIndex: 'gramos_total', render: gramos, align: 'right' },
        { title: 'Total', dataIndex: 'total_bs', render: bs, align: 'right' },
      ]} />
  )
}

export default function Distribuciones() {
  const navigate = useNavigate()
  const { data, isFetching } = useApi('/distribuciones')
  const { data: pendientes } = useApi('/ventas', { sin_distribuir: true })
  const { guardar } = useAcciones()
  const [creando, setCreando] = useState(false)
  const [elegidas, setElegidas] = useState([])
  const [error, setError] = useState(null)
  const disponibles = pendientes?.datos || []
  const totalElegido = disponibles.filter((v) => elegidas.includes(v.id)).reduce((a, v) => a + Number(v.total_bs), 0)

  const crear = async () => {
    setError(null)
    try {
      const dist = await guardar(() => api.post('/distribuciones', { ventas_ids: elegidas, gastos: [] }), 'Borrador creado.')
      setCreando(false)
      navigate(`/dividendos/${dist.id}`)
    } catch (e) {
      setError(mensajeDeError(e))
    }
  }

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Dividendos" acciones={<>
        <BotonPDF tipo="dividendos" desde="2020-01-01" />
        <Puede permiso="dividendos.gestionar">
          <Button type="primary" icon={<PlusOutlined />} disabled={!disponibles.length}
            onClick={() => { setElegidas(disponibles.map((v) => v.id)); setError(null); setCreando(true) }}>
            Nueva distribución
          </Button>
        </Puede>
      </>} />
      {disponibles.length > 0 && (
        <Alert type="info" showIcon message={`Hay ${disponibles.length} venta(s) sin repartir por ${bs(pendientes.total_bs)}.`} />
      )}
      <Card>
        <Table rowKey="id" dataSource={data?.datos} loading={isFetching} pagination={false} scroll={{ x: 800 }}
          onRow={(d) => ({ onClick: () => navigate(`/dividendos/${d.id}`), style: { cursor: 'pointer' } })}
          locale={{ emptyText: 'Todavía no hay distribuciones.' }}
          columns={[
            { title: 'N°', dataIndex: 'numero', render: (n, d) => <Link to={`/dividendos/${d.id}`}>Distribución {n}</Link> },
            { title: 'Estado', dataIndex: 'estado', render: (e) => <Tag color={ESTADO[e]?.color}>{ESTADO[e]?.texto || e}</Tag> },
            { title: 'Fecha', dataIndex: 'fecha_distribucion', render: formatearFecha },
            { title: 'Ventas', dataIndex: 'ventas_ids', render: (v) => v.length, align: 'right' },
            { title: 'Total ventas', dataIndex: 'total_ventas', render: (v) => (v ? bs(v) : '—'), align: 'right' },
            { title: 'Gastos', dataIndex: 'total_gastos', render: (v) => (v ? bs(v) : '—'), align: 'right' },
            { title: 'Distribuido', dataIndex: 'total_distribuido', render: (v) => (v ? bs(v) : '—'), align: 'right' },
            { title: 'Socios', dataIndex: 'cantidad_socios', render: (v) => v ?? '—', align: 'right' },
          ]} />
      </Card>
      <Modal open={creando} title="Nueva distribución" width={760} onCancel={() => setCreando(false)}
        okText="Crear borrador" cancelText="Cancelar" okButtonProps={{ disabled: !elegidas.length }} onOk={crear}>
        <Typography.Paragraph type="secondary">
          Marque las ventas que se reparten. En el borrador agrega los gastos (combustible, aporte AJAM y otros) antes de cerrarla.
          El dinero de cada semana se reparte solo entre los socios que trabajaron esa semana.
        </Typography.Paragraph>
        {error && <Alert type="error" showIcon message={error} style={{ marginBottom: 12 }} />}
        <TablaVentas ventas={disponibles} elegidas={elegidas} onElegir={setElegidas} />
        <div style={{ textAlign: 'right', marginTop: 12 }}>
          <Typography.Text strong>{elegidas.length} venta(s) · {bs(totalElegido)}</Typography.Text>
        </div>
      </Modal>
    </Space>
  )
}
