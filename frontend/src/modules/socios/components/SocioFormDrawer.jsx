import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { Alert, App, Button, Col, DatePicker, Divider, Drawer, Form, Input, Row, Select, Space, Switch } from 'antd'

import CampoForm from '../../../components/CampoForm'
import { erroresDeCampos, mensajeDeError } from '../../../api/cliente'
import { aDayjs, aFechaApi } from '../../../utils/formato'
import { obtenerSiguienteNumero, useGuardarSocio } from '../api'
import { OPCIONES_ESTADO } from '../constantes'
import { socioSchema } from '../schemas'

const VACIO = {
  nombres: '', apellidos: '', ci: '', fecha_nacimiento: null, telefono: '',
  numero_socio: '', fecha_ingreso: null, estado: 'activo', habilitado: true, observaciones: '',
}

function valoresDe(socio) {
  if (!socio) return VACIO
  const p = socio.persona
  return {
    nombres: p.nombres, apellidos: p.apellidos, ci: p.ci, fecha_nacimiento: aDayjs(p.fecha_nacimiento),
    telefono: p.telefono || '',
    numero_socio: socio.numero_socio, fecha_ingreso: aDayjs(socio.fecha_ingreso), estado: socio.estado,
    habilitado: socio.habilitado, observaciones: socio.observaciones || '',
  }
}

