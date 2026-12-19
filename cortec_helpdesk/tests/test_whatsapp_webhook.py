# Copyright (C) 2026 Corporación de Tecnología CORTEC S.R.L.
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
bench --site <sitio de pruebas> run-tests --app cortec_helpdesk --module cortec_helpdesk.tests.test_whatsapp_webhook

No llaman a Meta ni a frappe_whatsapp: el webhook original se sustituye
por uno simulado que anota con qué usuario y qué payload lo llamaron.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import sys
import types
from unittest import mock

import frappe

try:
    from frappe.tests import IntegrationTestCase as TestCase
except ImportError:  # Frappe v15
    from frappe.tests.utils import FrappeTestCase as TestCase

from cortec_helpdesk.overrides import whatsapp_webhook

SECRETO = "secreto-solo-para-pruebas"
USUARIO = "whatsapp-webhook@example.com"
PAYLOAD = json.dumps({"object": "whatsapp_business_account", "entry": []}).encode()


def _firma(payload: bytes, secreto: str = SECRETO) -> str:
    return "sha256=" + hmac.new(secreto.encode(), payload, hashlib.sha256).hexdigest()


class _Peticion:
    def __init__(self, method="POST", body=PAYLOAD, signature=None):
        self.method = method
        self._body = body
        self.headers = {"X-Hub-Signature-256": signature} if signature else {}
        self.content_length = len(body)

    def get_data(self, *args, **kwargs):
        return self._body


class TestVerificarFirma(TestCase):
    def test_firma_valida(self):
        self.assertIsNone(whatsapp_webhook.verify_signature(PAYLOAD, _firma(PAYLOAD), SECRETO))

    def test_hex_en_mayusculas_tambien_vale(self):
        firma = "sha256=" + _firma(PAYLOAD)[7:].upper()
        self.assertIsNone(whatsapp_webhook.verify_signature(PAYLOAD, firma, SECRETO))

    def test_otro_secreto(self):
        firma = _firma(PAYLOAD, "otro-secreto")
        self.assertIsNotNone(whatsapp_webhook.verify_signature(PAYLOAD, firma, SECRETO))

    def test_cuerpo_alterado(self):
        firma = _firma(PAYLOAD)
        self.assertIsNotNone(whatsapp_webhook.verify_signature(PAYLOAD + b" ", firma, SECRETO))

    def test_sin_cabecera(self):
        self.assertIsNotNone(whatsapp_webhook.verify_signature(PAYLOAD, None, SECRETO))

    def test_sin_prefijo(self):
        firma = _firma(PAYLOAD)[7:]
        self.assertIsNotNone(whatsapp_webhook.verify_signature(PAYLOAD, firma, SECRETO))

    def test_sin_secreto(self):
        for secreto in (None, ""):
            self.assertIsNotNone(whatsapp_webhook.verify_signature(PAYLOAD, _firma(PAYLOAD), secreto))


class TestWebhook(TestCase):
    def setUp(self):
        self.llamadas = []

        def original():
            self.llamadas.append(
                {"user": frappe.session.user, "form_dict": dict(frappe.local.form_dict)}
            )
            return "procesado"

        modulo = types.ModuleType("frappe_whatsapp.utils.webhook")
        modulo.webhook = original
        self.modulos = mock.patch.dict(
            sys.modules,
            {
                "frappe_whatsapp": types.ModuleType("frappe_whatsapp"),
                "frappe_whatsapp.utils": types.ModuleType("frappe_whatsapp.utils"),
                "frappe_whatsapp.utils.webhook": modulo,
            },
        )
        self.modulos.start()
        self.addCleanup(self.modulos.stop)

        for nombre, valor in (("get_webhook_user", USUARIO), ("get_app_secret", SECRETO)):
            parche = mock.patch.object(whatsapp_webhook, nombre, return_value=valor)
            parche.start()
            self.addCleanup(parche.stop)

        # El rechazo no debe escribir en el Error Log de la base de pruebas.
        parche = mock.patch.object(whatsapp_webhook, "_log_rejection")
        self.log_rechazo = parche.start()
        self.addCleanup(parche.stop)

        self.usuario_inicial = frappe.session.user
        self.addCleanup(frappe.set_user, self.usuario_inicial)
        frappe.set_user("Guest")

        frappe.local.form_dict = frappe._dict(json.loads(PAYLOAD))

    def _llamar(self, peticion):
        with mock.patch.object(whatsapp_webhook, "_get_request", return_value=peticion):
            return whatsapp_webhook.webhook()

    def test_firma_valida_procesa_como_el_usuario_del_webhook(self):
        resultado = self._llamar(_Peticion(signature=_firma(PAYLOAD)))

        self.assertEqual(resultado, "procesado")
        self.assertEqual(len(self.llamadas), 1)
        self.assertEqual(self.llamadas[0]["user"], USUARIO)
        # set_user vacía form_dict: el original debe seguir viendo el payload.
        self.assertEqual(self.llamadas[0]["form_dict"], json.loads(PAYLOAD))
        self.assertEqual(frappe.session.user, "Guest")
        self.assertEqual(dict(frappe.local.form_dict), json.loads(PAYLOAD))

    def test_firma_invalida_403_sin_procesar(self):
        resultado = self._llamar(_Peticion(signature=_firma(PAYLOAD, "otro-secreto")))

        self.assertEqual(resultado.status_code, 403)
        self.assertEqual(self.llamadas, [])
        self.log_rechazo.assert_called_once()

    def test_sin_cabecera_403(self):
        resultado = self._llamar(_Peticion(signature=None))

        self.assertEqual(resultado.status_code, 403)
        self.assertEqual(self.llamadas, [])

    def test_sin_secreto_configurado_403(self):
        with mock.patch.object(whatsapp_webhook, "get_app_secret", return_value=None):
            resultado = self._llamar(_Peticion(signature=_firma(PAYLOAD)))

        self.assertEqual(resultado.status_code, 403)
        self.assertEqual(self.llamadas, [])

    def test_get_pasa_al_original_sin_firma(self):
        resultado = self._llamar(_Peticion(method="GET", signature=None))

        self.assertEqual(resultado, "procesado")
        self.assertEqual(self.llamadas[0]["user"], "Guest")

    def test_si_el_original_falla_se_vuelve_a_guest(self):
        def falla():
            raise frappe.PermissionError("prueba")

        sys.modules["frappe_whatsapp.utils.webhook"].webhook = falla
        with self.assertRaises(frappe.PermissionError):
            self._llamar(_Peticion(signature=_firma(PAYLOAD)))

        self.assertEqual(frappe.session.user, "Guest")
        self.assertEqual(dict(frappe.local.form_dict), json.loads(PAYLOAD))
