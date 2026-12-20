import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { App, Button, DatePicker, Form, Input, Modal, Select, Space, Switch, Table, Tag, Typography, Upload } from 'antd'
import { DownloadOutlined, EyeOutlined, UploadOutlined } from '@ant-design/icons'

import CampoForm from '../../../components/CampoForm'
import ModalAnular from '../../../components/ModalAnular'
import Puede from '../../../auth/Puede'
import { erroresDeCampos, mensajeDeError } from '../../../api/cliente'
import { aFechaApi, formatearBytes, formatearFecha, formatearFechaHora } from '../../../utils/formato'
import { abrirDocumento, useAnularDocumento, useDocumentos, useSubirDocumento } from '../api'
import { OPCIONES_TIPO_DOCUMENTO, TIPOS_DOCUMENTO } from '../constantes'
import { documentoSchema } from '../schemas'

const MAX_BYTES = 10 * 1024 * 1024
const VACIO = { tipo_documento: undefined, fecha_emision: null, observaciones: '', archivo: null }

function ModalSubir({ abierto, socioId, onCerrar }) {
  const { message } = App.useApp()
  const subir = useSubirDocumento(socioId)
  const { control, handleSubmit, reset, setError, formState: { errors } } = useForm({
    resolver: zodResolver(documentoSchema),
    defaultValues: VACIO,
  })

  const cerrar = () => {
    reset(VACIO)
    onCerrar()
  }

  const enviar = async (v) => {
    try {
      await subir.mutateAsync({ ...v, fecha_emision: aFechaApi(v.fecha_emision) })
      message.success('Documento subido.')
      cerrar()
    } catch (e) {
      const detalles = erroresDeCampos(e)
      Object.entries(detalles).forEach(([campo, msg]) => setError(campo, { message: msg }))
      if (!Object.keys(detalles).length) message.error(mensajeDeError(e))
    }
  }

  const props = { control, errors }
  return (
    <Modal open={abierto} title="Subir documento" okText="Subir" cancelText="Cancelar"
      okButtonProps={{ loading: subir.isPending }} onOk={handleSubmit(enviar)} onCancel={cerrar} destroyOnClose>
      <Form layout="vertical" component="div">
        <CampoForm {...props} name="tipo_documento" label="Tipo de documento">
          {(f) => <Select {...f} options={OPCIONES_TIPO_DOCUMENTO} placeholder="Elija el tipo" />}
        </CampoForm>
        <CampoForm {...props} name="fecha_emision" label="Fecha de emisión">
          {(f) => <DatePicker {...f} format="DD/MM/YYYY" style={{ width: '100%' }} />}
        </CampoForm>
        <CampoForm {...props} name="observaciones" label={<span>Observaciones <i>(opcional)</i></span>}>
          {(f) => <Input.TextArea {...f} rows={2} maxLength={300} />}
        </CampoForm>
        <CampoForm {...props} name="archivo" label="Archivo" extra="PDF, JPG o PNG de hasta 10 MB.">
          {({ value, onChange }) => (
            <Upload
              accept=".pdf,.jpg,.jpeg,.png"
              maxCount={1}
              fileList={value ? [{ uid: '1', name: value.name, status: 'done' }] : []}
              beforeUpload={(archivo) => {
                if (archivo.size > MAX_BYTES) {
                  setError('archivo', { message: 'El archivo supera los 10 MB.' })
                } else {
                  onChange(archivo)
                }
                return false
              }}
              onRemove={() => onChange(null)}
            >
              <Button icon={<UploadOutlined />}>Elegir archivo</Button>
            </Upload>
          )}
        </CampoForm>
      </Form>
    </Modal>
  )
}

export default function DocumentosSocio({ socioId }) {
  const { message } = App.useApp()
  const [verAnulados, setVerAnulados] = useState(false)
  const [subiendo, setSubiendo] = useState(false)
  const [aAnular, setAAnular] = useState(null)
  const { data: documentos = [], isLoading } = useDocumentos(socioId, verAnulados)
  const anular = useAnularDocumento(socioId)

  const abrir = (doc, descargar) => abrirDocumento(doc, descargar).catch((e) => message.error(mensajeDeError(e)))

  const columnas = [
    {
      title: 'Tipo',
      dataIndex: 'tipo_documento',
      render: (tipo, doc) => (
        <Space>
          {TIPOS_DOCUMENTO[tipo] || tipo}
          {doc.anulado && <Tag>Anulado</Tag>}
        </Space>
      ),
    },
    { title: 'Archivo', dataIndex: 'nombre_archivo', ellipsis: true },
    { title: 'Emisión', dataIndex: 'fecha_emision', render: formatearFecha, width: 110 },
    { title: 'Tamaño', dataIndex: 'tamano_bytes', render: formatearBytes, width: 90, align: 'right' },
    { title: 'Subido', dataIndex: 'creado_en', render: formatearFechaHora, width: 150 },
    {
      title: 'Acciones',
      key: 'acciones',
      width: 220,
      render: (_, doc) => (
        <Space size="small">
          <Button size="small" type="link" icon={<EyeOutlined />} onClick={() => abrir(doc, false)}>Ver</Button>
          <Button size="small" type="link" icon={<DownloadOutlined />} onClick={() => abrir(doc, true)}>Descargar</Button>
          {!doc.anulado && (
            <Puede permiso="socios.gestionar">
              <Button size="small" type="link" danger onClick={() => setAAnular(doc)}>Anular</Button>
            </Puede>
          )}
        </Space>
      ),
    },
  ]

  return (
    <>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12, gap: 12, flexWrap: 'wrap' }}>
        <Space>
          <Switch size="small" checked={verAnulados} onChange={setVerAnulados} id="ver-anulados" />
          <label htmlFor="ver-anulados">Ver anulados</label>
        </Space>
        <Puede permiso="socios.gestionar">
          <Button type="primary" icon={<UploadOutlined />} onClick={() => setSubiendo(true)}>Subir documento</Button>
        </Puede>
      </div>
      <Table
        rowKey="id"
        size="middle"
        loading={isLoading}
        columns={columnas}
        dataSource={documentos}
        pagination={false}
        scroll={{ x: 760 }}
        locale={{ emptyText: 'Este socio todavía no tiene documentos.' }}
        onRow={(doc) => ({ style: doc.anulado ? { color: '#737373', textDecoration: 'line-through' } : undefined })}
      />
      <Typography.Paragraph type="secondary" style={{ fontSize: 13, marginTop: 12 }}>
        Los documentos no se borran: si se subió uno equivocado, se anula y queda en el historial.
      </Typography.Paragraph>

      <ModalSubir abierto={subiendo} socioId={socioId} onCerrar={() => setSubiendo(false)} />
      <ModalAnular
        abierto={Boolean(aAnular)}
        titulo="Anular documento"
        descripcion={aAnular && `${TIPOS_DOCUMENTO[aAnular.tipo_documento]} · ${aAnular.nombre_archivo}`}
        onCancelar={() => setAAnular(null)}
        onConfirmar={async (motivo) => {
          await anular.mutateAsync({ id: aAnular.id, motivo })
          message.success('Documento anulado.')
          setAAnular(null)
        }}
      />
    </>
  )
}