/** Formulario lateral para registrar un socio nuevo o modificar uno existente (`socio`). */
export default function SocioFormDrawer({ abierto, socio, onCerrar, onGuardado }) {
  const editando = Boolean(socio)
  const { message } = App.useApp()
  const guardar = useGuardarSocio(socio?.id)
  const [personaExistente, setPersonaExistente] = useState(null)
  const [errorGeneral, setErrorGeneral] = useState(null)

  const { control, handleSubmit, reset, setError, setValue, watch, formState: { errors } } = useForm({
    resolver: zodResolver(socioSchema),
    defaultValues: VACIO,
  })
  const estado = watch('estado')

  useEffect(() => {
    if (!abierto) return
    reset(valoresDe(socio))
    setPersonaExistente(null)
    setErrorGeneral(null)
    if (!socio) obtenerSiguienteNumero().then((n) => setValue('numero_socio', n)).catch(() => {})
  }, [abierto, socio, reset, setValue])

  const enviar = async (v, personaId) => {
    setErrorGeneral(null)
    const persona = {
      nombres: v.nombres, apellidos: v.apellidos, ci: v.ci, fecha_nacimiento: aFechaApi(v.fecha_nacimiento),
      telefono: v.telefono,
    }
    const comunes = {
      numero_socio: v.numero_socio, fecha_ingreso: aFechaApi(v.fecha_ingreso), estado: v.estado,
      observaciones: v.observaciones,
    }
    const datos = editando
      ? { ...comunes, persona }
      : { ...comunes, habilitado: v.estado === 'activo' && v.habilitado, ...(personaId ? { persona_id: personaId } : { persona }) }

    try {
      const resultado = await guardar.mutateAsync(datos)
      message.success(editando ? 'Datos del socio actualizados.' : `Socio N.º ${resultado.numero_socio} registrado.`)
      onGuardado?.(resultado)
    } catch (error) {
      const detalles = erroresDeCampos(error)
      if (detalles.persona_existente) {
        setPersonaExistente(detalles.persona_existente)
        return
      }
      const conocidos = Object.entries(detalles).filter(([campo]) => campo.replace('persona.', '') in VACIO)
      conocidos.forEach(([campo, msg]) => setError(campo.replace('persona.', ''), { message: msg }))
      if (!conocidos.length) setErrorGeneral(detalles.cuerpo || mensajeDeError(error))
    }
  }

  const props = { control, errors }

  return (
    <Drawer
      open={abierto}
      onClose={onCerrar}
      width={560}
      title={editando ? `Editar socio N.º ${socio.numero_socio}` : 'Nuevo socio'}
      destroyOnClose
      footer={
        <Space style={{ display: 'flex', justifyContent: 'flex-end' }}>
          <Button onClick={onCerrar}>Cancelar</Button>
          <Button type="primary" loading={guardar.isPending} onClick={handleSubmit((v) => enviar(v))}>
            {editando ? 'Guardar cambios' : 'Registrar socio'}
          </Button>
        </Space>
      }
    >
      {errorGeneral && <Alert type="error" showIcon message={errorGeneral} style={{ marginBottom: 16 }} />}
      {personaExistente && (
        <Alert
          type={personaExistente.es_socio ? 'error' : 'info'}
          showIcon
          style={{ marginBottom: 16 }}
          message={
            personaExistente.es_socio
              ? `${personaExistente.nombre} ya está registrado como socio.`
              : `Ya hay una persona registrada con este CI: ${personaExistente.nombre}.`
          }
          description={!personaExistente.es_socio && '¿Desea registrar a esa persona como socio, con sus datos ya guardados?'}
          action={
            !personaExistente.es_socio && (
              <Button size="small" type="primary" loading={guardar.isPending}
                onClick={handleSubmit((v) => enviar(v, personaExistente.id))}>
                Registrarla como socio
              </Button>
            )
          }
        />
      )}

      <Form layout="vertical" requiredMark={false} component="div">
        <Divider orientation="left" plain style={{ marginTop: 0 }}>Datos personales</Divider>
        <Row gutter={16}>
          <Col span={12}>
            <CampoForm {...props} name="nombres" label="Nombres">{(f) => <Input {...f} />}</CampoForm>
          </Col>
          <Col span={12}>
            <CampoForm {...props} name="apellidos" label="Apellidos">{(f) => <Input {...f} />}</CampoForm>
          </Col>
          <Col span={12}>
            <CampoForm {...props} name="ci" label="CI">{(f) => <Input {...f} placeholder="4567123 o 4567123-1A" />}</CampoForm>
          </Col>
          <Col span={12}>
            <CampoForm {...props} name="fecha_nacimiento" label="Fecha de nacimiento">
              {(f) => <DatePicker {...f} format="DD/MM/YYYY" style={{ width: '100%' }} />}
            </CampoForm>
          </Col>
          <Col span={12}>
            <CampoForm {...props} name="telefono" label="Teléfono">{(f) => <Input {...f} />}</CampoForm>
          </Col>
        </Row>

        <Divider orientation="left" plain>Datos de socio</Divider>
        <Row gutter={16}>
          <Col span={12}>
            <CampoForm {...props} name="numero_socio" label="N.º de socio">{(f) => <Input {...f} />}</CampoForm>
          </Col>
          <Col span={12}>
            <CampoForm {...props} name="fecha_ingreso" label="Fecha de ingreso">
              {(f) => <DatePicker {...f} format="DD/MM/YYYY" style={{ width: '100%' }} />}
            </CampoForm>
          </Col>
          <Col span={12}>
            <CampoForm {...props} name="estado" label="Estado">
              {(f) => <Select {...f} options={OPCIONES_ESTADO} />}
            </CampoForm>
          </Col>
          {!editando && (
            <Col span={12}>
              <CampoForm {...props} name="habilitado" label="Habilitado para dividendos"
                extra={estado !== 'activo' ? 'Solo un socio activo puede estar habilitado.' : null}>
                {({ value, onChange, id }) => (
                  <Switch id={id} checked={value && estado === 'activo'} onChange={onChange}
                    disabled={estado !== 'activo'} checkedChildren="Sí" unCheckedChildren="No" />
                )}
              </CampoForm>
            </Col>
          )}
          <Col span={24}>
            <CampoForm {...props} name="observaciones" label={<span>Observaciones <i>(opcional)</i></span>}>
              {(f) => <Input.TextArea {...f} rows={3} maxLength={500} showCount />}
            </CampoForm>
          </Col>
        </Row>
        {editando && (
          <Alert type="info" showIcon message="La habilitación para dividendos se cambia desde la ficha, con un motivo." />
        )}
      </Form>
    </Drawer>
  )
}
