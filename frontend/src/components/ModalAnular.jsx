import { useState } from 'react'
import { Alert, Input, Modal, Typography } from 'antd'

/**
 * Ventana estándar para anular un registro: muestra qué se anula y exige un motivo.
 * `onConfirmar(motivo)` debe devolver una promesa; si falla, la ventana queda abierta.
 */
export default function ModalAnular({ abierto, titulo, descripcion, efectos, onConfirmar, onCancelar }) {
  const [motivo, setMotivo] = useState('')
  const [error, setError] = useState(null)
  const [enviando, setEnviando] = useState(false)

  const cerrar = () => {
    setMotivo('')
    setError(null)
    onCancelar()
  }

  const confirmar = async () => {
    if (motivo.trim().length < 3) {
      setError('Escriba el motivo (al menos 3 caracteres).')
      return
    }
    setEnviando(true)
    try {
      await onConfirmar(motivo.trim())
      setMotivo('')
      setError(null)
    } catch (e) {
      setError(e?.response?.data?.error?.detalles?.motivo || e?.response?.data?.error?.mensaje || 'No se pudo anular.')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <Modal
      open={abierto}
      title={titulo}
      okText="Anular"
      okButtonProps={{ danger: true, loading: enviando }}
      cancelText="Cancelar"
      onOk={confirmar}
      onCancel={cerrar}
      destroyOnClose
    >
      {descripcion && <Typography.Paragraph>{descripcion}</Typography.Paragraph>}
      {efectos && <Alert type="warning" showIcon message={efectos} style={{ marginBottom: 16 }} />}
      <Typography.Text strong>Motivo de la anulación</Typography.Text>
      <Input.TextArea
        rows={3}
        maxLength={300}
        showCount
        value={motivo}
        onChange={(e) => setMotivo(e.target.value)}
        status={error ? 'error' : ''}
        style={{ marginTop: 8 }}
        aria-label="Motivo de la anulación"
      />
      {error && <Typography.Text type="danger">{error}</Typography.Text>}
      <Typography.Paragraph type="secondary" style={{ marginTop: 12, marginBottom: 0, fontSize: 13 }}>
        El registro no se borra: queda marcado como anulado y la acción se guarda en la auditoría.
      </Typography.Paragraph>
    </Modal>
  )
}
