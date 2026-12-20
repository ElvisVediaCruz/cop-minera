import { useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Controller, useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { Alert, Button, Card, Form, Input, Typography } from 'antd'
import { LockOutlined, UserOutlined } from '@ant-design/icons'

import { useAuth } from '../../../auth/AuthContext'
import { erroresDeCampos, mensajeDeError } from '../../../api/cliente'
import { loginSchema } from '../schemas'

export default function Login() {
  const { usuario, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [errorGeneral, setErrorGeneral] = useState(null)

  const { control, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm({
    resolver: zodResolver(loginSchema),
    defaultValues: { nombre_usuario: '', password: '' },
  })

  if (usuario) return <Navigate to="/" replace />

  const enviar = async ({ nombre_usuario, password }) => {
    setErrorGeneral(null)
    try {
      const u = await login(nombre_usuario, password)
      const destino = u.debe_cambiar_password ? '/perfil' : (location.state?.desde?.pathname || '/')
      navigate(destino, { replace: true })
    } catch (error) {
      const campos = erroresDeCampos(error)
      Object.entries(campos).forEach(([campo, mensaje]) => setError(campo, { message: mensaje }))
      if (!Object.keys(campos).length) setErrorGeneral(mensajeDeError(error))
    }
  }

  return (
    <main
      style={{
        minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center',
        padding: '48px 16px', background: '#f5f5f5',
      }}
    >
      <Card style={{ width: '100%', maxWidth: 400 }} styles={{ body: { padding: '40px 32px' } }}>
        <div style={{ textAlign: 'center', marginBottom: 24 }}>
          <div
            style={{
              width: 56, height: 56, borderRadius: 12, background: '#1677ff', color: '#fff', fontSize: 24,
              fontWeight: 700, display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 12px',
            }}
          >
            A
          </div>
          <Typography.Title level={4} style={{ margin: 0 }}>Cooperativa minera El Azulejo R.L.</Typography.Title>
          <Typography.Text type="secondary">Sistema de gestión</Typography.Text>
        </div>

        {errorGeneral && <Alert type="error" showIcon message={errorGeneral} style={{ marginBottom: 16 }} />}

        <Form layout="vertical" onFinish={handleSubmit(enviar)} requiredMark={false}>
          <Form.Item
            label="Usuario"
            htmlFor="nombre_usuario"
            validateStatus={errors.nombre_usuario ? 'error' : ''}
            help={errors.nombre_usuario?.message}
          >
            <Controller
              name="nombre_usuario"
              control={control}
              render={({ field }) => (
                <Input {...field} id="nombre_usuario" size="large" prefix={<UserOutlined />}
                  placeholder="nombre de usuario" autoComplete="username" autoFocus />
              )}
            />
          </Form.Item>
          <Form.Item
            label="Contraseña"
            htmlFor="password"
            validateStatus={errors.password ? 'error' : ''}
            help={errors.password?.message}
          >
            <Controller
              name="password"
              control={control}
              render={({ field }) => (
                <Input.Password {...field} id="password" size="large" prefix={<LockOutlined />}
                  autoComplete="current-password" />
              )}
            />
          </Form.Item>
          <Button type="primary" htmlType="submit" size="large" block loading={isSubmitting}>
            Ingresar
          </Button>
        </Form>

        <Typography.Paragraph type="secondary" style={{ textAlign: 'center', margin: '24px 0 0', fontSize: 13 }}>
          ¿Olvidó su contraseña? Pídale al presidente que la restablezca.
        </Typography.Paragraph>
      </Card>
    </main>
  )
}
