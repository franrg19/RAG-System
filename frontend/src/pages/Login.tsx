import { useRef, useState, type FormEvent } from 'react'
import { ErrorApi } from '../api'
import { Boton } from '../components/Boton'
import { CampoPassword } from '../components/CampoPassword'
import { CampoTexto } from '../components/CampoTexto'
import { Logo } from '../components/Logo'
import { Mensaje } from '../components/Mensaje'
import { useSesion } from '../context/sesion'

export function Login() {
  const { entrar, aviso } = useSesion()
  const [usuario, setUsuario] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)
  const campoPassword = useRef<HTMLInputElement>(null)

  const enviar = async (e: FormEvent) => {
    e.preventDefault()
    if (enviando) return
    setEnviando(true)
    setError('')
    try {
      await entrar(usuario, password)
    } catch (err) {
      const fallo = err as ErrorApi
      setError(fallo.message)
      setEnviando(false)
      if (fallo.estado !== 0) setPassword('')
      campoPassword.current?.focus()
    }
  }

  return (
    <main className="grid min-h-dvh place-items-center px-4 py-8">
      <div className="w-full max-w-[440px]">
        <div className="overflow-hidden rounded-2xl bg-white shadow-tarjeta">
          <div className="flex justify-center bg-marca px-6 py-6 text-white">
            <Logo className="h-auto w-full max-w-[340px]" />
          </div>
          <div className="px-6 py-8 sm:px-10 sm:py-9">
            <h1 className="mb-6 text-2xl font-[650] tracking-tight">Inicia sesión</h1>
            <form onSubmit={enviar} className="grid gap-5">
              {aviso && !error && <Mensaje tipo="info">{aviso}</Mensaje>}
              <CampoTexto
                etiqueta="Usuario o email"
                value={usuario}
                onChange={(e) => setUsuario(e.target.value)}
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                maxLength={200}
                required
                autoFocus
              />
              <CampoPassword
                ref={campoPassword}
                etiqueta="Contraseña"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                maxLength={1000}
                required
              />
              {error && <Mensaje tipo="error">{error}</Mensaje>}
              <Boton type="submit" disabled={enviando} className="min-h-13 text-lg">
                {enviando ? 'Entrando…' : 'Entrar'}
              </Boton>
            </form>
          </div>
        </div>
        <p className="mt-5 px-6 text-[15px] text-tinta-suave sm:px-10">
          Tras 5 intentos fallidos, el acceso se bloquea 15 minutos. Si has olvidado la contraseña, pide una nueva a
          administración.
        </p>
      </div>
    </main>
  )
}
