import { useEffect, useMemo, useState } from 'react'
import { Alert, Button, Checkbox, Col, DatePicker, Empty, Form, Input, Modal, Row, Select, Space, Typography } from 'antd'
import dayjs from 'dayjs'

import { api, erroresDeCampos, mensajeDeError } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { formatearFecha } from '../../../utils/formato'

const MONTO = /^\d{1,12}([.,]\d{1,2})?$/

/** Cierre de la semana: fecha de fin, gramos, quién entrega el oro y socios que trabajaron. */
export default function CerrarSemanaModal({ semana, onCerrar }) {
  const abierto = Boolean(semana)
  const { data } = useApi(abierto ? '/oro/entregadores' : null)
  const { guardar } = useAcciones()
  const [fecha, setFecha] = useState(dayjs())
  const [gramos, setGramos] = useState('')
  const [entregador, setEntregador] = useState(null)
  const [socios, setSocios] = useState([])
  const [buscar, setBuscar] = useState('')
  const [observaciones, setObservaciones] = useState('')
  const [errores, setErrores] = useState({})
  const [errorGeneral, setErrorGeneral] = useState(null)
  const [enviando, setEnviando] = useState(false)

  useEffect(() => {
    if (abierto) {
      setFecha(dayjs())
      setGramos('')
      setEntregador(null)
      setSocios([])
      setBuscar('')
      setObservaciones('')
      setErrores({})
      setErrorGeneral(null)
    }
  }, [abierto])

  const trabajadores = useMemo(() => (data?.socios || []).filter((s) => s.habilitado), [data])
  const visibles = trabajadores.filter((s) => s.nombre.toLowerCase().includes(buscar.trim().toLowerCase()))
  const opcionesEntregador = [
    { label: 'Socios', options: (data?.socios || []).map((s) => ({ value: `socio:${s.id}`, label: s.nombre })) },
    { label: 'Empleados', options: (data?.empleados || []).map((e) => ({ value: `empleado:${e.id}`, label: e.nombre })) },
  ]

  const enviar = async () => {
    const faltan = {}
    if (!fecha) faltan.fecha_fin = 'Indique la fecha de cierre.'
    if (!MONTO.test(gramos.trim()) || !(Number(gramos.replace(',', '.')) > 0)) faltan.gramos = 'Indique los gramos (máximo 2 decimales).'
    if (!entregador) faltan.entregado_por = 'Indique quién entrega el oro.'
    if (!socios.length) faltan.socios_ids = 'Marque al menos un socio.'
    setErrores(faltan)
    if (Object.keys(faltan).length) return
    const [tipo, id] = entregador.split(':')
    setEnviando(true)
    setErrorGeneral(null)
    try {
      const r = await guardar(() => api.post(`/semanas/${semana.id}/cerrar`, {
        fecha_fin: fecha.format('YYYY-MM-DD'), gramos: gramos.trim().replace(',', '.'), entregado_por: { tipo, id },
        socios_ids: socios, observaciones: observaciones.trim() || null,
      }), `Semana ${semana.numero} cerrada.`)
      if (r?.periodo_formado) {
        Modal.success({ title: `Se formó el periodo ${r.periodo_formado}`, content: 'Ya hay 4 semanas cerradas: quedaron agrupadas en un nuevo periodo.' })
      }
      onCerrar()
    } catch (e) {
      const detalles = erroresDeCampos(e)
      setErrores(detalles)
      if (!Object.keys(detalles).length) setErrorGeneral(mensajeDeError(e))
    } finally {
      setEnviando(false)
    }
  }

  const campo = (nombre) => ({ validateStatus: errores[nombre] ? 'error' : '', help: errores[nombre] })

  return (
    <Modal open={abierto} title={semana && `Cerrar la semana ${semana.numero}`} width={640} onCancel={onCerrar} destroyOnClose
      footer={[
        <Button key="c" onClick={onCerrar}>Cancelar</Button>,
        <Button key="ok" type="primary" loading={enviando} onClick={enviar}>Cerrar semana y registrar el oro</Button>,
      ]}>
      {semana && (
        <Typography.Paragraph type="secondary">Semana iniciada el {formatearFecha(semana.fecha_inicio)}. Al cerrarla queda disponible para la venta.</Typography.Paragraph>
      )}
      {errorGeneral && <Alert type="error" showIcon message={errorGeneral} style={{ marginBottom: 12 }} />}
      <Form layout="vertical" component="div">
        <Row gutter={12}>
          <Col xs={24} sm={12}>
            <Form.Item label="Fecha de cierre" {...campo('fecha_fin')}>
              <DatePicker value={fecha} onChange={setFecha} format="DD/MM/YYYY" allowClear={false} style={{ width: '100%' }}
                disabledDate={(d) => d.isAfter(dayjs(), 'day') || (semana && d.isBefore(dayjs(semana.fecha_inicio), 'day'))} />
            </Form.Item>
          </Col>
          <Col xs={24} sm={12}>
            <Form.Item label="Gramos de oro recibidos" {...campo('gramos')}>
              <Input inputMode="decimal" value={gramos} onChange={(e) => setGramos(e.target.value)} suffix="g" />
            </Form.Item>
          </Col>
        </Row>
        <Form.Item label="¿Quién entrega el oro?" {...campo('entregado_por')}>
          <Select value={entregador} onChange={setEntregador} options={opcionesEntregador} showSearch optionFilterProp="label"
            placeholder="Elija un socio o un empleado" />
        </Form.Item>
        <Form.Item label={`Socios que trabajaron esta semana (${socios.length} de ${trabajadores.length})`} {...campo('socios_ids')}
          extra="Solo ellos reciben el dividendo de esta semana. No aparecen los socios deshabilitados.">
          <Space style={{ marginBottom: 8 }} wrap>
            <Input.Search placeholder="Buscar socio" allowClear value={buscar} onChange={(e) => setBuscar(e.target.value)} style={{ width: 220 }} />
            <Button size="small" onClick={() => setSocios(trabajadores.map((s) => s.id))}>Marcar todos</Button>
            <Button size="small" onClick={() => setSocios([])}>Desmarcar todos</Button>
          </Space>
          <div style={{ maxHeight: 260, overflowY: 'auto', border: '1px solid #f0f0f0', borderRadius: 6, padding: 8 }}>
            {!visibles.length ? <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Sin socios" /> : (
              <Checkbox.Group value={socios} onChange={(v) => setSocios((prev) => [...prev.filter((id) => !visibles.some((s) => s.id === id)), ...v])}
                style={{ width: '100%' }}>
                <Row gutter={[8, 4]}>
                  {visibles.map((s) => <Col xs={24} sm={12} key={s.id}><Checkbox value={s.id}>{s.nombre}</Checkbox></Col>)}
                </Row>
              </Checkbox.Group>
            )}
          </div>
        </Form.Item>
        <Form.Item label="Observaciones (opcional)">
          <Input.TextArea rows={2} maxLength={300} value={observaciones} onChange={(e) => setObservaciones(e.target.value)} />
        </Form.Item>
      </Form>
    </Modal>
  )
}
