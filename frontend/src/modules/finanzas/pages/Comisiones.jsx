import { useState } from 'react'
import { Button, Card, Col, Row, Select, Space, Switch, Table, Typography } from 'antd'
import { PlusOutlined } from '@ant-design/icons'

import FormModal from '../../../components/FormModal'
import ModalAnular from '../../../components/ModalAnular'
import Puede from '../../../auth/Puede'
import { SelectorSocio } from '../../../components/Selectores'
import { Dato, Encabezado, Estado, METODOS_PAGO, SubMenu, estilosAnulado } from '../../../components/Comunes'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { bs, formatearFecha } from '../../../utils/formato'
import { MENU_FINANZAS, metodoTexto, socioTexto } from '../comun'

const ESTADOS = {
  pendiente: { etiqueta: 'Por cobrar', color: 'warning' },
  pagada: { etiqueta: 'Pagada', color: 'success' },
  aplicada: { etiqueta: 'En dividendo', color: 'processing' },
}

function detallePago(c) {
  if (c.estado === 'pagada') return `${formatearFecha(c.fecha_pago)} · ${metodoTexto(c.metodo_pago)}${c.comprobante ? ` · ${c.comprobante}` : ''}`
  if (c.estado === 'aplicada') return 'Sumada al dividendo'
  return '—'
}

export default function Comisiones() {
  const [filtros, setFiltros] = useState({ pagina: 1, por_pagina: 20 })
  const { data, isFetching } = useApi('/comisiones', filtros)
  const { guardar } = useAcciones()
  const [creando, setCreando] = useState(false)
  const [aPagar, setAPagar] = useState(null)
  const [aAnular, setAAnular] = useState(null)
  const cambiar = (clave, valor) => setFiltros((f) => ({ ...f, [clave]: valor ?? undefined, pagina: 1 }))

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Finanzas de socios" acciones={
        <Puede permiso="finanzas.gestionar"><Button type="primary" icon={<PlusOutlined />} onClick={() => setCreando(true)}>Nueva comisión</Button></Puede>
      } />
      <SubMenu items={MENU_FINANZAS} />
      <Row gutter={[16, 16]}>
        <Col xs={24} md={12}><Dato titulo="Comisiones por cobrar (se suman al próximo dividendo)" valor={bs(data?.total_pendiente)} /></Col>
      </Row>
      <Card>
        <Space wrap style={{ marginBottom: 16 }}>
          <div style={{ width: 280 }}><SelectorSocio value={filtros.socio_id} onChange={(v) => cambiar('socio_id', v)} /></div>
          <Select allowClear placeholder="Estado" style={{ width: 160 }} onChange={(v) => cambiar('estado', v)}
            options={Object.entries(ESTADOS).map(([value, d]) => ({ value, label: d.etiqueta }))} />
          <Space><Switch size="small" onChange={(v) => cambiar('incluir_anulados', v || undefined)} /> Ver anuladas</Space>
        </Space>
        <Table rowKey="id" dataSource={data?.datos} loading={isFetching} scroll={{ x: 1000 }} onRow={estilosAnulado}
          pagination={{ current: filtros.pagina, pageSize: filtros.por_pagina, total: data?.total, showSizeChanger: false,
            onChange: (pagina) => setFiltros((f) => ({ ...f, pagina })) }}
          columns={[
            { title: 'Fecha', dataIndex: 'fecha', render: formatearFecha, width: 110 },
            { title: 'Socio', render: (_, c) => socioTexto(c) },
            { title: 'Concepto', dataIndex: 'concepto' },
            { title: 'Monto', dataIndex: 'monto', render: bs, align: 'right', width: 120 },
            { title: 'Estado', dataIndex: 'estado', width: 120,
              render: (e, c) => (c.anulado ? 'Anulada' : <Estado valor={e} mapa={ESTADOS} />) },
            { title: 'Pago', render: (_, c) => detallePago(c), width: 220 },
            { title: '', width: 160, render: (_, c) => !c.anulado && c.estado === 'pendiente' && (
              <Puede permiso="finanzas.gestionar">
                <Space size={0}>
                  <Button type="link" size="small" onClick={() => setAPagar(c)}>Pagar</Button>
                  <Button type="link" size="small" danger onClick={() => setAAnular(c)}>Anular</Button>
                </Space>
              </Puede>
            ) },
          ]} />
        <Typography.Text type="secondary" style={{ fontSize: 13 }}>
          Las comisiones son siempre a favor del socio. Si no se pagan antes en efectivo, se suman a su próximo dividendo.
        </Typography.Text>
      </Card>
      <FormModal abierto={creando} titulo="Nueva comisión" textoOk="Registrar"
        campos={[
          { name: 'socio_id', label: 'Socio', tipo: 'socio' },
          { name: 'concepto', label: 'Concepto', min: 3, max: 150 },
          { name: 'descripcion', label: 'Descripción', tipo: 'textarea', opcional: true, max: 300, filas: 2 },
          { name: 'monto', label: 'Monto', tipo: 'monto', ancho: 12 },
          { name: 'fecha', label: 'Fecha', tipo: 'fecha', ancho: 12 },
        ]}
        onCerrar={() => setCreando(false)}
        onEnviar={async (v) => {
          await guardar(() => api.post('/comisiones', v), 'Comisión registrada.')
          setCreando(false)
        }} />
      <FormModal abierto={Boolean(aPagar)} titulo="Pagar comisión en efectivo" textoOk="Registrar pago"
        antes={aPagar && (
          <Typography.Paragraph>{socioTexto(aPagar)} · {aPagar.concepto} · <strong>{bs(aPagar.monto)}</strong></Typography.Paragraph>
        )}
        iniciales={{ metodo_pago: 'efectivo' }}
        campos={[
          { name: 'fecha_pago', label: 'Fecha', tipo: 'fecha', noFutura: true, ancho: 12 },
          { name: 'metodo_pago', label: 'Método', tipo: 'select', opciones: METODOS_PAGO, ancho: 12 },
          { name: 'comprobante', label: 'N.º de recibo', opcional: true, max: 50 },
        ]}
        onCerrar={() => setAPagar(null)}
        onEnviar={async (v) => {
          await guardar(() => api.post(`/comisiones/${aPagar.id}/marcar-pagada`, v), 'Comisión pagada.')
          setAPagar(null)
        }} />
      <ModalAnular abierto={Boolean(aAnular)} titulo="Anular comisión"
        descripcion={aAnular && `${socioTexto(aAnular)} · ${aAnular.concepto} · ${bs(aAnular.monto)}`}
        onCancelar={() => setAAnular(null)}
        onConfirmar={async (motivo) => {
          await guardar(() => api.post(`/comisiones/${aAnular.id}/anular`, { motivo }), 'Comisión anulada.')
          setAAnular(null)
        }} />
    </Space>
  )
}
