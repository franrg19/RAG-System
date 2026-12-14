import { useId, type ComponentProps } from 'react'

export const ESTILO_CAMPO =
  'h-13 w-full rounded-xl border-2 bg-white px-4 text-lg caret-principal focus-visible:outline-1 focus-visible:outline-offset-0'
export const estiloBorde = (error?: string) =>
  error ? 'border-error focus-visible:outline-error' : 'border-borde-control focus-visible:border-principal'

interface Props extends ComponentProps<'input'> {
  etiqueta: string
  ayuda?: string
  error?: string
}

export function CampoTexto({ etiqueta, ayuda, error, ...resto }: Props) {
  const id = useId()
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block font-[550]">
        {etiqueta}
      </label>
      <input
        id={id}
        aria-describedby={ayuda || error ? `${id}-ayuda` : undefined}
        aria-invalid={!!error}
        className={`${ESTILO_CAMPO} ${estiloBorde(error)}`}
        {...resto}
      />
      {(error || ayuda) && (
        <p id={`${id}-ayuda`} className={`mt-1.5 text-[15px] ${error ? 'font-[550] text-error' : 'text-tinta-suave'}`}>
          {error || ayuda}
        </p>
      )}
    </div>
  )
}
