import { ArrowRight, Plus, ShieldCheck } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState, type FormEvent } from 'react'
import { ErrorApi, type Especialidad, type Respuesta } from '../api'
import { Boton } from '../components/Boton'
import { Cabecera, type Enlace } from '../components/Cabecera'
import { Mensaje } from '../components/Mensaje'
import { SelectorEspecialidad } from '../components/SelectorEspecialidad'
import { TarjetaRespuesta } from '../components/TarjetaRespuesta'
import { useSesion } from '../context/sesion'

// Sin nombres propios: deben servir aunque cambien los documentos
const EJEMPLOS = [
  '¿Cuánto cuesta la primera consulta?',
  '¿Qué tiene que hacer el paciente antes de una prueba de esfuerzo?',
  '¿Con cuánta antelación se puede cancelar una cita?',
  '¿Qué documentación trae un paciente nuevo?',
  '¿Con qué aseguradoras trabajamos?',
  '¿A quién derivo una queja?',
]
const MAXIMO_ANTERIORES = 3 // las que admite /api/ask

interface Turno {
  id: number
  pregunta: string
  especialidad: string | null
  /** Contexto con el que se hizo: al repetirla para una especialidad debe entenderse igual. */
  anteriores: string[]
  respuesta: Respuesta | null // null = esperando
}

interface Props {
  aviso: string
  alCambiarPassword: () => void
  /** Pantallas propias del rol, como el panel. */
  enlaces?: Enlace[]
}

