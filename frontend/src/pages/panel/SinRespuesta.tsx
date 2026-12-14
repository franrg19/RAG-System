import type { PreguntaSinRespuesta } from '../../api'
import { Tabla } from '../../components/Tabla'
import { fechaYHora } from '../../utiles'
import { Seccion } from './Seccion'
import { useLista } from './useLista'

export function SinRespuesta() {
  const { filas, error, recargar } = useLista<PreguntaSinRespuesta>('/admin/preguntas-sin-respuesta')
  return (
    <Seccion
      titulo="Preguntas sin respuesta"
      ayuda="Lo que recepción ha preguntado y no está en los documentos. Te indica qué información falta por subir."
    >
      <Tabla
        filas={filas}
        error={error}
        alReintentar={recargar}
        buscar="Buscar pregunta"
        vacio="No hay preguntas sin respuesta."
        textoDe={(p) => `${p.pregunta} ${p.especialidad ?? 'Todas'}`}
        columnas={[
          {
            titulo: 'Pregunta',
            celda: (p) => <span className="font-semibold [overflow-wrap:anywhere]">{p.pregunta}</span>,
            className: 'min-w-56',
          },
          { titulo: 'Especialidad', celda: (p) => p.especialidad ?? 'Todas' },
          { titulo: 'Veces', celda: (p) => p.veces },
          { titulo: 'Última vez', celda: (p) => fechaYHora(p.ultima_vez), className: 'whitespace-nowrap' },
        ]}
      />
    </Seccion>
  )
}
