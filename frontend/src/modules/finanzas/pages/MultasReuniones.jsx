import { useState } from 'react'
import { Button, Card, DatePicker, Descriptions, Drawer, Select, Space, Switch, Table, Tabs, Typography } from 'antd'

import FormModal from '../../../components/FormModal'
import ModalAnular from '../../../components/ModalAnular'
import Puede from '../../../auth/Puede'
import { SelectorSocio } from '../../../components/Selectores'
import { BotonPDF, Encabezado, Estado, METODOS_PAGO, SubMenu, estilosAnulado } from '../../../components/Comunes'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { aFechaApi, bs, formatearFecha } from '../../../utils/formato'
import { ESTADOS_MULTA, MENU_FINANZAS, TIPOS_ACTIVIDAD, metodoTexto, socioTexto } from '../comun'

const paginacion = (filtros, setFiltros, total) => ({
  current: filtros.pagina, pageSize: filtros.por_pagina, total, showSizeChanger: false,
  onChange: (pagina) => setFiltros((f) => ({ ...f, pagina })),
})

const rangoFechas = (setFiltros) => (r) =>
  setFiltros((f) => ({ ...f, desde: aFechaApi(r?.[0]) || undefined, hasta: aFechaApi(r?.[1]) || undefined, pagina: 1 }))

function reunionTexto(m) {
  return [TIPOS_ACTIVIDAD[m.tipo_actividad], m.titulo_reunion].filter(Boolean).join(' · ') || m.concepto
}

function ListaMultas({ onPagar, onDetalle }) {
  const [filtros, setFiltros] = useState({ estado: 'abiertas', pagina: 1, por_pagina: 20 })
  const { data, isFetching } = useApi('/multas', filtros)
  const cambiar = (clave, valor) => setFiltros((f) => ({ ...f, [clave]: valor ?? undefined, pagina: 1 }))

  return (
    <Space direction="vertical" style={{ width: '100%' }}>
      <Space wrap>
        <div style={{ width: 280 }}><SelectorSocio value={filtros.socio_id} onChange={(v) => cambiar('socio_id', v)} /></div>
        <Select value={filtros.estado || ''} style={{ width: 200 }} onChange={(v) => cambiar('estado', v || undefined)} options={[
          { value: 'abiertas', label: 'Sin pagar y parciales' }, { value: 'pagada', label: 'Pagadas' }, { value: '', label: 'Todas' }]} />
        <DatePicker.RangePicker format="DD/MM/YYYY" placeholder={['Reunión desde', 'hasta']} onChange={rangoFechas(setFiltros)} />
        <Space><Switch size="small" onChange={(v) => cambiar('incluir_anulados', v || undefined)} /> Ver anuladas</Space>
      </Space>
      <Table rowKey="id" dataSource={data?.datos} loading={isFetching} scroll={{ x: 1150 }} onRow={estilosAnulado}
        pagination={paginacion(filtros, setFiltros, data?.total)}
        columns={[
          { title: 'Socio', render: (_, m) => socioTexto(m) },
          { title: 'Reunión', render: (_, m) => reunionTexto(m) },
          { title: 'Fecha de la reunión', dataIndex: 'fecha_reunion', render: formatearFecha, width: 120 },
          { title: 'Multa agregada', dataIndex: 'fecha_registro', render: formatearFecha, width: 120 },
          { title: 'Monto', dataIndex: 'monto_inicial', render: bs, align: 'right', width: 110 },
          { title: 'Pagado', dataIndex: 'monto_pagado', render: bs, align: 'right', width: 110 },
          { title: 'Saldo', dataIndex: 'saldo_pendiente', render: (v) => <strong>{bs(v)}</strong>, align: 'right', width: 110 },
          { title: 'Estado', dataIndex: 'estado', width: 100,
            render: (e, m) => (m.anulado ? 'Anulada' : <Estado valor={e} mapa={ESTADOS_MULTA} />) },
          { title: '', width: 190, render: (_, m) => (
            <Space size={0}>
              {!m.anulado && m.estado !== 'pagada' && (
                <Puede permiso="finanzas.gestionar"><Button type="link" size="small" onClick={() => onPagar(m)}>Registrar pago</Button></Puede>
              )}
              <Button type="link" size="small" onClick={() => onDetalle(m.id)}>Detalle</Button>
            </Space>
          ) },
        ]}
        summary={() => data && (
          <Table.Summary.Row>
            <Table.Summary.Cell index={0} colSpan={6}><strong>Saldo de las multas filtradas</strong></Table.Summary.Cell>
            <Table.Summary.Cell index={1} align="right"><strong>{bs(data.saldo_total)}</strong></Table.Summary.Cell>
            <Table.Summary.Cell index={2} colSpan={2} />
          </Table.Summary.Row>
        )} />
      <Typography.Text type="secondary" style={{ fontSize: 13 }}>
        Las multas se crean al cerrar la lista de asistencia, por cada falta sin justificar. Para corregir una, reabra la lista.
        Lo que siga sin pagar se descuenta del próximo dividendo.
      </Typography.Text>
    </Space>
  )
}

