# IMPORTACION DE LIBRERIAS

import sqlite3
import csv
import sys
from datetime import datetime, timedelta
from enum import Enum


# CONFIGURACION GENERAL

NOMBRE_BD = "vacaciones.db"
ARCHIVO_EMPLEADOS = "datos/empleados.csv"
ARCHIVO_DIAS = "datos/dias_disponibles.csv"
DIAS_ANUALES_LEY = 14
MAX_INTENTOS_LOGIN = 3


# ESTADOS DE LA MAQUINA DE ESTADOS (FSM)

class Estado(Enum):
    SOLICITANDO_LEGAJO = "SOLICITANDO_LEGAJO"
    MENU_PRINCIPAL = "MENU_PRINCIPAL"
    SOLICITANDO_FECHA_INICIO = "SOLICITANDO_FECHA_INICIO"
    SOLICITANDO_CANTIDAD_DIAS = "SOLICITANDO_CANTIDAD_DIAS"
    CONFIRMANDO_SOLICITUD = "CONFIRMANDO_SOLICITUD"
    FINALIZADO = "FINALIZADO"


# CONTEXTO DE SESION (MEMORIA DEL USUARIO)

class SesionUsuario:
    """Representa la 'memoria' del bot para un usuario en curso."""

    def __init__(self):
        self.estado = Estado.SOLICITANDO_LEGAJO
        self.legajo = None
        self.nombre = None
        self.intentos_legajo = 0
        self.fecha_inicio = None
        self.dias_pedidos = None


# CONEXION A LA BASE DE DATOS

def conectar_bd():
    return sqlite3.connect(NOMBRE_BD)


# CREACION DE TABLAS

