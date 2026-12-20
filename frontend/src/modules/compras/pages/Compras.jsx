import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Button, Card, DatePicker, Descriptions, Drawer, Select, Space, Switch, Table } from 'antd'
import { PlusOutlined } from '@ant-design/icons'

import ModalAnular from '../../../components/ModalAnular'
import Puede from '../../../auth/Puede'
import { BotonPDF, Encabezado, SubMenu, estilosAnulado } from '../../../components/Comunes'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { aFechaApi, bs, formatearFecha, numero } from '../../../utils/formato'

export const MENU_COMPRAS = [
  { ruta: '/compras/lista', etiqueta: 'Compras' },
  { ruta: '/compras/proveedores', etiqueta: 'Proveedores' },
  { ruta: '/compras/gastos', etiqueta: 'Gastos' },
  { ruta: '/compras/ajam', etiqueta: 'Créditos AJAM' },
]

export const TIPOS_COMPRA = [
  { value: 'materiales', label: 'Materiales' },
  { value: 'herramientas', label: 'Herramientas' },
  { value: 'insumos', label: 'Insumos' },
  { value: 'repuestos', label: 'Repuestos' },
  { value: 'combustible', label: 'Combustible' },
]

export default function Compras() {
  const [filtros, setFiltros] = useState({ pagina: 1, por_pagina: 20 })
  const { data, isFetching } = useApi('/compras', filtros)
  const { guardar } = useAcciones()
  const [detalle, setDetalle] = useState(null)
  const [aAnular, setAAnular] = useState(null)
  const cambiar = (clave, valor) => setFiltros((f) => ({ ...f, [clave]: valor ?? undefined, pagina: 1 }))

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Compras y gastos" acciones={<>
        <BotonPDF tipo="gastos" desde={filtros.desde} hasta={filtros.hasta} />
        <Puede permiso="compras.gestionar"><Link to="/compras/nueva"><Button type="primary" icon={<PlusOutlined />}>Registrar compra</Button></Link></Puede>
      </>} />
      <SubMenu items={MENU_COMPRAS} />
      <Card>
        <Space wrap style={{ marginBottom: 16 }}>
          <Select allowClear placeholder="Tipo de compra" style={{ width: 180 }} options={TIPOS_COMPRA} onChange={(v) => cambiar('tipo_compra', v)} />
          <DatePicker.RangePicker format="DD/MM/YYYY" onChange={(r) => setFiltros((f) => ({ ...f, desde: aFechaApi(r?.[0]) || undefined, hasta: aFechaApi(r?.[1]) || undefined, pagina: 1 }))} />
          <Space><Switch size="small" onChange={(v) => cambiar('incluir_anulados', v || undefined)} /> Ver anuladas</Space>
        </Space>
        <Table rowKey="id" dataSource={data?.datos} loading={isFetching} scroll={{ x: 900 }} onRow={estilosAnulado}
          pagination={{ current: filtros.pagina, pageSize: filtros.por_pagina, total: data?.total, showSizeChanger: false,
            onChange: (pagina) => setFiltros((f) => ({ ...f, pagina })) }}
          columns={[
            { title: 'Fecha', dataIndex: 'fecha_compra', render: formatearFecha, width: 110 },
            { title: 'Comprobante', dataIndex: 'numero_comprobante', render: (c) => c || 's/n', width: 120 },
            { title: 'Proveedor', dataIndex: 'proveedor' },
            { title: 'Tipo', dataIndex: 'tipo_compra', render: (t) => TIPOS_COMPRA.find((x) => x.value === t)?.label, width: 120 },
            { title: 'Detalle', render: (_, c) => c.detalle_productos.map((l) => l.descripcion).join(', ') },
            { title: 'Total', dataIndex: 'total', render: bs, align: 'right', width: 130 },
            { title: '', width: 140, render: (_, c) => (
              <Space size={0}>
                <Button type="link" size="small" onClick={() => setDetalle(c)}>Ver</Button>
                {!c.anulado && <Puede permiso="compras.gestionar"><Button type="link" size="small" danger onClick={() => setAAnular(c)}>Anular</Button></Puede>}
              </Space>
            ) },
          ]}
          summary={() => data && (
            <Table.Summary.Row>
              <Table.Summary.Cell index={0} colSpan={5}><strong>Total de las compras filtradas</strong></Table.Summary.Cell>
              <Table.Summary.Cell index={1} align="right"><strong>{bs(data.monto_total)}</strong></Table.Summary.Cell>
              <Table.Summary.Cell index={2} />
            </Table.Summary.Row>
          )} />
        <p style={{ color: '#595959', fontSize: 13, margin: 0 }}>Cada compra suma sus productos al inventario y crea un solo gasto.</p>
      </Card>

      <Drawer open={Boolean(detalle)} onClose={() => setDetalle(null)} width={620} title={`Compra ${detalle?.numero_comprobante || 's/n'}`}>
        {detalle && (
          <Space direction="vertical" style={{ width: '100%' }}>
            <Descriptions column={2} size="small" bordered items={[
              { label: 'Proveedor', children: detalle.proveedor, span: 2 },
              { label: 'Fecha', children: formatearFecha(detalle.fecha_compra) },
              { label: 'Pago', children: detalle.metodo_pago },
              { label: 'Observaciones', children: detalle.observaciones || '—', span: 2 },
            ]} />
            <Table rowKey={(l) => l.producto_id} size="small" pagination={false} dataSource={detalle.detalle_productos} columns={[
              { title: 'Producto', render: (_, l) => `${l.codigo} · ${l.descripcion}` },
              { title: 'Cantidad', render: (_, l) => `${numero(l.cantidad)} ${l.unidad_medida || ''}`, align: 'right' },
              { title: 'P. unitario', dataIndex: 'precio_unitario', render: bs, align: 'right' },
              { title: 'Subtotal', dataIndex: 'subtotal', render: bs, align: 'right' },
            ]} summary={() => (
              <Table.Summary.Row>
                <Table.Summary.Cell index={0} colSpan={3}><strong>Total</strong></Table.Summary.Cell>
                <Table.Summary.Cell index={1} align="right"><strong>{bs(detalle.total)}</strong></Table.Summary.Cell>
              </Table.Summary.Row>
            )} />
          </Space>
        )}
      </Drawer>
      <ModalAnular abierto={Boolean(aAnular)} titulo="Anular compra"
        descripcion={aAnular && `${aAnular.proveedor} · ${bs(aAnular.total)} · ${formatearFecha(aAnular.fecha_compra)}`}
        efectos="Se descuenta del inventario lo que entró con esta compra y se anula su gasto. Si la mercadería ya se usó, no se podrá anular."
        onCancelar={() => setAAnular(null)}
        onConfirmar={async (motivo) => {
          await guardar(() => api.post(`/compras/${aAnular.id}/anular`, { motivo }), 'Compra anulada.')
          setAAnular(null)
        }} />
    </Space>
  )
}
