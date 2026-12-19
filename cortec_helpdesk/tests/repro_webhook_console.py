# Copyright (C) 2026 Corporación de Tecnología CORTEC S.R.L.
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Reproduce un mensaje entrante de WhatsApp pasando por el webhook completo
(firma → usuario del webhook → frappe_whatsapp → hooks de CRM, chatbot y
cortec_helpdesk) SIN guardar nada.

Uso, en la bench console del sitio:

    exec(open("/home/frappe/frappe-bench/apps/cortec_helpdesk/cortec_helpdesk/tests/repro_webhook_console.py").read())

Qué hace:
  - Firma un payload de texto de un número falso (50600000001) con un
    secreto de prueba (no usa ni necesita whatsapp_app_secret).
  - Llama a webhook() como Guest, igual que Meta.
  - Bloquea todo lo que sale del sitio: requests (Meta, Telegram, push),
    correo, realtime y los commits. Los trabajos encolados se corren aquí
    mismo, como el usuario que los encoló, para ver si fallan.
  - Imprime los tracebacks (sobre todo PermissionError) y lo que se habría
    creado; al final hace rollback y comprueba que no quedó nada.

Si algo dice "COMMIT BLOQUEADO", algún hook intentó guardar a la fuerza:
el script lo impidió, pero hay que revisarlo.
"""

import hashlib
import hmac
import json
import time
import traceback
import uuid
from unittest import mock


def _repro_webhook():
    import frappe
    import requests
    from werkzeug.test import EnvironBuilder
    from werkzeug.wrappers import Request

    from cortec_helpdesk.overrides import whatsapp_webhook
    from cortec_helpdesk.patches import create_whatsapp_webhook_user

    NUMERO = "50600000001"
    SECRETO = "secreto-de-prueba-" + uuid.uuid4().hex
    problemas = []

    def contar():
        mensajes = frappe.db.count("WhatsApp Message", {"from": ["like", f"%{NUMERO}"]})
        leads = frappe.db.count("CRM Lead", {"mobile_no": ["like", f"%{NUMERO}"]})
        return mensajes, leads

    antes = contar()
    print(f"Antes: {antes[0]} WhatsApp Message y {antes[1]} CRM Lead de {NUMERO}")
    if any(antes):
        print("Ya hay registros de ese número: bórralos o cambia NUMERO antes de seguir.")
        return

    cuenta = frappe.db.get_value(
        "WhatsApp Account", {"is_default_incoming": 1}, "phone_id"
    ) or frappe.db.get_value("WhatsApp Account", {}, "phone_id")
    if not cuenta:
        print("No hay WhatsApp Account con phone_id.")
        return

    wamid = "wamid.CORTECTEST" + uuid.uuid4().hex
    cuerpo = json.dumps({
        "object": "whatsapp_business_account",
        "entry": [{
            "id": "0",
            "changes": [{
                "field": "messages",
                "value": {
                    "messaging_product": "whatsapp",
                    "metadata": {"display_phone_number": "50600000000", "phone_number_id": cuenta},
                    "contacts": [{"profile": {"name": "Prueba CORTEC"}, "wa_id": NUMERO}],
                    "messages": [{
                        "from": NUMERO,
                        "id": wamid,
                        "timestamp": str(int(time.time())),
                        "type": "text",
                        "text": {"body": "Hola, prueba del webhook (no responder)"},
                    }],
                },
            }],
        }],
    }).encode()
    firma = "sha256=" + hmac.new(SECRETO.encode(), cuerpo, hashlib.sha256).hexdigest()

    environ = EnvironBuilder(
        path="/api/method/frappe_whatsapp.utils.webhook.webhook",
        method="POST",
        data=cuerpo,
        content_type="application/json",
        headers={"X-Hub-Signature-256": firma, "User-Agent": "facebookexternalua"},
    ).get_environ()

    # --- Bloqueos -------------------------------------------------------
    respuesta_meta = mock.MagicMock(status_code=200, ok=True, text="{}")
    respuesta_meta.json.return_value = {"messages": [{"id": "wamid.TEST"}], "ok": True}

    def http_bloqueado(self, method, url, *args, **kwargs):
        # Solo el host: la ruta puede llevar tokens (Telegram pone el del
        # bot en la URL).
        from urllib.parse import urlsplit

        print(f"  [HTTP bloqueado] {method.upper()} {urlsplit(url).netloc}")
        return respuesta_meta

    def commit_bloqueado(*args, **kwargs):
        print("  [COMMIT BLOQUEADO]")
        print("".join(traceback.format_stack(limit=8)[:-1]))

    sql_original = frappe.db.sql

    def sql_vigilado(query, *args, **kwargs):
        if isinstance(query, str) and query.strip().rstrip(";").lower() == "commit":
            commit_bloqueado()
            return ()
        return sql_original(query, *args, **kwargs)

    pendientes = []

    def encolar(method, *args, **kwargs):
        for k in ("queue", "timeout", "now", "job_name", "enqueue_after_commit",
                  "at_front", "is_async", "event", "job_id", "deduplicate", "on_success",
                  "on_failure", "retry"):
            kwargs.pop(k, None)
        nombre = method if isinstance(method, str) else getattr(method, "__qualname__", repr(method))
        print(f"  [encolado] {nombre} (como {frappe.session.user})")
        pendientes.append((frappe.session.user, method, args, kwargs, nombre))

    def encolar_doc(doctype, name=None, method=None, *args, **kwargs):
        for k in ("queue", "timeout", "now", "enqueue_after_commit", "at_front", "job_id",
                  "deduplicate"):
            kwargs.pop(k, None)

        def correr(**kw):
            frappe.get_doc(doctype, name).run_method(method, **kw)

        correr.__qualname__ = f"{doctype}.{method}"
        encolar(correr, **kwargs)

    def log_error(title=None, message=None, *args, **kwargs):
        print(f"  [log_error] {title}\n{message or traceback.format_exc()}")
        problemas.append(f"log_error: {title}")

    def silencio(*args, **kwargs):
        return None

    import frappe.realtime
    import frappe.utils.background_jobs

    parches = [
        mock.patch.object(requests.Session, "request", http_bloqueado),
        mock.patch.object(frappe.db, "commit", commit_bloqueado),
        mock.patch.object(frappe.db, "sql", sql_vigilado),
        mock.patch.object(frappe, "enqueue", encolar),
        mock.patch.object(frappe.utils.background_jobs, "enqueue", encolar),
        mock.patch.object(frappe, "enqueue_doc", encolar_doc),
        mock.patch.object(frappe.utils.background_jobs, "enqueue_doc", encolar_doc),
        mock.patch.object(frappe, "sendmail", silencio),
        mock.patch.object(frappe, "publish_realtime", silencio),
        mock.patch.object(frappe.realtime, "publish_realtime", silencio),
        mock.patch.object(frappe, "log_error", log_error),
        mock.patch.object(whatsapp_webhook, "get_app_secret", return_value=SECRETO),
    ]

    usuario_consola = frappe.session.user
    try:
        for p in parches:
            p.start()

        # El usuario del webhook (si aún no hay migrate, lo crea dentro de
        # esta misma transacción).
        create_whatsapp_webhook_user.execute()

        frappe.local.request = Request(environ)
        frappe.local.request_ip = "127.0.0.1"
        frappe.set_user("Guest")
        frappe.local.form_dict = frappe._dict(json.loads(cuerpo))

        print("\n== webhook() como Guest ==")
        try:
            resultado = whatsapp_webhook.webhook()
            estado = getattr(resultado, "status_code", 200)
            print(f"  Respuesta: {estado}")
            if estado != 200:
                problemas.append(f"webhook devolvió {estado}")
        except Exception as e:
            traceback.print_exc()
            problemas.append(f"webhook: {type(e).__name__}: {e}")
        print(f"  Usuario después: {frappe.session.user} (debe ser Guest)")

        print(f"\n== {len(pendientes)} trabajo(s) encolado(s) ==")
        while pendientes:
            usuario, method, args, kwargs, nombre = pendientes.pop(0)
            frappe.set_user(usuario)
            try:
                (frappe.get_attr(method) if isinstance(method, str) else method)(*args, **kwargs)
                print(f"  OK   {nombre}")
            except Exception as e:
                traceback.print_exc()
                problemas.append(f"{nombre}: {type(e).__name__}: {e}")
                print(f"  FALLA {nombre}")

        print("\n== Lo que se habría creado ==")
        for m in frappe.get_all(
            "WhatsApp Message",
            filters={"from": ["like", f"%{NUMERO}"]},
            fields=["name", "type", "reference_doctype", "reference_name", "owner"],
        ):
            print(f"  WhatsApp Message {m}")
        for lead in frappe.get_all(
            "CRM Lead", filters={"mobile_no": ["like", f"%{NUMERO}"]}, fields=["name", "owner", "lead_owner"]
        ):
            print(f"  CRM Lead {lead}")
        salientes = frappe.get_all(
            "WhatsApp Message",
            filters={"to": ["like", f"%{NUMERO}"], "type": "Outgoing"},
            fields=["name", "message"],
        )
        for m in salientes:
            print(f"  Respuesta (chatbot) {m}")
    finally:
        frappe.db.rollback()
        for p in reversed(parches):
            p.stop()
        frappe.local.request = None
        frappe.set_user(usuario_consola)

    despues = contar()
    print(f"\nDespués del rollback: {despues[0]} WhatsApp Message y {despues[1]} CRM Lead de {NUMERO}")
    if any(despues):
        print("¡QUEDARON REGISTROS! Revisar.")

    print("\n== Resultado ==")
    if problemas:
        for p in problemas:
            print(f"  ✗ {p}")
    else:
        print("  ✓ Sin errores de permisos ni excepciones.")


_repro_webhook()
