import { Search } from 'lucide-react'
import { useState, type ComponentProps, type ReactNode } from 'react'
import { normalizar } from '../utiles'
import { Boton } from './Boton'
import { Mensaje } from './Mensaje'

export interface Columna<T> {
  titulo: string
  celda: (fila: T) => ReactNode
  className?: string
}

interface Props<T> {
  columnas: Columna<T>[]
  /** undefined = cargando */
  filas: T[] | undefined
  error: string
  alReintentar: () => void
  /** Texto en el que se busca. */
  textoDe: (fila: T) => string
  buscar: string
  vacio: string
  filtros?: ReactNode
}

export function Tabla<T extends { id: number }>({ columnas, filas, error, alReintentar, textoDe, buscar, vacio, filtros }: Props<T>) {
  const [busqueda, setBusqueda] = useState('')
  const palabras = normalizar(busqueda).split(/\s+/).filter(Boolean)
  const visibles = filas?.filter((f) => {
    const texto = normalizar(textoDe(f))
    return palabras.every((p) => texto.includes(p))
  })

  if (error)
    return (
      <div className="grid justify-items-start gap-4">
        <Mensaje tipo="error">{error}</Mensaje>
        <Boton estilo="borde" onClick={alReintentar}>
          Reintentar
        </Boton>
      </div>
    )
  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <label className="relative min-w-0 flex-1 basis-64">
          <span className="sr-only">{buscar}</span>
          <Search size={20} className="pointer-events-none absolute top-3 left-3.5 text-tinta-suave" aria-hidden />
          <input
            type="search"
            value={busqueda}
            onChange={(e) => setBusqueda(e.target.value)}
            placeholder={buscar}
            className="h-11 w-full rounded-xl border border-borde-control bg-white pr-3 pl-11 text-base placeholder:text-[#637280]"
          />
        </label>
        {filtros}
      </div>
      {visibles?.length ? (
        <>
          {/* Móvil: una tarjeta por fila. La primera columna hace de título */}
          <ul className="grid gap-3 md:hidden">
            {visibles.map((fila) => (
              <li key={fila.id} className="rounded-2xl bg-white p-4 shadow-tarjeta [overflow-wrap:anywhere]">
                {columnas[0].celda(fila)}
                <dl className="mt-3 grid grid-cols-[auto_1fr] items-center gap-x-4 gap-y-2 border-t border-borde pt-3">
                  {columnas.slice(1).map((c) => {
                    const valor = c.celda(fila)
                    // Una celda vacía, como las acciones sobre uno mismo, no necesita su etiqueta
                    if (valor === null || valor === undefined || valor === false || valor === '') return null
                    return (
                      <div key={c.titulo} className="contents">
                        <dt className="text-sm text-tinta-suave">{c.titulo}</dt>
                        <dd className="min-w-0">{valor}</dd>
                      </div>
                    )
                  })}
                </dl>
              </li>
            ))}
          </ul>
          <div className="relative hidden overflow-x-auto rounded-2xl bg-white shadow-tarjeta md:block">
            <table className="w-full text-left text-base tabular-nums">
              <thead>
                <tr className="border-b border-borde text-sm text-tinta-suave">
                  {columnas.map((c) => (
                    <th key={c.titulo} scope="col" className={`px-4 py-3 font-semibold whitespace-nowrap ${c.className ?? ''}`}>
                      {c.titulo}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {visibles.map((fila) => (
                  <tr key={fila.id} className="border-b border-borde last:border-0">
                    {columnas.map((c) => (
                      <td key={c.titulo} className={`px-4 py-3 align-top ${c.className ?? ''}`}>
                        {c.celda(fila)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <p className="rounded-2xl bg-white px-4 py-8 text-tinta-suave shadow-tarjeta" role="status">
          {!filas ? 'Cargando…' : filas.length && busqueda ? `No hay resultados para «${busqueda}».` : vacio}
        </p>
      )}
    </div>
  )
}

export const ESTILO_ICONO =
  'grid size-11 shrink-0 place-items-center rounded-lg text-tinta-suave transition-colors hover:bg-principal-suave hover:text-principal-oscuro'

/** Botón de una fila: solo el icono, con el nombre para lectores de pantalla y al pasar el ratón. */
export function BotonIcono({ etiqueta, ...resto }: { etiqueta: string } & ComponentProps<'button'>) {
  return <button type="button" title={etiqueta} aria-label={etiqueta} className={ESTILO_ICONO} {...resto} />
}

const TONOS = {
  azul: 'bg-principal-suave text-principal-oscuro',
  gris: 'bg-[#e9eef3] text-tinta-suave',
  verde: 'bg-[#e3f4ea] text-exito',
  ambar: 'bg-aviso-suave text-aviso',
}

export function Etiqueta({ tono = 'azul', children }: { tono?: keyof typeof TONOS; children: ReactNode }) {
  return <span className={`inline-block rounded-full px-2.5 py-0.5 text-sm font-[550] ${TONOS[tono]}`}>{children}</span>
}
