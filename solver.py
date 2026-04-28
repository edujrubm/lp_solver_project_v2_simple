from dataclasses import dataclass  # dataclass nos permite definir estructuras simples de datos.
from itertools import combinations  # combinations se usa para probar pares de restricciones en el método gráfico.


EPSILON = 1e-9  # Margen pequeño para comparar números decimales sin errores de precisión.
BIG_M = 1_000_000.0  # Penalización grande usada para variables artificiales en Big M.


@dataclass  # Esto convierte la clase en una estructura ligera con constructor automático.
class Restriction:
    coefficients: list[float]  # Lista con coeficientes como [a1, a2, a3].
    operator: str  # Operador de la restricción: <=, >= o =.
    value: float  # Lado derecho de la restricción.


def solve_problem(payload: dict) -> dict:
    # Leemos cuántas variables mandó el frontend.
    variable_count = int(payload.get("variableCount", 0))
    # Leemos cuántas restricciones mandó el frontend.
    restriction_count = int(payload.get("constraintCount", 0))
    # Leemos si el problema es de maximizar o minimizar.
    operation = str(payload.get("operation", "max")).lower()
    # Convertimos la función objetivo a lista de números.
    objective = parse_number_list(payload.get("objective", []), "funcion objetivo")
    # Leemos las restricciones tal como vienen del JSON.
    raw_restrictions = payload.get("constraints", [])

    # Validamos que exista al menos una variable.
    if variable_count <= 0:
        raise ValueError("La cantidad de variables debe ser mayor que cero.")
    # Validamos que exista al menos una restricción.
    if restriction_count <= 0:
        raise ValueError("La cantidad de restricciones debe ser mayor que cero.")
    # Validamos que la función objetivo tenga la cantidad correcta de coeficientes.
    if len(objective) != variable_count:
        raise ValueError("La funcion objetivo no coincide con la cantidad de variables.")
    # Validamos que la cantidad de restricciones coincida con lo indicado.
    if len(raw_restrictions) != restriction_count:
        raise ValueError("La cantidad de restricciones no coincide.")
    # Validamos que la operación sea una de las permitidas.
    if operation not in {"max", "min"}:
        raise ValueError("La operacion debe ser maximizar o minimizar.")

    # Creamos una lista vacía donde guardaremos las restricciones ya convertidas.
    restrictions: list[Restriction] = []
    # Recorremos cada restricción del JSON.
    for index, item in enumerate(raw_restrictions, start=1):
        # Convertimos sus coeficientes a números.
        coefficients = parse_number_list(item.get("coefficients", []), f"restriccion {index}")
        # Verificamos que la cantidad de coeficientes coincida con las variables.
        if len(coefficients) != variable_count:
            raise ValueError(f"La restriccion {index} no tiene la cantidad correcta de coeficientes.")

        # Obtenemos el operador de la restricción.
        operator = item.get("operator")
        # Validamos que el operador sea válido.
        if operator not in {"<=", ">=", "="}:
            raise ValueError(f"La restriccion {index} tiene un operador invalido.")

        # Convertimos el lado derecho a número.
        value = parse_number(item.get("value"), f"valor de la restriccion {index}")
        # Agregamos la restricción ya estructurada a la lista.
        restrictions.append(Restriction(coefficients, operator, value))

    # Resolvemos el problema con simplex.
    simplex_result = simplex_method(objective, restrictions, operation)
    # Si hay exactamente 2 variables, también resolvemos el método gráfico.
    graphical_result = graphical_method(objective, restrictions, operation) if variable_count == 2 else None

    # Devolvemos todo en un solo diccionario listo para el frontend.
    return {
        "normalizedModel": simplex_result["normalized_model"],
        "directSolution": simplex_result["direct_solution"],
        "simplex": simplex_result["simplex"],
        "graphical": graphical_result,
    }


