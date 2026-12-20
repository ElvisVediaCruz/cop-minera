import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Alert, Avatar, Breadcrumb, Button, Card, Descriptions, Result, Skeleton, Space, Tabs, Tag, Typography } from 'antd'
import { EditOutlined } from '@ant-design/icons'

import Puede from '../../../auth/Puede'
import { useAuth } from '../../../auth/AuthContext'
import { mensajeDeError } from '../../../api/cliente'
import { formatearFecha, formatearFechaHora, iniciales } from '../../../utils/formato'
import { useSocio } from '../api'
import { ESTADOS_SOCIO } from '../constantes'
import DocumentosSocio from '../components/DocumentosSocio'
import HabilitacionModal from '../components/HabilitacionModal'
import { AsistenciaSocio, DividendosSocio, EstadoCuenta } from '../components/PestanasFinancieras'
import SocioFormDrawer from '../components/SocioFormDrawer'


function DatosPersonales({ socio }) {
  const p = socio.persona
  return (
    <Descriptions column={{ xs: 1, md: 2 }} bordered size="small">
      <Descriptions.Item label="Nombres">{p.nombres}</Descriptions.Item>
      <Descriptions.Item label="Apellidos">{p.apellidos}</Descriptions.Item>
      <Descriptions.Item label="CI">{p.ci}</Descriptions.Item>
      <Descriptions.Item label="Fecha de nacimiento">{formatearFecha(p.fecha_nacimiento)}</Descriptions.Item>
      <Descriptions.Item label="Teléfono">{p.telefono || '—'}</Descriptions.Item>
      <Descriptions.Item label="N.º de socio">{socio.numero_socio}</Descriptions.Item>
      <Descriptions.Item label="Fecha de ingreso">{formatearFecha(socio.fecha_ingreso)}</Descriptions.Item>
      <Descriptions.Item label="Habilitación" span={2}>
        {socio.habilitado ? 'Habilitado' : 'No habilitado'}
        {socio.motivo_habilitacion && <Typography.Text type="secondary"> · {socio.motivo_habilitacion}</Typography.Text>}
      </Descriptions.Item>
      <Descriptions.Item label="Observaciones" span={2}>{socio.observaciones || '—'}</Descriptions.Item>
      <Descriptions.Item label="Última modificación" span={2}>{formatearFechaHora(socio.actualizado_en)}</Descriptions.Item>
    </Descriptions>
  )
}

export default function FichaSocio() {
  const { id } = useParams()
  const { puede } = useAuth()
  const { data: socio, isLoading, error } = useSocio(id)
  const [editando, setEditando] = useState(false)
  const [cambiandoHabilitacion, setCambiandoHabilitacion] = useState(false)

  if (isLoading) return <Card><Skeleton active /></Card>
  if (error) {
    return error.response?.status === 404
      ? <Result status="404" title="Socio no encontrado" extra={<Link to="/socios">Volver a la lista</Link>} />
      : <Alert type="error" showIcon message={mensajeDeError(error)} />
  }

  const estado = ESTADOS_SOCIO[socio.estado]
  const completo = puede('socios.detalle')

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Breadcrumb items={[{ title: <Link to="/socios">Socios</Link> }, { title: `N.º ${socio.numero_socio}` }]} />

      <Card>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 16 }}>
          <Space size={16}>
            <Avatar size={56} style={{ background: '#e6f4ff', color: '#0958d9', fontSize: 20 }}>{iniciales(socio.nombre)}</Avatar>
            <div>
              <Typography.Title level={4} style={{ margin: 0 }}>{socio.nombre}</Typography.Title>
              <Typography.Text type="secondary">
                Socio N.º {socio.numero_socio}
                {completo && ` · CI ${socio.ci} · ingreso ${formatearFecha(socio.fecha_ingreso)}`}
              </Typography.Text>
            </div>
          </Space>
          <Space wrap>
            <Tag color={estado?.color}>{estado?.etiqueta}</Tag>
            {completo && (socio.habilitado
              ? <Tag color="processing">Habilitado para dividendos</Tag>
              : <Tag color="warning">No habilitado para dividendos</Tag>)}
            <Puede permiso="socios.gestionar">
              <Button onClick={() => setCambiandoHabilitacion(true)} disabled={!socio.habilitado && socio.estado !== 'activo'}>
                Cambiar habilitación
              </Button>
              <Button icon={<EditOutlined />} onClick={() => setEditando(true)}>Editar datos</Button>
            </Puede>
          </Space>
        </div>
      </Card>

      {completo ? (
        <Card styles={{ body: { paddingTop: 8 } }}>
          <Tabs
            items={[
              { key: 'datos', label: 'Datos personales', children: <DatosPersonales socio={socio} /> },
              { key: 'cuenta', label: 'Estado de cuenta', children: <EstadoCuenta socioId={socio.id} /> },
              { key: 'asistencia', label: 'Asistencia', children: <AsistenciaSocio socioId={socio.id} /> },
              { key: 'dividendos', label: 'Dividendos', children: <DividendosSocio socioId={socio.id} /> },
              { key: 'documentos', label: 'Documentos', children: <DocumentosSocio socioId={socio.id} /> },
            ]}
          />
        </Card>
      ) : (
        <Alert type="info" showIcon message="Su rol solo puede ver el número, el nombre y el estado del socio." />
      )}

      {completo && (
        <>
          <SocioFormDrawer abierto={editando} socio={socio} onCerrar={() => setEditando(false)} onGuardado={() => setEditando(false)} />
          <HabilitacionModal abierto={cambiandoHabilitacion} socio={socio} onCerrar={() => setCambiandoHabilitacion(false)} />
        </>
      )}
    </Space>
  )
}
