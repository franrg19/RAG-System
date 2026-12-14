import { useCallback, useEffect, useState } from 'react'
import type { ErrorApi } from '../../api'
import { useSesion } from '../../context/sesion'

/** Carga una lista de la API. Al recargar mantiene la anterior en pantalla. */
export function useLista<T>(ruta: string) {
  const { pedir } = useSesion()
  const [filas, setFilas] = useState<T[]>()
  const [error, setError] = useState('')

  const recargar = useCallback(async () => {
    try {
      setFilas(await pedir<T[]>('GET', ruta))
      setError('')
    } catch (e) {
      setError((e as ErrorApi).message)
    }
  }, [pedir, ruta])

  useEffect(() => {
    void recargar()
  }, [recargar])

  return { filas, error, recargar }
}
