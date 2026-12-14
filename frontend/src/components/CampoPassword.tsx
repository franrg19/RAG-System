import { Eye, EyeOff } from 'lucide-react'
import { useId, useState, type ComponentProps } from 'react'
import { CampoTexto, ESTILO_CAMPO, estiloBorde } from './CampoTexto'

export function CampoPassword({ etiqueta, ayuda, error, ...resto }: Omit<ComponentProps<typeof CampoTexto>, 'type'>) {
  const id = useId()
  const [visible, setVisible] = useState(false)
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block font-[550]">
        {etiqueta}
      </label>
      <div className="relative">
        <input
          id={id}
          type={visible ? 'text' : 'password'}
          aria-describedby={ayuda || error ? `${id}-ayuda` : undefined}
          aria-invalid={!!error}
          autoCapitalize="none"
          spellCheck={false}
          className={`${ESTILO_CAMPO} pr-13 ${estiloBorde(error)}`}
          {...resto}
        />
        <button
          type="button"
          onClick={() => setVisible(!visible)}
          aria-label={visible ? `Ocultar ${etiqueta.toLowerCase()}` : `Mostrar ${etiqueta.toLowerCase()}`}
          className="absolute inset-y-1 right-1 grid w-11 place-items-center rounded-lg text-tinta-suave hover:bg-fondo hover:text-tinta"
        >
          {visible ? <EyeOff size={20} aria-hidden /> : <Eye size={20} aria-hidden />}
        </button>
      </div>
      {(error || ayuda) && (
        <p id={`${id}-ayuda`} className={`mt-1.5 text-[15px] ${error ? 'font-[550] text-error' : 'text-tinta-suave'}`}>
          {error || ayuda}
        </p>
      )}
    </div>
  )
}
