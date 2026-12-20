import { useState } from 'react'
import { Card, Col, DatePicker, Row, Space, Typography } from 'antd'
import dayjs from 'dayjs'

import { BotonPDF, Encabezado } from '../../../components/Comunes'
import { useApi } from '../../../api/hooks'
import { aFechaApi } from '../../../utils/formato'

export default function Reportes() {
  const { data } = useApi('/reportes')
  const [rango, setRango] = useState([dayjs().startOf('month'), dayjs()])
  const desde = aFechaApi(rango[0])
  const hasta = aFechaApi(rango[1])

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Encabezado titulo="Reportes PDF" />
      <Card>
        <Space wrap>
          <Typography.Text>Rango de fechas:</Typography.Text>
          <DatePicker.RangePicker format="DD/MM/YYYY" value={rango} allowClear={false} onChange={setRango} />
          <Typography.Text type="secondary">Cada rol ve solo los reportes que puede consultar. Cada PDF indica quién lo generó y cuándo.</Typography.Text>
        </Space>
      </Card>
      <Row gutter={[16, 16]}>
        {(data?.datos || []).map((r) => (
          <Col xs={24} sm={12} lg={8} xl={6} key={r.tipo}>
            <Card title={r.titulo} style={{ height: '100%' }} actions={[<BotonPDF key="pdf" tipo={r.tipo} desde={desde} hasta={hasta} texto="Generar PDF" />]}>
              <Typography.Text type="secondary">{r.descripcion}</Typography.Text>
            </Card>
          </Col>
        ))}
      </Row>
    </Space>
  )
}
