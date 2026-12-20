import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Button, Card, Select, Space, Table, Tag } from 'antd'
import { PlusOutlined } from '@ant-design/icons'

import FormModal from '../../../components/FormModal'
import Puede from '../../../auth/Puede'
import { BotonPDF, Encabezado } from '../../../components/Comunes'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { formatearFecha } from '../../../utils/formato'

export const TIPOS_ACTIVIDAD = [
  { value: 'reunion', label: 'Reunión · falta Bs 150' },
  { value: 'congreso', label: 'Congreso · falta Bs 500' },
  { value: 'ampliado', label: 'Ampliado · falta Bs 300' },
]

export default function Asistencia() {
  const navigate = useNavigate()
  const [filtros, setFiltros] = useState({})
  const { data, isFetching } = useApi('/reuniones', filtros)
  const { data: config } = useApi('/configuracion')
  const { guardar } = useAcciones()
  const [creando, setCreando] = useState(false)

  const tipos = config ? [
    { value: 'reunion', label: `Reunión · falta Bs ${Number(config.descuento_falta_reunion)}` },
    { value: 'congreso', label: `Congreso · falta Bs ${Number(config.descuento_falta_congreso)}` },
    { value: 'ampliado', label: `Ampliado · falta Bs ${Number(config.descuento_falta_ampliado)}` },
  ] : TIPOS_ACTIVIDAD

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Reuniones, congresos y ampliados" acciones={<>
        <BotonPDF tipo="asistencia" />
        <Puede permiso="asistencia.gestionar">
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreando(true)}>Nueva actividad</Button>
        </Puede>
      </>} />
      <Card>
        <Space wrap style={{ marginBottom: 16 }}>
          <Select allowClear placeholder="Tipo" style={{ width: 160 }} onChange={(v) => setFiltros((f) => ({ ...f, tipo_actividad: v }))}
            options={[{ value: 'reunion', label: 'Reunión' }, { value: 'congreso', label: 'Congreso' }, { value: 'ampliado', label: 'Ampliado' }]} />
          <Select allowClear placeholder="Estado" style={{ width: 160 }} onChange={(v) => setFiltros((f) => ({ ...f, estado: v }))}
            options={[{ value: 'abierta', label: 'Abiertas' }, { value: 'cerrada', label: 'Cerradas' }]} />
        </Space>
        <Table rowKey="id" dataSource={data?.datos} loading={isFetching} scroll={{ x: 800 }}
          onRow={(r) => ({ onClick: () => navigate(`/asistencia/${r.id}`), style: { cursor: 'pointer' } })}
          columns={[
            { title: 'Actividad', dataIndex: 'titulo', render: (t, r) => <Link to={`/asistencia/${r.id}`}>{t}</Link> },
            { title: 'Tipo', dataIndex: 'tipo_etiqueta', width: 110 },
            { title: 'Fecha', render: (_, r) => `${formatearFecha(r.fecha)} ${r.hora_inicio}`, width: 150 },
            { title: 'Estado', render: (_, r) => (
              <Space size={4}>
                <Tag color={r.estado === 'abierta' ? 'processing' : 'default'}>{r.estado === 'abierta' ? 'Abierta' : 'Cerrada'}</Tag>
                {r.veces_reabierta > 0 && <Tag>reabierta {r.veces_reabierta} vez/veces</Tag>}
              </Space>
            ), width: 230 },
            { title: 'Presentes', render: (_, r) => r.conteo.presente, align: 'right', width: 100 },
            { title: 'Atrasos', render: (_, r) => r.conteo.atraso, align: 'right', width: 90 },
            { title: 'Faltas', render: (_, r) => r.conteo.falta, align: 'right', width: 80 },
            { title: 'Sin registro', render: (_, r) => r.conteo.sin_registro, align: 'right', width: 110 },
          ]} />
      </Card>

      <FormModal abierto={creando} lateral titulo="Nueva actividad" textoOk="Crear y abrir lista"
        aviso="Al crearla se arma la lista con todos los socios activos."
        iniciales={{ tipo_actividad: 'reunion' }}
        campos={[
          { name: 'tipo_actividad', label: 'Tipo', tipo: 'select', opciones: tipos },
          { name: 'titulo', label: 'Título', placeholder: 'Ej.: Reunión ordinaria', min: 3, max: 120 },
          { name: 'descripcion', label: 'Descripción', tipo: 'textarea', opcional: true, max: 500, filas: 2 },
          { name: 'fecha', label: 'Fecha', tipo: 'fecha', ancho: 12 },
          { name: 'hora_inicio', label: 'Hora de inicio', tipo: 'hora', ancho: 12 },
          { name: 'hora_cierre_automatico', label: 'Cierre automático', tipo: 'hora', opcional: true,
            ayuda: 'A esa hora la lista se cierra sola y quien siga sin registro queda con falta.' },
        ]}
        onCerrar={() => setCreando(false)}
        onEnviar={async (v) => {
          const reunion = await guardar(() => api.post('/reuniones', v), 'Actividad creada.')
          setCreando(false)
          navigate(`/asistencia/${reunion.id}`)
        }} />
    </Space>
  )
}
