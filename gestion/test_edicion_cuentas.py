import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient


@override_settings(SECURE_SSL_REDIRECT=False)
class EdicionCuentasTests(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_superuser('antes@example.test', 'antes@example.test', 'SoloPruebas!861')
        self.api = APIClient()
        self.api.force_authenticate(self.usuario)

    def test_correo_actualiza_acceso_y_nombre_se_conserva_por_separado(self):
        respuesta = self.api.patch(f'/api/cuentas/{self.usuario.perfil.pk}/', {'email':'nueva@example.test', 'nombre':'Ana Soto'}, format='json')
        self.assertEqual(respuesta.status_code, 200, respuesta.data)
        self.usuario.refresh_from_db()
        self.assertEqual(self.usuario.username, 'nueva@example.test')
        self.assertEqual(self.usuario.email, 'nueva@example.test')
        self.assertEqual(self.usuario.perfil.nombre, 'Ana Soto')
        self.assertTrue(self.usuario.check_password('SoloPruebas!861'))
        self.api.force_authenticate(None)
        self.assertEqual(self.api.post('/api/auth/ingresar/', {'email':'antes@example.test','password':'SoloPruebas!861'}, format='json').status_code, 401)
        self.assertEqual(self.api.post('/api/auth/ingresar/', {'email':'nueva@example.test','password':'SoloPruebas!861'}, format='json').status_code, 200)

    def test_reinicio_no_recrea_administrador_tras_cambiar_correo_y_clave(self):
        self.usuario.username = self.usuario.email = 'nueva@example.test'
        self.usuario.set_password('ClaveModificada!753')
        self.usuario.save()
        with patch.dict(os.environ, {'INITIAL_ADMIN_EMAIL':'antes@example.test','INITIAL_ADMIN_PASSWORD':'InicialAntigua!964'}):
            call_command('preparar_publico')
        self.assertEqual(get_user_model().objects.count(), 1)
        self.usuario.refresh_from_db()
        self.assertEqual(self.usuario.email, 'nueva@example.test')
        self.assertTrue(self.usuario.check_password('ClaveModificada!753'))
