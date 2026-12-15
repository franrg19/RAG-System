export class ErrorApi extends Error {
  constructor(
    readonly estado: number, // 0 = sin conexión
    mensaje: string,
  ) {
    super(mensaje)
  }
}

export interface Configuracion {
  nombre_clinica: string
  logo_url: string
}

export interface Sesion {
  usuario: string
  rol: 'recepcion' | 'admin'
  debe_cambiar_password: boolean
  minutos_inactividad: number
}

const SIN_CONEXION = 'No hay conexión con el servidor. Comprueba la red y vuelve a intentarlo.'

export async function llamar<T>(metodo: string, ruta: string, cuerpo?: unknown): Promise<T> {
  let respuesta: Response
  try {
    respuesta = await fetch(`/api${ruta}`, {
      method: metodo,
      headers: cuerpo === undefined || cuerpo instanceof FormData ? undefined : { 'Content-Type': 'application/json' },
      body: cuerpo === undefined || cuerpo instanceof FormData ? cuerpo : JSON.stringify(cuerpo),
    })
  } catch {
    throw new ErrorApi(0, SIN_CONEXION)
  }
  if (respuesta.status === 204) return undefined as T
  const datos = await respuesta.json().catch(() => null)
  if (respuesta.ok && datos !== null) return datos as T
  // Sin JSON no ha contestado nuestra API, sino el servidor que hay delante
  if (datos === null) throw new ErrorApi(0, SIN_CONEXION)
  const detalle = typeof datos.detail === 'string' ? datos.detail : 'Algo ha fallado. Vuelve a intentarlo.'
  throw new ErrorApi(respuesta.status, detalle)
}

export interface Especialidad {
  id: number
  nombre: string
}

export interface Respuesta {
  consulta_id: number
  tipo: 'respondida' | 'sin_informacion' | 'clinica' | 'aclaracion'
  respuesta_directa: string
  detalle: string
  opciones: { especialidad_id: number; especialidad: string; dato: string }[]
  fuentes: { documento_id: number; documento: string; especialidad: string; fecha_actualizacion: string }[]
}

export interface Documento {
  id: number
  titulo: string
  especialidad_id: number | null
  especialidad: string
  categoria: string
  fecha_actualizacion: string
  nombre_archivo: string
  subido_en: string
}

export interface EspecialidadAdmin extends Especialidad {
  activa: boolean
  documentos: number
}

export interface Usuario {
  id: number
  usuario: string
  rol: 'recepcion' | 'admin'
  activo: boolean
  bloqueado: boolean
  debe_cambiar_password: boolean
  creado_en: string
}

export interface PreguntaSinRespuesta {
  id: number
  pregunta: string
  especialidad: string | null
  veces: number
  ultima_vez: string
}

export interface Valoracion {
  id: number
  valor: 1 | -1
  pregunta: string
  respuesta: string
  especialidad: string | null
  fuentes: Respuesta['fuentes']
  usuario: string
  fecha: string
}
