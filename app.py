from flask import Flask, jsonify, render_template, request  # Importamos Flask y herramientas para responder HTML y JSON.

from solver import solve_problem  # Importamos la función que resuelve el problema matemático.


app = Flask(__name__)  # Creamos la aplicación Flask principal.


@app.route("/")  # Esta ruta responde cuando el usuario entra a la raíz del sitio.
def home():
    # Esta función solo devuelve la plantilla principal del proyecto.
    return render_template("index.html")  # Flask busca el archivo dentro de la carpeta templates.


@app.route("/solve", methods=["POST"])  # Esta ruta solo acepta peticiones POST porque recibe datos del formulario.
def solve():
    # Leemos el cuerpo de la petición como JSON.
    data = request.get_json(force=True)  # force=True obliga a Flask a intentar interpretar la entrada como JSON.

    try:
        # Llamamos al solver con todos los datos del problema.
        result = solve_problem(data)

        # Si todo sale bien, devolvemos una respuesta JSON con ok=True y el resultado.
        return jsonify({"ok": True, "result": result})
    except ValueError as error:
        # Si el error es de validación, devolvemos un 400 porque la entrada del usuario es incorrecta.
        return jsonify({"ok": False, "error": str(error)}), 400
    except Exception as error:
        # Si ocurre otro error inesperado, devolvemos un mensaje general.
        return jsonify(
            {
                "ok": False,  # Indicamos al frontend que la operación falló.
                "error": "Ocurrio un error inesperado al procesar el problema.",  # Mensaje legible para el usuario.
                "detail": str(error),  # Guardamos el detalle técnico para depuración.
            }
        ), 500  # Código 500 significa error interno del servidor.


if __name__ == "__main__":  # Este bloque solo corre si ejecutamos app.py directamente.
    app.run(debug=True)  # Levantamos el servidor Flask en modo debug.
