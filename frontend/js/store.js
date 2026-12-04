// Caché de catálogos de referencia (sucursales, categorías, proveedores) compartida entre vistas.
import { api } from "./api.js";

const cache = new Map();

export async function lookup(name) {
  if (!cache.has(name)) cache.set(name, api.get(`/${name}`));
  try {
    return await cache.get(name);
  } catch (error) {
    cache.delete(name);
    throw error;
  }
}

export function invalidate(name) {
  cache.delete(name);
}
