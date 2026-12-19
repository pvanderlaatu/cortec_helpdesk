# Copyright (C) 2026 Corporación de Tecnología CORTEC S.R.L.
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# This file is part of CORTEC Helpdesk.
#
# CORTEC Helpdesk is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# CORTEC Helpdesk is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with CORTEC Helpdesk. If not, see <https://www.gnu.org/licenses/>.
"""
cortec_helpdesk.overrides.whatsapp_webhook
==========================================
Webhook de WhatsApp (Meta) con firma verificada y un usuario propio.

El webhook de frappe_whatsapp corre como Guest y acepta cualquier POST.
Dos problemas:

  1. Al guardar el WhatsApp Message, el on_update de CRM (notify_agent)
     busca a los asignados del Lead/Deal con check_permission("read").
     Guest no tiene ese permiso: PermissionError, 403 a Meta y rollback
     de todo el mensaje. Los entrantes dejan de llegar.
  2. Cualquiera puede inyectar mensajes falsos con un POST.

Este override se registra en hooks.py (override_whitelisted_methods) y,
sin tocar frappe_whatsapp ni CRM:

  GET   → la verificación de Meta (hub.verify_token) pasa tal cual al
          original.
  POST  → verifica X-Hub-Signature-256 (HMAC-SHA256 del cuerpo crudo con
          el App Secret de la Meta App). Si es válida, procesa con el
          original como el usuario del webhook y vuelve a Guest al
          terminar. Si no, 403 sin procesar nada.

Configuración por sitio, en site_config.json (nunca en el código):

  whatsapp_app_secret     App Secret de la Meta App. Sin él, todo POST
                          se rechaza (fail-closed).
  whatsapp_webhook_user   Usuario con el que se procesa. Por defecto
                          whatsapp-webhook@tecnocr.net (lo crea el patch
                          create_whatsapp_webhook_user).
"""
from __future__ import annotations

import hashlib
import hmac

import frappe
from werkzeug.wrappers import Response

DEFAULT_WEBHOOK_USER = "whatsapp-webhook@tecnocr.net"
SIGNATURE_HEADER = "X-Hub-Signature-256"
SIGNATURE_PREFIX = "sha256="

# Meta reintenta durante horas un webhook que falla: un rechazo por
# motivo cada tanto basta en el Error Log. El log de archivo sí los anota
# todos.
REJECTION_LOG_SECONDS = 600


@frappe.whitelist(allow_guest=True)
def webhook():
    """Punto de entrada que reemplaza a frappe_whatsapp.utils.webhook.webhook."""
    from frappe_whatsapp.utils.webhook import webhook as _original

    request = _get_request()
    if request.method == "GET":
        return _original()

    # La firma se calcula sobre los bytes exactos que envió Meta, no sobre
    # form_dict (que ya es el JSON reinterpretado).
    error = verify_signature(
        request.get_data(), request.headers.get(SIGNATURE_HEADER), get_app_secret()
    )
    if error:
        _log_rejection(error)
        # Se devuelve la respuesta en vez de lanzar PermissionError: así la
        # petición termina sin rollback y el registro del rechazo queda.
        return Response("Forbidden", status=403)

    with _as_user(get_webhook_user()):
        return _original()


# ---------------------------------------------------------------------------
# Firma
# ---------------------------------------------------------------------------

def verify_signature(payload: bytes, header: str | None, secret: str | None) -> str | None:
    """
    None si ``header`` es la firma correcta de ``payload`` con ``secret``;
    si no, el motivo del rechazo (para el log, nunca para la respuesta).
    """
    if not secret:
        return "falta whatsapp_app_secret en site_config.json"
    if not header:
        return f"falta la cabecera {SIGNATURE_HEADER}"
    if not header.startswith(SIGNATURE_PREFIX):
        return f"cabecera {SIGNATURE_HEADER} sin el prefijo {SIGNATURE_PREFIX}"

    received = header[len(SIGNATURE_PREFIX):].strip().lower()
    expected = hmac.new(secret.encode(), payload or b"", hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received):
        return "la firma no coincide"
    return None


# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------

def get_app_secret() -> str | None:
    return frappe.conf.get("whatsapp_app_secret") or None


def get_webhook_user() -> str:
    return frappe.conf.get("whatsapp_webhook_user") or DEFAULT_WEBHOOK_USER


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_request():
    return frappe.request


class _as_user:
    """
    Procesa como ``user`` y deja todo como estaba, aunque el original falle.

    frappe.set_user no solo cambia el usuario: vacía form_dict (de donde
    el post() original lee el payload) y reemplaza session.sid y
    session.data. Se guardan antes y se reponen en ambos sentidos.
    """

    def __init__(self, user: str):
        self.user = user

    def __enter__(self):
        session = frappe.local.session
        self.previous = (session.user, session.sid, session.data, frappe.local.form_dict)
        frappe.set_user(self.user)
        frappe.local.form_dict = self.previous[3]
        return self

    def __exit__(self, *exc):
        user, sid, data, form_dict = self.previous
        frappe.set_user(user)
        frappe.local.session.sid = sid
        frappe.local.session.data = data
        frappe.local.form_dict = form_dict
        return False


def _log_rejection(reason: str) -> None:
    """
    Registro acotado: nunca el payload ni la cabecera, solo el motivo, el
    IP y el tamaño. Al Error Log como mucho una vez cada
    REJECTION_LOG_SECONDS por motivo.
    """
    request = _get_request()
    details = (
        f"Motivo: {reason}\n"
        f"IP: {getattr(frappe.local, 'request_ip', None) or '-'}\n"
        f"Tamaño del cuerpo: {request.content_length or 0} bytes"
    )
    frappe.logger("cortec_helpdesk").warning(f"WhatsApp webhook rechazado. {details}")

    try:
        cache = frappe.cache()
        key = cache.make_key(f"cortec_whatsapp_webhook_rejected:{reason}")
        if not cache.set(key, 1, ex=REJECTION_LOG_SECONDS, nx=True):
            return
    except Exception:
        # Sin Redis no hay forma de acotar: mejor solo el log de archivo.
        return

    frappe.log_error(title="CORTEC WhatsApp webhook: petición rechazada", message=details)
