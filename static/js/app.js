const builder = document.getElementById("builder"); // Contenedor donde construiremos el formulario dinámico.
const results = document.getElementById("results"); // Contenedor donde mostraremos resultados.
const generateButton = document.getElementById("generateButton"); // Botón para regenerar el formulario.

generateButton.addEventListener("click", buildForm); // Si el usuario presiona el botón, se vuelve a crear el formulario.

buildForm(); // También generamos el formulario una vez al inicio.

function buildForm() {
    const variableCount = Number(document.getElementById("variableCount").value); // Leemos la cantidad de variables.
    const constraintCount = Number(document.getElementById("constraintCount").value); // Leemos la cantidad de restricciones.

    // Empezamos a construir el formulario como texto HTML.
    let html = `
        <h2>Formulario del problema</h2>
        <form id="problemForm">
            <label>Tipo de operacion</label>
            <select id="operation">
                <option value="max">Maximizar</option>
                <option value="min">Minimizar</option>
            </select>

            <h3>Funcion objetivo</h3>
            <div class="equation-row">
    `;

    // Agregamos los inputs para la función objetivo.
    for (let i = 0; i < variableCount; i += 1) {
        html += `
            <input class="small-input objective" type="number" step="any" data-index="${i}" placeholder="coef">
            <span>x${i + 1}</span>
            ${i < variableCount - 1 ? "<span>+</span>" : ""}
        `;
    }

    // Cerramos la fila de la función objetivo y abrimos la sección de restricciones.
    html += `</div><h3>Restricciones</h3>`;

    // Agregamos cada restricción según la cantidad indicada.
    for (let row = 0; row < constraintCount; row += 1) {
        html += `<div class="restriction-block"><strong>Restriccion ${row + 1}</strong><div class="restriction-row">`;

        // Agregamos los coeficientes de las variables para esta restricción.
        for (let column = 0; column < variableCount; column += 1) {
            html += `
                <input class="small-input restriction-value" type="number" step="any" data-row="${row}" data-column="${column}" placeholder="coef">
                <span>x${column + 1}</span>
                ${column < variableCount - 1 ? "<span>+</span>" : ""}
            `;
        }

        // Al final de cada restricción agregamos operador y valor RHS.
        html += `
            <select class="operator" data-row="${row}">
                <option value="<=">&lt;=</option>
                <option value=">=">&gt;=</option>
                <option value="=">=</option>
            </select>
            <input class="small-input rhs" type="number" step="any" data-row="${row}" placeholder="valor">
            </div></div>
        `;
    }

    // Cerramos el formulario y agregamos el botón para resolver.
    html += `<button type="submit">Resolver problema</button></form>`;
    builder.innerHTML = html; // Insertamos el formulario final en la página.

    // Como el formulario fue creado dinámicamente, aquí le conectamos el evento submit.
    document.getElementById("problemForm").addEventListener("submit", submitProblem);
}

async function submitProblem(event) {
    event.preventDefault(); // Evitamos que la página se recargue al enviar el formulario.

    const variableCount = Number(document.getElementById("variableCount").value); // Volvemos a leer la cantidad de variables.
    const constraintCount = Number(document.getElementById("constraintCount").value); // Volvemos a leer la cantidad de restricciones.
    const operation = document.getElementById("operation").value; // Leemos si es maximizar o minimizar.

    // Tomamos los coeficientes de la función objetivo y los ordenamos por índice.
    const objective = Array.from(document.querySelectorAll(".objective"))
        .sort((a, b) => Number(a.dataset.index) - Number(b.dataset.index))
        .map((input) => input.value || "0");

    const constraints = []; // Aquí construiremos el arreglo final de restricciones.
    for (let row = 0; row < constraintCount; row += 1) {
        // Leemos los coeficientes de la restricción actual y los ordenamos por columna.
        const coefficients = Array.from(document.querySelectorAll(`.restriction-value[data-row="${row}"]`))
            .sort((a, b) => Number(a.dataset.column) - Number(b.dataset.column))
            .map((input) => input.value || "0");

        // Guardamos toda la restricción como un objeto.
        constraints.push({
            coefficients,
            operator: document.querySelector(`.operator[data-row="${row}"]`).value,
            value: document.querySelector(`.rhs[data-row="${row}"]`).value || "0",
        });
    }

    results.innerHTML = `<p class="muted">Resolviendo problema...</p>`; // Mostramos un mensaje temporal.

    try {
        // Enviamos todo el problema al backend usando fetch.
        const response = await fetch("/solve", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                variableCount,
                constraintCount,
                objective,
                constraints,
                operation,
            }),
        });

        const data = await response.json(); // Convertimos la respuesta del backend a objeto JavaScript.
        if (!response.ok || !data.ok) { // Si el backend reportó error, lo convertimos en excepción.
            throw new Error(data.error || "No fue posible resolver.");
        }

        showResults(data.result); // Si todo salió bien, mostramos el resultado.
    } catch (error) {
        results.innerHTML = `<p class="error">Error: ${error.message}</p>`; // Si falla algo, mostramos el error.
    }
}