def simplex_method(objective: list[float], restrictions: list[Restriction], operation: str) -> dict:
    # Normalizamos restricciones para que el lado derecho no quede negativo.
    normalized = normalize_restrictions(restrictions)

    # Si el problema es minimización, usamos el negativo para trabajar como maximización.
    working_objective = [-value for value in objective] if operation == "min" else objective[:]

    # Empezamos con los nombres de las variables originales.
    variable_names = [f"x{i + 1}" for i in range(len(objective))]
    # Aquí guardaremos las variables que quedan en la base.
    basis_names: list[str] = []
    # Aquí guardaremos las columnas extra que necesita cada restricción.
    extra_columns_per_row: list[list[tuple[str, float]]] = []

    # Recorremos cada restricción normalizada.
    for index, restriction in enumerate(normalized, start=1):
        # Empezamos con lista vacía de variables extra para esta fila.
        extras: list[tuple[str, float]] = []

        # Si la restricción es <=, agregamos una variable de holgura.
        if restriction.operator == "<=":
            slack = f"s{index}"  # Nombre de la holgura.
            variable_names.append(slack)  # La agregamos a la lista general de columnas.
            extras.append((slack, 1.0))  # En esta fila, su coeficiente será 1.
            basis_names.append(slack)  # Entra inicialmente a la base.
        # Si la restricción es >=, agregamos una de exceso y una artificial.
        elif restriction.operator == ">=":
            excess = f"e{index}"  # Nombre de la variable de exceso.
            artificial = f"a{index}"  # Nombre de la variable artificial.
            variable_names.extend([excess, artificial])  # Las agregamos como nuevas columnas.
            extras.append((excess, -1.0))  # La variable de exceso entra con -1.
            extras.append((artificial, 1.0))  # La artificial entra con 1.
            basis_names.append(artificial)  # La artificial queda inicialmente en la base.
        # Si la restricción es =, solo agregamos una variable artificial.
        else:
            artificial = f"a{index}"  # Nombre de la artificial.
            variable_names.append(artificial)  # La agregamos a las columnas.
            extras.append((artificial, 1.0))  # Su coeficiente en la fila será 1.
            basis_names.append(artificial)  # También queda inicialmente en la base.

        # Guardamos la configuración extra de esta fila.
        extra_columns_per_row.append(extras)

    # Creamos un mapa para saber en qué índice de columna está cada variable.
    column_index = {name: index for index, name in enumerate(variable_names)}
    # Detectamos cuáles columnas pertenecen a variables artificiales.
    artificial_columns = {index for index, name in enumerate(variable_names) if name.startswith("a")}

    # Creamos la lista de filas del tableau simplex.
    rows = []
    # Guardamos cuántas columnas tendrá el tableau sin contar RHS.
    total_columns = len(variable_names)
    # Recorremos restricciones y variables extras al mismo tiempo.
    for restriction, extras in zip(normalized, extra_columns_per_row):
        # Creamos una fila llena de ceros incluyendo una columna final para RHS.
        row = [0.0] * (total_columns + 1)

        # Colocamos los coeficientes originales x1, x2, x3...
        for index, coefficient in enumerate(restriction.coefficients):
            row[index] = coefficient

        # Colocamos las variables extra de esta restricción.
        for name, value in extras:
            row[column_index[name]] = value

        # Colocamos el lado derecho al final de la fila.
        row[-1] = restriction.value
        # Guardamos la fila completa.
        rows.append(row)

    # Creamos la fila Z con todos sus valores en cero al inicio.
    objective_row = [0.0] * (total_columns + 1)
    # Colocamos la función objetivo con signo negativo, como pide simplex.
    for index, coefficient in enumerate(working_objective):
        objective_row[index] = -coefficient

    # Penalizamos las variables artificiales con Big M.
    for index in artificial_columns:
        objective_row[index] = BIG_M

    # Ajustamos la fila Z si alguna artificial ya inició en la base.
    for row_index, basis_name in enumerate(basis_names):
        # Revisamos solo si la variable básica actual es artificial.
        if basis_name.startswith("a"):
            # Recorremos cada columna de la fila incluyendo RHS.
            for column in range(total_columns + 1):
                # Restamos M por la fila correspondiente para equilibrar el tableau inicial.
                objective_row[column] -= BIG_M * rows[row_index][column]

    # Aquí guardaremos cada paso del procedimiento para mostrarlo en pantalla.
    steps = []
    # Empezamos numerando iteraciones desde 1.
    step_number = 1

    # Iniciamos el ciclo principal del método simplex.
    while True:
        # Elegimos la columna entrante usando la fila Z.
        entering = choose_entering_column(objective_row, rows)
        # Si no hay columna entrante, significa que ya llegamos al óptimo.
        if entering is None:
            steps.append(
                {
                    "title": "Fin del metodo",  # Título del último estado.
                    "description": "Ya no hay coeficientes negativos en la fila Z, por eso la solucion actual es optima.",  # Descripción teórica.
                    "tableau": format_tableau(variable_names, basis_names, rows, objective_row),  # Tabla final.
                }
            )
            break  # Salimos del ciclo porque el método terminó.

        # Elegimos la fila saliente usando la razón mínima.
        leaving = choose_leaving_row(rows, entering)
        # Si no hay fila saliente, el problema es no acotado.
        if leaving is None:
            raise ValueError("El problema es no acotado.")

        # Guardamos la información del paso antes de modificar la tabla.
        steps.append(
            {
                "title": f"Iteracion {step_number}",  # Nombre de la iteración actual.
                "description": (
                    f"Entra {variable_names[entering]} porque mejora la funcion objetivo. "
                    f"Sale {basis_names[leaving]} por la regla de la razon minima."
                ),  # Explicación del movimiento.
                "pivot": {
                    "entering": variable_names[entering],  # Variable que entra a la base.
                    "leaving": basis_names[leaving],  # Variable que sale de la base.
                    "value": format_number(rows[leaving][entering]),  # Valor del pivote en la tabla.
                },
                "before": format_tableau(variable_names, basis_names, rows, objective_row),  # Tabla antes del pivoteo.
            }
        )

        # Aplicamos las operaciones fila para pivotear.
        pivot_table(rows, objective_row, leaving, entering)
        # Actualizamos la variable básica de esa fila.
        basis_names[leaving] = variable_names[entering]

        # Guardamos cómo quedó la tabla después del pivoteo.
        steps[-1]["after"] = format_tableau(variable_names, basis_names, rows, objective_row)
        # Pasamos a la siguiente iteración.
        step_number += 1

    # Creamos un diccionario donde inicialmente todas las variables valen 0.
    solution = {name: 0.0 for name in variable_names}
    # Recorremos la base final.
    for index, basis_name in enumerate(basis_names):
        # La variable básica toma el valor del RHS de su fila.
        solution[basis_name] = rows[index][-1]

    # Si una artificial quedó con valor distinto de 0, el problema no es factible.
    for index in artificial_columns:
        if abs(solution[variable_names[index]]) > EPSILON:
            raise ValueError("El problema no tiene solucion factible.")

    # Leemos únicamente las variables de decisión originales x1, x2, ...
    decision_values = [solution[f"x{i + 1}"] for i in range(len(objective))]
    # Calculamos el valor óptimo real usando la función objetivo original.
    optimal_value = sum(objective[index] * decision_values[index] for index in range(len(objective)))

    # Devolvemos toda la información resumida y paso a paso.
    return {
        "normalized_model": {
            "operation": "Maximizar" if operation == "max" else "Minimizar",  # Texto para la interfaz.
            "objective": describe_objective(objective, operation),  # Función objetivo en formato legible.
            "restrictions": [describe_restriction(item) for item in normalized],  # Restricciones en texto.
            "note": "Se asume que todas las variables de decision son mayores o iguales a cero.",  # Nota estándar.
        },
        "direct_solution": {
            "operation": "Maximizar" if operation == "max" else "Minimizar",  # Tipo de operación.
            "optimalValue": format_number(optimal_value),  # Valor óptimo de Z.
            "variables": [
                {"name": f"x{i + 1}", "value": format_number(value)}  # Par nombre-valor de cada variable.
                for i, value in enumerate(decision_values)
            ],
            "message": "La solucion directa resume el resultado final obtenido por simplex.",  # Mensaje visual.
        },
        "simplex": {
            "steps": steps,  # Lista completa de pasos del procedimiento.
            "finalTableau": format_tableau(variable_names, basis_names, rows, objective_row),  # Tabla final completa.
        },
    }


