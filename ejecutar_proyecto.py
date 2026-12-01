
import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

ETAPAS = [
    ("main.py", "Diagnostico de documentos"),
    ("prueba_extraccion.py", "Extraccion de texto y OCR"),
    ("prueba_tablas.py", "Extraccion de tablas"),
    ("reconstruir_tablas.py", "Reconstruccion de tablas"),
    ("recuperar_auxiliares.py", "Evaluacion de tablas auxiliares"),
    ("consolidar.py", "Consolidacion de datos"),
    ("estandarizar.py", "Estandarizacion de CSV")
]


def main():

    inicio = time.perf_counter()

    print("=" * 60)
    print("PROY2_OEFA - PROCESAMIENTO AUTOMATICO")
    print("=" * 60)

    # 1. Verificar archivos Python necesarios
    for archivo, descripcion in ETAPAS:

        if not (BASE_DIR / archivo).is_file():

            print(f"ERROR: No existe {archivo}")
            return 1

    # 2. Verificar carpeta de entrada
    carpeta_pdf = BASE_DIR / "01_PDF_ENTRADA"

    if not carpeta_pdf.is_dir():
        print("ERROR: No existe 01_PDF_ENTRADA")
        return 1

    # 3. Detectar automaticamente todos los PDF
    archivos_pdf = sorted(
        archivo for archivo in carpeta_pdf.iterdir()
        if archivo.is_file()
        and archivo.suffix.lower() == ".pdf"
    )

    if not archivos_pdf:
        print("ERROR: No hay documentos PDF.")
        return 1

    print(f"PDF encontrados: {len(archivos_pdf)}")

    for archivo in archivos_pdf:
        print(f" - {archivo.name}")

    # 4. Ejecutar todas las etapas
    for numero, (archivo, descripcion) in enumerate(
        ETAPAS, start=1
    ):

        inicio_etapa = time.perf_counter()

        print("\n" + "=" * 60, flush=True)

        print(
            f"ETAPA {numero}/{len(ETAPAS)}: "
            f"{descripcion}",
            flush=True
        )

        print("=" * 60, flush=True)

        resultado = subprocess.run(
            [sys.executable, "-u", str(BASE_DIR / archivo)],
            cwd=BASE_DIR
        )

        if resultado.returncode != 0:

            print(f"ERROR EN: {archivo}")
            print(f"Codigo de salida: {resultado.returncode}")
            print("Procesamiento detenido.")
            print("Revisar el error antes de continuar.")

            return 1

        duracion_etapa = round(
            time.perf_counter() - inicio_etapa, 2
        )

        print(f"Etapa {numero} ejecutada.")
        print(f"Duracion: {duracion_etapa} segundos")

    # 5. Resumen final
    duracion = round(
        (time.perf_counter() - inicio) / 60, 2
    )

    print("\n" + "=" * 60)
    print("PROCESAMIENTO FINALIZADO")
    print(f"PDF encontrados: {len(archivos_pdf)}")
    print(f"Etapas ejecutadas: {len(ETAPAS)}")
    print(f"Tiempo total: {duracion} minutos")

    print("\nCARPETAS DE RESULTADOS:")
    print("02_MARKDOWN_PROCESADO")
    print("03_JSON_ESTRUCTURADO")
    print("04_CSV_CONSOLIDADO")
    print("05_CONTROL_CALIDAD")
    print("07_CSV_ESTANDARIZADO")

    print("\nRevisar resultados y reportes de calidad.")
    print("=" * 60)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