function showResults(result) {
    // Convertimos la solución directa a una lista HTML.
    const directVariables = result.directSolution.variables
        .map((item) => `<li>${item.name} = ${item.value}</li>`)
        .join("");

    // Convertimos las restricciones normalizadas a una lista HTML.
    const restrictions = result.normalizedModel.restrictions
        .map((item) => `<li>${item}</li>`)
        .join("");

    // Si existe información del método gráfico, construimos su bloque visual.
    const graphicalHtml = result.graphical
        ? `
            <div class="result-box">
                <h3>Metodo grafico</h3>
                ${
                    result.graphical.points.length
                        ? `
                            <table>
                                <thead>
                                    <tr><th>Punto</th><th>x</th><th>y</th><th>Z</th></tr>
                                </thead>
                                <tbody>
                                    ${result.graphical.points.map((point, index) => `
                                        <tr>
                                            <td>P${index + 1}</td>
                                            <td>${point.x}</td>
                                            <td>${point.y}</td>
                                            <td>${point.z}</td>
                                        </tr>
                                    `).join("")}
                                </tbody>
                            </table>
                        `
                        : ""
                }
            </div>
        `
        : `
            <div class="result-box">
                <h3>Metodo grafico</h3>
            </div>
        `;

    // Unimos todas las secciones del resultado final en un solo bloque HTML.
    results.innerHTML = `
        <div class="result-box">
            <h3>Solucion directa</h3>
            <p><strong>Operacion:</strong> ${result.directSolution.operation}</p>
            <p><strong>Valor optimo:</strong> Z = ${result.directSolution.optimalValue}</p>
            <ul>${directVariables}</ul>
            <p>${result.directSolution.message}</p>
        </div>

        <div class="result-box">
            <h3>Modelo normalizado</h3>
            <p><strong>${result.normalizedModel.objective}</strong></p>
            <ul>${restrictions}</ul>
            <p>${result.normalizedModel.note}</p>
        </div>

        ${graphicalHtml}

        <div class="result-box">
            <h3>Simplex paso a paso</h3>
            ${result.simplex.steps.map(showStep).join("")}
        </div>
    `;
}

function showStep(step) {
    // Construimos el HTML para cada paso del método simplex.
    return `
        <div class="result-box">
            <h4>${step.title}</h4>
            ${
                step.pivot
                    ? `<p><strong>Pivote:</strong> ${step.pivot.value}</p>`
                    : ""
            }
            ${step.before ? `<p><strong>Tabla antes</strong></p>${showTable(step.before)}` : ""}
            ${step.after ? `<p><strong>Tabla despues</strong></p>${showTable(step.after)}` : ""}
            ${step.tableau ? `<p><strong>Tabla final</strong></p>${showTable(step.tableau)}` : ""}
        </div>
    `;
}

function showTable(tableau) {
    // Convertimos la estructura del tableau recibida del backend a una tabla HTML.
    return `
        <table>
            <thead>
                <tr>
                    <th>Base</th>
                    ${tableau.headers.map((header) => `<th>${header}</th>`).join("")}
                </tr>
            </thead>
            <tbody>
                ${tableau.rows.map((row, index) => `
                    <tr>
                        <td>${tableau.basis[index]}</td>
                        ${row.map((value) => `<td>${value}</td>`).join("")}
                    </tr>
                `).join("")}
                <tr>
                    <td>Z</td>
                    ${tableau.objective.map((value) => `<td>${value}</td>`).join("")}
                </tr>
            </tbody>
        </table>
    `;
}
