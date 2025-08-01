// ================== CONFIGURACIÓN ==================
// La URL de tu backend de Flask.
// Cuando lo despliegues, esta URL cambiará a la de tu servidor (ej. "https://api.tudominio.com")
const BACKEND_URL = "http://localhost:5000"; 

// ========== EVENTOS ==========
document.getElementById("btn-frase").addEventListener("click", generarFraseIA);
document.getElementById("btn-meme").addEventListener("click", generarImagenIA);

// ========== GENERADOR DE FRASES (IA vía Backend) ==========
async function generarFraseIA() {
    const contenedor = document.getElementById("imagen-meme");
    contenedor.innerHTML = `<span class="text-yellow-400">Generando frase IA...</span>`;

    // No necesitas el prompt aquí si tu backend ya tiene uno por defecto o lo maneja.
    // Si quieres que el usuario pueda dar un prompt, lo enviarías en el body.
    const promptUsuario = document.getElementById("frase").value.trim(); // Opcional: para usar la entrada del usuario como prompt inicial

    try {
        const response = await fetch(`${BACKEND_URL}/api/generate-phrase`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ prompt: promptUsuario || "Dame una frase corta y sarcástica para un meme." }) // Envía el prompt al backend
        });

        if (!response.ok) { // Manejo de errores HTTP (4xx, 5xx)
            const errorData = await response.json();
            throw new Error(errorData.error || `Error del servidor: ${response.status}`);
        }

        const data = await response.json();
        const fraseGenerada = data.phrase; // El backend devuelve la frase en la clave 'phrase'
        
        document.getElementById("frase").value = fraseGenerada;
        contenedor.innerHTML = `<span class="text-green-400">Frase lista, ahora genera la imagen 🎯</span>`;
    } catch (err) {
        console.error("Error en generarFraseIA:", err);
        contenedor.innerHTML = `<span class="text-red-500">Error al generar frase: ${err.message || err}</span>`;
    }
}

// ========== GENERADOR DE IMAGEN (Stable Diffusion vía Backend) ==========
async function generarImagenIA() {
    const frase = document.getElementById("frase").value.trim();
    const contenedor = document.getElementById("imagen-meme");

    if (!frase) {
        alert("¡Primero ingresa o genera una frase!");
        return;
    }

    contenedor.innerHTML = `<span class="text-blue-400">Generando imagen con IA...</span>`;

    try {
        const response = await fetch(`${BACKEND_URL}/api/generate-image`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ frase: frase }) // Envía la frase al backend
        });

        if (!response.ok) { // Manejo de errores HTTP (4xx, 5xx)
            const errorData = await response.json();
            throw new Error(errorData.error || `Error del servidor: ${response.status}`);
        }

        const data = await response.json();
        const imageUrl = data.imageUrl; // El backend devuelve la URL en la clave 'imageUrl'

        if (imageUrl) {
            contenedor.innerHTML = `<img src="${imageUrl}" alt="Meme generado" class="w-full h-full object-contain rounded" />`;
        } else {
            throw new Error("No se recibió una URL de imagen válida del servidor.");
        }

    } catch (error) {
        console.error("Error en generarImagenIA:", error);
        contenedor.innerHTML = `<span class="text-red-500">Error al generar imagen: ${error.message || error}</span>`;
    }
}