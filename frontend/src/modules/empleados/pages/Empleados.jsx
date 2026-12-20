import { useState } from 'react'
import { Button, Card, Col, DatePicker, Row, Space, Table, Tag, Tabs } from 'antd'
import { PlusOutlined } from '@ant-design/icons'
import dayjs from 'dayjs'

import FormModal from '../../../components/FormModal'
import ModalAnular from '../../../components/ModalAnular'
import Puede from '../../../auth/Puede'
import { BotonPDF, Dato, Encabezado, METODOS_PAGO, estilosAnulado } from '../../../components/Comunes'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { bs, formatearFecha, formatearPeriodo } from '../../../utils/formato'

const ESTADOS = {
  pendiente: { etiqueta: 'Pendiente', color: 'error' },
  parcial: { etiqueta: 'Parcial', color: 'warning' },
  pagado: { etiqueta: 'Pagado', color: 'success' },
}

function Salarios() {
  const [periodo, setPeriodo] = useState(dayjs().format('YYYY-MM'))
  const { data, isFetching } = useApi('/salarios', { periodo })
  const { guardar } = useAcciones()
  const [pagando, setPagando] = useState(null)
  const [aAnular, setAAnular] = useState(null)

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Space wrap>
        <DatePicker picker="month" format="MMMM YYYY" allowClear={false} value={dayjs(`${periodo}-01`)} onChange={(v) => setPeriodo(v.format('YYYY-MM'))} />
        <BotonPDF tipo="salarios" desde={`${periodo}-01`} hasta={dayjs(`${periodo}-01`).endOf('month').format('YYYY-MM-DD')} />
      </Space>
      <Row gutter={[16, 16]}>
        <Col xs={24} md={8}><Dato titulo="Planilla del mes" valor={bs(data?.planilla)} /></Col>
        <Col xs={24} md={8}><Dato titulo="Pagado" valor={bs(data?.pagado)} color="#237804" /></Col>
        <Col xs={24} md={8}><Dato titulo="Pendiente" valor={bs(data?.pendiente)} color="#ad6800" /></Col>
      </Row>
      <Card>
        <Table rowKey="empleado_id" dataSource={data?.datos} loading={isFetching} pagination={false} scroll={{ x: 800 }}
          expandable={{
            rowExpandable: (f) => f.pagos.length > 0,
            expandedRowRender: (f) => (
              <Table rowKey="id" size="small" pagination={false} dataSource={f.pagos} onRow={estilosAnulado} columns={[
                { title: 'Fecha', dataIndex: 'fecha_pago', render: formatearFecha },
                { title: 'Tipo', dataIndex: 'tipo_pago', render: (t) => (t === 'anticipo' ? 'Anticipo' : 'Complementario') },
                { title: 'Método', dataIndex: 'metodo_pago' },
                { title: 'Monto', dataIndex: 'monto', render: bs, align: 'right' },
                { title: '', render: (_, p) => <Puede permiso="empleados.gestionar"><Button type="link" size="small" danger onClick={() => setAAnular(p)}>Anular</Button></Puede> },
              ]} />
            ),
          }}
          columns={[
            { title: 'Cargo', dataIndex: 'cargo' },
            { title: 'Nombre', dataIndex: 'nombre' },
            { title: 'Día de pago', dataIndex: 'dia_pago', render: (d, f) => (
              <Space size={4}>{d ? `Día ${d}` : '—'}{f.vence === 'hoy' && <Tag color="warning">Hoy</Tag>}{f.vence === 'vencido' && <Tag color="error">Vencido</Tag>}</Space>
            ) },
            { title: 'Salario', dataIndex: 'salario', render: bs, align: 'right' },
            { title: 'Pagado', dataIndex: 'pagado', render: bs, align: 'right' },
            { title: 'Saldo', dataIndex: 'saldo', render: (v) => <strong>{bs(v)}</strong>, align: 'right' },
            { title: 'Estado', dataIndex: 'estado', render: (e) => <Tag color={ESTADOS[e].color}>{ESTADOS[e].etiqueta}</Tag> },
            { title: '', render: (_, f) => f.estado !== 'pagado' && (
              <Puede permiso="empleados.gestionar"><Button size="small" type="primary" onClick={() => setPagando(f)}>Registrar pago</Button></Puede>
            ) },
          ]} />
        <p style={{ color: '#595959', fontSize: 13, margin: '12px 0 0' }}>Saldo pendiente = salario mensual − pagos del mes. Cada pago se registra también como gasto, una sola vez.</p>
      </Card>
      <FormModal abierto={Boolean(pagando)} titulo={`Pago de ${formatearPeriodo(periodo)} · ${pagando?.cargo}`} textoOk="Guardar pago"
        aviso={pagando && `${pagando.nombre} · salario ${bs(pagando.salario)} · saldo ${bs(pagando.saldo)}`}
        iniciales={{ tipo_pago: pagando?.pagos.length ? 'complementario' : 'anticipo', metodo_pago: 'efectivo', fecha_pago: dayjs() }}
        campos={[
          { name: 'tipo_pago', label: 'Tipo', tipo: 'radio', opciones: [{ value: 'anticipo', label: 'Anticipo' }, { value: 'complementario', label: 'Pago complementario' }] },
          { name: 'monto', label: 'Monto', tipo: 'monto', ancho: 12 },
          { name: 'fecha_pago', label: 'Fecha', tipo: 'fecha', ancho: 12 },
          { name: 'metodo_pago', label: 'Pago', tipo: 'select', opciones: METODOS_PAGO, ancho: 12 },
          { name: 'comprobante', label: 'Comprobante', opcional: true, max: 50, ancho: 12 },
        ]}
        onCerrar={() => setPagando(null)}
        onEnviar={async (v) => {
          await guardar(() => api.post(`/empleados/${pagando.empleado_id}/pagos`, { ...v, periodo }), 'Pago registrado.')
          setPagando(null)
        }} />
      <ModalAnular abierto={Boolean(aAnular)} titulo="Anular pago de salario"
        descripcion={aAnular && `${bs(aAnular.monto)} · ${formatearFecha(aAnular.fecha_pago)}`}
        efectos="Se anula también su gasto."
        onCancelar={() => setAAnular(null)}
        onConfirmar={async (motivo) => {
          await guardar(() => api.post(`/pagos-salarios/${aAnular.id}/anular`, { motivo }), 'Pago anulado.')
          setAAnular(null)
        }} />
    </Space>
  )
}

