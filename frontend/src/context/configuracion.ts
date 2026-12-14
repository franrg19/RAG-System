import { createContext, useContext } from 'react'
import type { Configuracion } from '../api'

export const ContextoConfiguracion = createContext<Configuracion>({ nombre_clinica: '', logo_url: '' })
export const useConfiguracion = () => useContext(ContextoConfiguracion)
