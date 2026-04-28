# Proyecto IO 2.0 Simplificado

Version sencilla del proyecto de programacion lineal para explicar mejor el codigo.

## Ejecutar

```bash
pip install -r requirements.txt
python app.py
```

## Estructura

- `app.py`: recibe la informacion del formulario y llama al solver
- `solver.py`: contiene la validacion, el metodo simplex y el metodo grafico
- `templates/index.html`: interfaz principal
- `static/js/app.js`: genera el formulario y pinta resultados
- `static/css/styles.css`: estilos verdes y blancos

## Idea principal

La app recibe un problema de programacion lineal y muestra:

- solucion directa
- modelo normalizado
- metodo grafico si hay 2 variables
- simplex paso a paso
