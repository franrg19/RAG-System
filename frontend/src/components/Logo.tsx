import { useState } from 'react'
import { useConfiguracion } from '../context/configuracion'

/** Logo de la clínica o, si no hay o no carga, su nombre. */
export function Logo({ className }: { className: string }) {
  const { nombre_clinica, logo_url } = useConfiguracion()
  const [roto, setRoto] = useState(false)
  if (!logo_url || roto) return <span className="text-xl font-semibold tracking-tight">{nombre_clinica}</span>
  return <img src={logo_url} alt={nombre_clinica} className={className} onError={() => setRoto(true)} />
}
