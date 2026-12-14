import { CircleHelp, FileText, MessageCircleQuestion, Stethoscope, ThumbsDown, Users } from 'lucide-react'
import { useState } from 'react'
import { Boton } from '../../components/Boton'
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
      <Cabecera alCambiarPassword={alCambiarPassword}>
        <Boton estilo="borde" onClick={alAbrirChat} aria-label="Abrir el chat" className="px-2.5 sm:px-4">
          <MessageCircleQuestion size={20} aria-hidden />
          <span className="hidden sm:inline">Abrir el chat</span>
        </Boton>
      </Cabecera>
      <div className="flex flex-1 flex-col lg:flex-row">
        <nav
          aria-label="Administración"
          className="border-b border-borde bg-white p-2 lg:w-60 lg:shrink-0 lg:border-r lg:border-b-0 lg:px-3 lg:py-5"
        >
          <ul className="flex flex-wrap gap-1 lg:flex-col">
            {SECCIONES.map(({ nombre, Icono }, i) => (
              <li key={nombre}>
                <button
                  type="button"
                  aria-current={i === actual ? 'page' : undefined}
                  onClick={() => setActual(i)}
                  className="flex min-h-11 w-full items-center gap-2.5 rounded-xl px-3 text-left text-base font-[550] text-tinta-suave transition-colors hover:bg-fondo hover:text-tinta aria-[current=page]:bg-principal-suave aria-[current=page]:text-principal-oscuro"
                >
                  <Icono size={20} className="hidden shrink-0 lg:block" aria-hidden />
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
