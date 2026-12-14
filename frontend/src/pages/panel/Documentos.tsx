import { Download, Pencil, RefreshCw, Trash2 } from 'lucide-react'
import { useState } from 'react'
import type { Documento, EspecialidadAdmin } from '../../api'
import { CampoSelect } from '../../components/CampoSelect'
import { CampoTexto } from '../../components/CampoTexto'
import { Dialogo } from '../../components/Dialogo'
import { Mensaje } from '../../components/Mensaje'
import { BotonIcono, ESTILO_ICONO, Etiqueta, Tabla } from '../../components/Tabla'
import { useSesion } from '../../context/sesion'
import { fecha, hoy } from '../../utiles'
import { Seccion } from './Seccion'
import { useLista } from './useLista'
import { FORMATOS, MAXIMO_MB, problemaCon, ZonaSubida } from './ZonaSubida'

const CATEGORIAS: Record<string, string> = {
  tarifas: 'Tarifas',
  citas: 'Citas',
  aseguradoras: 'Aseguradoras',
  preparacion_pruebas: 'Preparación de pruebas',
  documentacion: 'Documentación',
  horarios_agenda: 'Horarios y agenda',
  normas_internas: 'Normas internas',
  derivaciones: 'Derivaciones',
}

type Abierto = { tipo: 'editar' | 'reemplazar' | 'borrar'; documento: Documento }

