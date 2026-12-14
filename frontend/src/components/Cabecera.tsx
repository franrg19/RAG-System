import { KeyRound, LogOut } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { ErrorApi } from '../api'
import { useSesion } from '../context/sesion'
import { Boton } from './Boton'
import { Logo } from './Logo'
import { Mensaje } from './Mensaje'

export function Cabecera({ children, alCambiarPassword }: { children?: ReactNode; alCambiarPassword?: () => void }) {
  const { sesion, salir } = useSesion()
  const [error, setError] = useState('')

  const cerrar = () => {
    setError('')
    salir().catch((e: ErrorApi) => setError(`La sesión sigue abierta. ${e.message}`))
  }

  return (
    <header className="border-b border-borde bg-white">
      <div className="flex min-h-17 items-center gap-1 px-2 py-1.5 sm:gap-2 sm:px-6">
        <Logo className="h-10 w-auto sm:h-14" />
        <div className="flex-1" />
        {children}
        <span className="hidden max-w-48 truncate px-2 text-[15px] text-tinta-suave md:block">{sesion?.usuario}</span>
        {alCambiarPassword && (
          <Boton estilo="liso" onClick={alCambiarPassword} aria-label="Cambiar contraseña" className="px-2.5 sm:px-4">
            <KeyRound size={20} aria-hidden />
            <span className="hidden lg:inline">Cambiar contraseña</span>
          </Boton>
        )}
        <Boton estilo="liso" onClick={cerrar} className="px-2 text-[15px] whitespace-nowrap sm:px-4 sm:text-base">
          <LogOut size={20} className="hidden shrink-0 sm:block" aria-hidden />
          Cerrar sesión
        </Boton>
      </div>
      {error && (
        <div className="border-t border-borde px-6 py-2">
          <Mensaje tipo="error">{error}</Mensaje>
        </div>
      )}
    </header>
  )
}