function ListaEmpleados() {
  const { data, isFetching } = useApi('/empleados', { estado: '' })
  const { guardar } = useAcciones()
  const [creando, setCreando] = useState(false)
  const [editando, setEditando] = useState(null)
  const [conPersona, setConPersona] = useState(false)

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Puede permiso="empleados.gestionar">
        <Space>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => { setConPersona(false); setCreando(true) }}>Nuevo empleado</Button>
          <Button onClick={() => { setConPersona(true); setCreando(true) }}>Empleado que ya está registrado (ej. socio)</Button>
        </Space>
      </Puede>
      <Card>
        <Table rowKey="id" dataSource={data?.datos} loading={isFetching} pagination={false} scroll={{ x: 700 }} columns={[
          { title: 'Cargo', dataIndex: 'cargo' },
          { title: 'Nombre', render: (_, e) => <span>{e.nombre} {e.es_socio && <Tag color="processing">también socio</Tag>}</span> },
          { title: 'CI', render: (_, e) => e.persona?.ci },
          { title: 'Salario', dataIndex: 'salario_mensual', render: bs, align: 'right' },
          { title: 'Día de pago', dataIndex: 'dia_pago', render: (d) => (d ? `Día ${d}` : '—'), align: 'right' },
          { title: 'Ingreso', dataIndex: 'fecha_ingreso', render: formatearFecha },
          { title: 'Estado', dataIndex: 'estado', render: (e) => <Tag color={e === 'activo' ? 'success' : 'default'}>{e === 'activo' ? 'Activo' : 'Retirado'}</Tag> },
          { title: '', render: (_, e) => <Puede permiso="empleados.gestionar"><Button type="link" size="small" onClick={() => setEditando(e)}>Editar</Button></Puede> },
        ]} />
      </Card>
      <FormModal abierto={creando} lateral titulo="Nuevo empleado" textoOk="Registrar"
        campos={[
          conPersona && { name: 'persona_id', label: 'Persona registrada', tipo: 'persona', excluir: 'es_empleado' },
          !conPersona && { name: 'nombres', label: 'Nombres', max: 80, ancho: 12 },
          !conPersona && { name: 'apellidos', label: 'Apellidos', max: 80, ancho: 12 },
          !conPersona && { name: 'ci', label: 'CI', min: 4, max: 20, ancho: 12 },
          !conPersona && { name: 'telefono', label: 'Teléfono', opcional: true, max: 20, ancho: 12 },
          { name: 'cargo', label: 'Cargo', min: 2, max: 80 },
          { name: 'salario_mensual', label: 'Salario mensual', tipo: 'monto', ancho: 12 },
          { name: 'dia_pago', label: 'Día de pago (1 a 31)', tipo: 'entero', ancho: 12 },
          { name: 'fecha_ingreso', label: 'Fecha de ingreso', tipo: 'fecha', ancho: 12 },
        ]}
        onCerrar={() => setCreando(false)}
        onEnviar={async (v) => {
          const datos = { cargo: v.cargo, salario_mensual: v.salario_mensual, dia_pago: v.dia_pago, fecha_ingreso: v.fecha_ingreso }
          if (conPersona) datos.persona_id = v.persona_id
          else datos.persona = { nombres: v.nombres, apellidos: v.apellidos, ci: v.ci, telefono: v.telefono || null }
          await guardar(() => api.post('/empleados', datos), 'Empleado registrado.')
          setCreando(false)
        }} />
      <FormModal abierto={Boolean(editando)} titulo={`Editar · ${editando?.nombre}`}
        aviso="Un aumento de salario rige para los pagos siguientes; los meses que ya tienen pagos conservan su salario."
        iniciales={{ cargo: editando?.cargo, salario_mensual: editando?.salario_mensual, dia_pago: editando?.dia_pago ?? '', estado: editando?.estado }}
        campos={[
          { name: 'cargo', label: 'Cargo', min: 2, max: 80 },
          { name: 'salario_mensual', label: 'Salario mensual', tipo: 'monto', ancho: 12 },
          { name: 'dia_pago', label: 'Día de pago (1 a 31)', tipo: 'entero', ancho: 12 },
          { name: 'estado', label: 'Estado', tipo: 'select', opciones: [{ value: 'activo', label: 'Activo' }, { value: 'retirado', label: 'Retirado' }], ancho: 12 },
        ]}
        onCerrar={() => setEditando(null)}
        onEnviar={async (v) => {
          await guardar(() => api.patch(`/empleados/${editando.id}`, v), 'Empleado actualizado.')
          setEditando(null)
        }} />
    </Space>
  )
}

export default function Empleados() {
  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Empleados y salarios" />
      <Tabs items={[
        { key: 'salarios', label: 'Salarios del mes', children: <Salarios /> },
        { key: 'empleados', label: 'Empleados', children: <ListaEmpleados /> },
      ]} />
    </Space>
  )
}
