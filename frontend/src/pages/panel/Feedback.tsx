import { ChevronDown } from 'lucide-react'
import { useState } from 'react'
import type { Valoracion } from '../../api'
import { Etiqueta, Tabla } from '../../components/Tabla'
import { fecha, fechaYHora } from '../../utiles'
import { Seccion } from './Seccion'
import { useLista } from './useLista'

export function Feedback() {
  const { filas, error, recargar } = useLista<Valoracion>('/admin/feedback')
  const [filtro, setFiltro] = useState('')
  const cuantas = (valor: number) => filas?.filter((v) => v.valor === valor).length ?? 0
  return (
    <Seccion
      titulo="Feedback"
      ayuda="Lo que recepción opina de las respuestas. En las «No útil», revisa si el documento es incorrecto, confuso o está anticuado."
    >
      <Tabla
        filas={filas?.filter((v) => !filtro || String(v.valor) === filtro)}
        error={error}
        alReintentar={recargar}
        buscar="Buscar en preguntas y respuestas"
        vacio={filtro ? 'No hay valoraciones de ese tipo.' : 'Todavía nadie ha valorado una respuesta.'}
        filtros={
          <select
            aria-label="Filtrar por valoración"
            value={filtro}
            onChange={(e) => setFiltro(e.target.value)}
            className="h-11 max-w-full rounded-xl border border-borde-control bg-white px-3 text-base"
          >
            <option value="">Todas las valoraciones</option>
            <option value="-1">No útil ({cuantas(-1)})</option>
            <option value="1">Útil ({cuantas(1)})</option>
          </select>
        }
        textoDe={(v) => `${v.valor === 1 ? 'Útil' : 'No útil'} ${v.pregunta} ${v.respuesta} ${v.especialidad ?? 'Todas'} ${v.usuario}`}
        columnas={[
          {
            titulo: 'Pregunta y respuesta',
            className: 'min-w-72',
            celda: (v) => (
              <div className="[overflow-wrap:anywhere]">
                <p className="font-semibold">{v.pregunta}</p>
                <details className="group mt-1">
                  <summary className="-ml-1 inline-flex min-h-11 cursor-pointer list-none items-center gap-1 rounded-lg px-1 font-[550] text-principal hover:text-principal-oscuro [&::-webkit-details-marker]:hidden">
                    <ChevronDown size={18} className="transition-transform group-open:rotate-180" aria-hidden />
                    <span className="group-open:hidden">Ver respuesta</span>
                    <span className="hidden group-open:inline">Ocultar respuesta</span>
                  </summary>
                  <p className="mt-1 whitespace-pre-line">{v.respuesta}</p>
                  {v.fuentes.length > 0 && (
                    <p className="mt-2 text-sm text-tinta-suave">
                      Fuente: {v.fuentes.map((f) => `${f.documento} (${fecha(f.fecha_actualizacion)})`).join(', ')}
                    </p>
                  )}
                </details>
              </div>
            ),
          },
          {
            titulo: 'Valoración',
            className: 'whitespace-nowrap',
            celda: (v) => (v.valor === 1 ? <Etiqueta tono="verde">Útil</Etiqueta> : <Etiqueta tono="ambar">No útil</Etiqueta>),
          },
          { titulo: 'Especialidad', celda: (v) => v.especialidad ?? 'Todas' },
          { titulo: 'Usuario', celda: (v) => v.usuario },
          { titulo: 'Fecha', celda: (v) => fechaYHora(v.fecha), className: 'whitespace-nowrap' },
        ]}
      />
    </Seccion>
  )
}