export function Documentos() {
  const { pedir } = useSesion()
  const { filas, error, recargar } = useLista<Documento>('/admin/documentos')
  const { filas: especialidades = [], error: errorEspecialidades } = useLista<EspecialidadAdmin>('/admin/especialidades')
  // Al soltar varios archivos se etiquetan de uno en uno
  const [cola, setCola] = useState<File[]>([])
  const [total, setTotal] = useState(0)
  const [abierto, setAbierto] = useState<Abierto>()
  const [filtro, setFiltro] = useState('')
  const [hecho, setHecho] = useState('')
  const [rechazados, setRechazados] = useState('')

  const recibir = (archivos: File[]) => {
    setHecho('')
    const problemas = archivos.filter(problemaCon).map((a) => `«${a.name}»: ${problemaCon(a)}.`)
    setRechazados(problemas.length ? `${problemas.join(' ')} Usa PDF, Word (DOCX), Markdown o TXT, de hasta ${MAXIMO_MB} MB.` : '')
    const validos = archivos.filter((a) => !problemaCon(a))
    setCola(validos)
    setTotal(validos.length)
  }

  const terminar = async (mensaje: string) => {
    setAbierto(undefined)
    setHecho(mensaje)
    await recargar()
  }
  const siguiente = () => setCola((c) => c.slice(1))
  const abrir = (tipo: Abierto['tipo'], documento: Documento) => {
    setHecho('')
    setRechazados('')
    setAbierto({ tipo, documento })
  }

  return (
    <Seccion
      titulo="Documentos"
      ayuda="El chat solo responde con lo que hay aquí. Sube información del negocio, nunca datos de pacientes."
      hecho={hecho}
    >
      <ZonaSubida activa={!cola.length && !abierto} alRecibir={recibir} />
      {(rechazados || errorEspecialidades) && (
        <div className="mb-5">
          <Mensaje tipo="error">{rechazados || `No se han podido cargar las especialidades. ${errorEspecialidades}`}</Mensaje>
        </div>
      )}
      <Tabla
        filas={filas?.filter((d) => !filtro || String(d.especialidad_id ?? 'general') === filtro)}
        error={error}
        alReintentar={recargar}
        buscar="Buscar documento"
        vacio={filtro ? 'No hay documentos con ese filtro.' : 'Todavía no hay documentos. Sube el primero arriba.'}
        textoDe={(d) => `${d.titulo} ${d.nombre_archivo} ${d.especialidad} ${CATEGORIAS[d.categoria]}`}
        filtros={
          <select
            aria-label="Filtrar por especialidad"
            value={filtro}
            onChange={(e) => setFiltro(e.target.value)}
            className="h-11 max-w-full rounded-xl border border-borde-control bg-white px-3 text-base"
          >
            <option value="">Todas las especialidades</option>
            <option value="general">General</option>
            {especialidades.map((e) => (
              <option key={e.id} value={e.id}>
                {e.nombre}
              </option>
            ))}
          </select>
        }
        columnas={[
          {
            titulo: 'Documento',
            className: 'min-w-48',
            celda: (d) => (
              <>
                <span className="block font-semibold [overflow-wrap:anywhere]">{d.titulo}</span>
                <span className="block text-sm [overflow-wrap:anywhere] text-tinta-suave">{d.nombre_archivo}</span>
              </>
            ),
          },
          {
            titulo: 'Etiquetas',
            celda: (d) => (
              <>
                <Etiqueta tono={d.especialidad_id === null ? 'gris' : 'azul'}>{d.especialidad}</Etiqueta>
                <span className="mt-1 block text-sm text-tinta-suave">{CATEGORIAS[d.categoria]}</span>
              </>
            ),
          },
          { titulo: 'Actualizado', celda: (d) => fecha(d.fecha_actualizacion) },
          {
            titulo: 'Acciones',
            className: 'w-px',
            celda: (d) => (
              <div className="-my-2 flex">
                <BotonIcono etiqueta={`Editar etiquetas de ${d.titulo}`} onClick={() => abrir('editar', d)}>
                  <Pencil size={19} aria-hidden />
                </BotonIcono>
                <BotonIcono etiqueta={`Reemplazar el archivo de ${d.titulo}`} onClick={() => abrir('reemplazar', d)}>
                  <RefreshCw size={19} aria-hidden />
                </BotonIcono>
                <a
                  href={`/api/admin/documentos/${d.id}/archivo`}
                  download
                  title={`Descargar ${d.titulo}`}
                  aria-label={`Descargar ${d.titulo}`}
                  className={ESTILO_ICONO}
                >
                  <Download size={19} aria-hidden />
                </a>
                <BotonIcono etiqueta={`Borrar ${d.titulo}`} onClick={() => abrir('borrar', d)}>
                  <Trash2 size={19} aria-hidden />
                </BotonIcono>
              </div>
            ),
          },
        ]}
      />

      {cola.length > 0 && (
        <FormularioEtiquetas
          key={cola.length}
          titulo={total > 1 ? `Subir documento (${total - cola.length + 1} de ${total})` : 'Subir documento'}
          archivo={cola[0].name}
          accion="Subir"
          enCurso="Subiendo…"
          inicial={{
            titulo: tituloDesde(cola[0].name),
            ambito: '',
            categoria: '',
            fecha_actualizacion: hoy(),
          }}
          especialidades={especialidades.filter((e) => e.activa)}
          alCancelar={siguiente}
          alGuardar={async (etiquetas) => {
            const datos = new FormData()
            datos.append('archivo', cola[0])
            for (const [campo, valor] of Object.entries(etiquetas)) datos.append(campo, valor)
            await pedir('POST', '/admin/documentos', datos)
            siguiente()
            await terminar(`«${etiquetas.titulo}» ya está disponible en el chat.`)
          }}
        />
      )}
      {abierto?.tipo === 'editar' && (
        <FormularioEtiquetas
          titulo="Editar etiquetas"
          archivo={abierto.documento.nombre_archivo}
          accion="Guardar"
          inicial={{
            titulo: abierto.documento.titulo,
            ambito: String(abierto.documento.especialidad_id ?? 'general'),
            categoria: abierto.documento.categoria,
            fecha_actualizacion: abierto.documento.fecha_actualizacion,
          }}
          especialidades={especialidades.filter((e) => e.activa || e.id === abierto.documento.especialidad_id)}
          alCancelar={() => setAbierto(undefined)}
          alGuardar={async ({ ambito, ...etiquetas }) => {
            await pedir('PATCH', `/admin/documentos/${abierto.documento.id}`, {
              ...etiquetas,
              especialidad_id: ambito === 'general' ? null : Number(ambito),
            })
            await terminar(`Se han guardado los cambios de «${etiquetas.titulo}».`)
          }}
        />
      )}
      {abierto?.tipo === 'reemplazar' && (
        <Reemplazar
          documento={abierto.documento}
          alCancelar={() => setAbierto(undefined)}
          alTerminar={() => terminar(`«${abierto.documento.titulo}» se ha actualizado. El chat ya usa la versión nueva.`)}
        />
      )}
      {abierto?.tipo === 'borrar' && (
        <Dialogo
          titulo={`¿Borrar «${abierto.documento.titulo}»?`}
          accion="Borrar"
          enCurso="Borrando…"
          peligro
          alCancelar={() => setAbierto(undefined)}
          alAceptar={async () => {
            await pedir('DELETE', `/admin/documentos/${abierto.documento.id}`)
            await terminar(`«${abierto.documento.titulo}» se ha borrado.`)
          }}
        >
          <p>El chat dejará de usar esta información. No se puede deshacer: descarga antes el archivo si quieres conservarlo.</p>
        </Dialogo>
      )}
    </Seccion>
  )
}

