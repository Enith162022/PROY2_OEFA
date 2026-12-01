
from src.lector_pdf import obtener_archivos_pdf
from src.extractor_texto import extraer_documento
from src.config import PRUEBAS_DIR


def main():

    archivos = obtener_archivos_pdf()

    print(f"PDF encontrados: {len(archivos)}")

    for archivo in archivos:

        print("\n" + "=" * 60)
        print(f"DOCUMENTO: {archivo.name}")

        try:

            resultado = extraer_documento(archivo)

            ruta_salida = PRUEBAS_DIR / (
                resultado["id_documento"] + ".txt"
            )

            with ruta_salida.open(
                "w", encoding="utf-8"
            ) as salida:

                salida.write(
                    f"ARCHIVO: {archivo.name}\n"
                )

                for pagina in resultado["paginas"]:

                    salida.write("\n" + "=" * 60 + "\n")

                    salida.write(
                        f"PAGINA: {pagina['pagina']}\n"
                    )

                    salida.write(
                        f"METODO: {pagina['metodo']}\n\n"
                    )

                    salida.write(pagina["texto"])

                for error in resultado["errores"]:

                    salida.write(
                        f"\nERROR PAGINA {error['pagina']}: "
                        f"{error['error']}\n"
                    )

            print(f"Archivo generado: {ruta_salida.name}")
            print(f"Errores de pagina: {len(resultado['errores'])}")

        except Exception as error:

            print(f"ERROR DOCUMENTO: {error}")

    print("\nPRUEBA FINALIZADA")


if __name__ == "__main__":
    main()
