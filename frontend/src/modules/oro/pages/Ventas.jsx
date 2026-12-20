import { useState } from 'react'
import { Button, Card, DatePicker, Space, Switch, Table } from 'antd'

import ModalAnular from '../../../components/ModalAnular'
import Puede from '../../../auth/Puede'
import { BotonPDF, Encabezado, SubMenu, estilosAnulado } from '../../../components/Comunes'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { aFechaApi, bs, formatearFecha, gramos } from '../../../utils/formato'
import { MENU_ORO } from './Semanas'

export default function Ventas() {
  const [filtros, setFiltros] = useState({})
  const { data, isFetching } = useApi('/ventas', filtros)
  const { guardar } = useAcciones()
  const [aAnular, setAAnular] = useState(null)

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Oro" acciones={<BotonPDF tipo="ventas" desde={filtros.desde} hasta={filtros.hasta} />} />
      <SubMenu items={MENU_ORO} />
      <Card>
        <Space wrap style={{ marginBottom: 16 }}>
          <DatePicker.RangePicker format="DD/MM/YYYY" onChange={(r) => setFiltros((f) => ({ ...f, desde: aFechaApi(r?.[0]) || undefined, hasta: aFechaApi(r?.[1]) || undefined }))} />
          <Space><Switch size="small" onChange={(v) => setFiltros((f) => ({ ...f, incluir_anulados: v || undefined }))} /> Ver anuladas</Space>
        </Space>
        <Table rowKey="id" dataSource={data?.datos} loading={isFetching} scroll={{ x: 900 }} onRow={estilosAnulado} pagination={{ pageSize: 20 }}
          columns={[
            { title: 'Fecha', dataIndex: 'fecha_venta', render: formatearFecha, width: 110 },
            { title: 'Semanas incluidas', dataIndex: 'semanas_texto' },
            { title: 'Modalidad', dataIndex: 'modalidad', width: 110 },
            { title: 'Comprador', dataIndex: 'comprador' },
            { title: 'Gramos', dataIndex: 'gramos_total', render: gramos, align: 'right', width: 120 },
            { title: 'Bs/g', dataIndex: 'precio_por_gramo', render: bs, align: 'right', width: 120 },
            { title: 'Total', dataIndex: 'total_bs', render: bs, align: 'right', width: 140 },
            { title: '', width: 90, render: (_, v) => !v.anulado && (
              <Puede permiso="oro.gestionar"><Button type="link" size="small" danger onClick={() => setAAnular(v)}>Anular</Button></Puede>
            ) },
          ]}
          summary={() => data && (
            <Table.Summary.Row>
              <Table.Summary.Cell index={0} colSpan={4}><strong>Total</strong></Table.Summary.Cell>
              <Table.Summary.Cell index={1} align="right"><strong>{gramos(data.gramos_total)}</strong></Table.Summary.Cell>
              <Table.Summary.Cell index={2} />
              <Table.Summary.Cell index={3} align="right"><strong>{bs(data.total_bs)}</strong></Table.Summary.Cell>
              <Table.Summary.Cell index={4} />
            </Table.Summary.Row>
          )} />
      </Card>
      <ModalAnular abierto={Boolean(aAnular)} titulo="Anular venta"
        descripcion={aAnular && `${aAnular.semanas_texto} · ${gramos(aAnular.gramos_total)} · ${bs(aAnular.total_bs)}`}
        efectos="Las semanas vuelven a estar disponibles para la venta."
        onCancelar={() => setAAnular(null)}
        onConfirmar={async (motivo) => {
          await guardar(() => api.post(`/ventas/${aAnular.id}/anular`, { motivo }), 'Venta anulada.')
          setAAnular(null)
        }} />
    </Space>
  )
}
