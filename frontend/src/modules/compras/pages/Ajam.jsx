import { useEffect, useState } from 'react'
import { Button, Card, Col, Empty, Progress, Row, Space, Table, Tag, Typography } from 'antd'
import { PlusOutlined } from '@ant-design/icons'

import FormModal from '../../../components/FormModal'
import ModalAnular from '../../../components/ModalAnular'
import Puede from '../../../auth/Puede'
import { Encabezado, METODOS_PAGO, SubMenu, estilosAnulado } from '../../../components/Comunes'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { bs, formatearFecha } from '../../../utils/formato'
import { MENU_COMPRAS } from './Compras'

const ESTADOS = {
  vigente: { etiqueta: 'Vigente', color: 'processing' },
  parcial: { etiqueta: 'Parcial', color: 'warning' },
  vencido: { etiqueta: 'Vencido', color: 'error' },
  cancelado: { etiqueta: 'Cancelado', color: 'success' },
}

export default function Ajam() {
  const { data, isFetching } = useApi('/creditos-ajam')
  const [seleccionado, setSeleccionado] = useState(null)
  const { data: credito } = useApi(seleccionado ? `/creditos-ajam/${seleccionado}` : null)
  const { guardar } = useAcciones()
  const [creando, setCreando] = useState(false)
  const [pagando, setPagando] = useState(false)
  const [aAnular, setAAnular] = useState(null)

  useEffect(() => {
    if (!seleccionado && data?.datos?.length) setSeleccionado(data.datos[0].id)
  }, [data, seleccionado])

  const avance = credito ? Math.round((Number(credito.total_pagado) / Number(credito.monto_credito)) * 100) : 0

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Compras y gastos" acciones={
        <Puede permiso="compras.gestionar"><Button type="primary" icon={<PlusOutlined />} onClick={() => setCreando(true)}>Nuevo crédito</Button></Puede>
      } />
      <SubMenu items={MENU_COMPRAS} />
      <Row gutter={[16, 16]} align="top">
        <Col xs={24} lg={14}>
          <Card title="Créditos y obligaciones">
            <Table rowKey="id" dataSource={data?.datos} loading={isFetching} pagination={false} scroll={{ x: 600 }}
              onRow={(c) => ({ onClick: () => setSeleccionado(c.id), style: { cursor: 'pointer', background: c.id === seleccionado ? '#e6f4ff' : undefined } })}
              columns={[
                { title: 'Concepto', dataIndex: 'concepto' },
                { title: 'Vence', dataIndex: 'fecha_vencimiento', render: formatearFecha },
                { title: 'Monto', dataIndex: 'monto_credito', render: bs, align: 'right' },
                { title: 'Saldo', dataIndex: 'saldo_pendiente', render: (v) => <strong>{bs(v)}</strong>, align: 'right' },
                { title: 'Estado', dataIndex: 'estado', render: (e) => <Tag color={ESTADOS[e].color}>{ESTADOS[e].etiqueta}</Tag> },
              ]} />
          </Card>
        </Col>
        <Col xs={24} lg={10}>
          <Card title={credito?.concepto || 'Detalle'}>
            {!credito ? <Empty description="Elija un crédito" /> : (
              <Space direction="vertical" style={{ width: '100%' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}><span>Monto del crédito</span><span>{bs(credito.monto_credito)}</span></div>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}><span>Pagado</span><span>{bs(credito.total_pagado)}</span></div>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 600 }}><span>Saldo</span><span>{bs(credito.saldo_pendiente)}</span></div>
                <Progress percent={avance} />
                <Typography.Text strong>Pagos</Typography.Text>
                <Table rowKey="id" size="small" pagination={false} dataSource={credito.pagos} onRow={estilosAnulado}
                  locale={{ emptyText: 'Sin pagos.' }} columns={[
                    { title: 'Fecha', dataIndex: 'fecha_pago', render: formatearFecha },
                    { title: 'Comprobante', dataIndex: 'comprobante', render: (c) => c || '—' },
                    { title: 'Monto', dataIndex: 'monto', render: bs, align: 'right' },
                    { title: '', render: (_, p) => !p.anulado && <Puede permiso="compras.gestionar"><Button type="link" size="small" danger onClick={() => setAAnular(p)}>Anular</Button></Puede> },
                  ]} />
                {Number(credito.saldo_pendiente) > 0 && (
                  <Puede permiso="compras.gestionar"><Button type="primary" block onClick={() => setPagando(true)}>Registrar pago</Button></Puede>
                )}
                <Typography.Text type="secondary" style={{ fontSize: 13 }}>Cada pago actualiza el saldo y crea su gasto.</Typography.Text>
              </Space>
            )}
          </Card>
        </Col>
      </Row>
      <FormModal abierto={creando} titulo="Nuevo crédito AJAM" textoOk="Registrar"
        campos={[
          { name: 'concepto', label: 'Concepto', min: 3, max: 150 },
          { name: 'monto_credito', label: 'Monto', tipo: 'monto' },
          { name: 'fecha_credito', label: 'Fecha del crédito', tipo: 'fecha', ancho: 12 },
          { name: 'fecha_vencimiento', label: 'Vencimiento', tipo: 'fecha', ancho: 12 },
          { name: 'observaciones', label: 'Observaciones', tipo: 'textarea', opcional: true, max: 300, filas: 2 },
        ]}
        onCerrar={() => setCreando(false)}
        onEnviar={async (v) => {
          const nuevo = await guardar(() => api.post('/creditos-ajam', v), 'Crédito registrado.')
          setCreando(false)
          setSeleccionado(nuevo.id)
        }} />
      <FormModal abierto={pagando} titulo="Pago AJAM" textoOk="Registrar pago"
        aviso={credito && `Saldo actual: ${bs(credito.saldo_pendiente)}`}
        iniciales={{ metodo_pago: 'transferencia' }}
        campos={[
          { name: 'monto', label: 'Monto', tipo: 'monto', ancho: 12 },
          { name: 'fecha_pago', label: 'Fecha', tipo: 'fecha', ancho: 12 },
          { name: 'metodo_pago', label: 'Pago', tipo: 'select', opciones: METODOS_PAGO, ancho: 12 },
          { name: 'comprobante', label: 'Comprobante', opcional: true, max: 50, ancho: 12 },
          { name: 'observaciones', label: 'Observaciones', tipo: 'textarea', opcional: true, max: 300, filas: 2 },
        ]}
        onCerrar={() => setPagando(false)}
        onEnviar={async (v) => {
          await guardar(() => api.post(`/creditos-ajam/${credito.id}/pagos`, v), 'Pago registrado.')
          setPagando(false)
        }} />
      <ModalAnular abierto={Boolean(aAnular)} titulo="Anular pago AJAM"
        descripcion={aAnular && `${bs(aAnular.monto)} · ${formatearFecha(aAnular.fecha_pago)}`}
        efectos="El monto vuelve al saldo del crédito y se anula su gasto."
        onCancelar={() => setAAnular(null)}
        onConfirmar={async (motivo) => {
          await guardar(() => api.post(`/pagos-ajam/${aAnular.id}/anular`, { motivo }), 'Pago anulado.')
          setAAnular(null)
        }} />
    </Space>
  )
}
