import { useRef, useState, type FormEvent } from 'react'
import { ErrorApi } from '../api'
import { Boton } from '../components/Boton'
import { Cabecera } from '../components/Cabecera'
import { CampoPassword } from '../components/CampoPassword'
import { Mensaje } from '../components/Mensaje'
import { useSesion } from '../context/sesion'

const MINIMO = 10

export function CambiarPassword({ alTerminar, alCancelar }: { alTerminar: () => void; alCancelar: () => void }) {
  const { sesion, cambiarPassword } = useSesion()
  // Se fija al entrar: al guardar, el dato de la sesión cambia antes de salir de esta pantalla
  const [obligatorio] = useState(!!sesion?.debe_cambiar_password)
  const [actual, setActual] = useState('')
  const [nueva, setNueva] = useState('')
  const [repetida, setRepetida] = useState('')
  const [errores, setErrores] = useState<{ nueva?: string; repetida?: string; general?: string }>({})
  const [enviando, setEnviando] = useState(false)
  const campoActual = useRef<HTMLInputElement>(null)
  const campoNueva = useRef<HTMLInputElement>(null)
  const campoRepetida = useRef<HTMLInputElement>(null)

  const enviar = async (e: FormEvent) => {
    e.preventDefault()
    if (enviando) return
    if (nueva.length < MINIMO) {
      setErrores({ nueva: `Faltan ${MINIMO - nueva.length} caracteres para llegar a ${MINIMO}.` })
      campoNueva.current?.focus()
      return
    }
    if (nueva !== repetida) {
      setErrores({ repetida: 'No coincide con la contraseña nueva.' })
      campoRepetida.current?.focus()
      return
    }
    setEnviando(true)
    setErrores({})
    try {
      await cambiarPassword(actual, nueva)
      alTerminar()
    } catch (err) {
      setErrores({ general: (err as ErrorApi).message })
      setEnviando(false)
      campoActual.current?.focus()
    }
  }

  return (
    <div className="flex min-h-dvh flex-col">
      <Cabecera />
      <main className="mx-auto w-full max-w-[520px] px-4 py-8 sm:py-12">
        <h1 className="text-[28px] leading-tight font-[650] tracking-tight">
          {obligatorio ? 'Crea tu contraseña' : 'Cambia tu contraseña'}
        </h1>
        <p className="mt-2 mb-6 text-tinta-suave">
          {obligatorio
            ? 'Has entrado con una contraseña temporal. Crea una propia para continuar.'
            : 'Al guardarla se cerrará tu sesión en los demás equipos.'}
        </p>
        <form onSubmit={enviar} className="grid gap-5 rounded-2xl bg-white p-6 shadow-tarjeta sm:p-8">
          <input type="text" autoComplete="username" value={sesion?.usuario ?? ''} readOnly hidden />
          <CampoPassword
            ref={campoActual}
            etiqueta={obligatorio ? 'Contraseña temporal' : 'Contraseña actual'}
            value={actual}
            onChange={(e) => setActual(e.target.value)}
            autoComplete="current-password"
            maxLength={1000}
            required
            autoFocus
          />
          <CampoPassword
            ref={campoNueva}
            etiqueta="Contraseña nueva"
            ayuda={`Al menos ${MINIMO} caracteres. Una frase corta es fácil de recordar.`}
            error={errores.nueva}
            value={nueva}
            onChange={(e) => {
              setNueva(e.target.value)
              setErrores({})
            }}
            autoComplete="new-password"
            maxLength={128}
            required
          />
          <CampoPassword
            ref={campoRepetida}
            etiqueta="Repite la contraseña nueva"
            error={errores.repetida}
            value={repetida}
            onChange={(e) => {
              setRepetida(e.target.value)
              setErrores({})
            }}
            autoComplete="new-password"
            maxLength={128}
            required
          />
          {errores.general && <Mensaje tipo="error">{errores.general}</Mensaje>}
          <div className="mt-1 flex flex-wrap gap-3">
            <Boton type="submit" disabled={enviando} className="min-h-13 flex-1 text-lg">
              {enviando ? 'Guardando…' : 'Guardar contraseña'}
            </Boton>
            {!obligatorio && (
              <Boton estilo="borde" onClick={alCancelar} className="min-h-13 px-6">
                Cancelar
              </Boton>
            )}
          </div>
        </form>
      </main>
    </div>
  )
}
