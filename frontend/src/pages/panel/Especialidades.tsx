import { Eye, EyeOff, Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import type { EspecialidadAdmin } from '../../api'
import { Boton } from '../../components/Boton'
import { CampoTexto } from '../../components/CampoTexto'
import { Dialogo } from '../../components/Dialogo'
import { BotonIcono, Etiqueta, Tabla } from '../../components/Tabla'
import { useSesion } from '../../context/sesion'
import { Seccion } from './Seccion'
import { useLista } from './useLista'

type Abierto = { tipo: 'crear' } | { tipo: 'renombrar' | 'estado' | 'borrar'; especialidad: EspecialidadAdmin }

export function Especialidades() {
  const { pedir } = useSesion()
  const { filas, error, recargar } = useLista<EspecialidadAdmin>('/admin/especialidades')
  const [abierto, setAbierto] = useState<Abierto>()
  const [nombre, setNombre] = useState('')
  const [hecho, setHecho] = useState('')

  const abrir = (nuevo: Abierto) => {
    setHecho('')
    setNombre(nuevo.tipo === 'renombrar' ? nuevo.especialidad.nombre : '')
    setAbierto(nuevo)
  }
  const cerrar = () => setAbierto(undefined)
  const terminar = async (mensaje: string) => {
    cerrar()
    setHecho(mensaje)
    await recargar()
  }
  const campoNombre = (
    <CampoTexto etiqueta="Nombre" value={nombre} onChange={(e) => setNombre(e.target.value)} minLength={2} maxLength={60} required autoFocus />
  )

  return (
    <Seccion
      titulo="Especialidades"
      ayuda="Recepción las usa para filtrar el chat, y los documentos se clasifican con ellas."
      hecho={hecho}
      accion={
        <Boton onClick={() => abrir({ tipo: 'crear' })}>
          <Plus size={20} aria-hidden />
          Nueva especialidad
        </Boton>
      }
    >
      <Tabla
        filas={filas}
        error={error}
        alReintentar={recargar}
        buscar="Buscar especialidad"
        vacio="Todavía no hay especialidades."
        textoDe={(e) => e.nombre}
        columnas={[
          { titulo: 'Nombre', celda: (e) => <span className="font-semibold [overflow-wrap:anywhere]">{e.nombre}</span> },
          { titulo: 'Documentos', celda: (e) => e.documentos },
          {
            titulo: 'Estado',
            celda: (e) => <Etiqueta tono={e.activa ? 'verde' : 'gris'}>{e.activa ? 'Activa' : 'Desactivada'}</Etiqueta>,
          },
          {
            titulo: 'Acciones',
            className: 'w-px',
            celda: (e) => (
              <div className="-my-2 flex">
                <BotonIcono etiqueta={`Renombrar ${e.nombre}`} onClick={() => abrir({ tipo: 'renombrar', especialidad: e })}>
                  <Pencil size={19} aria-hidden />
                </BotonIcono>
                <BotonIcono
                  etiqueta={`${e.activa ? 'Desactivar' : 'Activar'} ${e.nombre}`}
                  onClick={() => abrir({ tipo: 'estado', especialidad: e })}
                >
                  {e.activa ? <EyeOff size={19} aria-hidden /> : <Eye size={19} aria-hidden />}
                </BotonIcono>
                <BotonIcono etiqueta={`Borrar ${e.nombre}`} onClick={() => abrir({ tipo: 'borrar', especialidad: e })}>
                  <Trash2 size={19} aria-hidden />
                </BotonIcono>
              </div>
            ),
          },
        ]}
      />
      {abierto?.tipo === 'crear' && (
        <Dialogo
          titulo="Nueva especialidad"
          accion="Crear"
          enCurso="Creando…"
          alCancelar={cerrar}
          alAceptar={async () => {
            await pedir('POST', '/admin/especialidades', { nombre })
            await terminar(`«${nombre.trim()}» ya aparece en el chat.`)
          }}
        >
          {campoNombre}
        </Dialogo>
      )}
      {abierto?.tipo === 'renombrar' && (
        <Dialogo
          titulo={`Renombrar «${abierto.especialidad.nombre}»`}
          accion="Guardar"
          alCancelar={cerrar}
          alAceptar={async () => {
            await pedir('PATCH', `/admin/especialidades/${abierto.especialidad.id}`, { nombre })
            await terminar(`Ahora se llama «${nombre.trim()}».`)
          }}
        >
          {campoNombre}
          {abierto.especialidad.documentos > 0 && (
            <p className="text-base text-tinta-suave">Sus documentos se actualizan a la vez. Puede tardar unos segundos.</p>
          )}
        </Dialogo>
      )}
      {abierto?.tipo === 'estado' && (
        <Dialogo
          titulo={`¿${abierto.especialidad.activa ? 'Desactivar' : 'Activar'} «${abierto.especialidad.nombre}»?`}
          accion={abierto.especialidad.activa ? 'Desactivar' : 'Activar'}
          alCancelar={cerrar}
          alAceptar={async () => {
            const { id, activa, nombre } = abierto.especialidad
            await pedir('PATCH', `/admin/especialidades/${id}`, { activa: !activa })
            await terminar(`«${nombre}» está ${activa ? 'desactivada' : 'activa'}.`)
          }}
        >
          <p>
            {abierto.especialidad.activa
              ? 'Desaparecerá del chat y sus documentos dejarán de usarse para responder. No se borra nada: puedes volver a activarla.'
              : 'Volverá a aparecer en el chat y se usarán sus documentos para responder.'}
          </p>
        </Dialogo>
      )}
      {abierto?.tipo === 'borrar' && abierto.especialidad.documentos > 0 && (
        <Dialogo titulo={`«${abierto.especialidad.nombre}» tiene documentos`} accion="Entendido" alAceptar={cerrar}>
          <p>
            Para borrarla, primero borra sus documentos ({abierto.especialidad.documentos}) o cámbialos de especialidad en la sección
            Documentos. Si solo quieres que deje de usarse, desactívala.
          </p>
        </Dialogo>
      )}
      {abierto?.tipo === 'borrar' && abierto.especialidad.documentos === 0 && (
        <Dialogo
          titulo={`¿Borrar «${abierto.especialidad.nombre}»?`}
          accion="Borrar"
          enCurso="Borrando…"
          peligro
          alCancelar={cerrar}
          alAceptar={async () => {
            await pedir('DELETE', `/admin/especialidades/${abierto.especialidad.id}`)
            await terminar(`«${abierto.especialidad.nombre}» se ha borrado.`)
          }}
        >
          <p>Desaparecerá del chat y no se puede deshacer. Las preguntas que se hicieron con ella se conservan, pero sin especialidad.</p>
        </Dialogo>
      )}
    </Seccion>
  )
}