def crear_tablas(conn):
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS empleados (
            legajo INTEGER PRIMARY KEY,
            nombre TEXT NOT NULL,
            usuario TEXT NOT NULL UNIQUE
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS dias_disponibles (
            legajo INTEGER PRIMARY KEY,
            dias_totales INTEGER NOT NULL,
            dias_usados INTEGER NOT NULL,
            FOREIGN KEY (legajo) REFERENCES empleados(legajo)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS solicitudes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            legajo INTEGER NOT NULL,
            fecha_inicio TEXT NOT NULL,
            fecha_fin TEXT NOT NULL,
            dias_solicitados INTEGER NOT NULL,
            fecha_registro TEXT NOT NULL,
            estado_solicitud TEXT NOT NULL,
            FOREIGN KEY (legajo) REFERENCES empleados(legajo)
        )
    """)
    conn.commit()


# CARGA DE DATOS DE PRUEBA DESDE CSV

def cargar_datos_csv(conn):
    cursor = conn.cursor()
    try:
        # CARGA INICIAL DE EMPLEADOS
        cursor.execute("SELECT COUNT(*) FROM empleados")
        if cursor.fetchone()[0] == 0:
            with open(ARCHIVO_EMPLEADOS, newline="", encoding="utf-8") as archivo:
                for fila in csv.DictReader(archivo):
                    cursor.execute(
                        "INSERT INTO empleados (legajo, nombre, usuario) VALUES (?, ?, ?)",
                        (int(fila["legajo"]), fila["nombre"].lower(), fila["usuario"].lower()),
                    )

        # CARGA INICIAL DE SALDOS
        cursor.execute("SELECT COUNT(*) FROM dias_disponibles")
        if cursor.fetchone()[0] == 0:
            with open(ARCHIVO_DIAS, newline="", encoding="utf-8") as archivo:
                for fila in csv.DictReader(archivo):
                    cursor.execute(
                        "INSERT INTO dias_disponibles (legajo, dias_totales, dias_usados) VALUES (?, ?, ?)",
                        (int(fila["legajo"]), int(fila["dias_totales"]), int(fila["dias_usados"])),
                    )
        conn.commit()
    except FileNotFoundError as error:
        print(f"ERROR CRITICO: no se encontro el archivo {error.filename}")
        sys.exit(1)


# ACCESO A DATOS: BUSQUEDA DE EMPLEADO

def buscar_empleado_por_usuario(conn, usuario):
    cursor = conn.cursor()
    cursor.execute("SELECT legajo, nombre FROM empleados WHERE usuario = ?", (usuario,))
    fila = cursor.fetchone()
    if fila:
        return {"legajo": fila[0], "nombre": fila[1]}
    return None


# ACCESO A DATOS: SALDO DISPONIBLE

def obtener_saldo(conn, legajo):
    cursor = conn.cursor()
    cursor.execute(
        "SELECT dias_totales - dias_usados FROM dias_disponibles WHERE legajo = ?",
        (legajo,),
    )
    fila = cursor.fetchone()
    return fila[0] if fila else 0


# ACCESO A DATOS: REGISTRAR SOLICITUD Y DESCONTAR SALDO

def registrar_solicitud(conn, sesion, fecha_fin):
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO solicitudes
           (legajo, fecha_inicio, fecha_fin, dias_solicitados, fecha_registro, estado_solicitud)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            sesion.legajo,
            sesion.fecha_inicio.strftime("%d/%m/%Y"),
            fecha_fin.strftime("%d/%m/%Y"),
            sesion.dias_pedidos,
            datetime.now().strftime("%d/%m/%Y %H:%M"),
            "aprobada",
        ),
    )
    cursor.execute(
        "UPDATE dias_disponibles SET dias_usados = dias_usados + ? WHERE legajo = ?",
        (sesion.dias_pedidos, sesion.legajo),
    )
    conn.commit()


# ACCESO A DATOS: HISTORIAL DE SOLICITUDES

def obtener_historial(conn, legajo):
    cursor = conn.cursor()
    cursor.execute(
        """SELECT fecha_inicio, fecha_fin, dias_solicitados, estado_solicitud
           FROM solicitudes WHERE legajo = ? ORDER BY id""",
        (legajo,),
    )
    return cursor.fetchall()


# VALIDACION DE FORMATO DE FECHA (CAMINO INFELIZ)

def validar_formato_fecha(texto):
    try:
        return datetime.strptime(texto, "%d/%m/%Y")
    except ValueError:
        return None


# VALIDACION DE NUMERO ENTERO (CAMINO INFELIZ)

def validar_numero_entero(texto):
    try:
        return int(texto)
    except ValueError:
        return None


# HANDLER: SOLICITANDO LEGAJO (GATEWAY - EXISTENCIA DE USUARIO)

def manejar_solicitando_legajo(sesion, conn):
    entrada = input("\nIngrese su nombre de usuario para identificarse: ").strip().lower()
    empleado = buscar_empleado_por_usuario(conn, entrada)

    if empleado is None:
        sesion.intentos_legajo += 1
        restantes = MAX_INTENTOS_LOGIN - sesion.intentos_legajo
        if restantes > 0:
            print(f"Usuario no encontrado. Le quedan {restantes} intento(s).")
        else:
            print("Se supero el limite de intentos. Derivando a Recursos Humanos.")
            sesion.estado = Estado.FINALIZADO
        return

    sesion.legajo = empleado["legajo"]
    sesion.nombre = empleado["nombre"]
    print(f"Bienvenido/a, {sesion.nombre.title()}.")
    sesion.estado = Estado.MENU_PRINCIPAL


# HANDLER: MENU PRINCIPAL

def manejar_menu_principal(sesion, conn):
    print("\n----- MENU PRINCIPAL -----")
    print("1. Solicitar vacaciones")
    print("2. Consultar saldo de dias")
    print("3. Ver historial de solicitudes")
    print("4. Salir")
    opcion = input("Seleccione una opcion: ").strip().lower()

    if opcion == "1":
        saldo = obtener_saldo(conn, sesion.legajo)
        if saldo <= 0:
            print("No posee dias disponibles para solicitar.")
            return
        sesion.estado = Estado.SOLICITANDO_FECHA_INICIO
    elif opcion == "2":
        saldo = obtener_saldo(conn, sesion.legajo)
        print(f"{sesion.nombre.title()}, su saldo disponible es de {saldo} dia(s).")
    elif opcion == "3":
        historial = obtener_historial(conn, sesion.legajo)
        if not historial:
            print("Aun no registra solicitudes.")
        else:
            for fila in historial:
                print(f"Del {fila[0]} al {fila[1]} - {fila[2]} dia(s) - {fila[3].title()}")
    elif opcion == "4":
        print(f"Hasta luego, {sesion.nombre.title()}.")
        sesion.estado = Estado.FINALIZADO
    else:
        print("Opcion invalida. Ingrese un numero del 1 al 4.")


# HANDLER: SOLICITANDO FECHA DE INICIO (GATEWAY - FORMATO FECHA)

def manejar_fecha_inicio(sesion, conn):
    entrada = input("Ingrese la fecha de inicio (DD/MM/AAAA): ").strip().lower()
    fecha = validar_formato_fecha(entrada)

    if fecha is None:
        print("Formato invalido. Use el formato DD/MM/AAAA (ej: 05/01/2027).")
        return

    if fecha.date() < datetime.now().date():
        print("La fecha no puede ser anterior al dia de hoy.")
        return

    sesion.fecha_inicio = fecha
    sesion.estado = Estado.SOLICITANDO_CANTIDAD_DIAS


# HANDLER: SOLICITANDO CANTIDAD DE DIAS (GATEWAY - SALDO)

def manejar_cantidad_dias(sesion, conn):
    saldo = obtener_saldo(conn, sesion.legajo)
    entrada = input(f"Tiene {saldo} dia(s) disponibles. Cuantos desea tomar?: ").strip().lower()
    dias = validar_numero_entero(entrada)

    if dias is None:
        print("Debe ingresar un valor numerico entero.")
        return

    if dias <= 0:
        print("La cantidad debe ser mayor a cero.")
        return

    if dias > saldo:
        print(f"No posee saldo suficiente. Maximo disponible: {saldo} dia(s).")
        print("Puede solicitar una cantidad menor o volver al menu.")
        return

    sesion.dias_pedidos = dias
    sesion.estado = Estado.CONFIRMANDO_SOLICITUD


# HANDLER: CONFIRMANDO SOLICITUD

def manejar_confirmacion(sesion, conn):
    fecha_fin = sesion.fecha_inicio + timedelta(days=sesion.dias_pedidos - 1)

    print("\n----- RESUMEN DE LA SOLICITUD -----")
    print(f"Empleado: {sesion.nombre.title()}")
    print(f"Inicio: {sesion.fecha_inicio.strftime('%d/%m/%Y')}")
    print(f"Fin estimado: {fecha_fin.strftime('%d/%m/%Y')}")
    print(f"Dias solicitados: {sesion.dias_pedidos}")

    respuesta = input("Confirma la solicitud? (s/n): ").strip().lower()

    if respuesta == "s":
        registrar_solicitud(conn, sesion, fecha_fin)
        print("Solicitud registrada con exito.")
        sesion.estado = Estado.MENU_PRINCIPAL
    elif respuesta == "n":
        print("Solicitud cancelada.")
        sesion.estado = Estado.MENU_PRINCIPAL
    else:
        print("Respuesta no valida. Responda con 's' o 'n'.")


# TABLA DE TRANSICIONES (NUCLEO DE LA FSM)

TRANSICIONES = {
    Estado.SOLICITANDO_LEGAJO: manejar_solicitando_legajo,
    Estado.MENU_PRINCIPAL: manejar_menu_principal,
    Estado.SOLICITANDO_FECHA_INICIO: manejar_fecha_inicio,
    Estado.SOLICITANDO_CANTIDAD_DIAS: manejar_cantidad_dias,
    Estado.CONFIRMANDO_SOLICITUD: manejar_confirmacion,
}


# MOTOR PRINCIPAL DE LA MAQUINA DE ESTADOS

def ejecutar_bot(conn):
    sesion = SesionUsuario()
    while sesion.estado != Estado.FINALIZADO:
        accion_actual = TRANSICIONES[sesion.estado]
        accion_actual(sesion, conn)


# PUNTO DE ENTRADA DEL PROGRAMA

def main():
    conn = conectar_bd()
    crear_tablas(conn)
    cargar_datos_csv(conn)

    print("=" * 48)
    print("BOT DE GESTION DE VACACIONES".center(48))
    print("=" * 48)

    try:
        ejecutar_bot(conn)
    except (KeyboardInterrupt, EOFError):
        print("\nSesion finalizada por el usuario.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
