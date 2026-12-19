# Copyright (C) 2026 Corporación de Tecnología CORTEC S.R.L.
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Crea el usuario con el que se procesa el webhook de WhatsApp (v1.0.23).

El webhook verifica la firma de Meta y luego procesa como este usuario en
vez de Guest (ver overrides/whatsapp_webhook.py). Necesita poder leer el
Lead/Deal del mensaje: notify_agent de CRM lo comprueba con
check_permission("read").

Por qué "Sales Manager" y no un rol propio: CRM decide el acceso a Lead y
Deal con su propio has_permission (crm.permissions.org_hierarchy), que no
mira Custom DocPerm. Con la jerarquía de ventas activa, deja pasar a
Administrator, System Manager y a un Sales Manager que no esté en la
jerarquía; al resto solo en sus propios registros. Un rol de solo lectura
no bastaría.

Por eso el patch:
  - no agrega al usuario a CRM Sales Hierarchy, y avisa si alguien lo hizo
    (no lo quita: puede ser intencional);
  - no le pone contraseña ni le envía correo de bienvenida: no puede
    iniciar sesión, solo actúa tras una firma válida de Meta.

Idempotente: si el usuario existe, solo se asegura de que esté habilitado
y tenga el rol.
"""
from __future__ import annotations

import frappe

from cortec_helpdesk.overrides.whatsapp_webhook import get_webhook_user

ROLE = "Sales Manager"
FIRST_NAME = "WhatsApp"
SALES_HIERARCHY = "CRM Sales Hierarchy"


def execute():
    if not frappe.db.exists("Role", ROLE):
        _report(f"No existe el rol {ROLE} (¿CRM sin instalar?). No se creó el usuario del webhook.")
        return

    user_id = get_webhook_user()
    if frappe.db.exists("User", user_id):
        user = frappe.get_doc("User", user_id)
    else:
        user = frappe.new_doc("User")
        user.email = user_id
        user.first_name = FIRST_NAME
        user.user_type = "System User"
        user.send_welcome_email = 0
        user.flags.no_welcome_mail = True

    user.enabled = 1
    if ROLE not in {row.role for row in user.get("roles", [])}:
        user.append("roles", {"role": ROLE})
    user.save(ignore_permissions=True)

    if _in_sales_hierarchy(user.name):
        _report(
            f"{user.name} está en {SALES_HIERARCHY}: CRM solo le dejará leer sus "
            "propios Leads/Deals y el webhook puede volver a dar 403. Quitarlo de "
            "la jerarquía a mano."
        )

    _report(f"Usuario del webhook de WhatsApp listo: {user.name} ({ROLE})")


def _in_sales_hierarchy(user: str) -> bool:
    """True si el usuario aparece en cualquier campo de CRM Sales Hierarchy que enlace a User."""
    if not frappe.db.exists("DocType", SALES_HIERARCHY):
        return False
    if frappe.db.exists(SALES_HIERARCHY, user):
        return True

    meta = frappe.get_meta(SALES_HIERARCHY)
    doctypes = [SALES_HIERARCHY] + [df.options for df in meta.get_table_fields()]
    for doctype in doctypes:
        for df in frappe.get_meta(doctype).fields:
            if df.fieldtype == "Link" and df.options == "User":
                if frappe.db.exists(doctype, {df.fieldname: user}):
                    return True
    return False


def _report(message: str) -> None:
    # print sale en la salida de bench migrate; el logger, en el archivo.
    print(message)
    frappe.logger("cortec_helpdesk").info(message)
