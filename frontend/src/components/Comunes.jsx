import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { App, Button, Card, Space, Statistic, Tabs, Tag, Typography } from 'antd'
import { FilePdfOutlined } from '@ant-design/icons'

import { abrirArchivo } from '../api/hooks'
import { mensajeDeError } from '../api/cliente'
import { useAuth } from '../auth/AuthContext'

/** Título de la página con acciones a la derecha. */
export function Encabezado({ titulo, subtitulo, acciones, etiqueta }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
      <div>
        <Space align="center">
          <Typography.Title level={3} style={{ margin: 0 }}>{titulo}</Typography.Title>
          {etiqueta}
        </Space>
        {subtitulo && <div><Typography.Text type="secondary">{subtitulo}</Typography.Text></div>}
      </div>
      {acciones && <Space wrap>{acciones}</Space>}
    </div>
  )
}

/** Pestañas que navegan entre las pantallas de un módulo. */
export function SubMenu({ items }) {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const { puede } = useAuth()
  const visibles = items.filter((i) => !i.permiso || (Array.isArray(i.permiso) ? i.permiso.some(puede) : puede(i.permiso)))
  const activa = [...visibles].sort((a, b) => b.ruta.length - a.ruta.length).find((i) => pathname.startsWith(i.ruta))
  return (
    <Tabs
      activeKey={activa?.ruta}
      onChange={(ruta) => navigate(ruta)}
      items={visibles.map((i) => ({ key: i.ruta, label: i.etiqueta }))}
      style={{ marginBottom: -8 }}
    />
  )
}

/** Tarjeta con una cifra destacada. */
export function Dato({ titulo, valor, pie, color, onClick }) {
  return (
    <Card size="small" hoverable={Boolean(onClick)} onClick={onClick} style={{ height: '100%' }}>
      <Statistic title={titulo} value={valor ?? '—'} valueStyle={{ color, fontSize: 24 }} />
      {pie && <Typography.Text type="secondary" style={{ fontSize: 13 }}>{pie}</Typography.Text>}
    </Card>
  )
}

/** Etiqueta de color a partir de un mapa { valor: { etiqueta, color } }. */
export function Estado({ valor, mapa }) {
  const item = mapa[valor] || { etiqueta: valor, color: 'default' }
  return <Tag color={item.color}>{item.etiqueta}</Tag>
}

/** Botón que genera y abre un reporte PDF. */
export function BotonPDF({ tipo, desde, hasta, texto = 'Descargar PDF' }) {
  const { message } = App.useApp()
  const [cargando, setCargando] = useState(false)
  const generar = async () => {
    setCargando(true)
    try {
      await abrirArchivo(`/reportes/${tipo}`, { desde, hasta })
    } catch (e) {
      message.error(mensajeDeError(e))
    } finally {
      setCargando(false)
    }
  }
  return <Button icon={<FilePdfOutlined />} loading={cargando} onClick={generar}>{texto}</Button>
}

export const estilosAnulado = (fila) => ({ style: fila.anulado ? { color: '#737373', textDecoration: 'line-through' } : undefined })

export const METODOS_PAGO = [
  { value: 'efectivo', label: 'Efectivo' },
  { value: 'transferencia', label: 'Transferencia' },
  { value: 'qr', label: 'QR' },
]
