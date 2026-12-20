import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '../../api/cliente'

const claves = {
  todo: ['socios'],
  lista: (params) => ['socios', 'lista', params],
  detalle: (id) => ['socios', 'detalle', id],
  documentos: (id, incluirAnulados) => ['socios', 'documentos', id, incluirAnulados],
}

export function useSocios(params) {
  return useQuery({
    queryKey: claves.lista(params),
    queryFn: () => api.get('/socios', { params }).then((r) => r.data),
    placeholderData: keepPreviousData,
  })
}

export function useSocio(id) {
  return useQuery({
    queryKey: claves.detalle(id),
    queryFn: () => api.get(`/socios/${id}`).then((r) => r.data),
    enabled: Boolean(id),
  })
}

export function obtenerSiguienteNumero() {
  return api.get('/socios/siguiente-numero').then((r) => r.data.numero_socio)
}

/** Crea (sin id) o modifica (con id) un socio. */
export function useGuardarSocio(id) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (datos) => (id ? api.patch(`/socios/${id}`, datos) : api.post('/socios', datos)).then((r) => r.data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: claves.todo }),
  })
}

export function useCambiarHabilitacion(id) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (datos) => api.post(`/socios/${id}/habilitacion`, datos).then((r) => r.data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: claves.todo }),
  })
}

export function useDocumentos(socioId, incluirAnulados) {
  return useQuery({
    queryKey: claves.documentos(socioId, incluirAnulados),
    queryFn: () =>
      api
        .get(`/socios/${socioId}/documentos`, { params: { incluir_anulados: incluirAnulados || undefined } })
        .then((r) => r.data.datos),
  })
}

export function useSubirDocumento(socioId) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ archivo, tipo_documento, fecha_emision, observaciones }) => {
      const datos = new FormData()
      datos.append('archivo', archivo)
      datos.append('tipo_documento', tipo_documento)
      datos.append('fecha_emision', fecha_emision || '')
      datos.append('observaciones', observaciones || '')
      return api.post(`/socios/${socioId}/documentos`, datos).then((r) => r.data)
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['socios', 'documentos', socioId] }),
  })
}

export function useAnularDocumento(socioId) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, motivo }) => api.post(`/documentos/${id}/anular`, { motivo }).then((r) => r.data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['socios', 'documentos', socioId] }),
  })
}

/** Abre el documento en una pestaña nueva o lo descarga (la API exige el token, por eso no es un enlace directo). */
export async function abrirDocumento(documento, descargar = false) {
  const respuesta = await api.get(`/documentos/${documento.id}/archivo`, { responseType: 'blob' })
  const url = URL.createObjectURL(respuesta.data)
  if (descargar) {
    const enlace = document.createElement('a')
    enlace.href = url
    enlace.download = documento.nombre_archivo
    enlace.click()
  } else {
    window.open(url, '_blank', 'noopener')
  }
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}
