import { KeyRound, LogOut, Menu, X, type LucideIcon } from 'lucide-react'
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { ErrorApi } from '../api'
import { useSesion } from '../context/sesion'
import { Boton } from './Boton'
import { Logo } from './Logo'
import { Mensaje } from './Mensaje'

export interface Enlace {
  texto: string
  Icono: LucideIcon
  alPulsar: () => void
  /** La sección que se está viendo. */
  actual?: boolean
}

interface Props {
  /** Siempre a la vista, también en el móvil. */
  principal?: ReactNode
  /** Cambiar de pantalla, como ir al chat o al panel. */
  enlaces?: Enlace[]
  /** Secciones de la página: en pantallas grandes van en su propio menú lateral. */
  secciones?: Enlace[]
  alCambiarPassword?: () => void
}

const ITEM =
  'flex min-h-12 w-full items-center gap-3 rounded-xl px-3 text-left text-base font-[550] text-tinta-suave transition-colors hover:bg-fondo hover:text-tinta aria-[current=page]:bg-principal-suave aria-[current=page]:text-principal-oscuro'

export function Cabecera({ principal, enlaces = [], secciones = [], alCambiarPassword }: Props) {
  const { sesion, salir } = useSesion()
  const [error, setError] = useState('')
  const [abierto, setAbierto] = useState(false)
  const boton = useRef<HTMLButtonElement>(null)
  const idMenu = useId()

  const cerrarMenu = (devolverFoco = false) => {
    setAbierto(false)
    if (devolverFoco) boton.current?.focus()
  }

  useEffect(() => {
    if (!abierto) return
    const alPulsarTecla = (e: KeyboardEvent) => e.key === 'Escape' && cerrarMenu(true)
    // Si la pantalla se agranda, el menú deja de existir: que no se quede abierto al volver
    const grande = matchMedia('(min-width: 64rem)')
    const alCrecer = () => grande.matches && setAbierto(false)
    addEventListener('keydown', alPulsarTecla)
    grande.addEventListener('change', alCrecer)
    return () => {
      removeEventListener('keydown', alPulsarTecla)
      grande.removeEventListener('change', alCrecer)
    }
  }, [abierto])

  const cerrarSesion = () => {
    setError('')
    salir().catch((e: ErrorApi) => setError(`La sesión sigue abierta. ${e.message}`))
  }

  const item = ({ texto, Icono, alPulsar, actual }: Enlace) => (
    <li key={texto}>
      <button
        type="button"
        className={ITEM}
        aria-current={actual ? 'page' : undefined}
        onClick={() => {
          cerrarMenu()
          alPulsar()
        }}
      >
        <Icono size={20} className="shrink-0" aria-hidden />
        {texto}
      </button>
    </li>
  )

  return (
    <header className="relative z-30 bg-marca text-white [&_:focus-visible]:outline-acento">
      <div className="flex min-h-17 items-center gap-2 px-3 py-1.5 sm:px-6">
        <Logo className="h-12 w-auto sm:h-14" />
        <div className="flex-1" />

        {/* Pantallas grandes: todo a la vista */}
        <div className="hidden items-center gap-2 lg:flex">
          {enlaces.map(({ texto, Icono, alPulsar }) => (
            <Boton key={texto} estilo="marca" onClick={alPulsar}>
              <Icono size={20} aria-hidden />
              {texto}
            </Boton>
          ))}
          <span className="max-w-48 truncate px-2 text-[15px] text-marca-texto">{sesion?.usuario}</span>
          {alCambiarPassword && (
            <Boton estilo="marcaLiso" onClick={alCambiarPassword}>
              <KeyRound size={20} aria-hidden />
              Cambiar contraseña
            </Boton>
          )}
          <Boton estilo="marcaLiso" onClick={cerrarSesion} className="whitespace-nowrap">
            <LogOut size={20} aria-hidden />
            Cerrar sesión
          </Boton>
        </div>

        {principal}

        {/* Móvil y tableta: menú desplegable */}
        <Boton
          ref={boton}
          estilo="marcaLiso"
          onClick={() => setAbierto(!abierto)}
          aria-expanded={abierto}
          aria-controls={idMenu}
          aria-label={abierto ? 'Cerrar el menú' : 'Abrir el menú'}
          className="px-2.5 lg:hidden"
        >
          {abierto ? <X size={24} aria-hidden /> : <Menu size={24} aria-hidden />}
        </Boton>
      </div>

      {abierto && (
        <>
          <div className="absolute inset-x-0 top-full z-10 h-dvh bg-tinta/30 lg:hidden" onClick={() => cerrarMenu()} aria-hidden />
          <nav
            id={idMenu}
            aria-label="Menú"
            className="absolute inset-x-0 top-full z-20 max-h-[calc(100dvh-68px)] overflow-y-auto border-b border-borde bg-white px-3 pt-2 pb-4 text-tinta shadow-tarjeta lg:hidden"
          >
            {secciones.length > 0 && <ul className="grid gap-1 border-b border-borde pb-2">{secciones.map(item)}</ul>}
            {enlaces.length > 0 && <ul className="grid gap-1 border-b border-borde py-2">{enlaces.map(item)}</ul>}
            <p className="truncate px-3 pt-3 pb-1 text-sm text-tinta-suave">
              Sesión de <span className="font-[550] text-tinta">{sesion?.usuario}</span>
            </p>
            <ul className="grid gap-1">
              {alCambiarPassword && item({ texto: 'Cambiar contraseña', Icono: KeyRound, alPulsar: alCambiarPassword })}
              {item({ texto: 'Cerrar sesión', Icono: LogOut, alPulsar: cerrarSesion })}
            </ul>
          </nav>
        </>
      )}

      {error && (
        <div className="bg-white px-6 py-2 text-tinta">
          <Mensaje tipo="error">{error}</Mensaje>
        </div>
      )}
    </header>
  )
}
