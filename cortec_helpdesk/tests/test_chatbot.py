# Copyright (C) 2026 Corporación de Tecnología CORTEC S.R.L.
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
bench --site <sitio de pruebas> run-tests --app cortec_helpdesk --module cortec_helpdesk.tests.test_chatbot
"""
from __future__ import annotations

from unittest import mock

import frappe

try:
    from frappe.tests import IntegrationTestCase as TestCase
except ImportError:  # Frappe v15
    from frappe.tests.utils import FrappeTestCase as TestCase

from cortec_helpdesk import chatbot


def _entrante(numero="50687111999"):
    return frappe._dict(type="Incoming", **{"from": numero}, message="Sanchez")


def _regla(response_text=None, trigger_flow=None):
    return frappe._dict(response_text=response_text, trigger_flow=trigger_flow)


class TestRespuestaUnica(TestCase):
    """
    El cliente que retoma la conversación no debe recibir lo mismo con
    cada mensaje: solo una vez por ventana.
    """

    def _responder(self, regla=None, reciente=False, flujo_habilitado=1, inicio="¿En qué le ayudamos?"):
        with mock.patch.object(chatbot, "_hubo_saliente_reciente", return_value=reciente), \
                mock.patch.object(chatbot, "_regla", return_value=regla or _regla()), \
                mock.patch.object(frappe.db, "get_value", return_value=flujo_habilitado), \
                mock.patch.object(chatbot, "_arrancar_flujo", return_value=inicio) as arrancar:
            return chatbot.respuesta_unica(_entrante()), arrancar

    def test_sin_mensajes_recientes_saluda(self):
        respuesta, arrancar = self._responder(_regla(response_text="  Hola  "))
        self.assertEqual(respuesta, "Hola")
        arrancar.assert_not_called()

    def test_sin_texto_en_la_keyword_reply_usa_el_saludo_por_defecto(self):
        respuesta, _ = self._responder(_regla())
        self.assertEqual(respuesta, chatbot.SALUDO)

    def test_con_un_saliente_reciente_calla(self):
        respuesta, arrancar = self._responder(_regla(trigger_flow="Consulta general"), reciente=True)
        self.assertIsNone(respuesta)
        arrancar.assert_not_called()

    def test_con_flujo_lo_arranca(self):
        respuesta, arrancar = self._responder(_regla(response_text="Hola", trigger_flow="Consulta general"))
        self.assertEqual(respuesta, "¿En qué le ayudamos?")
        arrancar.assert_called_once()
        self.assertEqual(arrancar.call_args.args[1], "Consulta general")

    def test_un_flujo_deshabilitado_no_se_arranca(self):
        respuesta, arrancar = self._responder(
            _regla(response_text="Hola", trigger_flow="Consulta general"), flujo_habilitado=0
        )
        self.assertEqual(respuesta, "Hola")
        arrancar.assert_not_called()

    def test_si_el_flujo_no_arranca_manda_el_saludo(self):
        respuesta, _ = self._responder(_regla(response_text="Hola", trigger_flow="Consulta general"), inicio=None)
        self.assertEqual(respuesta, "Hola")

    def test_busca_por_los_ultimos_ocho_digitos(self):
        with mock.patch.object(chatbot, "_hubo_saliente_reciente", return_value=True) as reciente:
            chatbot.respuesta_unica(_entrante("+506 8711-1999"))
        reciente.assert_called_once_with("87111999")

    def test_un_numero_demasiado_corto_no_responde(self):
        with mock.patch.object(chatbot, "_hubo_saliente_reciente") as reciente:
            self.assertIsNone(chatbot.respuesta_unica(_entrante("123")))
        reciente.assert_not_called()

    def test_un_error_no_rompe_el_mensaje_entrante(self):
        with mock.patch.object(chatbot, "_hubo_saliente_reciente", side_effect=RuntimeError("db")), \
                mock.patch.object(frappe, "log_error") as log:
            self.assertIsNone(chatbot.respuesta_unica(_entrante()))
        log.assert_called_once()

    def test_el_flujo_usa_el_numero_y_la_cuenta_del_mensaje(self):
        motor = mock.Mock()
        motor.return_value.start_flow.return_value = "inicio"
        flow_engine = mock.Mock(FlowEngine=motor)
        modulos = {
            "frappe_whatsapp_chatbot": mock.Mock(),
            "frappe_whatsapp_chatbot.chatbot": mock.Mock(),
            "frappe_whatsapp_chatbot.chatbot.flow_engine": flow_engine,
        }
        doc = _entrante()
        doc.whatsapp_account = "Cortec"
        with mock.patch.dict("sys.modules", modulos):
            self.assertEqual(chatbot._arrancar_flujo(doc, "Consulta general"), "inicio")
        motor.assert_called_once_with("50687111999", "Cortec")
        motor.return_value.start_flow.assert_called_once_with("Consulta general")
