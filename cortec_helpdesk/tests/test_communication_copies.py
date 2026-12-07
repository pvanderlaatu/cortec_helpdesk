# Copyright (C) 2026 Corporación de Tecnología CORTEC S.R.L.
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
bench --site <sitio de pruebas> run-tests --app cortec_helpdesk --module cortec_helpdesk.tests.test_communication_copies
"""
from __future__ import annotations

from unittest import mock

try:
    from frappe.tests import IntegrationTestCase as TestCase
except ImportError:  # Frappe v15
    from frappe.tests.utils import FrappeTestCase as TestCase

from cortec_helpdesk.overrides import communication

EMPRESA = {"soporte@tecnocr.net", "crm@tecnocr.net"}


class _Comm(dict):
    def __getattr__(self, k):
        return self.get(k)

    def set(self, k, v):
        self[k] = v


def _comm(**campos):
    base = dict(
        communication_medium="Email",
        sent_or_received="Sent",
        reference_doctype="HD Ticket",
        cc=None,
        bcc=None,
    )
    base.update(campos)
    return _Comm(base)


class TestCopias(TestCase):
    def _run(self, doc):
        with mock.patch.object(communication, "_company_addresses", return_value=EMPRESA):
            communication.drop_company_addresses_from_copies(doc)
        return doc

    def test_quita_la_cuenta_de_la_empresa_del_cc(self):
        doc = self._run(
            _comm(cc="oaguilar@abmcr.com, 'Corporación CORTEC' <Soporte@tecnocr.net>")
        )
        self.assertEqual(doc.cc, "oaguilar@abmcr.com")

    def test_cc_solo_de_la_empresa_queda_vacio(self):
        self.assertEqual(self._run(_comm(cc="soporte@tecnocr.net")).cc, "")

    def test_tambien_el_bcc(self):
        self.assertEqual(self._run(_comm(bcc="crm@tecnocr.net, otro@x.cr")).bcc, "otro@x.cr")

    def test_nombre_con_coma_entre_comillas(self):
        doc = self._run(_comm(cc='"Kapoor, Riya" <r@x.com>, soporte@tecnocr.net'))
        self.assertEqual(doc.cc, '"Kapoor, Riya" <r@x.com>')

    def test_no_toca_correos_recibidos_ni_otros_doctypes(self):
        recibido = self._run(_comm(sent_or_received="Received", cc="soporte@tecnocr.net"))
        self.assertEqual(recibido.cc, "soporte@tecnocr.net")
        otro = self._run(_comm(reference_doctype="ToDo", cc="soporte@tecnocr.net"))
        self.assertEqual(otro.cc, "soporte@tecnocr.net")
