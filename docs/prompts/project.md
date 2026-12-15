# Registro de prompts: project

Configuración inicial dirigida por Javier con apoyo de ChatGPT.

<!-- Añadir entradas siguiendo AGENTS.md; prefijo PRJ. -->

## PRJ-001. Configuración técnica y registro de interacciones

Fecha: no registrada con precisión
Agente: ChatGPT
Etapa: configuración inicial

### Prompt
ok, pero no actualizaste lo de los nombres de integrantes dentro del develop y eso brother. haz eso por favor.  los contratos se ven super bien. el guardado automatico consiste en un fichero que puede ser dentro de agents.md que le indica a la ia que debe guardar automaticamente el prompt y respuesta que devolvio el agente. se debe especificar el formato y decirle que no incluya codigo, sino una respuesta y un formato que sea bastante sencillo para poder leer. parte de la configuracion inicial incluye ya tener las dependencias de python dentro del archivo de requeriments.txt, definir el dockerfile y docker compose. esas cosas ya se podrian tener como quien dice listas. tambien en cada uno de los modulos puedes poner lo que seria los archivos \_\_**init\_\_**.py (double init) y asi poder evitarnos el uso de archivos .gitkeep. otra cosa es que me gustaria que hubiera un archivo de .gitignore que pueda evitar que git incluya cosas como de cache de python o cualquier mamada por el estilo. por favor arregla esas cosas dentro de develop y vuelve a actualizar el resto de ramas para que trabajen bien chido con eso por favor

### Respuesta
Se preparó una base de infraestructura con Python 3.12, PostgreSQL 17, dependencias de API, persistencia, autenticación y pruebas; un punto de entrada HTTP mínimo; paquetes Python; y reglas de registro por módulo en AGENTS.md. La configuración no implementa todavía los casos de uso ni demuestra que los contenedores se hayan ejecutado.

### Observaciones
Configuración inicial solicitada por Javier. Verificación de instalación y arranque pendiente al redactar esta entrada.
