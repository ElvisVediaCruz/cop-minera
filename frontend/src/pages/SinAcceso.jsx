import { Button, Result } from 'antd'
import { useNavigate } from 'react-router-dom'

export default function SinAcceso() {
  const navigate = useNavigate()
  return (
    <Result
      status="403"
      title="No tiene acceso"
      subTitle="Su rol no tiene permiso para ver esta pantalla."
      extra={<Button type="primary" onClick={() => navigate('/')}>Volver al inicio</Button>}
    />
  )
}
