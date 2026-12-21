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
from __future__ import annotations

"""
cortec_helpdesk.chatbot
=======================
Respuestas de frappe_whatsapp_chatbot escritas en Python, para no
depender de los Server Scripts (deshabilitados en el sitio).

Una WhatsApp Keyword Reply de tipo Script acepta, además del nombre de un
Server Script, la ruta de una función: la app la llama con
frappe.call(ruta, doc=<WhatsApp Message entrante>) y envía lo que
devuelva. Si devuelve None, la app sigue con los Trigger Keywords, la IA
y el Default Response (vacío en CORTEC): no se envía nada.

respuesta_unica — respuesta para lo que no coincide con ninguna otra
                  regla, una sola vez por ventana: si a ese número se le
                  envió cualquier mensaje (del bot o de un agente) en las
                  últimas VENTANA_HORAS, calla. Así el cliente que
                  retoma la conversación no recibe lo mismo con cada
                  mensaje.

                  Si la Keyword Reply tiene un flujo en "Trigger Flow"
                  (habilitado), lo arranca: p. ej. un flujo de una
                  pregunta ("¿En qué le podemos ayudar?") que al
                  terminar avisa del horario y transfiere a un agente.
                  Mientras ese flujo está en curso, las respuestas del
                  cliente las recibe el flujo, no esta función. Sin
                  flujo (o si no arranca), envía el saludo de texto.

Configuración (Keyword Reply):
    Keywords       .          (Regex: coincide con cualquier texto)
    Match Type     Regex
    Priority       1          (la más baja: se evalúa de última)
    Response Type  Script
    Script         cortec_helpdesk.chatbot.respuesta_unica
    Trigger Flow   opcional: el flujo que se arranca
    Response Text  el saludo si no hay flujo (si está vacío, se usa SALUDO)
"""

import frappe
from frappe.utils import add_to_date, now_datetime

from cortec_helpdesk.overrides.whatsapp import PHONE_MATCH_DIGITS

RUTA = "cortec_helpdesk.chatbot.respuesta_unica"
VENTANA_HORAS = 12
SALUDO = (
    "Hola, gracias por escribir a CORTEC. Cuéntenos qué necesita y un asesor "
    "le responde por aquí, de lunes a viernes de 9am a 5pm."
)


def respuesta_unica(doc=None) -> str | dict | None:
    """Flujo o saludo, salvo que al número ya se le haya escrito en la ventana."""
    try:
        if not doc:
            return None

        digitos = "".join(c for c in str(doc.get("from") or "") if c.isdigit())
        if len(digitos) < PHONE_MATCH_DIGITS:
            return None

        if _hubo_saliente_reciente(digitos[-PHONE_MATCH_DIGITS:]):
            return None

        regla = _regla()
        flujo = regla.get("trigger_flow")
        if flujo and frappe.db.get_value("WhatsApp Chatbot Flow", flujo, "enabled"):
            inicio = _arrancar_flujo(doc, flujo)
            if inicio:
                return inicio

        return (regla.get("response_text") or "").strip() or SALUDO
    except Exception:
        # Nunca romper el procesamiento del mensaje entrante: ante la
        # duda, callar (el agente recibe el aviso de todos modos).
        frappe.log_error(title="CORTEC chatbot: error en respuesta_unica")
        return None


def _hubo_saliente_reciente(cola: str) -> bool:
    desde = add_to_date(now_datetime(), hours=-VENTANA_HORAS)
    return bool(
        frappe.db.exists(
            "WhatsApp Message",
            {
                "type": "Outgoing",
                # Los últimos 8 dígitos, como el resto de la app: el
                # número puede venir con o sin 506 y con o sin "+".
                "to": ["like", f"%{cola}%"],
                "creation": [">", desde],
            },
        )
    )


def _regla() -> dict:
    """Response Text y Trigger Flow de la Keyword Reply que llama aquí."""
    return (
        frappe.db.get_value(
            "WhatsApp Keyword Reply",
            {"script": RUTA, "enabled": 1},
            ["response_text", "trigger_flow"],
            as_dict=True,
        )
        or {}
    )


def _arrancar_flujo(doc, flujo: str):
    """
    Crea la sesión del flujo y devuelve su primer mensaje, igual que una
    Keyword Reply de tipo Flow. El número y la cuenta son los del mensaje
    entrante, que es como la app busca después la sesión activa.
    """
    from frappe_whatsapp_chatbot.chatbot.flow_engine import FlowEngine

    return FlowEngine(doc.get("from"), doc.get("whatsapp_account")).start_flow(flujo)
