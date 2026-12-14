import { Check, Copy, KeyRound, Plus, UserCheck, UserX } from 'lucide-react'
import { useState } from 'react'
import type { Usuario } from '../../api'
import { Boton } from '../../components/Boton'
import { CampoSelect } from '../../components/CampoSelect'
import { CampoTexto } from '../../components/CampoTexto'
import { Dialogo } from '../../components/Dialogo'
import { BotonIcono, Etiqueta, Tabla } from '../../components/Tabla'
import { useSesion } from '../../context/sesion'
import { copiarAlPortapapeles, fecha } from '../../utiles'
import { Seccion } from './Seccion'
import { useLista } from './useLista'

type Abierto =
  | { tipo: 'crear' }
  | { tipo: 'resetear' | 'estado'; usuario: Usuario }
  | { tipo: 'temporal'; nombre: string; password: string }

interface ConTemporal {
  usuario: Usuario
  password_temporal: string
}

function Estado({ u }: { u: Usuario }) {
  if (!u.activo) return <Etiqueta tono="gris">Desactivado</Etiqueta>
  if (u.bloqueado) return <Etiqueta tono="ambar">Bloqueado</Etiqueta>
  if (u.debe_cambiar_password) return <Etiqueta tono="ambar">Contraseña temporal</Etiqueta>
  return <Etiqueta tono="verde">Activo</Etiqueta>
}

