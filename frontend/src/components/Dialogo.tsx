import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import type { ErrorApi } from '../api'
import { Boton } from './Boton'
import { Mensaje } from './Mensaje'

interface Props {
  titulo: string
  children?: ReactNode
  accion: string
  /** Texto del botón mientras se guarda. */
  enCurso?: string
  peligro?: boolean
  /** Si falla, el mensaje se muestra aquí y el diálogo sigue abierto. */
  alAceptar: () => Promise<void> | void
  /** Sin ella no hay «Cancelar»: solo se puede aceptar. */
  alCancelar?: () => void
}

export function Dialogo({ titulo, children, accion, enCurso = 'Guardando…', peligro, alAceptar, alCancelar }: Props) {
  const dialogo = useRef<HTMLDialogElement>(null)
  const cancelar = useRef<HTMLButtonElement>(null)
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const d = dialogo.current
    d?.showModal() // atrapa el foco y lo devuelve al cerrar
    if (peligro) cancelar.current?.focus()
    return () => d?.close()
  }, [peligro])

  const aceptar = async (e: FormEvent) => {
    e.preventDefault()
    if (enviando) return
    setEnviando(true)
    setError('')
    try {
      await alAceptar()
    } catch (err) {
      setError((err as ErrorApi).message)
    }
    setEnviando(false)
  }

  return (
    <dialog
      ref={dialogo}
      aria-labelledby="titulo-dialogo"
      onCancel={(e) => e.target === e.currentTarget && e.preventDefault()}
      // Se trata aquí y no en onCancel: Chrome cierra al segundo Escape aunque se cancele el primero
      onKeyDown={(e) => {
        if (e.key !== 'Escape') return
        e.preventDefault()
        if (!enviando) alCancelar?.()
      }}
      className="m-auto w-[min(540px,calc(100vw-32px))] rounded-2xl bg-white p-0 text-tinta shadow-tarjeta backdrop:bg-tinta/45"
    >
      <form onSubmit={aceptar} className="grid gap-5 p-6 sm:p-8">
        <h2 id="titulo-dialogo" className="text-[22px] leading-tight font-[650] tracking-tight [overflow-wrap:anywhere]">
          {titulo}
        </h2>
        {children}
        {error && <Mensaje tipo="error">{error}</Mensaje>}
        <div className="mt-1 flex flex-wrap justify-end gap-3">
          {alCancelar && (
            <Boton ref={cancelar} estilo="borde" onClick={alCancelar} disabled={enviando}>
              Cancelar
            </Boton>
          )}
          <Boton type="submit" estilo={peligro ? 'peligro' : 'principal'} disabled={enviando}>
            {enviando ? enCurso : accion}
          </Boton>
        </div>
      </form>
    </dialog>
  )
}