export function Chat({ aviso, alCambiarPassword, enlaces }: Props) {
  const { pedir } = useSesion()
  const [especialidades, setEspecialidades] = useState<Especialidad[]>([])
  const [errorEspecialidades, setErrorEspecialidades] = useState('')
  const [elegida, setElegida] = useState<number | null>(null)
  const [turnos, setTurnos] = useState<Turno[]>([])
  const [texto, setTexto] = useState('')
  const [error, setError] = useState('')
  const campo = useRef<HTMLTextAreaElement>(null)
  const zona = useRef<HTMLElement>(null)
  const ultimo = useRef<HTMLElement>(null)
  const siguienteId = useRef(1)
  const pendiente = useRef<number | null>(null)
  const esperando = turnos.at(-1)?.respuesta === null

  const cargarEspecialidades = useCallback(async () => {
    setErrorEspecialidades('')
    try {
      const activas = await pedir<Especialidad[]>('GET', '/especialidades')
      setEspecialidades(activas)
      setElegida((id) => (activas.some((e) => e.id === id) ? id : null))
    } catch (e) {
      setErrorEspecialidades((e as ErrorApi).message)
    }
  }, [pedir])

  useEffect(() => {
    void cargarEspecialidades()
  }, [cargarEspecialidades])

  useLayoutEffect(() => {
    const t = campo.current
    if (!t) return
    t.style.height = 'auto'
    t.style.height = `${t.scrollHeight}px`
  }, [texto])

  useEffect(() => {
    // No se usa scrollIntoView: en móvil desplaza también la página y tapa la cabecera
    if (ultimo.current) zona.current?.scrollTo({ top: ultimo.current.offsetTop - 24 })
  }, [turnos])

  const preguntar = async (pregunta: string, especialidadId: number | null, anteriores: string[]) => {
    if (pendiente.current !== null) return
    const id = siguienteId.current++
    pendiente.current = id
    const especialidad = especialidades.find((e) => e.id === especialidadId)?.nombre ?? null
    setError('')
    setTurnos((t) => [...t, { id, pregunta, especialidad, anteriores, respuesta: null }])
    campo.current?.focus()
    try {
      const respuesta = await pedir<Respuesta>('POST', '/ask', {
        pregunta,
        especialidad_id: especialidadId,
        preguntas_anteriores: anteriores,
      })
      if (pendiente.current !== id) return // se ha pulsado «Nueva consulta» mientras tanto
      setTurnos((t) => t.map((turno) => (turno.id === id ? { ...turno, respuesta } : turno)))
    } catch (e) {
      if (pendiente.current !== id) return
      const { estado, message } = e as ErrorApi
      // La pregunta vuelve al campo para corregirla o reintentar sin escribirla otra vez
      setTurnos((t) => t.filter((turno) => turno.id !== id))
      setTexto((escrito) => escrito || pregunta)
      setError(message)
      if (estado === 404) void cargarEspecialidades()
    }
    pendiente.current = null
  }

  const anteriores = () => [...new Set(turnos.map((t) => t.pregunta))].slice(-MAXIMO_ANTERIORES)

  const enviar = (e: FormEvent) => {
    e.preventDefault()
    const pregunta = texto.trim()
    if (esperando) return
    if (pregunta.length < 2) {
      campo.current?.focus()
      return
    }
    setTexto('')
    void preguntar(pregunta, elegida, anteriores())
  }

  const nuevaConsulta = () => {
    pendiente.current = null
    setTurnos([])
    setElegida(null)
    setTexto('')
    setError('')
    campo.current?.focus()
  }

  return (
    <div className="flex h-dvh flex-col">
      <Cabecera
        alCambiarPassword={alCambiarPassword}
        enlaces={enlaces}
        principal={
          <Boton estilo="borde" onClick={nuevaConsulta} aria-label="Nueva consulta" className="px-2.5 sm:px-4">
            <Plus size={20} aria-hidden />
            <span className="hidden sm:inline">Nueva consulta</span>
          </Boton>
        }
      />

      <main ref={zona} className="relative min-h-0 flex-1 overflow-y-auto motion-safe:scroll-smooth">
        <div className="mx-auto w-full max-w-[820px] px-4 sm:px-6">
          {aviso && turnos.length === 0 && (
            <div className="pt-6">
              <Mensaje tipo="exito">{aviso}</Mensaje>
            </div>
          )}
          {turnos.length === 0 && (
            <div className="pt-8 pb-6 sm:pt-10">
              <h1 className="text-[26px] leading-tight font-[680] tracking-tight text-balance sm:text-3xl">
                ¿Qué necesitas saber?
              </h1>
              <p className="mt-2 mb-6 text-tinta-suave">Pregunta con tus palabras o empieza por un ejemplo.</p>
              <ul className="grid gap-3 sm:grid-cols-2">
                {EJEMPLOS.map((ejemplo) => (
                  <li key={ejemplo}>
                    <button
                      type="button"
                      onClick={() => preguntar(ejemplo, elegida, [])}
                      className="size-full min-h-16 rounded-xl border border-borde bg-white px-4.5 py-3.5 text-left transition-colors hover:border-principal hover:bg-principal-suave"
                    >
                      {ejemplo}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div aria-live="polite" className={turnos.length ? 'grid gap-8 py-6' : ''}>
            {turnos.map((turno, i) => (
              <section key={turno.id} ref={i === turnos.length - 1 ? ultimo : undefined}>
                <h2 className="mx-1 mb-2.5 flex flex-wrap items-baseline gap-x-2.5 gap-y-1 font-[550] text-tinta-suave">
                  <span className="min-w-0 whitespace-pre-line [overflow-wrap:anywhere]">{turno.pregunta}</span>
                  {turno.especialidad && (
                    <span className="rounded-full bg-principal-suave px-2.5 py-0.5 text-sm text-principal-oscuro">
                      {turno.especialidad}
                    </span>
                  )}
                </h2>
                {turno.respuesta ? (
                  <TarjetaRespuesta
                    respuesta={turno.respuesta}
                    faltanEspecialidades={turno.respuesta.opciones.length < especialidades.length}
                    alElegir={(id) => {
                      if (esperando) return
                      setElegida(id)
                      void preguntar(turno.pregunta, id, turno.anteriores)
                    }}
                  />
                ) : (
                  <Pensando />
                )}
              </section>
            ))}
          </div>
        </div>
      </main>

      <footer className="border-t border-borde bg-white py-3">
        <form onSubmit={enviar} className="mx-auto w-full max-w-[820px] px-4 sm:px-6">
          {errorEspecialidades ? (
            <div className="mb-3 flex flex-wrap items-center gap-3">
              <Mensaje tipo="error">No se han podido cargar las especialidades. {errorEspecialidades}</Mensaje>
              <Boton estilo="borde" onClick={cargarEspecialidades}>
                Reintentar
              </Boton>
            </div>
          ) : (
            <SelectorEspecialidad especialidades={especialidades} elegida={elegida} alElegir={setElegida} />
          )}
          {error && (
            <div id="error-pregunta" className="mb-2.5">
              <Mensaje tipo="error">{error}</Mensaje>
            </div>
          )}
          <div
            className={`flex items-end gap-2.5 rounded-2xl border-2 bg-white py-2 pr-2 pl-4 focus-within:outline-1 ${
              error ? 'border-error outline-error' : 'border-borde-control outline-principal focus-within:border-principal'
            }`}
          >
            <textarea
              ref={campo}
              value={texto}
              onChange={(e) => {
                setTexto(e.target.value)
                setError('')
              }}
              onKeyDown={(e) => {
                if (e.key !== 'Enter' || e.shiftKey || e.nativeEvent.isComposing) return
                e.preventDefault()
                e.currentTarget.form?.requestSubmit()
              }}
              rows={1}
              maxLength={500}
              autoFocus
              aria-label="Tu pregunta"
              aria-invalid={!!error}
              aria-describedby={error ? 'error-pregunta aviso-privacidad' : 'aviso-privacidad'}
              placeholder="Escribe tu pregunta"
              className="max-h-35 min-w-0 flex-1 resize-none bg-transparent py-2 text-[19px] leading-normal caret-principal outline-none placeholder:text-[#637280] focus-visible:outline-none"
            />
            {/* aria-disabled y no disabled: mientras se espera no debe perder el foco */}
            <Boton
              type="submit"
              aria-disabled={esperando}
              aria-label="Preguntar"
              className="min-h-11.5 shrink-0 aria-disabled:cursor-default aria-disabled:bg-[#e0e7ed] aria-disabled:text-tinta-suave"
            >
              <span className="hidden sm:inline">Preguntar</span>
              <ArrowRight size={20} aria-hidden />
            </Boton>
          </div>
          <p id="aviso-privacidad" className="mt-2 flex items-center gap-2 text-sm text-tinta-suave">
            <ShieldCheck size={17} className="shrink-0 text-principal" aria-hidden />
            <span>
              <strong className="font-semibold text-tinta">No introduzcas datos de pacientes.</strong>{' '}
              <span className="hidden sm:inline">Ni nombres, ni DNI, ni teléfonos.</span>
            </span>
          </p>
        </form>
      </footer>
    </div>
  )
}

function Pensando() {
  return (
    <div className="flex items-center gap-3 rounded-2xl bg-white px-5 py-5.5 text-tinta-suave shadow-tarjeta sm:px-7">
      <span className="flex gap-1.5" aria-hidden>
        {[0, 150, 300].map((retraso) => (
          <i key={retraso} className="size-2.25 animate-pensar rounded-full bg-principal" style={{ animationDelay: `${retraso}ms` }} />
        ))}
      </span>
      Buscando en los documentos…
    </div>
  )
}