/** «tarifas_2026.pdf» → «Tarifas 2026» */
function tituloDesde(archivo: string): string {
  const texto = archivo.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').trim()
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}

interface Etiquetas {
  titulo: string
  ambito: string
  categoria: string
  fecha_actualizacion: string
}

interface PropsFormulario {
  titulo: string
  archivo: string
  accion: string
  enCurso?: string
  inicial: Etiquetas
  especialidades: EspecialidadAdmin[]
  alGuardar: (etiquetas: Etiquetas) => Promise<void>
  alCancelar: () => void
}

function FormularioEtiquetas({ titulo, archivo, accion, enCurso, inicial, especialidades, alGuardar, alCancelar }: PropsFormulario) {
  const [valores, setValores] = useState(inicial)
  const campo = (nombre: keyof Etiquetas) => ({
    value: valores[nombre],
    onChange: (e: { target: { value: string } }) => setValores((v) => ({ ...v, [nombre]: e.target.value })),
    required: true,
  })
  return (
    <Dialogo
      titulo={titulo}
      accion={accion}
      enCurso={enCurso}
      alCancelar={alCancelar}
      alAceptar={() => alGuardar({ ...valores, titulo: valores.titulo.trim() })}
    >
      <p className="-mt-3 text-base [overflow-wrap:anywhere] text-tinta-suave">{archivo}</p>
      <CampoTexto etiqueta="Título" ayuda="Es el nombre que verá recepción como fuente." maxLength={200} autoFocus {...campo('titulo')} />
      <CampoSelect etiqueta="Especialidad" {...campo('ambito')}>
        <option value="" disabled>
          Elige una
        </option>
        <option value="general">General (vale para toda la clínica)</option>
        {especialidades.map((e) => (
          <option key={e.id} value={e.id}>
            {e.nombre}
          </option>
        ))}
      </CampoSelect>
      <div className="grid gap-5 sm:grid-cols-2">
        <CampoSelect etiqueta="Categoría" {...campo('categoria')}>
          <option value="" disabled>
            Elige una
          </option>
          {Object.entries(CATEGORIAS).map(([clave, nombre]) => (
            <option key={clave} value={clave}>
              {nombre}
            </option>
          ))}
        </CampoSelect>
        <CampoTexto etiqueta="Fecha de actualización" type="date" {...campo('fecha_actualizacion')} />
      </div>
    </Dialogo>
  )
}

interface PropsReemplazar {
  documento: Documento
  alCancelar: () => void
  alTerminar: () => Promise<void>
}

function Reemplazar({ documento, alCancelar, alTerminar }: PropsReemplazar) {
  const { pedir } = useSesion()
  const [archivo, setArchivo] = useState<File>()
  const [dia, setDia] = useState(hoy())
  const problema = archivo && problemaCon(archivo)
  return (
    <Dialogo
      titulo={`Reemplazar «${documento.titulo}»`}
      accion="Reemplazar"
      enCurso="Subiendo…"
      alCancelar={alCancelar}
      alAceptar={async () => {
        if (!archivo || problema) return
        const datos = new FormData()
        datos.append('archivo', archivo)
        datos.append('fecha_actualizacion', dia)
        await pedir('PUT', `/admin/documentos/${documento.id}/archivo`, datos)
        await alTerminar()
      }}
    >
      <p>La versión actual se sustituye por completo. El título y las etiquetas se mantienen.</p>
      <CampoTexto
        etiqueta="Archivo nuevo"
        type="file"
        accept={FORMATOS.join(',')}
        required
        autoFocus
        error={problema ? `Este archivo no sirve: ${problema}.` : undefined}
        onChange={(e) => setArchivo(e.target.files?.[0])}
        className="w-full rounded-xl border-2 border-borde-control p-2 text-base file:mr-3 file:min-h-9 file:cursor-pointer file:rounded-lg file:bg-principal-suave file:px-3 file:font-[550] file:text-principal-oscuro"
      />
      <CampoTexto etiqueta="Fecha de actualización" type="date" required value={dia} onChange={(e) => setDia(e.target.value)} />
    </Dialogo>
  )
}
