import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { Alert, App, Button, Card, Col, Form, Input, Row, Skeleton, Space, Typography } from 'antd'

import CampoForm from '../../../components/CampoForm'
import { Encabezado, SubMenu } from '../../../components/Comunes'
import { api, erroresDeCampos, mensajeDeError } from '../../../api/cliente'
import { useAcciones, useApi } from '../../../api/hooks'
import { useAuth } from '../../../auth/AuthContext'
import { MENU_ADMIN } from '../menu'

const GRUPOS = [
  {
    titulo: 'Asistencia',
    campos: [
      ['descuento_falta_reunion', 'Multa por falta a reunión (Bs)'],
      ['descuento_falta_congreso', 'Multa por falta a congreso (Bs)'],
      ['descuento_falta_ampliado', 'Multa por falta a ampliado (Bs)'],
      ['tolerancia_minutos', 'Tolerancia (minutos)', true],
    ],
  },
  {
    titulo: 'Inventario y seguridad',
    campos: [
      ['dias_alerta_inventario', 'Avisar antes del agotamiento (días)', true],
      ['dias_ventana_consumo', 'Días para el consumo promedio', true],
      ['dias_minimos_historial', 'Días mínimos de historial', true],
      ['intentos_login_max', 'Intentos de ingreso antes del bloqueo', true],
    ],
  },
]

export default function Configuracion() {
  const { puede } = useAuth()
  const { message } = App.useApp()
  const { guardar } = useAcciones()
  const { data, isLoading } = useApi('/configuracion')
  const editable = puede('configuracion.gestionar')
  const { control, handleSubmit, reset, setError, formState: { errors, isSubmitting, dirtyFields } } = useForm()

  useEffect(() => {
    if (data) {
      reset(Object.fromEntries(Object.entries(data).map(([k, v]) => [k, v == null ? '' : String(v)])))
    }
  }, [data, reset])

  const enviar = handleSubmit(async (v) => {
    const cambios = {}
    Object.keys(dirtyFields).forEach((clave) => {
      const valor = v[clave]
      if (valor !== '') cambios[clave] = String(valor).replace(',', '.')
    })
    if (!Object.keys(cambios).length) {
      message.info('No hay cambios para guardar.')
      return
    }
    try {
      await guardar(() => api.patch('/configuracion', cambios), 'Configuración guardada.')
    } catch (e) {
      const detalles = erroresDeCampos(e)
      Object.entries(detalles).forEach(([campo, msg]) => setError(campo, { message: msg }))
      if (!Object.keys(detalles).length) message.error(mensajeDeError(e))
    }
  })

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Administración" />
      <SubMenu items={MENU_ADMIN} />
      <Alert type="info" showIcon message={editable
        ? 'Solo el presidente modifica estos valores. Cada cambio queda en la auditoría y no afecta a lo ya registrado.'
        : 'Vista de consulta: solo el presidente puede modificar la configuración.'} />
      {isLoading ? <Card><Skeleton active /></Card> : (
        <Form layout="vertical" component="div">
          <Row gutter={[16, 16]}>
            {GRUPOS.map((g) => (
              <Col xs={24} lg={12} key={g.titulo}>
                <Card title={g.titulo} style={{ height: '100%' }}>
                  {g.campos.map(([nombre, etiqueta]) => (
                    <CampoForm key={nombre} control={control} errors={errors} name={nombre} label={etiqueta}>
                      {(f) => <Input {...f} inputMode="decimal" disabled={!editable} />}
                    </CampoForm>
                  ))}
                </Card>
              </Col>
            ))}
          </Row>
        </Form>
      )}
      {editable && (
        <div style={{ textAlign: 'right' }}>
          <Typography.Text type="secondary" style={{ marginRight: 12 }}>Solo se guardan los valores modificados.</Typography.Text>
          <Button type="primary" loading={isSubmitting} onClick={enviar}>Guardar cambios</Button>
        </div>
      )}
    </Space>
  )
}