def normalize_restrictions(restrictions: list[Restriction]) -> list[Restriction]:
    # Creamos una lista vacía para guardar restricciones ya normalizadas.
    normalized = []

    # Recorremos cada restricción recibida.
    for restriction in restrictions:
        # Copiamos coeficientes para no modificar el original.
        coefficients = restriction.coefficients[:]
        # Copiamos el operador.
        operator = restriction.operator
        # Copiamos el valor del lado derecho.
        value = restriction.value

        # Si el lado derecho es negativo, multiplicamos toda la restricción por -1.
        if value < 0:
            coefficients = [-item for item in coefficients]  # Cambiamos signo de todos los coeficientes.
            value *= -1  # Hacemos positivo el lado derecho.
            if operator == "<=":  # Si el operador era <=, cambia a >=.
                operator = ">="
            elif operator == ">=":  # Si el operador era >=, cambia a <=.
                operator = "<="

        # Guardamos la nueva restricción normalizada.
        normalized.append(Restriction(coefficients, operator, value))

    # Devolvemos la lista normalizada.
    return normalized


def choose_entering_column(objective_row: list[float], rows: list[list[float]]) -> int | None:
    # Inicialmente no hemos encontrado columna entrante.
    entering = None
    # Guardamos el valor más bajo encontrado en la fila Z.
    lowest_value = 0.0

    # Recorremos todas las columnas excepto RHS.
    for index, value in enumerate(objective_row[:-1]):
        # Solo nos interesan columnas negativas en Z y que puedan pivotear.
        if value < lowest_value and any(row[index] > EPSILON for row in rows):
            lowest_value = value  # Actualizamos el valor más negativo.
            entering = index  # Guardamos el índice de esa columna.

    # Devolvemos la columna entrante o None si no hay mejora.
    return entering


