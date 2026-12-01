
import hashlib
import pymupdf

from .config import PDF_DIR


def obtener_archivos_pdf():
    """Detecta todos los PDF de la carpeta de entrada."""

    return sorted(
        archivo for archivo in PDF_DIR.iterdir()
        if archivo.is_file()
        and archivo.suffix.lower() == ".pdf"
    )


def generar_id_documento(ruta_pdf):
    """Genera un identificador basado en el contenido."""

    sha = hashlib.sha256()

    with ruta_pdf.open("rb") as archivo:
        for bloque in iter(
            lambda: archivo.read(65536), b""
        ):
            sha.update(bloque)

    return "P2_" + sha.hexdigest()


def analizar_pdf(ruta_pdf):
    """Analiza las paginas de un documento PDF."""

    informacion = {
        "id_documento": generar_id_documento(ruta_pdf),
        "archivo": ruta_pdf.name,
        "peso_mb": round(
            ruta_pdf.stat().st_size / (1024 ** 2), 2
        ),
        "total_paginas": 0,
        "paginas_digitales": 0,
        "paginas_ocr": 0,
        "tipo_documento": "",
        "paginas": []
    }

    with pymupdf.open(ruta_pdf) as documento:

        informacion["total_paginas"] = len(documento)

        for numero, pagina in enumerate(
            documento, start=1
        ):

            texto = pagina.get_text("text").strip()

            caracteres = sum(
                caracter.isalnum()
                for caracter in texto
            )

            if caracteres >= 50:
                tipo = "DIGITAL"
                informacion["paginas_digitales"] += 1

            else:
                tipo = "REQUIERE_OCR"
                informacion["paginas_ocr"] += 1

            informacion["paginas"].append({
                "pagina": numero,
                "tipo": tipo,
                "caracteres": caracteres
            })

    if informacion["paginas_ocr"] == 0:
        informacion["tipo_documento"] = "DIGITAL"

    elif informacion["paginas_digitales"] == 0:
        informacion["tipo_documento"] = "ESCANEADO_O_SIN_TEXTO"

    else:
        informacion["tipo_documento"] = "MIXTO"

    return informacion
