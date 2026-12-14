import type { ComponentProps } from 'react'

const ESTILOS = {
  principal:
    'bg-principal text-white hover:bg-principal-oscuro active:bg-[#0d3a5c] disabled:bg-[#e0e7ed] disabled:text-tinta-suave',
  borde: 'border border-borde-control bg-white hover:border-principal hover:bg-principal-suave',
  peligro: 'bg-error text-white hover:bg-[#8f1d17] disabled:bg-[#e0e7ed] disabled:text-tinta-suave',
  liso: 'text-tinta-suave hover:bg-fondo hover:text-tinta',
}

export function Boton({ estilo = 'principal', className = '', ...resto }: ComponentProps<'button'> & { estilo?: keyof typeof ESTILOS }) {
  return (
    <button
      type="button"
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-xl px-4 text-base font-[550] transition-colors ${ESTILOS[estilo]} ${className}`}
      {...resto}
    />
  )
}