function ListaPagos({ onAnular }) {
  const [filtros, setFiltros] = useState({ pagina: 1, por_pagina: 20 })
  const { data, isFetching } = useApi('/multas/pagos', filtros)
  const cambiar = (clave, valor) => setFiltros((f) => ({ ...f, [clave]: valor ?? undefined, pagina: 1 }))

  return (
    <Space direction="vertical" style={{ width: '100%' }}>
      <Space wrap>
        <div style={{ width: 280 }}><SelectorSocio value={filtros.socio_id} onChange={(v) => cambiar('socio_id', v)} /></div>
        <Select allowClear placeholder="Método" style={{ width: 220 }} onChange={(v) => cambiar('metodo_pago', v)}
          options={[...METODOS_PAGO, { value: 'dividendo', label: 'Descontado del dividendo' }]} />
        <DatePicker.RangePicker format="DD/MM/YYYY" onChange={rangoFechas(setFiltros)} />
        <Space><Switch size="small" onChange={(v) => cambiar('incluir_anulados', v || undefined)} /> Ver anulados</Space>
        <BotonPDF tipo="socios" desde={filtros.desde} hasta={filtros.hasta} />
      </Space>
      <Table rowKey="id" dataSource={data?.datos} loading={isFetching} scroll={{ x: 900 }} onRow={estilosAnulado}
        pagination={paginacion(filtros, setFiltros, data?.total)}
        columns={[
          { title: 'Fecha', dataIndex: 'fecha_pago', render: formatearFecha, width: 110 },
          { title: 'Socio', render: (_, p) => socioTexto(p) },
          { title: 'Multa', render: (_, p) => `${p.multa || '—'}${p.anulado ? ' (anulado)' : ''}` },
          { title: 'Método', dataIndex: 'metodo_pago', render: metodoTexto, width: 190 },
          { title: 'Recibo', dataIndex: 'comprobante', render: (c) => c || '—', width: 100 },
          { title: 'Monto', dataIndex: 'monto', render: bs, align: 'right', width: 120 },
          { title: '', width: 90, render: (_, p) => !p.anulado && p.metodo_pago !== 'dividendo' && (
            <Puede permiso="finanzas.gestionar"><Button type="link" danger size="small" onClick={() => onAnular(p)}>Anular</Button></Puede>
          ) },
        ]}
        summary={() => data && (
          <Table.Summary.Row>
            <Table.Summary.Cell index={0} colSpan={5}><strong>Total de los pagos filtrados</strong></Table.Summary.Cell>
            <Table.Summary.Cell index={1} align="right"><strong>{bs(data.monto_total)}</strong></Table.Summary.Cell>
            <Table.Summary.Cell index={2} />
          </Table.Summary.Row>
        )} />
      <Typography.Text type="secondary" style={{ fontSize: 13 }}>
        Un pago no se edita: si hubo un error, se anula y se registra de nuevo. Lo descontado del dividendo no se puede anular.
      </Typography.Text>
    </Space>
  )
}

