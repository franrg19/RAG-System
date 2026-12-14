import type { RespuestaNoUtil } from '../../api'
import { Tabla } from '../../components/Tabla'
import { fecha, fechaYHora } from '../../utiles'
import { Seccion } from './Seccion'
import { useLista } from './useLista'

export function Feedback() {
  const { filas, error, recargar } = useLista<RespuestaNoUtil>('/admin/feedback')
  return (
    <Seccion
      titulo="Feedback"
      ayuda="Respuestas que recepción ha marcado como «No útil». Revisa si el documento es incorrecto, confuso o está anticuado."
    >
      <Tabla
        filas={filas}
        error={error}
        alReintentar={recargar}
        buscar="Buscar en preguntas y respuestas"
        vacio="Nadie ha marcado una respuesta como «No útil»."
        textoDe={(v) => `${v.pregunta} ${v.respuesta} ${v.especialidad ?? 'Todas'} ${v.usuario}`}
        columnas={[
          {
            titulo: 'Pregunta y respuesta',
            className: 'min-w-72',
            celda: (v) => (
              <div className="[overflow-wrap:anywhere]">
                <p className="font-semibold">{v.pregunta}</p>
                <p className="mt-1 whitespace-pre-line">{v.respuesta}</p>
                {v.fuentes.length > 0 && (
                  <p className="mt-2 text-sm text-tinta-suave">
                    Fuente: {v.fuentes.map((f) => `${f.documento} (${fecha(f.fecha_actualizacion)})`).join(', ')}
                  </p>
                )}
              </div>
            ),
          },
          { titulo: 'Especialidad', celda: (v) => v.especialidad ?? 'Todas' },
          { titulo: 'Usuario', celda: (v) => v.usuario },
          { titulo: 'Fecha', celda: (v) => fechaYHora(v.fecha), className: 'whitespace-nowrap' },
        ]}
      />
    </Seccion>
  )
}
