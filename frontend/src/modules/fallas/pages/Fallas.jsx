import { useState } from 'react'
import { Button, Card, Descriptions, Drawer, Segmented, Space, Table, Tag } from 'antd'
import { PlusOutlined } from '@ant-design/icons'

import FormModal from '../../../components/FormModal'
import ModalAnular from '../../../components/ModalAnular'
import Puede from '../../../auth/Puede'
import { BotonPDF, Encabezado, Estado } from '../../../components/Comunes'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { formatearFecha } from '../../../utils/formato'

const PRIORIDADES = {
  critica: { etiqueta: 'Crítica', color: 'red' },
  alta: { etiqueta: 'Alta', color: 'error' },
  media: { etiqueta: 'Media', color: 'warning' },
  baja: { etiqueta: 'Baja', color: 'default' },
}
const ESTADOS = {
  reportada: { etiqueta: 'Reportada', color: 'default' },
  en_reparacion: { etiqueta: 'En reparación', color: 'warning' },
  solucionada: { etiqueta: 'Solucionada', color: 'success' },
}
const EQUIPOS = [
  { value: 'maquinaria', label: 'Maquinaria' }, { value: 'molino', label: 'Molino' },
  { value: 'vehiculo', label: 'Vehículo' }, { value: 'otro', label: 'Otro' },
]

export default function Fallas() {
  const [estado, setEstado] = useState('abiertas')
  const { data, isFetching } = useApi('/fallas', { estado: estado || undefined })
  const { guardar } = useAcciones()
  const [reportando, setReportando] = useState(false)
  const [detalle, setDetalle] = useState(null)
  const [actualizando, setActualizando] = useState(null)
  const [aAnular, setAAnular] = useState(null)

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Fallas de maquinaria y molino" acciones={<>
        <BotonPDF tipo="maquinaria" desde="2020-01-01" />
        <Puede permiso="fallas.gestionar"><Button type="primary" icon={<PlusOutlined />} onClick={() => setReportando(true)}>Reportar falla</Button></Puede>
      </>} />
      <Card>
        <Segmented value={estado} onChange={setEstado} style={{ marginBottom: 16 }} options={[
          { value: 'abiertas', label: 'Abiertas' }, { value: 'solucionada', label: 'Solucionadas' }, { value: '', label: 'Todas' }]} />
        <Table rowKey="id" dataSource={data?.datos} loading={isFetching} pagination={{ pageSize: 20 }} scroll={{ x: 800 }}
          onRow={(f) => ({ onClick: () => setDetalle(f), style: { cursor: 'pointer' } })}
          columns={[
            { title: 'Reporte', dataIndex: 'fecha_reporte', render: formatearFecha, width: 110 },
            { title: 'Equipo', dataIndex: 'nombre_equipo' },
            { title: 'Falla', dataIndex: 'descripcion_falla', ellipsis: true },
            { title: 'Prioridad', dataIndex: 'prioridad', render: (p) => <Estado valor={p} mapa={PRIORIDADES} />, width: 110 },
            { title: 'Estado', dataIndex: 'estado', render: (e) => <Estado valor={e} mapa={ESTADOS} />, width: 140 },
          ]} />
      </Card>

      <Drawer open={Boolean(detalle)} onClose={() => setDetalle(null)} width={480} title={detalle && `${detalle.nombre_equipo} · ${ESTADOS[detalle.estado].etiqueta}`}>
        {detalle && (
          <Space direction="vertical" style={{ width: '100%' }}>
            <Descriptions column={1} bordered size="small" items={[
              { label: 'Tipo de equipo', children: EQUIPOS.find((e) => e.value === detalle.tipo_equipo)?.label },
              { label: 'Falla', children: detalle.descripcion_falla },
              { label: 'Prioridad', children: <Tag color={PRIORIDADES[detalle.prioridad].color}>{PRIORIDADES[detalle.prioridad].etiqueta}</Tag> },
              { label: 'Reportada', children: formatearFecha(detalle.fecha_reporte) },
              { label: 'Solución', children: detalle.solucion_aplicada || '—' },
              { label: 'Fecha de solución', children: formatearFecha(detalle.fecha_solucion) },
            ]} />
            <Puede permiso="fallas.gestionar">
              <Space>
                <Button type="primary" onClick={() => setActualizando(detalle)}>Actualizar estado</Button>
                <Button danger onClick={() => setAAnular(detalle)}>Anular reporte</Button>
              </Space>
            </Puede>
          </Space>
        )}
      </Drawer>

      <FormModal abierto={reportando} titulo="Reportar falla" textoOk="Reportar"
        iniciales={{ tipo_equipo: 'maquinaria', prioridad: 'media' }}
        campos={[
          { name: 'tipo_equipo', label: 'Tipo de equipo', tipo: 'select', opciones: EQUIPOS, ancho: 12 },
          { name: 'nombre_equipo', label: 'Equipo', min: 2, max: 100, placeholder: 'Ej.: Molino, Volqueta', ancho: 12 },
          { name: 'descripcion_falla', label: 'Descripción de la falla', tipo: 'textarea', min: 3, max: 500 },
          { name: 'prioridad', label: 'Prioridad', tipo: 'radio', opciones: Object.entries(PRIORIDADES).reverse().map(([value, p]) => ({ value, label: p.etiqueta })) },
        ]}
        onCerrar={() => setReportando(false)}
        onEnviar={async (v) => {
          await guardar(() => api.post('/fallas', v), 'Falla reportada.')
          setReportando(false)
        }} />
      <FormModal abierto={Boolean(actualizando)} titulo="Actualizar estado de la falla" textoOk="Guardar"
        iniciales={{ estado: actualizando?.estado === 'reportada' ? 'en_reparacion' : actualizando?.estado, solucion_aplicada: actualizando?.solucion_aplicada || '' }}
        campos={[
          { name: 'estado', label: 'Estado', tipo: 'radio', opciones: Object.entries(ESTADOS).map(([value, e]) => ({ value, label: e.etiqueta })) },
          { name: 'solucion_aplicada', label: 'Solución aplicada', tipo: 'textarea', opcional: true, max: 500, ayuda: 'Obligatoria al marcar como solucionada.' },
          { name: 'fecha_solucion', label: 'Fecha de solución', tipo: 'fecha', opcional: true, noFutura: true, mostrarSi: (v) => v.estado === 'solucionada' },
        ]}
        validar={(v, ctx) => {
          if (v.estado === 'solucionada' && !v.solucion_aplicada?.trim()) ctx.addIssue({ code: 'custom', path: ['solucion_aplicada'], message: 'Describa la solución aplicada.' })
        }}
        onCerrar={() => setActualizando(null)}
        onEnviar={async (v) => {
          await guardar(() => api.patch(`/fallas/${actualizando.id}/estado`, { ...v, solucion_aplicada: v.solucion_aplicada || null }), 'Estado actualizado.')
          setActualizando(null)
          setDetalle(null)
        }} />
      <ModalAnular abierto={Boolean(aAnular)} titulo="Anular reporte de falla"
        descripcion={aAnular && `${aAnular.nombre_equipo} · ${aAnular.descripcion_falla}`}
        onCancelar={() => setAAnular(null)}
        onConfirmar={async (motivo) => {
          await guardar(() => api.post(`/fallas/${aAnular.id}/anular`, { motivo }), 'Reporte anulado.')
          setAAnular(null)
          setDetalle(null)
        }} />
    </Space>
  )
}
