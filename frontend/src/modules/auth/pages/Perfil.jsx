import { Controller, useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { Alert, App, Button, Card, Form, Input, Typography } from 'antd'
import { useNavigate } from 'react-router-dom'

import { useAuth } from '../../../auth/AuthContext'
import { api, erroresDeCampos, mensajeDeError } from '../../../api/cliente'
import { cambiarPasswordSchema } from '../schemas'

const CAMPOS = [
  { nombre: 'password_actual', etiqueta: 'Contraseña actual', autocompletar: 'current-password' },
  { nombre: 'password_nueva', etiqueta: 'Contraseña nueva', autocompletar: 'new-password' },
  { nombre: 'confirmacion', etiqueta: 'Repita la contraseña nueva', autocompletar: 'new-password' },
]

export default function Perfil() {
  const { usuario, recargarUsuario } = useAuth()
  const { message } = App.useApp()
  const navigate = useNavigate()

  const { control, handleSubmit, setError, reset, formState: { errors, isSubmitting } } = useForm({
    resolver: zodResolver(cambiarPasswordSchema),
    defaultValues: { password_actual: '', password_nueva: '', confirmacion: '' },
  })

  const enviar = async ({ password_actual, password_nueva }) => {
    try {
      await api.post('/auth/cambiar-password', { password_actual, password_nueva })
      const obligatorio = usuario.debe_cambiar_password
      await recargarUsuario()
      reset()
      message.success('Contraseña actualizada.')
      if (obligatorio) navigate('/', { replace: true })
    } catch (error) {
      const campos = erroresDeCampos(error)
      const conocidos = Object.entries(campos).filter(([c]) => CAMPOS.some((f) => f.nombre === c))
      conocidos.forEach(([campo, mensaje]) => setError(campo, { message: mensaje }))
      if (!conocidos.length) message.error(mensajeDeError(error))
    }
  }

  return (
    <div style={{ maxWidth: 480 }}>
      <Typography.Title level={3} style={{ marginTop: 0 }}>Cambiar contraseña</Typography.Title>
      {usuario.debe_cambiar_password && (
        <Alert
          type="warning"
          showIcon
          style={{ marginBottom: 16 }}
          message="Debe cambiar su contraseña temporal antes de continuar."
        />
      )}
      <Card>
        <Form layout="vertical" onFinish={handleSubmit(enviar)} requiredMark={false}>
          {CAMPOS.map((c) => (
            <Form.Item
              key={c.nombre}
              label={c.etiqueta}
              htmlFor={c.nombre}
              validateStatus={errors[c.nombre] ? 'error' : ''}
              help={errors[c.nombre]?.message}
            >
              <Controller
                name={c.nombre}
                control={control}
                render={({ field }) => <Input.Password {...field} id={c.nombre} autoComplete={c.autocompletar} />}
              />
            </Form.Item>
          ))}
          <Typography.Paragraph type="secondary" style={{ fontSize: 13 }}>
            Mínimo 8 caracteres.
          </Typography.Paragraph>
          <Button type="primary" htmlType="submit" loading={isSubmitting}>Guardar contraseña</Button>
        </Form>
      </Card>
    </div>
  )
}
