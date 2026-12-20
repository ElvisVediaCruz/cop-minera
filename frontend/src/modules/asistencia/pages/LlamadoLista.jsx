import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Alert, App, Breadcrumb, Button, Card, Col, Input, Modal, Row, Skeleton, Space, Table, Tag, TimePicker, Typography } from 'antd'
import dayjs from 'dayjs'

import FormModal from '../../../components/FormModal'
import { Dato, Encabezado } from '../../../components/Comunes'
import { api, erroresDeCampos, mensajeDeError } from '../../../api/cliente'
import { abrirArchivo, useAcciones, useApi } from '../../../api/hooks'
import { useAuth } from '../../../auth/AuthContext'
import { bs, formatearFecha } from '../../../utils/formato'

const ESTADOS = {
  sin_registro: { etiqueta: 'Sin registro', color: 'default' },
  presente: { etiqueta: 'Presente', color: 'success' },
  atraso: { etiqueta: 'Atraso', color: 'warning' },
  falta: { etiqueta: 'Falta', color: 'error' },
}

export default function LlamadoLista() {
  const { id } = useParams()
  const { puede } = useAuth()
  const { message, modal } = App.useApp()
  const { data: reunion, isLoading } = useApi(`/reuniones/${id}`)
  const { accion, guardar } = useAcciones()
  const [buscar, setBuscar] = useState('')
  const [horaManual, setHoraManual] = useState(null)
  const [justificando, setJustificando] = useState(null)
  const [sinCobro, setSinCobro] = useState(null)
  const [reabriendo, setReabriendo] = useState(false)
  const [motivoCambios, setMotivoCambios] = useState('')

  if (isLoading || !reunion) return <Card><Skeleton active /></Card>

  const gestiona = puede('asistencia.gestionar')
  const abierta = reunion.estado === 'abierta'
  const editable = gestiona && abierta
  const exigeMotivo = reunion.veces_reabierta > 0
  const motivo = exigeMotivo ? motivoCambios.trim() : undefined
  const termino = buscar.trim().toLowerCase()
  const filas = reunion.asistencias.filter((a) => !termino || `${a.numero_socio} ${a.nombre}`.toLowerCase().includes(termino))

  const marcar = async (socioId, estado) => {
    if (exigeMotivo && (!motivo || motivo.length < 3)) {
      message.warning('Esta lista ya fue cerrada antes: escriba arriba el motivo del cambio.')
      return
    }
    const hora = estado === 'presente' && horaManual ? horaManual.format('HH:mm') : undefined
    await accion(() => api.patch(`/reuniones/${id}/asistencias/${socioId}`, { estado, hora_llegada: hora, motivo }))
  }

  const cerrar = () => modal.confirm({
    title: 'Cerrar la lista',
    content: `Los ${reunion.conteo.sin_registro} socios sin registro pasarán a falta y se generarán las multas por falta sin justificar (${bs(reunion.monto_falta)} cada una). Los atrasos no se multan.`,
    okText: 'Cerrar lista',
    cancelText: 'Cancelar',
    onOk: async () => {
      const r = await accion(() => api.post(`/reuniones/${id}/cerrar`))
      if (r) message.success(`Lista cerrada: ${r.resultado_cierre.creadas} multa(s) creada(s), ${r.resultado_cierre.anuladas} anulada(s)${r.resultado_cierre.devoluciones ? `, ${r.resultado_cierre.devoluciones} devuelta(s) como comisión` : ''}.`)
    },
  })

  const columnas = [
    { title: 'N.º', dataIndex: 'numero_socio', width: 70 },
    { title: 'Socio', dataIndex: 'nombre' },
    { title: 'Llegada', render: (_, a) => (a.hora_llegada ? `${a.hora_llegada}${a.minutos_atraso ? ` (${a.minutos_atraso} min)` : ''}` : '—'), width: 130 },
    {
      title: 'Estado', width: 230,
      render: (_, a) => (
        <Space size={4} wrap>
          <Tag color={ESTADOS[a.estado_asistencia].color}>{ESTADOS[a.estado_asistencia].etiqueta}</Tag>
          {a.justificada && <Tag color="processing">Justificada</Tag>}
          {!a.cobrar_multa && <Tag title={a.motivo_no_cobro}>Sin multa</Tag>}
        </Space>
      ),
    },
    { title: 'Multa', dataIndex: 'multa', render: (d) => (d ? bs(d) : '—'), width: 110, align: 'right' },
    editable && {
      title: 'Acciones', width: 300,
      render: (_, a) => (
        <Space size={4} wrap>
          {a.estado_asistencia !== 'presente' && a.estado_asistencia !== 'atraso' && (
            <Button size="small" onClick={() => marcar(a.socio_id, 'presente')} style={{ color: '#237804', borderColor: '#b7eb8f' }}>Presente</Button>
          )}
          {a.estado_asistencia !== 'falta' && <Button size="small" danger onClick={() => marcar(a.socio_id, 'falta')}>Falta</Button>}
          {a.estado_asistencia === 'falta' && !a.justificada && <Button size="small" onClick={() => setJustificando(a)}>Justificar</Button>}
          {a.estado_asistencia === 'falta' && !a.justificada && (
            a.cobrar_multa
              ? <Button size="small" type="link" onClick={() => setSinCobro(a)}>No cobrar</Button>
              : <Button size="small" type="link" onClick={() => accion(() => api.patch(`/asistencias/${a.id}/cobro`, { cobrar_multa: true, motivo }))}>Cobrar</Button>
          )}
          {a.estado_asistencia !== 'sin_registro' && <Button size="small" type="link" onClick={() => marcar(a.socio_id, 'sin_registro')}>Deshacer</Button>}
        </Space>
      ),
    },
    !editable && {
      title: 'Certificado', width: 110,
      render: (_, a) => a.justificacion_id && (
        <Button size="small" type="link" onClick={() => abrirArchivo(`/justificaciones/${a.justificacion_id}/archivo`).catch((e) => message.error(mensajeDeError(e)))}>Ver</Button>
      ),
    },
  ].filter(Boolean)

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Breadcrumb items={[{ title: <Link to="/asistencia">Asistencia</Link> }, { title: reunion.titulo }]} />
      <Encabezado
        titulo={reunion.titulo}
        etiqueta={<Tag color={abierta ? 'processing' : 'default'}>{abierta ? 'Abierta' : 'Cerrada'}</Tag>}
        subtitulo={`${reunion.tipo_etiqueta} · ${formatearFecha(reunion.fecha)} · inicio ${reunion.hora_inicio} · tolerancia ${reunion.tolerancia_minutos} min · multa por falta ${bs(reunion.monto_falta)}`}
        acciones={gestiona && (abierta
          ? <Button type="primary" onClick={cerrar}>Cerrar lista</Button>
          : <Button onClick={() => setReabriendo(true)}>Reabrir lista</Button>)}
      />
      <Row gutter={[12, 12]}>
        <Col xs={12} md={6}><Dato titulo="Presentes" valor={reunion.conteo.presente} color="#237804" /></Col>
        <Col xs={12} md={6}><Dato titulo="Atrasos" valor={reunion.conteo.atraso} color="#ad6800" /></Col>
        <Col xs={12} md={6}><Dato titulo="Faltas" valor={reunion.conteo.falta} color="#cf1322" pie={`${reunion.conteo.justificadas} justificadas`} /></Col>
        <Col xs={12} md={6}><Dato titulo="Sin registro" valor={reunion.conteo.sin_registro} /></Col>
      </Row>
      {!gestiona && <Alert type="info" showIcon message="Vista de consulta: solo el secretario de actas modifica las listas." />}
      {editable && exigeMotivo && (
        <Alert type="warning" showIcon message="Esta lista ya fue cerrada antes. Cada cambio queda en la auditoría con este motivo:"
          description={<Input placeholder="Motivo de la corrección" value={motivoCambios} onChange={(e) => setMotivoCambios(e.target.value)} maxLength={300} />} />
      )}
      <Card>
        <Space wrap style={{ marginBottom: 16 }}>
          <Input.Search allowClear placeholder="Buscar socio o número" style={{ width: 260 }} onChange={(e) => setBuscar(e.target.value)} />
          {editable && (
            <Space>
              <Typography.Text type="secondary">Hora de llegada:</Typography.Text>
              <TimePicker format="HH:mm" value={horaManual} onChange={setHoraManual} placeholder="ahora" needConfirm={false} />
              <Typography.Text type="secondary" style={{ fontSize: 13 }}>Vacío = hora actual. El sistema decide si es atraso.</Typography.Text>
            </Space>
          )}
        </Space>
        <Table rowKey="id" columns={columnas} dataSource={filas} pagination={false} scroll={{ x: 900 }} size="middle" />
        {abierta && <Typography.Paragraph type="secondary" style={{ marginTop: 12, marginBottom: 0 }}>
          Mientras la lista está abierta nadie queda con falta automáticamente. Al cerrarla, quien siga sin registro pasa a falta.
        </Typography.Paragraph>}
      </Card>

      <FormModal abierto={Boolean(justificando)} titulo={`Justificar falta de ${justificando?.nombre}`} textoOk="Guardar"
        aviso="La justificación se hace con el certificado médico físico. Puede adjuntar un escaneo."
        iniciales={{ estado: 'aceptada', fecha_presentacion: dayjs() }}
        campos={[
          { name: 'estado', label: 'Resultado de la revisión', tipo: 'radio', opciones: [{ value: 'aceptada', label: 'Aceptada' }, { value: 'rechazada', label: 'Rechazada' }] },
          { name: 'fecha_presentacion', label: 'Fecha de presentación', tipo: 'fecha', noFutura: true },
          { name: 'observaciones', label: 'Observaciones', tipo: 'textarea', opcional: true, max: 300, filas: 2 },
          { name: 'archivo', label: 'Escaneo del certificado', opcional: true,
            render: (f) => <input type="file" accept=".pdf,.jpg,.jpeg,.png" onChange={(e) => f.onChange(e.target.files?.[0] || null)} aria-label="Archivo del certificado" /> },
        ]}
        onCerrar={() => setJustificando(null)}
        onEnviar={async (v) => {
          const datos = new FormData()
          datos.append('estado', v.estado)
          datos.append('fecha_presentacion', v.fecha_presentacion)
          datos.append('observaciones', v.observaciones || '')
          if (motivo) datos.append('motivo', motivo)
          if (v.archivo) datos.append('archivo', v.archivo)
          await guardar(() => api.post(`/asistencias/${justificando.id}/justificacion`, datos), 'Justificación registrada.')
          setJustificando(null)
        }} />
      <FormModal abierto={Boolean(sinCobro)} titulo={`No cobrar la multa de ${sinCobro?.nombre}`} textoOk="Guardar"
        campos={[{ name: 'motivo_no_cobro', label: '¿Por qué no se cobra?', tipo: 'textarea', min: 3, max: 300 }]}
        onCerrar={() => setSinCobro(null)}
        onEnviar={async (v) => {
          await guardar(() => api.patch(`/asistencias/${sinCobro.id}/cobro`, { cobrar_multa: false, motivo_no_cobro: v.motivo_no_cobro, motivo }), 'Guardado.')
          setSinCobro(null)
        }} />
      <FormModal abierto={reabriendo} titulo="Reabrir lista" textoOk="Reabrir"
        aviso="Al volver a cerrarla, el sistema corrige las multas. Si una multa que ya no corresponde tenía pagos, lo pagado se devuelve al socio como comisión."
        campos={[{ name: 'motivo', label: 'Motivo', tipo: 'textarea', min: 3, max: 300 }]}
        onCerrar={() => setReabriendo(false)}
        onEnviar={async (v) => {
          try {
            await guardar(() => api.post(`/reuniones/${id}/reabrir`, v), 'Lista reabierta.')
            setMotivoCambios(v.motivo)
            setReabriendo(false)
          } catch (e) {
            if (!Object.keys(erroresDeCampos(e)).length) message.error(mensajeDeError(e))
            throw e
          }
        }} />
    </Space>
  )
}
