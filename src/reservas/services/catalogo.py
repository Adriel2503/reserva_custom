"""
Catálogo: fetch desde API MaravIA (OBTENER_CATALOGO) y formateo para system prompt.
Solo productos visibles; formato: id | nombre | precio por hora (S/).
"""

from typing import Any, Dict, List, Optional

import requests

try:
    from ..config import config as app_config
    from ..logger import get_logger
except ImportError:
    from reservas.config import config as app_config
    from reservas.logger import get_logger

logger = get_logger(__name__)


def format_catalogo_for_system_prompt(items: List[Dict[str, Any]]) -> str:
    """
    Formatea la lista de productos/servicios para inyectar en el system prompt.
    Solo incluye: id (orden), nombre, precio_unitario (mostrado como precio por hora).

    Args:
        items: Lista con id, nombre, precio_unitario (y visible_publico ya filtrado).

    Returns:
        String listo para pegar en el system prompt.
    """
    if not items:
        return "No hay productos o servicios en el catálogo."

    lineas = [
        "## Catálogo (servicios/productos reservables)",
        "",
        "Los precios indicados son **por hora**. Usa esta lista cuando el cliente pregunte qué paquetes tienen o cuánto cuesta algo.",
        "",
    ]
    for item in items:
        id_ = item.get("id", "")
        nombre = item.get("nombre", "Sin nombre")
        precio = item.get("precio_unitario")
        if precio is None or precio == "":
            precio_str = "Consultar"
        else:
            try:
                precio_str = f"S/ {float(precio):.2f}" if isinstance(precio, (int, float, str)) else str(precio)
            except (ValueError, TypeError):
                precio_str = str(precio)
        lineas.append(f"- *{nombre}* — {precio_str} por hora (id: {id_})")
    return "\n".join(lineas).strip()


def fetch_catalogo_para_prompt(id_empresa: Optional[Any]) -> str:
    """
    Obtiene el catálogo desde la API (OBTENER_CATALOGO) y lo devuelve formateado para el system prompt.
    Solo incluye productos con visible_publico = 1 (o True). Orden por id.

    Args:
        id_empresa: ID de la empresa (viene de config/contexto, no del .env). Si es None, retorna mensaje por defecto.

    Returns:
        String formateado para el prompt o "No hay catálogo cargado." si falla.
    """
    if id_empresa is None or id_empresa == "":
        return "No hay catálogo cargado."

    payload = {
        "codOpe": "OBTENER_CATALOGO",
        "id_empresa": id_empresa,
    }
    try:
        response = requests.post(
            app_config.API_INFORMACION_URL,
            json=payload,
            timeout=app_config.API_TIMEOUT,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
        response.raise_for_status()
        data = response.json()
        if not data.get("success"):
            logger.warning("API catálogo no success: %s", data.get("error"))
            return "No hay catálogo cargado."
        catalogo = data.get("catalogo", [])
        # Solo visibles (visible_publico == 1 o True)
        visibles = [
            x for x in catalogo
            if x.get("visible_publico") in (1, True, "1")
        ]
        visibles.sort(key=lambda x: x.get("id", 0))
        return format_catalogo_for_system_prompt(visibles)
    except requests.exceptions.Timeout:
        logger.warning("Timeout al obtener catálogo para system prompt")
        return "No hay catálogo cargado."
    except requests.exceptions.RequestException as e:
        logger.warning("Error al obtener catálogo para system prompt: %s", e)
        return "No hay catálogo cargado."
