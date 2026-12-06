# Imágenes propias del medio

Pon aquí las fotos que tengas derecho a usar (propias, o con licencia que permita uso comercial).
Para usarlas, en el guion de cada escena agrega una línea:

    IMAGEN: nombre-del-archivo.jpg

Para indicar el crédito, crea un archivo `creditos.json` en esta carpeta:

    { "nombre-del-archivo.jpg": "Foto: Nombre Apellido" }

Otras formas de pedir imagen en una escena:

    IMAGEN: https://sitio.com/foto.jpg | Autor | CC BY 4.0     (enlace + autor + licencia; sin autor no se usa)
    IMAGEN: Edificio del Congreso Nacional de Chile             (búsqueda en Wikimedia Commons)
    IMAGEN: ninguna                                             (esa escena queda sin imagen)

Sin la línea IMAGEN, el estudio busca solo una imagen de institución o lugar (máximo 3 por video)
en Wikimedia Commons, y solo con licencias que permiten uso comercial y modificación.
Nunca se buscan personas. Toda imagen que no sea una foto propia del hecho se rotula "Imagen referencial".
