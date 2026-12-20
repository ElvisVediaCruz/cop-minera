import { Button, Result } from 'antd'
import { useNavigate } from 'react-router-dom'

export default function NoEncontrada() {
  const navigate = useNavigate()
  return (
    <Result
      status="404"
      title="Página no encontrada"
      subTitle="La dirección no existe."
      extra={<Button type="primary" onClick={() => navigate('/')}>Volver al inicio</Button>}
    />
  )
}
