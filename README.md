**Español** | [English](README.en.md)

# CORTEC Helpdesk

Personalizaciones de Frappe Helpdesk para Corporación de Tecnología CORTEC S.R.L.

## Licencia

AGPL-3.0-or-later — Ver archivo [LICENSE](LICENSE).

## Funcionalidades

1. **Control de visibilidad por agente** — cada agente HD solo ve y accede
   a los tickets que tiene asignados.
2. **Asignación automática de tickets** — al crearse un ticket, el sistema
   resuelve el agente responsable siguiendo la cadena:
   `email remitente → Contacto → Cliente → account_manager`
3. **Email routing por doctype** — fuerza que cada email saliente use la
   cuenta de correo correcta según el módulo de origen.
4. **Avisos por Telegram** — avisa con sonido en el móvil del agente
   asignado cuando entra un WhatsApp o un correo de un cliente (opcional).
5. **Alertas en el navegador** — sonido y notificación del navegador en
   /crm y /helpdesk con los mismos eventos (opcional).
6. **Avisos por Raven** — mensaje directo de un bot de Raven, sin salir
   del servidor (opcional).
7. **Registro de consentimientos** — cada consentimiento de privacidad
   o de publicidad queda como un registro inmutable con fecha, canal,
   IP, URL y el texto aceptado, al estilo de los «Acuerdos» de Bitrix24
   (Ley 8968).
8. **Solicitudes de supresión y revocación** — expediente con los plazos
   del Decreto 37554-JP, búsqueda de todo lo que Frappe guarda del
   titular y anonimización irreversible.
9. **Disponibilidad por WhatsApp** — botón en el CRM Deal que le avisa al
   contacto, con una plantilla aprobada, que sus productos ya están en
   inventario (artículos, precio unitario y total con IVA).
10. **Webhook de WhatsApp con firma verificada** — solo procesa lo que Meta
    firmó con el App Secret, y lo procesa con un usuario propio en vez de
    Guest (corrige el 403 que dejaba de registrar los mensajes entrantes).
11. **Una sola respuesta del chatbot** — lo que el bot de WhatsApp no
    reconoce recibe, una vez cada 12 horas, una pregunta corta o un saludo,
    no el mismo texto con cada mensaje.

## Estructura

```
cortec_helpdesk/
├── LICENSE
├── setup.py
├── requirements.txt
├── README.md                   # español
├── README.en.md                # inglés
├── crm_form_scripts/           # CRM Form Scripts para pegar en Desk
└── cortec_helpdesk/
    ├── __init__.py
    ├── hooks.py
    ├── api/
    │   ├── __init__.py          # Endpoints del Worker leads-intake
    │   └── whatsapp_disponibilidad.py  # Botón «Enviar disponibilidad» del Deal
    ├── chatbot.py               # Saludo único del chatbot de WhatsApp
    ├── consent_log.py           # Registro de consentimientos
    ├── privacy.py               # Solicitudes de supresión (Ley 8968)
    ├── patches/                 # Migración de los consentimientos antiguos
    ├── public/js/
    │   └── consent_record.js    # Botón «Registrar consentimiento»
    └── overrides/
        ├── __init__.py
        ├── hd_ticket.py         # Permisos y asignación automática
        ├── communication.py     # Email routing por doctype
        ├── alert_utils.py       # Helpers comunes de avisos
        ├── alerts.py            # Despachador: resuelve el evento y reparte
        ├── telegram.py          # Canal Telegram
        ├── raven.py             # Canal Raven
        ├── raven_channel.py     # Alertas de tickets al canal de Raven
        ├── whatsapp_message.py  # Adjuntos: subida a Meta
        ├── whatsapp_webhook.py  # Webhook de Meta: firma y usuario propio
        ├── signature.py         # Firma distinta en CRM y Helpdesk
        ├── browser_alerts.py    # Alertas audibles en /crm y /helpdesk
        ├── alert_sound.py       # Sonido de alerta propio de cada agente
        ├── consent.py           # Campos de consentimiento del Lead/Contact
        └── email_group_member.py  # Altas y bajas de la lista promocional
```

## Instalación

```bash
bench get-app cortec_helpdesk https://github.com/pvanderlaatu/cortec_helpdesk
bench --site sitio.dominio.com install-app cortec_helpdesk
bench --site sitio.dominio.com migrate
bench restart
```

## Configuración requerida

### 1. Cuentas de correo

| Cuenta                  | Default Outgoing | Default Incoming | Saliente | Entrante |
| ----------------------- | :--------------: | :--------------: | :------: | :------: |
| no-responda@dominio.com |        ✅        |        ❌        |    ✅    |    ❌    |
| correo1@dominio.com     |        ❌        |        ✅        |    ✅    |    ✅    |
| correo2@dominio.com     |        ❌        |        ❌        |    ✅    |    ✅    |

Configuración adicional en **correo1@** y **correo2@** (pestaña Saliente):

- ✅ Utilice siempre esta dirección como dirección de remitente
- ✅ Utilizar siempre este nombre como nombre de remitente

Configuración en **correo1@** (pestaña Entrante):

- Opción de Sincronizar: NO VISTO
- Carpeta IMAP: solo INBOX → Append to: HD Ticket
- No vincular INBOX.Sent
- ✅ Habilitar la vinculación automática en documentos

