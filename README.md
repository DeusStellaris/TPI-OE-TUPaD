# Simulador de Gestión de Vacaciones - TechNova Solutions

Este proyecto es el Trabajo Práctico Integrador (TPI) para la cátedra de Organización Empresarial (UTN - TUPaD). Consiste en un simulador por consola desarrollado en Python que automatiza el proceso de solicitud de vacaciones para los empleados de la organización ficticia TechNova Solutions.

## Tecnologías Utilizadas
* **Lenguaje:** Python 3.x
* **Base de Datos / Persistencia:** SQLite3
* **Carga de Datos Inicial:** Archivos `.csv`

## Características Principales (Reglas de Negocio)
1. **Máquina de Estados:** El bot gestiona la sesión del usuario recordando el punto exacto de la conversación.
2. **Validación de Identidad:** Verifica que el ID ingresado pertenezca a un empleado activo en `empleados.csv`.
3. **Control de Saldo:** Calcula en tiempo real si el empleado posee los días suficientes para su solicitud utilizando los datos de `dias_disponibles.csv`.
4. **Robustez (Camino Infeliz):** El sistema maneja errores de tipeo y formatos de fecha incorrectos sin interrumpir su ejecución.
5. **Estandarización de Datos:** Toda entrada de texto se guarda en la base de datos en minúsculas (`.lower()`) y se formatea automáticamente en pantalla como título (`.title()`).

## Guía de Instalación y Ejecución

No se requieren librerías externas para ejecutar el proyecto, ya que utiliza módulos nativos de Python.

1. **Clonar el repositorio:**
   ```bash
   git clone [https://github.com/TU_USUARIO/TU_REPOSITORIO.git](https://github.com/DeusStellaris/TPI-OE-TUPaD)