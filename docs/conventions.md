# Convenciones

## Nombres

| Elemento | Formato | Ejemplo |
| --- | --- | --- |
| Módulo / archivo Python | snake_case | order_repository.py |
| Clase | PascalCase | OrderRepository |
| Función / variable | snake_case | confirm_order |
| Constante | UPPER_CASE | DEFAULT_TIMEOUT |
| Prueba | test_*.py / test_<behavior> | test_order_confirmation.py |
| Documento SDD | nombres fijos en minúscula | spec.md, plan.md, tasks.md |
| Identificadores de requisitos | RF, RNF, RN, RT | RN-03 |
| Criterios y tareas | prefijo del módulo | CA-ORD-01, T-ORD-01 |

Código, identificadores y commits en inglés; documentación, comentarios explicativos y descripción de PR en español. Usar nombres de dominio consistentes, tipos explícitos en contratos y docstrings con estilo Doxygen según la sección correspondiente. No repetir el código en comentarios.

## Documentación

Redacción técnica directa: propósito, decisión, motivo, ejemplo y verificación cuando corresponda. Evitar texto ornamental, repetir tablas o explicar conceptos genéricos. El README es estable. spec describe qué; plan describe cómo; tasks registra avance. El registro de prompts conserva evidencia y decisiones, no bloques completos de implementación.

## Documentación del código Python

El código Python del proyecto adopta el estilo de documentación con etiquetas Doxygen utilizado como referencia en Mamba (`tool/mamba.py` y `tool/core/active_orchestration.py`), adaptado al dominio y arquitectura de StockFlow. No se requiere instalar Doxygen ni generar documentación HTML; se adopta únicamente su convención en el código fuente.

### Reglas generales

- **Idioma y trazabilidad:** redactar docstrings y comentarios en español manteniendo los identificadores del código en inglés. Incluir referencias a requisitos (`RF`, `RNF`), reglas de negocio (`RN`), restricciones (`RT`) y especificaciones (`specs/...`) cuando aporten trazabilidad.
- **Autoría:** asignar en `@author` al integrante responsable del archivo (`Javier Otero`, `Gustavo Morales` o `Marco Girotto`).
- **Encabezados de archivo:** iniciar cada módulo Python no vacío con un docstring delimitado por `# ============================================================` (`# ` seguido de 60 signos `=`), usando las etiquetas `@file`, `@author`, `@brief`, `@details` y `@see` cuando corresponda, además de `@note`, `@warning` o `@security` si aplican.
- **Clases, funciones y métodos:** documentar responsabilidades y contratos mediante docstrings con etiquetas `@brief` y `@details`, junto con `@param`, `@return` y `@exception` conforme a la firma y contrato real. Añadir `@note`, `@warning`, `@security` y `@see` cuando existan consideraciones de seguridad, concurrencia, transaccionalidad o invariantes relevantes. En funciones auxiliares internas y acotadas puede emplearse un docstring breve de una sola línea.
- **Constantes relevantes:** documentar constantes de configuración, límites de dominio o reglas mediante comentarios `## @brief` (y líneas `# @details`, `# @security` o `# @see` adicionales si hace falta).
- **Separadores de secciones:** organizar archivos extensos con separadores principales `# ============================================================` y subsecciones internas dentro de funciones largas mediante `# --------------------------------------------------------` cuando mejoren la lectura.
- **Criterio de contenido:** explicar responsabilidades, contratos, restricciones y decisiones de diseño; nunca repetir línea por línea lo que ejecuta el código.
- **Exclusiones:** no documentar métodos triviales sin lógica (por ejemplo, propiedades simples o `__init__` autoevidentes), no importar dependencias adicionales para documentar y no añadir encabezados ni comentarios a archivos `__init__.py` vacíos.

### Ejemplos de referencia

#### Encabezado de archivo

```python
# ============================================================
"""
@file app/identity/application/authenticate_user.py
@author Javier Otero
@brief Autenticación de credenciales y emisión de tokens JWT.

@details Valida el correo y la contraseña contra el repositorio de
         usuarios mediante el puerto de hashing y emite un token de
         acceso firmado con el perfil del usuario (RF-03, RNF-01).

@security Nunca registra contraseñas en texto plano ni expone hashes
          o secretos en mensajes de error o trazas.

@see specs/identity/spec.md
@see specs/requirements.md
"""
# ============================================================
```

#### Documentación de constantes y separadores de sección

```python
# ============================================================
# Constantes de expiración y políticas de acceso
# ============================================================

## @brief Duración predeterminada del token de acceso, en minutos.
DEFAULT_ACCESS_TOKEN_TTL_MINUTES = 60

## @brief Perfiles de autorización admitidos en el dominio (RT-03).
#
# @details Restringe el sistema exclusivamente a los roles definidos
#          en los requisitos base sin jerarquías adicionales.
#
# @see specs/requirements.md
ALLOWED_ROLES = ("ADMIN", "CUSTOMER")
```

#### Documentación de clases

```python
class PasswordHasher(Protocol):
    """
    @brief Puerto para cifrado y verificación segura de contraseñas.

    @details Desacopla los casos de uso de identidad respecto al
             algoritmo concreto de hashing (RNF-01, RNF-06).

    @see app/identity/adapters/outbound/argon2_hasher.py
    """
```

#### Documentación de funciones, métodos y subsecciones internas

```python
def confirm_order(order_id: UUID, actor_id: UUID) -> OrderSummary:
    """
    @brief Confirma un pedido propio y descuenta el stock asociado.

    @details Verifica propiedad del pedido (RN-07), impide confirmar
             pedidos vacíos o ya confirmados (RN-02, RN-05) y coordina
             el descuento atómico de inventario (RN-03, RN-04, RNF-03).

    @param order_id Identificador UUID del pedido a confirmar.
    @param actor_id Identificador UUID del cliente autenticado.

    @return Resumen actualizado del pedido confirmado.

    @exception EmptyOrderError Si el pedido no contiene elementos (RN-02).
    @exception InsufficientStockError Si falta stock en algún producto (RN-03).

    @warning Requiere ejecutarse dentro de un mismo límite transaccional
             para evitar descuentos parciales ante fallos concurrentes (RNF-04).

    @see specs/orders/spec.md
    """

    # --------------------------------------------------------
    # Validación de estado y propiedad del pedido
    # --------------------------------------------------------
    ...
```

## Diseño

Separar responsabilidades, depender de puertos pequeños e inyectar adaptadores. Usar Repository y Adapter cuando resuelvan una necesidad. No crear clases, capas o patrones por formalidad. Toda modificación de nombres o contratos compartidos requiere coordinación.

Los paquetes Python contienen __init__.py vacío mientras no necesiten inicialización explícita. No utilizar .gitkeep en los paquetes. Las dependencias comunes se modifican de forma coordinada en requirements.txt.
