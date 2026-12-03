import io
import json
import tempfile
import zipfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from apps.dosar.models import DocumentContabil
from apps.firme.models import AccesFirma, Firma
from apps.firme.test_helpers import inertia_page

from .models import CerereSPVFiscal, MesajSPVFiscal, TokenAgentSPV


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class SpvFiscalAgentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user('spvuser', password='p')
        cls.firma1 = Firma.objects.create(
            denumire='SPV Unu SRL', cif='44556677', platitor_tva=True,
            adresa='Str 1', oras='Arad', judet='RO-AR',
        )
        cls.firma2 = Firma.objects.create(
            denumire='SPV Doi SRL', cif='88990011', platitor_tva=False,
            adresa='Str 2', oras='Arad', judet='RO-AR',
        )
        AccesFirma.objects.create(user=cls.user, firma=cls.firma1)

    def setUp(self):
        self.client.force_login(self.user)
        s = self.client.session
        s['firma_id'] = self.firma1.pk
        s.save()

    def test_ui_si_descarcare_pachet_agent_zip(self):
        r = self.client.get('/anaf/spv/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(inertia_page(r)['component'], 'Efactura/SpvFiscal')

        r_tok = self.client.post('/anaf/spv/token/')
        self.assertEqual(r_tok.status_code, 302)
        tok = TokenAgentSPV.objects.get(user=self.user, activ=True)

        r_zip = self.client.get('/anaf/spv/agent.zip')
        self.assertEqual(r_zip.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(r_zip.content)) as zf:
            names = set(zf.namelist())
            self.assertIn('AgentSPV_ANAF.ps1', names)
            self.assertIn('Porneste_Agent_SPV.bat', names)
            self.assertIn('Instaleaza_Protocol_Browser.bat', names)
            bat_proto = zf.read('Instaleaza_Protocol_Browser.bat').decode('utf-8')
            self.assertIn('contaspv', bat_proto)
            ps1 = zf.read('AgentSPV_ANAF.ps1').decode('utf-8-sig')
            self.assertIn(tok.token, ps1)
            self.assertIn('TriggerUrl', ps1)
            self.assertIn('Cloudflare Access', ps1)
            self.assertIn('webserviced.anaf.ro/SPVWS2/rest', ps1)

    def test_flux_complet_agent_si_izolare(self):
        # Fără token -> 401
        self.assertEqual(self.client.get('/anaf/spv/agent/comenzi/').status_code, 401)

        tok = TokenAgentSPV.objects.create(user=self.user, token=TokenAgentSPV.genereaza_token())
        auth = f'Bearer {tok.token}'

        # 1. Solicitare Fișă ROL din UI
        r_sol = self.client.post(
            '/anaf/spv/solicita/',
            data=json.dumps({'tip': 'Situatie Sintetica', 'zile': 60}),
            content_type='application/json',
        )
        self.assertEqual(r_sol.status_code, 302)
        cerere = CerereSPVFiscal.objects.get(firma=self.firma1, tip='Situatie Sintetica')

        # Cererea unei firme la care user-ul NU are acces nu apare în comenzi
        CerereSPVFiscal.objects.create(firma=self.firma2, tip='VECTOR FISCAL')

        # 2. Agentul preia comanda
        r_cmd = self.client.get('/anaf/spv/agent/comenzi/', HTTP_AUTHORIZATION=auth)
        self.assertEqual(r_cmd.status_code, 200)
        comenzi = r_cmd.json()['comenzi']
        self.assertEqual(len(comenzi), 1)
        self.assertEqual(comenzi[0]['id'], cerere.pk)
        self.assertEqual(comenzi[0]['cif'], '44556677')

        # 3. Agentul raportează id_solicitare primit de la ANAF
        r_rap = self.client.post(
            '/anaf/spv/agent/raport-cerere/',
            data=json.dumps({
                'cerere_id': cerere.pk,
                'stare': 'trimisa',
                'id_solicitare': 'SOL-9988',
                'mesaj': 'Trimisa OK',
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION=auth,
        )
        self.assertEqual(r_rap.status_code, 200)
        cerere.refresh_from_db()
        self.assertEqual(cerere.stare, 'trimisa')

        # 4. Agentul trimite listaMesaje (inclusiv un mesaj pentru firma2 -> trebuie ignorat)
        r_msg = self.client.post(
            '/anaf/spv/agent/mesaje/',
            data=json.dumps({
                'serial_certificat': 'SER-USB-1',
                'mesaje': [
                    {
                        'id': 'M-1001',
                        'id_solicitare': 'SOL-9988',
                        'tip': 'SITUATIE SINTETICA',
                        'cif': 'RO44556677',
                        'data_creare': '03.12.2026 09:20:00',
                        'detalii': 'Fisa pe platitor generata',
                    },
                    {
                        'id': 'M-2002',
                        'tip': 'RECIPISA',
                        'cif': '88990011',
                        'data_creare': '03.12.2026 09:20:00',
                        'detalii': 'Alta firma fara acces',
                    },
                ],
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION=auth,
        )
        self.assertEqual(r_msg.status_code, 200)
        self.assertEqual(r_msg.json()['noi'], 1)
        self.assertEqual(r_msg.json()['de_descarcat'], ['M-1001'])
        self.assertFalse(MesajSPVFiscal.objects.filter(id_mesaj='M-2002').exists())

        # 5. Agentul încarcă PDF-ul descărcat
        pdf = SimpleUploadedFile('fisa_rol.pdf', b'%PDF-1.4\n%spv', content_type='application/pdf')
        r_up = self.client.post(
            '/anaf/spv/agent/incarca/',
            {'id_mesaj': 'M-1001', 'serial_certificat': 'SER-USB-1', 'fisier': pdf},
            HTTP_AUTHORIZATION=auth,
        )
        self.assertEqual(r_up.status_code, 200)
        cerere.refresh_from_db()
        self.assertEqual(cerere.stare, 'finalizata')
        m = MesajSPVFiscal.objects.get(id_mesaj='M-1001')
        self.assertTrue(m.is_pdf)

        # 6. Descărcare din browser & trimitere în Dosar contabil
        r_dl = self.client.get(f'/anaf/spv/{m.pk}/fisier/')
        self.assertEqual(r_dl.status_code, 200)
        r_dl.close()

        r_dosar = self.client.post(f'/anaf/spv/{m.pk}/in-dosar/')
        self.assertEqual(r_dosar.status_code, 302)
        self.assertEqual(DocumentContabil.objects.filter(firma=self.firma1, partener='ANAF SPV').count(), 1)
