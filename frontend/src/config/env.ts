/** Base path of the backend API. nginx and the Vite dev proxy both map it to the backend. */
export const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL ?? '/api'

/** Center of Romania, used as the initial map view. */
export const MAP_CENTER: [number, number] = [45.9432, 24.9668]
export const MAP_ZOOM = 6
export const MAP_IMAGERY_URL =
  'https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'
export const MAP_LABELS_URL =
  'https://services.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}'
export const MAP_TILE_MAX_ZOOM = 19
export const PARCEL_NAME_MAX_LENGTH = 100