export function Usuarios() {
  const { pedir, sesion } = useSesion()
  const { filas, error, recargar } = useLista<Usuario>('/admin/usuarios')
  const [abierto, setAbierto] = useState<Abierto>()
  const [nombre, setNombre] = useState('')
  const [rol, setRol] = useState('recepcion')
  const [hecho, setHecho] = useState('')

  const abrir = (nuevo: Abierto) => {
    setHecho('')
    setNombre('')
    setRol('recepcion')
    setAbierto(nuevo)
  }
  const cerrar = () => setAbierto(undefined)
  const mostrarTemporal = ({ usuario, password_temporal }: ConTemporal) => {
    setAbierto({ tipo: 'temporal', nombre: usuario.usuario, password: password_temporal })
    void recargar()
  }

  return (
    <Seccion
      titulo="Usuarios"
      ayuda="Recepción solo ve el chat. Administración ve el chat y este panel."
      hecho={hecho}
      accion={
        <Boton onClick={() => abrir({ tipo: 'crear' })}>
          <Plus size={20} aria-hidden />
          Nuevo usuario
        </Boton>
      }
    >
      <Tabla
        filas={filas}
        error={error}
        alReintentar={recargar}
        buscar="Buscar usuario"
        vacio="No hay usuarios."
        textoDe={(u) => u.usuario}
        columnas={[
          {
            titulo: 'Usuario',
            className: 'min-w-44',
            celda: (u) => (
              <span className="font-semibold [overflow-wrap:anywhere]">
                {u.usuario}
                {u.usuario === sesion?.usuario && <span className="font-normal text-tinta-suave"> (tú)</span>}
              </span>
            ),
          },
          { titulo: 'Rol', celda: (u) => (u.rol === 'admin' ? 'Administración' : 'Recepción') },
          { titulo: 'Estado', celda: (u) => <Estado u={u} /> },
          { titulo: 'Alta', celda: (u) => fecha(u.creado_en.slice(0, 10)) },
          {
            titulo: 'Acciones',
            className: 'w-px',
            celda: (u) =>
              u.usuario !== sesion?.usuario && (
                <div className="-my-2 flex">
                  <BotonIcono etiqueta={`Resetear la contraseña de ${u.usuario}`} onClick={() => abrir({ tipo: 'resetear', usuario: u })}>
                    <KeyRound size={19} aria-hidden />
                  </BotonIcono>
                  <BotonIcono
                    etiqueta={`${u.activo ? 'Desactivar' : 'Activar'} a ${u.usuario}`}
                    onClick={() => abrir({ tipo: 'estado', usuario: u })}
                  >
                    {u.activo ? <UserX size={19} aria-hidden /> : <UserCheck size={19} aria-hidden />}
                  </BotonIcono>
                </div>
              ),
          },
        ]}
      />
      {abierto?.tipo === 'crear' && (
        <Dialogo
          titulo="Nuevo usuario"
          accion="Crear"
          enCurso="Creando…"
          alCancelar={cerrar}
          alAceptar={async () => mostrarTemporal(await pedir<ConTemporal>('POST', '/admin/usuarios', { usuario: nombre, rol }))}
        >
          <CampoTexto
            etiqueta="Usuario o email"
            ayuda="Sin espacios ni acentos. Por ejemplo, ana.recepcion"
            value={nombre}
            onChange={(e) => setNombre(e.target.value)}
            pattern="\s*[A-Za-z0-9._@+\-]{3,100}\s*"
            title="Entre 3 y 100 caracteres: letras sin acentos, números y . _ @ + -"
            autoCapitalize="none"
            autoComplete="off"
            spellCheck={false}
            required
            autoFocus
          />
          <CampoSelect etiqueta="Rol" value={rol} onChange={(e) => setRol(e.target.value)}>
            <option value="recepcion">Recepción (solo el chat)</option>
            <option value="admin">Administración (chat y panel)</option>
          </CampoSelect>
        </Dialogo>
      )}
      {abierto?.tipo === 'resetear' && (
        <Dialogo
          titulo={`¿Resetear la contraseña de ${abierto.usuario.usuario}?`}
          accion="Resetear"
          enCurso="Reseteando…"
          alCancelar={cerrar}
          alAceptar={async () =>
            mostrarTemporal(await pedir<ConTemporal>('POST', `/admin/usuarios/${abierto.usuario.id}/resetear-password`))
          }
        >
          <p>
            Su contraseña actual dejará de servir y se cerrará su sesión. Te daremos una temporal. Si estaba bloqueado, también se
            desbloquea.
          </p>
        </Dialogo>
      )}
      {abierto?.tipo === 'estado' && (
        <Dialogo
          titulo={`¿${abierto.usuario.activo ? 'Desactivar' : 'Activar'} a ${abierto.usuario.usuario}?`}
          accion={abierto.usuario.activo ? 'Desactivar' : 'Activar'}
          alCancelar={cerrar}
          alAceptar={async () => {
            const { id, activo, usuario } = abierto.usuario
            await pedir('PATCH', `/admin/usuarios/${id}`, { activo: !activo })
            cerrar()
            setHecho(`${usuario} ${activo ? 'ya no puede entrar' : 'puede volver a entrar'}.`)
            await recargar()
          }}
        >
          <p>
            {abierto.usuario.activo
              ? 'Se cerrará su sesión y no podrá entrar. Su historial se conserva y puedes volver a activarlo.'
              : 'Podrá entrar con la contraseña que tenía.'}
          </p>
        </Dialogo>
      )}
      {abierto?.tipo === 'temporal' && <Temporal nombre={abierto.nombre} password={abierto.password} alCerrar={cerrar} />}
    </Seccion>
  )
}

function Temporal({ nombre, password, alCerrar }: { nombre: string; password: string; alCerrar: () => void }) {
  const [copiado, setCopiado] = useState(false)
  return (
    <Dialogo titulo={`Contraseña temporal de ${nombre}`} accion="Ya la tengo" alAceptar={alCerrar}>
      <p>Entrégasela en persona o por teléfono. Al entrar tendrá que crear una propia.</p>
      <div className="flex flex-wrap items-center gap-3 rounded-xl bg-fondo p-4">
        <code className="flex-1 font-mono text-2xl font-semibold tracking-wider select-all">{password}</code>
        <Boton estilo="borde" onClick={async () => setCopiado(await copiarAlPortapapeles(password))}>
          {copiado ? <Check size={20} aria-hidden /> : <Copy size={20} aria-hidden />}
          {copiado ? 'Copiada' : 'Copiar'}
        </Boton>
      </div>
      <p className="font-[550] text-aviso">No se podrá volver a ver. Si se pierde, habrá que resetearla.</p>
    </Dialogo>
  )
}
