'use strict';

if ('serviceWorker' in navigator && window.isSecureContext) {
    navigator.serviceWorker.register(document.body.dataset.serviceWorker).catch(console.warn);
}

const Reconocimiento = window.SpeechRecognition || window.webkitSpeechRecognition;
let dictado = null;

document.addEventListener('click', (event) => {
    const boton = event.target.closest('[data-dictado]');
    if (!boton) return;
    const formulario = boton.form;
    const campo = formulario.elements.frase;
    const estado = formulario.querySelector('[data-voz-estado]');

    function informar(texto) {
        estado.textContent = texto;
        estado.hidden = !texto;
    }

    if (!Reconocimiento) {
        informar('El dictado no está disponible en este navegador. Puedes escribir el movimiento.');
        return;
    }
    if (dictado) {
        dictado.stop();
        return;
    }

    const reconocimiento = new Reconocimiento();
    reconocimiento.lang = 'es-PE';
    reconocimiento.interimResults = false;
    reconocimiento.continuous = false;
    dictado = reconocimiento;
    reconocimiento.onstart = () => {
        boton.setAttribute('aria-pressed', 'true');
        boton.querySelector('span').textContent = 'Detener';
        informar('Escuchando…');
    };
    reconocimiento.onresult = (resultado) => {
        const voz = resultado.results[0][0].transcript.trim();
        campo.value = [campo.value.trim(), voz].filter(Boolean).join(' ').slice(0, campo.maxLength);
        campo.focus();
        informar('Dictado listo. Revisa el texto antes de registrar.');
    };
    reconocimiento.onerror = ({error}) => informar(
        error === 'not-allowed' || error === 'service-not-allowed'
            ? 'Habilita el permiso de micrófono o escribe el movimiento.'
            : 'No se pudo transcribir. Vuelve a intentar o escribe el movimiento.'
    );
    reconocimiento.onend = () => {
        dictado = null;
        boton.setAttribute('aria-pressed', 'false');
        boton.querySelector('span').textContent = 'Dictar';
        if (estado.textContent === 'Escuchando…') informar('Dictado detenido.');
    };

    try {
        reconocimiento.start();
    } catch (error) {
        dictado = null;
        informar('No se pudo activar el micrófono. Puedes escribir el movimiento.');
    }
});

document.addEventListener('submit', (event) => {
    if (event.target.closest('#registro') && dictado) dictado.abort();
}, true);

const estadoRed = document.getElementById('estado-red');
document.body.addEventListener('htmx:beforeRequest', () => { estadoRed.hidden = true; });
document.body.addEventListener('htmx:beforeSwap', (event) => {
    const {xhr} = event.detail;
    if (!xhr.responseURL) return;
    const destino = new URL(xhr.responseURL);
    if (destino.origin === location.origin && destino.pathname === document.body.dataset.login) {
        event.detail.shouldSwap = false;
        location.assign(destino.href);
    }
});

for (const tipo of ['htmx:sendError', 'htmx:responseError', 'htmx:timeout']) {
    document.body.addEventListener(tipo, () => {
        estadoRed.textContent = 'La acción no se pudo confirmar. Comprueba la conexión y vuelve a intentar.';
        estadoRed.hidden = false;
    });
}