### 2. Roles

Frappe Helpdesk usa los roles **Agent** (agente) y **Agent Manager**
(asigna y administra). Son los que reconoce `helpdesk.utils.is_agent` /
`is_agent_manager`: sin uno de ellos, el usuario entra al portal de
clientes, no a la interfaz de agentes.

| Rol            | Propósito                     | Visibilidad            |
| -------------- | ----------------------------- | ---------------------- |
| System Manager | Administrador                 | Todos los tickets      |
| Agent Manager  | Supervisor / persona asignadora | Todos los tickets    |
| HD Manager     | Supervisor helpdesk           | Todos los tickets      |
| Agent          | Agente de soporte             | Solo tickets asignados |

Los nombres antiguos **HD Agent** y **HD Agent Lead** se siguen
reconociendo, por si un sitio los creó a mano, pero no son roles
estándar de Helpdesk.

Los avisos de asignación y de tickets sin asignar se envían a los
usuarios con rol **Agent Manager** o **HD Agent Lead**.

Al agente hay que crearlo además desde la administración de Helpdesk
(crea el registro **HD Agent** y asigna el rol "Agent"). Si también
atiende WhatsApp en /crm, necesita el rol **Sales User**.

### 3. Account Manager en cada Cliente

```
ERPNext → Ventas → Clientes → [Cliente]
  → Más información → Account Manager → [email del agente]
```

### 4. Contactos vinculados a Clientes

```
ERPNext → CRM → Contactos → [Contacto]
  → Vincular con → Customer → [nombre del cliente]
```

### 5. Scheduler

```
Configuración del Sistema
  → Run Jobs only Daily if Inactive For (Days) → 365
```

### 6. Adjuntos de WhatsApp

`frappe_whatsapp` no sube los archivos a Meta: le manda un **enlace** y le
pide que lo descargue. El CRM sube los adjuntos como **privados**
(`/private/files/…`), que exigen sesión iniciada, así que Meta recibe un 403
y el mensaje queda en `failed`. Pasa con imágenes, documentos, videos y audios.

Esta app lo corrige con una subclase de WhatsApp Message
(`overrides/whatsapp_message.py`, registrada con `override_doctype_class`):

- **Sube el archivo al endpoint `/media` de Meta** y envía el mensaje con el
  `media_id`. El archivo **sigue siendo privado**: se lee con `get_content()`
  y nunca se expone por HTTP.
- **Documentos:** se envía también el `filename`, el nombre con el que el
  cliente ve y guarda el archivo.
- **No manda la ruta como pie de foto.** El CRM guarda la ruta del archivo en
  el campo `message` y `frappe_whatsapp` la enviaba como `caption`.
- **Nunca deja `message` en NULL.** `WhatsAppArea.vue` del CRM hace
  `whatsapp.message.startsWith('/files/')` sin comprobar nulos: un solo
  mensaje sin texto deja **toda la conversación en blanco**.

Se activa y desactiva en `CORTEC Helpdesk Settings` → **Adjuntos de WhatsApp**.
Viene activado: el patch `enable_whatsapp_media_upload` lo enciende al migrar si
nunca se tocó. **Si la casilla queda apagada, los adjuntos fallan igual que antes
de la v1.0.16**, sin más señal que el `failed` del mensaje.
Apagado, se vuelve al comportamiento original de `frappe_whatsapp`.

**Si la subida falla**, el mensaje queda en `Failed` y el motivo en Error Log
("CORTEC WhatsApp: …"). Nunca se publica un archivo de forma automática.

Límites de Meta: imagen 5 MB, video 16 MB, audio 16 MB, documento 100 MB.

Para reparar conversaciones que ya se quedaron en blanco:

```python
from cortec_helpdesk.overrides.whatsapp_message import fix_null_messages
fix_null_messages()
```

### 7. Avisos por Telegram (opcional)

Frappe CRM y Helpdesk solo avisan en pantalla. Con esta opción, el agente
asignado recibe un mensaje de un bot de Telegram (con sonido, aunque el
móvil esté bloqueado) cuando entra:

- un **WhatsApp** de un cliente en un CRM Lead / CRM Deal, o
- un **correo** recibido en un CRM Lead, CRM Deal o HD Ticket.

El aviso solo incluye el documento, el nombre del cliente y un enlace;
**nunca el texto del mensaje ni el asunto**. Los correos enviados por los
propios agentes no generan aviso.

**Configuración**

1. En Telegram, hablar con **@BotFather** → `/newbot` y copiar el token.
2. `CORTEC Helpdesk Settings` → **Avisos por Telegram**:
   - ✅ Habilitar avisos por Telegram y pegar el token.
   - Elegir qué avisar: WhatsApp y/o correos.
   - *Agrupar avisos (minutos)*: varios mensajes seguidos del mismo
     cliente generan un solo aviso por agente y documento (0 = todos).
   - Guardar.
3. Cada agente abre el bot en Telegram y pulsa **/start**.
4. Dentro de las 24 h siguientes: **Telegram → Detectar chats**, elegir el
   chat y el agente → Agregar. En la tabla se puede desactivar WhatsApp o
   correo por agente.
