
import json

from src.config import CONTROL_DIR, PROYECTO_ID
from src.lector_pdf import (
    obtener_archivos_pdf,
    analizar_pdf
)


def main():

    print("=" * 60)
    print(f"{PROYECTO_ID} - ANALISIS DE DOCUMENTOS")
    print("=" * 60)

    archivos = obtener_archivos_pdf()

    print(f"\nPDF encontrados: {len(archivos)}")

    resultados = []
    errores = []

    for numero, archivo in enumerate(
        archivos, start=1
    ):

        print("\n" + "-" * 60)
        print(f"DOCUMENTO {numero}: {archivo.name}")

        try:

            datos = analizar_pdf(archivo)
            resultados.append(datos)

            print(f"ID: {datos['id_documento']}")
            print(f"Peso: {datos['peso_mb']} MB")
            print(f"Tipo: {datos['tipo_documento']}")
            print(f"Total paginas: {datos['total_paginas']}")
            print(f"Paginas digitales: {datos['paginas_digitales']}")
            print(f"Paginas OCR: {datos['paginas_ocr']}")

        except Exception as error:

            errores.append({
                "archivo": archivo.name,
                "error": str(error)
            })

            print(f"ERROR: {error}")

    reporte = {
        "proyecto": PROYECTO_ID,
        "total_pdf": len(archivos),
        "procesados": len(resultados),
        "documentos": resultados,
        "errores": errores
    }

    ruta_reporte = CONTROL_DIR / "diagnostico_pdf.json"

    with ruta_reporte.open(
        "w", encoding="utf-8"
    ) as archivo:

        json.dump(
            reporte,
            archivo,
            ensure_ascii=False,
            indent=4
        )

    print("\n" + "=" * 60)
    print("ANALISIS FINALIZADO")
    print(f"Documentos analizados: {len(resultados)}")
    print(f"Documentos con errores: {len(errores)}")
    print(f"Reporte guardado en: {ruta_reporte}")
    print("=" * 60)


if __name__ == "__main__":
    main()
