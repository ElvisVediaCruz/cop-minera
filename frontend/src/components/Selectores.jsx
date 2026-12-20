import { useEffect, useState } from 'react'
import { Select, Spin } from 'antd'

import { api } from '../api/cliente'

/** Select con búsqueda en el servidor. `cargar(texto)` devuelve [{ value, label }]. */
function SelectorRemoto({ value, onChange, cargar, placeholder, etiquetaInicial, ...resto }) {
  const [opciones, setOpciones] = useState([])
  const [cargando, setCargando] = useState(false)

  const buscar = async (texto) => {
    setCargando(true)
    try {
      setOpciones(await cargar(texto))
    } finally {
      setCargando(false)
    }
  }

  useEffect(() => {
    buscar('')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const conActual = value && etiquetaInicial && !opciones.some((o) => o.value === value)
    ? [{ value, label: etiquetaInicial }, ...opciones]
    : opciones

  return (
    <Select
      showSearch
      allowClear
      value={value || undefined}
      onChange={(v) => onChange(v ?? null)}
      filterOption={false}
      onSearch={buscar}
      options={conActual}
      placeholder={placeholder}
      notFoundContent={cargando ? <Spin size="small" /> : 'Sin resultados'}
      style={{ width: '100%' }}
      {...resto}
    />
  )
}

export function SelectorSocio(props) {
  return (
    <SelectorRemoto
      placeholder="Buscar socio por nombre, CI o número"
      cargar={(buscar) =>
        api.get('/socios', { params: { buscar, estado: 'activo', por_pagina: 30 } })
          .then((r) => r.data.datos.map((s) => ({ value: s.id, label: `${s.numero_socio} · ${s.nombre}` })))}
      {...props}
    />
  )
}

export function SelectorPersona({ excluir, ...props }) {
  return (
    <SelectorRemoto
      placeholder="Buscar persona registrada por nombre o CI"
      cargar={(buscar) =>
        api.get('/personas', { params: { buscar } }).then((r) => r.data.datos
          .filter((p) => !excluir || !p[excluir])
          .map((p) => ({
            value: p.id,
            label: `${p.nombre} · CI ${p.ci}${p.es_socio ? ' · socio' : ''}${p.es_empleado ? ' · empleado' : ''}`,
          })))}
      {...props}
    />
  )
}

export function SelectorProducto({ categoria, excluirCategoria, ...props }) {
  return (
    <SelectorRemoto
      placeholder="Buscar producto por código o nombre"
      cargar={(buscar) =>
        api.get('/productos', { params: { buscar, categoria } }).then((r) => r.data.datos
          .filter((p) => !excluirCategoria || p.categoria !== excluirCategoria)
          .map((p) => ({ value: p.id, label: `${p.codigo} · ${p.nombre} (${p.stock_actual} ${p.unidad_medida})`, producto: p })))}
      {...props}
    />
  )
}
