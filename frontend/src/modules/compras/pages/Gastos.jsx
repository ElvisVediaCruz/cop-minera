import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Button, Card, Col, DatePicker, Row, Select, Space, Switch, Table } from 'antd'
import { PlusOutlined } from '@ant-design/icons'

import FormModal from '../../../components/FormModal'
import ModalAnular from '../../../components/ModalAnular'
import Puede from '../../../auth/Puede'
import { BotonPDF, Dato, Encabezado, METODOS_PAGO, SubMenu, estilosAnulado } from '../../../components/Comunes'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { aFechaApi, bs, formatearFecha } from '../../../utils/formato'
import { MENU_COMPRAS } from './Compras'

const ORIGENES = { compra: 'Compra', salario: 'Salario', ajam: 'AJAM', manual: 'Manual' }
const ENLACES = { compra: '/compras/lista', salario: '/empleados', ajam: '/compras/ajam' }

export default function Gastos() {
  const [filtros, setFiltros] = useState({ pagina: 1, por_pagina: 20 })
  const { data, isFetching } = useApi('/gastos', filtros)
  const { guardar } = useAcciones()
  const [creando, setCreando] = useState(false)
  const [aAnular, setAAnular] = useState(null)
  const cambiar = (clave, valor) => setFiltros((f) => ({ ...f, [clave]: valor ?? undefined, pagina: 1 }))

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Compras y gastos" acciones={<>
        <BotonPDF tipo="gastos" desde={filtros.desde} hasta={filtros.hasta} />
        <Puede permiso="compras.gestionar"><Button type="primary" icon={<PlusOutlined />} onClick={() => setCreando(true)}>Gasto manual</Button></Puede>
      </>} />
      <SubMenu items={MENU_COMPRAS} />
      <Row gutter={[16, 16]}>
        {Object.entries(data?.totales || {}).map(([origen, total]) => (
          <Col xs={12} md={6} key={origen}><Dato titulo={ORIGENES[origen]} valor={bs(total)} /></Col>
        ))}
      </Row>
      <Card>
        <Space wrap style={{ marginBottom: 16 }}>
          <Select allowClear placeholder="Origen" style={{ width: 150 }} onChange={(v) => cambiar('origen', v)}
            options={Object.keys(data?.totales || ORIGENES).map((o) => ({ value: o, label: ORIGENES[o] }))} />
          <Select allowClear placeholder="Categoría" style={{ width: 160 }} onChange={(v) => cambiar('categoria', v)}
            options={[{ value: 'administrativo', label: 'Administrativo' }, { value: 'operativo', label: 'Operativo' }]} />
          <DatePicker.RangePicker format="DD/MM/YYYY" onChange={(r) => setFiltros((f) => ({ ...f, desde: aFechaApi(r?.[0]) || undefined, hasta: aFechaApi(r?.[1]) || undefined, pagina: 1 }))} />
          <Space><Switch size="small" onChange={(v) => cambiar('incluir_anulados', v || undefined)} /> Ver anulados</Space>
        </Space>
        <Table rowKey="id" dataSource={data?.datos} loading={isFetching} scroll={{ x: 800 }} onRow={estilosAnulado}
          pagination={{ current: filtros.pagina, pageSize: filtros.por_pagina, total: data?.total, showSizeChanger: false,
            onChange: (pagina) => setFiltros((f) => ({ ...f, pagina })) }}
          columns={[
            { title: 'Fecha', dataIndex: 'fecha', render: formatearFecha, width: 110 },
            { title: 'Concepto', dataIndex: 'concepto' },
            { title: 'Categoría', dataIndex: 'categoria', render: (c) => (c === 'operativo' ? 'Operativo' : 'Administrativo'), width: 130 },
            { title: 'Origen', dataIndex: 'origen', render: (o) => (ENLACES[o] ? <Link to={ENLACES[o]}>{ORIGENES[o]}</Link> : ORIGENES[o]), width: 100 },
            { title: 'Monto', dataIndex: 'monto', render: bs, align: 'right', width: 130 },
            { title: '', width: 90, render: (_, g) => !g.anulado && g.origen === 'manual' && (
              <Puede permiso="compras.gestionar"><Button type="link" size="small" danger onClick={() => setAAnular(g)}>Anular</Button></Puede>
            ) },
          ]}
          summary={() => data && (
            <Table.Summary.Row>
              <Table.Summary.Cell index={0} colSpan={4}><strong>Total de los gastos filtrados</strong></Table.Summary.Cell>
              <Table.Summary.Cell index={1} align="right"><strong>{bs(data.monto_total)}</strong></Table.Summary.Cell>
              <Table.Summary.Cell index={2} />
            </Table.Summary.Row>
          )} />
        <p style={{ color: '#595959', fontSize: 13, margin: 0 }}>
          Los gastos de compras, salarios y AJAM los crea el sistema y se anulan desde su origen.
        </p>
      </Card>
      <FormModal abierto={creando} titulo="Gasto manual" textoOk="Registrar"
        iniciales={{ categoria: 'administrativo', metodo_pago: 'efectivo' }}
        campos={[
          { name: 'concepto', label: 'Concepto', min: 3, max: 150 },
          { name: 'categoria', label: 'Categoría', tipo: 'radio', opciones: [{ value: 'administrativo', label: 'Administrativo' }, { value: 'operativo', label: 'Operativo' }] },
          { name: 'descripcion', label: 'Descripción', tipo: 'textarea', opcional: true, max: 300, filas: 2 },
          { name: 'monto', label: 'Monto', tipo: 'monto', ancho: 12 },
          { name: 'fecha', label: 'Fecha', tipo: 'fecha', ancho: 12 },
          { name: 'metodo_pago', label: 'Pago', tipo: 'select', opciones: METODOS_PAGO, ancho: 12 },
          { name: 'comprobante', label: 'Comprobante', opcional: true, max: 50, ancho: 12 },
        ]}
        onCerrar={() => setCreando(false)}
        onEnviar={async (v) => {
          await guardar(() => api.post('/gastos', v), 'Gasto registrado.')
          setCreando(false)
        }} />
      <ModalAnular abierto={Boolean(aAnular)} titulo="Anular gasto"
        descripcion={aAnular && `${aAnular.concepto} · ${bs(aAnular.monto)}`}
        onCancelar={() => setAAnular(null)}
        onConfirmar={async (motivo) => {
          await guardar(() => api.post(`/gastos/${aAnular.id}/anular`, { motivo }), 'Gasto anulado.')
          setAAnular(null)
        }} />
    </Space>
  )
}
