import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Alert, Button, Card, Input, Select, Space, Table, Tag, Typography } from 'antd'
import { PlusOutlined } from '@ant-design/icons'

import Puede from '../../../auth/Puede'
import { useAuth } from '../../../auth/AuthContext'
import { mensajeDeError } from '../../../api/cliente'
import { useSocios } from '../api'
import { ESTADOS_SOCIO, OPCIONES_ESTADO } from '../constantes'
import SocioFormDrawer from '../components/SocioFormDrawer'

const POR_PAGINA = 20

export default function SociosLista() {
  const { puede } = useAuth()
  const navigate = useNavigate()
  const completo = puede('socios.detalle')
  const [creando, setCreando] = useState(false)

  // Los filtros viven en la URL: se pueden compartir y sobreviven al botón "atrás".
  const [params, setParams] = useSearchParams()
  const filtros = {
    buscar: params.get('buscar') || undefined,
    estado: params.get('estado') ?? 'activo',
    habilitado: params.get('habilitado') || undefined,
    pagina: Number(params.get('pagina') || 1),
    por_pagina: POR_PAGINA,
  }
  const cambiarFiltro = (clave, valor) => {
    const siguientes = new URLSearchParams(params)
    if (valor === undefined || valor === null) siguientes.delete(clave)
    else siguientes.set(clave, valor)
    if (clave !== 'pagina') siguientes.delete('pagina')
    setParams(siguientes, { replace: true })
  }

  const { data, isFetching, error } = useSocios({ ...filtros, estado: filtros.estado || undefined })

  const columnas = [
    { title: 'N.º', dataIndex: 'numero_socio', width: 80 },
    { title: 'Nombre', dataIndex: 'nombre', render: (nombre, s) => (completo ? <Link to={`/socios/${s.id}`}>{nombre}</Link> : nombre) },
    completo && { title: 'CI', dataIndex: 'ci', width: 140 },
    {
      title: 'Estado',
      dataIndex: 'estado',
      width: 120,
      render: (e) => <Tag color={ESTADOS_SOCIO[e]?.color}>{ESTADOS_SOCIO[e]?.etiqueta}</Tag>,
    },
    completo && {
      title: 'Habilitado',
      dataIndex: 'habilitado',
      width: 120,
      render: (h) => (h ? 'Sí' : <Tag color="warning">No</Tag>),
    },
    completo && {
      title: 'Acciones',
      key: 'acciones',
      width: 110,
      render: (_, s) => <Link to={`/socios/${s.id}`}>Ver ficha</Link>,
    },
  ].filter(Boolean)

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <Typography.Title level={3} style={{ margin: 0 }}>Socios</Typography.Title>
        <Puede permiso="socios.gestionar">
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreando(true)}>Nuevo socio</Button>
        </Puede>
      </div>

      <Card>
        <Space wrap size={12} style={{ marginBottom: 16 }}>
          <Input.Search
            allowClear
            placeholder="Nombre, CI o número de socio"
            defaultValue={filtros.buscar}
            onSearch={(v) => cambiarFiltro('buscar', v || undefined)}
            style={{ width: 280 }}
            aria-label="Buscar socio"
          />
          <Select
            value={filtros.estado}
            onChange={(v) => cambiarFiltro('estado', v)}
            options={[...OPCIONES_ESTADO.map((o) => ({ ...o, label: `${o.label}s` })), { value: '', label: 'Todos' }]}
            style={{ width: 150 }}
            aria-label="Estado"
          />
          {completo && (
            <Select
              value={filtros.habilitado ?? ''}
              onChange={(v) => cambiarFiltro('habilitado', v || undefined)}
              options={[
                { value: '', label: 'Habilitados y no habilitados' },
                { value: 'true', label: 'Solo habilitados' },
                { value: 'false', label: 'Solo no habilitados' },
              ]}
              style={{ width: 230 }}
              aria-label="Habilitado para dividendos"
            />
          )}
        </Space>

        {error && <Alert type="error" showIcon message={mensajeDeError(error)} style={{ marginBottom: 16 }} />}

        <Table
          rowKey="id"
          columns={columnas}
          dataSource={data?.datos}
          loading={isFetching}
          scroll={{ x: 640 }}
          locale={{ emptyText: 'No hay socios con estos filtros.' }}
          pagination={{
            current: filtros.pagina,
            pageSize: POR_PAGINA,
            total: data?.total,
            showSizeChanger: false,
            showTotal: (total, [desde, hasta]) => `${desde}–${hasta} de ${total} socios`,
            onChange: (pagina) => cambiarFiltro('pagina', String(pagina)),
          }}
        />
      </Card>

      <SocioFormDrawer
        abierto={creando}
        onCerrar={() => setCreando(false)}
        onGuardado={(socio) => {
          setCreando(false)
          navigate(`/socios/${socio.id}`)
        }}
      />
    </Space>
  )
}
