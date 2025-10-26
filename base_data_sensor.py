import sqlite3

conexion = sqlite3.connect('basededatos.db')

#crear un cursor
cursor = conexion.cursor()

#crear una tabla
cursor.execute(    f"CREATE TABLE IF NOT EXISTS sensores("+
                    "id INTEGER PRIMARY KEY AUTOINCREMENT,"+
                    "nombre_sensor TEXT NOT NULL,"+
                    "valor_sensor REAL NOT NULL,"+
                    "ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP"+
                    ")")

#guardar los cambios
conexion.commit()

#insertar datos en la tabla
cursor.execute("INSERT INTO sensores (nombre_sensor, valor_sensor) VALUES (?, ?)", 
               ('sensor_temperatura', 24.5))    
conexion.commit()


#listar los datos de la tabla
cursor.execute("SELECT * FROM sensores")
sensores_leidos = cursor.fetchall()
for sensor in sensores_leidos:
    print("ID sensor:", sensor[0])
    print("Nombre sensor:", sensor[1])
    print("Valor sensor:", sensor[2])
    print("--------------")

#cerrar la conexion
conexion.close()