def choose_leaving_row(rows: list[list[float]], entering_column: int) -> int | None:
    # Inicialmente no hay fila saliente.
    leaving = None
    # Inicialmente no hay mejor razón.
    best_ratio = None

    # Recorremos cada fila de restricciones.
    for row_index, row in enumerate(rows):
        coefficient = row[entering_column]  # Leemos el coeficiente de la columna entrante.
        if coefficient <= EPSILON:  # Si no es positivo, no se puede usar para la razón mínima.
            continue

        ratio = row[-1] / coefficient  # Calculamos RHS dividido entre el coeficiente positivo.
        if ratio < 0:  # Ignoramos razones negativas.
            continue

        # Si es la primera razón válida o mejora la anterior, la guardamos.
        if best_ratio is None or ratio < best_ratio:
            best_ratio = ratio
            leaving = row_index

    # Devolvemos el índice de la fila que sale o None si no existe.
    return leaving


def pivot_table(rows: list[list[float]], objective_row: list[float], pivot_row: int, pivot_column: int) -> None:
    # Tomamos el valor pivote.
    pivot = rows[pivot_row][pivot_column]
    # Dividimos toda la fila pivote entre el pivote para volverlo 1.
    rows[pivot_row] = [value / pivot for value in rows[pivot_row]]

    # Recorremos todas las filas para limpiar la columna pivote.
    for row_index, row in enumerate(rows):
        if row_index == pivot_row:  # Saltamos la fila pivote porque ya quedó normalizada.
            continue

        factor = row[pivot_column]  # Tomamos el valor que queremos eliminar en esa fila.
        if abs(factor) <= EPSILON:  # Si ya es casi cero, no hacemos nada.
            continue

        # Reemplazamos la fila usando fila actual - factor * fila pivote.
        rows[row_index] = [
            current - factor * pivot_value
            for current, pivot_value in zip(row, rows[pivot_row])
        ]

    # También debemos limpiar la columna pivote en la fila Z.
    factor = objective_row[pivot_column]
    if abs(factor) > EPSILON:
        # Aplicamos la misma operación a la fila Z.
        objective_row[:] = [
            current - factor * pivot_value
            for current, pivot_value in zip(objective_row, rows[pivot_row])
        ]


def format_tableau(
    variable_names: list[str], basis_names: list[str], rows: list[list[float]], objective_row: list[float]
) -> dict:
    # Devolvemos la estructura que el frontend necesita para dibujar la tabla.
    return {
        "headers": variable_names + ["RHS"],  # Encabezados de columnas incluyendo RHS.
        "basis": basis_names,  # Variables básicas por fila.
        "rows": [[format_number(value) for value in row] for row in rows],  # Filas ya formateadas como texto.
        "objective": [format_number(value) for value in objective_row],  # Fila Z formateada.
    }


def graphical_method(objective: list[float], restrictions: list[Restriction], operation: str) -> dict:
    # Normalizamos las restricciones antes de trabajar con ellas.
    normalized = normalize_restrictions(restrictions)
    # Convertimos cada restricción a una recta ax + by = c.
    lines = [(item.coefficients[0], item.coefficients[1], item.value) for item in normalized]
    # Empezamos con el origen como punto candidato.
    candidates = {(0.0, 0.0)}

    # Agregamos intersecciones de cada recta con los ejes.
    for line in lines:
        candidates.update(axis_intercepts(line))

    # Agregamos intersecciones entre pares de rectas.
    for first, second in combinations(lines, 2):
        point = line_intersection(first, second)
        if point is not None:
            candidates.add(point)

    # Aquí guardaremos solo los puntos que sí son factibles.
    feasible_points = []
    # Recorremos todos los candidatos encontrados.
    for x_value, y_value in candidates:
        if x_value < -EPSILON or y_value < -EPSILON:  # Si el punto viola no negatividad, lo ignoramos.
            continue

        # Verificamos si cumple todas las restricciones.
        if all(point_satisfies((x_value, y_value), restriction) for restriction in normalized):
            z_value = objective[0] * x_value + objective[1] * y_value  # Calculamos Z en ese punto.
            feasible_points.append(
                {
                    "x": format_number(x_value),  # Valor formateado de x.
                    "y": format_number(y_value),  # Valor formateado de y.
                    "z": format_number(z_value),  # Valor formateado de Z.
                    "score": z_value,  # Valor numérico real para comparar.
                    "raw": (x_value, y_value),  # Punto original para ordenar.
                }
            )

    # Si no hay puntos factibles, devolvemos lista vacía.
    if not feasible_points:
        return {
            "message": "No se encontraron puntos factibles para el metodo grafico.",
            "points": [],
        }

    # Si es maximización, tomamos el punto con mayor Z; si es minimización, el menor.
    best = max(feasible_points, key=lambda item: item["score"]) if operation == "max" else min(
        feasible_points, key=lambda item: item["score"]
    )

    # Devolvemos todos los puntos factibles y el mejor.
    return {
        "message": "El metodo grafico revisa vertices factibles y evalua la funcion objetivo en cada uno.",
        "points": [
            {"x": item["x"], "y": item["y"], "z": item["z"]}
            for item in sorted(feasible_points, key=lambda item: (item["raw"][0], item["raw"][1]))
        ],
        "bestPoint": {"x": best["x"], "y": best["y"], "z": best["z"]},
    }


