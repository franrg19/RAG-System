import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { ErrorApi, llamar, type Sesion } from '../api'

interface ContextoSesion {
  sesion: Sesion | null
  /** Por qué se ha cerrado la sesión, para mostrarlo en el login. */
  aviso: string
  entrar: (usuario: string, password: string) => Promise<void>
  salir: () => Promise<void>
  cambiarPassword: (actual: string, nueva: string) => Promise<void>
  /** Como `llamar`, pero si la sesión ha caducado vuelve al login. */
  pedir: typeof llamar
}

const Contexto = createContext<ContextoSesion | null>(null)

export function useSesion(): ContextoSesion {
  const valor = useContext(Contexto)
  if (!valor) throw new Error('useSesion debe usarse dentro de ProveedorSesion')
  return valor
}

// Se comparten entre pestañas: trabajar en una no debe caducar la otra, y salir de una cierra todas.
const ACTIVIDAD = 'ultima_actividad'
const CERRADA = 'sesion_cerrada'
const AVISO_INACTIVIDAD = 'Hemos cerrado la sesión por inactividad.'

const marcar = (clave: string) => localStorage.setItem(clave, String(Date.now()))

export function ProveedorSesion({ inicial, children }: { inicial: Sesion | null; children: ReactNode }) {
  const [sesion, setSesion] = useState(inicial)
  const [aviso, setAviso] = useState('')
  const ultimoContacto = useRef(Date.now())

  const pedir = useCallback(async <T,>(metodo: string, ruta: string, cuerpo?: unknown): Promise<T> => {
    try {
      const datos = await llamar<T>(metodo, ruta, cuerpo)
      ultimoContacto.current = Date.now()
      return datos
    } catch (e) {
      if (e instanceof ErrorApi && e.estado === 401) {
        setAviso(e.message)
        setSesion(null)
      }
      throw e
    }
  }, [])

  const abrir = (nueva: Sesion) => {
    ultimoContacto.current = Date.now()
    marcar(ACTIVIDAD)
    setAviso('')
    setSesion(nueva)
  }

  const cerrar = useCallback(async (motivo: string) => {
    await llamar('POST', '/auth/logout')
    marcar(CERRADA)
    setAviso(motivo)
    setSesion(null)
  }, [])

  const minutos = sesion?.minutos_inactividad
  useEffect(() => {
    if (!minutos) return
    const limite = minutos * 60_000
    const cadaCuanto = Math.min(60_000, limite / 3)
    const ultimaActividad = () => Number(localStorage.getItem(ACTIVIDAD))
    marcar(ACTIVIDAD)

    const alActuar = () => {
      const inactivo = Date.now() - ultimaActividad()
      // Al despertar el PC, el primer clic no debe revivir una sesión que ya había caducado
      if (inactivo >= limite) revisar()
      else if (inactivo > 1000) marcar(ACTIVIDAD)
    }
    const revisar = () => {
      const actividad = ultimaActividad()
      if (Date.now() - actividad >= limite) {
        setAviso(AVISO_INACTIVIDAD)
        setSesion(null) // la pantalla se oculta aunque no haya conexión; el servidor caduca por su cuenta
        llamar('POST', '/auth/logout').catch(() => {})
      } else if (actividad > ultimoContacto.current && Date.now() - ultimoContacto.current > cadaCuanto) {
        // Leer o escribir también es actividad: se avisa al servidor para que no caduque antes
        pedir('GET', '/auth/yo').catch(() => {})
      }
    }
    const enOtraPestana = (e: StorageEvent) => {
      if (e.key === CERRADA) setSesion(null)
    }

    const reloj = setInterval(revisar, 5000)
    document.addEventListener('visibilitychange', revisar)
    window.addEventListener('pointerdown', alActuar)
    window.addEventListener('keydown', alActuar)
    window.addEventListener('storage', enOtraPestana)
    return () => {
      clearInterval(reloj)
      document.removeEventListener('visibilitychange', revisar)
      window.removeEventListener('pointerdown', alActuar)
      window.removeEventListener('keydown', alActuar)
      window.removeEventListener('storage', enOtraPestana)
    }
  }, [minutos, pedir])

  return (
    <Contexto
      value={{
        sesion,
        aviso,
        pedir,
        entrar: async (usuario, password) => abrir(await llamar<Sesion>('POST', '/auth/login', { usuario, password })),
        salir: () => cerrar(''),
        cambiarPassword: async (actual, nueva) =>
          abrir(await pedir<Sesion>('POST', '/auth/cambiar-password', { actual, nueva })),
      }}
    >
      {children}
    </Contexto>
  )
}
