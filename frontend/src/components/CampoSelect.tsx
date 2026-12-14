import { useId, type ComponentProps } from 'react'
import { ESTILO_CAMPO, estiloBorde } from './CampoTexto'

export function CampoSelect({ etiqueta, ...resto }: { etiqueta: string } & ComponentProps<'select'>) {
  const id = useId()
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block font-[550]">
        {etiqueta}
      </label>
      <select id={id} className={`${ESTILO_CAMPO} ${estiloBorde()}`} {...resto} />
    </div>
  )
}
