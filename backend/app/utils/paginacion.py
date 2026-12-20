from ..errors import ApiError

POR_PAGINA_DEFECTO = 20
POR_PAGINA_MAXIMO = 100


def _entero(args, nombre, defecto):
    valor = args.get(nombre)
    if valor in (None, ""):
        return defecto
    try:
        return int(valor)
    except ValueError:
        raise ApiError(400, "VALIDACION", "Revise los datos enviados.", {nombre: "Debe ser un número entero."})


def leer_paginacion(args):
    pagina = max(1, _entero(args, "pagina", 1))
    por_pagina = min(POR_PAGINA_MAXIMO, max(1, _entero(args, "por_pagina", POR_PAGINA_DEFECTO)))
    return pagina, por_pagina


def paginar(elementos, pagina, por_pagina):
    inicio = (pagina - 1) * por_pagina
    return {
        "datos": elementos[inicio:inicio + por_pagina],
        "pagina": pagina,
        "por_pagina": por_pagina,
        "total": len(elementos),
    }
