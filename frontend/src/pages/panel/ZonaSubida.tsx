import { Upload } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Boton } from '../../components/Boton'

export const FORMATOS = ['.pdf', '.docx', '.md', '.txt']
export const MAXIMO_MB = 20

export function problemaCon(archivo: File): string {
  if (!FORMATOS.some((f) => archivo.name.toLowerCase().endsWith(f))) return 'formato no admitido'
  if (archivo.size > MAXIMO_MB * 1024 * 1024) return `supera los ${MAXIMO_MB} MB`
  if (archivo.size === 0) return 'está vacío'
  return ''
}

/** Se puede soltar en cualquier punto de la ventana, no solo en el recuadro. */
export function ZonaSubida({ activa, alRecibir }: { activa: boolean; alRecibir: (archivos: File[]) => void }) {
  const selector = useRef<HTMLInputElement>(null)
  const [encima, setEncima] = useState(false)
  const recibir = useRef(alRecibir)
  recibir.current = alRecibir

  useEffect(() => {
    const sobre = (e: DragEvent) => {
      if (!e.dataTransfer?.types.includes('Files') || enCampoDeArchivo(e)) return
      e.preventDefault() // sin esto, el navegador abriría el archivo y saldría de la aplicación
      e.dataTransfer.dropEffect = activa ? 'copy' : 'none'
      setEncima(activa)
    }
    const fuera = (e: DragEvent) => {
      if (!e.relatedTarget) setEncima(false)
    }
    const soltar = (e: DragEvent) => {
      if (!e.dataTransfer?.files.length || enCampoDeArchivo(e)) return
      e.preventDefault()
      setEncima(false)
      if (activa) recibir.current([...e.dataTransfer.files])
    }
    window.addEventListener('dragover', sobre)
    window.addEventListener('dragleave', fuera)
    window.addEventListener('drop', soltar)
    return () => {
      window.removeEventListener('dragover', sobre)
      window.removeEventListener('dragleave', fuera)
      window.removeEventListener('drop', soltar)
    }
  }, [activa])

  return (
    <div
      className={`mb-6 flex flex-wrap items-center gap-x-5 gap-y-3 rounded-2xl border-2 border-dashed px-5 py-5 transition-colors ${
        encima ? 'border-principal bg-principal-suave' : 'border-borde-control bg-white'
      }`}
    >
      <Upload size={28} className="shrink-0 text-principal" aria-hidden />
      <div className="min-w-0 flex-1 basis-56">
        <p className="font-semibold">{encima ? 'Suelta para subirlo' : 'Arrastra aquí tus documentos'}</p>
        <p className="text-sm text-tinta-suave">PDF con texto, Word (DOCX), Markdown o TXT. Hasta {MAXIMO_MB} MB cada uno.</p>
      </div>
      <Boton onClick={() => selector.current?.click()}>Elegir archivos</Boton>
      <input
        ref={selector}
        type="file"
        multiple
        accept={FORMATOS.join(',')}
        hidden
        onChange={(e) => {
          alRecibir([...(e.target.files ?? [])])
          e.target.value = '' // permite volver a elegir el mismo archivo
        }}
      />
    </div>
  )
}

/** El campo de «Reemplazar» ya sabe recibir archivos por su cuenta. */
const enCampoDeArchivo = (e: DragEvent) => (e.target as HTMLInputElement).type === 'file'
