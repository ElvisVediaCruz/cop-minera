import { useState } from 'react'
import { Alert, App, Input, Modal, Typography } from 'antd'

import { erroresDeCampos, mensajeDeError } from '../../../api/cliente'
import { useCambiarHabilitacion } from '../api'

export default function HabilitacionModal({ abierto, socio, onCerrar }) {
  const { message } = App.useApp()
  const cambiar = useCambiarHabilitacion(socio.id)
  const [motivo, setMotivo] = useState('')
  const [error, setError] = useState(null)
  const habilitar = !socio.habilitado

  const cerrar = () => {
    setMotivo('')
    setError(null)
    onCerrar()
  }

  const confirmar = async () => {
    if (motivo.trim().length < 3) {
      setError('Escriba el motivo (al menos 3 caracteres).')
      return
    }
    try {
      await cambiar.mutateAsync({ habilitado: habilitar, motivo: motivo.trim() })
      message.success(habilitar ? 'Socio habilitado para dividendos.' : 'Socio deshabilitado para dividendos.')
      cerrar()
    } catch (e) {
      setError(erroresDeCampos(e).motivo || mensajeDeError(e))
    }
  }

  return (
    <Modal
      open={abierto}
      title={habilitar ? 'Habilitar para dividendos' : 'Deshabilitar para dividendos'}
      okText={habilitar ? 'Habilitar' : 'Deshabilitar'}
      okButtonProps={{ danger: !habilitar, loading: cambiar.isPending }}
      cancelText="Cancelar"
      onOk={confirmar}
      onCancel={cerrar}
      destroyOnClose
    >
      <Typography.Paragraph>
        Socio N.º {socio.numero_socio} · <strong>{socio.nombre}</strong>
      </Typography.Paragraph>
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message={habilitar
          ? 'Podrá volver a ser marcado como trabajador de las semanas y recibir su parte del dividendo.'
          : 'Mientras siga deshabilitado no aparecerá en la lista de socios que trabajan cada semana, así que no recibirá dividendo.'}
      />
      <Typography.Text strong>Motivo</Typography.Text>
      <Input.TextArea
        rows={3}
        maxLength={300}
        showCount
        value={motivo}
        onChange={(e) => setMotivo(e.target.value)}
        status={error ? 'error' : ''}
        style={{ marginTop: 8 }}
        aria-label="Motivo"
      />
      {error && <Typography.Text type="danger">{error}</Typography.Text>}
    </Modal>
  )
}
