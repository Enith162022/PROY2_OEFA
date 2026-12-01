
import json
import re
from pathlib import Path
from copy import deepcopy

BASE = Path(__file__).resolve().parent

ENTRADA = BASE / "06_PRUEBAS"
SALIDA = BASE / "03_JSON_ESTRUCTURADO"
CALIDAD = BASE / "05_CONTROL_CALIDAD"


def limpiar_texto(valor):
    if valor is None:
        return ""

    texto = str(valor)
    texto = re.sub(r"\s+", " ", texto)

    return texto.strip()


def reconstruir_tabla(tabla):

    resultado = deepcopy(tabla)

    filas = tabla.get(
        "filas_originales",
        tabla.get("filas", [])
    )

    geometria = tabla.get("geometria_filas", [])

    filas_reconstruidas = []
    celdas_combinadas = []
    observaciones = []

    for i, fila in enumerate(filas):

        nueva_fila = []
        coordenadas_vistas = {}

        for j, valor in enumerate(fila):

            texto = limpiar_texto(valor)
            coordenada = None

            if i < len(geometria):
                if j < len(geometria[i]):
                    caja = geometria[i][j]

                    if isinstance(caja, (list, tuple)):
                        if len(caja) == 4:
                            coordenada = tuple(caja)

            if coordenada is not None:

                if coordenada in coordenadas_vistas:

                    anterior = coordenadas_vistas[coordenada]

                    if texto == anterior["texto"]:

                        celdas_combinadas.append({
                            "fila": i + 1,
                            "columna": j + 1,
                            "columna_origen": anterior["columna"],
                            "valor": texto
                        })

                        nueva_fila.append("")
                        continue

                    else:
                        observaciones.append({
                            "fila": i + 1,
                            "columna": j + 1,
                            "motivo": "Valores diferentes en una misma geometria"
                        })

                else:
                    coordenadas_vistas[coordenada] = {
                        "texto": texto,
                        "columna": j + 1
                    }

            if re.search(r"\bNone\b", texto):

                observaciones.append({
                    "fila": i + 1,
                    "columna": j + 1,
                    "motivo": "Posible artefacto OCR",
                    "valor_original": texto
                })

            nueva_fila.append(texto)

        filas_reconstruidas.append(nueva_fila)

    resultado["filas_reconstruidas"] = filas_reconstruidas
    resultado["celdas_combinadas"] = celdas_combinadas
    resultado["observaciones_reconstruccion"] = observaciones

    resultado["total_celdas_combinadas"] = len(
        celdas_combinadas
    )

    resultado["estado_reconstruccion"] = (
        "PENDIENTE_REVISION"
        if observaciones
        else "PROCESADO"
    )

    return resultado


def guardar_json(ruta, contenido):

    temporal = ruta.with_suffix(".tmp")

    texto = json.dumps(
        contenido,
        ensure_ascii=False,
        indent=2,
        allow_nan=False
    )

    temporal.write_text(texto, encoding="utf-8")

    json.loads(
        temporal.read_text(encoding="utf-8")
    )

    temporal.replace(ruta)


def main():

    SALIDA.mkdir(parents=True, exist_ok=True)
    CALIDAD.mkdir(parents=True, exist_ok=True)

    archivos = sorted(
        ENTRADA.glob("*_tablas.json")
    )

    reporte = []
    total_tablas = 0
    total_combinadas = 0
    total_errores = 0

    print("=" * 60)
    print("RECONSTRUCCION DE TABLAS")
    print(f"JSON encontrados: {len(archivos)}")
    print("=" * 60)

    for archivo in archivos:

        try:

            datos = json.loads(
                archivo.read_text(encoding="utf-8-sig")
            )

            resultado = deepcopy(datos)

            cantidad = 0
            combinadas = 0
            observaciones = 0

            for grupo in (
                "tablas",
                "tablas_auxiliares",
                "tablas_institucionales"
            ):

                tablas = datos.get(grupo, [])

                if not isinstance(tablas, list):
                    continue

                reconstruidas = []

                for tabla in tablas:

                    nueva = reconstruir_tabla(tabla)

                    reconstruidas.append(nueva)

                    cantidad += 1

                    combinadas += nueva[
                        "total_celdas_combinadas"
                    ]

                    observaciones += len(
                        nueva["observaciones_reconstruccion"]
                    )

                resultado[grupo] = reconstruidas

            nombre = archivo.stem + "_reconstruido.json"

            guardar_json(
                SALIDA / nombre,
                resultado
            )

            total_tablas += cantidad
            total_combinadas += combinadas

            reporte.append({
                "archivo": datos.get("archivo", archivo.name),
                "tablas_procesadas": cantidad,
                "celdas_combinadas": combinadas,
                "observaciones": observaciones,
                "estado": "PROCESADO"
            })

            print(f"\nDocumento: {datos.get('archivo', archivo.name)}")
            print(f"Tablas procesadas: {cantidad}")
            print(f"Celdas combinadas: {combinadas}")
            print(f"Observaciones: {observaciones}")
            print(f"Archivo generado: {nombre}")

        except Exception as error:

            total_errores += 1

            reporte.append({
                "archivo": archivo.name,
                "estado": "ERROR",
                "detalle": str(error)
            })

            print(f"ERROR: {archivo.name}")
            print(str(error))

    guardar_json(
        CALIDAD / "revision_reconstruccion.json",
        reporte
    )

    print("\n" + "=" * 60)
    print("RECONSTRUCCION FINALIZADA")
    print(f"Documentos encontrados: {len(archivos)}")
    print(f"Documentos con errores: {total_errores}")
    print(f"Total tablas procesadas: {total_tablas}")
    print(f"Total celdas combinadas: {total_combinadas}")
    print("=" * 60)

    return 1 if total_errores or not archivos else 0


if __name__ == "__main__":
    raise SystemExit(main())
