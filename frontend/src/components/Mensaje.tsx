import { CircleCheck, Info, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'

const TIPOS = {
  error: { Icono: TriangleAlert, estilo: 'text-error', rol: 'alert' },
  exito: { Icono: CircleCheck, estilo: 'text-exito', rol: 'status' },
  info: { Icono: Info, estilo: 'text-tinta-suave', rol: 'status' },
} as const

export function Mensaje({ tipo, children }: { tipo: keyof typeof TIPOS; children: ReactNode }) {
  const { Icono, estilo, rol } = TIPOS[tipo]
  return (
    <p role={rol} className={`flex gap-2 text-base font-[550] ${estilo}`}>
      <Icono size={20} className="mt-0.5 shrink-0" aria-hidden />
      <span>{children}</span>
    </p>
  )
}
