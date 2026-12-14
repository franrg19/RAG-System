import { Check, ChevronRight, CircleHelp, Copy, FileText, Stethoscope, ThumbsDown, ThumbsUp } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ErrorApi, type Respuesta } from '../api'
import { useSesion } from '../context/sesion'
import { copiarAlPortapapeles, fecha } from '../utiles'
import { Boton } from './Boton'

interface Props {
  respuesta: Respuesta
  /** Hay especialidades activas que no aparecen entre las opciones. */
  faltanEspecialidades: boolean
  alElegir: (especialidadId: number) => void
}

export function TarjetaRespuesta({ respuesta, faltanEspecialidades, alElegir }: Props) {
  const { tipo, respuesta_directa, detalle, opciones, fuentes } = respuesta
  const ambar = tipo === 'sin_informacion'
  return (
    <div
      className={`overflow-hidden rounded-2xl tabular-nums shadow-tarjeta ${ambar ? 'border-2 border-aviso-borde bg-aviso-suave' : 'bg-white'}`}
    >
      {tipo === 'clinica' && (
        <p className="flex items-center gap-2.5 bg-tinta px-5 py-2.5 text-base font-semibold text-white sm:px-7">
          <Stethoscope size={20} className="shrink-0" aria-hidden />
          Consulta clínica: recepción no puede responderla
        </p>
      )}
      <div className="px-5 pt-5 pb-5 sm:px-7 sm:pt-6">
        {ambar && (
          <p className="mb-2.5 flex items-center gap-2.5 text-base font-semibold text-aviso">
            <CircleHelp size={20} className="shrink-0" aria-hidden />
            No está en los documentos
          </p>
        )}
        <p className="text-[21px] leading-[1.35] font-[650] tracking-[-0.015em] text-pretty sm:text-2xl">{respuesta_directa}</p>
        {detalle && tipo !== 'clinica' && <Detalle texto={detalle} />}
        {opciones.length > 0 && (
          <>
            <ul className="-mx-3 mt-4 divide-y divide-borde border-y border-borde">
              {opciones.map((o) => (
                <li key={o.especialidad_id}>
                  <button
                    type="button"
                    onClick={() => alElegir(o.especialidad_id)}
                    className="flex min-h-13 w-full items-center gap-3 px-3 py-2 text-left text-base transition-colors hover:bg-principal-suave focus-visible:-outline-offset-3 sm:gap-4 sm:text-lg"
                  >
                    <span className="flex-1 sm:flex sm:gap-4">
                      <span className="block font-semibold text-principal-oscuro [overflow-wrap:anywhere] sm:w-44 sm:shrink-0">
                        {o.especialidad}
                      </span>
                      <span className="block">{o.dato || 'Ver respuesta'}</span>
                    </span>
                    <ChevronRight size={20} className="shrink-0 text-principal" aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
            {faltanEspecialidades && (
              <p className="mt-3 text-base text-tinta-suave">¿Es otra especialidad? Elígela abajo y vuelve a preguntar.</p>
            )}
          </>
        )}
        {fuentes.length > 0 && (
          <div className="mt-4 flex gap-2 text-sm text-tinta-suave">
            <FileText size={17} className="mt-0.5 shrink-0" aria-hidden />
            <ul aria-label="Fuentes">
              {fuentes.map((f) => (
                <li key={f.documento_id}>
                  {f.documento} ({f.especialidad}), actualizado el {fecha(f.fecha_actualizacion)}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
      <Acciones respuesta={respuesta} ambar={ambar} />
    </div>
  )
}

/** El detalle llega como texto; las líneas que empiezan por «- » son una lista. */
function Detalle({ texto }: { texto: string }) {
  const bloques: (string | string[])[] = []
  for (const linea of texto.split('\n').map((l) => l.trim())) {
    if (!linea) continue
    const ultimo = bloques.at(-1)
    if (!linea.startsWith('- ')) bloques.push(linea)
    else if (Array.isArray(ultimo)) ultimo.push(linea.slice(2))
    else bloques.push([linea.slice(2)])
  }
  return (
    <div className="mt-3.5 grid gap-2">
      {bloques.map((b, i) =>
        typeof b === 'string' ? (
          <p key={i}>{b}</p>
        ) : (
          <ul key={i} className="grid list-disc gap-1 pl-5">
            {b.map((punto, j) => (
              <li key={j}>{punto}</li>
            ))}
          </ul>
        ),
      )}
    </div>
  )
}

function textoParaCopiar({ tipo, respuesta_directa, detalle, opciones }: Respuesta): string {
  const lineas = opciones.filter((o) => o.dato).map((o) => `- ${o.especialidad}: ${o.dato}`)
  return [respuesta_directa, tipo === 'clinica' ? '' : detalle, lineas.join('\n')].filter(Boolean).join('\n\n')
}

function Acciones({ respuesta, ambar }: { respuesta: Respuesta; ambar: boolean }) {
  const { pedir } = useSesion()
  const [copiado, setCopiado] = useState(false)
  const [voto, setVoto] = useState<1 | -1 | null>(null)
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!copiado) return
    const reloj = setTimeout(() => setCopiado(false), 1800)
    return () => clearTimeout(reloj)
  }, [copiado])

  const copiar = async () => {
    setError('')
    if (await copiarAlPortapapeles(textoParaCopiar(respuesta))) setCopiado(true)
    else setError('No se ha podido copiar. Selecciona el texto y pulsa Ctrl+C.')
  }

  const votar = async (valor: 1 | -1) => {
    if (enviando) return
    const anterior = voto
    const nuevo = voto === valor ? null : valor
    setVoto(nuevo)
    setEnviando(true)
    setError('')
    try {
      await pedir('PUT', `/consultas/${respuesta.consulta_id}/feedback`, { valor: nuevo })
    } catch (e) {
      setVoto(anterior)
      setError(`No se ha guardado tu valoración. ${(e as ErrorApi).message}`)
    }
    setEnviando(false)
  }

  const color = ambar ? 'text-aviso! hover:bg-[#fbe8bb]' : ''
  const botonVoto = (valor: 1 | -1, texto: string, Icono: typeof ThumbsUp) => (
    <Boton
      estilo="liso"
      aria-pressed={voto === valor}
      onClick={() => votar(valor)}
      className={`px-3 text-[15px] ${voto === valor ? 'bg-principal-suave text-principal-oscuro!' : color}`}
    >
      <Icono size={20} aria-hidden />
      {texto}
    </Boton>
  )

  return (
    <div className={`border-t px-2 py-1.5 sm:px-4 ${ambar ? 'border-[#ecd08d]' : 'border-borde'}`}>
      <div className="flex items-center gap-1">
        <Boton estilo="liso" onClick={copiar} className={`px-3 text-[15px] ${copiado ? 'text-exito!' : color}`}>
          {copiado ? <Check size={20} aria-hidden /> : <Copy size={20} aria-hidden />}
          {copiado ? 'Copiado' : 'Copiar'}
        </Boton>
        <span className="flex-1" />
        {botonVoto(1, 'Útil', ThumbsUp)}
        {botonVoto(-1, 'No útil', ThumbsDown)}
      </div>
      {error && (
        <p role="alert" className="px-3 pb-2 text-[15px] font-[550] text-error">
          {error}
        </p>
      )}
    </div>
  )
}
