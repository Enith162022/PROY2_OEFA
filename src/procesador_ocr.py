
import pytesseract
from PIL import Image
import pymupdf

from .config import (
    TESSERACT_PATH,
    OCR_IDIOMAS,
    OCR_DPI
)

# Conectar Python con Tesseract
pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH


def pagina_a_imagen(pagina):
    """Convierte una pagina PDF en imagen."""

    escala = OCR_DPI / 72

    matriz = pymupdf.Matrix(escala, escala)

    pix = pagina.get_pixmap(
        matrix=matriz,
        colorspace=pymupdf.csRGB,
        alpha=False
    )

    imagen = Image.frombytes(
        "RGB",
        (pix.width, pix.height),
        pix.samples
    )

    return imagen


def extraer_texto_ocr(pagina):
    """Extrae texto de una pagina escaneada."""

    imagen = pagina_a_imagen(pagina)

    imagen = imagen.convert("L")

    texto = pytesseract.image_to_string(
        imagen,
        lang=OCR_IDIOMAS,
        config="--oem 3 --psm 3"
    )

    return texto.strip()
