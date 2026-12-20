import { useState } from 'react'
import { Alert, Button, Card, Input, Select, Space, Switch, Table, Tag, Tooltip } from 'antd'
import { PlusOutlined } from '@ant-design/icons'

import FormModal from '../../../components/FormModal'
import Puede from '../../../auth/Puede'
import { BotonPDF, Encabezado, SubMenu } from '../../../components/Comunes'
import { api } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { numero } from '../../../utils/formato'

export const MENU_INVENTARIO = [
  { ruta: '/inventario/existencias', etiqueta: 'Existencias' },
  { ruta: '/inventario/movimientos', etiqueta: 'Movimientos' },
  { ruta: '/inventario/salida', etiqueta: 'Registrar salida', permiso: ['inventario.salida', 'inventario.gestionar'] },
]

export const CATEGORIAS = [
  { value: 'material', label: 'Material' },
  { value: 'herramienta', label: 'Herramienta' },
  { value: 'insumo', label: 'Insumo' },
  { value: 'repuesto', label: 'Repuesto' },
  { value: 'combustible', label: 'Combustible' },
]

export function EtiquetaAgotamiento({ estimacion }) {
  const { nivel_alerta: nivel, dias_estimados_restantes: dias, metodo } = estimacion
  if (nivel === 'critica') return <Tag color="error">{dias != null ? `aprox. ${dias} días` : 'bajo el mínimo'}</Tag>
  if (nivel === 'preventiva') return <Tag color="warning">aprox. {dias} días</Tag>
  if (dias != null) return <span>aprox. {dias} días</span>
  return <Tooltip title={metodo === 'stock_minimo' ? 'Todavía no hay suficiente historial de consumo' : 'Sin consumo reciente'}><span style={{ color: '#595959' }}>—</span></Tooltip>
}

const CAMPOS = [
  { name: 'codigo', label: 'Código', max: 20, ancho: 8 },
  { name: 'nombre', label: 'Nombre', min: 2, max: 120, ancho: 16 },
  { name: 'categoria', label: 'Categoría', tipo: 'select', opciones: CATEGORIAS, ancho: 12 },
  { name: 'unidad_medida', label: 'Unidad de medida', placeholder: 'unid., kg, L, m', max: 20, ancho: 12 },
  { name: 'stock_minimo', label: 'Stock mínimo', tipo: 'cantidad', permitirCero: true, ancho: 12 },
  { name: 'ubicacion', label: 'Ubicación', opcional: true, max: 100, ancho: 12 },
  { name: 'descripcion', label: 'Descripción', tipo: 'textarea', opcional: true, max: 300, filas: 2 },
]

export default function Existencias() {
  const [filtros, setFiltros] = useState({})
  const { data, isFetching } = useApi('/productos', filtros)
  const { data: alertas } = useApi('/alertas-inventario')
  const { guardar } = useAcciones()
  const [editando, setEditando] = useState(null)
  const [ajustando, setAjustando] = useState(null)

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Inventario" acciones={<>
        <BotonPDF tipo="inventario" />
        <Puede permiso="inventario.gestionar"><Button type="primary" icon={<PlusOutlined />} onClick={() => setEditando({})}>Nuevo producto</Button></Puede>
      </>} />
      <SubMenu items={MENU_INVENTARIO} />
      {alertas?.datos?.length > 0 && (
        <Alert type="error" showIcon message={`${alertas.datos.length} material(es) por agotarse: ${alertas.datos.map((a) => a.producto.nombre).join(', ')}.`}
          description="Las fechas son aproximadas y se calculan con el consumo reciente." />
      )}
      <Card>
        <Space wrap style={{ marginBottom: 16 }}>
          <Input.Search allowClear placeholder="Código o nombre" style={{ width: 240 }} onSearch={(v) => setFiltros((f) => ({ ...f, buscar: v || undefined }))} />
          <Select allowClear placeholder="Categoría" style={{ width: 160 }} options={CATEGORIAS} onChange={(v) => setFiltros((f) => ({ ...f, categoria: v }))} />
          <Space><Switch size="small" onChange={(v) => setFiltros((f) => ({ ...f, bajo_minimo: v || undefined }))} /> Solo con alerta</Space>
        </Space>
        <Table rowKey="id" dataSource={data?.datos} loading={isFetching} pagination={{ pageSize: 30 }} scroll={{ x: 900 }} columns={[
          { title: 'Código', dataIndex: 'codigo', width: 100 },
          { title: 'Producto', dataIndex: 'nombre' },
          { title: 'Categoría', dataIndex: 'categoria', render: (c) => CATEGORIAS.find((x) => x.value === c)?.label, width: 120 },
          { title: 'Stock', render: (_, p) => `${numero(p.stock_actual)} ${p.unidad_medida}`, align: 'right', width: 130 },
          { title: 'Mínimo', render: (_, p) => numero(p.stock_minimo), align: 'right', width: 100 },
          { title: 'Consumo diario', render: (_, p) => (p.estimacion.consumo_promedio_diario ? numero(p.estimacion.consumo_promedio_diario) : 'sin historial'), align: 'right', width: 130 },
          { title: 'Se agota en', render: (_, p) => <EtiquetaAgotamiento estimacion={p.estimacion} />, width: 140 },
          { title: '', width: 150, render: (_, p) => (
            <Puede permiso="inventario.gestionar">
              <Space size={0}>
                <Button type="link" size="small" onClick={() => setEditando(p)}>Editar</Button>
                <Button type="link" size="small" onClick={() => setAjustando(p)}>Ajuste</Button>
              </Space>
            </Puede>
          ) },
        ]} />
        <p style={{ color: '#595959', fontSize: 13, margin: 0 }}>El stock no se edita a mano: cambia con las compras, las salidas y los ajustes con motivo.</p>
      </Card>

      <FormModal abierto={Boolean(editando)} titulo={editando?.id ? `Editar ${editando.codigo}` : 'Nuevo producto'}
        iniciales={editando?.id ? { ...editando, ubicacion: editando.ubicacion || '', descripcion: editando.descripcion || '' } : { categoria: 'material' }}
        campos={CAMPOS.map((c) => (c.name === 'codigo' && editando?.id ? { ...c, deshabilitado: true } : c))}
        onCerrar={() => setEditando(null)}
        onEnviar={async (v) => {
          const { codigo, ...resto } = v
          const datos = Object.fromEntries(Object.entries(resto).filter(([k]) => CAMPOS.some((c) => c.name === k)))
          await guardar(() => (editando.id ? api.patch(`/productos/${editando.id}`, datos) : api.post('/productos', { codigo, ...datos })), 'Producto guardado.')
          setEditando(null)
        }} />
      <FormModal abierto={Boolean(ajustando)} titulo={`Ajuste de ${ajustando?.nombre}`} textoOk="Registrar ajuste"
        aviso={ajustando && `Stock actual: ${numero(ajustando.stock_actual)} ${ajustando.unidad_medida}. Use un número negativo para faltantes.`}
        campos={[
          { name: 'cantidad', label: 'Cantidad (+ suma, − resta)', tipo: 'cantidadSigno', unidad: ajustando?.unidad_medida },
          { name: 'motivo', label: 'Motivo', tipo: 'textarea', min: 3, max: 200, placeholder: 'Ej.: conteo físico' },
        ]}
        onCerrar={() => setAjustando(null)}
        onEnviar={async (v) => {
          await guardar(() => api.post('/movimientos/ajustes', { ...v, producto_id: ajustando.id }), 'Ajuste registrado.')
          setAjustando(null)
        }} />
    </Space>
  )
}
