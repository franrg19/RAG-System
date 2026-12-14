export async function copiarAlPortapapeles(texto: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(texto)
    return true
  } catch {
    // Permiso denegado: queda el método antiguo, que copia lo que esté seleccionado
    const foco = document.activeElement as HTMLElement | null
    const auxiliar = document.createElement('textarea')
    auxiliar.value = texto
    auxiliar.className = 'fixed top-0 opacity-0'
    // Con un diálogo abierto, lo que hay fuera no se puede seleccionar
    const contenedor = document.querySelector('dialog[open]') ?? document.body
    contenedor.append(auxiliar)
    auxiliar.select()
    const copiado = document.execCommand('copy')
    auxiliar.remove()
    foco?.focus()
    return copiado
  }
}

/** «2026-11-02» → «02/11/2026» */
export const fecha = (iso: string) => iso.split('-').reverse().join('/')

const FORMATO = new Intl.DateTimeFormat('es-ES', {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})
export const fechaYHora = (iso: string) => FORMATO.format(new Date(iso)).replace(',', '')

/** La fecha de hoy en el equipo, no en UTC: de madrugada serían días distintos. */
export function hoy(): string {
  const d = new Date()
  return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((n) => String(n).padStart(2, '0')).join('-')
}

/** Para buscar sin distinguir mayúsculas ni acentos. */
export const normalizar = (texto: string) => texto.toLowerCase().normalize('NFD').replace(/\p{Diacritic}/gu, '')