def axis_intercepts(line: tuple[float, float, float]) -> set[tuple[float, float]]:
    a_value, b_value, c_value = line  # Desempaquetamos la recta ax + by = c.
    points = set()  # Aquí guardamos los puntos de corte.

    if abs(a_value) > EPSILON:  # Si a no es cero, existe corte con eje X.
        points.add((c_value / a_value, 0.0))
    if abs(b_value) > EPSILON:  # Si b no es cero, existe corte con eje Y.
        points.add((0.0, c_value / b_value))

    return points  # Devolvemos ambos cortes si existen.


def line_intersection(first: tuple[float, float, float], second: tuple[float, float, float]) -> tuple[float, float] | None:
    a1, b1, c1 = first  # Coeficientes de la primera recta.
    a2, b2, c2 = second  # Coeficientes de la segunda recta.
    determinant = a1 * b2 - a2 * b1  # Determinante del sistema.

    if abs(determinant) <= EPSILON:  # Si es cero, no hay intersección única.
        return None

    x_value = (c1 * b2 - c2 * b1) / determinant  # Fórmula de x por determinantes.
    y_value = (a1 * c2 - a2 * c1) / determinant  # Fórmula de y por determinantes.
    return x_value, y_value  # Devolvemos el punto de intersección.


def point_satisfies(point: tuple[float, float], restriction: Restriction) -> bool:
    left = restriction.coefficients[0] * point[0] + restriction.coefficients[1] * point[1]  # Calculamos lado izquierdo.

    if restriction.operator == "<=":  # Si el operador es <=, comparamos de esa manera.
        return left <= restriction.value + EPSILON
    if restriction.operator == ">=":  # Si el operador es >=, comparamos así.
        return left >= restriction.value - EPSILON
    return abs(left - restriction.value) <= EPSILON  # Si es =, comparamos con tolerancia.


def describe_objective(objective: list[float], operation: str) -> str:
    text = " + ".join(f"{format_number(value)}x{i + 1}" for i, value in enumerate(objective))  # Unimos términos.
    return f"{'Maximizar' if operation == 'max' else 'Minimizar'} Z = {text}"  # Devolvemos texto final.


def describe_restriction(restriction: Restriction) -> str:
    text = " + ".join(  # Construimos cada término de la restricción.
        f"{format_number(value)}x{i + 1}" for i, value in enumerate(restriction.coefficients)
    )
    return f"{text} {restriction.operator} {format_number(restriction.value)}"  # Devolvemos el texto completo.


def parse_number_list(values: list, label: str) -> list[float]:
    if not isinstance(values, list):  # Validamos que sí venga una lista.
        raise ValueError(f"La {label} debe enviarse como lista.")
    return [parse_number(value, label) for value in values]  # Convertimos elemento por elemento.


def parse_number(value, label: str) -> float:
    try:
        if value == "" or value is None:  # Rechazamos valores vacíos.
            raise ValueError
        return float(value)  # Convertimos el texto a float.
    except Exception as error:
        raise ValueError(f"El valor ingresado en {label} no es valido.") from error  # Lanzamos error legible.


def format_number(value: float) -> str:
    if abs(value) < EPSILON:  # Si el número es casi cero, lo tratamos como cero.
        value = 0.0
    return f"{value:.4f}".rstrip("0").rstrip(".")  # Quitamos ceros innecesarios al final.
