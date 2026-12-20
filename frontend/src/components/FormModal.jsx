import { useEffect, useMemo, useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { Alert, Button, Col, DatePicker, Drawer, Form, Input, Modal, Radio, Row, Select, Switch, TimePicker } from 'antd'
import dayjs from 'dayjs'
import { z } from 'zod'

import CampoForm from './CampoForm'
import { SelectorPersona, SelectorProducto, SelectorSocio } from './Selectores'
import { erroresDeCampos, mensajeDeError } from '../api/cliente'

const MONTO = /^\d{1,12}([.,]\d{1,2})?$/
const OBLIGATORIO = 'Este campo es obligatorio.'

/** Construye la validación de Zod a partir de la lista de campos. */
function esquemaDe(campos, validar) {
  const forma = {}
  for (const c of campos) {
    const req = !c.opcional
    let s
    switch (c.tipo) {
      case 'monto':
      case 'cantidad':
        s = z.string().trim()
          .refine((v) => !v || MONTO.test(v), 'Número inválido (máximo 2 decimales).')
          .refine((v) => !v || Number(v.replace(',', '.')) > 0 || c.permitirCero, 'Debe ser mayor a 0.')
        break
      case 'cantidadSigno':
        s = z.string().trim().refine((v) => !v || /^-?\d{1,12}([.,]\d{1,2})?$/.test(v), 'Número inválido.')
        break
      case 'entero':
        s = z.union([z.number(), z.string()]).refine((v) => v === '' || v == null || Number.isInteger(Number(v)), 'Debe ser un número entero.')
        break
      case 'switch':
        s = z.boolean()
        break
      case 'fecha':
      case 'periodo':
      case 'hora':
        s = z.any().nullable()
        if (c.noFutura) s = s.refine((v) => !v || !dayjs(v).isAfter(dayjs(), 'day'), 'La fecha no puede ser futura.')
        break
      default:
        s = z.any()
    }
    if (req && c.tipo !== 'switch') {
      s = s.refine((v) => v !== undefined && v !== null && v !== '', c.mensajeRequerido || OBLIGATORIO)
    }
    if (c.max) s = s.refine((v) => !v || String(v).length <= c.max, `Máximo ${c.max} caracteres.`)
    if (c.min) s = s.refine((v) => !v || String(v).trim().length >= c.min, `Al menos ${c.min} caracteres.`)
    forma[c.name] = s
  }
  let esquema = z.object(forma)
  if (validar) esquema = esquema.superRefine(validar)
  return esquema
}

/** Convierte los valores del formulario al formato de la API. */
function aApi(campos, valores) {
  const salida = { ...valores }
  for (const c of campos) {
    const v = valores[c.name]
    if (['monto', 'cantidad', 'cantidadSigno'].includes(c.tipo)) salida[c.name] = v ? String(v).replace(',', '.') : null
    if (c.tipo === 'fecha') salida[c.name] = v ? dayjs(v).format('YYYY-MM-DD') : null
    if (c.tipo === 'periodo') salida[c.name] = v ? dayjs(v).format('YYYY-MM') : null
    if (c.tipo === 'hora') salida[c.name] = v ? dayjs(v).format('HH:mm') : null
    if (c.tipo === 'entero') salida[c.name] = v === '' || v == null ? null : Number(v)
  }
  return salida
}

function Entrada({ campo, field, valores }) {
  const comunes = { ...field, placeholder: campo.placeholder, disabled: campo.deshabilitado, ...campo.props }
  if (campo.render) return campo.render(comunes, valores)
  switch (campo.tipo) {
    case 'textarea':
      return <Input.TextArea rows={campo.filas || 3} maxLength={campo.max} showCount={Boolean(campo.max)} {...comunes} />
    case 'password':
      return <Input.Password {...comunes} autoComplete="new-password" />
    case 'monto':
      return <Input {...comunes} inputMode="decimal" prefix="Bs" />
    case 'cantidad':
    case 'cantidadSigno':
      return <Input {...comunes} inputMode="decimal" suffix={campo.unidad} />
    case 'entero':
      return <Input {...comunes} inputMode="numeric" />
    case 'fecha':
      return <DatePicker {...comunes} format="DD/MM/YYYY" style={{ width: '100%' }} />
    case 'periodo':
      return <DatePicker {...comunes} picker="month" format="MMMM YYYY" style={{ width: '100%' }} />
    case 'hora':
      return <TimePicker {...comunes} format="HH:mm" minuteStep={1} style={{ width: '100%' }} needConfirm={false} />
    case 'select':
      return <Select {...comunes} options={campo.opciones} style={{ width: '100%' }} />
    case 'radio':
      return <Radio.Group {...comunes} options={campo.opciones} optionType="button" />
    case 'switch':
      return <Switch id={field.id} checked={field.value} onChange={field.onChange} disabled={campo.deshabilitado}
        checkedChildren="Sí" unCheckedChildren="No" />
    case 'socio':
      return <SelectorSocio {...comunes} etiquetaInicial={campo.etiquetaInicial} />
    case 'persona':
      return <SelectorPersona {...comunes} excluir={campo.excluir} />
    case 'producto':
      return <SelectorProducto {...comunes} categoria={campo.categoria} excluirCategoria={campo.excluirCategoria} />
    default:
      return <Input {...comunes} maxLength={campo.max} />
  }
}

/**
 * Formulario en ventana (o panel lateral con `lateral`) armado desde una lista de campos.
 * `onEnviar(valores)` debe devolver una promesa; si falla, se marcan los campos con los errores del servidor.
 */
export default function FormModal({
  abierto, titulo, campos, iniciales = {}, onEnviar, onCerrar, textoOk = 'Guardar', validar, lateral, ancho,
  aviso, antes, peligro,
}) {
  const [errorGeneral, setErrorGeneral] = useState(null)
  const [enviando, setEnviando] = useState(false)
  const visibles = campos.filter(Boolean)
  const esquema = useMemo(() => esquemaDe(visibles, validar), [visibles, validar])
  const vacios = Object.fromEntries(visibles.map((c) => [c.name, c.tipo === 'switch' ? false : (c.tipo === 'select' || c.tipo === 'socio' || c.tipo === 'persona' || c.tipo === 'producto' || ['fecha', 'periodo', 'hora'].includes(c.tipo) ? null : '')]))

  const { control, handleSubmit, reset, setError, watch, formState: { errors } } = useForm({
    resolver: zodResolver(esquema),
    defaultValues: { ...vacios, ...iniciales },
  })

  useEffect(() => {
    if (abierto) {
      reset({ ...vacios, ...iniciales })
      setErrorGeneral(null)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto])

  const valores = watch()

  const enviar = handleSubmit(async (v) => {
    setErrorGeneral(null)
    setEnviando(true)
    try {
      await onEnviar(aApi(visibles, v))
    } catch (error) {
      const detalles = erroresDeCampos(error)
      const nombres = visibles.map((c) => c.name)
      const conocidos = Object.entries(detalles).filter(([campo]) => nombres.includes(campo))
      conocidos.forEach(([campo, mensaje]) => setError(campo, { message: mensaje }))
      if (!conocidos.length) setErrorGeneral(detalles.cuerpo || mensajeDeError(error))
    } finally {
      setEnviando(false)
    }
  })

  const cuerpo = (
    <Form layout="vertical" component="div" requiredMark={false}>
      {aviso && <Alert type="info" showIcon message={aviso} style={{ marginBottom: 16 }} />}
      {errorGeneral && <Alert type="error" showIcon message={errorGeneral} style={{ marginBottom: 16 }} />}
      {antes}
      <Row gutter={16}>
        {visibles.map((campo) => {
          if (campo.mostrarSi && !campo.mostrarSi(valores)) return null
          const etiqueta = campo.opcional && campo.name === 'observaciones' ? <span>{campo.label} <i>(opcional)</i></span> : campo.label
          return (
            <Col key={campo.name} span={campo.ancho || 24}>
              <CampoForm control={control} errors={errors} name={campo.name} label={etiqueta} extra={campo.ayuda}>
                {(field) => <Entrada campo={campo} field={field} valores={valores} />}
              </CampoForm>
            </Col>
          )
        })}
      </Row>
    </Form>
  )

  if (lateral) {
    return (
      <Drawer open={abierto} title={titulo} onClose={onCerrar} width={ancho || 520} destroyOnClose
        footer={
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
            <Button onClick={onCerrar}>Cancelar</Button>
            <Button type="primary" danger={peligro} loading={enviando} onClick={enviar}>{textoOk}</Button>
          </div>
        }>
        {cuerpo}
      </Drawer>
    )
  }
  return (
    <Modal open={abierto} title={titulo} onCancel={onCerrar} onOk={enviar} okText={textoOk} cancelText="Cancelar"
      okButtonProps={{ loading: enviando, danger: peligro }} width={ancho || 520} destroyOnClose>
      {cuerpo}
    </Modal>
  )
}