5. **Telegram → Enviar prueba** para confirmar que llega a cada móvil.

El sitio debe tener `host_name` en `site_config.json` para que los
enlaces del aviso apunten al dominio correcto, y los workers de la cola
`short` deben estar activos.

**En el móvil del agente**

- Poner un tono propio al chat del bot (Telegram → chat → Notificaciones →
  Sonido) y no silenciarlo.
- Android: marcar el chat como *conversación prioritaria* si debe sonar con
  No molestar activo.
- iOS: con el interruptor de silencio solo vibra; permitir Telegram en los
  modos de Concentración que use.
- Xiaomi/Redmi/POCO, Oppo/Realme/OnePlus, Vivo, Honor, Huawei: activar el
  inicio automático de Telegram, batería "Sin restricciones" y bloquear la
  app en recientes (ver <https://dontkillmyapp.com>).
- Si el agente tiene Telegram abierto en el ordenador, Telegram puede no
  avisar en el móvil mientras tanto.

### 8. Alertas en el navegador (opcional)

Mientras el agente tiene **/crm** o **/helpdesk** abierto (aunque la
pestaña esté en segundo plano), suena un tono cuando entra un WhatsApp o un
correo de un cliente en un documento asignado a él. Opcionalmente muestra
también una notificación del navegador; al hacer clic se abre el documento.
Tono distinto para WhatsApp y para correo.

Funciona con los mismos eventos que Telegram, y ambos canales son
independientes: se pueden usar juntos (navegador en el escritorio,
Telegram en el móvil).

**Configuración**

1. `CORTEC Helpdesk Settings` → **Alertas en el navegador** → ✅ Habilitar.
   Elegir WhatsApp y/o correos y el intervalo de consulta (10 s por
   defecto, mínimo 5). Guardar.
2. `bench build --app cortec_helpdesk` (publica el script en `/assets`).
3. Cada agente recarga /crm o /helpdesk y pulsa una vez el botón **🔕**
   (esquina inferior derecha) → pasa a 🔔 y el navegador pide permiso de
   notificaciones. El mismo botón silencia o reactiva el sonido.

**Sonido propio de cada agente**

Cada agente puede cambiar el tono por un archivo suyo, uno para WhatsApp y
otro para correo. En su ficha de usuario (`/app/user/<correo>`, también la
puede abrir desde su perfil) están los campos **Sonido de alerta de
WhatsApp** y **Sonido de alerta de correo**: se sube el archivo con
*Attach*. Si un campo queda vacío, suena el tono por defecto.

- Formatos: mp3, wav u ogg, de hasta 3 MB. Al guardar, el usuario no
  acepta otro tipo ni un archivo más pesado.
- Suena como máximo 10 segundos, aunque el archivo sea más largo.
- Un cambio se nota en la siguiente consulta (segundos), sin recargar la
  página. Si el archivo no se puede reproducir, suena el tono por defecto.
- Hay que dar a los agentes permiso para editar su propio usuario; si no
  ven la sección, revisar los permisos del DocType User.

**Limitaciones**

- Los navegadores exigen una interacción antes de reproducir sonido: tras
  recargar la página basta un clic en cualquier parte.
- Si la pestaña lleva más de 5 minutos oculta, Chrome limita las consultas a
  una por minuto: el aviso puede tardar hasta 1 minuto.
- Con /crm y /helpdesk abiertos a la vez suena una sola vez.
- En el móvil solo suena con la página en pantalla; para el móvil usar
  Telegram.

### 9. Avisos por Raven (opcional)

Mensaje directo de un bot de Raven al agente asignado, con los mismos
eventos que Telegram. **Raven corre en este mismo servidor**, así que el
aviso no sale hacia ningún servicio externo: por eso es el único canal
donde se puede incluir el contenido del mensaje.

Ventaja sobre Telegram: el destinatario es el propio usuario de Frappe,
así que no hay que vincular ningún Chat ID.

**Configuración**

1. Instalar la app Raven en el bench y agregar a los agentes (necesitan
   un **Raven User** habilitado).
2. En Raven, crear un bot, por ejemplo "Alertas CORTEC".
3. `CORTEC Helpdesk Settings` → **Avisos por Raven** → ✅ Habilitar,
   elegir el bot y guardar. Opcionalmente, activar *Incluir el contenido
   del mensaje*.
4. **Raven → Enviar prueba** para confirmar que llega el mensaje directo.

**Limitación en el móvil:** para que suene con la pantalla bloqueada
hacen falta las notificaciones push de Frappe (*Push Notification
Settings*), que en sitios autoalojados dependen de un relay. Si no están
disponibles, Raven sirve para el escritorio y **Telegram sigue siendo el
canal del móvil**.

**Alertas de Helpdesk al canal del equipo**

Además de los mensajes directos, el bot puede publicar en un canal de
Raven (p. ej. `raven-alertas-cortec`) para todo el equipo:

- 🎫 ticket nuevo,
- 🚨 ticket urgente (creado con prioridad *Urgent* o cambiado a ella),
- ⏰ SLA vencido (`agreement_status = Failed`, tickets abiertos; un cron
  cada 5 minutos, una sola vez por ticket).

En **Alertas de Helpdesk al canal** se escribe el ID del canal (el de la
URL `/raven/.../ID`) y se activan los eventos deseados. Si el canal es
privado, el bot debe ser miembro. Un fallo de Raven solo queda en el
Error Log: nunca rompe el guardado del ticket.

### Comparación de los tres canales

| | Raven | Telegram | Navegador |
| --- | --- | --- | --- |
| Sale del servidor | No | Sí | No |
| Puede incluir el mensaje | Sí, opcional | No | No |
| Vinculación por agente | Ninguna | Chat ID | Ninguna |
| Escritorio | Sí | Con Telegram Desktop | Sí, con /crm o /helpdesk abierto |
| Móvil con pantalla bloqueada | Solo con push (relay) | Sí | No |

### 10. Registro de consentimientos

Reproduce los «Acuerdos» y la pantalla «Consentimiento del usuario» de
los formularios de Bitrix24.

- **CORTEC User Agreement** — el texto de cada acuerdo. Cambiar el texto
  sube la versión. Los dos que usa la app son `politica-privacidad`
  (obligatorio) y `promociones` (opcional); `bench migrate` los crea con
  un texto provisional.
- **CORTEC Consent Record** — un registro por evento (Otorgado o
  Revocado) con fecha, canal, IP, URL, navegador, quién lo registró y
  una copia del texto aceptado. Nace enviado y no se puede modificar,
  cancelar ni borrar. Un error se corrige con otro evento.

Los campos `custom_acepta_promociones`, `custom_promociones_origen` y
`custom_consentimiento` del CRM Lead y del Contact son **de solo
lectura**: muestran el último evento del registro para cualquiera de
sus correos. Por eso el Contact que nace al convertir un Lead hereda el
consentimiento sin copiar nada.

Entradas al registro:

| Origen | Canal | Cómo |
| --- | --- | --- |
| Formulario del sitio | Formulario web | Worker `leads-intake` → `cortec_helpdesk.api.web_lead_intake` |
| Llamada, visita, correo | Teléfono / Presencial / Correo | Botón **Consentimientos → Registrar consentimiento** en el Lead o Contact (Desk) |
| Baja de la lista promocional | Baja por correo | Hooks de Email Group Member y Email Unsubscribe, más la conciliación diaria |
| Campos anteriores a v1.0.12 | Histórico | Patch `migrate_consent_fields` |
| Bitrix24 | Bitrix24 | `cortec_bitrix24.api.import_webform_consents` |

La lista promocional sigue el **último evento** de cada correo:

- Si es un Revocado, el correo se da de baja.
- Si es un Otorgado, se suscribe, salvo que tenga una baja global de
  correos del sitio.
- A quien estaba dado de baja solo lo reactiva un consentimiento **nuevo**
  (formulario web, teléfono, presencial o correo). Uno histórico
  (Bitrix24, Histórico) nunca pasa por encima de una baja.

El patch no toca la lista. La importación de Bitrix24 solo lo hace con
`'subscribe': 1`.

Durante la migración desde Bitrix24 (`frappe.flags.in_bitrix24_migration`),
los avisos a agentes y la creación de Leads por WhatsApp no actúan sobre
el histórico.

**Configuración**

1. `bench migrate`.
2. **CORTEC User Agreement** → abrir `politica-privacidad` y
   `promociones` y pegar el texto **exacto** que muestra el formulario
   del sitio. Cada sitio tiene los suyos: no son fixtures.
3. Desplegar el Worker `leads-intake` que llama a `web_lead_intake`.

**Limitaciones**

- Un Lead o Contact con consentimientos registrados no se puede borrar:
  Frappe no borra documentos enlazados desde registros enviados. Las
  solicitudes de supresión se atienden anonimizando (sección 10).
- El botón está en el formulario de Desk (`/app/crm-lead/...`). La
  interfaz `/crm` muestra los campos, pero todavía no tiene el botón.

### 11. Solicitudes de supresión y revocación (Ley 8968)

Cada solicitud de un titular se tramita en un **CORTEC Suppression
Request**, que solo usa el System Manager. El expediente no se puede
cancelar ni borrar.

**Plazos** (Decreto 37554-JP). Se calculan en días hábiles, descontando
sábados, domingos y los feriados de `CORTEC Helpdesk Settings → Feriados`:

| Plazo | Artículo |
| --- | --- |
| Responder: 5 días hábiles desde el día siguiente a la recepción | 18 |
| Pedir información adicional: una sola vez, dentro de esos 5 días. El plazo se pausa; si el titular no responde en 5 días hábiles, la solicitud se tiene por no presentada | 19 |
| Confirmar el cese del tratamiento, si lo pide: 3 días hábiles | 9 |
| Informar la revocación a los encargados: 5 días hábiles | 8 |

Una tarea diaria avisa a los System Manager de las solicitudes que vencen
y marca como «No presentada» las que esperaban información que no llegó.

**Flujo**

1. Crear la solicitud: tipo (Supresión o Revocación), fecha de recepción,
   medio de notificación (art. 17), cómo se acreditó la identidad
   (art. 15), y los correos, teléfonos y nombres del titular.
2. **Buscar datos**. Lista todo lo que se encontró, si el contenido de
   cada documento se conserva o se redacta, y propone B2B o B2C.
3. Elegir la resolución y enviar. Se ejecuta en segundo plano.
4. Revisar el **informe** y el **texto de la respuesta**, enviarla al
   titular y pulsar **Marcar respuesta enviada** (borra el medio de
   notificación).

**Resoluciones de una supresión**

| Resolución | Para | Efecto |
| --- | --- | --- |
| Desasociar | B2B | Anonimiza a la persona y conserva el contenido de tickets, negociaciones y correos, sin sus identificadores. La quita de la empresa (Ley 8968, art. 6.1) |
| Suprimir | B2C | Anonimiza a la persona y redacta el contenido y los adjuntos. Los documentos de una empresa cliente conservan su contenido sin los identificadores |
| Conservar — dato profesional | B2B | No anonimiza; revoca la publicidad y genera la negativa escrita (art. 22). **Apagada** hasta activar *Permitir «Conservar — dato profesional»* en Settings (Decreto art. 3, último párrafo: confirmar con el asesor legal) |

Una **Revocación** solo retira los consentimientos y da de baja de la
lista promocional; no anonimiza.

**Qué hace la supresión**

- Leads y Contacts del titular: datos sustituidos por `Suprimido <hash>`
  y `suprimido-<hash>@suprimido.invalid`. Los Contacts se renombran
  (`rename_doc` actualiza todos los enlaces).
- Correos, notas, comentarios, tareas, llamadas, WhatsApp y tickets: se
  reemplazan su correo, sus teléfonos y sus nombres completos dentro del
  texto, o se redacta el contenido.
- Se borran: adjuntos de lo redactado, Version, Activity Log, cola de
  correo, Deleted Document, miembros de listas y bajas de correo.
- Usuarios del portal (Website User): anonimizados y desactivados.
- Registro de consentimientos: se registra un Revocado «Supresión». El
  correo pasa a su HMAC y se borran la IP, la URL y el navegador. Así
  se conserva la prueba del consentimiento (Decreto art. 6) sin guardar
  el correo en claro.
- El expediente guarda solo los HMAC de los identificadores.
- Todo documento tocado queda en **CORTEC Suppressed Document**, y
  cortec_bitrix24 no vuelve a escribir en él.

El HMAC usa la `encryption_key` del sitio. **Sin esa clave no se puede
comprobar si un correo fue suprimido**: debe estar en las copias de
seguridad de `site_config.json`.

**Límites**

- Solo se reemplazan nombres de dos o más palabras. Apodos, firmas
  escaneadas, cédulas y datos escritos de otra forma no se detectan:
  revise en «Buscar datos» lo que se marcó «conservar».
- El informe lista siempre los pasos que Frappe no puede hacer: copias
  de seguridad, buzones IMAP, avisos ya enviados por Telegram o Raven,
  Error Log y exportaciones previas.
- Usuarios internos de Frappe (agentes): se tratan a mano.

### 12. Firma de correo distinta en CRM y en Helpdesk

Frappe CRM y Frappe Helpdesk leen la **misma** firma, `User.email_signature`, así
que por defecto un agente tiene una sola. Esta app permite una firma propia para
cada módulo, que cada agente edita en su usuario (`/app/user/<correo>`, sección
*Email*):

| Campo | Se usa al |
| --- | --- |
| **Firma en CRM** (`custom_firma_crm`) | escribir un correo desde un Lead o Deal |
| **Firma en Helpdesk** (`custom_firma_helpdesk`) | responder un ticket |
| Firma de correo (`email_signature`) | la general: respaldo de las dos |

Si el campo específico está vacío, todo sigue como antes y se usa la firma
general: quien no llene nada no nota ningún cambio.

Cómo funciona: `overrides/signature.py` envuelve a `crm.api.get_user_signature` y
a `helpdesk.api.auth.get_current_user_email_info` mediante
`override_whitelisted_methods`. Las originales siguen ejecutándose (con sus
permisos y respaldos); solo se sustituye la firma. No se modifica ninguna app
ajena.

**Advertencias**

- La pantalla de perfil del CRM (*Settings → Profile → Signature*) edita la firma
  **general**. Si el agente ya llenó *Firma en CRM*, cambiar la general ahí no
  tendrá efecto en CRM.
- Frappe agrega por su cuenta la firma de la **cuenta de correo** si tiene marcado
  *Add Signature*. Si la firma sale dos veces, desmárquelo en la cuenta
  (`/app/email-account`).
- Los frontends guardan la firma en la caché del navegador: tras cambiarla, hay
  que recargar la página (Ctrl+F5).

### 13. Disponibilidad de productos por WhatsApp

Botón **Enviar disponibilidad (WhatsApp)** en el CRM Deal: envía al contacto
principal del Deal (o al primero, si ninguno está marcado) la plantilla
`disponibilidad_productos_cliente` con:

| Variable | Contenido | Ejemplo |
| --- | --- | --- |
| `{{1}}` | First Name del contacto | `Carlos` |
| `{{2}}` | productos del Deal, separados por `; ` | `2 x HP toner negro #202A CF500A (CRC 48 508.81 c/u)` |
| `{{3}}` | total (suma de los Net Amount, IVA incluido) | `CRC 97 017.62` |

Antes de enviar muestra una vista previa con destinatario, artículos y total.
El mensaje queda en la conversación de WhatsApp del Deal.

**1. Plantilla** — en `/app/whatsapp-templates/new` (Category *Utility*,
Language *Spanish*), nombre `disponibilidad_productos_cliente`, cuerpo:

```
Hola {{1}}, te saludamos de Corporación de Tecnología CORTEC SRL (tecnocr.net). Te informamos que ya tenemos disponible en inventario lo que nos consultaste:
{{2}}
Total: {{3}} IVA incluido.

Si deseas que te lo reservemos o coordinar el envío, respóndenos por este medio para ayudarte con tu pedido.
```

- **Sample Values**: `Carlos, 2 x HP toner negro #202A CF500A (CRC 48 508.81 c/u), CRC 97 017.62`
  (frappe_whatsapp los separa por comas: por eso los montos usan espacio como
  separador de miles y no llevan comas).
- **Field Names**: vacío. Los valores los manda el botón en `body_param`.
- El botón solo envía cuando la plantilla está en estado **APPROVED** (Meta).

**2. Form Script** — en `/app/crm-form-script/new`: DocType *CRM Deal*, View
*Form*, *Enabled*, y como Script el contenido de
`crm_form_scripts/crm_deal_enviar_disponibilidad.js`. Es un registro nuevo; los
Form Scripts estándar del CRM no se tocan.

**3. Probar sin enviar** — en `bench --site <sitio> console`:

```python
from cortec_helpdesk.api.whatsapp_disponibilidad import vista_previa
vista_previa("CRM-DEAL-2026-00189")
```

Devuelve `nombre`, `telefono`, `articulos` y `total`; no crea ningún mensaje.

**Errores que muestra** (en español): Deal sin contactos, contacto sin First
Name o sin móvil, Deal sin productos, lista de productos de más de 900
caracteres, plantilla inexistente o no aprobada, o falta de permiso de
escritura sobre el Deal.

**Advertencia**: la referencia del mensaje (`CRM Deal`) la pueden reapuntar los
hooks `validate` del CRM y de esta app (`route_outgoing_message`) si el número
tiene otro Lead/Deal en seguimiento; el envío no se afecta.

### 14. Webhook de WhatsApp (firma de Meta)

El webhook de `frappe_whatsapp` corre como **Guest** y acepta cualquier POST.
Al guardar un mensaje entrante, el `on_update` del CRM (`notify_agent`) busca
a los asignados del Lead/Deal con `check_permission("read")`; Guest no tiene
ese permiso, la petición termina en **403** y se pierde el mensaje entero
(Meta lo reintenta durante horas y luego lo descarta).

`overrides/whatsapp_webhook.py` reemplaza el endpoint
`frappe_whatsapp.utils.webhook.webhook` (`override_whitelisted_methods`), sin
tocar `frappe_whatsapp` ni el CRM:

- **GET** (verificación de Meta con `hub.verify_token`): pasa tal cual al original.
- **POST**: calcula el HMAC-SHA256 del cuerpo crudo con el **App Secret** y lo
  compara con la cabecera `X-Hub-Signature-256`. Si coincide, procesa con el
  original **como el usuario del webhook** y vuelve a Guest al terminar,
  aunque falle. Si no, responde **403 sin procesar nada**.
- **Sin secreto configurado se rechaza todo (fail-closed).** El rechazo queda
  en el log `cortec_helpdesk` (motivo, IP y tamaño; nunca el payload) y en
  Error Log ("CORTEC WhatsApp webhook: petición rechazada") como mucho una vez
  cada 10 minutos por motivo.

**Configuración, por sitio** (en `site_config.json`, nunca en el repositorio):

| Clave | Contenido |
| --- | --- |
| `whatsapp_app_secret` | App Secret de la Meta App (developers.facebook.com → la app → *Configuración de la app* → *Básica*). **Obligatoria.** |
| `whatsapp_webhook_user` | Usuario con el que se procesa. Opcional; por defecto `whatsapp-webhook@tecnocr.net`. |

Cada sitio necesita **el secreto de su propia Meta App**: si
`soporte.abmcr.com` usa otra app que `soporte.tecnocr.net`, su secreto es otro.

**El usuario del webhook** lo crea el patch `create_whatsapp_webhook_user` al
migrar (idempotente):

- Nombre "WhatsApp", **System User** con el rol **Sales Manager**.
- **No tiene contraseña ni recibe correo de bienvenida: no puede iniciar
  sesión.** Solo actúa dentro del webhook, después de una firma válida de Meta.
- Por qué Sales Manager y no un rol de solo lectura: el CRM decide el acceso
  a Lead y Deal con su propio `has_permission` (`crm.permissions.org_hierarchy`),
  que no mira los DocPerm. Con *Enable Sales Hierarchy* activo, solo deja leer
  todo a Administrator, System Manager y a un **Sales Manager que no esté en
  CRM Sales Hierarchy**.
- **No lo agregue a CRM Sales Hierarchy.** Si aparece ahí, el patch lo avisa
  al migrar (no lo quita) y el webhook puede volver a dar 403.

Efectos visibles:

- El `owner` de los WhatsApp Message entrantes, de los Leads que crean y de
  las notificaciones pasa de *Guest* a `whatsapp-webhook@tecnocr.net`.
- Los trabajos que se encolan durante el webhook (avisos de Telegram, Raven,
  navegador) corren como ese usuario.

**Despliegue** (en este orden):

1. Antes de desplegar, en cada sitio:
   ```bash
   bench --site soporte.tecnocr.net set-config whatsapp_app_secret '<App Secret>'
   ```
   Si se despliega sin el secreto, todos los POST de Meta reciben 403.
2. Reconstruir la imagen y redesplegar los dos stacks.
3. `bench --site <sitio> migrate` (crea el usuario del webhook).
4. Comprobar en el log de nginx/gunicorn que los POST de `facebookexternalua`
   pasan de 403 a 200 y que aparecen WhatsApp Notification Log y WhatsApp
   Message nuevos.

**Probar sin guardar nada** — en `bench --site <sitio> console`:

```python
exec(open("/home/frappe/frappe-bench/apps/cortec_helpdesk/cortec_helpdesk/tests/repro_webhook_console.py").read())
```

Firma con un secreto de prueba un mensaje de texto del número falso
`50600000001`, lo pasa por el webhook completo con todo lo externo bloqueado
(Meta, Telegram, correo, realtime y commits), imprime los errores y hace
rollback.

### 15. Chatbot de WhatsApp: un solo saludo

Cuando un mensaje no coincide con ninguna regla del bot (`frappe_whatsapp_chatbot`),
la app manda su *Default Response* **cada vez**: el cliente que retoma la
conversación recibe el mismo texto con cada mensaje. En CORTEC el *Default
Response* queda **vacío** y en su lugar responde
`cortec_helpdesk.chatbot.respuesta_unica`, que responde **una sola vez cada 12
horas**, con un flujo corto o con un saludo de texto: si a ese número se le envió cualquier mensaje (del bot o de un agente)
en las últimas 12 horas, no responde. El agente recibe el aviso de Telegram de
todos modos.

Es Python y no un Server Script porque los Server Scripts están deshabilitados
en el sitio.

**Configuración** — en `/app/whatsapp-keyword-reply/new`:

| Campo | Valor |
| --- | --- |
| Title | Respuesta por defecto |
| Keywords | `.` |
| Match Type | Regex |
| Priority | 1 (la más baja: las demás reglas deben tener una mayor) |
| Response Type | Script |
| Script | `cortec_helpdesk.chatbot.respuesta_unica` |
| Trigger Flow | opcional: el flujo que se arranca (debe estar habilitado) |
| Response Text | el saludo si no hay flujo; si queda vacío, se usa el de `chatbot.py` |

Y en `/app/whatsapp-chatbot`: *Default Response* vacío y *Session Timeout* 720.

**Flujo sugerido** — en `/app/whatsapp-chatbot-flow/new`, por ejemplo
«Consulta general», **sin Trigger Keywords** (solo lo arranca esta regla):

| Campo | Valor |
| --- | --- |
| Initial Message | Hola, gracias por escribir a CORTEC. |
| Paso 1 | Mensaje «¿En qué le podemos ayudar?», Input Type *Text*, Store As `consulta` |
| Completion Message | Gracias. Un asesor le responde por este medio en horario de atención, de lunes a viernes de 9am a 5pm. |
| On Complete Action | Run Script: la parte del Custom Script del flujo de captura que crea la *WhatsApp Agent Transfer*, para que el bot calle mientras atiende el agente |

Si el flujo está deshabilitado o no arranca, se envía el *Response Text*.

**Advertencia**: la app ejecuta el Custom Script de los flujos con `exec`, sin
el sandbox de los Server Scripts. Solo administradores deben poder editar
*WhatsApp Chatbot Flow*.

**Probar** — desde un teléfono sin transferencia activa: «prueba uno» recibe la
pregunta del flujo (o el saludo); al contestarla llega el mensaje de cierre;
otro mensaje enseguida no recibe nada.

## Flujo de un ticket

```
1. Cliente envía correo a correo1@dominio.com
2. Frappe crea HD Ticket → auto_assign_ticket se ejecuta
3. Sistema resuelve: email → Contacto → Cliente → account_manager
4. Ticket asignado al agente automáticamente
5. Agente y supervisor reciben notificación desde correo1@
6. Helpdesk envía acuse de recibo al cliente desde correo1@
7. Agente responde desde UI → cliente recibe desde correo1@
8. Si no se resuelve agente → los supervisores (Agent Manager) reciben alerta
```

## Email routing

| Doctype                      | Cuenta                  |
| ---------------------------- | ----------------------- |
| HD Ticket                    | correo1@dominio.com     |
| CRM Lead, CRM Deal, Prospect | correo2@dominio.com     |
| Quotation, Sales Order       | correo2@dominio.com     |
| Sales Invoice, Payment Entry | no-responda@dominio.com |

Editar `DOCTYPE_EMAIL_MAP` en `communication.py` para agregar rutas.

**Sin copias a las cuentas de la empresa.** «Responder a todos» copia en CC la
cuenta por la que entró el ticket (p. ej. soporte@). Esa copia regresaba al
buzón, se descargaba como correo recibido y duplicaba el hilo. Al enviar desde
un ticket, Lead o Deal, se quitan del CC y del BCC las direcciones de cualquier
*Email Account* del sitio. El Para no se modifica.

## Diagnóstico

### Verificar cadena email → agente

```python
import frappe
from cortec_helpdesk.overrides.hd_ticket import (
    _find_contact_by_email,
    _find_customer_for_contact,
)

email = "cliente@empresa.com"
contact = _find_contact_by_email(email)
customer = _find_customer_for_contact(contact) if contact else None
manager = frappe.db.get_value("Customer", customer, "account_manager") if customer else None
print(f"{email} → {contact} → {customer} → {manager}")
```

### Diagnóstico masivo de contactos

```python
import frappe
contactos = frappe.db.sql("""
    SELECT ce.email_id, dl.link_name AS cliente, cust.account_manager
    FROM `tabContact` c
    JOIN `tabContact Email` ce ON ce.parent = c.name
    LEFT JOIN `tabDynamic Link` dl
        ON dl.parent = c.name AND dl.parenttype = 'Contact'
        AND dl.link_doctype = 'Customer'
    LEFT JOIN `tabCustomer` cust ON cust.name = dl.link_name
    ORDER BY ce.email_id
""", as_dict=True)

for c in contactos:
    if c.cliente and c.account_manager:
        print(f"  OK  {c.email_id} → {c.cliente} → {c.account_manager}")
    elif c.cliente:
        print(f"  !!  {c.email_id} → {c.cliente} → SIN MANAGER")
    else:
        print(f"  XX  {c.email_id} → SIN CLIENTE")
```

### Verificar email routing

```python
from cortec_helpdesk.overrides.communication import (
    _get_email_account_name, DOCTYPE_EMAIL_MAP,
)
for dt, email in DOCTYPE_EMAIL_MAP.items():
    acc = _get_email_account_name(email)
    print(f"  {'OK' if acc else 'XX'}  {dt} → {email} → {acc}")
```

### Leads duplicados por WhatsApp

Lista los números con más de un CRM Lead, para revisarlos y unificarlos a mano:

```python
import frappe
filas = frappe.db.sql("""
    SELECT RIGHT(REGEXP_REPLACE(mobile_no, '[^0-9]', ''), 8) AS tel,
           COUNT(*) AS n, GROUP_CONCAT(name) AS leads
    FROM `tabCRM Lead`
    WHERE IFNULL(mobile_no, '') != ''
    GROUP BY tel HAVING n > 1
    ORDER BY n DESC
""", as_dict=True)

for f in filas:
    print(f"{f.tel}  x{f.n}  {f.leads}")
```

Desde v1.0.12 ya no se generan nuevos duplicados: un WhatsApp de un número con
un Lead o Deal en seguimiento se vincula al existente.

### Unificar los duplicados que ya existen

`cortec_helpdesk.merge_whatsapp_leads` conserva el Lead **más antiguo** de cada
número, le mueve el historial (WhatsApp, correos, notas, tareas, llamadas,
comentarios y adjuntos) y marca los demás como **Junk**. No borra nada.

```bash
bench --site sitio.dominio.com backup     # primero, siempre
bench --site sitio.dominio.com console
```

```python
from cortec_helpdesk.merge_whatsapp_leads import report, merge

report()                                  # lista los grupos duplicados
merge()                                   # simulacro: no toca nada
merge(dry_run=False)                      # aplica los cambios
merge(phone="61591066", dry_run=False)    # un solo número
```

Los grupos con algún Lead ya convertido a Deal se omiten y se reportan: detrás
hay una negociación, así que se revisan a mano.

### Conversaciones partidas entre Lead y Deal

El emparejamiento por teléfono de Frappe CRM resuelve el contacto y lo lleva a
**su** Deal, sin mirar si está cerrado. Con un cliente recurrente eso partía la
conversación en dos: los mensajes entrantes iban al Lead nuevo (por
`route_unclaimed_message`) y las respuestas del agente al Deal ganado meses
atrás. En la pestaña del Lead parecía que las respuestas "desaparecían".

Desde v1.0.17, `route_outgoing_message` corre en el `validate` de WhatsApp
Message, después del de CRM: si la referencia que puso CRM está cerrada (`Won`
o `Lost`) y existe un Lead o Deal **en seguimiento** para ese número, reapunta
el mensaje al activo. Si no hay ninguno activo no toca nada, porque escribirle
a un cliente desde un Deal cerrado es legítimo.

Para reparar las conversaciones que ya quedaron partidas:

```python
from cortec_helpdesk.overrides.whatsapp import repair_outgoing_references

repair_outgoing_references()                        # simulacro
repair_outgoing_references(dry_run=False)           # aplica
repair_outgoing_references("2098274", dry_run=False)  # un solo número
```

### Ver errores recientes

```python
import frappe
frappe.get_all("Error Log",
    filters={"title": ["like", "%CORTEC%"]},
    fields=["title", "error", "creation"],
    order_by="creation desc", limit=10)
```

## Notas

- No modifica doctypes existentes de Frappe, Helpdesk, CRM o ERPNext.
- Compatible con Frappe v15/v16 y Frappe Helpdesk v2.x.
- Notificaciones usan `now=True` (envío inmediato). Para alto volumen
  cambiar a `now=False` para usar la cola de email.
