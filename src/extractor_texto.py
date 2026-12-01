
import pymupdf

from .lector_pdf import generar_id_documento
from .procesador_ocr import extraer_texto_ocr


def extraer_documento(ruta_pdf):

    resultado = {
        "id_documento": generar_id_documento(ruta_pdf),
        "archivo": ruta_pdf.name,
        "paginas": [],
        "errores": []
    }

    with pymupdf.open(ruta_pdf) as documento:

        for numero, pagina in enumerate(
            documento, start=1
        ):

            print(f"Procesando pagina {numero}/{len(documento)}")

            try:

                texto = pagina.get_text(
                    "text", sort=True
                ).strip()

                caracteres = sum(
                    c.isalnum() for c in texto
                )

                if caracteres >= 50:
                    metodo = "DIGITAL"

                else:
                    metodo = "TESSERACT_OCR"
                    texto = extraer_texto_ocr(pagina)

                resultado["paginas"].append({
                    "pagina": numero,
                    "metodo": metodo,
                    "texto": texto,
                    "cantidad_caracteres": len(texto)
                })

                print(f"Metodo: {metodo}")
                print(f"Caracteres: {len(texto)}")

            except Exception as error:

                resultado["errores"].append({
                    "pagina": numero,
                    "error": str(error)
                })

                print(f"ERROR: {error}")

    return resultado
