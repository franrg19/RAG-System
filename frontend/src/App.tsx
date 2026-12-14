import { LayoutDashboard } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ErrorApi, llamar, type Configuracion, type Sesion } from './api'
import { Boton } from './components/Boton'
import { Mensaje } from './components/Mensaje'
import { ContextoConfiguracion } from './context/configuracion'
import { ProveedorSesion, useSesion } from './context/sesion'
import { CambiarPassword } from './pages/CambiarPassword'
import { Chat } from './pages/Chat'
import { Login } from './pages/Login'
import { Panel } from './pages/panel/Panel'

async function cargarInicio() {
  const [configuracion, sesion] = await Promise.all([
    llamar<Configuracion>('GET', '/configuracion'),
    llamar<Sesion>('GET', '/auth/yo').catch((e: ErrorApi) => {
      if (e.estado === 401) return null // nadie ha entrado todavía
      throw e
    }),
  ])
  return { configuracion, sesion }
}

export function App() {
  const [inicio, setInicio] = useState<Awaited<ReturnType<typeof cargarInicio>>>()
  const [error, setError] = useState('')
  const [intento, setIntento] = useState(0)

  useEffect(() => {
    let vigente = true
    setError('')
    cargarInicio()
      .then((datos) => {
        if (!vigente) return
        document.title = datos.configuracion.nombre_clinica
        setInicio(datos)
      })
      .catch((e: ErrorApi) => vigente && setError(e.message))
    return () => {
      vigente = false
    }
  }, [intento])

  if (error)
    return (
      <main className="grid min-h-dvh place-content-center justify-items-start gap-5 px-6">
        <Mensaje tipo="error">{error}</Mensaje>
        <Boton onClick={() => setIntento(intento + 1)}>Reintentar</Boton>
      </main>
    )
  if (!inicio) return null

  return (
    <ContextoConfiguracion value={inicio.configuracion}>
      <ProveedorSesion inicial={inicio.sesion}>
        <Pantalla />
      </ProveedorSesion>
    </ContextoConfiguracion>
  )
}

function Pantalla() {
  const { sesion } = useSesion()
  if (!sesion) return <Login />
  // La clave descarta todo lo que hubiera en pantalla si entra otra persona
  return <PantallaConSesion key={sesion.usuario} />
}

function PantallaConSesion() {
  const { sesion } = useSesion()
  const [cambiando, setCambiando] = useState(!!sesion?.debe_cambiar_password)
  const [aviso, setAviso] = useState('')
  const esAdmin = sesion?.rol === 'admin'
  const [enPanel, setEnPanel] = useState(esAdmin)

  if (cambiando)
    return (
      <CambiarPassword
        alTerminar={() => {
          setAviso('Contraseña guardada.')
          setCambiando(false)
        }}
        alCancelar={() => setCambiando(false)}
      />
    )
  const comunes = {
    aviso,
    alCambiarPassword: () => {
      setAviso('')
      setCambiando(true)
    },
  }
  if (enPanel) return <Panel {...comunes} alAbrirChat={() => setEnPanel(false)} />
  return (
    <Chat {...comunes}>
      {esAdmin && (
        <Boton estilo="liso" onClick={() => setEnPanel(true)} aria-label="Panel de administración" className="px-2.5 sm:px-4">
          <LayoutDashboard size={20} aria-hidden />
          <span className="hidden sm:inline">Panel</span>
        </Boton>
      )}
    </Chat>
  )
}