export default function MultasReuniones() {
  const { guardar } = useAcciones()
  const [aPagar, setAPagar] = useState(null)
  const [detalleId, setDetalleId] = useState(null)
  const [aAnular, setAAnular] = useState(null)
  const { data: detalle } = useApi(detalleId ? `/multas/${detalleId}` : null)

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Finanzas de socios" />
      <SubMenu items={MENU_FINANZAS} />
      <Card>
        <Tabs items={[
          { key: 'multas', label: 'Multas', children: <ListaMultas onPagar={setAPagar} onDetalle={setDetalleId} /> },
          { key: 'pagos', label: 'Pagos', children: <ListaPagos onAnular={setAAnular} /> },
        ]} />
      </Card>

      <Drawer open={Boolean(detalleId)} onClose={() => setDetalleId(null)} width={540} title="Detalle de la multa">
        {detalle && (
          <Space direction="vertical" style={{ width: '100%' }}>
            <Descriptions column={1} size="small" bordered items={[
              { label: 'Socio', children: socioTexto(detalle) },
              { label: 'Reunión', children: reunionTexto(detalle) },
              { label: 'Fecha de la reunión', children: formatearFecha(detalle.fecha_reunion) },
              { label: 'Multa agregada el', children: formatearFecha(detalle.fecha_registro) },
              { label: 'Monto', children: bs(detalle.monto_inicial) },
              { label: 'Pagado', children: bs(detalle.monto_pagado) },
              { label: 'Saldo', children: <strong>{bs(detalle.saldo_pendiente)}</strong> },
              { label: 'Estado', children: detalle.anulado
                ? `Anulada: ${detalle.motivo_anulacion}`
                : <Estado valor={detalle.estado} mapa={ESTADOS_MULTA} /> },
            ]} />
            <Table rowKey="id" size="small" pagination={false} dataSource={detalle.pagos} onRow={estilosAnulado}
              locale={{ emptyText: 'Sin pagos todavía.' }} columns={[
                { title: 'Fecha', dataIndex: 'fecha_pago', render: formatearFecha },
                { title: 'Método', dataIndex: 'metodo_pago', render: metodoTexto },
                { title: 'Monto', dataIndex: 'monto', render: bs, align: 'right' },
              ]} />
          </Space>
        )}
      </Drawer>
      <FormModal
        abierto={Boolean(aPagar)}
        titulo="Registrar pago de multa"
        textoOk="Guardar pago"
        antes={aPagar && (
          <Typography.Paragraph>
            {socioTexto(aPagar)} · {aPagar.concepto}<br />Saldo: <strong>{bs(aPagar.saldo_pendiente)}</strong>
          </Typography.Paragraph>
        )}
        iniciales={{ metodo_pago: 'efectivo', monto: aPagar?.saldo_pendiente || '' }}
        campos={[
          { name: 'monto', label: 'Monto', tipo: 'monto', ancho: 12, ayuda: 'Puede ser un pago parcial.' },
          { name: 'fecha_pago', label: 'Fecha', tipo: 'fecha', noFutura: true, ancho: 12 },
          { name: 'metodo_pago', label: 'Método', tipo: 'select', opciones: METODOS_PAGO, ancho: 12 },
          { name: 'comprobante', label: 'N.º de recibo', opcional: true, max: 50, ancho: 12 },
          { name: 'observaciones', label: 'Observaciones', tipo: 'textarea', opcional: true, max: 300, filas: 2 },
        ]}
        validar={(v, ctx) => {
          if (aPagar && Number(String(v.monto).replace(',', '.')) > Number(aPagar.saldo_pendiente)) {
            ctx.addIssue({ code: 'custom', path: ['monto'], message: `No puede superar el saldo (${bs(aPagar.saldo_pendiente)}).` })
          }
        }}
        onCerrar={() => setAPagar(null)}
        onEnviar={async (v) => {
          await guardar(() => api.post(`/multas/${aPagar.id}/pagos`, v), 'Pago registrado.')
          setAPagar(null)
        }}
      />
      <ModalAnular
        abierto={Boolean(aAnular)}
        titulo="Anular pago"
        descripcion={aAnular && `${socioTexto(aAnular)} · ${bs(aAnular.monto)} · ${formatearFecha(aAnular.fecha_pago)}`}
        efectos="El monto vuelve al saldo de la multa."
        onCancelar={() => setAAnular(null)}
        onConfirmar={async (motivo) => {
          await guardar(() => api.post(`/multas/pagos/${aAnular.id}/anular`, { motivo }), 'Pago anulado.')
          setAAnular(null)
        }}
      />
    </Space>
  )
}
