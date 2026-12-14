import { useId } from 'react'
import type { Especialidad } from '../api'

const MAXIMO_CHIPS = 6

interface Props {
  especialidades: Especialidad[]
  elegida: number | null
  alElegir: (id: number | null) => void
}

/** Botones mientras quepan de un vistazo; con muchas especialidades, un desplegable. */
export function SelectorEspecialidad({ especialidades, elegida, alElegir }: Props) {
  const id = useId()
  if (especialidades.length > MAXIMO_CHIPS)
    return (
      <div className="mb-3 flex items-center gap-3">
        <label htmlFor={id} className="text-sm font-[550] text-tinta-suave">
          Especialidad
        </label>
        <select
          id={id}
          value={elegida ?? ''}
          onChange={(e) => alElegir(e.target.value ? Number(e.target.value) : null)}
          className={`min-h-11 min-w-0 rounded-xl border px-3 text-base font-[520] ${
            elegida === null ? 'border-borde-control bg-white' : 'border-principal bg-principal-suave text-principal-oscuro'
          }`}
        >
          <option value="">Todas</option>
          {especialidades.map((e) => (
            <option key={e.id} value={e.id}>
              {e.nombre}
            </option>
          ))}
        </select>
      </div>
    )
  return (
    <fieldset className="mb-3 min-w-0">
      <legend className="mb-1.5 text-sm font-[550] text-tinta-suave">Especialidad</legend>
      <div className="flex flex-wrap gap-2">
        {[{ id: null, nombre: 'Todas' }, ...especialidades].map((e) => (
          <label key={e.id ?? 'todas'} className="relative">
            <input
              type="radio"
              name={id}
              checked={elegida === e.id}
              onChange={() => alElegir(e.id)}
              className="peer absolute inset-0 size-full cursor-pointer opacity-0"
            />
            <span className="flex min-h-11 items-center rounded-full border border-borde-control bg-white px-4.5 text-base font-[520] transition-colors peer-checked:border-principal peer-checked:bg-principal peer-checked:text-white peer-hover:not-peer-checked:bg-principal-suave peer-focus-visible:outline-3 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-principal">
              {e.nombre}
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}
