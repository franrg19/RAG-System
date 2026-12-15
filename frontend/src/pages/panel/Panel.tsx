import { CircleHelp, FileText, MessageCircleQuestion, Stethoscope, ThumbsDown, Users } from 'lucide-react'
import { useState } from 'react'
import { Cabecera } from '../../components/Cabecera'
import { Mensaje } from '../../components/Mensaje'
import { Documentos } from './Documentos'
import { Especialidades } from './Especialidades'
import { Feedback } from './Feedback'
import { SinRespuesta } from './SinRespuesta'
import { Usuarios } from './Usuarios'

const SECCIONES = [
  { nombre: 'Documentos', Icono: FileText, Contenido: Documentos },
  { nombre: 'Especialidades', Icono: Stethoscope, Contenido: Especialidades },
  { nombre: 'Usuarios', Icono: Users, Contenido: Usuarios },
  { nombre: 'Preguntas sin respuesta', Icono: CircleHelp, Contenido: SinRespuesta },
  { nombre: 'Feedback', Icono: ThumbsDown, Contenido: Feedback },
]

interface Props {
  aviso: string
  alCambiarPassword: () => void
  alAbrirChat: () => void
}

export function Panel({ aviso, alCambiarPassword, alAbrirChat }: Props) {
  const [actual, setActual] = useState(0)
  const { Contenido } = SECCIONES[actual]
  return (
    <div className="flex min-h-dvh flex-col">
      <Cabecera
        alCambiarPassword={alCambiarPassword}
        enlaces={[{ texto: 'Abrir el chat', Icono: MessageCircleQuestion, alPulsar: alAbrirChat }]}
        secciones={SECCIONES.map(({ nombre, Icono }, i) => ({
          texto: nombre,
          Icono,
          actual: i === actual,
          alPulsar: () => setActual(i),
        }))}
      />
      <div className="flex flex-1">
        <nav
          aria-label="Administración"
          className="hidden w-60 shrink-0 border-r border-borde bg-white px-3 py-5 lg:block"
        >
          <ul className="flex flex-col gap-1">
            {SECCIONES.map(({ nombre, Icono }, i) => (
              <li key={nombre}>
                <button
                  type="button"
                  aria-current={i === actual ? 'page' : undefined}
                  onClick={() => setActual(i)}
                  className="flex min-h-11 w-full items-center gap-2.5 rounded-xl px-3 text-left text-base font-[550] text-tinta-suave transition-colors hover:bg-fondo hover:text-tinta aria-[current=page]:bg-principal-suave aria-[current=page]:text-principal-oscuro"
                >
                  <Icono size={20} className="shrink-0" aria-hidden />
                  {nombre}
                </button>
              </li>
            ))}
          </ul>
        </nav>
        <main className="min-w-0 flex-1 px-4 py-7 sm:px-8">
          <div className="mx-auto max-w-[1120px]">
            {aviso && (
              <div className="mb-5">
                <Mensaje tipo="exito">{aviso}</Mensaje>
              </div>
            )}
            <Contenido />
          </div>
        </main>
      </div>
    </div>
  )
}
