import type { ReactNode } from 'react'
import { Mensaje } from '../../components/Mensaje'

interface Props {
  titulo: string
  ayuda: string
  accion?: ReactNode
  /** Resultado de la última operación. */
  hecho?: string
  children: ReactNode
}

export function Seccion({ titulo, ayuda, accion, hecho, children }: Props) {
  return (
    <>
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-[60ch]">
          <h1 className="text-[26px] leading-tight font-[680] tracking-tight sm:text-[28px]">{titulo}</h1>
          <p className="mt-1.5 text-base text-tinta-suave">{ayuda}</p>
        </div>
        {accion}
      </div>
      {hecho && (
        <div className="mb-5">
          <Mensaje tipo="exito">{hecho}</Mensaje>
        </div>
      )}
      {children}
    </>
  )
}
