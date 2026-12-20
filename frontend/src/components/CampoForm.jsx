import { Controller } from 'react-hook-form'
import { Form } from 'antd'

/**
 * Une un campo de React Hook Form con un Form.Item de Ant Design:
 * muestra la etiqueta y el error del campo.
 *
 *   <CampoForm control={control} errors={errors} name="nombres" label="Nombres">
 *     {(field) => <Input {...field} />}
 *   </CampoForm>
 */
export default function CampoForm({ control, errors, name, label, children, extra, style }) {
  const error = errors?.[name]?.message
  return (
    <Form.Item label={label} htmlFor={name} validateStatus={error ? 'error' : ''} help={error} extra={extra} style={style}>
      <Controller name={name} control={control} render={({ field }) => children({ ...field, id: name })} />
    </Form.Item>
  )
}
