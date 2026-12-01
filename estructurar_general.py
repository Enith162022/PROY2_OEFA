
from pathlib import Path
import csv
import re
import unicodedata
from collections import defaultdict

BASE = Path(__file__).resolve().parent

ENTRADA = (
    BASE / "04_CSV_CONSOLIDADO"
    / "01_informacion_general.csv"
)

SALIDA = (
    BASE / "07_CSV_ESTANDARIZADO"
    / "01_informacion_general.csv"
)

CAMPOS = {
    "n expediente": "expediente",
    "cod sinada": "sinada",
    "administrado": "administrado",
    "unidad fiscalizable": "unidad_fiscalizable",
    "departamento": "departamento",
    "provincia": "provincia",
    "distrito": "distrito",
    "direccion y o referencia": "direccion",
    "fecha de supervision": "fecha_supervision",
    "fecha supervision": "fecha_supervision",
    "fecha de la accion de supervision": "fecha_supervision",
    "actividad": "actividad",
    "etapa": "etapa",
    "estado": "estado"
}


def normalizar(texto):

    texto = unicodedata.normalize("NFD", texto)

    texto = "".join(
        c for c in texto
        if not unicodedata.combining(c)
    )

    texto = re.sub(
        r"[^a-z0-9]+", " ", texto.lower()
    )

    return texto.strip()


def identificar_campo(texto):

    texto = normalizar(texto)
    texto = re.sub(r"\d+$", "", texto).strip()

    return CAMPOS.get(texto)


def obtener_celdas(fila):

    columnas = sorted(
        [c for c in fila if c.startswith("col_")],
        key=lambda c: int(c.split("_")[1])
    )

    return [
        (fila[c] or "").strip()
        for c in columnas
    ]


def main():

    documentos = defaultdict(list)

    with ENTRADA.open(
        encoding="utf-8-sig", newline=""
    ) as archivo:

        lector = csv.DictReader(
            archivo, delimiter=";"
        )

        for fila in lector:
            documentos[fila["id_documento"]].append(fila)

    resultados = []

    for identificador, filas in documentos.items():

        registro = {
            "id_documento": identificador,
            "archivo": filas[0]["archivo"]
        }

        candidatos = defaultdict(set)
        tablas = defaultdict(list)

        for fila in filas:

            if fila["tipo"] == "tabla":
                tablas[fila["id_tabla"]].append(fila)

        for grupo in tablas.values():

            celdas = [
                obtener_celdas(fila)
                for fila in grupo
            ]

            for i, fila in enumerate(celdas):

                for j, celda in enumerate(fila):

                    campo = identificar_campo(celda)

                    if not campo:
                        continue

                    valor = ""

                    # Buscar valor a la derecha
                    for siguiente in fila[j + 1:]:

                        if identificar_campo(siguiente):
                            break

                        if siguiente:
                            valor = siguiente
                            break

                    # Buscar en la fila siguiente
                    # para campos de ubicacion
                    if not valor and campo in (
                        "provincia", "distrito",
                        "direccion", "departamento"
                    ) and i + 1 < len(celdas):

                        posibles = [
                            v for v in celdas[i + 1]
                            if v and not identificar_campo(v)
                            and normalizar(v) != "ubicacion"
                        ]

                        posibles = list(dict.fromkeys(posibles))

                        if len(posibles) == 1:
                            valor = posibles[0]

                    # Etiquetas debajo del valor
                    if not valor and campo in (
                        "administrado",
                        "unidad_fiscalizable"
                    ) and i > 0:

                        posibles = [
                            v for v in celdas[i - 1]
                            if v and not identificar_campo(v)
                        ]

                        posibles = list(dict.fromkeys(posibles))

                        if len(posibles) == 1:
                            valor = posibles[0]

                    if valor:
                        candidatos[campo].add(valor)

                # Recuperar codigo de expediente
                for celda in fila:

                    coincidencia = re.search(
                        r"\b\d{3,6}-\d{4}-[A-Z]+-[A-Z]+\b",
                        celda
                    )

                    if coincidencia:
                        candidatos["expediente"].add(
                            coincidencia.group()
                        )

        observaciones = []

        for campo in dict.fromkeys(CAMPOS.values()):

            valores = candidatos[campo]

            if len(valores) == 1:

                registro[campo] = next(iter(valores))

            elif len(valores) > 1:

                registro[campo] = ""

                observaciones.append(
                    f"{campo}: valores ambiguos"
                )

            else:

                registro[campo] = ""

                observaciones.append(
                    f"{campo}: no identificado"
                )

        registro["observaciones"] = " | ".join(observaciones)
        registro["estado_validacion"] = "PENDIENTE_REVISION"

        resultados.append(registro)

    SALIDA.parent.mkdir(exist_ok=True)

    columnas = [
        "id_documento",
        "archivo",
        *dict.fromkeys(CAMPOS.values()),
        "observaciones",
        "estado_validacion"
    ]

    with SALIDA.open(
        "w", encoding="utf-8-sig", newline=""
    ) as archivo:

        escritor = csv.DictWriter(
            archivo,
            fieldnames=columnas,
            delimiter=";"
        )

        escritor.writeheader()
        escritor.writerows(resultados)

    print("ESTRUCTURACION FINALIZADA")
    print(f"Documentos: {len(resultados)}")
    print(f"Archivo generado: {SALIDA.name}")


if __name__ == "__main__":
    main()
