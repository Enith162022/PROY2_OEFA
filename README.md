# PARSER OEFA – Extracción automatizada de información ambiental

## 1. Descripción

Herramienta desarrollada en Python para automatizar la extracción, organización y estandarización de información contenida en documentos PDF del Organismo de Evaluación y Fiscalización Ambiental (OEFA).

## 2. Objetivo

Facilitar la construcción de bases de datos ambientales, reduciendo el tiempo de extracción manual y conservando la trazabilidad de la información.

## 3. Funcionalidades

- Detección automática de múltiples archivos PDF.
- Procesamiento de documentos digitales y escaneados mediante OCR.
- Extracción y reconstrucción de tablas.
- Consolidación y estandarización de información.
- Generación de archivos CSV.
- Identificación de registros que requieren revisión.
- Trazabilidad del documento y página de origen.

## 4. Estructura del proyecto

| Carpeta | Función |
|---|---|
| 01_PDF_ENTRADA | Documentos originales |
| 02_MARKDOWN_PROCESADO | Información textual extraída |
| 03_JSON_ESTRUCTURADO | Información y tablas estructuradas |
| 04_CSV_CONSOLIDADO | Información consolidada |
| 05_CONTROL_CALIDAD | Reportes de revisión |
| 06_PRUEBAS | Pruebas de procesamiento |
| 07_CSV_ESTANDARIZADO | Resultados finales |
| src | Módulos de procesamiento |

## 5. Requisitos

- Python.
- Tesseract OCR configurado.
- Dependencias incluidas en requirements.txt.

## 6. Instalación

Crear y activar un entorno virtual de Python e instalar las dependencias mediante:

`pip install -r requirements.txt`

## 7. Ejecución

1. Colocar los documentos PDF en 01_PDF_ENTRADA.
2. Ejecutar `python ejecutar_proyecto.py`.
3. Consultar los resultados en 07_CSV_ESTANDARIZADO.
4. Revisar los reportes de 05_CONTROL_CALIDAD.

## 8. Resultados de la prueba funcional

| Indicador | Resultado |
|---|---:|
| Documentos procesados | 10 |
| Etapas ejecutadas | 7 |
| Tiempo de procesamiento | 2.64 minutos |
| Registros generados | 6469 |

## 9. Limitaciones

La calidad de la extracción depende de la resolución, legibilidad y estructura de los documentos originales.

Las tablas complejas, celdas combinadas y documentos escaneados pueden requerir revisión adicional. Actualmente se generan seis categorías de información.

Los resultados deben verificarse frente a los documentos originales antes de utilizarse en análisis técnicos o ambientales.

## 10. Estado del proyecto

Versión 1.0 funcional.

Procesamiento automatizado implementado. Validación integral de la precisión y ampliación de formatos pendientes.