
import csv
import json
import re
import hashlib
import unicodedata
from pathlib import Path

BASE = Path(__file__).resolve().parent
ENTRADA = BASE / "03_JSON_ESTRUCTURADO"
CALIDAD = BASE / "05_CONTROL_CALIDAD"

PATRONES = {
    "informacion_general": [
        "administrado", "unidad fiscalizable",
        "expediente", "sinada"
    ],
    "informacion_preliminar": [
        "componente", "supervision", "instalacion"
    ],
    "muestreo_ambiental": [
        "punto de muestreo", "matriz",
        "numero de muestras", "coordenadas"
    ],
    "resultados_campo": [
        "temperatura", "conductividad",
        "oxigeno disuelto", "caudal", "ph"
    ],
    "resultados_laboratorio": [
        "parametro", "laboratorio", "resultado",
        "mg/l", "mg/kg", "limite de cuantificacion"
    ]
}


def normalizar(valor):
    texto = "" if valor is None else str(valor)
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(
        c for c in texto
        if not unicodedata.combining(c)
    )
    return re.sub(r"\s+", " ", texto.lower()).strip()


def obtener_filas(tabla):
    return tabla.get(
        "filas_reconstruidas",
        tabla.get("filas", [])
    )


def huella(tabla):
    filas = [
        [normalizar(c) for c in fila]
        for fila in obtener_filas(tabla)
    ]

    contenido = json.dumps(
        filas, ensure_ascii=False
    )

    return hashlib.sha256(
        contenido.encode("utf-8")
    ).hexdigest()


def clasificar(tabla):
    filas = obtener_filas(tabla)

    texto = normalizar(
        " ".join(
            str(c or "")
            for fila in filas
            for c in fila
        )
    )

    puntajes = {
        seccion: sum(
            bool(re.search(
                r"(?<!\w)" + re.escape(p) + r"(?!\w)",
                texto
            ))
            for p in patrones
        )
        for seccion, patrones in PATRONES.items()
    }

    maximo = max(puntajes.values(), default=0)

    candidatas = [
        k for k, v in puntajes.items()
        if v == maximo and v > 0
    ]

    if maximo >= 2 and len(candidatas) == 1:
        return candidatas[0], "CANDIDATA_TECNICA"

    return "informacion_adicional", "REVISAR"


def main():
    CALIDAD.mkdir(parents=True, exist_ok=True)

    archivos = sorted(
        ENTRADA.glob("*_tablas_reconstruido.json")
    )

    registros = []
    candidatos = []
    errores = 0

    for archivo in archivos:
        try:
            datos = json.loads(
                archivo.read_text(encoding="utf-8-sig")
            )

            principales = datos.get("tablas", [])
            auxiliares = datos.get("tablas_auxiliares", [])

            existentes = {
                (t.get("pagina"), huella(t))
                for t in principales
            }

            for indice, tabla in enumerate(auxiliares, 1):

                clave = (
                    tabla.get("pagina"),
                    huella(tabla)
                )

                seccion, estado = clasificar(tabla)

                if clave in existentes:
                    estado = "POSIBLE_DUPLICADO"
                else:
                    existentes.add(clave)

                registro = {
                    "id_documento": datos.get(
                        "id_documento", ""
                    ),
                    "archivo": datos.get(
                        "archivo", archivo.name
                    ),
                    "json_fuente": archivo.name,
                    "pagina": tabla.get("pagina", ""),
                    "id_tabla": tabla.get(
                        "id_tabla", f"aux_{indice}"
                    ),
                    "seccion_sugerida": seccion,
                    "estado": estado,
                    "total_filas": len(
                        obtener_filas(tabla)
                    ),
                    "huella": clave[1]
                }

                registros.append(registro)

                if estado != "POSIBLE_DUPLICADO":
                    candidatos.append({
                        "referencia": registro,
                        "tabla_original": tabla
                    })

            print(
                f"{archivo.name[:14]}: "
                f"{len(auxiliares)} auxiliares evaluadas"
            )

        except Exception as error:
            errores += 1
            print(f"ERROR: {archivo.name}: {error}")

    campos = [
        "id_documento", "archivo", "json_fuente",
        "pagina", "id_tabla", "seccion_sugerida",
        "estado", "total_filas", "huella"
    ]

    with (
        CALIDAD / "revision_auxiliares.csv"
    ).open("w", encoding="utf-8-sig", newline="") as f:

        escritor = csv.DictWriter(
            f, fieldnames=campos, delimiter=";"
        )
        escritor.writeheader()
        escritor.writerows(registros)

    (
        CALIDAD / "auxiliares_candidatas.json"
    ).write_text(
        json.dumps(
            candidatos,
            ensure_ascii=False,
            indent=2,
            allow_nan=False
        ),
        encoding="utf-8"
    )

    print("\n" + "=" * 60)
    print("EVALUACION DE AUXILIARES FINALIZADA")
    print(f"Documentos: {len(archivos)}")
    print(f"Documentos con errores: {errores}")
    print(f"Total auxiliares: {len(registros)}")

    for estado in [
        "CANDIDATA_TECNICA",
        "POSIBLE_DUPLICADO",
        "REVISAR"
    ]:
        cantidad = sum(
            r["estado"] == estado
            for r in registros
        )
        print(f"{estado}: {cantidad}")

    print("=" * 60)

    return 1 if errores or not archivos else 0


if __name__ == "__main__":
    raise SystemExit(main())
